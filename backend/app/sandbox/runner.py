"""Runs reviewed tests in a locked-down, disposable Docker container. Never on the host."""

import io
import shutil
import subprocess  # noqa: S404
import tarfile
import threading
import uuid
from dataclasses import dataclass

from app.core.config import Settings
from app.core.errors import AppError
from app.ingestion.filters import path_skip_reason

MAX_OUTPUT = 20_000
TEST_FILE = "test_codemind_generated.py"


class SandboxUnavailableError(AppError):
    status_code = 503
    code = "sandbox_unavailable"


@dataclass(frozen=True)
class RunResult:
    status: str  # "passed" | "failed" | "timeout" | "error"
    output: str


def docker_command(image: str, name: str) -> list[str]:
    """No host folder is mounted: files arrive on stdin and live in the container's memory."""
    script = (
        "mkdir /tmp/work && tar -xf - -C /tmp/work && cd /tmp/work && "
        f"exec python -m pytest -q -p no:cacheprovider {TEST_FILE}"
    )
    return [
        "docker", "run", "--rm", "--interactive", "--name", name, "--pull", "never",
        "--network", "none", "--read-only", "--tmpfs", "/tmp:size=64m",  # noqa: S108
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
        "--memory", "512m", "--memory-swap", "512m", "--cpus", "1", "--pids-limit", "128",
        "--env", "PYTHONPATH=/tmp/work:/tmp/work/src", "--env", "HOME=/tmp",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        image, "sh", "-c", script,
    ]  # fmt: skip


def build_archive(files: dict[str, str], test_code: str) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for path, content in {**files, TEST_FILE: test_code}.items():
            if path_skip_reason(path) == "unsafe_path":
                continue
            data = content.encode()
            info = tarfile.TarInfo(path)
            info.size, info.mode = len(data), 0o644
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class DockerSandbox:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(self, files: dict[str, str], test_code: str) -> RunResult:
        if not self.settings.enable_test_execution:
            raise SandboxUnavailableError(
                "Test execution is disabled. Set CODEMIND_ENABLE_TEST_EXECUTION=true."
            )
        if shutil.which("docker") is None:
            raise SandboxUnavailableError("Docker is not installed")
        check = subprocess.run(  # noqa: S603
            ["docker", "image", "inspect", self.settings.sandbox_image],  # noqa: S607
            capture_output=True, timeout=30, check=False,
        )  # fmt: skip
        if check.returncode != 0:
            raise SandboxUnavailableError(
                "Docker is not running or the sandbox image is missing. "
                "Build it: docker build -t codemind-sandbox backend/sandbox"
            )
        return self._execute(build_archive(files, test_code))

    def _execute(self, archive: bytes) -> RunResult:
        name = f"codemind-test-{uuid.uuid4().hex[:12]}"
        timed_out = threading.Event()

        def kill() -> None:
            subprocess.run(["docker", "kill", name], capture_output=True, check=False)  # noqa: S603, S607

        def expire() -> None:
            timed_out.set()
            kill()

        process = subprocess.Popen(  # noqa: S603
            docker_command(self.settings.sandbox_image, name),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        timer = threading.Timer(self.settings.sandbox_timeout_seconds, expire)
        timer.start()
        output = bytearray()
        try:
            try:
                process.stdin.write(archive)
                process.stdin.close()
            except BrokenPipeError:
                pass  # the container exited early; its output says why
            while block := process.stdout.read1(4096):
                output += block
                if len(output) > MAX_OUTPUT:  # stop runaway printing
                    kill()
                    break
            process.wait(timeout=30)
        finally:
            timer.cancel()
            if process.poll() is None:
                kill()
                process.kill()
        text = output[:MAX_OUTPUT].decode(errors="replace")
        if timed_out.is_set():
            return RunResult("timeout", text)
        status = {0: "passed", 1: "failed"}.get(process.returncode, "error")
        return RunResult(status, text)
