# C, the month

**Idea:** a wall calendar printed in ink and Sunday red, where everything the owner adds (amounts, actions, circled days) is in blue pen, so a guest simply sees the calendar before anyone wrote on it.

## Palette (light / dark)
- Wall `#c6dccf` / `#1b2a23`, sheet `#ffffff` / `#273a31`, weekend tint `#edf4ef` / `#2f453a`, grid `#bcd3c5` / `#4a6456`
- Ink `#1d2b25` / `#eef5f0`, quiet ink `#475a50` / `#b4c7bb`
- Red, only for Sundays, today, errors, delete and endings: `#c0161f` / `#ff9a8f`
- Pen, only for the owner: `#2038b8` / `#b9c6ff`
- Categories are three strengths of the green ink, named next to the bar.

## Type
Asap (Google Fonts), one variable family. Its soft corners look like ink spread, the figures are strong, and the width axis fits service names into a day.

## How it works
- The red frame is the sliding window from an office wall calendar. It marks today.
- Tap a day and its subscriptions move to the top of the list. Swipe, arrow buttons or arrow keys turn the month.
- The list follows the month shown: "Still to come in December", "After December", "Cancelled". Sorting by name or cost drops the month groups.
- On MacBook and iPad sideways, pointing at a subscription circles its days. The editor covers the list, not the grid, and circles move as you change the schedule.
- The month's sum counts what falls on its dates (access dates), so it differs from the average month.
- Icons sit on white stickers, so black and transparent ones survive dark mode.

## Considered and rejected
- Handwriting font, spiral binding, crossed-out days: costume, and noisy by the 29th.
- A new color for each month: pretty, but color would stop meaning anything.
- Colors per category: they fight with the service icons.
- Opening a subscription straight from a day: a day can hold three.
- Amounts in the iPhone grid: no room at a readable size. They start at iPad width.

## Without JavaScript
The server can render the grid as a table, the sums, the bar and the full list. Month, day, sort and filter can be links with query parameters, and the editor, details and login can be plain pages. Needs JavaScript: swipe, page turn, circled days, live icon preview, live dates, copying the link.

## Weakest
- Late in a month most of the grid is past, as on 29 December. The spill-over days and the list carry "what renews next".
- On iPhone the list starts about three quarters down the first screen, and small icons in the grid need a tap to be named.
- Months have 4 to 6 rows, so the list moves when you turn the page.
- Yearly subscriptions are invisible in the grid for eleven months.
