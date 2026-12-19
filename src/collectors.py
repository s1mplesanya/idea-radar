"""Open-source collectors for Reddit (Arctic Shift + optional OAuth), Show HN, Hackaday, Hackster."""
from __future__ import annotations

import base64
import concurrent.futures
import email.utils
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

USER_AGENT = "python:idea-radar:1.0 (personal hardware/AI project digest)"
IMG_RE = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
TAG_RE = re.compile(r"<[^>]+>")


def _http_get(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 15) -> bytes:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json, application/xml, text/xml, */*"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _clean_html(text: str, max_len: int = 500) -> str:
    if not text:
        return ""
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len]


def _extract_first_img(html_text: str) -> str:
    if not html_text:
        return ""
    m = IMG_RE.search(html_text)
    if not m:
        return ""
    url = html.unescape(m.group(1)).strip()
    if url.startswith("http") and "gravatar" not in url and "pixel" not in url:
        return url
    return ""


def _parse_iso_ts(val: str) -> int:
    if not val:
        return int(time.time())
    try:
        s = val.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except Exception:
        return int(time.time())


def _parse_rfc2822_ts(val: str) -> int:
    if not val:
        return int(time.time())
    try:
        dt = email.utils.parsedate_to_datetime(val)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except Exception:
        return int(time.time())


def _reddit_media_from_post(p: Dict[str, Any]) -> Tuple[str, bool]:
    """Extract best preview image URL and has_media flag from Reddit/Arctic Shift post."""
    has_media = bool(
        p.get("is_video")
        or p.get("is_gallery")
        or p.get("post_hint") in ("image", "hosted:video", "rich:video", "link")
    )
    url = p.get("url") or ""
    if re.search(r"\.(jpg|jpeg|png|webp|gif)(\?|$)", url, re.I):
        return url, True

    # Try preview images (skip external-preview.redd.it which blocks browser hotlinking)
    preview = p.get("preview")
    if isinstance(preview, dict):
        imgs = preview.get("images") or []
        if imgs and isinstance(imgs[0], dict):
            src = html.unescape((imgs[0].get("source") or {}).get("url") or "")
            if src and "external-preview.redd.it" not in src and "preview.redd.it" not in src:
                return src, True

    # Try media_metadata for galleries
    meta = p.get("media_metadata")
    if isinstance(meta, dict):
        for v in meta.values():
            if isinstance(v, dict):
                s = v.get("s") or {}
                u = html.unescape(s.get("u") or s.get("gif") or "")
                if u and "preview.redd.it" not in u:
                    return u, True

    thumb = html.unescape(p.get("thumbnail") or "")
    if thumb.startswith("http") and "external-preview.redd.it" not in thumb:
        return thumb, True
    return "", has_media


def _get_reddit_oauth_token() -> Optional[str]:
    cid = os.environ.get("REDDIT_CLIENT_ID", "").strip()
    csec = os.environ.get("REDDIT_CLIENT_SECRET", "").strip()
    if not cid or not csec:
        return None
    auth = base64.b64encode(f"{cid}:{csec}".encode("utf-8")).decode("ascii")
    body = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode("utf-8")
    req = urllib.request.Request(
        "https://www.reddit.com/api/v1/access_token",
        data=body,
        headers={
            "Authorization": f"Basic {auth}",
            "User-Agent": os.environ.get("REDDIT_USER_AGENT", USER_AGENT),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read())
        return data.get("access_token")


def fetch_reddit_subreddit_arctic_shift(
    subreddit: str, window_hours: int, limit: int = 60
) -> List[Dict[str, Any]]:
    after_ts = int(time.time()) - window_hours * 3600
    params = urllib.parse.urlencode(
        {"subreddit": subreddit, "after": after_ts, "limit": min(limit, 100)}
    )
    url = f"https://arctic-shift.photon-reddit.com/api/posts/search?{params}"
    data = json.loads(_http_get(url, timeout=18))
    out: List[Dict[str, Any]] = []
    for p in data.get("data", []):
        if p.get("removed_by_category") or p.get("selftext") in ("[removed]", "[deleted]"):
            continue
        post_id = p.get("id")
        if not post_id:
            continue
        permalink = p.get("permalink") or f"/r/{subreddit}/comments/{post_id}/"
        if not permalink.startswith("http"):
            permalink = "https://www.reddit.com" + permalink
        target_url = p.get("url") or permalink
        if target_url.startswith("/"):
            target_url = "https://www.reddit.com" + target_url
        media_url, has_media = _reddit_media_from_post(p)
        flair = p.get("link_flair_text") or ""
        selftext = _clean_html(p.get("selftext") or "", 460)
        summary = f"[{flair}] {selftext}".strip() if flair else selftext
        out.append(
            {
                "id": f"reddit:{post_id}",
                "source": "reddit",
                "subsource": f"r/{subreddit}",
                "title": html.unescape(p.get("title") or "").strip(),
                "url": target_url,
                "permalink": permalink,
                "author": p.get("author") or "",
                "summary": summary[:500],
                "media_url": media_url,
                "has_media": has_media,
                "score": int(p.get("score") or 0),
                "num_comments": int(p.get("num_comments") or 0),
                "published_at": int(p.get("created_utc") or time.time()),
            }
        )
    return out


def fetch_reddit_subreddit_oauth(
    subreddit: str, token: str, window_hours: int, limit: int = 50
) -> List[Dict[str, Any]]:
    t_param = "day" if window_hours <= 36 else "week"
    url = f"https://oauth.reddit.com/r/{subreddit}/top?t={t_param}&limit={min(limit, 100)}"
    ua = os.environ.get("REDDIT_USER_AGENT", USER_AGENT)
    data = json.loads(_http_get(url, headers={"Authorization": f"Bearer {token}", "User-Agent": ua}))
    cutoff = int(time.time()) - window_hours * 3600
    out: List[Dict[str, Any]] = []
    for child in data.get("data", {}).get("children", []):
        p = child.get("data", {})
        created = int(p.get("created_utc") or 0)
        if created < cutoff:
            continue
        post_id = p.get("id")
        if not post_id:
            continue
        permalink = "https://www.reddit.com" + (p.get("permalink") or "")
        media_url, has_media = _reddit_media_from_post(p)
        flair = p.get("link_flair_text") or ""
        selftext = _clean_html(p.get("selftext") or "", 460)
        summary = f"[{flair}] {selftext}".strip() if flair else selftext
        out.append(
            {
                "id": f"reddit:{post_id}",
                "source": "reddit",
                "subsource": f"r/{subreddit}",
                "title": html.unescape(p.get("title") or "").strip(),
                "url": p.get("url") or permalink,
                "permalink": permalink,
                "author": p.get("author") or "",
                "summary": summary[:500],
                "media_url": media_url,
                "has_media": has_media,
                "score": int(p.get("score") or 0),
                "num_comments": int(p.get("num_comments") or 0),
                "published_at": created,
            }
        )
    return out


def fetch_show_hn(window_hours: int, min_points: int = 12, limit: int = 50) -> List[Dict[str, Any]]:
    cutoff = int(time.time()) - window_hours * 3600
    params = urllib.parse.urlencode(
        {
            "tags": "show_hn",
            "numericFilters": f"created_at_i>{cutoff},points>={min_points}",
            "hitsPerPage": min(limit, 100),
        }
    )
    url = f"https://hn.algolia.com/api/v1/search?{params}"
    data = json.loads(_http_get(url))
    out: List[Dict[str, Any]] = []
    for h in data.get("hits", []):
        oid = str(h.get("objectID") or "")
        if not oid:
            continue
        permalink = f"https://news.ycombinator.com/item?id={oid}"
        target_url = h.get("url") or permalink
        story_text = _clean_html(h.get("story_text") or "", 480)
        out.append(
            {
                "id": f"hn:{oid}",
                "source": "hn",
                "subsource": "Show HN",
                "title": html.unescape(h.get("title") or "").strip(),
                "url": target_url,
                "permalink": permalink,
                "author": h.get("author") or "",
                "summary": story_text,
                "media_url": "",
                "has_media": False,
                "score": int(h.get("points") or 0),
                "num_comments": int(h.get("num_comments") or 0),
                "published_at": int(h.get("created_at_i") or time.time()),
            }
        )
    return out


def fetch_hackaday(window_hours: int, pages: int = 2) -> List[Dict[str, Any]]:
    cutoff = int(time.time()) - window_hours * 3600
    out: List[Dict[str, Any]] = []
    seen = set()
    content_ns = "{http://purl.org/rss/1.0/modules/content/}encoded"
    creator_ns = "{http://purl.org/dc/elements/1.1/}creator"

    for page in range(1, pages + 1):
        url = "https://hackaday.com/blog/feed/" if page == 1 else f"https://hackaday.com/blog/feed/?paged={page}"
        raw = _http_get(url)
        root = ET.fromstring(raw)
        for it in root.findall("./channel/item"):
            link = (it.findtext("link") or "").strip()
            guid = (it.findtext("guid") or link).strip()
            if not link or guid in seen:
                continue
            seen.add(guid)
            pub_ts = _parse_rfc2822_ts(it.findtext("pubDate") or "")
            if pub_ts < cutoff:
                continue
            desc_html = it.findtext("description") or ""
            full_html = it.findtext(content_ns) or desc_html
            media_url = _extract_first_img(full_html) or _extract_first_img(desc_html)
            cats = [c.text.strip() for c in it.findall("category") if c.text][:5]
            summary = _clean_html(desc_html, 440)
            if cats:
                summary = f"[{', '.join(cats)}] {summary}"
            m = re.search(r"p=(\d+)", guid)
            item_key = m.group(1) if m else re.sub(r"[^a-zA-Z0-9_-]", "", link[-40:])
            out.append(
                {
                    "id": f"hackaday:{item_key}",
                    "source": "hackaday",
                    "subsource": "Hackaday",
                    "title": html.unescape(it.findtext("title") or "").strip(),
                    "url": link,
                    "permalink": link,
                    "author": (it.findtext(creator_ns) or "").strip(),
                    "summary": summary[:500],
                    "media_url": media_url,
                    "has_media": bool(media_url),
                    "score": 40,  # Editorial curation baseline
                    "num_comments": 0,
                    "published_at": pub_ts,
                }
            )
    return out


def fetch_hackster(window_hours: int, limit: int = 30) -> List[Dict[str, Any]]:
    # Hackster projects.atom lists ~24 latest featured projects (may span 4-7 days);
    # allow a slightly wider window (max(window_hours, 120)) so recent projects aren't dropped.
    cutoff = int(time.time()) - max(window_hours, 120) * 3600
    raw = _http_get("https://www.hackster.io/projects.atom")
    root = ET.fromstring(raw)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out: List[Dict[str, Any]] = []
    for entry in root.findall("a:entry", ns)[:limit]:
        eid = (entry.findtext("a:id", "", ns) or "").strip()
        pub = entry.findtext("a:published", "", ns) or entry.findtext("a:updated", "", ns) or ""
        pub_ts = _parse_iso_ts(pub)
        if pub_ts < cutoff:
            continue
        alt_link = ""
        media_url = ""
        for lk in entry.findall("a:link", ns):
            rel = lk.attrib.get("rel", "alternate")
            href = lk.attrib.get("href", "")
            if rel == "alternate" and not alt_link:
                alt_link = href
            elif rel == "enclosure" and not media_url:
                media_url = href
        if not alt_link:
            continue
        author = entry.findtext("a:author/a:name", "", ns) or ""
        content = entry.findtext("a:content", "", ns) or entry.findtext("a:summary", "", ns) or ""
        slug_id = eid.split("/")[-1] if "/" in eid else re.sub(r"[^a-zA-Z0-9_-]", "", alt_link[-32:])
        out.append(
            {
                "id": f"hackster:{slug_id}",
                "source": "hackster",
                "subsource": "Hackster.io",
                "title": html.unescape(entry.findtext("a:title", "", ns) or "").strip(),
                "url": alt_link,
                "permalink": alt_link,
                "author": author.strip(),
                "summary": _clean_html(content, 480),
                "media_url": media_url,
                "has_media": bool(media_url),
                "score": 25,  # Curated hardware project baseline
                "num_comments": 0,
                "published_at": pub_ts,
            }
        )
    return out


def collect_all(cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Run all enabled collectors concurrently. Returns (items, warnings)."""
    src_cfg = cfg.get("sources", {})
    window_hours = int(src_cfg.get("window_hours", 72))
    tasks: List[Tuple[str, Any]] = []
    warnings: List[str] = []

    # Reddit
    rcfg = src_cfg.get("reddit", {})
    if rcfg.get("enabled", True):
        oauth_token = None
        if os.environ.get("REDDIT_CLIENT_ID") and os.environ.get("REDDIT_CLIENT_SECRET"):
            try:
                oauth_token = _get_reddit_oauth_token()
            except Exception as e:
                warnings.append(f"Reddit OAuth failed ({e}), falling back to Arctic Shift")
        for sub in rcfg.get("subreddits", []):
            lim = int(rcfg.get("limit_per_sub", 60))
            if oauth_token:
                tasks.append((f"r/{sub}", lambda s=sub, t=oauth_token, l=lim: fetch_reddit_subreddit_oauth(s, t, window_hours, l)))
            else:
                tasks.append((f"r/{sub}", lambda s=sub, l=lim: fetch_reddit_subreddit_arctic_shift(s, window_hours, l)))

    # Hacker News
    hncfg = src_cfg.get("hackernews", {})
    if hncfg.get("enabled", True):
        tasks.append((
            "Show HN",
            lambda: fetch_show_hn(window_hours, int(hncfg.get("min_points", 12)), int(hncfg.get("limit", 50))),
        ))

    # Hackaday
    hadcfg = src_cfg.get("hackaday", {})
    if hadcfg.get("enabled", True):
        tasks.append(("Hackaday", lambda: fetch_hackaday(window_hours, int(hadcfg.get("pages", 2)))))

    # Hackster
    hstcfg = src_cfg.get("hackster", {})
    if hstcfg.get("enabled", True):
        tasks.append(("Hackster.io", lambda: fetch_hackster(window_hours, int(hstcfg.get("limit", 30)))))

    all_items: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        fut_map = {pool.submit(fn): name for name, fn in tasks}
        for fut in concurrent.futures.as_completed(fut_map):
            name = fut_map[fut]
            try:
                res = fut.result()
                all_items.extend(res)
            except Exception as e:
                warnings.append(f"{name}: {e}")

    return all_items, warnings
