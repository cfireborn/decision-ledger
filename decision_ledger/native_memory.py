"""Call the native Cognee helper with a bounded, single-request JSON protocol."""

from __future__ import annotations

import asyncio
from contextlib import suppress
import json
import os
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

from .config import COGNEE_BIN, DATABASE_URL, LLM_ENDPOINT, LLM_MODEL, STATE_HOME


BRIDGE_RESPONSE_LIMIT = 2_097_152


def bridge_environment(dsn: str) -> dict[str, str]:
    database = urlsplit(dsn)
    sslmode = "prefer"
    if database.query:
        options = parse_qsl(database.query, strict_parsing=True, keep_blank_values=True)
        if len(options) != 1 or options[0][0] != "sslmode":
            raise ValueError("DECISION_LEDGER_DATABASE_URL supports only the sslmode option")
        sslmode = options[0][1]
        if sslmode not in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}:
            raise ValueError("DECISION_LEDGER_DATABASE_URL has an invalid sslmode")

    name = database.path.removeprefix("/")
    if (
        database.scheme not in {"postgres", "postgresql"} or not database.hostname
        or not database.username or not name or "/" in name or database.fragment
    ):
        raise ValueError("DECISION_LEDGER_DATABASE_URL must be a PostgreSQL URL with a user, host and database")

    host = database.hostname
    if ":" in host:
        host = f"[{host}]"
    # The Rust relational adapter rebuilds its URL from DB_* values. Pass the
    # original URL directly to the other adapters and decode DB_* exactly once.
    ollama = LLM_ENDPOINT.removesuffix("/v1")
    return {
        **{name: os.environ[name] for name in ("PATH", "HOME", "TMPDIR", "SSL_CERT_FILE", "SSL_CERT_DIR")
           if name in os.environ},
        "COGNEE_DISABLE_DOTENV": "1",
        "DB_PROVIDER": "postgres",
        "DATABASE_URL": dsn,
        "DB_HOST": host,
        "DB_PORT": str(database.port or 5432),
        "DB_NAME": unquote(name, errors="strict"),
        "DB_USERNAME": unquote(database.username, errors="strict"),
        "DB_PASSWORD": unquote(database.password or "", errors="strict"),
        "DB_SSLMODE": sslmode,
        "GRAPH_DATABASE_PROVIDER": "postgres",
        "GRAPH_DATABASE_URL": dsn,
        "VECTOR_DB_PROVIDER": "pgvector",
        "VECTOR_DB_URL": dsn,
        "ENABLE_BACKEND_ACCESS_CONTROL": "false",
        "TELEMETRY_DISABLED": "1",
        "COGNEE_DATA_ROOT_DIRECTORY": str(STATE_HOME / "native" / "data"),
        "COGNEE_SYSTEM_ROOT_DIRECTORY": str(STATE_HOME / "native" / "system"),
        "LLM_PROVIDER": "ollama",
        "LLM_MODEL": LLM_MODEL,
        "LLM_API_KEY": os.environ.get("LLM_API_KEY", "ollama"),
        "LLM_ENDPOINT": ollama + "/v1",
        "LLM_STRUCTURED_OUTPUT_MODE": os.environ.get("LLM_STRUCTURED_OUTPUT_MODE", "json_schema"),
        "EMBEDDING_PROVIDER": "ollama",
        "EMBEDDING_MODEL": os.environ.get("EMBEDDING_MODEL", "embeddinggemma:latest"),
        "EMBEDDING_ENDPOINT": os.environ.get("EMBEDDING_ENDPOINT", ollama + "/api/embed"),
        "EMBEDDING_DIMENSIONS": os.environ.get("EMBEDDING_DIMENSIONS", "768"),
        "EMBEDDING_MAX_COMPLETION_TOKENS": os.environ.get("EMBEDDING_MAX_COMPLETION_TOKENS", "1024"),
    }


async def _request(payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    async with asyncio.timeout(timeout):
        process = await asyncio.create_subprocess_exec(
            str(COGNEE_BIN),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env=bridge_environment(DATABASE_URL),
        )
        try:
            assert process.stdin is not None and process.stdout is not None
            process.stdin.write(json.dumps(payload).encode())
            await process.stdin.drain()
            process.stdin.close()
            try:
                await process.stdout.readexactly(BRIDGE_RESPONSE_LIMIT + 1)
            except asyncio.IncompleteReadError as eof:
                data = eof.partial
            else:
                raise ValueError("Native Cognee response exceeds the size limit")
            if await process.wait() != 0:
                raise RuntimeError("Native Cognee process failed")
        finally:
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    process.kill()
                # Drain the pipe before waiting so a paused stream cannot
                # hold the subprocess transport open after termination.
                if process.stdout is not None:
                    await process.stdout.read()
                await process.wait()
    response = json.loads(data)
    if not isinstance(response, dict):
        raise ValueError("Native Cognee response must be an object")
    return response


async def index_sources(dataset: str, paths: list[str]) -> None:
    response = await _request({"operation": "index", "dataset": dataset, "paths": paths}, 240)
    if response.get("status") != "completed":
        raise RuntimeError("Native Cognee graph build incomplete")


async def recall_passages(dataset: str, question: str) -> list[str]:
    response = await _request({"operation": "recall", "dataset": dataset, "question": question}, 75)
    passages = response.get("passages")
    if not isinstance(passages, list) or not all(isinstance(passage, str) for passage in passages):
        raise ValueError("Native Cognee response contains invalid passages")
    return passages
