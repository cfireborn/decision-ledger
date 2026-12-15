"""FastAPI entry point for the Decision Ledger phase-one prototype.

Run from the repository root with:

    uvicorn decision_ledger.app:app --reload
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

# This import configures local state and model defaults before Cognee is imported.
from .config import DATASET_NAME, REPO_ROOT, STATE_HOME, STATUS_PATH
from . import config as _config

_config.configure_environment()

import cognee  # noqa: E402
from cognee.modules.search.types import SearchType  # noqa: E402


LOGGER = logging.getLogger("decision_ledger")
STATIC_DIR = Path(__file__).parent / "static"
QUESTION_PRESET = "Why are Atlas report exports queued, and what would make us reconsider?"
SYSTEM_PROMPT = """You answer questions using only the retrieved Decision Ledger graph.
Distinguish directly supported evidence from missing evidence. If the graph does not
support a claim, say that the evidence is missing instead of guessing. Name the source
IDs when they are present in the retrieved context. Be concise and explain decisions,
alternatives, and reconsideration conditions separately when the evidence supports them.
"""

ALLOWED_SOURCES: dict[str, Path] = {
    "DEC-014": REPO_ROOT / "data" / "DEC-014-export-design.md",
    "OPS-208": REPO_ROOT / "data" / "OPS-208-export-timeout.md",
}

_memory_lock = asyncio.Lock()
_status: dict[str, Any] = {
    "state": "empty",
    "operation": None,
    "source_ids": [],
    "updated_at": None,
    "last_error": None,
}


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_ids: list[str] = Field(default_factory=lambda: list(ALLOWED_SOURCES), min_length=1)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_status() -> None:
    if not STATUS_PATH.exists():
        return
    try:
        persisted = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(persisted, dict):
        return
    source_ids = persisted.get("source_ids")
    if not isinstance(source_ids, list) or not all(item in ALLOWED_SOURCES for item in source_ids):
        return
    _status.update(
        {
            "state": "ready" if source_ids else "empty",
            "operation": None,
            "source_ids": source_ids,
            "updated_at": persisted.get("updated_at"),
            "last_error": None,
        }
    )


def _persist_status() -> None:
    payload = {
        "source_ids": _status["source_ids"],
        "updated_at": _status["updated_at"],
    }
    temporary_path = STATUS_PATH.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary_path.replace(STATUS_PATH)


def _set_status(
    state: str,
    *,
    operation: str | None,
    source_ids: list[str] | None = None,
    last_error: str | None = None,
) -> dict[str, Any]:
    if source_ids is not None:
        _status["source_ids"] = list(source_ids)
    _status.update(
        {
            "state": state,
            "operation": operation,
            "updated_at": _now(),
            "last_error": last_error,
        }
    )
    if state == "ready":
        _persist_status()
    return dict(_status)


def _safe_backend_error(operation: str) -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={
            "code": "backend_unavailable",
            "state": "error",
            "operation": operation,
            "retryable": True,
            "message": (
                "The local Cognee backend could not complete this operation. "
                "Check the local Ollama/Cognee services, then retry."
            ),
        },
    )


def _model_to_dict(value: Any) -> dict[str, Any]:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        return {"text": value}
    return {"text": str(value)}


def _source_id(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    match = re.search(r"\b(?:DEC|OPS)-\d+\b", value)
    return match.group(0) if match else None


def _evidence_descriptors(results: list[Any]) -> list[dict[str, Any]]:
    allowed_keys = (
        "kind",
        "artifact_id",
        "role",
        "source_ref_key",
        "data_id",
        "chunk_id",
        "chunk_index",
        "document_name",
        "source_node_id",
        "target_node_id",
        "relationship_name",
        "assertion_id",
        "label",
        "rank",
        "score",
    )
    descriptors: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for result in results:
        item = _model_to_dict(result)
        containers = [item.get("metadata"), item.get("raw")]
        for container in containers:
            if not isinstance(container, dict):
                continue
            references = container.get("evidence")
            if not isinstance(references, list):
                continue
            for reference in references:
                if not isinstance(reference, dict):
                    continue
                descriptor = {
                    key: reference[key]
                    for key in allowed_keys
                    if key in reference and reference[key] is not None
                }
                if not descriptor:
                    continue
                identifier = _source_id(
                    " ".join(
                        str(descriptor.get(key, ""))
                        for key in ("document_name", "source_ref_key", "label", "artifact_id")
                    )
                )
                if identifier:
                    descriptor["source_id"] = identifier
                dedupe_key = tuple(sorted((key, str(value)) for key, value in descriptor.items()))
                if dedupe_key not in seen:
                    seen.add(dedupe_key)
                    descriptors.append(descriptor)
    return descriptors


def _answer_payload(results: list[Any]) -> dict[str, Any]:
    answer_parts: list[str] = []
    memory_markers: list[dict[str, Any]] = []
    for result in results:
        item = _model_to_dict(result)
        if item.get("source") == "graph":
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                answer_parts.append(text.strip())
        if item.get("source") == "system":
            memory_markers.append(item)

    evidence = _evidence_descriptors(results)
    answer = "\n\n".join(answer_parts).strip()
    if answer:
        return {"state": "ready", "answer": answer, "evidence": evidence}

    datapoint_count = max(
        (marker.get("datapoint_count", 0) for marker in memory_markers if isinstance(marker, dict)),
        default=0,
    )
    if datapoint_count == 0 or memory_markers:
        return {
            "state": "no_memory",
            "answer": None,
            "evidence": evidence,
            "message": "Cognee has no usable graph memory for this question yet.",
        }
    return {
        "state": "no_evidence",
        "answer": None,
        "evidence": evidence,
        "message": "The graph returned no answer supported by the available sources.",
    }


_load_status()

app = FastAPI(title="Decision Ledger", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", response_class=FileResponse)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html")


@app.get("/api/status")
async def status() -> dict[str, Any]:
    return {
        **_status,
        "dataset_name": DATASET_NAME,
        "ready_for_questions": bool(_status["source_ids"])
        and _status["state"] not in {"building"},
    }


@app.post("/api/ingest")
async def ingest(request: IngestRequest) -> dict[str, Any]:
    source_ids = list(dict.fromkeys(request.source_ids))
    unknown_ids = [source_id for source_id in source_ids if source_id not in ALLOWED_SOURCES]
    if unknown_ids:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "source_not_allowlisted",
                "message": "Choose one or both of the allowlisted sample source IDs.",
                "source_ids": list(ALLOWED_SOURCES),
            },
        )
    fixture_paths = [ALLOWED_SOURCES[source_id] for source_id in source_ids]
    if any(not path.is_file() for path in fixture_paths):
        raise HTTPException(
            status_code=500,
            detail={
                "code": "fixture_missing",
                "message": "An allowlisted sample fixture is missing from the repository.",
            },
        )

    async with _memory_lock:
        _set_status("building", operation="ingest", source_ids=source_ids)
        try:
            await cognee.remember(
                [str(path) for path in fixture_paths],
                dataset_name=DATASET_NAME,
                self_improvement=False,
            )
        except Exception as error:  # backend details must not cross the API boundary
            LOGGER.warning("Cognee remember failed during ingest (%s)", type(error).__name__)
            _set_status(
                "error",
                operation="ingest",
                source_ids=[],
                last_error="The local Cognee backend could not build memory. Retry the load.",
            )
            raise _safe_backend_error("ingest") from None
        _set_status("ready", operation="ingest", source_ids=source_ids)

    return {
        "state": "ready",
        "dataset_name": DATASET_NAME,
        "source_ids": source_ids,
        "message": "Selected samples were sent to Cognee and the memory build completed.",
    }


@app.post("/api/ask")
async def ask(request: AskRequest) -> dict[str, Any]:
    question = request.question.strip()
    if not question:
        raise HTTPException(
            status_code=422,
            detail={"code": "empty_question", "message": "Enter a question before asking."},
        )
    if _status["state"] == "building":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "memory_building",
                "state": "building",
                "retryable": True,
                "message": "Memory is still building. Retry after the status becomes ready.",
            },
        )
    if not _status["source_ids"]:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "no_memory",
                "state": "no_memory",
                "retryable": False,
                "message": "Load one or both sample sources before asking a question.",
            },
        )

    async with _memory_lock:
        try:
            results = await cognee.recall(
                question,
                query_type=SearchType.GRAPH_COMPLETION,
                datasets=[DATASET_NAME],
                scope="graph",
                include_references=True,
                system_prompt=SYSTEM_PROMPT,
            )
        except Exception as error:  # do not expose backend messages or tracebacks
            LOGGER.warning("Cognee recall failed (%s)", type(error).__name__)
            _set_status(
                "error",
                operation="ask",
                last_error="The local Cognee backend could not answer. Retry the question.",
            )
            raise _safe_backend_error("ask") from None

    payload = _answer_payload(results)
    return {
        **payload,
        "question": question,
        "dataset_name": DATASET_NAME,
        "source_ids": list(_status["source_ids"]),
    }
