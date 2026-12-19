"""$0 deterministic prefilter: removes noise/questions, boosts visual/demo builds, enforces source balance."""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Set, Tuple

# Patterns that strongly indicate troubleshooting, buying advice, or non-project chatter
NOISE_TITLE_PATTERNS = [
    re.compile(r"\b(please\s+help|need\s+help|help\s+me|help\s+with|help\s+needed|help!)\b", re.I),
    re.compile(r"\b(how\s+do\s+i|how\s+can\s+i|how\s+to\s+fix|why\s+is\s+my|why\s+won'?t|why\s+does\s+my)\b", re.I),
    re.compile(r"\b(not\s+working|doesn'?t\s+work|won'?t\s+boot|won'?t\s+upload|won'?t\s+connect|no\s+output)\b", re.I),
    re.compile(r"\b(troubleshoot|troubleshooting|beginner\s+question|newbie|eli5|advice\s+needed|stuck\s+on)\b", re.I),
    re.compile(r"\b(which\s+board|what\s+board|should\s+i\s+buy|recommend\s+me|looking\s+for\s+a\s+board|buying\s+advice)\b", re.I),
    re.compile(r"\b(what\s+is\s+this\s+component|identify\s+this|did\s+i\s+break|fried\s+my|big\s+mistake|magic\s+smoke)\b", re.I),
    re.compile(r"\b(roast\s+my|looking\s+for\s+cofounder|looking\s+for\s+beta\s+testers|for\s+hire|hiring|megathread)\b", re.I),
    re.compile(r"\b(hackaday\s+podcast|this\s+week\s+in\s+security|hackaday\s+links|supercon\s+talk)\b", re.I),
    re.compile(r"(-gguf\b|·\s*hugging\s*face|\bgguf\s+available|\bexl2\b|\bquantization\b|\bvram\s+setup\b)", re.I),
    re.compile(r"\b(what\s+gpu|which\s+gpu|rtx\s+\d{4}\s+vs|ram\s+upgrade|pc\s+build\s+help|thermal\s+paste)\b", re.I),
]

NOISE_FLAIR_RE = re.compile(
    r"^\[(help|question|troubleshooting|support|buying\s+advice|beginner|discussion|rant|news|podcasts?|hardware\s+help)\]",
    re.I,
)

# Positive signals: real builds, physical/visual hardware, AI/edge/audio/vision demos
BUILD_BOOST_PATTERNS = [
    (re.compile(r"\b(i\s+built|i\s+made|we\s+built|show\s+hn|built\s+a|made\s+a|turned\s+a|converted\s+a|hacked\s+a)\b", re.I), 2.2),
    (re.compile(r"\b(esp32|esp8266|arduino|rp2040|pico|teensy|stm32|raspberry\s+pi|breadboard|relay|servo|stepper)\b", re.I), 1.8),
    (re.compile(r"\b(oled|e-?ink|e-?paper|display|screen|led\s+matrix|neopixel|laser|projector|camera|radar|lidar|flip|solenoid)\b", re.I), 1.7),
    (re.compile(r"\b(voice|whisper|speech|walkie|radio|baofeng|sdr|ultrasonic|audio|synth|midi|speaker|mic|microphone|decibel)\b", re.I), 1.8),
    (re.compile(r"\b(vision|yolo|core\s*ml|vlm|realtime|local\s+ai|edge\s+ai|agent|llm|ai\s+powered|reinforcement\s+learning)\b", re.I), 1.5),
    (re.compile(r"\b(handheld|pocket|wearable|wrist|desktop|desk|tactile|kinetic|robot|mech|claw|cyberdeck|gadget|toy|retro|vintage|analog\s+dial|knob|pet|eyes|detector)\b", re.I), 1.8),
    (re.compile(r"\b(prototype|diy|demo|working|open[- ]?source|3d[- ]?printed|portable|offline|interactive|physical)\b", re.I), 1.2),
]

# Soft penalties for boring SaaS / generic web CRUD / dry corporate news
SOFT_PENALTY_PATTERNS = [
    (re.compile(r"\b(saas|b2b|crm|invoice|billing|seo|cold\s+email|waitlist|mrr|stripe|landing\s+page|newsletter)\b", re.I), -3.0),
    (re.compile(r"\b(todo|to-do|habit\s+tracker|flashcard|resume|job\s+board|gmail\s+extension|chrome\s+extension|notion\s+template)\b", re.I), -2.5),
    (re.compile(r"\b(benchmark|fine-?tuning|dataset|weights|paper\s+released|earnings|stock|layoffs|tariff|lawsuit)\b", re.I), -2.2),
    (re.compile(r"\b(distraction[- ]?free\s+writing|markdown\s+editor|note[- ]?taking|bookmark\s+manager|url\s+shortener)\b", re.I), -2.5),
]

SOURCE_BASE = {
    "hackaday": 7.5,
    "hackster": 7.0,
    "hn": 2.8,
    "reddit": 1.4,
}

# Reserved slots per platform so curated hardware feeds aren't drowned by Reddit volume
SOURCE_QUOTAS = {
    "hackaday": 7,
    "hackster": 6,
    "hn": 7,
    "reddit": 16,
}


