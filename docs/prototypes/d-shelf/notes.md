# Shelf

**Idea:** your subscriptions stand on shelves as the marks you already know, and the shelf edge carries the date and price, the way a shop shelf does.

## How it works
- One shelf per category, so the category is said once. The bar at each shelf's sign is its share of spending; all bars use one scale.
- What you sort by decides what stands in front and how big it is: due soonest, costs most, or (by name) all equal. Shelves reorder too, so the top left object is always the answer.
- The inverted label marks the next renewal, under any sort.
- The label starts with the date, then the price. The name comes last because the mark has already said it.
- Cancelled things are off the shelves, on the floor. Full color means access still runs, grey means it ended. This is why there is no active/cancelled filter: the two are never mixed.
- Opening one takes it down: it moves into the editor and leaves its place empty.
- Guests get the same label with the schedule in the price's place, and "43% of spending" on the signs. Items are not tappable, since the page already shows everything public except the start date and service link.
- Payment methods appear only in the editor.

## Color
| | wall | shelf lip | label rail | floor | text | quiet text |
|---|---|---|---|---|---|---|
| Light | #DEE1E2 | #C6CBCD | #FFFFFF | #C6CBCD | #000000 | #4D5356 |
| Dark | #33373A | #50565A | #000000 | #1F2224 | #FFFFFF | #B1B7BA |

Red (#B3170F, #FF9186) is only for errors and delete. Everything else colored is an icon.

## Type
Archivo only. Its width axis does two jobs: narrow settings fit three price labels across a 375 px phone, and the heaviest weight cuts the letter fallbacks. They stand free like sign letters, so they sit naturally beside Telekom's T and Netflix's N. Self-host it in production so visitors do not contact Google.

## Icons
- No tiles. Heights are adjusted by proportion so a tall N and a wide cloud weigh the same. Production should store the proportion with the icon.
- Pure black icons (GitHub Copilot) turn white in dark mode, detected from pixels here. That fails for cross-origin links, so the server should detect it when saving.
- Accented letters (Č, Š) are cut smaller so the accent stays on its own shelf.

## Rejected
One long shelf with the category on every label (four lines, too much on a phone). Sideways scrolling shelves (hides things). Colored letters (look like wrong logos). Wood, shadows, tilted objects.

## Without JavaScript
With server rendering: the page, shares, both roles, sorting as links, login, and the editor as its own page. JavaScript adds the live icon preview, field locking, dialogs, copying the link and motion.

## Weakest
- The next three renewals can be on three different shelves. You scan the first object of each instead of reading one list.
- Shelves change place when the sort or the dates change, which costs some spatial memory.
- Many services without icons on one shelf turn into a heavy row of black letters.
- It takes more height than a list: about 1,500 px on an iPhone for 17 subscriptions.
