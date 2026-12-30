# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Subs is a personal, single-user subscription tracker: a server-rendered Flask app (Python 3.15+, uv) on PostgreSQL, with a small Vite/Tailwind/daisyUI frontend, deployed to Vercel.

## Commands

```bash
uv sync && npm install                          # install dependencies
uv run flask --app app db upgrade               # apply migrations
npm run dev                                     # Vite dev server on :5173 (run alongside Flask)
uv run flask run --debug                        # Flask dev server

uv run pytest                                   # all tests
uv run pytest tests/test_recurrence.py          # one file
uv run pytest tests/test_recurrence.py::test_month_end_anchor_clamps_without_drifting
uv run ruff check .                             # lint
uv run ruff format .                            # format
uv run ty check                                 # type check

uv run flask --app app db migrate -m "message"  # autogenerate a migration
npm run build                                   # production assets into public/assets
```

Local setup needs a `.env` copied from `.env.example`. `create_app` validates every setting at startup and raises if one is missing or malformed (the secret key and calendar token must be at least 32 characters; only PostgreSQL URLs are accepted).

## Architecture

Requests flow through `blueprints` → `forms` → `services` → `repositories` → `models` (all in `src/subs/`):

- **Forms** own input validation. `service_values()` returns a `SubscriptionInput`, the typed kwargs of `create_subscription`/`update_subscription`, so a new subscription field must be added to that type in `services/subscription.py` and to the form.
- **Services** own business rules and the transaction. Repository functions only add, delete, or query; `_commit()` in `services/subscription.py` commits and translates `IntegrityError` into domain errors. Routes turn those errors into form field errors and re-render with a 422.
- **Auth** is an app-wide `before_request` in `src/subs/__init__.py`. Every endpoint requires a session unless it is listed in `public_endpoints`. The calendar feed is public but guarded by the token in its URL.

### Dates and recurrence

All recurrence logic is in `services/subscription.py` and is shared by the dashboard and the iCalendar feed.

- `start_date` is the original charge date and the permanent recurrence anchor. Renewals are always computed as anchor + n intervals, never from the previous renewal, so month-end dates clamp without drifting.
- `billing_date_offset` (may be negative) shifts the *access* date relative to the *billing* date. The dashboard's next date and calendar events are access dates.
- Get "today" from `local_today(current_app.config["TIMEZONE"])`, not `date.today()`.

Cancelling sets `end_date` to the next billing date after today plus the offset; reactivating clears it. While a subscription stays cancelled, only `service`, `url`, and `image_url` can change. This rule is enforced in three places that must agree: `update_subscription`, `CANCELLED_PROTECTED_FIELDS` in `forms/editor.py` (used by the update route), and the `data-cancelled-protected` fields in `editor.html`/`editor.mjs`.

### Money

Normalized monthly/yearly costs are exact `Fraction`s; rounding happens only on display, through `format_eur` (the `eur` template filter). Floats are used only for chart and sort values sent to the browser.

### Frontend

- There is one main page. `/` and `/subscriptions/<id>` both render `dashboard.html`, the latter with the editor dialog open. `editor.mjs` then switches between them on the client using the History API, so URL or editor-state changes need edits on both sides.
- The server passes data to JS through the JSON `<script>` tags at the end of `dashboard.html`; `main.js` reads them. JS finds elements by `data-*` attributes and ids in the templates.
- Subscriptions are rendered twice, as table rows and as mobile cards. Sorting and filtering in `subscriptions.mjs` update both, matching them by `data-subscription-id`.
- `assets.py` picks asset URLs by `APP_ENV`: the Vite dev server in development, none in test, and fixed `/assets/main.js` and `/assets/main.css` in production. Vite is configured to emit those unhashed names, and there is no manifest. Flask has no static folder; Vercel serves `public/`.

## Tests

Tests do not need a database. The `repository` fixture in `tests/conftest.py` monkeypatches the repository functions and `db.session.commit`/`rollback` with an in-memory list, while routes, forms, and services run for real. Consequences:

- Call repository functions through the module (`subscription_repository.x()`). A name imported directly must also be patched separately, as is done for `services/calendar.py`. New repository functions need a patch too.
- Queries and constraints are not covered by the test suite. CI only checks that migrations apply and match the models. Use the `verify-subs` skill to exercise the app against a real database.

## Migrations

Enums are native PostgreSQL types storing the enum *values*. Changing a member needs a hand-written `ALTER TYPE` migration, as in `e83b9a025f14`. `Category` values are also hardcoded in `assets/js/chart.mjs` and have matching `--category-*` colors in `assets/app.css`.

## Deployment

Pushing to `main` deploys to production through `.github/workflows/deploy.yml` (Vercel's own Git deployments are disabled). It runs `ci.yml` first, the same checks pull requests get: lint, format, types, tests, migrations against an empty database, model drift (`flask db check`) and the frontend build. After the build it applies pending migrations to production (`PRODUCTION_DATABASE_URL` secret), then deploys. The old code keeps running against the new schema until the deploy finishes, and stays if it fails, so migrations must be backward compatible: remove or rename a column only after a release that no longer uses it.

`main` only accepts squash-merged pull requests with a passing `check` job.

Login rate limiting is not in the app; it is a Vercel Firewall rule on `POST /login`, configured in the dashboard.
