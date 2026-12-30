# Things to know before changing Subs

Facts found while planning the overhaul that the code does not make obvious. `CLAUDE.md` covers the architecture.

## Constraints from outside the code

- **Keep `POST /login`.** The login rate limit is a Vercel Firewall rule on that path. If the path moves, the limit silently stops.
- **Every merge to `main` deploys.** Migrations run before the new code, and the old code runs against the new schema until the deploy finishes. Add columns first. Remove them a release later.
- **Keep the names `/assets/main.js` and `/assets/main.css`.** Production has no manifest, and `src/subs/assets.py` hardcodes both.
- **Do not run plain `flask run` to verify work.** The local `.env` can point at the real database. Use the `verify-subs` skill, which replaces every setting.
- **`uv run ruff format --check .` also checks Python snippets in Markdown files.** Run `uv run ruff format docs` after editing a snippet, or the `check` job fails.

- **CodeRabbit reviews every pull request, but nothing enforces it.** The rules on `main` require only the `check` job and a squash merge. Pull request #1 was merged with open CodeRabbit threads. [handoff.md](handoff.md) says how to tell that a review is complete.
- **A deploy takes two to four minutes** after a merge, measured on the last three. It runs the checks, the migrations, and the Vercel deploy.

## Rules that are easy to break

- **Cancelling saves pending edits.** Changing the cost and choosing Cancelled in one save must keep the new cost. Browsers do not submit disabled fields, so the form adds them back in a `formdata` listener. With radio buttons, it must add only the checked one.
- **Editing a cancelled subscription ignores billing fields.** The update route restores the saved values before validation, and the service ignores them again.
- **The login must stay out of the session.** Answers can arrive in another order than their requests, and an answer that changes the session overwrites all of it. A save that waited for an icon brought the login back after a logout in another tab. `login.py` therefore uses a cookie that only a login and a logout write.
- **Dropping a column needs two releases.** First mark it `deferred=True`, so the running code no longer reads it. A later release drops it. Inserts still name the column, so adding a subscription can fail during the minute of the second deploy.
- **Renewals count from the original charge date,** never from the previous renewal. A subscription from 31 January renews on 28 February and then on 31 March.
- **The access date and the billing date differ** when the offset is not zero. The page shows the billing date and mentions the access date in a note. The calendar feed shows access dates. `Schedule.billing_dates` lists billing dates, and `Schedule.next_access_date` finds the next access date.
- **A cancelled subscription keeps its cost** but does not count in totals or shares.
- **Whole-percent shares can show 0%.** A 7€ yearly charge in a 1,942€ year does. Layouts must handle it.
- **Monthly cost is yearly cost divided by 12.** Weeks count as 52 a year and days as 365.
- **The calendar feed contains the cost and payment method** in each event. The token in the address is its only protection.

## Browser behavior

- `<input type="date">` accepts only `YYYY-MM-DD` as its value. Any other format becomes an empty field, and the server then reports a missing date.
- **`no-store` keeps pages out of Back, but only over HTTPS in Safari.** Checked with macOS WebKit 27.3 and Chromium 161. Without the header, both show the amounts again after logging out and going back. With it, WebKit loads the page again over HTTPS and still restores it over HTTP. Chromium keeps the page over HTTPS and drops it when a login or a logout changes an `HttpOnly` cookie. A test on `http://localhost` therefore shows amounts in Safari that production does not.
- **Chromium restores typed text on Back, also in a password field.** Without `no-store`, the login form still held the passphrase after a login and a logout. WebKit restored the same page with an empty field.
- While a Playwright context has a route, Playwright answers Chromium's CORS preflights itself and allows everything. Remove the routes before you test what another website can send.
- Playwright's WebKit never restores a page on Back, and Playwright starts Chromium with `--disable-back-forward-cache`. A Back test there passes without testing anything. Remove that flag, and use a `WKWebView` for Safari.
- WebKit cancels a running `fetch` as soon as a form is sent. A script that sends a form after a `fetch` must expect a second submit while it waits.
- iOS zooms the page when a focused input has text under 16 px.
- **Safari 26 and later ignore `theme-color`.** They color the area above the page only from a `sticky` or `fixed` element at its top edge. It needs an opaque background, at least 90% of the page's width, more than 10 px of height, and at most 105% of the visible height. `.today` is therefore `position: sticky` without an offset, so it does not move. With several charges on one day, the header can be too tall for an iPhone in landscape, and the area then stays white. Older Safari and Android use `theme-color`, so keep both.
- WebKit keeps that color after the element scrolls away, until another element, such as the editor, gives a new one. After closing the editor further down the page, the color is back when the header is.
- To read that color without an iPhone, load the page in a `WKWebView` with `obscuredContentInsets`, turn off `_setWindowOcclusionDetectionEnabled:`, and ask for `_sampledTopFixedPositionContentColor`. A hidden window otherwise stops updating it. Checked with macOS WebKit 27.3.
- **Browsers keep a sent form with the page that answered it.** Back or Reload sends it again, also after a logout. `history.replaceState` in `main.ts` makes Chromium forget the form. In macOS WebKit 27.3, Back, Forward, and Reload after them then load the address without the form. Reload directly on the answer still sends the form again in WebKit. `POST /login` therefore answers a wrong passphrase with a redirect. A rejected subscription form still answers with a page, so it must post to an address that can also be opened.
- WebKit 27.3 supports CSS anchor positioning, but an element that is placed with it jumps, and none of its transitions start. Chromium animates it. The highlight in `.segments` therefore moves with `translate` over options of the same width.
- A dialog's `close` event arrives a few milliseconds after `close()`. By then the address can already belong to the next editor.
- A hover tint of `--day-ink` works on black and near-white. On a mid-tone logo color the text becomes hard to read, so `--lift` in `app.css` moves the header and the editor away from their text color instead.
- Many service icons are black on transparent. Put icons on a light tile in dark mode.
- Browsers do not show an SVG image without `xmlns`. Chromium also needs UTF-8, whatever the file declares. `read_icon` refuses both, because the page cannot fall back to letters.

