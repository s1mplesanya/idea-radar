"""SQLite storage for items, runs, scored ideas, and user feedback."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    subsource TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    permalink TEXT NOT NULL,
    author TEXT DEFAULT '',
    summary TEXT DEFAULT '',
    media_url TEXT DEFAULT '',
    has_media INTEGER DEFAULT 0,
    score INTEGER DEFAULT 0,
    num_comments INTEGER DEFAULT 0,
    published_at INTEGER NOT NULL,
    fetched_at INTEGER NOT NULL,
    prefilter_score REAL DEFAULT 0,
    prefilter_reason TEXT DEFAULT '',
    rejected INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_items_published ON items(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_source ON items(source, subsource);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    created_at INTEGER NOT NULL,
    model TEXT NOT NULL,
    total_collected INTEGER DEFAULT 0,
    candidates_count INTEGER DEFAULT 0,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    estimated_cost_usd REAL DEFAULT 0.0,
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS scored_ideas (
    run_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    rank INTEGER NOT NULL,
    visual_hook REAL NOT NULL,
    weekend_feasibility REAL NOT NULL,
    novelty REAL NOT NULL,
    remix_potential REAL NOT NULL,
    total_score REAL NOT NULL,
    verdict_short TEXT DEFAULT '',
    is_top5 INTEGER DEFAULT 0,
    card_json TEXT DEFAULT '',
    PRIMARY KEY (run_id, item_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id),
    FOREIGN KEY (item_id) REFERENCES items(id)
);

CREATE INDEX IF NOT EXISTS idx_scored_run_rank ON scored_ideas(run_id, rank);

CREATE TABLE IF NOT EXISTS feedback (
    item_id TEXT PRIMARY KEY,
    vote INTEGER NOT NULL,
    note TEXT DEFAULT '',
    updated_at INTEGER NOT NULL
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(SCHEMA_SQL)
    return conn


def upsert_items(conn: sqlite3.Connection, items: List[Dict[str, Any]]) -> Tuple[int, int]:
    """Insert or update collected items. Returns (new_count, updated_count)."""
    now = int(time.time())
    new_cnt = 0
    upd_cnt = 0
    cur = conn.cursor()
    for it in items:
        existing = cur.execute("SELECT id, score, num_comments FROM items WHERE id = ?", (it["id"],)).fetchone()
        if existing is None:
            new_cnt += 1
            cur.execute(
                """
                INSERT INTO items (
                    id, source, subsource, title, url, permalink, author,
                    summary, media_url, has_media, score, num_comments,
                    published_at, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    it["id"],
                    it["source"],
                    it["subsource"],
                    it["title"],
                    it["url"],
                    it["permalink"],
                    it.get("author", ""),
                    it.get("summary", ""),
                    it.get("media_url", ""),
                    1 if it.get("has_media") else 0,
                    int(it.get("score") or 0),
                    int(it.get("num_comments") or 0),
                    int(it["published_at"]),
                    now,
                ),
            )
        else:
            upd_cnt += 1
            cur.execute(
                """
                UPDATE items
                SET score = MAX(score, ?),
                    num_comments = MAX(num_comments, ?),
                    media_url = CASE WHEN media_url = '' THEN ? ELSE media_url END,
                    has_media = MAX(has_media, ?),
                    fetched_at = ?
                WHERE id = ?
                """,
                (
                    int(it.get("score") or 0),
                    int(it.get("num_comments") or 0),
                    it.get("media_url", ""),
                    1 if it.get("has_media") else 0,
                    now,
                    it["id"],
                ),
            )
    conn.commit()
    return new_cnt, upd_cnt


def get_recent_items(conn: sqlite3.Connection, window_hours: int) -> List[Dict[str, Any]]:
    cutoff = int(time.time()) - window_hours * 3600
    rows = conn.execute(
        "SELECT * FROM items WHERE published_at >= ? ORDER BY published_at DESC",
        (cutoff,),
    ).fetchall()
    return [dict(r) for r in rows]


def save_prefilter_results(
    conn: sqlite3.Connection, updates: List[Tuple[float, str, int, str]]
) -> None:
    """updates: list of (prefilter_score, prefilter_reason, rejected, item_id)."""
    conn.executemany(
        "UPDATE items SET prefilter_score = ?, prefilter_reason = ?, rejected = ? WHERE id = ?",
        updates,
    )
    conn.commit()


