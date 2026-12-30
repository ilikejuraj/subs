# Spike source

Throwaway code that worked, kept as a reference. Do not copy it unchanged. The guest and editor spikes are older than some decisions. They still contain the service link, client-side sorting, the old date format, and the old addresses of the editor. The guest spike ran on a copy of the app at commit `4adaacd`, and the frontend spike ran on the app's real forms and services with a list instead of a database.

## Guest access: the page module

```python
"""Everything the dashboard page shows. The only place that decides what a guest sees."""

from dataclasses import dataclass
from datetime import date

from flask import current_app, render_template, session, url_for

from subs.formatting import format_eur
from subs.forms.auth import LoginForm
from subs.repositories import subscription as subscription_repository
from subs.services.dashboard import DashboardData, build_dashboard_data
from subs.services.subscription import local_today


@dataclass(frozen=True)
class PublicRow:
    id: int
    service: str
    category: str
    url: str | None
    active: bool
    event_date: date | None
    cost_rank: int
    share_percent: int


@dataclass(frozen=True)
class Amounts:
    charge: str
    monthly: str
    yearly: str
    payment_method: str


@dataclass(frozen=True)
class OwnerView:
    monthly_total: str
    yearly_total: str
    amounts: dict[int, Amounts]
    calendar_feed_url: str


def render_dashboard(login_form: LoginForm | None = None) -> str:
    data = build_dashboard_data(
        subscription_repository.get_all_subscriptions(), local_today(current_app.config["TIMEZONE"])
    )
    return render_template(
        "guest_spike.html",
        rows=_public_rows(data),
        owner=_owner_view(data) if session.get("authenticated") else None,
        login_form=login_form or LoginForm(),
        login_open=login_form is not None,
    )


def _public_rows(data: DashboardData) -> list[PublicRow]:
    by_cost = sorted(data.rows, key=lambda row: (-row.yearly_cost, row.subscription.service))
    rank = {row.subscription.id: index for index, row in enumerate(by_cost)}
    return [
        PublicRow(
            id=row.subscription.id,
            service=row.subscription.service,
            category=row.subscription.category.value,
            url=row.subscription.url,
            active=row.subscription.active,
            event_date=row.next_access_date if row.subscription.active else row.subscription.end_date,
            cost_rank=rank[row.subscription.id],
            share_percent=round(100 * row.yearly_cost / data.yearly_spend)
            if row.subscription.active and data.yearly_spend
            else 0,
        )
        for row in data.rows
    ]


def _owner_view(data: DashboardData) -> OwnerView:
    return OwnerView(
        monthly_total=format_eur(data.monthly_spend),
        yearly_total=format_eur(data.yearly_spend),
        amounts={
            row.subscription.id: Amounts(
                charge=format_eur(row.subscription.cost),
                monthly=format_eur(row.monthly_cost),
                yearly=format_eur(row.yearly_cost),
                payment_method=row.subscription.payment_method.value,
            )
            for row in data.rows
        },
        calendar_feed_url=url_for("calendar.ical", token=current_app.config["CALENDAR_FEED_TOKEN"], _external=True),
    )
```

## Guest access: the tests

```python
from datetime import date
from decimal import Decimal
import pytest
from conftest import TEST_PASSPHRASE
from factories import make_subscription
from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.payment_method import PaymentMethod

PUBLIC = {"subscriptions.index", "auth.login", "auth.logout", "calendar.ical"}
SECRETS = (
    "7391.17",
    "7,391.17",
    "7391,17",
    "88694.04",
    "88,694.04",
    "643.21",
    "53.60",
    "89337.25",
    "89,337.25",
    "7444.77",
    "7,444.77",
    "MasterCard",
    "VISA",
    "€",
    "/calendar/",
)


@pytest.fixture
def filled(repository):
    repository.rows += [
        make_subscription(id=1, service="Alpha", cost=Decimal("7391.17")),
        make_subscription(
            id=2,
            service="Beta",
            cost=Decimal("643.21"),
            billing_period=BillingPeriod.YEAR,
            payment_method=PaymentMethod.MBANK_VISA,
        ),
        make_subscription(id=3, service="Gone", cost=Decimal("7391.17"), active=False, end_date=date(2026, 12, 1)),
    ]


def pages(client):
    yield client.get("/")
    yield client.get("/login")
    yield client.post("/login", data={"passphrase": "wrong"})
    yield client.post("/login", data={})
    yield client.get("/subscriptions/1", follow_redirects=True)
    yield client.post("/subscriptions/1/update", data={"cost": "1"}, follow_redirects=True)
    yield client.post("/logout", follow_redirects=True)


def test_guest_never_receives_private_values(app, filled):
    for r in pages(app.test_client()):
        sent = r.get_data(as_text=True) + str(r.headers)
        assert r.status_code == 200 and "Alpha" in sent
        assert [s for s in (*SECRETS, app.config["CALENDAR_FEED_TOKEN"]) if s in sent] == []


def test_owner_receives_them(authenticated_client, filled):
    r = authenticated_client.get("/")
    sent = r.get_data(as_text=True)
    assert all(s in sent for s in ("7,391.17€", "MasterCard", "VISA", "/calendar/"))
    assert r.headers["Cache-Control"] == "no-store"


def test_every_other_route_needs_login(app, repository, filled):
    before = [vars(r).copy() for r in repository.rows]
    for rule in app.url_map.iter_rules():
        if rule.endpoint in PUBLIC:
            continue
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            r = app.test_client().open(rule.rule.replace("<int:subscription_id>", "1"), method=method)
            assert (r.status_code, r.headers["Location"]) == (302, "/login"), rule
    repository.commit.assert_not_called()
    assert len(repository.rows) == len(before)


def test_session_end_hides_values_again(app, filled):
    c = app.test_client()
    c.post("/login", data={"passphrase": TEST_PASSPHRASE})
    assert "€" in c.get("/").text
    c.post("/logout")
    assert "€" not in c.get("/").text
```

