"""Static architecture overview: symbols, imports, endpoints, models and a Mermaid diagram."""

import ast
import posixpath
import re
from collections import Counter

from app.parsing.parser import extract_symbols

MAX_DIAGRAM_NODES = 30
JS_LANGUAGES = {"javascript", "typescript", "tsx"}
JVM_LANGUAGES = {"java", "kotlin"}
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def _python_modules(paths: list[str]) -> dict[str, str]:
    """Maps every dotted suffix of a module path to its file, when unambiguous."""
    found: dict[str, set[str]] = {}
    for path in paths:
        if not path.endswith(".py"):
            continue
        parts = path[:-3].split("/")
        if parts[-1] == "__init__":
            parts.pop()
        for start in range(len(parts)):
            found.setdefault(".".join(parts[start:]), set()).add(path)
    return {name: next(iter(files)) for name, files in found.items() if len(files) == 1}


def _python_facts(path: str, content: str, modules: dict[str, str]):
    imports, endpoints, models = set(), [], []
    try:
        tree = ast.parse(content)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return imports, endpoints, models
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(modules[a.name] for a in node.names if a.name in modules)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                package = path.split("/")[: -node.level]
                base = ".".join([*package, *([node.module] if node.module else [])])
            for alias in node.names:
                target = modules.get(f"{base}.{alias.name}") or modules.get(base)
                if target:
                    imports.add(target)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            for decorator in node.decorator_list:
                if not (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and decorator.args
                    and isinstance(decorator.args[0], ast.Constant)
                    and isinstance(decorator.args[0].value, str)
                ):
                    continue
                method = decorator.func.attr
                if method in HTTP_METHODS or method == "route":
                    endpoints.append(
                        {
                            "method": method.upper(),
                            "route": decorator.args[0].value,
                            "path": path,
                            "line": node.lineno,
                            "handler": node.name,
                        }
                    )
        elif isinstance(node, ast.ClassDef):
            bases = {ast.unparse(b).rsplit(".", 1)[-1] for b in node.bases}
            has_table = any(
                isinstance(s, ast.Assign)
                and any(getattr(t, "id", "") == "__tablename__" for t in s.targets)
                for s in node.body
            )
            orm_base = bases & {"Base", "DeclarativeBase", "SQLModel"}
            django = any(ast.unparse(b) == "models.Model" for b in node.bases)
            if (
                has_table
                or django
                or (orm_base and node.name != "Base" and "DeclarativeBase" not in bases)
            ):
                models.append({"name": node.name, "path": path, "line": node.lineno})
    return imports - {path}, endpoints, models


def _js_facts(path: str, content: str, paths: set[str]):
    imports, endpoints, models = set(), [], []
    for spec in re.findall(r"""(?:from|require\(|import\()\s*['"](\.[^'"]+)['"]""", content):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(path), spec))
        for suffix in ("", ".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.js"):
            if base + suffix in paths:
                imports.add(base + suffix)
                break
    for number, line in enumerate(content.split("\n"), start=1):
        for match in re.finditer(
            r"""\b(?:app|router)\.(get|post|put|patch|delete)\(\s*['"`](/[^'"`]*)""", line
        ):
            endpoints.append(
                {"method": match[1].upper(), "route": match[2], "path": path, "line": number,
                 "handler": None}
            )  # fmt: skip
        for match in re.finditer(r"""(?:mongoose\.model|\.define)\(\s*['"](\w+)""", line):
            models.append({"name": match[1], "path": path, "line": number})
    return imports - {path}, endpoints, models


def _jvm_names(files: list[tuple[str, str | None, str]]) -> dict[str, str]:
    """Maps fully qualified Java and Kotlin names to the file that declares them."""
    found: dict[str, str] = {}
    for path, language, content in files:
        if language not in JVM_LANGUAGES:
            continue
        package = re.search(r"^\s*package\s+([\w.]+)", content, re.M)
        if not package:
            continue
        names = {path.rsplit("/", 1)[-1].rsplit(".", 1)[0]}
        names.update(s.name for s in extract_symbols(content, language) if not s.class_name)
        found.update({f"{package[1]}.{name}": path for name in names})
    return found


