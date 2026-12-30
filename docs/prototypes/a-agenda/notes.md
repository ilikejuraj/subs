# A: Agenda

**Idea:** the page is today's date and then everything that comes after it, and the nearer a charge is, the heavier its date is set.

## Palette
| Role | Light | Dark |
|---|---|---|
| Today (nothing else uses it) | `#ffd43a` | `#382900`, text `#ffd43a` |
| Paper / ink | `#ffffff` / `#000000` | `#000000` / `#f4f4f4` |
| Secondary text | `#5e5e5e` | `#a6a6a6` |
| Essential, Entertainment, Professional | `#2b5fa8` `#d0512f` `#2f9c7a` | `#4c8fd0` `#de6a48` `#3fa583` |
| Errors, delete | `#b3201a` | `#ff8d80` |

The category colors passed a color-blindness and contrast check (dark was checked on `#16181b`, not on black). Names and percentages always sit beside them.

## Type
System font only (San Francisco on Apple devices), so nothing is downloaded. Dates use its condensed width. Weight falls from 825 two days out to 250 for dates months away. Without a condensed width, dates render wider; that fallback is untested.

## Decisions
- **No active/cancelled filter.** A cancelled subscription appears on the day it ends, in gray. Past ones sit under "Ended". Sorting by name or cost puts cancelled ones in their own section.
- **Sorting by cost shows the monthly cost,** with the real price beside it, so the order makes sense. On iPhone and iPad this hides the category. Guests see shares instead.
- **Guest rows** put the schedule where the owner sees the amount, so there is no gap. Tapping a guest row does nothing, because everything public is already in it.
- **"January" has no subtotal.** The list holds only each subscription's next charge, so a sum would disagree with the January total under "Next 12 months".
- **"Next 12 months" is an addition** to the brief. It shows when yearly charges land. Guests get counts, not sums. The server would have to calculate it.
- **The editor shows the next dates as you type,** so month-end rules are visible before saving.
- **All icons sit on a light tile in dark mode,** which keeps black ones such as GitHub Copilot visible.

## Rejected
- Spacing rows by the days between them: too much scrolling on a phone.
- Red Sundays, as on a wall calendar: read as a warning beside amounts.
- A month grid: another candidate covers it, and it hides names.

## Without JavaScript
Would work if the server renders it: the whole page, category bar, month bars, owner rows as links to the editor, login, save. Sorting needs a submit button, and delete needs its own confirmation page. Needs JS: live icon preview, live next dates, locking fields when the status changes, copying the calendar link.

## Weakest
- Finding one service by name is slow: the default order is by date and there is no search.
- On iPhone, categories and months come after the whole list, about two screens down.
- The yellow is loud and fills over a quarter of the first iPhone screen every day, including days with no charge.
- Dates are access dates. For the two services with an offset, the row adds "billed 11 Jan", but week and month sums still use the access date.
- Checked in Chromium only, not Safari or a real iPhone.