def evaluate_item(
    item: Dict[str, Any], disliked_ids: Set[str], min_title_len: int = 14
) -> Tuple[float, str, bool]:
    """Returns (score, reason, rejected)."""
    iid = item["id"]
    if iid in disliked_ids:
        return -10.0, "user_disliked", True

    title = (item.get("title") or "").strip()
    summary = (item.get("summary") or "").strip()
    source = item.get("source") or ""
    sub = item.get("subsource") or ""
    combined = f"{title} {summary}"

    if len(title) < min_title_len:
        return -5.0, "short_title", True

    if NOISE_FLAIR_RE.search(summary):
        return -5.0, "noise_flair", True

    for pat in NOISE_TITLE_PATTERNS:
        if pat.search(title):
            return -5.0, f"noise_pattern:{pat.pattern[:28]}", True

    # Reject pure question posts on Reddit unless they also clearly showcase a build + media
    if source == "reddit" and title.endswith("?"):
        has_build_word = bool(re.search(r"\b(built|made|prototype|demo|project|my\s+esp32|my\s+arduino)\b", title, re.I))
        if not (has_build_word and item.get("has_media")):
            return -4.0, "reddit_question", True

    # Score calculation ($0 deterministic)
    pts = SOURCE_BASE.get(source, 1.0)
    reasons: List[str] = []

    if item.get("has_media"):
        pts += 2.8
        reasons.append("media")

    upvotes = max(int(item.get("score") or 0), 0)
    comments = max(int(item.get("num_comments") or 0), 0)
    if source in ("reddit", "hn"):
        eng = math.log1p(upvotes) * 1.15 + math.log1p(comments) * 0.95
        pts += min(eng, 8.0)
        if upvotes >= 20 or comments >= 10:
            reasons.append(f"eng:{upvotes}/{comments}")

    boost_sum = 0.0
    for pat, w in BUILD_BOOST_PATTERNS:
        if pat.search(combined):
            boost_sum += w
    if boost_sum > 0:
        capped = min(boost_sum, 6.5)
        pts += capped
        reasons.append(f"build+{capped:.1f}")

    pen_sum = 0.0
    for pat, w in SOFT_PENALTY_PATTERNS:
        if pat.search(combined):
            pen_sum += w
    if pen_sum < 0:
        pts += pen_sum
        reasons.append(f"pen{pen_sum:.1f}")

    # On noisy general subs (SideProject, LocalLLaMA, InternetIsBeautiful), require either media,
    # engagement, or clear build/hardware/AI-demo signal so we don't flood LLM with generic web posts
    if sub in ("r/SideProject", "r/LocalLLaMA", "r/InternetIsBeautiful"):
        if pts < 4.2:
            return pts, "low_signal_general_sub", True

    # On electronics subs, filter out zero-media, zero-engagement text-only posts without build signal
    if sub in ("r/esp32", "r/arduino", "r/DIYelectronics", "r/hardware"):
        if not item.get("has_media") and upvotes <= 1 and comments <= 1 and boost_sum < 3.0:
            return pts, "low_signal_hw_text", True

    return round(pts, 2), ", ".join(reasons) or "ok", False


def select_candidates(
    items: List[Dict[str, Any]],
    cfg: Dict[str, Any],
    disliked_ids: Set[str],
) -> Tuple[List[Dict[str, Any]], List[Tuple[float, str, int, str]]]:
    """
    Runs $0 prefilter on all recent items.
    Returns:
      - selected: top N diverse candidates for LLM scoring
      - db_updates: list of (prefilter_score, prefilter_reason, rejected, item_id)
    """
    pf = cfg.get("prefilter", {})
    max_candidates = int(pf.get("max_candidates", 36))
    max_per_sub = int(pf.get("max_per_subsource", 9))
    min_title_len = int(pf.get("min_title_len", 14))

    evaluated: List[Tuple[float, Dict[str, Any], str]] = []
    db_updates: List[Tuple[float, str, int, str]] = []
    seen_titles: Set[str] = set()

    for it in items:
        norm_title = re.sub(r"[^a-z0-9а-яё]+", "", (it.get("title") or "").lower())[:60]
        if norm_title and norm_title in seen_titles:
            db_updates.append((-6.0, "duplicate_title", 1, it["id"]))
            continue
        if norm_title:
            seen_titles.add(norm_title)

        score, reason, rejected = evaluate_item(it, disliked_ids, min_title_len=min_title_len)
        db_updates.append((score, reason, 1 if rejected else 0, it["id"]))
        if not rejected:
            it_copy = dict(it)
            it_copy["prefilter_score"] = score
            it_copy["prefilter_reason"] = reason
            evaluated.append((score, it_copy, reason))

    # Sort descending by deterministic prefilter score, then recency
    evaluated.sort(key=lambda x: (x[0], x[1].get("published_at", 0)), reverse=True)

    # Pass 1: fill platform quotas (ensures Hackaday, Hackster, Show HN, and Reddit all get top slots)
    selected: List[Dict[str, Any]] = []
    selected_ids: Set[str] = set()
    sub_counts: Counter = Counter()
    src_counts: Counter = Counter()
    reddit_sub_cap = min(max_per_sub, 5)

    for _, it, _ in evaluated:
        src = it.get("source") or "other"
        sub = it.get("subsource") or src
        quota = SOURCE_QUOTAS.get(src, 0)
        cap = reddit_sub_cap if src == "reddit" else max_per_sub
        if src_counts[src] < quota and sub_counts[sub] < cap:
            selected.append(it)
            selected_ids.add(it["id"])
            src_counts[src] += 1
            sub_counts[sub] += 1
            if len(selected) >= max_candidates:
                break

    # Pass 2: fill any remaining slots by global score
    if len(selected) < max_candidates:
        for _, it, _ in evaluated:
            if it["id"] in selected_ids:
                continue
            sub = it.get("subsource") or it.get("source") or "other"
            if sub_counts[sub] < max_per_sub:
                selected.append(it)
                selected_ids.add(it["id"])
                sub_counts[sub] += 1
                if len(selected) >= max_candidates:
                    break

    selected.sort(key=lambda x: x.get("prefilter_score", 0), reverse=True)
    return selected, db_updates
