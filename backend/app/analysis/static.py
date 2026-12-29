"""Ruff, Bandit and Semgrep on copies of selected files. The code is parsed, never run."""

import json
import logging
import os
import shutil
import subprocess  # noqa: S404
import sys
import tempfile
from pathlib import Path

from app.core.config import Settings
from app.ingestion.filters import path_skip_reason

logger = logging.getLogger(__name__)
TOOL_TIMEOUT = 120


def _binary(name: str) -> str | None:
    # which() adds the .exe suffix on Windows.
    local = shutil.which(name, path=str(Path(sys.executable).parent))
    return local or shutil.which(name)


def write_files(root: Path, files: dict[str, str]) -> None:
    """Writes repository files under root, refusing anything that would escape it."""
    for path, content in files.items():
        target = (root / path).resolve()
        if path_skip_reason(path) == "unsafe_path" or not target.is_relative_to(root.resolve()):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def _run(command: list[str], cwd: Path) -> dict:
    # A minimal environment: analysers never see API keys or tokens.
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(cwd), "SEMGREP_SEND_METRICS": "off"}
    env["PYTHONUTF8"] = "1"
    if os.name == "nt":  # Windows cannot start programs without these
        env.update({k: os.environ[k] for k in ("SYSTEMROOT", "PATHEXT") if k in os.environ})
        env.update(USERPROFILE=str(cwd), TEMP=str(cwd), TMP=str(cwd))
    result = subprocess.run(  # noqa: S603
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=TOOL_TIMEOUT,
        check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(f"exit code {result.returncode}: {result.stderr[-500:]}")
    return json.loads(result.stdout)


def _relative(filename: str, root: Path) -> str:
    path = Path(filename)
    path = path if path.is_absolute() else root / path
    return path.resolve().relative_to(root.resolve()).as_posix()


def _finding(tool, rule, category, severity, path, line, title) -> dict:
    return {
        "origin": "static",
        "tool": tool,
        "rule": rule,
        "category": category,
        "severity": severity,
        "path": path,
        "line": line,
        "title": title,
        "explanation": title,
        "suggestion": None,
    }


def _ruff(root: Path, binary: str) -> list[dict]:
    data = _run(
        [
            binary,
            "check",
            "--isolated",
            "--no-cache",
            "--ignore-noqa",
            "--output-format=json",
            "--select=E4,E7,E9,F,B,S,PERF,SIM",
            ".",
        ],  # fmt: skip
        root,
    )
    findings = []
    for item in data:
        code = item.get("code") or "syntax"
        category = (
            "security" if code.startswith("S") and not code.startswith("SIM")
            else "performance" if code.startswith("PERF")
            else "bug" if code.startswith(("F", "B", "E9", "syntax"))
            else "quality"
        )  # fmt: skip
        severity = "medium" if category in ("security", "bug") else "low"
        findings.append(
            _finding("ruff", code, category, severity, _relative(item["filename"], root),
                     item["location"]["row"], item["message"])
        )  # fmt: skip
    return findings


def _bandit(root: Path, binary: str) -> list[dict]:
    data = _run([binary, "-r", ".", "-f", "json", "-q", "--ignore-nosec"], root)
    return [
        _finding("bandit", item["test_id"], "security", item["issue_severity"].lower(),
                 _relative(item["filename"], root), item["line_number"], item["issue_text"])
        for item in data["results"]
    ]  # fmt: skip


def _semgrep(root: Path, binary: str, config: str) -> list[dict]:
    data = _run(
        [
            binary,
            "scan",
            f"--config={config}",
            "--json",
            "--metrics=off",
            "--disable-version-check",
            "--disable-nosem",
            "--no-git-ignore",
            ".",
        ],  # fmt: skip
        root,
    )
    severity = {"ERROR": "high", "WARNING": "medium"}
    return [
        _finding("semgrep", item["check_id"].rsplit(".", 1)[-1], "security",
                 severity.get(item["extra"]["severity"], "low"), _relative(item["path"], root),
                 item["start"]["line"], item["extra"]["message"])
        for item in data["results"]
    ]  # fmt: skip


def run_static_analysis(files: dict[str, str], settings: Settings) -> tuple[list[dict], dict]:
    """Returns findings and a per-tool status, so a failed tool never looks like a clean result."""
    findings: list[dict] = []
    status: dict[str, str] = {}
    has_python = any(p.endswith(".py") for p in files)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        write_files(root, files)
        for name in ("ruff", "bandit", "semgrep"):
            if name != "semgrep" and not has_python:
                status[name] = "not applicable (Python only)"
                continue
            binary = _binary(name)
            if binary is None:
                status[name] = "not installed"
                continue
            try:
                if name == "ruff":
                    findings += _ruff(root, binary)
                elif name == "bandit":
                    findings += _bandit(root, binary)
                else:
                    findings += _semgrep(root, binary, settings.semgrep_config)
                status[name] = "ok"
            except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired):
                logger.exception("%s failed", name)
                status[name] = "failed"
    return findings, status
