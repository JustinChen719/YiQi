#!/usr/bin/env python3
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBSOCKET_SCHEMA_PATH = ROOT / "core" / "schemas" / "interface" / "websocket.py"
GATEWAY_SCHEMA_PATH = ROOT / "core" / "schemas" / "interface" / "gateway.py"
OUTPUT_PATH = ROOT / "web" / "src" / "generated" / "ws-protocol.ts"

ENUM_ORDER = [
    "SourceType",
    "ChatStage",
    "ChatStageStatus",
    "GatewayEventChannel",
    "GatewayEventName",
]

MODEL_ORDER = [
    "WsUserMessage",
    "GatewayEvent",
]


def load_tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def parse_annotation(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        if node.id in {"str", "NonEmptyText"}:
            return "string"
        if node.id == "int":
            return "number"
        if node.id == "bool":
            return "boolean"
        if node.id == "float":
            return "number"
        if node.id == "Any":
            return "unknown"
        if node.id == "None":
            return "null"
        return node.id

    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left = parse_annotation(node.left)
        right = parse_annotation(node.right)
        return f"{left} | {right}"

    if isinstance(node, ast.Subscript):
        base = node.value
        if isinstance(base, ast.Name) and base.id == "Literal":
            literal_values = extract_literal_values(node.slice)
            if literal_values:
                return " | ".join(f'"{value}"' for value in literal_values)
            return "string"
        if isinstance(base, ast.Name) and base.id == "Annotated":
            slice_items = extract_subscript_items(node.slice)
            if slice_items:
                return parse_annotation(slice_items[0])
            return "unknown"
        if isinstance(base, ast.Name) and base.id == "dict":
            return "Record<string, unknown>"
        if isinstance(base, ast.Name) and base.id == "list":
            slice_items = extract_subscript_items(node.slice)
            item_type = parse_annotation(slice_items[0]) if slice_items else "unknown"
            return f"{item_type}[]"
        return "unknown"

    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return f'"{node.value}"'
        if node.value is None:
            return "null"
        return "unknown"

    if isinstance(node, ast.Tuple):
        return " | ".join(parse_annotation(item) for item in node.elts)

    return "unknown"


def extract_subscript_items(slice_node: ast.AST) -> list[ast.AST]:
    if isinstance(slice_node, ast.Tuple):
        return list(slice_node.elts)
    return [slice_node]


def extract_literal_values(slice_node: ast.AST) -> list[str]:
    values: list[str] = []
    for item in extract_subscript_items(slice_node):
        if isinstance(item, ast.Constant) and isinstance(item.value, str):
            values.append(item.value)
    return values


def is_optional_field(node: ast.AnnAssign, field_name: str) -> bool:
    if field_name == "type":
        return False
    if node.value is None:
        return False
    if isinstance(node.value, ast.Constant) and node.value.value is None:
        return True
    if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "Field":
        if node.value.args and isinstance(node.value.args[0], ast.Constant) and node.value.args[0].value is Ellipsis:
            return False
        for keyword in node.value.keywords:
            if keyword.arg == "default_factory":
                return False
            if keyword.arg == "default" and isinstance(keyword.value, ast.Constant) and keyword.value.value is None:
                return True
        return False
    return False


def find_class(tree: ast.Module, class_name: str) -> ast.ClassDef:
    for stmt in tree.body:
        if isinstance(stmt, ast.ClassDef) and stmt.name == class_name:
            return stmt
    raise RuntimeError(f"Class missing from schema: {class_name}")


def collect_enum_values(tree: ast.Module, enum_name: str) -> list[str]:
    class_node = find_class(tree, enum_name)
    values: list[str] = []
    for class_stmt in class_node.body:
        if not isinstance(class_stmt, ast.Assign):
            continue
        if len(class_stmt.targets) != 1 or not isinstance(class_stmt.targets[0], ast.Name):
            continue
        if isinstance(class_stmt.value, ast.Constant) and isinstance(class_stmt.value.value, str):
            values.append(class_stmt.value.value)
    return values


def collect_model_fields(tree: ast.Module, class_name: str) -> list[tuple[str, str, bool]]:
    class_node = find_class(tree, class_name)
    fields: list[tuple[str, str, bool]] = []
    for class_stmt in class_node.body:
        if not isinstance(class_stmt, ast.AnnAssign):
            continue
        if not isinstance(class_stmt.target, ast.Name):
            continue
        field_name = class_stmt.target.id
        ts_type = parse_annotation(class_stmt.annotation)
        optional = is_optional_field(class_stmt, field_name)
        fields.append((field_name, ts_type, optional))
    return fields


def render_union(name: str, values: list[str]) -> str:
    union = " | ".join(f'"{value}"' for value in values)
    return f"export type {name} = {union};"


def render_interface(name: str, fields: list[tuple[str, str, bool]]) -> str:
    lines = [f"export interface {name} {{"]
    for field_name, ts_type, optional in fields:
        optional_mark = "?" if optional else ""
        lines.append(f"  {field_name}{optional_mark}: {ts_type};")
    lines.append("}")
    return "\n".join(lines)


def generate_ts() -> str:
    websocket_tree = load_tree(WEBSOCKET_SCHEMA_PATH)
    gateway_tree = load_tree(GATEWAY_SCHEMA_PATH)

    lines: list[str] = [
        "// AUTO-GENERATED by scripts/generate_ws_protocol_ts.py",
        "// DO NOT EDIT MANUALLY.",
        "",
    ]

    for enum_name in ENUM_ORDER:
        lines.append(render_union(enum_name, collect_enum_values(gateway_tree, enum_name)))
        lines.append("")

    lines.append(render_interface("WsUserMessage", collect_model_fields(websocket_tree, "WsUserMessage")))
    lines.append("")
    lines.append(render_interface("GatewayEvent", collect_model_fields(gateway_tree, "GatewayEvent")))
    lines.append("")
    lines.append("export type WsInboundMessage = GatewayEvent;")
    lines.append("export type WsOutboundMessage = WsUserMessage;")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    generated = generate_ts()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(generated, encoding="utf-8")
    print(f"Generated: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
