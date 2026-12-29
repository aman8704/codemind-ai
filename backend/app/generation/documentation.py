"""Documentation: factual parts are generated from analysis; prose comes from the LLM."""

import ast

from app.core.config import Settings
from app.core.errors import AppError, LLMNotConfiguredError
from app.llm.client import LLM
from app.llm.prompts import DOCS_SYSTEM, fence
from app.parsing.parser import extract_symbols

AI_NOTE = "\n\n---\n_Sections written by an AI model can be wrong. Check them against the code._\n"
TITLES = {
    "readme": "README",
    "api": "API documentation",
    "code": "Function and class documentation",
    "architecture": "Architecture",
    "onboarding": "Developer onboarding guide",
}


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _api(facts: dict) -> str:
    if not facts["endpoints"]:
        return "No HTTP endpoints were detected by static analysis."
    rows = [
        f"| {e['method']} | `{_cell(e['route'])}` | `{_cell(e['path'])}:{e['line']}` |"
        for e in facts["endpoints"]
    ]
    return (
        "Routes as declared in decorators or router calls; router prefixes are not expanded.\n\n"
        "| Method | Route | Defined in |\n|---|---|---|\n" + "\n".join(rows)
    )


def _architecture(facts: dict) -> str:
    def bullets(items: list[str]) -> str:
        return "\n".join(f"- {i}" for i in items) or "- None detected"

    return "\n\n".join(
        [
            "## Dependency diagram\n\n```mermaid\n" + facts["diagram"] + "\n```",
            "## Entry points\n\n" + bullets([f"`{p}`" for p in facts["entry_points"]]),
            "## Modules\n\n"
            + bullets([f"`{m['name']}` ({m['files']} files)" for m in facts["modules"]]),
            "## Most imported files\n\n"
            + bullets(
                [f"`{f['path']}` ({f['imported_by']} importers)" for f in facts["important_files"]]
            ),
            "## Database models\n\n"
            + bullets([f"`{m['name']}` in `{m['path']}`" for m in facts["database_models"]]),
        ]
    )


def _code_reference(path: str, language: str | None, content: str) -> str:
    docstrings: dict[int, str] = {}
    if language == "python":
        try:
            for node in ast.walk(ast.parse(content)):
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                    docstrings[node.lineno] = ast.get_docstring(node) or ""
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            pass
    lines = content.split("\n")
    parts = []
    for symbol in extract_symbols(content, language):
        body = lines[symbol.start_line - 1 : symbol.end_line]
        offset = next((i for i, line in enumerate(body) if not line.lstrip().startswith("@")), 0)
        doc = docstrings.get(symbol.start_line + offset, "")
        parts.append(
            f"### `{symbol.qualified_name}` ({symbol.kind}, line {symbol.start_line})\n\n"
            f"```{language}\n{body[offset].strip()}\n```\n\n{doc or '_No docstring._'}"
        )
    return f"## `{path}`\n\n" + ("\n\n".join(parts) or "No functions or classes found.")


def _context(files: list[tuple[str, str | None, str]], facts: dict, budget: int) -> str:
    def priority(item) -> tuple:
        path = item[0]
        name = path.rsplit("/", 1)[-1].lower()
        manifest = name in ("readme.md", "pyproject.toml", "package.json", "dockerfile",
                            "requirements.txt", "go.mod", "cargo.toml")  # fmt: skip
        return (not manifest, path not in facts["entry_points"], path.count("/"), path)

    summary = _architecture(facts) + "\n\n" + _api(facts)
    sources = [("static analysis summary", summary[: budget // 3])]
    used = len(sources[0][1])
    for path, _, content in sorted(files, key=priority):
        if used >= budget:
            break
        piece = content[: min(budget // 5, budget - used)]
        sources.append((path, piece))
        used += len(piece)
    return fence(sources)


def generate_document(
    kind: str,
    name: str,
    files: list[tuple[str, str | None, str]],
    facts: dict,
    path: str | None,
    llm: LLM,
    settings: Settings,
) -> tuple[str, str, bool]:
    """Returns (title, markdown, ai_generated)."""
    title = f"{TITLES[kind]}: {name}"
    heading = f"# {title}\n\n"

    if kind == "code":
        match = next((f for f in files if f[0] == path), None)
        if match is None:
            raise AppError("Choose a file to document")
        reference = _code_reference(*match)
        if not llm.configured:
            return title, heading + reference, False
        prose = llm.complete(
            DOCS_SYSTEM,
            fence([(match[0], match[2][: settings.max_context_chars])])
            + "\n\nExplain each function and class: purpose, parameters, return value, errors.",
        )
        return title, f"{heading}{reference}\n\n## Explanation\n\n{prose}{AI_NOTE}", True

    if kind in ("api", "architecture"):
        factual = _api(facts) if kind == "api" else _architecture(facts)
        if not llm.configured:
            return title, heading + factual, False
        ask = (
            "Describe these HTTP endpoints: purpose, inputs and responses."
            if kind == "api"
            else "Explain the architecture: responsibilities of each part and how data flows."
        )
        prose = llm.complete(
            DOCS_SYSTEM, f"{_context(files, facts, settings.max_context_chars)}\n\n{ask}"
        )
        return title, f"{heading}{factual}\n\n## Explanation\n\n{prose}{AI_NOTE}", True

    if not llm.configured:
        raise LLMNotConfiguredError()
    ask = {
        "readme": "Write a README.md: what it does, features, setup, usage, project layout.",
        "onboarding": "Write an onboarding guide for a new developer: setup, where to start "
        "reading, key modules, how to make a change.",
    }[kind]
    prose = llm.complete(
        DOCS_SYSTEM, f"{_context(files, facts, settings.max_context_chars)}\n\n{ask}"
    )
    return title, prose + AI_NOTE, True
