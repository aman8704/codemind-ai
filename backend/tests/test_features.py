import io
import json
import tarfile
from pathlib import Path

import httpx2
import pytest
from pydantic import ValidationError

from app.analysis.static import run_static_analysis, write_files
from app.core.config import Settings
from app.core.errors import UpstreamError
from app.llm.client import OpenAICompatibleLLM
from app.sandbox.runner import build_archive, docker_command
from app.services.indexing import Indexer


def test_analyze_indexes_repository(client, repo_url) -> None:
    repository = client.get(repo_url).json()
    status = client.get(f"{repo_url}/status").json()

    assert repository["status"] == "ready"
    assert repository["file_count"] == 5
    assert status["job"]["status"] == "completed"
    assert status["job"]["processed_files"] == 5
    paths = [f["path"] for f in client.get(f"{repo_url}/files").json()]
    assert ".env" not in paths and "app/auth.py" in paths


def test_reanalysis_only_indexes_changes(client, repo_url, fakes) -> None:
    again = {"url": "https://github.com/octo/shop"}
    before = fakes["embedder"].calls
    client.post("/api/repositories/analyze", json=again)
    assert fakes["embedder"].calls == before

    fakes["github"].files["app/auth.py"] = "def logout():\n    pass\n"
    del fakes["github"].files["app/models.py"]
    job = client.post("/api/repositories/analyze", json=again).json()["job"]

    assert job["total_files"] == 1
    paths = [f["path"] for f in client.get(f"{repo_url}/files").json()]
    assert "app/models.py" not in paths


def test_ingestion_failure_is_recorded(client, fakes) -> None:
    def fail(repo):
        raise UpstreamError("GitHub rate limit reached.")

    fakes["github"].get_info = fail
    body = client.post("/api/repositories/analyze", json={"url": "https://github.com/a/b"}).json()

    assert body["repository"]["status"] == "failed"
    assert "rate limit" in body["repository"]["error_message"]
    chat = client.post(
        f"/api/repositories/{body['repository']['id']}/chat", json={"question": "hi"}
    )
    assert chat.status_code == 409


def test_interrupted_jobs_are_marked_failed(app, client, repo_url, session) -> None:
    from app.db.models import IndexingJob, JobStatus

    job = session.query(IndexingJob).one()
    job.status = JobStatus.RUNNING
    session.commit()
    indexer: Indexer = app.state.services.indexer

    indexer.recover_interrupted()

    assert client.get(f"{repo_url}/status").json()["job"]["status"] == "failed"


def test_chat_returns_verified_sources(client, repo_url, fakes) -> None:
    body = client.post(f"{repo_url}/chat", json={"question": "Explain the login function"}).json()

    assert "[99]" not in body["answer"] and "[1]" in body["answer"]
    cited = [s for s in body["sources"] if s["cited"]]
    assert cited[0]["path"].startswith("app/") and cited[0]["start_line"] >= 1
    system, prompt = fakes["llm"].prompts[-1]
    assert "untrusted" in system and '<source id="1"' in prompt

    follow = client.post(
        f"{repo_url}/chat", json={"question": "and where?", "session_id": body["session_id"]}
    )
    assert follow.status_code == 200
    messages = client.get(f"{repo_url}/chat/sessions/{body['session_id']}").json()
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]


def test_chat_flags_invented_identifiers(client, repo_url, fakes) -> None:
    fakes["llm"].reply = "Call `reset_password_magic` [1]."

    body = client.post(f"{repo_url}/chat", json={"question": "login password"}).json()

    assert "reset_password_magic" in body["warnings"][0]


def test_chat_without_evidence_does_not_call_llm(client, repo_url, fakes, app) -> None:
    app.state.settings.retrieval_min_score = 5

    body = client.post(f"{repo_url}/chat", json={"question": "kubernetes helm charts"}).json()

    assert "could not find enough evidence" in body["answer"]
    assert body["sources"] == [] and fakes["llm"].prompts == []


def test_review_separates_static_and_ai(client, repo_url, fakes) -> None:
    fakes["llm"].reply = json.dumps(
        {
            "findings": [
                {"category": "security", "severity": "high", "line": 6, "title": "Weak hash",
                 "explanation": "MD5 is broken", "suggestion": "Use argon2"},
                {"category": "bug", "severity": "low", "line": 999, "title": "Invented",
                 "explanation": "no such line"},
            ]
        }
    )  # fmt: skip

    body = client.post(f"{repo_url}/review", json={"paths": ["app/auth.py"]}).json()

    assert body["tools"] == {"ruff": "ok", "bandit": "ok", "semgrep": "ok", "llm": "ok"}
    origins = {(f["origin"], f["tool"]) for f in body["findings"]}
    assert {("static", "ruff"), ("static", "bandit"), ("ai", "llm")} <= origins
    assert "Invented" not in [f["title"] for f in body["findings"]]
    assert len(client.get(f"{repo_url}/reviews").json()) == 1


def test_static_analysis_ignores_suppression_comments(settings: Settings) -> None:
    findings, _ = run_static_analysis(
        {"a.py": "eval(input())  # noqa # nosec # nosemgrep\n"}, settings
    )

    assert {"ruff", "bandit", "semgrep"} <= {f["tool"] for f in findings}


