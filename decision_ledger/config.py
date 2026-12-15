"""Process configuration that must run before importing Cognee."""

from __future__ import annotations

import os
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
COGNEE_DATA_HOME = STATE_HOME / "data"
COGNEE_SYSTEM_HOME = STATE_HOME / "system"
COGNEE_CACHE_HOME = STATE_HOME / "cache"
COGNEE_LOG_HOME = STATE_HOME / "logs"
STATUS_PATH = STATE_HOME / "app_status.json"


def configure_environment() -> None:
    """Set safe local defaults before the Cognee package is imported."""

    STATE_HOME.mkdir(parents=True, exist_ok=True)
    for directory in (
        COGNEE_DATA_HOME,
        COGNEE_SYSTEM_HOME,
        COGNEE_CACHE_HOME,
        COGNEE_LOG_HOME,
    ):
        directory.mkdir(parents=True, exist_ok=True)

    defaults = {
        "ENABLE_BACKEND_ACCESS_CONTROL": "false",
        "CACHING": "false",
        "LLM_PROVIDER": "ollama",
        "LLM_MODEL": "qwen3:8b",
        "LLM_ENDPOINT": "http://127.0.0.1:11434",
        "LLM_API_KEY": "ollama",
        "LLM_TEMPERATURE": "0",
        "EMBEDDING_PROVIDER": "ollama",
        "EMBEDDING_MODEL": "embeddinggemma:latest",
        "EMBEDDING_ENDPOINT": "http://127.0.0.1:11434/api/embed",
        "EMBEDDING_DIMENSIONS": "768",
        "EMBEDDING_MAX_COMPLETION_TOKENS": "1024",
        "DATA_ROOT_DIRECTORY": str(COGNEE_DATA_HOME),
        "SYSTEM_ROOT_DIRECTORY": str(COGNEE_SYSTEM_HOME),
        "CACHE_ROOT_DIRECTORY": str(COGNEE_CACHE_HOME),
        "COGNEE_LOGS_DIR": str(COGNEE_LOG_HOME),
    }
    for key, value in defaults.items():
        os.environ.setdefault(key, value)
    if os.environ.get("DECISION_LEDGER_PUBLIC_ORIGIN"):
        os.environ.setdefault("TELEMETRY_DISABLED", "1")


configure_environment()
