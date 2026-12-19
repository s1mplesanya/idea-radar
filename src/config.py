"""Configuration and lightweight .env loader (Python 3.9+ stdlib only)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT_DIR / "config.json"
DEFAULT_DB_PATH = ROOT_DIR / "data" / "radar.db"
DEFAULT_OUT_DIR = ROOT_DIR / "out"
_CLOUD_SITE_DIR = Path("/workspace/sites/idea-radar")
DEFAULT_SITE_DIR = _CLOUD_SITE_DIR if Path("/workspace/sites").is_dir() else (ROOT_DIR / "docs")


def load_dotenv(env_path: Path | None = None) -> None:
    """Minimal .env parser without external dependencies."""
    path = env_path or (ROOT_DIR / ".env")
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def load_config(path: Path | None = None) -> Dict[str, Any]:
    load_dotenv()
    cfg_path = path or DEFAULT_CONFIG_PATH
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    # Allow environment overrides for model & budget
    scoring = cfg.setdefault("scoring", {})
    if os.environ.get("IDEA_RADAR_MODEL"):
        scoring["model"] = os.environ["IDEA_RADAR_MODEL"]
    if os.environ.get("IDEA_RADAR_CARD_MODEL"):
        scoring["card_model"] = os.environ["IDEA_RADAR_CARD_MODEL"]
    if os.environ.get("IDEA_RADAR_REASONING_SCORE"):
        scoring["reasoning_score"] = os.environ["IDEA_RADAR_REASONING_SCORE"]
    if os.environ.get("IDEA_RADAR_REASONING_CARDS"):
        scoring["reasoning_cards"] = os.environ["IDEA_RADAR_REASONING_CARDS"]
    if os.environ.get("IDEA_RADAR_MAX_COST_USD"):
        scoring["max_cost_usd"] = float(os.environ["IDEA_RADAR_MAX_COST_USD"])
    return cfg