def _jvm_imports(path: str, content: str, names: dict[str, str]) -> set[str]:
    specs = re.findall(r"^\s*import\s+(?:static\s+)?([\w.]+)", content, re.M)
    return {names[s] for s in specs if s in names} - {path}


def _is_entry_point(path: str, content: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if path.endswith(".py"):
        if name in ("manage.py", "wsgi.py", "asgi.py", "__main__.py"):
            return True
        return bool(re.search(r"__name__\s*==\s*['\"]__main__|\b(FastAPI|Flask)\(", content))
    if name in ("main.ts", "main.tsx", "main.js", "main.jsx", "server.js", "server.ts"):
        return True
    if path.endswith(".go"):
        return bool(re.search(r"^func main\(", content, re.M))
    if path.endswith(".java"):
        return "static void main(" in content
    if path.endswith(".kt"):
        return bool(re.search(r"^fun main\(|\bclass MainActivity\b", content, re.M))
    return path.endswith("main.rs")


def _module_of(path: str) -> str:
    return posixpath.dirname(path) or "(root)"


def _label(text: str) -> str:
    return re.sub(r'["\[\]{}<>|`#;]', "_", text)


def mermaid_diagram(edges: Counter) -> str:
    degree = Counter()
    for (source, target), weight in edges.items():
        degree[source] += weight
        degree[target] += weight
    nodes = [n for n, _ in degree.most_common(MAX_DIAGRAM_NODES)]
    ids = {name: f"n{i}" for i, name in enumerate(sorted(nodes))}
    # Drop the folders every node shares (Java-style source roots) so labels stay readable.
    parts = [n.split("/") for n in nodes]
    shared = 0
    while parts and all(len(p) > shared + 1 and p[shared] == parts[0][shared] for p in parts):
        shared += 1
    if parts and all(len(p) > shared and p[shared] == parts[0][shared] for p in parts):
        shared = max(shared - 1, 0)
    lines = ["flowchart LR"]
    lines += [f'  {ids[n]}["{_label("/".join(n.split("/")[shared:]))}"]' for n in sorted(nodes)]
    lines += [f"  {ids[s]} --> {ids[t]}" for s, t in sorted(edges) if s in ids and t in ids]
    return "\n".join(lines) if nodes else 'flowchart LR\n  none["No internal dependencies found"]'


def analyze_architecture(files: list[tuple[str, str | None, str]]) -> dict:
    """`files` holds (path, language, content)."""
    paths = {p for p, _, _ in files}
    modules = _python_modules(sorted(paths))
    jvm_names = _jvm_names(files)
    edges: Counter = Counter()
    incoming: Counter = Counter()
    module_files: Counter = Counter()
    endpoints, models, entry_points, symbols = [], [], [], []

    for path, language, content in files:
        if language in (None, "markdown", "json", "yaml", "toml", "restructuredtext"):
            continue
        module_files[_module_of(path)] += 1
        imports, found_endpoints, found_models = set(), [], []
        if language == "python":
            imports, found_endpoints, found_models = _python_facts(path, content, modules)
        elif language in JS_LANGUAGES:
            imports, found_endpoints, found_models = _js_facts(path, content, paths)
        elif language in JVM_LANGUAGES:
            imports = _jvm_imports(path, content, jvm_names)
        endpoints += found_endpoints
        models += found_models
        for target in imports:
            incoming[target] += 1
            if _module_of(path) != _module_of(target):
                edges[(_module_of(path), _module_of(target))] += 1
        if _is_entry_point(path, content) and not re.search(r"(^|/)tests?/", path):
            entry_points.append(path)
        symbols += [
            {"kind": s.kind, "name": s.qualified_name, "path": path, "line": s.start_line}
            for s in extract_symbols(content, language)
        ]

    return {
        "modules": [{"name": n, "files": c} for n, c in sorted(module_files.items())],
        "important_files": [{"path": p, "imported_by": c} for p, c in incoming.most_common(10)],
        "entry_points": sorted(entry_points),
        "endpoints": endpoints,
        "database_models": models,
        "dependencies": [
            {"source": s, "target": t, "imports": w} for (s, t), w in sorted(edges.items())
        ],
        "symbols": symbols[:2000],
        "symbol_count": len(symbols),
        "diagram": mermaid_diagram(edges),
    }
