# Overhaul plan

Status: finished. The decisions are in [decisions.md](decisions.md). [handoff.md](handoff.md) says how this plan was run.

PR 0 to PR 8, plus the small PRs 4b, 7b and 7c, one at a time, in this order. The next one starts only after the previous one is reviewed, merged, and deployed. Each one leaves production working.

| PR | Change | What the owner does |
| --- | --- | --- |
| 0 `docs` | Add this folder to the repository | Nothing |
| 1 `simplify` | Remove dead and repeated backend code | Nothing |
| 2 `remove-link` | Stop using the service link | Nothing |
| 3 `schedule` | One `Schedule` type for the recurrence values | Nothing |
| 4 `new-ui` | New page, plain CSS, TypeScript. Login still guards everything | Tries it on an iPhone after the deploy |
| 4b `verify-skill` | Corrections from the first full pass over the `verify-subs` skill. Skipped if there are none | Nothing |
| 5 `icons` | Find and store service icons, and color the header | Runs `refresh-icons` in production after the deploy |
| 6 `guest` | Open the dashboard to guests, move login to the navbar | Checks what guests see after the deploy |
| 7 `drop-link` | Delete the `url` column | **Approves it before the merge, because it deletes the saved links for good** |
| 7b `own-lookups` | Only the app's own page can start an icon lookup | Nothing |
| 7c `small-icons` | Store smaller copies of large icons | Runs `refresh-icons` once more after the deploy |
| 8 `close` | Corrections from the last pass over `verify-subs`, and the last open boxes | Nothing |

The agent in charge merges each pull request by itself when it passes every step in [handoff.md](handoff.md). PR 7 is the only one that waits for the owner.

Guest access comes late on purpose. Nothing becomes public until the page is redesigned, icons load from Subs, and the leak tests exist.

Every PR must pass the `check` job. The boxes below come on top of it. Tick a box in the pull request that does the work, before the last review. Boxes for the owner and boxes that need a deploy are ticked in the next pull request. PR 8 closes the rest.

## Progress

