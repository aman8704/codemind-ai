"""Splits files into retrieval chunks along function, class and module boundaries."""

from dataclasses import dataclass

from app.parsing.parser import Symbol, extract_symbols

# Bump to force re-indexing when chunking logic changes.
CHUNKER_VERSION = "2"
MAX_LINES = 60
OVERLAP = 8
MAX_CHARS = 4_000


@dataclass(frozen=True)
class Chunk:
    path: str
    start_line: int
    end_line: int
    kind: str
    symbol: str
    class_name: str
    content: str


def _windows(start: int, end: int) -> list[tuple[int, int]]:
    spans = []
    while True:
        stop = min(end, start + MAX_LINES - 1)
        spans.append((start, stop))
        if stop == end:
            return spans
        start = stop - OVERLAP + 1


def chunk_file(path: str, content: str, language: str | None) -> list[Chunk]:
    lines = content.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        return []

    chunks: list[Chunk] = []
    covered = [False] * len(lines)

    def add(start: int, end: int, kind: str, symbol: str = "", class_name: str = "") -> None:
        for low, high in _windows(start, end):
            text = "\n".join(lines[low - 1 : high])[:MAX_CHARS]
            if text.strip():
                chunks.append(Chunk(path, low, high, kind, symbol, class_name, text))

    def cover(symbol: Symbol) -> None:
        for index in range(symbol.start_line - 1, min(symbol.end_line, len(lines))):
            covered[index] = True

    symbols = extract_symbols(content, language)
    for symbol in symbols:
        if covered[symbol.start_line - 1]:
            continue  # already part of an enclosing chunk
        end = min(symbol.end_line, len(lines))
        size = end - symbol.start_line + 1
        if symbol.kind == "class" and size > MAX_LINES:
            members = [
                s
                for s in symbols
                if s.kind == "method"
                and symbol.start_line < s.start_line <= end
                and s.class_name == symbol.name
            ]
            if members:
                header_end = max(symbol.start_line, members[0].start_line - 1)
                add(symbol.start_line, header_end, "class", symbol.qualified_name, symbol.name)
                for index in range(symbol.start_line - 1, header_end):
                    covered[index] = True
                continue  # methods are chunked individually
        add(symbol.start_line, end, symbol.kind, symbol.qualified_name, symbol.class_name or (
            symbol.name if symbol.kind == "class" else ""
        ))  # fmt: skip
        cover(symbol)

    # Whatever no symbol claimed: imports, constants, scripts, docs, unsupported languages.
    start = None
    for number, taken in enumerate([*covered, True], start=1):
        if not taken and start is None:
            start = number
        elif taken and start is not None:
            add(start, number - 1, "module")
            start = None

    return sorted(chunks, key=lambda c: (c.start_line, c.end_line))
