import hashlib
import io
import re
import tarfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import LLMNotConfiguredError
from app.db import models  # noqa: F401
from app.db.base import Base
from app.ingestion.github import RepoInfo
from app.main import create_app

SAMPLE_REPO = {
    "README.md": "# Shop\nA tiny shop API.\n",
    "app/__init__.py": "",
    "app/auth.py": (
        "import hashlib\n\n\n"
        "def login(username, password):\n"
        '    """Check the password and return a session token."""\n'
        "    return hashlib.md5(password.encode()).hexdigest()\n"
    ),
    "app/main.py": (
        "from fastapi import FastAPI\n\nfrom app.auth import login\n\napp = FastAPI()\n\n\n"
        '@app.post("/login")\ndef login_route(username: str, password: str):\n'
        "    return login(username, password)\n"
    ),
    "app/models.py": "class User(Base):\n    __tablename__ = 'users'\n",
    "node_modules/x/index.js": "ignored",
    ".env": "SECRET=1",
    "logo.png": "png",
}


def make_tarball(destination: Path, files: dict[str, str]) -> None:
    with tarfile.open(destination, "w:gz") as tar:
        for path, content in files.items():
            data = content.encode()
            info = tarfile.TarInfo(f"octo-shop-abc/{path}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


class FakeGitHub:
    def __init__(self) -> None:
        self.files = dict(SAMPLE_REPO)

    def get_info(self, repo) -> RepoInfo:
        return RepoInfo("A shop", "main", "a" * 40, {"Python": 100})

    def download_tarball(self, repo, sha, destination, max_bytes) -> None:
        make_tarball(destination, self.files)


class FakeEmbedder:
    """Deterministic bag-of-words vectors: no model download, still meaningful ranking."""

    model_name = "fake-hashing"

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        vectors = []
        for text in texts:
            vector = [0.0] * 128
            for word in re.findall(r"[a-z]+", text.lower()):
                vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % 128] += 1
            norm = sum(v * v for v in vector) ** 0.5 or 1
            vectors.append([v / norm for v in vector])
        return vectors


class FakeLLM:
    def __init__(self) -> None:
        self.configured = True
        self.reply = "`login` hashes the password [1] [99]."
        self.prompts: list[tuple[str, str]] = []

    def complete(self, system: str, user: str, *, json_mode: bool = False) -> str:
        if not self.configured:
            raise LLMNotConfiguredError()
        self.prompts.append((system, user))
        return self.reply


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    # _env_file=None keeps the developer's real .env out of tests.
    return Settings(
        _env_file=None,
        environment="test",
        database_url="sqlite://",
        max_request_bytes=2_000,
        rate_limit_per_minute=1_000,
        data_dir=tmp_path,
    )


@pytest.fixture
def fakes() -> dict:
    return {"github": FakeGitHub(), "embedder": FakeEmbedder(), "llm": FakeLLM()}


@pytest.fixture
def app(settings: Settings, fakes: dict) -> Iterator[FastAPI]:
    application = create_app(settings, inline_jobs=True, **fakes)
    Base.metadata.create_all(application.state.engine)
    yield application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def session(app: FastAPI) -> Iterator[Session]:
    with app.state.session_factory() as db_session:
        yield db_session


@pytest.fixture
def repo_url(client: TestClient) -> str:
    response = client.post(
        "/api/repositories/analyze", json={"url": "https://github.com/octo/shop"}
    )
    assert response.status_code == 202, response.text
    return f"/api/repositories/{response.json()['repository']['id']}"