| PR | State | Link |
| --- | --- | --- |
| 0 | Merged | [#8](https://github.com/ilikejuraj/subs/pull/8) |
| 1 | Merged | [#9](https://github.com/ilikejuraj/subs/pull/9) |
| 2 | Merged | [#10](https://github.com/ilikejuraj/subs/pull/10) |
| 3 | Merged | [#11](https://github.com/ilikejuraj/subs/pull/11) |
| 4 | Merged | [#12](https://github.com/ilikejuraj/subs/pull/12) |
| 4b | Merged | [#13](https://github.com/ilikejuraj/subs/pull/13) |
| 5 | Merged | [#14](https://github.com/ilikejuraj/subs/pull/14) |
| 6 | Merged | [#15](https://github.com/ilikejuraj/subs/pull/15) |
| 7 | Merged | [#16](https://github.com/ilikejuraj/subs/pull/16) |
| 7b | Merged | [#17](https://github.com/ilikejuraj/subs/pull/17) |
| 7c | Merged | [#18](https://github.com/ilikejuraj/subs/pull/18) |
| 8 | Merged | [#19](https://github.com/ilikejuraj/subs/pull/19) |

## PR 0: docs

Files: `docs/`, `.coderabbit.yaml`.

- [x] Add `docs/` as it is.
- [x] Exclude `docs/prototypes/**` from CodeRabbit with `path_filters`. The prototypes are throwaway, and their size would bury real comments.
- [x] **Live.** `docs/prototypes` opens with `python3 -m http.server`, and the A2 links work.

## PR 1: simplify

Files: `repositories/subscription.py`, `forms/`, `formatting.py`, `services/`, `blueprints/subscriptions.py`, `package.json`, `tests/`.

- [x] Apply items 1 to 8 and 10 to 13 from [simplifications.md](simplifications.md).
- [x] **Unit.** The existing tests pass. Only the tests named in that file change.
- [x] **Live.** Save the dashboard HTML and the calendar feed from `verify-subs` before the change. Both are identical after it, once you remove the CSRF inputs, the port, the calendar token, and `DTSTAMP`.
- [x] **Live.** A post without a CSRF token to logout and to delete returns 400.
- [x] **Perf.** The dashboard's response time with the seed data is not more than 10% slower than on `main`.

## PR 2: remove-link

Files: `forms/subscription.py`, `forms/editor.py`, `services/subscription.py`, `services/calendar.py`, `models/subscription.py`, the dashboard and editor templates, `tests/`, `.claude/skills/verify-subs/`, `CLAUDE.md`.

- [x] Remove the service link from the form, the services, the page, and the calendar events.
- [x] Keep the `url` column in the model with `deferred=True`, so nothing reads it.
- [x] **Unit.** A post that still sends `url` saves the other fields and leaves the old link unchanged.
- [x] **Live.** Edit a subscription that has a link. Check with `sql` that the link is still there.
- [x] **Live.** The calendar feed is the same as before without `DTSTAMP`, except that events have no `URL` line.
- [x] **Perf.** The dashboard is not more than 10% slower than on `main`.

## PR 3: schedule

Files: `services/subscription.py`, `services/calendar.py`, `services/dashboard.py`, `tests/test_recurrence.py`, `tests/test_calendar_service.py`.

- [x] Apply item 9.
- [x] **Unit.** Every expected date in `test_recurrence.py` stays the same. Only the calls change.
- [x] **Unit.** A throwaway script compares old and new results for 20,000 random schedules. It finds no difference.
- [x] **Live.** The calendar feed from `verify-subs` is identical before and after, without `DTSTAMP`.
- [x] **Perf.** Building the feed for the seed data is not more than 10% slower than on `main`.

## PR 4: new UI

Specs: [frontend.md](specs/frontend.md), [ui.md](specs/ui.md). Prototype A2 is the visual reference.

Files: `src/subs/templates/`, `src/subs/dashboard_page.py`, `blueprints/subscriptions.py`, `forms/editor.py`, `assets/`, `assets.py`, `vite.config.mjs`, `package.json`, `ci.yml`, `tests/`, `.claude/skills/verify-subs/`, `CLAUDE.md`, `README.md`.

- [x] Build the page with the `rows` and `owner` split from [guest-access.md](specs/guest-access.md). `owner` is always present in this PR.
- [x] Show the next charge in the header, on black for now, or near-white in dark mode.
- [x] Show the next billing date, the access date as a note, and the end date for cancelled subscriptions. Update the matching line in `CLAUDE.md`.
- [x] Compute the header, the groups, the sorting, and the next 12 months on the server, as [ui.md](specs/ui.md#what-the-server-computes) describes.
- [x] Build the category buttons in their colors, and Active and Cancelled in green and raspberry.
- [x] Apply the one rule for hover, pressed, focus, and selected to every control.
- [x] Build the notification with its fades. It is black for now, because the logo color comes in PR 5.
- [x] Give the login page and the expired-form page the new styles. Both use Tailwind today.
- [x] Render the editor on the server. Add `GET /subscriptions/add`.
- [x] Add `GET /subscriptions/preview` for the letters, the next charges, and the end date.
- [x] Change the date field to `%Y-%m-%d` and `type="date"`.
- [x] Write the CSS and the TypeScript modules. Delete the old modules, Tailwind, daisyUI, and Chart.js.
- [x] Show an icon from `image_url` when it exists, else letters. The icon field still takes only an image link. Websites come in PR 5, so leave them out of its hint.
- [x] Add `npm run typecheck` to CI.
- [x] Update the `verify-subs` recipes and `CLAUDE.md`.
- [x] Update `scripts/control-subs`. Change the asset paths and the heading it looks for. Add true widths from 320 px, dark mode, and a page without JavaScript.
- [x] **Unit.** The route tests cover the locked editor, validation errors, sorting, `GET /subscriptions/add`, and the preview with valid and half-typed values.
- [x] **Unit.** The next 12 months and the groups are right at a month end, at a year end, and for a subscription with an access offset.
- [x] **Live.** With `verify-subs`, add, edit, cancel with a changed cost, reactivate, and delete. Check each result with `sql`. Cancel a subscription whose category is not Professional. Afterwards, the changed cost is saved and the category is unchanged.
- [x] **Live.** Back, forward, Escape, a direct link, and a reload all work with the editor open. Adding and deleting a subscription work with JavaScript turned off.
- [x] **Live.** Screenshots at 402, 834, and 1440 px, light and dark, match the prototype. No horizontal scroll from 320 to 1440 px. No axe violations at WCAG AA.
- [x] **Live.** Every control changes on hover and on press, except the selected ones.
- [x] **Live.** Repeat the main steps in Playwright's WebKit at 402 px. It is the closest test to Safari without an iPhone. The prototype passes it. Install the engine with `uv run --with playwright==1.66.1 python -m playwright install webkit`, the version that `control-subs` pins. `control-subs` drives only Chromium, so use a separate script.
- [x] **Live, by the owner, after the deploy.** Use it on an iPhone in Safari. Check the text, the safe areas, and that buttons and rows react to a tap.
- [x] **Perf.** JavaScript and CSS together are under 20 kB gzipped, without fonts. Today they are 76.0 kB, from `npx vite build`.
- [x] **Perf.** After the deploy, opening the editor takes under 300 ms on the owner's phone. If it takes longer, render the forms into the page. The owner noticed no wait. Nobody measured it.

## PR 4b: verify-skill

Files: `.claude/skills/verify-subs/` only.

- [x] Run the full pass of `/pstack:maintain-verification-skill` after PR 4 is deployed, as [handoff.md](handoff.md#keep-the-verification-skill-true) describes.
- [x] Every feature of the new page has a recipe, including sorting, the notification, the preview in the editor, and the next 12 months.
- [x] **Live.** Every recipe was driven once in the running app, with its evidence saved.

## PR 5: icons

Spec: [icons.md](specs/icons.md).

Files: a new migration, `models/subscription.py`, `services/icons.py`, `services/subscription.py`, `forms/subscription.py`, `dashboard_page.py`, `blueprints/subscriptions.py`, the templates, `assets/`, `pyproject.toml`, `uv.lock`, `README.md`, `tests/`, `.claude/skills/verify-subs/`, `CLAUDE.md`.

- [x] Add the nullable `icon` and `icon_color` columns. The old code ignores them, so the deploy is safe.
- [x] Color the header from `icon_color`. No icon counts as black. Black turns near-white in dark mode.
- [x] Add `resvg-py` and Pillow, and read the logo color with the rule in the spec.
- [x] Add the lookup, the preview route, and the `refresh-icons` command. The command also fills in the colors.
- [x] Add the icon and the header colors to `GET /subscriptions/preview`, and color the top of the editor from it.
- [x] Let the icon field take a website, and say so in its hint.
- [x] Give notifications the color and icon of their service.
- [x] **Unit.** Tests cover the order of sources, a timeout, a wrong content type, an oversized file, and an unchanged subscription. No test uses the network.
- [x] **Unit.** A save succeeds when every source fails.
- [x] **Unit.** The logo color is right for a single-color logo, a gradient, a black logo, a logo on a white tile, and a broken file.
- [x] **Unit.** One test draws a real SVG, so the `check` job proves that `resvg-py` works on Linux. The spike ran only on a Mac.
- [x] **Live, in production.** After the deploy, saving a subscription finds its icon and color. This is the first proof that the packages work on Vercel.
- [x] **Live.** Add "Netflix", "Voyo" with `voyo.sk` in the icon field, a service with an image link, and an unknown name. Each shows the expected icon or letters.
- [x] **Live.** The browser's network log shows no request to another host.
- [x] **Perf.** Saving with a lookup takes under 3.5 seconds in the worst case, because the lookup stops at 3 seconds.
- [x] **Live.** The header color matches the prototype for Netflix, Spotify, and a service without an icon, in light and dark mode.
- [x] After the deploy, the owner runs `refresh-icons` once against production.

## PR 6: guest access

Spec: [guest-access.md](specs/guest-access.md).

Files: `src/subs/__init__.py`, `dashboard_page.py`, `blueprints/auth.py`, the templates, `assets/main.ts`, `tests/`, `.claude/skills/verify-subs/`, `CLAUDE.md`.

- [x] Make `subscriptions.index` public. Pass `owner=None` to guests. Move login into the navbar and keep `POST /login`.
- [x] Remove the separate login page.
- [x] Change how `control-subs doctor` tells whether the browser is logged in, because guests now get the page too.
- [x] Send `Cache-Control: no-store` to the owner and `X-Robots-Tag: noindex` to everyone.
- [x] An agent that did not write the code tries to find a leak, and finds none. It looks for amounts, payment methods, the calendar link, and ways to change data.
- [x] **Unit.** Add the four tests from the spec. Break the code on purpose in the four listed ways, and see each one fail.
- [x] **Live.** As a guest, save the full HTML and every response. Search them for each seeded cost, payment method, and the token. Nothing matches.
- [x] **Live.** Rows do not react to a guest's pointer or tap. The page looks finished without amounts.
- [x] **Live.** Log in with a wrong and a right passphrase, then log out and press Back. No amount appears. Repeat it in Playwright's WebKit.
- [x] **Live, by the owner, after the deploy.** Check what guests see, and repeat the logout test in Safari.
- [x] **Live, in production.** Confirm that the Vercel Firewall still limits `POST /login`. The rule is switched on. Nobody tried repeated logins.
- [x] **Perf.** The guest page is not slower than the owner page.

## PR 7: drop-link

Files: a new migration, `models/subscription.py`, `services/icons.py`, `tests/`, `.claude/skills/verify-subs/`.

- [x] Remove the part of `refresh-icons` that reads the old links, and remove `url` from `seed.sql`.
- [x] Before the merge, the owner confirms that `refresh-icons` ran in production and that the icons look right. The old links cannot be restored after this.
- [x] Remove `url` from the model and drop the column.
- [x] **Unit.** `flask db check` finds no difference.
- [x] **Live.** In a disposable database, migrate to the revision before this one, insert a subscription with a link, and then upgrade. The subscription is still there and the dashboard loads.
- [x] **Perf.** No measurement. The query already skips the column.
- [x] Do not add a subscription during this deploy. It would fail until the new code is live.

## PR 7b: own-lookups

From CodeRabbit's security findings on PR 5, which were read only after the merge. [icons.md](specs/icons.md) says that only the owner can start a lookup. Another website could open the preview in the owner's browser with any address in it, and the server requested that address. The other website saw no answer.

Files: `src/subs/blueprints/subscriptions.py`, `tests/`, `CLAUDE.md`, `docs/specs/icons.md`.

- [x] Look up an icon only when the request comes from a page of the app.
- [x] **Unit.** A request from another site starts no lookup. The editor's own request still does.
- [x] **Live.** The same in Chromium and WebKit. The editor still shows the icon while you type.

## PR 7c: small-icons

The live page is about 570 KB, compressed, and nearly all of that is icons. Two of them make up more than half.

Files: `src/subs/services/icons.py`, `tests/`, `docs/specs/icons.md`, `.claude/skills/verify-subs/`.

- [x] Store a smaller copy of a large icon. The color of the logo stays the same.
- [x] **Unit.** A large picture gets smaller, a small one stays as it is, and transparency survives.
- [x] **Live.** The icons look the same on an iPhone screen, in light and dark mode. This was checked in Chromium and WebKit with the pixel density of an iPhone, not on a phone.
- [x] **Perf.** Measure the size of the page before and after with the same icons.
- [x] After the deploy, the owner runs `refresh-icons` once more, from an up-to-date `main`. Code from before PR 7 stops at the first service that it finds nothing for.

## PR 8: close

Files: `.claude/skills/verify-subs/`, `docs/`.

- [x] Run the full pass of `/pstack:maintain-verification-skill` again, after PR 7 is deployed.
- [x] The guest page, the login form in the navbar, and the service icons have recipes.
- [x] Tick the owner and production boxes that are left, and finish the progress table.
- [x] Update the status lines in `docs/`, so they describe the finished app.

## What only production can show

- The owner tried the page on an iPhone and the logout in Safari. Both were fine.
- The owner confirmed in Vercel that the login limit is still switched on. Nobody has tried repeated logins against it.
- Nobody has measured how long the editor takes to open over a mobile network.
- Nobody has seen the small copy of a large icon in production. The owner removed the image links on the day of PR 7c, so the live page has only small SVG icons and letters.
