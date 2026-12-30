# A2: Agenda, second version

**Idea:** the page opens on the next charge, counted in days and colored by that service's icon. Everything after it follows in date order.

## Changes from A

| Your feedback | What changed |
| --- | --- |
| Calendar and logout as icons, no menu | Two icon buttons with labels for screen readers, and a solid **Add** button in words |
| Does the header show the next subscription? | It showed only today, and "Nothing renews today" on most days. It now always shows the next charge, as "Today", "Tomorrow", or "In 2 days" |
| The sort menu | Three words, Date, Cost, and Name. Each is one tap |
| Sort by billing date | Active subscriptions use the billing date. Cancelled ones use the date access ends. The access date is a note on its own line, shown only when it differs |
| Category colors | Indigo, yellow, and raspberry, used for the list dots, both charts, and the editor |
| Colors for the monthly chart | Split by category, which shows why a month is expensive |
| Footer | "Built by Juraj" links to `jurajpovinec.com`, and "Source on GitHub" links to the repository |
| Header color from the icon | The average of the logo's main color family. The same color in light and dark mode. A black logo gives a black header in light mode and a near-white one in dark mode. A service without an icon gets the same black or white |
| Drop the service link | Gone from the editor. The icon field takes an image link or a website like `voyo.sk` |
| Use these colors in the editor | The top of the editor takes the logo's color and changes as you type a name. The selected category fills with its color. The unselected ones have no dots, because Active and Cancelled have no preview either |
| Links and buttons react in different ways | One rule for everything clickable. See [How controls react](#how-controls-react) |
| Active and Cancelled in green and red | The selected one fills with green or raspberry. There is no check mark. Delete uses the same raspberry as Cancelled |

Services without an icon show their letters on a black tile, or on a near-white one in dark mode.

## Header color rules

- If several charges fall on one day, the one with the highest yearly cost sets the color. This needs only `cost_rank`, so guests see the same color.
- The background is the color read from the logo, and it is never adjusted. Text is white where that is readable, else black. This is why YouTube red has black text.
- A service without an icon counts as black. No extra fallback color exists.
- A black or very dark logo keeps its color in light mode. In dark mode the header is near-white, because black would vanish into the page.
- The browser's toolbar takes the header color through `theme-color`.

## Colors

| Role | Light | Dark | Text on it |
| --- | --- | --- | --- |
| Essential | `#273be2` | `#3f52f5` | White |
| Entertainment | `#ffd43a` | `#ffd43a` | Black |
| Professional, Cancelled, Delete, errors | `#df2b4b` | `#df2b4b` | White |
| Active | `#048936` | `#048936` | White |
| No icon | `#000000` | `#f2f2f2` | White, then black |

- **Raspberry.** You gave `#de3c4b`. White text on it has a contrast of 4.33, and the minimum is 4.5. `#df2b4b` is the closest match that works as a button and as text, on white and on black. Its contrast is 4.58 in all of these uses.
- **Indigo.** It is your exact color in light mode. On black it has a contrast of only 2.8, so dark mode uses a slightly lighter step with 3.7.
- **Yellow.** It is faint on white, with a contrast of 1.4. The small dots have a thin darker edge in light mode, and the category name is always beside them.
- **Active.** This green has the same brightness range as the raspberry. Indigo was tried and looked like the Essential button right below it.

The three category colors are easy to tell apart for color-blind readers.

## How controls react

**The rule.** Pointing at something tints it with its own text color. Pressing makes the tint deeper. Selected means filled.

![Every control at rest, hovered, pressed, and focused](states/fill.webp)

- Nothing is underlined. The selected sort word is now a filled pill, like the selected status and category.
- Solid buttons such as **Add** and **Save** already have a fill, so the color behind them shows through.
- The tint of a subscription row reaches 10 px past the text on both sides, so the text stays aligned with the page.
- Keyboard focus is a ring, as before.
- Hover styles apply only to devices that can hover, so they do not stick after a tap on an iPhone.
- Rows do not react for guests, because guests cannot open them.

The styles are in [states/fill.css](states/fill.css). Before this, 58 state checks failed. Now none do.

You picked this over two other ideas.

| Idea | Rule | Why not |
| --- | --- | --- |
| [Line](states/line.webp) | A line around a thing means you are on it. A line under a word means it is selected | Pressed and keyboard focus look almost the same, and boxed rows are loud |
| [Ink](states/ink.webp) | Things fade when you point at them or press them | A faded control looks disabled, and hover is hard to see |

## Notifications

![Notifications in light and dark mode](toast.webp)

A notification takes the color and the icon of the service, like the header and the editor. A message without a service is black, or near-white in dark mode. An error is raspberry. The lowest text contrast measured is 6.1.

- They fade in over 0.22 seconds and fade out over 0.3 seconds, with a small upward move.
- They stay for 3 seconds. Errors stay for 6 seconds.
- A new notification cross-fades over the old one.
- With reduced motion, they only fade.
- The container stays in the page with `role="status"`, so screen readers announce each message.

## What the prototype fakes

Copy the look and the behavior, not the code.

- The strip at the bottom of the page is not part of the design.
- The browser computes every date, sum, share, and color. In the real app, Python computes them.
- The data file holds the owner's data even in the guest view. The real server must never send it.
- Any passphrase except `subs` is wrong, and changes are lost on reload.
- The icons and colors of 60 services are stored in `logos.js`. The real app looks them up.

## Weakest

- Many services are red. Netflix, YouTube, Telekom, and Hetzner days can look like a warning.
- Categories and months still come after the whole list on iPhone.

## Checked

The shared script passes. The header is readable for all 60 test services in light and dark. The lowest contrast is 4.56:1. In light mode the header is the color read from the logo for all 60. In dark mode it is for 45, and the other 15 are black logos. All 19 kinds of control pass the state check in light and dark. The icon field accepts a name match, a website, and an image link, and rejects anything else. The dates of all 15 active subscriptions match the app's own code on 24 different days.
