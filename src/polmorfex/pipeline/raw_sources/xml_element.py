"""XML element type of the ``raw_sources`` stage."""

from typing import TYPE_CHECKING
from xml.etree.ElementTree import (
    Comment,
    Element,
    ProcessingInstruction,
    TreeBuilder,
)

from defusedxml import ElementTree as DefusedET

if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import Any

    # ``Element`` is generic in the stubs but not subscriptable at
    # runtime, so the parameter appears only for type checkers.
    _ElementBase = Element[Any]
else:
    _ElementBase = Element


class XmlElement(_ElementBase):
    """Element with helpers for the ``raw_sources`` export."""

    __slots__ = ()

    def xml_name(self) -> str:
        """Return the tag of this element, naming comments too."""
        tag: object = self.tag
        if isinstance(tag, str):
            return tag
        return "#comment" if tag is Comment else "#processing_instruction"

    def tag_name(self) -> str:
        """Return the tag of this element without its namespace."""
        return self.xml_name().rsplit("}", 1)[-1]

    def xml_data(
        self,
        records: list[tuple[str, XmlElement]] | None = None,
        split: str = "",
        path: str = "0",
    ) -> dict[str, object]:
        """Convert this element into a nested dictionary."""
        result: dict[str, object] = {"tag": self.xml_name()}
        if self.attrib:
            result["attributes"] = self.attrib
        if self.text is not None:
            result["text"] = self.text
        if self.tail is not None:
            result["tail"] = self.tail
        if len(self):
            children: list[dict[str, object]] = []
            for number, child in enumerate(self.elements()):
                child_path = f"{path}/{number}"
                if records is not None and child.tag_name() == split:
                    records.append((child_path, child))
                    children.append({"record_path": child_path})
                else:
                    children.append(child.xml_data(records, split, child_path))
            result["children"] = children
        return result

    def elements(self) -> Iterator[XmlElement]:
        """Iterate over child elements as ``XmlElement``."""
        for child in self:
            if not isinstance(child, XmlElement):
                msg = f"child is not an XmlElement: {type(child)}"
                raise TypeError(msg)
            yield child


def _comment(text: str | None = None) -> XmlElement:
    """Build a comment element for the parser."""
    element = XmlElement(Comment)
    element.text = text
    return element


def _processing_instruction(
    target: str,
    text: str | None = None,
) -> XmlElement:
    """Build a processing instruction element for the parser."""
    element = XmlElement(ProcessingInstruction)
    element.text = f"{target} {text}" if text else target
    return element


def xml_parser(*, keep_comments: bool) -> DefusedET.XMLParser:
    """Build the XML parser used for archive documents."""
    return DefusedET.XMLParser(
        target=TreeBuilder(
            element_factory=XmlElement,
            comment_factory=_comment,
            pi_factory=_processing_instruction,
            insert_comments=keep_comments,
            insert_pis=keep_comments,
        )
    )
