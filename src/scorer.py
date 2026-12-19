"""2-stage LLM Structured Output scorer (default: OpenAI gpt-6-luna via Responses API + Chat fallback)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


BATCH_SCORE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "scores": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "visual_hook": {"type": "number", "minimum": 0, "maximum": 10},
                    "weekend_feasibility": {"type": "number", "minimum": 0, "maximum": 10},
                    "novelty": {"type": "number", "minimum": 0, "maximum": 10},
                    "remix_potential": {"type": "number", "minimum": 0, "maximum": 10},
                    "verdict_short": {"type": "string"},
                },
                "required": [
                    "item_id",
                    "visual_hook",
                    "weekend_feasibility",
                    "novelty",
                    "remix_potential",
                    "verdict_short",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["scores"],
    "additionalProperties": False,
}

TOP5_CARDS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "cards": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "title_ru": {"type": "string"},
                    "essence_ru": {"type": "string"},
                    "why_viral_ru": {"type": "string"},
                    "remix_idea_ru": {"type": "string"},
                    "hook_2sec_ru": {"type": "string"},
                    "storyboard": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "timecode": {"type": "string"},
                                "shot": {"type": "string"},
                            },
                            "required": ["timecode", "shot"],
                            "additionalProperties": False,
                        },
                    },
                    "build_time": {"type": "string"},
                    "bom_stack": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "item_id",
                    "title_ru",
                    "essence_ru",
                    "why_viral_ru",
                    "remix_idea_ru",
                    "hook_2sec_ru",
                    "storyboard",
                    "build_time",
                    "bom_stack",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["cards"],
    "additionalProperties": False,
}


def compute_total_score(row: Dict[str, Any], weights: Dict[str, float]) -> float:
    val = (
        float(row["visual_hook"]) * float(weights.get("visual_hook", 0.35))
        + float(row["weekend_feasibility"]) * float(weights.get("weekend_feasibility", 0.25))
        + float(row["novelty"]) * float(weights.get("novelty", 0.20))
        + float(row["remix_potential"]) * float(weights.get("remix_potential", 0.20))
    )
    return round(val, 2)


def estimate_cost_usd(
    model: str, input_tokens: int, output_tokens: int, pricing: Dict[str, Dict[str, float]]
) -> float:
    rates = pricing.get(model) or pricing.get("gpt-6-luna") or {"input": 0.10, "output": 0.50}
    cost = (input_tokens / 1_000_000.0) * rates["input"] + (output_tokens / 1_000_000.0) * rates["output"]
    return round(cost, 6)


def _format_profile_prompt(cfg: Dict[str, Any], feedback_examples: Dict[str, List[Dict[str, Any]]]) -> str:
    prof = cfg["profile"]
    lines = [
        "Ты — жёсткий редактор и креативный продюсер инженерных AI + Hardware / Edge / Mobile проектов для коротких видео (Reels / TikTok / Threads).",
        "",
        "Профиль автора:",
        f"- Прошлые залетные проекты: {'; '.join(prof['past_projects'])}",
        f"- Железо и стек под рукой: {', '.join(prof['hardware_and_stack'])}",
        f"- Цель: {prof['goal']}",
        f"- Жёстко штрафуй: {'; '.join(prof['anti_patterns'])}",
    ]
    liked = feedback_examples.get("liked") or []
    disliked = feedback_examples.get("disliked") or []
    if liked:
        lines.append("")
        lines.append("Прошлые лайки автора (👍 В работу — ориентируйся на этот вкус):")
        for x in liked[:10]:
            note = f" ({x['note']})" if x.get("note") else ""
            lines.append(f"  + [{x['subsource']}] {x['title']}{note}")
    if disliked:
        lines.append("")
        lines.append("Прошлые дизлайки автора (👎 Мимо — избегай похожего):")
        for x in disliked[:10]:
            note = f" ({x['note']})" if x.get("note") else ""
            lines.append(f"  - [{x['subsource']}] {x['title']}{note}")
    return "\n".join(lines)


def _call_openai_structured(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    schema_name: str,
    schema: Dict[str, Any],
    reasoning_effort: str = "none",
    max_output_tokens: int = 3500,
) -> Tuple[Dict[str, Any], int, int]:
    """Calls OpenAI Responses API (default for gpt-6-luna) or Chat Completions API if OPENAI_API_MODE=chat."""
    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    mode = os.environ.get("OPENAI_API_MODE", "responses").strip().lower()

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    if mode == "responses":
        payload: Dict[str, Any] = {
            "model": model,
            "input": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": schema_name,
                    "strict": True,
                    "schema": schema,
                }
            },
            "max_output_tokens": max_output_tokens,
        }
        if model.startswith(("gpt-6", "gpt-5", "o3", "o4")) and reasoning_effort:
            payload["reasoning"] = {"effort": reasoning_effort}
        endpoint = f"{base_url}/responses"
    else:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": schema,
                },
            },
            "max_completion_tokens": max_output_tokens,
        }
        endpoint = f"{base_url}/chat/completions"

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"OpenAI HTTP {e.code} on {endpoint}: {err_body}") from e

    usage = raw.get("usage") or {}
    if mode == "responses":
        in_tok = int(usage.get("input_tokens") or 0)
        out_tok = int(usage.get("output_tokens") or 0)
        text = raw.get("output_text") or ""
        if not text:
            for block in raw.get("output") or []:
                for part in block.get("content") or []:
                    if part.get("type") in ("output_text", "text") and part.get("text"):
                        text = part["text"]
                        break
                if text:
                    break
    else:
        in_tok = int(usage.get("prompt_tokens") or 0)
        out_tok = int(usage.get("completion_tokens") or 0)
        choices = raw.get("choices") or []
        text = ((choices[0].get("message") or {}).get("content") or "") if choices else ""

    if not text:
        raise RuntimeError(f"Empty structured response from {model}: {str(raw)[:400]}")
    return json.loads(text), in_tok, out_tok


def score_and_build_cards(
    candidates: List[Dict[str, Any]],
    cfg: Dict[str, Any],
    feedback_examples: Dict[str, List[Dict[str, Any]]],
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Runs Stage 2A (batch score all candidates) + Stage 2B (deep Top-5 Russian cards).
    Enforces hard budget cap max_cost_usd before calling the API.
    """
    key = (api_key or os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError(
            "OPENAI_API_KEY не задан. Добавьте ключ в .env (см. .env.example) или экспортируйте в окружение."
        )

    sc = cfg["scoring"]
    score_model = sc.get("model", "gpt-6-luna")
    card_model = sc.get("card_model") or score_model
    max_cost = float(sc.get("max_cost_usd", 0.05))
    pricing = sc.get("pricing_per_1m", {})
    weights = sc.get("weights", {})
    top_n = int(sc.get("top_n", 5))
    min_feas_top5 = float(sc.get("min_feasibility_for_top5", 5.0))
    runner_ups_n = int(sc.get("runner_ups_n", 10))

    system_prompt = _format_profile_prompt(cfg, feedback_examples)

    # Compact payload for Stage 2A
    compact_items = [
        {
            "item_id": c["id"],
            "sub": c["subsource"],
            "title": c["title"],
            "summary": (c.get("summary") or "")[:260],
            "has_media": bool(c.get("has_media")),
            "pts": c.get("score", 0),
            "cmts": c.get("num_comments", 0),
            "url": c["url"],
        }
        for c in candidates
    ]

    user_prompt_2a = (
        "Оцени каждый кандидат по 4 осям (от 0 до 10, можно десятые, напр. 8.5):\n"
        "1. visual_hook — есть ли мгновенный вау-кадр в первые 2 секунды вертикального видео (физический объект, звук, свет, реакция, экран, необычный жест)?\n"
        "2. weekend_feasibility — реально ли собрать рабочий зрелищный прототип за 1–2 вечера на стеке автора (MacBook, iPhone, ESP32, Arduino Nano, реле/макетка, Baofeng, Python, Flutter, Swift Core ML/Vision, Realtime/Whisper)?\n"
        "3. novelty — свежесть и нестандартность идеи (строго <= 3 для банальных чат-ботов, SaaS, оберток, скучных квантизаций и пережёванных проектов).\n"
        "4. remix_potential — насколько легко сделать СВОЮ более смешную/дерзкую/эффектную версию для Reels/TikTok.\n"
        "Также напиши verdict_short — 1 ёмкую фразу по-русски (до 110 знаков), почему это зайдёт или мимо.\n\n"
        f"Кандидаты ({len(compact_items)} шт.):\n"
        + json.dumps(compact_items, ensure_ascii=False)
    )

    # Pre-flight budget guard for 2A
    est_in_2a = int((len(system_prompt) + len(user_prompt_2a)) / 3.2)
    est_cost_2a = estimate_cost_usd(score_model, est_in_2a, 1800, pricing)
    if est_cost_2a > max_cost:
        raise RuntimeError(
            f"Бюджетный предохранитель: оценка Stage 2A (${est_cost_2a:.4f}) превышает лимит ${max_cost:.4f}"
        )

    res_2a, in_2a, out_2a = _call_openai_structured(
        api_key=key,
        model=score_model,
        system_prompt=system_prompt,
        user_prompt=user_prompt_2a,
        schema_name="idea_radar_batch_scores",
        schema=BATCH_SCORE_SCHEMA,
        reasoning_effort=sc.get("reasoning_score", "none"),
        max_output_tokens=3200,
    )

    cost_2a = estimate_cost_usd(score_model, in_2a, out_2a, pricing)

    cand_map = {c["id"]: c for c in candidates}
    scored_list: List[Dict[str, Any]] = []
    seen_ids = set()
    for s in res_2a.get("scores", []):
        iid = s["item_id"]
        if iid not in cand_map or iid in seen_ids:
            continue
        seen_ids.add(iid)
        row = {
            "item_id": iid,
            "visual_hook": round(float(s["visual_hook"]), 1),
            "weekend_feasibility": round(float(s["weekend_feasibility"]), 1),
            "novelty": round(float(s["novelty"]), 1),
            "remix_potential": round(float(s["remix_potential"]), 1),
            "verdict_short": s["verdict_short"].strip(),
            "is_top5": False,
            "card": None,
        }
        row["total_score"] = compute_total_score(row, weights)
        scored_list.append(row)

    scored_list.sort(key=lambda r: (r["total_score"], r["visual_hook"]), reverse=True)

    # Enforce minimum weekend_feasibility for Top-5 (complex multi-week builds stay in runner-ups)
    eligible_top = [r for r in scored_list if r["weekend_feasibility"] >= min_feas_top5]
    ineligible = [r for r in scored_list if r["weekend_feasibility"] < min_feas_top5]
    ordered = eligible_top[:top_n] + eligible_top[top_n:] + ineligible
    top_rows = ordered[:top_n]
    rest_rows = sorted(ordered[top_n:], key=lambda r: (r["total_score"], r["visual_hook"]), reverse=True)
    scored_list = top_rows + rest_rows

    for idx, row in enumerate(scored_list, start=1):
        row["rank"] = idx
        row["is_top5"] = idx <= top_n
    top_payload = [
        {
            "item_id": r["item_id"],
            "scores": {
                "visual_hook": r["visual_hook"],
                "weekend_feasibility": r["weekend_feasibility"],
                "novelty": r["novelty"],
                "remix_potential": r["remix_potential"],
                "total": r["total_score"],
            },
            "subsource": cand_map[r["item_id"]]["subsource"],
            "title": cand_map[r["item_id"]]["title"],
            "summary": cand_map[r["item_id"]].get("summary", ""),
            "url": cand_map[r["item_id"]]["url"],
            "permalink": cand_map[r["item_id"]]["permalink"],
        }
        for r in top_rows
    ]

    user_prompt_2b = (
        f"Собери продакшн-карточки на русском для Топ-{len(top_payload)} идей дня.\n"
        "Пиши живо, конкретно, по-инженерному, без канцелярита и воды. СТРОГО разделяй оригинал и твой ремикс:\n"
        "- title_ru: цепляющий инженерный заголовок по-русски (до 75 знаков) про суть идеи/ремикса.\n"
        "- essence_ru: СТРОГО факты об ОРИГИНАЛЬНОМ проекте ровно в 2 ёмких предложениях (что именно сделал автор оригинала и на чём). ЗАПРЕЩЕНО упоминать здесь ремикс, Baofeng, MacBook или твоё железо, если их не было в оригинальном посте!\n"
        "- why_viral_ru: в чём визуальный/эмоциональный триггер для ленты (1 короткая фраза).\n"
        "- remix_idea_ru: конкретный дерзкий/смешной РЕМИКС под арсенал автора (ESP32, Arduino Nano, 1\" экранчик, MacBook с локальным Whisper/Vision, iPhone Core ML, OpenAI Realtime, реле/макетка, Baofeng). Не пихай рацию Baofeng насильно в каждую карточку — используй её только там, где она реально делает ролик смешнее и зрелищнее.\n"
        "- hook_2sec_ru: точный визуальный+звуковой хук первых 0–2 секунд ролика (что зритель видит и слышит в первую секунду, чтобы не пролистать).\n"
        "- storyboard: ровно 3 кадра с таймкодами '0–2 с', '2–12 с', '12–25 с'.\n"
        "- build_time: реалистичная оценка на прототип (напр. '1 вечер (~4 ч)' или '2 вечера (~7 ч)').\n"
        "- bom_stack: 4–6 конкретных позиций железа и стека (короткие теги, напр. 'ESP32', '1\" OLED', 'OpenAI Realtime', 'Python').\n\n"
        + json.dumps(top_payload, ensure_ascii=False)
    )

    est_in_2b = int((len(system_prompt) + len(user_prompt_2b)) / 3.2)
    est_cost_2b = estimate_cost_usd(card_model, est_in_2b, 2400, pricing)
    if cost_2a + est_cost_2b > max_cost:
        raise RuntimeError(
            f"Бюджетный предохранитель: суммарно ${cost_2a + est_cost_2b:.4f} > лимита ${max_cost:.4f}"
        )

    res_2b, in_2b, out_2b = _call_openai_structured(
        api_key=key,
        model=card_model,
        system_prompt=system_prompt,
        user_prompt=user_prompt_2b,
        schema_name="idea_radar_top5_cards",
        schema=TOP5_CARDS_SCHEMA,
        reasoning_effort=sc.get("reasoning_cards", "low"),
        max_output_tokens=3600,
    )
    cost_2b = estimate_cost_usd(card_model, in_2b, out_2b, pricing)

    cards_by_id = {c["item_id"]: c for c in res_2b.get("cards", [])}
    for row in top_rows:
        row["card"] = cards_by_id.get(row["item_id"])

    kept = scored_list[: top_n + runner_ups_n]
    model_label = score_model if score_model == card_model else f"{score_model} + {card_model}"
    return {
        "model": model_label,
        "input_tokens": in_2a + in_2b,
        "output_tokens": out_2a + out_2b,
        "estimated_cost_usd": round(cost_2a + cost_2b, 6),
        "scored_rows": kept,
    }