def test_write_files_cannot_escape(tmp_path: Path) -> None:
    write_files(tmp_path / "root", {"../out.py": "x", "/etc/x": "x", "ok.py": "x"})

    assert not (tmp_path / "out.py").exists() and (tmp_path / "root" / "ok.py").exists()


def test_architecture(client, repo_url) -> None:
    facts = client.get(f"{repo_url}/architecture").json()

    assert facts["endpoints"][0]["route"] == "/login"
    assert facts["database_models"][0]["name"] == "User"
    assert facts["entry_points"] == ["app/main.py"]
    assert {"path": "app/auth.py", "imported_by": 1} in facts["important_files"]
    assert facts["diagram"].startswith("flowchart LR")


def test_documentation_with_and_without_llm(client, repo_url, fakes) -> None:
    fakes["llm"].configured = False
    api = client.post(f"{repo_url}/documentation", json={"kind": "api"}).json()
    assert "/login" in api["content"] and api["ai_generated"] is False
    code = client.post(
        f"{repo_url}/documentation", json={"kind": "code", "path": "app/auth.py"}
    ).json()
    assert "return a session token" in code["content"]
    readme = client.post(f"{repo_url}/documentation", json={"kind": "readme"})
    assert readme.status_code == 503

    fakes["llm"].configured, fakes["llm"].reply = True, "# Shop\nDocs"
    assert client.post(f"{repo_url}/documentation", json={"kind": "readme"}).json()["ai_generated"]


def test_generated_tests_need_approval_of_exact_code(client, repo_url, fakes) -> None:
    fakes["llm"].reply = "```python\ndef test_login():\n    assert True\n```\n- empty password"
    created = client.post(f"{repo_url}/tests", json={"path": "app/auth.py", "symbol": "login"})
    test = created.json()
    assert test["run_status"] is None and "empty password" in test["notes"]
    run = f"{repo_url}/tests/{test['id']}/run"

    assert client.post(run, json={"code_sha256": test["code_sha256"]}).status_code == 422
    assert client.post(run, json={"approved": True, "code_sha256": "0" * 64}).status_code == 404
    disabled = client.post(run, json={"approved": True, "code_sha256": test["code_sha256"]})
    assert disabled.json()["error"]["code"] == "sandbox_unavailable"


def test_sandbox_command_is_locked_down() -> None:
    command = docker_command("img", "n")
    joined = " ".join(command)

    for flag in ("--network none", "--read-only", "--cap-drop ALL", "--user 65534:65534"):
        assert flag in joined
    assert "--volume" not in command and "--mount" not in command and "-v" not in command


def test_sandbox_archive_skips_unsafe_paths() -> None:
    archive = build_archive({"../x.py": "", "/abs.py": "", "pkg/ok.py": "a = 1"}, "test code")

    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        assert tar.getnames() == ["pkg/ok.py", "test_codemind_generated.py"]


def test_unknown_symbol_and_file(client, repo_url) -> None:
    missing = client.post(f"{repo_url}/tests", json={"path": "app/auth.py", "symbol": "nope"})
    assert missing.status_code == 400
    assert (
        client.get(f"{repo_url}/files/content", params={"path": "../../etc/passwd"}).status_code
        == 404
    )


def test_delete_repository(client, repo_url) -> None:
    assert client.delete(repo_url).status_code == 204
    assert client.get(repo_url).status_code == 404


def test_token_and_rate_limit(app, client) -> None:
    from pydantic import SecretStr

    from app.core.security import RateLimiter

    app.state.settings.api_token = SecretStr("t" * 20)
    assert client.get("/api/repositories").status_code == 401
    assert client.get("/api/health").status_code == 200
    headers = {"Authorization": "Bearer " + "t" * 20}
    assert client.get("/api/repositories", headers=headers).status_code == 200

    app.state.rate_limiter = RateLimiter(1)
    body = {"url": "https://github.com/octo/shop"}
    client.post("/api/repositories/analyze", json=body, headers=headers)
    assert client.post("/api/repositories/analyze", json=body, headers=headers).status_code == 429


def test_production_requires_token() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production")


def test_llm_client(monkeypatch) -> None:
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    settings = Settings(_env_file=None, llm_model="m", llm_api_key="k")
    replies = iter(
        [
            httpx2.Response(429),
            httpx2.Response(200, json={"choices": [{"message": {"content": "hi"}}]}),
        ]
    )
    llm = OpenAICompatibleLLM(settings, httpx2.MockTransport(lambda request: next(replies)))
    assert llm.complete("s", "u") == "hi"

    bad = OpenAICompatibleLLM(settings, httpx2.MockTransport(lambda r: httpx2.Response(401)))
    with pytest.raises(UpstreamError, match="401"):
        bad.complete("s", "u")


def test_unusable_test_reply_is_retried_once(client, repo_url, fakes) -> None:
    replies = iter(["no code here", "```py\ndef test_ok():\n    pass\n```"])
    fakes["llm"].complete = lambda *args, **kwargs: next(replies)

    body = client.post(f"{repo_url}/tests", json={"path": "app/auth.py", "symbol": "login"})

    assert body.status_code == 200 and "def test_ok" in body.json()["code"]
