"""Helpers for the JSON node trees read from the XML sources."""

from typing import Any


def tag_name(node: dict[str, Any]) -> str:
    """Return the tag of ``node`` without its namespace."""
    return str(node["tag"]).rsplit("}", 1)[-1]


def children(node: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    """Return the children of ``node`` that have the given ``tag``."""
    return [
        child for child in node.get("children", []) if tag_name(child) == tag
    ]


def text(node: dict[str, Any]) -> str:
    """Return the text of ``node`` with its descendants."""
    return (node.get("text") or "") + "".join(
        text(child) + (child.get("tail") or "")
        for child in node.get("children", [])
    )


def child_text(node: dict[str, Any]) -> str:
    """Return the text of the children of ``node``."""
    return "".join(text(child) for child in node.get("children", []))
