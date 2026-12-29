"""pytest generation for one Python function or class. Output is shown for review, not run."""

import ast
import re

from app.core.config import Settings
from app.core.errors import AppError, UpstreamError
from app.llm.client import LLM
from app.llm.prompts import TESTS_SYSTEM, fence
from app.parsing.parser import extract_symbols


class UnusableReply(UpstreamError):
    pass


def module_path(path: str) -> str:
    parts = path.removesuffix(".py").split("/")
    if parts[0] == "src" and len(parts) > 1:
        parts = parts[1:]
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def generate_tests(
    path: str, content: str, symbol_name: str, llm: LLM, settings: Settings
) -> tuple[str, str]:
    """Returns (test_code, notes)."""
    if not path.endswith(".py"):
        raise AppError("Test generation currently supports Python files only")
    symbol = next(
        (s for s in extract_symbols(content, "python") if s.qualified_name == symbol_name), None
    )
    if symbol is None:
        raise AppError("That function or class does not exist in this file")
    lines = content.split("\n")
    target = "\n".join(lines[symbol.start_line - 1 : symbol.end_line])
    budget = settings.max_context_chars
    prompt = (
        fence(
            [
                (f"{path} (whole file)", content[: budget // 2]),
                (symbol_name, target[: budget // 2]),
            ]
        )
        + f"\n\nModule path: {module_path(path)}\nWrite tests for `{symbol_name}`, "
        "including edge cases and error cases."
    )  # fmt: skip
    try:
        return _parse_reply(llm.complete(TESTS_SYSTEM, prompt))
    except UnusableReply as error:
        # Small models often slip once; say what was wrong and try one more time.
        retry = f"{prompt}\n\nYour previous reply was unusable: {error.message} Fix that."
        return _parse_reply(llm.complete(TESTS_SYSTEM, retry))


def _parse_reply(reply: str) -> tuple[str, str]:
    blocks = re.findall(r"```[\w+-]*[ \t]*\n(.*?)```", reply, re.DOTALL)
    if not blocks:
        raise UnusableReply("The LLM did not return a code block.")
    code = max(blocks, key=lambda b: b.count("def test_")).strip() + "\n"
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        raise UnusableReply("The generated tests are not valid Python.") from error
    if not any(
        isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name.startswith("test_")
        for n in ast.walk(tree)
    ):
        raise UnusableReply("The LLM did not generate any test functions.")
    return code, reply.rsplit("```", 1)[-1].strip()
