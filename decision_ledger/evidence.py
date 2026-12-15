"""Build answers from passages returned by Cognee's graph retriever."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field


NODE_CONTENT = re.compile(r"__node_content_start__\s*(.*?)\s*__node_content_end__", re.DOTALL)
SOURCE_LINE = re.compile(r"^Source ID:\s*([A-Z]+-[A-Z0-9]+)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Passage:
    source_id: str
    text: str


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    quote: str = Field(min_length=12, max_length=700)


class AnswerSelections(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Selection | None
    rationale: Selection | None
    operational_evidence: Selection | None
    reconsideration: Selection | None


SECTIONS = {
    "decision": "Decision",
    "rationale": "Rationale",
    "operational_evidence": "Operational evidence",
    "reconsideration": "Reconsideration condition",
}


def graph_passages(contexts: Iterable[str], sources: Mapping[str, object]) -> list[Passage]:
    # Legacy Python Cognee puts the original question outside the node markers.
    texts = (text for context in contexts for text in NODE_CONTENT.findall(context))
    return source_passages(texts, sources)


def source_passages(texts: Iterable[str], sources: Mapping[str, object]) -> list[Passage]:
    passages = []
    seen = set()
    for text in texts:
        source_ids = SOURCE_LINE.findall(text)
        if len(source_ids) == 1 and source_ids[0] in sources and text not in seen:
            passages.append(Passage(source_ids[0], text))
            seen.add(text)
    return passages


def _space(text: str) -> str:
    return " ".join(text.split())


def validated_quotes(selections: AnswerSelections, passages: list[Passage]) -> list[dict[str, str]]:
    verified = []
    for key, label in SECTIONS.items():
        selection = getattr(selections, key)
        if selection is None:
            continue
        quote = _space(selection.quote)
        if len(quote) < 12:
            continue
        for passage in passages:
            if selection.source_id != passage.source_id or quote not in _space(passage.text):
                continue
            if key == "reconsideration":
                # A reference to a missing condition does not support a condition.
                condition_lines = (
                    line.partition(":")[2]
                    for line in passage.text.splitlines()
                    if line.startswith("Reconsideration condition:")
                )
                condition_quote = quote.removeprefix("Reconsideration condition: ").strip()
                if not any(condition_quote == _space(line) for line in condition_lines):
                    continue
            verified.append({"section": label, "source_id": selection.source_id, "quote": quote})
            break
    return verified
