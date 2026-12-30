import base64
import io
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from subs.services.icons import read_icon

SVG = "image/svg+xml"
HALVES = '<path fill="{}" d="M0 0h4v8H0z"/><path fill="{}" d="M4 0h4v8H4z"/>'


def _svg(content: str) -> bytes:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">{content}</svg>'.encode()


def _bitmap(picture: Image.Image, file_format: str = "PNG") -> bytes:
    file = io.BytesIO()
    picture.save(file, file_format)
    return file.getvalue()


def _color(media_type: str, data: bytes) -> str:
    icon = read_icon(media_type, data)
    assert icon is not None
    return icon.color


@pytest.mark.parametrize(
    ("content", "color"),
    [
        ('<circle cx="4" cy="4" r="4" fill="#1ed760"/>', "#1ed760"),
        ('<path d="M0 0h8v8H0z"/>', "#000000"),
        ('<path fill="#1a1d29" d="M0 0h8v8H0z"/><path fill="#1ed760" d="M0 0h1v1H0z"/>', "#1a1d29"),
        ('<path fill="#fff" d="M0 0h8v8H0z"/><path fill="#d50c2d" d="M3 3h2v2H3z"/>', "#d50c2d"),
        ('<path fill="#fff" d="M0 0h8v8H0z"/>', "#000000"),
        ('<path fill="#e50914" opacity=".5" d="M0 0h8v8H0z"/>', "#000000"),
        ("", "#000000"),
        # Two reds are one family, and their average is between them.
        (HALVES.format("#e50914", "#b1060f"), "#cb0712"),
        # Red and green are not one family. Together they would be brown.
        (HALVES.format("#ea4335", "#34a853"), "#ea4335"),
        # A small vivid shape beats a large dull one.
        ('<path fill="#8a6f4a" d="M0 0h8v5H0z"/><path fill="#7d2ae8" d="M0 5h8v3H0z"/>', "#7d2ae8"),
    ],
    ids=[
        "one color",
        "black",
        "very dark with a small tint",
        "on a white tile",
        "all white",
        "transparent",
        "empty",
        "two shades",
        "two families",
        "vivid and dull",
    ],
)
def test_logo_color_of_a_drawing(content: str, color: str) -> None:
    assert _color(SVG, _svg(content)) == color


def test_logo_color_of_a_gradient() -> None:
    gradient = '<linearGradient id="a"><stop stop-color="#c00"/><stop offset="1" stop-color="#600"/></linearGradient>'

    assert _color(SVG, _svg(f'{gradient}<path fill="url(#a)" d="M0 0h8v8H0z"/>')) == "#980000"


@pytest.mark.parametrize("file_format", ["PNG", "WEBP", "ICO", "GIF", "BMP"])
def test_logo_color_of_a_bitmap(file_format: str) -> None:
    picture = Image.new("RGB", (48, 48), "#ffffff")
    ImageDraw.Draw(picture).rectangle((8, 8, 40, 40), fill="#ff6200")
    file = io.BytesIO()
    picture.save(file, file_format, lossless=True)

    icon = read_icon("image/anything", file.getvalue())

    assert icon is not None
    assert icon.color == "#ff6200"
    media_type, data = icon.data_uri.removeprefix("data:").split(";base64,")
    assert media_type.startswith("image/")
    assert media_type != "image/anything"
    assert base64.b64decode(data) == file.getvalue()


@pytest.mark.parametrize(
    ("media_type", "data"),
    [
        ("image/png", b""),
        ("image/png", b"<!doctype html><title>Not found</title>"),
        ("image/png", _bitmap(Image.effect_noise((64, 64), 90))[:-900]),
        ("image/png", _svg('<path d="M0 0h8v8H0z"/>')),
        ("image/tiff", _bitmap(Image.new("RGB", (8, 8)), "TIFF")),
        ("image/png", _bitmap(Image.new("1", (5000, 5000)))),
        (SVG, b""),
        (SVG, b"<!doctype html><title>Not found</title>"),
        (SVG, _svg('<path d="M0 0h8v8H0z"/>')[:-9]),
        (SVG, b'<svg viewBox="0 0 8 8"><path d="M0 0h8v8H0z"/></svg>'),
    ],
    ids=[
        "empty",
        "page",
        "cut off",
        "drawing called a bitmap",
        "format that browsers do not show",
        "too many pixels",
        "empty drawing",
        "page called a drawing",
        "drawing cut off",
        "drawing without its namespace",
    ],
)
def test_broken_picture_is_not_an_icon(media_type: str, data: bytes) -> None:
    assert read_icon(media_type, data) is None


def test_drawing_with_too_many_pixels_inside_is_not_an_icon() -> None:
    def drawing(side: int) -> bytes:
        picture = base64.b64encode(_bitmap(Image.new("1", (side, side)))).decode()
        return _svg(f'<image href="data:image/png;base64,{picture}" width="8" height="8"/>')

    assert read_icon(SVG, drawing(8)) is not None
    assert read_icon(SVG, drawing(5000)) is None


@pytest.mark.parametrize("attribute", ["href", 'xmlns:x="http://www.w3.org/1999/xlink" x:href'])
def test_drawing_cannot_read_a_file_of_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, attribute: str
) -> None:
    secret = tmp_path / "secret.png"
    secret.write_bytes(_bitmap(Image.new("RGB", (8, 8), "#ff0000")))
    monkeypatch.chdir(tmp_path)

    for address in (secret, secret.name):
        picture = f'<image {attribute}="{address}" width="8" height="8"/><path fill="#00f" d="M0 0h1v1H0z"/>'
        assert _color(SVG, _svg(picture)) == "#0000ff"


def test_tall_drawing_is_drawn_small() -> None:
    tall = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 9000"><path fill="#00f" d="M0 0h1v9000H0z"/></svg>'

    assert _color(SVG, tall) == "#0000ff"
