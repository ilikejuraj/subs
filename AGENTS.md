# AGENTS.md

This file provides guidance to coding agents that work in this repository. `CLAUDE.md` only imports it, because Claude Code reads that name.

Subs is a personal, single-user subscription tracker: a server-rendered Flask app (Python 3.15+, uv) on PostgreSQL, with a small TypeScript and plain CSS frontend built by Vite, deployed to Vercel.

## Commands

```bash
uv sync && bun install                          # install dependencies
uv run flask --app app db upgrade               # apply migrations
bun run dev                                     # Vite dev server on :5173 (run alongside Flask)
uv run flask run --debug                        # Flask dev server

uv run pytest                                   # all tests
uv run pytest tests/test_recurrence.py          # one file
uv run pytest tests/test_recurrence.py::test_month_end_anchor_clamps_without_drifting
uv run ruff check .                             # lint
uv run ruff format .                            # format
uv run ty check                                 # type check

uv run flask --app app db migrate -m "message"  # autogenerate a migration
uv run flask --app app refresh-icons            # look up the icon of every subscription again
bun run build                                   # production assets into public/assets
bun run typecheck                               # type check the TypeScript
```

Local setup needs a `.env` copied from `.env.example`. `create_app` validates every setting at startup and raises if one is missing or malformed (the secret key and calendar token must be at least 32 characters; only PostgreSQL URLs are accepted).

## Architecture

Requests flow through `blueprints` → `forms` → `services` → `repositories` → `models` (all in `src/subs/`):

- **Forms** own input validation. `service_values()` returns a `SubscriptionInput`, the typed kwargs of `create_subscription`/`update_subscription`, so a new subscription field must be added to that type in `services/subscription.py` and to the form.
- **Services** own business rules and the transaction. Repository functions only add, delete, or query; `_commit()` in `services/subscription.py` commits and translates `IntegrityError` into domain errors. Routes turn those errors into form field errors and re-render with a 422.
- **Auth** is an app-wide `before_request` in `src/subs/__init__.py`. Every endpoint requires a login unless it is listed in `public_endpoints`. The calendar feed is public but guarded by the token in its URL. `/` is public and shows guests the page without private values. `/login` is the same page with the login form open. Every response is `no-store`, so after logging out, Back shows neither amounts nor a login form that still holds the passphrase.
- **The login is not in the session.** It has its own signed cookie, which only a login and a logout write. A response that changes the session sends back everything that its request knew, so the answer to a slow save would undo a logout. `is_owner` in `login.py` reads the cookie. Ask it, and never store a login anywhere else.

### Dates and recurrence

All recurrence logic is in `services/subscription.py` and is shared by the dashboard and the iCalendar feed.

- `start_date` is the original charge date and the permanent recurrence anchor. Renewals are always computed as anchor + n intervals, never from the previous renewal, so month-end dates clamp without drifting.
- `billing_date_offset` (may be negative) shifts the *access* date relative to the *billing* date. The page shows billing dates and mentions the access date in a note. Calendar events are access dates.
- Get "today" from `local_today(current_app.config["TIMEZONE"])`, not `date.today()`.

Cancelling sets `end_date` to the next billing date after today plus the offset; reactivating clears it. While a subscription stays cancelled, only `service` and `image_url` can change. This rule is enforced in three places that must agree: `update_subscription`, `locked_values` in `forms/editor.py` (used by the update route), and the `<fieldset id="billing-details">` in `editor.html`. Browsers do not submit a disabled fieldset, so `editor.ts` adds its values back when the form is sent, which saves edits made just before cancelling. Without JavaScript, the update route fills in the saved values.

### Money

Normalized monthly/yearly costs are exact `Fraction`s; rounding happens only on display, through `format_eur` in `dashboard_page.py`. Floats are used only for the widths of bars.

### Icons

`services/icons.py` finds icons and reads the color of a logo. `docs/specs/icons.md` has the rules. `image_url` is the icon field, an image link or a website. `icon` is the stored copy as a data URI, and `icon_color` is the color of its logo.

- A save looks the icon up only when the name or the icon field changed. `find_icon` returns `None` for every failure and never takes longer than 3 seconds, so it cannot block a save.
- The lookup drops the last words of a name one by one, so a plan in the name does not matter. It asks both catalogs for the longer name first, because a shorter one can be another product.
- Pages load icons only from the database. Never put an outside address into an `src`.
- `logo_colors` calculates all colors around a logo. Templates and `editor.ts` only copy its `data-logo` and `style`.
- Flashed messages are in the session cookie, which browsers limit to 4 KB. `notify` in `dashboard_page.py` flashes the subscription's ID and colors, and the page adds the icon.

### Frontend

