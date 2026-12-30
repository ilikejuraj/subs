# Frontend stack

Status: settled. Built twice as a spike and compared in a browser.

## Recommendation

Use no framework. Flask renders the HTML, including the editor. A few small TypeScript modules open the editor without a page load, preview the icon and the dates, copy the calendar link, and fade the notifications. Styles are plain CSS. Vite stays for the dev server and the build.

## What I compared

I built the same feature both ways: the list, sort, filter, editor, cancelled lock, icon preview, and delete.

| | Today | No framework | Svelte 5 |
| --- | --- | --- | --- |
| JavaScript, gzipped | 59.3 kB | 1.2 kB | 20.5 kB |
| Hand-written lines, markup and script | 1,105, whole app | 120 | 117 |
| Works before JavaScript loads | List only | List, login, editor, save | Nothing |
| Validation errors | WTForms | WTForms, unchanged | Needs a new JSON format |
| New Flask code | | None | JSON for the page and every write |
| Type checking | None | `tsc` | `svelte-check`, which calls its TypeScript 7 support experimental |
| New packages to maintain | | `typescript` | `typescript`, `svelte`, the Vite plugin, `svelte-check`, the content mapper |

Most of today's 59.3 kB is Chart.js, which draws one doughnut. The CSS is another 16.7 kB gzipped. Neither spike includes the final CSS or a chart library.

The JavaScript size is not the main argument. On a phone, 20 kB is acceptable. The main argument is that Svelte needs a JSON API and a second way to report errors, and it saves no code in return.

I picked Svelte to represent the frameworks because it had the best chance here: little runtime code and built-in form binding. An empty Preact app is 5.4 kB gzipped before any feature code. I did not build the feature in Preact or React.

## When a framework would be the better choice

Choose Svelte if the page gains state that lives in the browser, such as inline editing in the list, drag and drop, or offline use. Nothing in the current plan needs that.

## How the editor opens

1. Each subscription is a link to `/subscriptions/<id>`. Add is a link to `/subscriptions/add`, which is a new `GET` on the existing path.
2. The server renders the whole page with the editor already filled in. This works without JavaScript.
3. The script intercepts the tap, fetches the same page, moves its editor into the current `<dialog>`, and updates the address.
4. Save is a normal form post. A validation error comes back as the page with the editor open, the same as today.

**Delete subscription** is a link to the same editor with the question already open, such as `/subscriptions/5?delete=1`. The script shows the question without a page load. The question appears inside the editor, as in the prototype, and not in a browser dialog.

This removes the subscription data in JSON, the code that fills the form in the browser, and the second copy of the editor's state rules.

The cost is one request each time the editor opens. I have not measured that in production. Start the request on `pointerdown`. If opening still takes more than 300 ms on your phone, render the forms into the page instead.

## The editor preview

While you type, the prototype shows the icon, the next charges, and the end date after you choose Cancelled. Python must stay the only place that knows the date and icon rules, so the browser asks the server.

`GET /subscriptions/preview` takes the form's current values and returns JSON with the letters, up to three next charge dates, and the end date. If the subscription is already cancelled, the answer keeps its saved end date and does not calculate a new one, so the request also carries the subscription's ID. The icons pull request adds the icon and the header colors to the same answer. A lookup can take seconds, so only a second request with the header `Look-Up-Icon` starts one. A value that is not valid yet returns `null` for its part, not an error. The route is owner-only, because routes are closed by default. The editor waits 200 ms after the last key before it asks.

This route is new since the spike and has not been tried.

## Two traps the spike found

- **Disabled fields are not submitted.** If you edit the cost and then choose Cancelled, the edit is lost. Keep a `formdata` listener that adds the locked fields back. Without it, the test fails. The category is a group of radio buttons, so add back only the checked one. Adding all of them would always save Professional.
- **`type="date"` needs ISO dates.** The form renders `31.01.2026`, and the browser silently turns that into an empty field. Change the form's format to `%Y-%m-%d`, which also gives the iPhone date picker. The `verify-subs` recipes type `DD.MM.YYYY` today and must change with it.

## Files

	assets/main.ts        entry, touch listener, calendar link
	assets/editor.ts      open, close, lock, preview, delete
	assets/notify.ts      fade the notification in and out
	assets/dom.ts         typed element lookup
	assets/app.css        tokens, then page parts

- Remove `tailwindcss`, `@tailwindcss/vite`, `daisyui`, and `chart.js`.
- Add `typescript` and an `npm run typecheck` script, and run it in `.github/workflows/ci.yml`.
- Keep the built names `main.js` and `main.css`. `src/subs/assets.py` hardcodes them.
- Update `_ENTRYPOINT` in `src/subs/assets.py` and `input` in `vite.config.mjs` together.

## TypeScript rules

Turn on `strict` and `noUncheckedIndexedAccess`. The rules that matter for this code:

- No `as` casts. Look up elements with a helper that checks the class and throws. Narrow `event.target` with `instanceof`.
- Treat a `fetch` response as `unknown` until it is checked. The editor preview is the only JSON the browser reads.
- Do not convert the current modules. `chart.mjs`, `theme.mjs`, `clipboard.mjs`, `controls.mjs`, `editor.mjs`, and `subscriptions.mjs` are all replaced.