def save_run(
    conn: sqlite3.Connection,
    run_id: str,
    model: str,
    total_collected: int,
    candidates_count: int,
    input_tokens: int,
    output_tokens: int,
    estimated_cost_usd: float,
    scored_rows: List[Dict[str, Any]],
    notes: str = "",
) -> None:
    now = int(time.time())
    conn.execute(
        """
        INSERT OR REPLACE INTO runs (
            run_id, created_at, model, total_collected, candidates_count,
            input_tokens, output_tokens, estimated_cost_usd, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            now,
            model,
            total_collected,
            candidates_count,
            input_tokens,
            output_tokens,
            estimated_cost_usd,
            notes,
        ),
    )
    conn.execute("DELETE FROM scored_ideas WHERE run_id = ?", (run_id,))
    for row in scored_rows:
        conn.execute(
            """
            INSERT INTO scored_ideas (
                run_id, item_id, rank, visual_hook, weekend_feasibility,
                novelty, remix_potential, total_score, verdict_short,
                is_top5, card_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                row["item_id"],
                int(row["rank"]),
                float(row["visual_hook"]),
                float(row["weekend_feasibility"]),
                float(row["novelty"]),
                float(row["remix_potential"]),
                float(row["total_score"]),
                row.get("verdict_short", ""),
                1 if row.get("is_top5") else 0,
                json.dumps(row["card"], ensure_ascii=False) if row.get("card") else "",
            ),
        )
    conn.commit()


def set_feedback(conn: sqlite3.Connection, item_id: str, vote: int, note: str = "") -> Dict[str, Any]:
    now = int(time.time())
    if vote == 0:
        conn.execute("DELETE FROM feedback WHERE item_id = ?", (item_id,))
    else:
        conn.execute(
            """
            INSERT OR REPLACE INTO feedback (item_id, vote, note, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (item_id, int(vote), note.strip(), now),
        )
    conn.commit()
    return {"item_id": item_id, "vote": int(vote), "note": note.strip(), "updated_at": now}


def get_feedback_map(conn: sqlite3.Connection) -> Dict[str, Dict[str, Any]]:
    rows = conn.execute("SELECT item_id, vote, note, updated_at FROM feedback").fetchall()
    return {r["item_id"]: dict(r) for r in rows}


def get_feedback_examples(conn: sqlite3.Connection, limit_each: int = 12) -> Dict[str, List[Dict[str, Any]]]:
    liked = conn.execute(
        """
        SELECT i.id, i.subsource, i.title, f.note
        FROM feedback f JOIN items i ON i.id = f.item_id
        WHERE f.vote = 1
        ORDER BY f.updated_at DESC LIMIT ?
        """,
        (limit_each,),
    ).fetchall()
    disliked = conn.execute(
        """
        SELECT i.id, i.subsource, i.title, f.note
        FROM feedback f JOIN items i ON i.id = f.item_id
        WHERE f.vote = -1
        ORDER BY f.updated_at DESC LIMIT ?
        """,
        (limit_each,),
    ).fetchall()
    return {
        "liked": [dict(r) for r in liked],
        "disliked": [dict(r) for r in disliked],
    }


def list_runs(conn: sqlite3.Connection, limit: int = 14) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]


def load_run_digest(conn: sqlite3.Connection, run_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if run_id is None:
        run_row = conn.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT 1").fetchone()
    else:
        run_row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if run_row is None:
        return None
    run = dict(run_row)
    rows = conn.execute(
        """
        SELECT s.*, i.source, i.subsource, i.title, i.url, i.permalink,
               i.author, i.summary, i.media_url, i.has_media, i.score,
               i.num_comments, i.published_at,
               COALESCE(f.vote, 0) AS vote, COALESCE(f.note, '') AS vote_note
        FROM scored_ideas s
        JOIN items i ON i.id = s.item_id
        LEFT JOIN feedback f ON f.item_id = s.item_id
        WHERE s.run_id = ?
        ORDER BY s.rank ASC
        """,
        (run["run_id"],),
    ).fetchall()

    top5: List[Dict[str, Any]] = []
    runner_ups: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["card"] = json.loads(d["card_json"]) if d.get("card_json") else None
        del d["card_json"]
        if d["is_top5"]:
            top5.append(d)
        else:
            runner_ups.append(d)

    all_fb = get_feedback_map(conn)
    likes = sum(1 for v in all_fb.values() if v["vote"] == 1)
    dislikes = sum(1 for v in all_fb.values() if v["vote"] == -1)

    return {
        "run": run,
        "top5": top5,
        "runner_ups": runner_ups,
        "available_runs": list_runs(conn),
        "feedback_stats": {"liked": likes, "disliked": dislikes},
    }
