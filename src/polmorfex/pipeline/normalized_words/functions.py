"""Helper functions for the Stage 00c word adapters."""

from typing import Any
from xml.etree.ElementTree import Element


def element(data: dict[str, Any]) -> Element:
    """Rebuild an XML element from its JSON data."""
    elem = Element(data["tag"], data.get("attributes", {}))
    elem.text = data.get("text")
    elem.tail = data.get("tail")
    for child in data.get("children", []):
        elem.append(element(child))
    return elem
