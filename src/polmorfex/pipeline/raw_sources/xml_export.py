"""XML helpers of the ``raw_sources`` stage."""

from xml.etree.ElementTree import Comment, Element


def xml_name(element: Element) -> str:
    """Return the tag of ``element``, naming comments too."""
    tag: object = element.tag
    if isinstance(tag, str):
        return tag
    return "#comment" if tag is Comment else "#processing_instruction"


def tag_name(element: Element) -> str:
    """Return the tag of ``element`` without its namespace."""
    return xml_name(element).rsplit("}", 1)[-1]


def xml_data(
    element: Element,
    records: list[tuple[str, Element]] | None = None,
    split: str = "",
    path: str = "0",
) -> dict[str, object]:
    """Convert ``element`` into a nested dictionary."""
    result: dict[str, object] = {"tag": xml_name(element)}
    if element.attrib:
        result["attributes"] = element.attrib
    if element.text is not None:
        result["text"] = element.text
    if element.tail is not None:
        result["tail"] = element.tail
    if len(element):
        children: list[dict[str, object]] = []
        for number, child in enumerate(element):
            child_path = f"{path}/{number}"
            if records is not None and tag_name(child) == split:
                records.append((child_path, child))
                children.append({"record_path": child_path})
            else:
                children.append(xml_data(child, records, split, child_path))
        result["children"] = children
    return result
