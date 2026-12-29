"""Which repository files are indexed, and redaction of secrets found inside them."""

import re
from pathlib import PurePosixPath

IGNORED_DIRS = {
    ".git", "node_modules", "dist", "build", "out", "target", "vendor", "venv", ".venv", "env",
    "__pycache__", ".next", ".nuxt", "coverage", ".idea", ".vscode", "site-packages", ".tox",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".gradle", "bin", "obj", ".terraform",
}  # fmt: skip
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".pdf", ".zip", ".gz", ".tar",
    ".7z", ".rar", ".jar", ".war", ".class", ".so", ".dylib", ".dll", ".exe", ".bin", ".o", ".a",
    ".pyc", ".whl", ".woff", ".woff2", ".ttf", ".eot", ".mp3", ".mp4", ".mov", ".avi", ".wav",
    ".db", ".sqlite", ".pkl", ".npy", ".npz", ".onnx", ".pt", ".parquet", ".svg",
}  # fmt: skip
GENERATED_NAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "cargo.lock",
    "go.sum", "composer.lock", "gemfile.lock",
}  # fmt: skip
GENERATED_SUFFIXES = (".min.js", ".min.css", ".map", "_pb2.py", ".pb.go", ".snap")
SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".keystore", ".jks", ".tfstate", ".tfvars"}
SENSITIVE_NAMES = {
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", ".netrc", ".npmrc", ".pypirc", ".htpasswd",
    "credentials", "credentials.json", "secrets.json", "secrets.yml", "secrets.yaml",
    "service-account.json",
}  # fmt: skip

SECRET_PATTERNS = [
    re.compile(p, re.DOTALL)
    for p in (
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
        r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
        r"\bgh[pousr]_[A-Za-z0-9]{36,}\b",
        r"\bgithub_pat_[A-Za-z0-9_]{22,}\b",
        r"\b(?:sk|gsk)[-_][A-Za-z0-9_-]{20,}\b",
        r"\bAIza[0-9A-Za-z_-]{35}\b",
        r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b",
    )
]


def path_skip_reason(path: str) -> str | None:
    parts = PurePosixPath(path).parts
    if not parts or path.startswith("/") or ".." in parts or len(path) > 1024:
        return "unsafe_path"
    if any(part.lower() in IGNORED_DIRS for part in parts[:-1]):
        return "ignored_directory"
    name = parts[-1].lower()
    suffix = PurePosixPath(name).suffix
    if name in SENSITIVE_NAMES or suffix in SENSITIVE_SUFFIXES:
        return "sensitive"
    if name == ".env" or (name.startswith(".env.") and not name.endswith(("example", "sample"))):
        return "sensitive"
    if suffix in BINARY_SUFFIXES:
        return "binary"
    if name in GENERATED_NAMES or name.endswith(GENERATED_SUFFIXES):
        return "generated"
    return None


def decode_text(data: bytes) -> str | None:
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def is_generated(text: str) -> bool:
    head = "\n".join(text.split("\n", 5)[:5])
    return "@generated" in head or "DO NOT EDIT" in head


def redact_secrets(text: str) -> str:
    """Replace secrets while keeping the line count, so line references stay correct."""
    for pattern in SECRET_PATTERNS:
        text = pattern.sub(lambda m: "[REDACTED]" + "\n" * m.group().count("\n"), text)
    return text
