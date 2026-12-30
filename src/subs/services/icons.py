"""Finds the icon of a service and the color of its logo."""

import base64
import io
import logging
import math
import os
import re
import struct
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict, deque
from collections.abc import Iterator
from dataclasses import dataclass
from http.client import HTTPException
from queue import Empty, SimpleQueue
from threading import Thread
from typing import Literal, cast
from urllib import request
from xml.etree import ElementTree

import click
from flask.cli import with_appcontext
from PIL import Image, ImageOps
from werkzeug.urls import iri_to_uri

from subs.extensions import db
from subs.models.subscription import Subscription
from subs.repositories import subscription as subscription_repository

type Rgb = tuple[int, int, int]

DASHBOARD_ICONS = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons"
SIMPLE_ICONS = "https://cdn.simpleicons.org"
WEBSITE_ICONS = "https://www.google.com/s2/favicons"

TIME_LIMIT_SECONDS = 3.0
_SIZE_LIMIT = 200_000
_DOWNLOADS_AT_ONCE = 6
_WEBSITE = re.compile(r"(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})/?", re.IGNORECASE)

_SVG = "image/svg+xml"
_SVG_ROOT = "{http://www.w3.org/2000/svg}svg"
_SVG_REFERENCES = ("href", "{http://www.w3.org/1999/xlink}href")
_BITMAP_FORMATS = ("PNG", "WEBP", "ICO", "JPEG", "GIF", "BMP", "AVIF")
_DRAWN_SIZE = 256
_STORED_SIZE = 192  # the largest tile, 64 px, on a screen with 3 pixels per point
# Pillow refuses to open a picture with more than twice as many pixels, also inside an ICO file.
Image.MAX_IMAGE_PIXELS = 8_000_000
_BROKEN_PICTURE_ERRORS = (
    OSError,
    RuntimeError,
    SyntaxError,
    ValueError,
    Image.DecompressionBombError,
    subprocess.SubprocessError,
)
_DAMAGED_EXIF_ERRORS = (struct.error, TypeError, AttributeError)  # Pillow writes the data again when it turns a picture

# resvg can draw for minutes while it holds Python's global lock, and it can crash. Only a process can be stopped.
_STARTED = b"started\n"
_DRAW = f"""
import sys, resvg_py
sys.stdout.buffer.write({_STARTED})
sys.stdout.buffer.flush()
svg = sys.stdin.buffer.read().decode()
png = resvg_py.svg_to_bytes(svg_string=svg, width={_DRAWN_SIZE}, height={_DRAWN_SIZE}, skip_system_fonts=True)
sys.stdout.buffer.write(png)
"""
_logger = logging.getLogger(__name__)

_BLACK: Rgb = (0, 0, 0)
_WHITE: Rgb = (255, 255, 255)
_HUE_STEP = 15
_HUE_STEPS = 360 // _HUE_STEP


@dataclass(frozen=True)
class Icon:
    data_uri: str
    color: str


@dataclass(frozen=True)
class LogoColors:
    """The colors around a logo. The stylesheet uses them unless a dark logo would vanish on a black page."""

    background: str
    tone: Literal["bright", "dark"]
    style: str


