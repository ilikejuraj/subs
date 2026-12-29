# Dashboard

The dashboard lists every subscription with its next event, and shows active count, normalized monthly and yearly spending, and spending by category.

## Sub-features

- `dash-totals` shows spending for active subscriptions only.
- `dash-filter` filters by All, Active or Cancelled.
- `dash-sort` sorts by service, next event, charge, monthly or yearly.
- `dash-period` switches category values between monthly and yearly.
- `dash-cards` shows cards and a sort menu on narrow screens.
- `dash-empty` shows an empty state.

## How to get to it (user POV)

- Log in, or open `/`.

## Driving it with control-subs

Preconditions:

- Logged in, with unmodified seed data.

- **Totals.** Run `$S check --text '44.57€'` and `$S check --text '534.80€'`. The page also reads `4 total, 3 active`.
- **Default order.** Run `$S rows`. Rows are ordered by next event, soonest first.
- **Filter.** Run `$S click --role button --name Cancelled`, then `$S rows`: only Print Magazine. Run `$S click --role button --name Active --within '[data-subscriptions-panel]'`, then `$S rows`: the other three. Return with `$S click --role button --name All`.
- **Sort.** Run `$S click --css '[data-sort-key="yearly"]'`, then `$S rows`: Print Magazine, Cloud Storage, Netflix, Course Platform. Click again: the order reverses. Other keys are `service`, `next`, `charge` and `monthly`.
- **Category period.** Run `$S click --role button --name Yearly --within '[data-subscription-insights]' --then-text '260.00€'`. Professional changes from 21.67€ to 260.00€.
- **Cards.** Run `$S resize 600 900`, then `$S select --css '[data-mobile-sort]' --value service:desc` and `$S rows`: Print Magazine, Netflix, Course Platform, Cloud Storage. Return with `$S resize 1440 1100`.
- **Empty state.** Needs `launch --empty`. Run `$S check --text "A clean slate"` and `$S check --text "No active spending"`.
- **Proof.** Run `$S proof dash-totals`, and `$S proof dash-cards` while narrow.

## Gotchas

- `Monthly` and `Yearly` are also metric labels and sort headings. Scope the period buttons to `[data-subscription-insights]`.
- The chart is a canvas. Check its values through the category list, and the drawing through the screenshot.
- Headless Chromium does not go below about 500 px wide, so true phone widths are not covered.
- Some translucent surfaces, such as the first table column, look greyer in headless screenshots. Compare with a baseline screenshot before reporting a color regression.
