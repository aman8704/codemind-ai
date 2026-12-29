"""Tree-sitter symbol extraction."""

from dataclasses import dataclass
from functools import lru_cache

import tree_sitter_go
import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_kotlin
import tree_sitter_python
import tree_sitter_rust
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

GRAMMARS = {
    "python": tree_sitter_python.language,
    "javascript": tree_sitter_javascript.language,
    "typescript": tree_sitter_typescript.language_typescript,
    "tsx": tree_sitter_typescript.language_tsx,
    "java": tree_sitter_java.language,
    "go": tree_sitter_go.language,
    "rust": tree_sitter_rust.language,
    "kotlin": tree_sitter_kotlin.language,
}
CLASS_NODES = {
    "class_definition", "class_declaration", "abstract_class_declaration",
    "interface_declaration", "enum_declaration", "record_declaration", "struct_item",
    "trait_item", "impl_item", "enum_item", "type_spec", "type_alias_declaration",
    "object_declaration",
}  # fmt: skip
FUNCTION_NODES = {
    "function_definition", "function_declaration", "generator_function_declaration",
    "method_definition", "method_declaration", "constructor_declaration", "function_item",
}  # fmt: skip
FUNCTION_VALUES = {"arrow_function", "function_expression"}


@dataclass(frozen=True)
class Symbol:
    kind: str  # "class" | "function" | "method"
    name: str
    qualified_name: str
    class_name: str | None
    start_line: int
    end_line: int


@lru_cache
def _language(name: str) -> Language:
    return Language(GRAMMARS[name]())


def _kind(node: Node) -> str | None:
    if node.type in CLASS_NODES:
        return "class"
    if node.type in FUNCTION_NODES:
        return "function"
    if node.type == "variable_declarator":
        value = node.child_by_field_name("value")
        if value is not None and value.type in FUNCTION_VALUES:
            return "function"
    return None


def extract_symbols(content: str, language: str | None) -> list[Symbol]:
    """Returns symbols in source order; an empty list for unsupported languages."""
    if language not in GRAMMARS:
        return []
    tree = Parser(_language(language)).parse(content.encode())
    symbols: list[Symbol] = []
    # Iterative walk: deeply nested files must not exhaust the recursion limit.
    stack: list[tuple[Node, str | None]] = [(tree.root_node, None)]
    while stack:
        node, class_name = stack.pop()
        inner_class = class_name
        kind = _kind(node)
        name_node = node.child_by_field_name("name")
        if node.type == "impl_item":
            name_node = node.child_by_field_name("type")
        if kind and name_node is not None:
            name = name_node.text.decode(errors="replace")
            outer = node
            # Include decorators / export keywords in the symbol's range.
            while outer.parent is not None and outer.parent.type in (
                "decorated_definition",
                "export_statement",
                "lexical_declaration",
            ):
                outer = outer.parent
            if kind == "function" and class_name:
                kind = "method"
            symbols.append(
                Symbol(
                    kind=kind,
                    name=name,
                    qualified_name=f"{class_name}.{name}" if class_name else name,
                    class_name=class_name,
                    start_line=outer.start_point.row + 1,
                    end_line=outer.end_point.row + 1,
                )
            )
            if kind == "class":
                inner_class = name
        stack.extend((child, inner_class) for child in reversed(node.named_children))
    return symbols
