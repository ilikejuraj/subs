# B: Proportions

**Idea:** the list is the chart. Every subscription is a block of solid color whose area is its share of a year's spending, and its name gets bigger, heavier and wider with it.

## How the weight works
- Area is share. On the phone, height carries it. On iPad and MacBook there is one column per category, about as wide as the category is heavy.
- A row is never shorter than 54 px. Below that, a block keeps its height and loses width, so its area stays true. The 0% library card is a 7 px sliver beside a full, tappable row.
- Cancelled subscriptions weigh nothing, so they get no color and no bold. That already separates them, so there is **no active/cancelled filter**.
- Ink is the same on paper and on blocks: black in light mode, white in dark. Text can run past a small block and stay readable.
- Guests see the percentage where the owner sees the price. Everything else is the same page. A tap does nothing, because the row already shows every public detail.
- The editor opens under a block in the category's color and shows the new share while you type a cost.

## Palette
| | Light | Dark |
|---|---|---|
| Paper, ink | `#FFFFFF`, `#000000` | `#000000`, `#FFFFFF` |
| Essential | `#63BC45` | `#1B6C2C` |
| Entertainment | `#FBAAC3` | `#B53A6B` |
| Professional | `#6A90EA` | `#2F56C4` |

Ink on every block is at least 5.6:1. Every pair stays distinct with red-green color blindness (checked by script). The light pink is paler, and the dark green darker, than the chart guideline used; both are large labelled areas, so I kept them.

## Type
Archivo only, with its weight and width axes: narrow for light subscriptions, wide and heavy for big ones. It covers Slovak. It loads from Google Fonts here; host it yourself in the real app, so guests' browsers contact nobody else.

## Rejected
- A squarified treemap: it cannot be sorted by date, and 2% tiles are too small to tap.
- Bars behind equal rows: that is a table with decoration.
- Brand color per block: loud, and it hides the category.
- Icons straight on the blocks: Netflix red on pink fails, and black icons vanish in dark mode. White tiles fix both.

## Without JavaScript
The server can render the whole page: each block needs only its share, column width and longest word length as inline CSS variables. Sorting can be links, and login and the editor can be normal pages. JavaScript adds dialogs, the live share, the icon preview and animation. The phone uses one list and wider screens use three, so the server must send both or a script must regroup them.

## Weakest parts
- On iPad and MacBook, "Soonest first" sorts inside each category. The sentence at the top is the only overall answer to "what is next?".
- On the phone, only color links a row to its category (screen readers hear the name).
- The biggest block is the least dense: about three and a half subscriptions fit on the first phone screen.
- On a 744 px iPad mini, the longest name is cut short.
- Any design with public shares has this: a guest who knows one price, such as Netflix, can estimate the total.