## Pictures and downloads on the server

- `resvg-py` reads local files through `href` and has no option against it. `_draw_svg` removes these references first. It also draws an SVG without `xmlns`.
- `resvg-py` holds Python's global lock while it draws, and deeply nested masks crash it. A small SVG of nested `<use>` elements draws for more than 40 seconds. `_draw_svg` therefore draws in a separate process, which is killed when the time of the lookup is over. A picture that crashes it is not an icon.
- The drawing process gets the app's `sys.path`, because Vercel adds the packages there. If it cannot start, SVG icons are missing and the log says "The process that draws SVG icons cannot start".
- A timeout in `urllib` covers one socket operation. A server that sends one byte per second never reaches it. `find_icon` therefore waits for a thread and gives up. Every thread of a lookup is a daemon, so that the process can still exit. Python would wait for the workers of a `ThreadPoolExecutor`.
- `Image.thumbnail` changes the picture itself. After `_logo_color` has read a bitmap, only 256 px of it are left, so `_small_copy` opens the file again.
- When `ImageOps.exif_transpose` turns a picture, it writes the EXIF data again. Damaged data then raises a `struct.error`, a `TypeError` or an `AttributeError`, so `_small_copy` keeps the original.
- Pillow cuts 16-bit gray off at 255, so nearly everything becomes white. `_small_copy` keeps such a picture as it is.
- Simple Icons answers 403 to the default `User-Agent` of `urllib`. With `Mozilla/5.0`, some websites behind Cloudflare answer 403 with a page that checks for a human. The lookup therefore calls itself `icon-lookup/1.0`.

## Testing

- The tests replace the repository with a list, so they never run a query. A test that loads `/` or `/login` without the `repository` fixture tries to reach PostgreSQL.
- `control-subs` recognizes the owner by the log out button. It drives only Chromium, so check Safari's behavior with Playwright's WebKit in a separate script.
- Two copies of the page or the calendar feed are never identical. Every launch has a new port and calendar token, every form has a CSRF token, and every calendar event has a `DTSTAMP`. Remove those before you compare. Make both copies on the same day, because the seed and the next dates depend on today.
- The date logic has strong tests. Trust `tests/test_recurrence.py` when you refactor it.
- `verify-subs` finds elements by label and by the ids `#subscription-editor` and `#save-subscription`. A new UI must update `.claude/skills/verify-subs/features/` in the same pull request.

## Noticed, not part of the overhaul

- One CodeRabbit comment on pull request #1 is still open. `control-subs` does not check that `lsof` exists.
- `blueprints/calendar.py` compares the token with `!=`. `hmac.compare_digest` avoids leaking timing. The risk is small with a token of 32 characters or more.
- The page answers with an error 500 when the next charge falls after the year 9999. That needs a subscription that repeats every 8,000 years or so, and the form accepts up to 32,767. A huge ID in the address does the same.