## Frontend: opening a server-rendered editor

```ts
import { need } from "./dom";
const isEditor = (path: string): boolean => /^\/subscriptions\/(\d+|add)$/.test(path);
export const initEditor = (): void => {
  const dialog = document.querySelector<HTMLDialogElement>("#editor");
  if (!dialog) return;
  const wire = (): void => {
    const service = need("[name=service]", HTMLInputElement, dialog);
    const link = need("[name=image_url]", HTMLInputElement, dialog);
    const preview = need("#icon-preview", HTMLSpanElement, dialog);
    const showIcon = async (): Promise<void> => {
      const response = await fetch(`/icon?${new URLSearchParams({ service: service.value, image_url: link.value })}`);
      const icon = response.ok ? await response.text() : "";
      preview.replaceChildren(icon ? Object.assign(new Image(), { src: icon, alt: "" }) : service.value.slice(0, 1).toUpperCase());
    };
    service.addEventListener("change", showIcon);
    link.addEventListener("change", showIcon);
    const status = dialog.querySelector<HTMLSelectElement>("[name=active]");
    status?.addEventListener("change", () => {
      need("#details", HTMLFieldSetElement, dialog).disabled = status.value === "false";
      need("#locked-help", HTMLParagraphElement, dialog).hidden = status.value !== "false";
    });
    // Disabled fields are not submitted, but edits made before choosing Cancelled must still be saved.
    need("form", HTMLFormElement, dialog).addEventListener("formdata", (event) => {
      for (const field of dialog.querySelectorAll<HTMLInputElement | HTMLSelectElement>("#details :is(input, select)")) {
        if (field instanceof HTMLInputElement && field.type === "radio" && !field.checked) continue;
        event.formData.set(field.name, field.value);
      }
    });
    dialog.querySelector("#delete")?.addEventListener("submit", (event) => { if (!confirm(`Delete ${service.value}?`)) event.preventDefault(); });
    if (!dialog.open) dialog.showModal();
  };
  const show = async (path: string): Promise<void> => {
    if (!isEditor(path)) return dialog.close();
    const response = await fetch(path);
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const editor = page.querySelector("#editor[data-open]");
    if (!response.ok || !editor) return location.assign(path);
    dialog.replaceChildren(...editor.childNodes);
    wire();
  };
  const close = (): void => { if (history.state?.editor) history.back(); else location.assign("/"); };
  document.addEventListener("click", (event) => {
    const link = (event.target as Element).closest("a");
    if (!link || event.metaKey || event.ctrlKey) return;
    if (link.matches("[data-close]")) { event.preventDefault(); close(); }
    else if (link.origin === location.origin && isEditor(link.pathname)) { event.preventDefault(); history.pushState({ editor: true }, "", link.pathname); void show(link.pathname); }
  });
  dialog.addEventListener("cancel", (event) => { event.preventDefault(); close(); });
  addEventListener("popstate", () => void show(location.pathname));
  if (dialog.dataset.open !== undefined) wire();
};
```

## Frontend: the editor template

```jinja
{% macro field(f) %}
  <label>{{ f.label.text }} {{ f(aria_invalid=(f.errors|length > 0)|tojson, aria_describedby=f.id ~ "-error", **kwargs) }}</label>
  <p id="{{ f.id }}-error" class="error">{{ f.errors|join(" ") }}</p>
{% endmacro %}
<form method="post" action="{{ editing.action }}" novalidate>
  {{ form.hidden_tag() }}
  <h2 id="editor-title">{{ editing.title }}</h2>
  <span id="icon-preview" class="icon">{{ editing.letters }}</span>
  {{ field(form.service) }}
  {% if editing.id %}{{ field(form.active) }}{% endif %}
  <fieldset id="details" {% if locked %}disabled{% endif %}>
    <legend>Billing</legend>
    {{ field(form.category) }}{{ field(form.start_date, type="text") }}{{ field(form.billing_interval) }}{{ field(form.billing_period) }}{{ field(form.billing_date_offset) }}{{ field(form.payment_method) }}{{ field(form.cost) }}
  </fieldset>
  <p id="locked-help" {% if not locked %}hidden{% endif %}>Set the status to Active to change the billing details.</p>
  {{ field(form.url) }}{{ field(form.image_url) }}
  <a href="/" data-close>Close</a><button>Save</button>
</form>
{% if editing.id %}<form id="delete" method="post" action="/subscriptions/{{ editing.id }}/remove">{{ delete_form.hidden_tag() }}<button>Delete</button></form>{% endif %}
```

