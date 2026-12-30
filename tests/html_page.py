"""Reads a rendered page the way a browser without JavaScript does."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser

from werkzeug.test import TestResponse

_VOID_TAGS = {"br", "img", "input", "link", "meta", "path"}


@dataclass
class Element:
    tag: str
    attributes: dict[str, str] = field(default_factory=dict)
    parent: Element | None = None
    children: list[Element | str] = field(default_factory=list)

    def find_all(self, tag: str | None = None, **attributes: str) -> list[Element]:
        wanted = {name.rstrip("_").replace("_", "-"): value for name, value in attributes.items()}
        return [
            element
            for element in self._descendants()
            if (tag is None or element.tag == tag)
            and all(
                value in element.attributes.get(name, "").split()
                if name == "class"
                else element.attributes.get(name) == value
                for name, value in wanted.items()
            )
        ]

    def find(self, tag: str | None = None, **attributes: str) -> Element:
        (element,) = self.find_all(tag, **attributes)
        return element

    @property
    def text(self) -> str:
        """What a screen reader finds inside, so without hidden parts and icons."""
        return " ".join(" ".join(self._strings()).split())

    @property
    def disabled(self) -> bool:
        element: Element | None = self
        while element is not None:
            if "disabled" in element.attributes and (element is self or element.tag == "fieldset"):
                return True
            element = element.parent
        return False

    def submitted_values(self) -> dict[str, str]:
        values = {}
        for control in self._descendants():
            if control.tag not in {"input", "select"} or control.disabled:
                continue
            if control.attributes.get("type") == "radio" and "checked" not in control.attributes:
                continue
            values[control.attributes["name"]] = control.value
        return values

    @property
    def value(self) -> str:
        if self.tag == "select":
            options = self.find_all("option")
            return next((option for option in options if "selected" in option.attributes), options[0]).attributes[
                "value"
            ]
        return self.attributes.get("value", "")

    def _descendants(self) -> Iterator[Element]:
        for child in self.children:
            if isinstance(child, Element):
                yield child
                yield from child._descendants()

    def _strings(self) -> Iterator[str]:
        for child in self.children:
            if isinstance(child, str):
                yield child
            elif "hidden" not in child.attributes and child.attributes.get("aria-hidden") != "true":
                yield from child._strings()


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.current = self.root = Element("document")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = Element(tag, {name: value or "" for name, value in attrs}, self.current)
        self.current.children.append(element)
        if tag not in _VOID_TAGS:
            self.current = element

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID_TAGS:
            return
        assert self.current.tag == tag, f"<{self.current.tag}> is closed by </{tag}>"
        assert self.current.parent is not None
        self.current = self.current.parent

    def handle_data(self, data: str) -> None:
        self.current.children.append(data)


def read_page(response: TestResponse) -> Element:
    parser = _Parser()
    parser.feed(response.get_data(as_text=True))
    parser.close()
    assert parser.current is parser.root, f"<{parser.current.tag}> is not closed"
    return parser.root


def read_editor(response: TestResponse) -> Element:
    editor = read_page(response).find("dialog", id="subscription-editor")
    assert "open" in editor.attributes
    return editor.find("form")
