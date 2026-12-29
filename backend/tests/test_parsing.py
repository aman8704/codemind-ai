import uuid

from app.embeddings.embedder import SentenceTransformerEmbedder
from app.parsing.chunker import MAX_LINES, chunk_file
from app.parsing.parser import extract_symbols
from app.vectorstore.chroma import VectorStore
from tests.conftest import FakeEmbedder

PYTHON = """import os


@decorator
def top():
    return 1


class Service:
    def run(self):
        return top()
"""


def test_python_symbols() -> None:
    symbols = extract_symbols(PYTHON, "python")

    assert [(s.qualified_name, s.kind, s.start_line) for s in symbols] == [
        ("top", "function", 4),
        ("Service", "class", 9),
        ("Service.run", "method", 10),
    ]


def test_typescript_symbols() -> None:
    code = "export const add = (a: number) => a;\nexport class Box { open() {} }\n"

    names = [s.qualified_name for s in extract_symbols(code, "typescript")]

    assert names == ["add", "Box", "Box.open"]


def test_chunks_keep_metadata_and_cover_module_code() -> None:
    chunks = chunk_file("svc.py", PYTHON, "python")

    assert [(c.kind, c.symbol, c.start_line, c.end_line) for c in chunks] == [
        ("module", "", 1, 3),
        ("function", "top", 4, 6),
        ("class", "Service", 9, 11),
    ]


def test_large_class_is_split_by_method_and_long_files_are_windowed() -> None:
    methods = "".join(f"    def m{i}(self):\n" + "        x = 1\n" * 20 for i in range(4))
    chunks = chunk_file("big.py", "class Big:\n" + methods, "python")
    assert [c.symbol for c in chunks] == ["Big", "Big.m0", "Big.m1", "Big.m2", "Big.m3"]

    text = chunk_file("notes.txt", "line\n" * 500, None)
    assert all(c.end_line - c.start_line < MAX_LINES for c in text)
    assert text[-1].end_line == 500


def test_vector_search_ranks_and_replaces(tmp_path) -> None:
    store, embedder, repo = VectorStore(tmp_path, "fake"), FakeEmbedder(), uuid.uuid4()
    for path, text in {"auth.py": "login password token", "math.py": "sum numbers"}.items():
        chunks = chunk_file(path, text, None)
        store.replace_file(repo, path, chunks, embedder.embed([c.content for c in chunks]))

    results = store.query(repo, embedder.embed(["password login"])[0], 5)
    assert results[0][0].path == "auth.py"
    assert results[0][1] > results[1][1]

    store.replace_file(repo, "auth.py", [], [])
    assert [c.path for c, _ in store.query(repo, embedder.embed(["login"])[0], 5)] == ["math.py"]
    store.delete_repository(repo)
    assert store.query(repo, embedder.embed(["sum"])[0], 5) == []


def test_sentence_transformer_embedder_passes_safe_options(monkeypatch) -> None:
    import sentence_transformers

    class Model:
        def __init__(self, name, trust_remote_code):
            assert (name, trust_remote_code) == ("m", False)

        def encode(self, texts, **options):
            assert options["normalize_embeddings"] is True
            import numpy

            return numpy.ones((len(texts), 3))

    monkeypatch.setattr(sentence_transformers, "SentenceTransformer", Model)

    assert SentenceTransformerEmbedder("m").embed(["a", "b"]) == [[1.0] * 3] * 2


def test_kotlin_symbols_and_dependencies():
    from app.analysis.architecture import analyze_architecture
    from app.parsing.parser import extract_symbols

    user = "package a.data\n\nobject Users {\n    fun load(): Int {\n        return 1\n    }\n}\n"
    main = "package a.ui\n\nimport a.data.Users\n\nclass MainActivity {\n    fun show() {}\n}\n"
    assert [s.qualified_name for s in extract_symbols(user, "kotlin")] == ["Users", "Users.load"]
    facts = analyze_architecture(
        [("data/Users.kt", "kotlin", user), ("ui/MainActivity.kt", "kotlin", main)]
    )
    assert facts["dependencies"] == [{"source": "ui", "target": "data", "imports": 1}]
    assert facts["entry_points"] == ["ui/MainActivity.kt"]
