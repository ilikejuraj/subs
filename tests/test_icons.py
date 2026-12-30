import base64
import io
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock

import pytest
from conftest import Repository
from factories import make_subscription
from flask import Flask
from flask.testing import FlaskClient
from PIL import ExifTags, Image, ImageCms, ImageDraw

from subs.services import icons
from subs.services.icons import Icon, find_icon, logo_colors, read_icon

SVG = "image/svg+xml"
HALVES = '<path fill="{}" d="M0 0h4v8H0z"/><path fill="{}" d="M4 0h4v8H4z"/>'


def _svg(content: str) -> bytes:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">{content}</svg>'.encode()


def _slow_drawing() -> bytes:
    """Each group draws the one before it twice."""
    groups = "".join(f'<g id="g{i}" opacity=".9">{f"<use href='#g{i - 1}'/>" * 2}</g>' for i in range(1, 17))
    return _svg(f'<defs><path id="g0" opacity=".5" d="M0 0h8v8H0z"/>{groups}</defs><use href="#g16"/>')


def _crashing_drawing() -> bytes:
    """Each mask has a mask, which takes more stack than resvg has."""
    masks = "".join(f'<mask id="m{i}"><path mask="url(#m{i - 1})" d="M0 0h8v8H0z"/></mask>' for i in range(1, 1500))
    return _svg(f'<mask id="m0"><path d="M0 0h8v8H0z"/></mask>{masks}<path mask="url(#m1499)" d="M0 0h8v8H0z"/>')


def _bitmap(picture: Image.Image, file_format: str = "PNG", **options: object) -> bytes:
    file = io.BytesIO()
    picture.save(file, file_format, **options)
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


@pytest.mark.parametrize(
    ("logo", "tone", "ink", "soft", "line"),
    [
        ("#000000", "dark", "#ffffff", "#858585", "#474747"),
        ("#1a1d29", "dark", "#ffffff", "#919398", "#5a5c65"),
        ("#2f2f2f", "dark", "#ffffff", "#9b9b9b", "#696969"),
        ("#303030", "bright", "#ffffff", "#9c9c9c", "#6a6a6a"),
        ("#c60711", "bright", "#ffffff", "#f7dcde", "#d64c54"),
        ("#1ed760", "bright", "#000000", "#0c5626", "#169b45"),
        # White has a contrast of 4.0 on this red, and black has 5.25.
        ("#ff0000", "bright", "#000000", "#330000", "#b80000"),
        # White has less than 4.6 here, so there is no softer text.
        ("#767676", "bright", "#ffffff", "#ffffff", "#9c9c9c"),
    ],
)
def test_text_around_a_logo_is_readable(logo: str, tone: str, ink: str, soft: str, line: str) -> None:
    colors = logo_colors(logo)

    assert (colors.background, colors.tone) == (logo, tone)
    assert colors.style == f"--logo: {logo}; --logo-ink: {ink}; --logo-soft: {soft}; --logo-line: {line}"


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


def _halves(size: tuple[int, int], left: str = "#e02020", right: str = "#2040e0", mode: str = "RGB") -> Image.Image:
    picture = Image.new("RGBA", size, left)
    picture.paste(right, (size[0] // 2, 0, *size))
    return picture.convert(mode)


def _stored(data: bytes) -> Image.Image:
    """The stored copy of a picture, which must be a smaller WebP."""
    icon = read_icon("image/anything", data)
    assert icon is not None
    start, _, copy = icon.data_uri.partition(";base64,")
    assert start == "data:image/webp"
    assert len(base64.b64decode(copy)) < len(data)
    return Image.open(io.BytesIO(base64.b64decode(copy)))


def _is_unchanged(data: bytes) -> bool:
    icon = read_icon("image/anything", data)
    assert icon is not None
    return base64.b64decode(icon.data_uri.partition(";base64,")[2]) == data


RED = pytest.approx((224, 32, 32), abs=6)
BLUE = pytest.approx((32, 64, 224), abs=6)


@pytest.mark.parametrize(
    ("size", "stored_size"),
    [
        ((1024, 1024), (192, 192)),
        ((1920, 1080), (341, 192)),
        ((600, 1200), (192, 384)),
        ((5000, 200), (4800, 192)),
        ((193, 193), (192, 192)),
    ],
)
def test_large_picture_is_stored_small(size: tuple[int, int], stored_size: tuple[int, int]) -> None:
    stored = _stored(_bitmap(_halves(size), "BMP"))

    assert stored.size == stored_size
    assert stored.getpixel((stored.width // 4, 96)) == (224, 32, 32)
    assert stored.getpixel((stored.width * 3 // 4, 96)) == (32, 64, 224)


def test_stored_copy_is_made_from_the_whole_picture() -> None:
    """Stripes of one pixel become an even gray. Taking single pixels would keep some of them black or white."""
    stripes = Image.new("RGB", (1024, 1024), "#ffffff")
    for x in range(0, 1024, 2):
        stripes.paste("#000000", (x, 0, x + 1, 1024))

    darkest, lightest = _stored(_bitmap(stripes, "BMP")).convert("L").crop((8, 8, 184, 184)).getextrema()

    assert (darkest, lightest) == pytest.approx((127, 127), abs=6)


@pytest.mark.parametrize(
    "data",
    [
        _bitmap(_halves((192, 192))),
        _bitmap(_halves((4000, 192)), "BMP"),
        _bitmap(Image.effect_noise((200, 200), 60).convert("1")),
        _bitmap(Image.new("1", (17_000, 193))),
    ],
    ids=["small", "wide and low", "copy is larger", "too wide for a WebP"],
)
def test_picture_stays_when_a_copy_does_not_help(data: bytes) -> None:
    assert _is_unchanged(data)


def test_large_drawing_stays_a_drawing() -> None:
    drawing = _svg('<path d="M0 0h8v8H0z"/>').replace(b"<svg", b'<svg width="2000" height="2000"')
    icon = read_icon(SVG, drawing)

    assert icon is not None
    assert icon.data_uri == f"data:{SVG};base64,{base64.b64encode(drawing).decode()}"


def test_logo_color_comes_from_the_original() -> None:
    """The copy mixes the thin lines with the white around them."""
    picture = Image.new("RGB", (1024, 1024), "#ffffff")
    for x in range(2, 1024, 4):
        picture.paste("#ff6200", (x, 0, x + 1, 1024))
    data = _bitmap(picture, "BMP")

    assert _color("image/bmp", data) == "#ff6200"
    assert not _is_unchanged(data)


@pytest.mark.parametrize("file_format", ["JPEG", "PNG"])
@pytest.mark.parametrize(
    ("orientation", "size", "first", "last"),
    [
        (1, (256, 192), (64, 96), (192, 96)),
        (3, (256, 192), (192, 96), (64, 96)),
        (6, (192, 256), (96, 64), (96, 192)),
        (8, (192, 256), (96, 192), (96, 64)),
    ],
)
def test_turned_picture_is_stored_upright(
    file_format: str, orientation: int, size: tuple[int, int], first: tuple[int, int], last: tuple[int, int]
) -> None:
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = orientation

    stored = _stored(_bitmap(_halves((800, 600)), file_format, exif=exif))

    assert stored.size == size
    assert not stored.getexif()
    assert stored.getpixel(first) == RED
    assert stored.getpixel(last) == BLUE


def test_stored_copy_keeps_its_color_profile() -> None:
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()

    assert _stored(_bitmap(_halves((800, 800)), icc_profile=profile)).info["icc_profile"] == profile
    assert "icc_profile" not in _stored(_bitmap(_halves((800, 800)))).info


GRAY_PROFILE = bytes(16) + b"GRAY" + bytes(108)


@pytest.mark.parametrize(
    "data",
    [
        _bitmap(_halves((800, 800), mode="CMYK"), "JPEG"),
        _bitmap(Image.new("I;16", (800, 800), 30_000)),
        _bitmap(_halves((800, 800), mode="L"), icc_profile=GRAY_PROFILE),
    ],
    ids=["CMYK", "16-bit gray", "gray profile"],
)
def test_picture_stays_when_a_copy_would_change_its_colors(data: bytes) -> None:
    assert _is_unchanged(data)


def _glass(mode: str) -> bytes:
    """White, then half-transparent white, then nothing, which is black inside."""
    picture = Image.new("RGBA", (901, 901), "#ffffff")
    picture.paste("#ffffff80", (300, 0, 600, 901))
    picture.paste("#00000000", (600, 0, 901, 901))
    return _bitmap(picture.quantize() if mode == "P" else picture.convert(mode))


@pytest.mark.parametrize("mode", ["RGBA", "LA", "P"])
def test_transparency_survives_without_a_dark_edge(mode: str) -> None:
    stored = _stored(_glass(mode))

    red, green, blue, alpha = stored.split()
    assert [alpha.getpixel((x, 96)) for x in (30, 96, 160)] == pytest.approx([255, 128, 0], abs=1)
    for channel in (red, green, blue):
        for x in range(192):
            opacity, value = alpha.getpixel((x, 96)), channel.getpixel((x, 96))
            assert isinstance(opacity, int)
            assert isinstance(value, int)
            assert opacity < 16 or value >= 240, f"{value} at {x} with an opacity of {opacity}"


def test_one_transparent_color_survives() -> None:
    stored = _stored(_bitmap(_halves((800, 800)), transparency=(224, 32, 32)))

    alpha = stored.getchannel("A")
    assert (alpha.getpixel((40, 96)), alpha.getpixel((150, 96))) == (0, 255)


@pytest.mark.parametrize("file_format", ["GIF", "WEBP"])
def test_animation_is_stored_as_its_first_picture(file_format: str) -> None:
    frames = [Image.new("RGB", (800, 800), "#2040e0")]
    data = _bitmap(_halves((800, 800)), file_format, save_all=True, append_images=frames, duration=100)

    stored = _stored(data)

    assert not getattr(stored, "is_animated", False)
    assert stored.getpixel((48, 96)) == RED


def test_largest_picture_of_an_ico_file_is_stored() -> None:
    noise = Image.merge("RGB", [Image.effect_noise((256, 256), 60)] * 3)
    small = Image.new("RGB", (32, 32), "#ff0000")

    stored = _stored(_bitmap(noise, "ICO", sizes=[(32, 32), (256, 256)], append_images=[small]))

    assert stored.size == (192, 192)
    assert stored.getpixel((96, 96)) != pytest.approx((255, 0, 0), abs=90)


def test_failing_copy_keeps_the_original(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    data = _bitmap(_halves((800, 800)))
    monkeypatch.setitem(Image.SAVE, "WEBP", Mock(side_effect=OSError("private")))

    assert _is_unchanged(data)
    assert caplog.messages == ["An icon keeps its size, because the smaller copy failed: OSError"]


def test_damaged_exif_data_keeps_the_original() -> None:
    """Pillow reads this block, but raises a struct.error when it writes it again."""
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    exif[ExifTags.Base.StripOffsets] = 5
    block = exif.tobytes().replace(b"\x01\x11\0\4", b"\x01\x11\0\2").replace(b"\x11\x01\4\0", b"\x11\x01\2\0")

    assert _is_unchanged(_bitmap(_halves((800, 600)), "JPEG", exif=block))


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
        (SVG, b'<?xml version="1.0" encoding="iso-8859-1"?>' + _svg("<!-- \u00e9 -->").decode().encode("latin-1")),
        (SVG, _crashing_drawing()),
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
        "drawing in an old encoding",
        "drawing that crashes resvg",
    ],
)
def test_broken_picture_is_not_an_icon(media_type: str, data: bytes, caplog: pytest.LogCaptureFixture) -> None:
    assert read_icon(media_type, data) is None
    assert not caplog.records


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


type Answer = Callable[[BaseHTTPRequestHandler], None]


@dataclass
class Sources:
    """A server on this computer that stands in for the catalogs and for every website."""

    address: str
    answers: dict[str, Answer] = field(default_factory=dict)
    requests: list[str] = field(default_factory=list)
    headers: list[dict[str, str]] = field(default_factory=list)


@pytest.fixture
def sources(monkeypatch: pytest.MonkeyPatch) -> Iterator[Sources]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            sources.requests.append(self.path)
            sources.headers.append(dict(self.headers))
            try:
                sources.answers.get(self.path, lambda handler: handler.send_error(404))(self)
            except OSError:  # the lookup gave up and closed the connection
                pass

        def log_message(self, format: str, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        sources = Sources(f"http://127.0.0.1:{server.server_port}")
        monkeypatch.setattr(icons, "DASHBOARD_ICONS", f"{sources.address}/dashboard")
        monkeypatch.setattr(icons, "SIMPLE_ICONS", f"{sources.address}/simple")
        monkeypatch.setattr(icons, "WEBSITE_ICONS", f"{sources.address}/website")
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        yield sources
        server.shutdown()


def _answer(data: bytes, media_type: str = SVG) -> Answer:
    def answer(handler: BaseHTTPRequestHandler) -> None:
        handler.send_response(200)
        handler.send_header("Content-Type", media_type)
        handler.end_headers()
        handler.wfile.write(data)

    return answer


def _drawing(color: str) -> bytes:
    return _svg(f'<path fill="{color}" d="M0 0h8v8H0z"/>')


def _redirect(address: str) -> Answer:
    def answer(handler: BaseHTTPRequestHandler) -> None:
        handler.send_response(302)
        handler.send_header("Location", address)
        handler.end_headers()

    return answer


def _found_color(service: str, icon_field: str | None = None) -> str | None:
    icon = find_icon(service, icon_field)
    return icon.color if icon else None


BY_NAME = {
    "/dashboard/svg/disney-plus.svg": "#000001",
    "/dashboard/webp/disney-plus.webp": "#000002",
    "/simple/disneyplus": "#000003",
    "/dashboard/svg/disney.svg": "#000004",
    "/dashboard/webp/disney.webp": "#000005",
    "/simple/disney": "#000006",
}


def _paths(*names: str) -> list[str]:
    """What a lookup asks for these names, in the order of preference."""
    return [
        path
        for name in names
        for path in (f"/dashboard/svg/{name}.svg", f"/dashboard/webp/{name}.webp", f"/simple/{name.replace('-', '')}")
    ]


def test_earlier_source_wins_even_when_it_answers_last(sources: Sources) -> None:
    for number, (path, color) in reversed(list(enumerate(BY_NAME.items(), start=1))):
        sources.answers[path] = _after(0.05 * (len(BY_NAME) - number), _answer(_drawing(color)))
        sources.requests.clear()

        assert _found_color("Disney+") == color
        assert set(list(BY_NAME)[:number]) <= set(sources.requests) <= set(BY_NAME)


def test_unknown_name_has_no_icon(sources: Sources) -> None:
    assert _found_color("Disney+") is None
    assert sorted(sources.requests) == sorted(BY_NAME)


@pytest.mark.parametrize(
    ("service", "path"),
    [
        ("Netflix", "/dashboard/svg/netflix.svg"),
        ("  Denník N ", "/dashboard/svg/dennik-n.svg"),
        ("Discord Nitro", "/dashboard/svg/discord.svg"),
        ("Google One", "/dashboard/svg/google.svg"),
        ("YouTube Premium", "/dashboard/svg/youtube.svg"),
        ("1Password", "/simple/1password"),
        ("Nintendo Switch Online", "/simple/nintendoswitch"),
        ("Apple Music Student", "/dashboard/svg/apple-music.svg"),
        ("ChatGPT Go", "/dashboard/svg/chatgpt.svg"),
        ("Playstation Plus Essential", "/dashboard/svg/playstation-plus.svg"),
    ],
)
def test_name_is_turned_into_the_file_name_of_a_catalog(sources: Sources, service: str, path: str) -> None:
    sources.answers[path] = _answer(_drawing("#123456"))

    assert _found_color(service) == "#123456"


def test_longer_name_wins_in_every_source(sources: Sources) -> None:
    sources.answers["/dashboard/svg/hbo.svg"] = _answer(_drawing("#ff0000"))
    sources.answers["/simple/hbomax"] = _answer(_drawing("#0000ff"))

    assert _found_color("HBO Max") == "#0000ff"


def test_name_without_latin_letters_asks_nobody(sources: Sources) -> None:
    assert _found_color("日本") is None
    assert sources.requests == []


def test_icon_field_never_falls_back_to_the_name(sources: Sources) -> None:
    sources.answers["/dashboard/svg/netflix.svg"] = _answer(_drawing("#c60711"))
    link = f"{sources.address}/obr%C3%A1zok.svg"

    assert _found_color("Netflix", "voyo.sk") is None
    assert _found_color("Netflix", link) is None
    assert sources.requests == ["/website?sz=128&domain=voyo.sk", "/obr%C3%A1zok.svg"]

    sources.answers["/website?sz=128&domain=voyo.sk"] = _answer(_drawing("#000001"))
    sources.answers["/obr%C3%A1zok.svg"] = _answer(_drawing("#000002"))
    assert _found_color("Netflix", "voyo.sk") == "#000001"
    assert _found_color("Netflix", link) == "#000002"
    assert _found_color("Netflix", f"{sources.address}/obrázok.svg") == "#000002"


@pytest.mark.parametrize("icon_field", ["voyo.sk", "voyo.sk/", "https://voyo.sk", "HTTP://voyo.sk/"])
def test_address_without_a_path_is_a_website(sources: Sources, icon_field: str) -> None:
    sources.answers["/website?sz=128&domain=voyo.sk"] = _answer(_drawing("#000001"))

    assert _found_color("Netflix", icon_field) == "#000001"
    assert sources.requests == ["/website?sz=128&domain=voyo.sk"]


@pytest.mark.parametrize(
    "answer",
    [
        _answer(_bitmap(Image.new("RGB", (8, 8), "#ff0000")), "text/html"),
        _answer(_bitmap(Image.new("RGB", (8, 8), "#ff0000")), "application/octet-stream"),
        _answer(_drawing("#ff0000") + b" " * 200_000),
        _answer(b"not a picture", "image/png"),
        lambda handler: handler.send_error(500),
        lambda handler: handler.close_connection,
        lambda handler: handler.wfile.write(b"nonsense\r\n\r\n"),
    ],
    ids=["page", "file", "too large", "broken", "error", "no answer", "not HTTP"],
)
def test_unusable_answer_leads_to_the_next_source(sources: Sources, answer: Answer) -> None:
    sources.answers["/dashboard/svg/netflix.svg"] = answer
    sources.answers["/dashboard/webp/netflix.webp"] = _answer(_drawing("#00ff00"))

    assert _found_color("Netflix") == "#00ff00"


def test_lookup_stays_on_http(sources: Sources, tmp_path: Path) -> None:
    drawing = _drawing("#ff0000")
    file = tmp_path / "icon.svg"
    file.write_bytes(drawing)

    with socket.create_server(("127.0.0.1", 0)) as ftp_server:
        ftp_server.settimeout(0.1)
        for address in (
            file.as_uri(),
            f"data:{SVG};base64,{base64.b64encode(drawing).decode()}",
            f"ftp://127.0.0.1:{ftp_server.getsockname()[1]}/icon.svg",
        ):
            sources.answers["/moved.svg"] = _redirect(address)
            assert _found_color("", address) is None
            assert _found_color("", f"{sources.address}/moved.svg") is None
        with pytest.raises(TimeoutError):  # nobody connected
            ftp_server.accept()


def test_icon_may_have_the_largest_allowed_size(sources: Sources) -> None:
    drawing = _drawing("#ff0000")
    sources.answers["/dashboard/svg/netflix.svg"] = _answer(drawing + b" " * (200_000 - len(drawing)))

    assert _found_color("Netflix") == "#ff0000"


def test_redirect_to_a_picture_is_followed(sources: Sources) -> None:
    sources.answers["/dashboard/svg/netflix.svg"] = _redirect("/moved.svg")
    sources.answers["/moved.svg"] = _answer(_drawing("#ff0000"))

    assert _found_color("Netflix") == "#ff0000"


def test_request_tells_only_what_is_looked_up(sources: Sources) -> None:
    find_icon("Netflix", None)

    assert sources.headers
    for headers in sources.headers:
        assert headers == {
            "Accept-Encoding": "identity",
            "Connection": "close",
            "Host": sources.address.removeprefix("http://"),
            "User-Agent": "icon-lookup/1.0",
        }


def _slowly(data: bytes) -> Answer:
    def answer(handler: BaseHTTPRequestHandler) -> None:
        for byte in data:
            handler.wfile.write(bytes([byte]))
            time.sleep(0.05)

    return answer


def _after(seconds: float, answer: Answer) -> Answer:
    def wait(handler: BaseHTTPRequestHandler) -> None:
        time.sleep(seconds)
        answer(handler)

    return wait


def test_long_name_is_found_in_time(sources: Sources, monkeypatch: pytest.MonkeyPatch) -> None:
    """One request after another would take 1.3 seconds."""
    monkeypatch.setattr(icons, "TIME_LIMIT_SECONDS", 1)
    names = ("adobe-creative-cloud-all-apps", "adobe-creative-cloud-all", "adobe-creative-cloud", "adobe-creative")
    for path in _paths(*names, "adobe"):
        sources.answers[path] = _after(0.1, lambda handler: handler.send_error(404))
    sources.answers["/dashboard/svg/adobe.svg"] = _after(0.1, _answer(_drawing("#ff0000")))

    assert _found_color("Adobe Creative Cloud All Apps") == "#ff0000"


HEAD = b"HTTP/1.0 200 OK\r\nContent-Type: image/svg+xml\r\n"


@pytest.mark.parametrize(
    "answer",
    [
        lambda handler: time.sleep(2),
        lambda handler: (handler.wfile.write(HEAD + b"\r\n"), _slowly(b" " * 40)(handler)),
        lambda handler: (handler.wfile.write(HEAD), _slowly(b"X-Slow: " + b"x" * 40)(handler)),
        _after(0.2, _redirect("/dashboard/svg/netflix.svg?")),
        _after(0.2, lambda handler: handler.send_error(404)),
    ],
    ids=["silent", "slow content", "slow headers", "slow redirects", "slow sources"],
)
def test_lookup_ends_in_time(sources: Sources, monkeypatch: pytest.MonkeyPatch, answer: Answer) -> None:
    monkeypatch.setattr(icons, "TIME_LIMIT_SECONDS", 0.5)
    names = ("netflix-a-b-c-d-e", "netflix-a-b-c-d", "netflix-a-b-c", "netflix-a-b", "netflix-a", "netflix")
    for path in (*_paths(*names), "/dashboard/svg/netflix.svg?"):
        sources.answers[path] = answer
    sources.answers["/simple/netflix"] = _after(0.2, _answer(_drawing("#ff0000")))

    started = time.monotonic()
    icon = find_icon("Netflix A B C D E", None)
    seconds = time.monotonic() - started

    assert icon is None
    assert seconds < 1


def test_lookup_ends_in_time_when_the_name_server_is_silent(sources: Sources, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(icons, "TIME_LIMIT_SECONDS", 0.3)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: time.sleep(2) or [])

    started = time.monotonic()
    icon = find_icon("Netflix", None)

    assert icon is None
    assert time.monotonic() - started < 1


def test_slow_drawing_is_stopped_when_the_lookup_ends(sources: Sources, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(icons, "TIME_LIMIT_SECONDS", 0.6)
    sources.answers["/slow.svg"] = _after(0.4, _answer(_slow_drawing()))

    started = time.monotonic()
    icon = find_icon("Netflix", f"{sources.address}/slow.svg")
    seconds = time.monotonic() - started

    assert icon is None
    assert seconds < 0.8
    time.sleep(0.2)
    with pytest.raises(ChildProcessError):  # no process is left
        os.waitpid(-1, os.WNOHANG)


@pytest.fixture
def bare_python(monkeypatch: pytest.MonkeyPatch) -> str:
    """A Python that knows no packages, like the one on Vercel."""
    python = str(Path(sys.base_prefix, "bin", "python3"))
    monkeypatch.setattr(sys, "executable", python)
    return python


@pytest.mark.usefixtures("bare_python")
def test_drawing_finds_the_packages_where_the_app_found_them() -> None:
    assert _color(SVG, _drawing("#ff0000")) == "#ff0000"


@pytest.mark.parametrize(("suffix", "reason"), [("", "resvg_py"), ("-missing", "No such file")])
def test_broken_installation_is_logged_and_leads_to_the_next_source(
    sources: Sources,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    bare_python: str,
    suffix: str,
    reason: str,
) -> None:
    monkeypatch.setattr(sys, "executable", bare_python + suffix)
    monkeypatch.setattr(sys, "path", [path for path in sys.path if "site-packages" not in path])
    sources.answers["/dashboard/svg/netflix.svg"] = _answer(_drawing("#ff0000"))
    sources.answers["/dashboard/webp/netflix.webp"] = _answer(_bitmap(Image.new("RGB", (8, 8), "#00ff00")), "image/png")

    assert _found_color("Netflix") == "#00ff00"
    (line,) = caplog.messages
    assert reason in line
    assert "\n" not in line
    assert sources.address not in line
    assert "svg xmlns" not in line


def test_abandoned_lookup_asks_no_further_source(sources: Sources, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(icons, "TIME_LIMIT_SECONDS", 0.2)
    first_six = _paths("apple-music-student", "apple-music")
    for path in first_six:
        sources.answers[path] = _after(0.3, lambda handler: handler.send_error(404))

    assert find_icon("Apple Music Student", None) is None
    time.sleep(0.3)

    assert sorted(sources.requests) == sorted(first_six)


def test_process_can_end_while_a_server_still_answers(sources: Sources) -> None:
    sources.answers["/slow.svg"] = _slowly(HEAD + b"X-Slow: " + b"x" * 200)
    lookup = f"""
from subs.services import icons
icons.TIME_LIMIT_SECONDS = 0.3
print(icons.find_icon("Netflix", "{sources.address}/slow.svg"))
"""

    ended = subprocess.run([sys.executable, "-c", lookup], capture_output=True, text=True, timeout=6, check=True)

    assert ended.stdout == "None\n"


def test_found_icon_ends_the_lookup(sources: Sources) -> None:
    """The source that has the icon is free for one more request, and the others are still busy."""
    first, *others = _paths("apple-music-family-plan", "apple-music-family", "apple-music", "apple")
    for path in others:
        sources.answers[path] = _after(0.5, lambda handler: handler.send_error(404))
    sources.answers[first] = _answer(_bitmap(Image.new("RGB", (8, 8), "#ff0000")), "image/png")

    started = time.monotonic()
    assert _found_color("Apple Music Family Plan") == "#ff0000"
    assert time.monotonic() - started < 0.5
    time.sleep(0.7)

    assert set(sources.requests) <= {first, *others[:6]}


@pytest.mark.parametrize(
    "answer",
    [_answer(b"broken"), lambda handler: time.sleep(1), _answer(_slow_drawing()), _answer(_crashing_drawing())],
    ids=["broken", "silent", "slow drawing", "crashing drawing"],
)
def test_save_succeeds_when_every_source_fails(
    sources: Sources,
    monkeypatch: pytest.MonkeyPatch,
    authenticated_client: FlaskClient,
    repository: Repository,
    answer: Answer,
) -> None:
    monkeypatch.setattr(icons, "TIME_LIMIT_SECONDS", 0.3)
    repository.find_icon.side_effect = find_icon
    sources.answers["/dashboard/svg/netflix.svg"] = answer
    form = {"service": "Netflix", "cost": "1", "start_date": "2026-01-31", "category": "Entertainment"}
    form |= {"billing_interval": "1", "billing_period": "month", "billing_date_offset": "0"}

    response = authenticated_client.post("/subscriptions/add", data=form | {"payment_method": "mBank VISA"})

    assert response.status_code == 302
    assert sources.requests
    (saved,) = repository.rows
    assert (saved.service, saved.icon, saved.icon_color) == ("Netflix", None, None)
    repository.commit.assert_called_once_with()


def _refresh(app: Flask, repository: Repository, found: dict[tuple[str, str | None], str]) -> list[str]:
    """Run the command while only the listed names and icon fields have an icon, each with its color."""

    def find(service: str, icon_field: str | None) -> Icon | None:
        color = found.get((service, icon_field))
        return Icon(f"data:{color}", color) if color else None

    repository.find_icon.side_effect = find
    result = app.test_cli_runner().invoke(args=["refresh-icons"])
    assert result.exit_code == 0, result.output
    return result.output.splitlines()


def test_refresh_icons_stores_what_it_finds(app: Flask, repository: Repository) -> None:
    link = "https://example.com/logo.png?key=private"
    repository.rows += [
        make_subscription(id=1, service="Netflix", image_url=None),
        make_subscription(id=2, service="Radio", image_url=link, icon="data:old", icon_color="#ff0000"),
    ]

    lines = _refresh(app, repository, {("Netflix", None): "#000001", ("Radio", link): "#000002"})

    assert lines == ["Netflix: icon found", "Radio: icon found"]
    assert [(row.image_url, row.icon, row.icon_color) for row in repository.rows] == [
        (None, "data:#000001", "#000001"),
        (link, "data:#000002", "#000002"),
    ]


def test_refresh_icons_changes_nothing_when_lookups_fail(app: Flask, repository: Repository) -> None:
    repository.rows += [
        make_subscription(id=1, service="Stored by name", image_url=None, icon="data:old", icon_color="#ff0000"),
        make_subscription(id=2, service="Stored link", icon="data:old", icon_color="#ff0000"),
        make_subscription(id=3, service="Broken link"),
        make_subscription(id=4, service="Unknown name", image_url=None),
    ]
    before = [dict(vars(row)) for row in repository.rows]

    lines = _refresh(app, repository, {})

    assert lines == [
        "Stored by name: nothing found, kept its icon",
        "Stored link: nothing found, kept its icon",
        "Broken link: nothing found, shows letters",
        "Unknown name: nothing found, shows letters",
    ]
    assert [vars(row) for row in repository.rows] == before


def test_refresh_icons_saves_each_subscription_on_its_own(app: Flask, repository: Repository) -> None:
    repository.rows += [make_subscription(id=1), make_subscription(id=2, service="Nebula")]
    repository.find_icon.side_effect = [Icon("data:new", "#000001"), KeyboardInterrupt]

    result = app.test_cli_runner().invoke(args=["refresh-icons"])

    assert result.exit_code != 0
    assert repository.rows[0].icon == "data:new"
    repository.commit.assert_called_once_with()