@dataclass(frozen=True)
class _Shade:
    """A color in OKLab, where equal distances look equally different."""

    lightness: float
    a: float
    b: float

    @property
    def vividness(self) -> float:
        return math.hypot(self.a, self.b)

    @property
    def hue_step(self) -> int:
        return int(math.degrees(math.atan2(self.b, self.a)) % 360 // _HUE_STEP) % _HUE_STEPS


def find_icon(service: str, icon_field: str | None) -> Icon | None:
    """The first icon that a source has. The answer comes within the time limit, whatever the sources do."""
    deadline = time.monotonic() + TIME_LIMIT_SECONDS
    found: SimpleQueue[Icon | None] = SimpleQueue()

    def search() -> None:
        found.put(_first_icon(service, icon_field, deadline))

    # Python cannot interrupt a hanging DNS lookup or a server that sends one byte per second. It can stop waiting.
    Thread(target=search, daemon=True).start()
    try:
        return found.get(timeout=TIME_LIMIT_SECONDS)
    except Empty:
        return None


@click.command("refresh-icons")
@with_appcontext
def refresh_icons() -> None:
    """Look up the icon of every subscription again."""
    for subscription in subscription_repository.get_all_subscriptions():
        click.echo(f"{subscription.service}: {_refresh_icon(subscription)}")


def _refresh_icon(subscription: Subscription) -> str:
    icon = find_icon(subscription.service, subscription.image_url)
    if icon is None:
        return "nothing found, kept its icon" if subscription.icon else "nothing found, shows letters"
    subscription.icon = icon.data_uri
    subscription.icon_color = icon.color
    db.session.commit()  # one at a time, so an interrupted run loses nothing
    return "icon found"


def website(icon_field: str) -> str | None:
    """The domain of a website such as voyo.sk or https://voyo.sk/. An address with a path is an image link."""
    match = _WEBSITE.fullmatch(icon_field)
    return match[1] if match else None


def _first_icon(service: str, icon_field: str | None, deadline: float) -> Icon | None:
    """The first in the order of the addresses, even when a later one answers sooner."""
    answers: dict[str, SimpleQueue[tuple[str, bytes] | None]] = {
        address: SimpleQueue() for address in _addresses(service, icon_field)
    }
    waiting = deque(answers)

    def download() -> None:
        while True:
            try:
                address = waiting.popleft()
            except IndexError:
                return
            answers[address].put(_download(address, deadline))

    # Not a ThreadPoolExecutor, because Python waits for its running downloads before it exits.
    for _ in range(min(_DOWNLOADS_AT_ONCE, len(answers))):
        Thread(target=download, daemon=True).start()
    try:
        for queue in answers.values():
            answer = queue.get(timeout=max(0, deadline - time.monotonic()))
            icon = read_icon(*answer, seconds=deadline - time.monotonic()) if answer else None
            if icon:
                return icon
    except Empty:
        pass
    finally:
        waiting.clear()
    return None


def _addresses(service: str, icon_field: str | None) -> Iterator[str]:
    if icon_field:
        domain = website(icon_field)
        yield f"{WEBSITE_ICONS}?sz=128&domain={domain}" if domain else icon_field
        return
    for slug in _slugs(service):
        yield f"{DASHBOARD_ICONS}/svg/{slug}.svg"
        yield f"{DASHBOARD_ICONS}/webp/{slug}.webp"
        yield f"{SIMPLE_ICONS}/{slug.replace('-', '')}"


def _slugs(service: str) -> list[str]:
    """The names a catalog may use for a service. The last words can be its plan, so each name has one word less."""
    letters = unicodedata.normalize("NFKD", service.lower().replace("+", " plus"))
    plain = "".join(letter for letter in letters if not unicodedata.combining(letter))
    words = re.findall(r"[a-z0-9]+", plain)
    return ["-".join(words[:count]) for count in range(len(words), 0, -1)]


def _http_only() -> request.OpenerDirector:
    """Without handlers for files and other protocols, no redirect can lead to them."""
    opener = request.OpenerDirector()
    for handler in (
        request.HTTPHandler,
        request.HTTPSHandler,
        request.HTTPRedirectHandler,
        request.HTTPErrorProcessor,
        request.HTTPDefaultErrorHandler,
        request.UnknownHandler,
    ):
        opener.add_handler(handler())
    # Simple Icons refuses the default of urllib, and Cloudflare stops a client that claims to be a browser.
    opener.addheaders = [("User-Agent", "icon-lookup/1.0")]
    return opener


_http = _http_only()


def _download(address: str, deadline: float) -> tuple[str, bytes] | None:
    """The media type and the content of a picture, or None when there is none in time."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None
    data = b""
    try:
        with _http.open(iri_to_uri(address), timeout=remaining) as response:
            media_type = response.headers.get_content_type()
            if not media_type.startswith("image/"):
                return None
            while chunk := response.read1():
                data += chunk
                if len(data) > _SIZE_LIMIT or time.monotonic() > deadline:
                    return None
    except OSError, HTTPException, ValueError:
        return None
    return media_type, data


def read_icon(media_type: str, data: bytes, seconds: float = TIME_LIMIT_SECONDS) -> Icon | None:
    """None when the picture cannot be drawn in time, whatever is wrong with it."""
    deadline = time.monotonic() + seconds
    try:
        picture = _open_bitmap(_draw_svg(data, deadline) if media_type == _SVG else data)
        if media_type != _SVG:
            media_type = Image.MIME[cast(str, picture.format)]
        color = _logo_color(picture)
    except _BROKEN_PICTURE_ERRORS:
        return None
    if media_type != _SVG:
        media_type, data = _small_copy(media_type, data)
    return Icon(data_uri=f"data:{media_type};base64,{base64.b64encode(data).decode()}", color=color)


def _small_copy(media_type: str, data: bytes) -> tuple[str, bytes]:
    """The picture in the size that the page needs, or unchanged when a copy is not smaller or would look different."""
    file = io.BytesIO()
    try:
        picture = ImageOps.exif_transpose(_open_bitmap(data))
        scale = _STORED_SIZE / min(picture.size)
        profile = picture.info.get("icc_profile")
        if scale >= 1 or picture.mode in ("CMYK", "I;16") or (profile and profile[16:20] != b"RGB "):
            return media_type, data
        picture = picture.convert("RGBA" if picture.has_transparency_data else "RGB")
        size = (round(picture.width * scale), round(picture.height * scale))
        picture.resize(size, Image.Resampling.LANCZOS).save(file, "WEBP", lossless=True, icc_profile=profile)
    except (*_BROKEN_PICTURE_ERRORS, *_DAMAGED_EXIF_ERRORS) as error:
        _logger.warning("An icon keeps its size, because the smaller copy failed: %s", type(error).__name__)
        return media_type, data
    copy = file.getvalue()
    return ("image/webp", copy) if len(copy) < len(data) else (media_type, data)


def _open_bitmap(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data), formats=_BITMAP_FORMATS)


def _draw_svg(data: bytes, deadline: float) -> bytes:
    data.decode()  # Chromium shows no other encoding, whatever the file declares
    root = ElementTree.fromstring(data)
    if root.tag != _SVG_ROOT:
        raise ValueError("Browsers do not draw this file")
    for element in root.iter():
        for name in _SVG_REFERENCES:
            address = element.get(name, "#")
            if address.startswith("data:"):
                _open_bitmap(base64.b64decode(address.partition(",")[2]))  # refuses too many pixels
            elif not address.startswith("#"):
                del element.attrib[name]  # resvg would read the file from the server's disk
    svg = ElementTree.tostring(root, encoding="unicode").encode()
    try:
        drawing = subprocess.run(
            [sys.executable, "-P", "-c", _DRAW],
            input=svg,
            capture_output=True,
            check=False,
            env=os.environ | {"PYTHONPATH": os.pathsep.join(sys.path)},  # Vercel adds the packages to sys.path itself
            timeout=deadline - time.monotonic(),
        )
    except OSError as error:
        _logger.error("The process that draws SVG icons cannot start: %s", error.strerror)
        raise
    if not drawing.stdout.startswith(_STARTED):
        reason = drawing.stderr.decode(errors="replace").strip().rpartition("\n")[2]
        _logger.error("The process that draws SVG icons cannot start: exit %s, %s", drawing.returncode, reason)
    drawing.check_returncode()
    return drawing.stdout.removeprefix(_STARTED)


def _logo_color(picture: Image.Image) -> str:
    """The average of the logo's main color family. docs/specs/icons.md explains the rule."""
    areas = _areas(picture)
    shades = {color: _to_shade(color) for color in areas}
    tinted = {color: area for color, area in areas.items() if shades[color].vividness >= 0.05}
    if sum(tinted.values()) < 0.12 * sum(areas.values()) or not areas:
        return _hex(max(areas, key=areas.__getitem__, default=_BLACK))

    weights: defaultdict[int, float] = defaultdict(float)
    for color, area in tinted.items():
        for neighbor in (-1, 0, 1):
            weights[(shades[color].hue_step + neighbor) % _HUE_STEPS] += area * shades[color].vividness
    main_step = max(weights, key=weights.__getitem__)
    family = {
        color: area
        for color, area in tinted.items()
        if (shades[color].hue_step - main_step) % _HUE_STEPS in {_HUE_STEPS - 1, 0, 1}
    }

    family_area = sum(family.values())
    largest = max(family, key=family.__getitem__)
    if family[largest] >= 0.9 * family_area:
        return _hex(largest)
    return _hex(
        _to_rgb(
            _Shade(
                lightness=sum(shades[color].lightness * area for color, area in family.items()) / family_area,
                a=sum(shades[color].a * area for color, area in family.items()) / family_area,
                b=sum(shades[color].b * area for color, area in family.items()) / family_area,
            )
        )
    )


def _areas(picture: Image.Image) -> Counter[Rgb]:
    """How many pixels have each color, without the transparent and the near-white ones."""
    picture.thumbnail((_DRAWN_SIZE, _DRAWN_SIZE), Image.Resampling.NEAREST)  # keeps the exact colors
    pixels = picture.convert("RGBA").getcolors(_DRAWN_SIZE * _DRAWN_SIZE)
    areas: Counter[Rgb] = Counter()
    for area, (red, green, blue, alpha) in cast(list[tuple[int, tuple[int, int, int, int]]], pixels):
        if alpha > 250 and min(red, green, blue) < 240:
            areas[red, green, blue] += area
    return areas


def _to_shade(color: Rgb) -> _Shade:
    red, green, blue = (_to_linear(channel) for channel in color)
    long = math.cbrt(0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue)
    medium = math.cbrt(0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue)
    short = math.cbrt(0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue)
    return _Shade(
        lightness=0.2104542553 * long + 0.793617785 * medium - 0.0040720468 * short,
        a=1.9779984951 * long - 2.428592205 * medium + 0.4505937099 * short,
        b=0.0259040371 * long + 0.7827717662 * medium - 0.808675766 * short,
    )


def _to_rgb(shade: _Shade) -> Rgb:
    long = (shade.lightness + 0.3963377774 * shade.a + 0.2158037573 * shade.b) ** 3
    medium = (shade.lightness - 0.1055613458 * shade.a - 0.0638541728 * shade.b) ** 3
    short = (shade.lightness - 0.0894841775 * shade.a - 1.291485548 * shade.b) ** 3
    return (
        _from_linear(4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short),
        _from_linear(-1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short),
        _from_linear(-0.0041960863 * long - 0.7034186147 * medium + 1.707614701 * short),
    )


def logo_colors(background: str) -> LogoColors:
    """The background is the exact color of the logo, and only the text adapts."""
    color = (int(background[1:3], 16), int(background[3:5], 16), int(background[5:7], 16))
    ink = _WHITE if _contrast(_WHITE, color) >= 4.5 else _BLACK
    soft = ink
    for percent in range(2, 50, 2):
        softer = _mix(ink, color, percent)
        if _contrast(softer, color) < 4.6:
            break
        soft = softer
    line = _mix(color, ink, 28)
    return LogoColors(
        background=background,
        tone="dark" if max(color) < 48 else "bright",
        style=f"--logo: {background}; --logo-ink: {_hex(ink)}; --logo-soft: {_hex(soft)}; --logo-line: {_hex(line)}",
    )


def _contrast(one: Rgb, other: Rgb) -> float:
    """The contrast ratio of WCAG, from 1 to 21."""
    darker, lighter = sorted(_luminance(color) for color in (one, other))
    return (lighter + 0.05) / (darker + 0.05)


def _luminance(color: Rgb) -> float:
    red, green, blue = (_to_linear(channel) for channel in color)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _mix(color: Rgb, other: Rgb, percent: int) -> Rgb:
    red, green, blue = (
        (start * (100 - percent) + end * percent + 50) // 100 for start, end in zip(color, other, strict=True)
    )
    return red, green, blue


def _to_linear(channel: int) -> float:
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _from_linear(value: float) -> int:
    value = min(1, max(0, value))
    return round(255 * (12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055))


def _hex(color: Rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)
