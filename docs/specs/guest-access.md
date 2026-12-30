# Guest access

Status: settled. The design ran as a spike against a copy of the app, and its tests pass.

## What each person gets

| | Guest | Owner |
| --- | --- | --- |
| Services, categories, dates, schedules, status, icons | Yes | Yes |
| Order by cost, share of spending | Yes, whole percents | Yes, whole percents |
| Charge, monthly cost, yearly cost, totals | No | Yes |
| Payment method | No | Yes |
| Calendar link and token | No | Yes |
| Editor, add, update, delete | No, redirected to `/login` | Yes |

## How it works

Two existing mechanisms do the work.

1. **Routes stay closed by default.** `auth_required` in `src/subs/__init__.py` already blocks every endpoint that is not in `public_endpoints`. Add `subscriptions.index` to that set and nothing else.
2. **One module builds the page.** `render_dashboard()` in a new `src/subs/dashboard_page.py` passes two things to the template. `rows` holds public facts. `owner` holds everything private, and it is `None` for a guest.

This line is the only place that decides what a guest sees:

```python
owner = _owner_view(data) if is_owner() else None
```

The template never receives a `Subscription` model or the `DashboardData` object. A template that asks for `row.cost` prints nothing, because public rows have no such field.

```python
@dataclass(frozen=True)
class PublicRow:
    id: int
    service: str
    category: str
    active: bool
    event_date: date | None
    cost_rank: int  # 0 is the most expensive
    share_percent: int  # share of yearly spending


@dataclass(frozen=True)
class OwnerView:
    monthly_total: str
    yearly_total: str
    amounts: dict[int, Amounts]  # charge, monthly, yearly, payment method
    calendar_feed_url: str
```

The real `PublicRow` also needs the schedule, the access date for the note, the icon, its color, and the letters. The page also needs public shares by category and the number of charges per month. Guests never see the start date or the text of the icon field, so neither belongs in a public row.

## Login

- Keep the path `POST /login`. The Vercel Firewall rate limit matches it.
- `GET /login` renders the guest dashboard with the login form open. Redirects land there, and the navbar link works without JavaScript.
- A wrong passphrase redirects to `/login`, which shows the error in the form. The browser then has no page that would send the mistyped passphrase again.
- Login and logout redirect to `/`.
- Logout needs no CSRF token. The token of a page expires after an hour, and "Log out" must work on an older page. Another site can therefore log you out, and nothing else.

## Caching and search engines

- Send `Cache-Control: no-store` on every response, also to guests. Back then shows no amounts after a logout. It also does not restore the login form, which in Chromium still held the passphrase. [knowledge.md](../knowledge.md) says what each browser does.
- Keep the login in its own cookie, not in the session. Only a login and a logout write that cookie. An answer that changes the session sends back everything that its request knew, so the answer to a slow save could bring a login back after the logout.
- Send `X-Robots-Tag: noindex` on the dashboard. This is a default I chose, because the page is for friends and not for search results.

## Tests that must exist

The spike has all four.

1. A guest visits every reachable page, including a wrong login and a blocked update. The body and headers contain no amount, payment method, `€`, calendar path, or token.
2. The owner's page contains those same values. Without this test, the first one could pass on an empty page.
3. A loop over `app.url_map` asserts that every endpoint outside the public set redirects to `/login`, for every method. New routes are covered automatically.
4. Logout hides the values again.

I checked that the tests can fail by adding four faults: owner data sent to everyone, a payment method in a `title` attribute, the editor route opened, and the delete route opened. The tests caught all four.

Nine existing tests need changes. Some expect `/` to redirect, and others read the old template.

## What guests can still work out

- One known price reveals the approximate scale. If Netflix costs 13.99€ and is 9% of spending, the total is roughly 155€ a month. You accepted this. Whole percents keep it approximate.
- A subscription that has not started yet shows its first charge, which is its start date.
- One known price and the percents give the other prices within about ±12%. Somebody who saves the page after each change of the list gets closer. In a simulation it was about ±2% after 15 changes. You accepted this too.
- A login cookie that was copied before the logout still works for up to 31 days after the login, because the server keeps no list of logins. A new `SECRET_KEY` ends every login at once.
- The page now queries the database for every visitor. Today a visitor without a login never reaches the database.

## What stays in the owner's browser after a logout

Guest access protects against people on other machines. Somebody who holds the owner's unlocked device is not part of it. You accepted these limits:

- Safari's engine keeps a picture of each page and shows it during a swipe back, so amounts are visible for a moment. This was seen in WebKit on a Mac, and not tried in the Safari app or on an iPhone. `no-store`, `Clear-Site-Data`, and hiding the page when it unloads did not help.
- The browser can keep a sent form when JavaScript is off, or when the answer is not a page of the app, such as an error 500. Back and Reload can send it to the server again, and the developer tools show what was typed, also a passphrase.
- The clipboard keeps a copied calendar link.

## Rejected

- **Checks in the template.** Each new field would be a new chance to leak.
- **Hiding values with CSS or JavaScript.** The values would still reach the browser.
- **A separate guest template.** Two templates drift apart.
