"""Combines confirmed static findings with clearly labelled AI suggestions."""

from typing import Literal

from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import UpstreamError
from app.llm.client import LLM, parse_json_object
from app.llm.prompts import REVIEW_SYSTEM, fence


class AIFinding(BaseModel):
    category: Literal["bug", "security", "performance", "quality"]
    severity: Literal["high", "medium", "low"]
    line: int
    title: str
    explanation: str
    suggestion: str | None = None


def ai_review(files: dict[str, str], llm: LLM, settings: Settings) -> tuple[list[dict], str]:
    findings: list[dict] = []
    failed = truncated = 0
    for path, content in files.items():
        lines = content.split("\n")
        numbered, size = [], 0
        for number, line in enumerate(lines, start=1):
            size += len(line) + 8
            if size > settings.max_context_chars:
                truncated += 1
                break
            numbered.append(f"{number}: {line}")
        try:
            reply = llm.complete(
                REVIEW_SYSTEM, fence([(path, "\n".join(numbered))]), json_mode=True
            )
            items = parse_json_object(reply).get("findings", [])
        except UpstreamError:
            failed += 1
            continue
        for item in items if isinstance(items, list) else []:
            try:
                finding = AIFinding.model_validate(item)
            except ValidationError:
                continue
            if 1 <= finding.line <= len(numbered):  # drop references to lines never shown
                findings.append(
                    {"origin": "ai", "tool": "llm", "rule": None, "path": path}
                    | finding.model_dump()
                )
    status = "failed" if failed == len(files) else "ok"
    if 0 < failed < len(files):
        status = f"partial: {failed} file(s) failed"
    if truncated:
        status += f" ({truncated} large file(s) only partly reviewed)"
    return findings, status