## Frontend: sort and filter

```ts
import { need } from "./dom";
type Sort = "next" | "name" | "cost";
const isSort = (value: string): value is Sort => ["next", "name", "cost"].includes(value);
const compare: Record<Sort, (a: DOMStringMap, b: DOMStringMap) => number> = {
  next: (a, b) => (a.next || "9999").localeCompare(b.next || "9999"),
  name: (a, b) => (a.name ?? "").localeCompare(b.name ?? ""),
  cost: (a, b) => Number(a.cost) - Number(b.cost),
};
export const initList = (): void => {
  const list = need("#list", HTMLUListElement);
  const sort = need("#sort", HTMLSelectElement);
  const filter = need("#filter", HTMLSelectElement);
  const empty = need("#empty", HTMLParagraphElement);
  const rows = [...list.querySelectorAll("li")];
  const update = (): void => {
    const key = isSort(sort.value) ? sort.value : "next";
    list.append(...rows.toSorted((a, b) => compare[key](a.dataset, b.dataset)));
    for (const row of rows) row.hidden = filter.value !== "all" && (row.dataset.active === "true") !== (filter.value === "active");
    empty.hidden = rows.some((row) => !row.hidden);
  };
  sort.addEventListener("change", update);
  filter.addEventListener("change", update);
  update();
};
```

## Frontend: typed element lookup

```ts
export const need = <T extends Element>(selector: string, type: new () => T, root: ParentNode = document): T => {
  const element = root.querySelector(selector);
  if (!(element instanceof type)) throw new Error(`Missing ${selector}`);
  return element;
};
```

## Icons: reading the logo color

```python
import io
import math
from collections import Counter

import resvg_py
from PIL import Image


def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def gam(c):
    c = min(1, max(0, c))
    return round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))


def lch(h):
    r, g, b = (lin(int(h[i : i + 2], 16)) for i in (1, 3, 5))
    l, m, s = (
        x ** (1 / 3)
        for x in (
            0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
            0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
            0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b,
        )
    )
    L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s
    b = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def raw(L, C, h):
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l, m, s = (
        (L + 0.3963377774 * a + 0.2158037573 * b) ** 3,
        (L - 0.1055613458 * a - 0.0638541728 * b) ** 3,
        (L - 0.0894841775 * a - 1.291485548 * b) ** 3,
    )
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
    )


def top(L, h):
    C = 0.4
    while any(v < -0.0005 or v > 1.0005 for v in raw(L, C, h)):
        C -= 0.002
    return C


hexa = lambda L, C, h: "#%02x%02x%02x" % tuple(gam(v) for v in raw(L, C, h))


def pixels(kind, data, size=256):
    if "svg" in kind:
        data = bytes(resvg_py.svg_to_bytes(svg_string=data.decode("utf8"), width=size))
    return Counter(p[:3] for p in Image.open(io.BytesIO(data)).convert("RGBA").get_flattened_data() if p[3] > 250)


def color(kind, data):
    c = Counter({p: k for p, k in pixels(kind, data).items() if min(p) < 240})
    n = sum(c.values())  # white backgrounds do not count
    hx = lambda p: "#%02x%02x%02x" % p
    L = {p: lch(hx(p)) if any(p) else (0, 0, 0) for p in c}
    if not n:
        return "#000000", "neutral"
    T = {p: k for p, k in c.items() if L[p][1] >= 0.05}
    if sum(T.values()) < 0.12 * n:
        return hx(max(c, key=c.get)), "neutral"
    slot = lambda p: int(L[p][2] // 15)
    fam = Counter()
    for p, k in T.items():
        for d in (-1, 0, 1):
            fam[(slot(p) + d) % 24] += k * L[p][1]  # 45 degree windows
    h = fam.most_common(1)[0][0]
    F = {p: k for p, k in T.items() if (slot(p) - h) % 24 in (23, 0, 1)}
    w = sum(F.values())
    lab = [
        sum(k * v for v, k in ((x, k) for x, k in zip(col, F.values()))) / w
        for col in zip(
            *(
                (L[p][0], L[p][1] * math.cos(math.radians(L[p][2])), L[p][1] * math.sin(math.radians(L[p][2])))
                for p in F
            )
        )
    ]
    big = max(F, key=F.get)  # one flat color stays exact
    return (
        (hx(big), "one shade")
        if F[big] >= 0.9 * w
        else (hexa(lab[0], math.hypot(lab[1], lab[2]), math.degrees(math.atan2(lab[2], lab[1])) % 360), "average")
    )
```