- There is one main page. `/`, `/subscriptions/add` and `/subscriptions/<id>` all render `dashboard.html`, the last two with the editor open. `dashboard_page.py` is the only module that builds it. It passes the template three view objects and never a model: `page` holds what anyone may see, `owner` holds amounts, payment methods and the calendar link, and `editor` holds the open form.
- `owner` is `None` for a guest, and one line in `render_dashboard` decides that. `page` must not hold a start date, the text of the icon field, or a number calculated from a cost, except a whole percent. The width of a bar is such a number too, so guests get bars of the number of charges.
- Python computes every date, sum, share, group and letter. The page works without JavaScript, so sorting is a link, and the delete question is `?delete=1`.
- `assets/editor.ts` fetches the editor's page on `pointerdown` and moves its form into the dialog, with the History API for the address. While you type, it asks `GET /subscriptions/preview` for the letters, the next charges and the end date. That answers at once. The icon can take seconds, so a second request with the header `Look-Up-Icon` asks for it, only after the name or the icon field changed. It is a header because another website can open the address with any parameters, but cannot send a header. Never send the cost or the payment method there, because query strings end up in logs.
- `assets/login.ts` opens the login form in place, because an iPhone shows the keyboard only when the focus follows a tap. It gets a new CSRF token before it sends the form, because the tab can be older than its token.
- `assets/main.ts` calls `history.replaceState` on every page, so that Back does not send a rejected form again after a logout. `POST /login` answers a wrong passphrase with a redirect for the same reason. `docs/knowledge.md` says what each browser does.
- The scripts find elements by `data-*` attributes and ids in the templates. TypeScript is strict, without casts.
- `assets/app.css` is plain CSS. One rule near its end gives every control its hover, pressed and focus look from `--base` and `--tint`. The header, the editor and notifications take their colors from `--day` and its three companions, which come from the logo through `[data-logo]`. The header is `position: sticky` only so that Safari colors the browser's top area. `docs/knowledge.md` explains it.
- `assets.py` picks asset URLs by `APP_ENV`: the Vite dev server in development, none in test, and fixed `/assets/main.js` and `/assets/main.css` in production. Vite is configured to emit those unhashed names, and there is no manifest. Flask has no static folder; Vercel serves `public/`, so the icon of the app is missing in development. `public/favicon.svg` is its source, with an S from Inter Bold. `favicon.ico` (16, 32 and 48 px) and `apple-touch-icon.png` (180 px, without round corners, because iOS adds them) are drawn from it.

## Tests

Tests do not need a database. The `repository` fixture in `tests/conftest.py` monkeypatches the repository functions and `db.session.commit`/`rollback` with an in-memory list, and `icons.find_icon` with a mock that finds nothing, while routes, forms, and services run for real. Consequences:

- Call repository functions through the module (`subscription_repository.x()`). A name imported directly must also be patched separately, as is done for `services/calendar.py`. New repository functions need a patch too.
- The tests have no network. A test that tries to reach another host fails. `tests/test_icons.py` runs the real lookup against a server on `127.0.0.1`.
- `tests/test_guest_access.py` changes every private value and expects the same page for guests. It also tries every route in `app.url_map` without a login, so new routes are covered.
- Queries and constraints are not covered by the test suite. CI only checks that migrations apply and match the models. Use the `verify-subs` skill to exercise the app against a real database.

## Migrations

Enums are native PostgreSQL types storing the enum *values*. Changing a member needs a hand-written `ALTER TYPE` migration, as in `e83b9a025f14`. Each `Category` value also has its colors in a `[data-category="…"]` rule in `assets/app.css`. A new one also needs a higher `--count` and one more `--index` rule there, because the highlight in the editor moves by the position of the choice.

## Deployment

Pushing to `main` deploys to production through `.github/workflows/deploy.yml` (Vercel's own Git deployments are disabled). It runs `ci.yml` first, the same checks pull requests get: lint, format, types in Python and TypeScript, tests, migrations against an empty database, model drift (`flask db check`) and the frontend build. After the build it applies pending migrations to production (`PRODUCTION_DATABASE_URL` secret), then deploys. The old code keeps running against the new schema until the deploy finishes, and stays if it fails, so migrations must be backward compatible: remove or rename a column only after a release that no longer uses it.

`main` only accepts squash-merged pull requests with a passing `check` job.

A release has the same version in `pyproject.toml`, `package.json` and `uv.lock` (run `uv lock`). Its tag, such as `v2.0.0`, belongs on the squash commit on `main`, so create it after the merge.

After a change to the icon lookup, `.github/workflows/refresh-icons.yml` runs `refresh-icons` on production. It starts only by hand. A deploy does not run it, because a catalog that fails for a moment can replace a good icon with the one of a shorter name. Its log is public, so it shows counts and no names.

GitHub sends security alerts for `uv.lock`, but it does not read `bun.lock`. `.github/workflows/audit.yml` runs `bun audit` every week and when `bun.lock` changes. It does not block a merge or a deploy.

Login rate limiting is not in the app; it is a Vercel Firewall rule on `POST /login`, configured in the dashboard.
