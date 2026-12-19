#!/usr/bin/env python3
"""AI Idea Radar CLI — collect -> $0 prefilter -> LLM score (gpt-6-luna) -> HTML digest."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src import collectors, db, prefilter, render, scorer
from src.config import DEFAULT_CONFIG_PATH, DEFAULT_DB_PATH, DEFAULT_OUT_DIR, DEFAULT_SITE_DIR, load_config


def today_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def cmd_collect(cfg: Dict[str, Any], db_path: Path, out_dir: Path) -> Dict[str, Any]:
    conn = db.connect(db_path)
    try:
        print("[1/2] Собираю свежие посты (Reddit/Arctic Shift, Show HN, Hackaday, Hackster)...", flush=True)
        raw_items, warnings = collectors.collect_all(cfg)
        for w in warnings:
            print(f"  [warn] {w}", flush=True)

        new_cnt, upd_cnt = db.upsert_items(conn, raw_items)
        window_hours = int(cfg.get("sources", {}).get("window_hours", 72))
        recent = db.get_recent_items(conn, window_hours=max(window_hours, 120))

        fb_map = db.get_feedback_map(conn)
        disliked_ids = {iid for iid, info in fb_map.items() if info["vote"] == -1}

        candidates, db_updates = prefilter.select_candidates(recent, cfg, disliked_ids)
        db.save_prefilter_results(conn, db_updates)

        out_dir.mkdir(parents=True, exist_ok=True)
        cand_path = out_dir / "candidates_latest.json"
        cand_path.write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")

        by_src: Dict[str, int] = {}
        for c in candidates:
            by_src[c["subsource"]] = by_src.get(c["subsource"], 0) + 1

        print(
            f"[2/2] Собрано: {len(raw_items)} (новых {new_cnt}, обновлено {upd_cnt}) -> "
            f"в окне: {len(recent)} -> после $0-фильтра: {len(candidates)}",
            flush=True,
        )
        print(f"      Баланс кандидатов: {json.dumps(by_src, ensure_ascii=False)}", flush=True)
        print(f"      Сохранено в: {cand_path}", flush=True)
        return {
            "total_collected": len(raw_items),
            "in_window": len(recent),
            "candidates": candidates,
            "candidates_path": cand_path,
        }
    finally:
        conn.close()


def cmd_render(db_path: Path, out_dir: Path, site_dir: Path, run_id: str | None = None) -> None:
    conn = db.connect(db_path)
    try:
        digest = db.load_run_digest(conn, run_id=run_id)
        all_runs: Dict[str, Dict[str, Any]] = {}
        if digest is not None:
            for r in digest.get("available_runs") or []:
                rid = r["run_id"]
                rdig = db.load_run_digest(conn, run_id=rid)
                if rdig is not None:
                    all_runs[rid] = rdig
    finally:
        conn.close()
    if digest is None:
        raise RuntimeError("В базе пока нет готовых выпусков для рендера.")
    paths = render.write_digest_files(digest, out_dir, site_dir, all_run_digests=all_runs)
    print(f"[render] Готово: {paths['site_html']} и {paths['out_html']} (архив выпусков: {len(all_runs)})", flush=True)


def cmd_import_votes(db_path: Path, votes_file: Path) -> None:
    raw = json.loads(votes_file.read_text(encoding="utf-8"))
    votes = raw.get("votes", raw) if isinstance(raw, dict) else {}
    conn = db.connect(db_path)
    cnt = 0
    try:
        for iid, v in votes.items():
            val = int(v.get("vote", 0)) if isinstance(v, dict) else int(v)
            if val in (-1, 0, 1):
                db.set_feedback(conn, str(iid), val)
                cnt += 1
    finally:
        conn.close()
    print(f"[votes] Импортировано оценок в SQLite: {cnt}", flush=True)


def cmd_import_scored(
    cfg: Dict[str, Any],
    db_path: Path,
    out_dir: Path,
    site_dir: Path,
    scored_json_path: Path,
    run_id: str,
    total_collected: int,
    candidates_count: int,
) -> None:
    payload = json.loads(scored_json_path.read_text(encoding="utf-8"))
    weights = cfg["scoring"]["weights"]
    top_n = int(cfg["scoring"].get("top_n", 5))

    rows = payload["scored_rows"]
    for r in rows:
        r["total_score"] = scorer.compute_total_score(r, weights)
    rows.sort(key=lambda r: (r["total_score"], r["visual_hook"]), reverse=True)
    for idx, r in enumerate(rows, start=1):
        r["rank"] = idx
        r["is_top5"] = idx <= top_n

    conn = db.connect(db_path)
    try:
        db.save_run(
            conn=conn,
            run_id=run_id,
            model=payload.get("model", "gpt-6-luna"),
            total_collected=total_collected,
            candidates_count=candidates_count,
            input_tokens=int(payload.get("input_tokens", 0)),
            output_tokens=int(payload.get("output_tokens", 0)),
            estimated_cost_usd=float(payload.get("estimated_cost_usd", 0.0)),
            scored_rows=rows,
            notes=payload.get("notes", ""),
        )
    finally:
        conn.close()
    cmd_render(db_path, out_dir, site_dir, run_id=run_id)


def cmd_run(
    cfg: Dict[str, Any],
    db_path: Path,
    out_dir: Path,
    site_dir: Path,
    run_id: str,
    model_override: str | None = None,
) -> None:
    if model_override:
        cfg["scoring"]["model"] = model_override
        cfg["scoring"]["card_model"] = model_override

    stats = cmd_collect(cfg, db_path, out_dir)
    candidates = stats["candidates"]
    if not candidates:
        raise RuntimeError("После $0-предфильтра не осталось кандидатов.")

    conn = db.connect(db_path)
    try:
        fb_examples = db.get_feedback_examples(conn)
        print(f"[LLM] Скоринг {len(candidates)} кандидатов моделью {cfg['scoring']['model']}...", flush=True)
        res = scorer.score_and_build_cards(candidates, cfg, fb_examples)
        db.save_run(
            conn=conn,
            run_id=run_id,
            model=res["model"],
            total_collected=stats["total_collected"],
            candidates_count=len(candidates),
            input_tokens=res["input_tokens"],
            output_tokens=res["output_tokens"],
            estimated_cost_usd=res["estimated_cost_usd"],
            scored_rows=res["scored_rows"],
        )
        print(
            f"[LLM] Готово: tokens in={res['input_tokens']} out={res['output_tokens']} | "
            f"cost=${res['estimated_cost_usd']:.5f}",
            flush=True,
        )
    finally:
        conn.close()

    cmd_render(db_path, out_dir, site_dir, run_id=run_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Idea Radar pipeline")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--site-dir", type=Path, default=DEFAULT_SITE_DIR)
    parser.add_argument("--run-id", default=today_run_id())
    parser.add_argument("--model", default=None, help="Override LLM model, e.g. gpt-6-luna")

    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("run", help="Full pipeline: collect -> prefilter -> LLM score -> render")
    sub.add_parser("collect", help="Only Stage 1: collect + $0 prefilter -> out/candidates_latest.json")
    sub.add_parser("render", help="Only render latest run from SQLite")
    imp = sub.add_parser("import-scored", help="Import pre-scored JSON into SQLite and render")
    imp.add_argument("file", type=Path)
    imp.add_argument("--total-collected", type=int, default=0)
    imp.add_argument("--candidates-count", type=int, default=0)
    iv = sub.add_parser("import-votes", help="Import exported idea-radar-votes.json into SQLite")
    iv.add_argument("file", type=Path)

    args = parser.parse_args()
    cfg = load_config(args.config)
    cmd = args.cmd or "run"

    if cmd == "collect":
        cmd_collect(cfg, args.db, args.out_dir)
    elif cmd == "render":
        cmd_render(args.db, args.out_dir, args.site_dir)
    elif cmd == "import-votes":
        cmd_import_votes(args.db, args.file)
    elif cmd == "import-scored":
        cmd_import_scored(
            cfg,
            args.db,
            args.out_dir,
            args.site_dir,
            args.file,
            args.run_id,
            args.total_collected,
            args.candidates_count,
        )
    else:
        cmd_run(cfg, args.db, args.out_dir, args.site_dir, args.run_id, model_override=args.model)


if __name__ == "__main__":
    main()
