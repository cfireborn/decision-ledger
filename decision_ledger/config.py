"""Process configuration shared by Decision Ledger and its native bridge."""

from __future__ import annotations

import os
from hashlib import sha256
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DATASET_NAME = "decision_ledger"


def _state_home() -> Path:
    configured_home = os.environ.get("DECISION_LEDGER_HOME")
    if configured_home:
        home = Path(configured_home).expanduser()
        if not home.is_absolute():
            raise RuntimeError("DECISION_LEDGER_HOME must be an absolute path")
        return home
    return REPO_ROOT / ".decision_ledger"


STATE_HOME = _state_home()
DATABASE_URL = os.environ.get("DECISION_LEDGER_DATABASE_URL", "")
COGNEE_BIN = Path(os.environ.get(
    "DECISION_LEDGER_COGNEE_BIN", str(REPO_ROOT / "native" / "bin" / "decision-ledger-bridge")
)).expanduser().resolve()
LLM_ENDPOINT = os.environ.get("LLM_ENDPOINT", "http://127.0.0.1:11434").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3:8b")

# The legacy SQLite/LanceDB graph is reindexed in PostgreSQL. Keep status
# separate from that graph and from other databases pointed at by this app.
database_key = sha256(DATABASE_URL.encode()).hexdigest()[:16]
STATUS_PATH = STATE_HOME / f"native_app_status_{database_key}.json"
STATE_HOME.mkdir(parents=True, exist_ok=True)
