# Page

The one page shows the next charge in its header, every subscription with its next billing date, the monthly and yearly cost, the cost by category, and the next 12 months.

## Sub-features

- `page-next` shows the day of the next charge, and what is charged on it with the color of its category.
- `page-groups` lists the other subscriptions by date, with an access note. The cancelled ones are gray, but their category keeps its color.
- `page-sort` sorts by date, cost per month, or name.
- `page-totals` shows spending for active subscriptions only.
- `page-months` shows what is charged in each of the next 12 months.
- `page-layouts` fits an iPhone, an iPad and a MacBook, in light and dark mode.
- `page-empty` shows an empty state.

## How to get to it (user POV)

- Log in, and open `/`. [Guests and login](./auth.md) covers the same page without a login.

## Driving it with control-subs

Preconditions:

- Logged in, with unmodified seed data.

- **Next charge.** Run `$S rows`. The first line is the page heading. It names the next charge day as `Today`, `Tomorrow`, or `In 5 days`, and as a date, such as `Thursday 31 December`. Compare the two. The lines up to the next heading are the subscriptions charged on that day. With the seed it is the nearest of Netflix (the last day of the month), Course Platform (every 14 days from 5 January 2026) and Cloud Storage (15 March), and every one of them that falls on that day.
- **Category in the header.** Run `$S check --css 'header.today .category:has(.mark[data-category])'`: the next charge has the color of its category, like the rows in the list.
- **Groups.** The headings in `$S rows` are, in this order and only when they have rows, `Later this week`, the rest of the month such as `Later in June`, `Later` and `Ended`. `Later this week` also shows the sum of its active subscriptions. It is `This week`, without a sum, when only cancelled subscriptions end this week and the next charge is later. If this week's Sunday is the last day of the month or later, the second heading is the next month, such as `July`. `Ended` needs the [edit recipe](./edit-subscription.md). Cloud Storage says `Access renews 18 Mar`, three days after its billing date. Print Magazine says `Entertainment, ends`, and its date is 20 days after launch.
- **Sort by cost.** Run `$S click --role link --name Cost`, then `$S rows`. It ends `at: /?sort=cost`. Under `Cost per month`: Course Platform 21.67€, Netflix 12.90€, Cloud Storage 10.00€. Under `Cancelled`: Print Magazine. Run `$S check --text "10.00€ every 2 weeks"`: the real price is beside the monthly cost. Run `$S check --css '.sort [aria-current] span:text-is("Cost")'`: the order is marked.
- **Sort by name.** Run `$S click --role link --name Name`, then `$S rows`. Under `Active`: Cloud Storage, Course Platform, Netflix. Under `Cancelled`: Print Magazine.
- **Sort by date.** Run `$S click --role link --name Date`, which ends `at: /?sort=date`, then `$S rows`: the first order is back.
- **Letters.** Run `$S check --css '.list .icon:text-is("PM")'`: a subscription without an icon shows its letters.
- **Totals.** Run `$S check --text '44.57€ a month'` and `$S check --text '534.80€ a year'`. `Each month by category` has the share and the monthly cost of each category:
  - `$S check --css '.shares li:has(span:text-is("Essential")):has(span:text-is("22%")):has(span:text-is("10.00€"))'`
  - `$S check --css '.shares li:has(span:text-is("Entertainment")):has(span:text-is("29%")):has(span:text-is("12.90€"))'`
  - `$S check --css '.shares li:has(span:text-is("Professional")):has(span:text-is("49%")):has(span:text-is("21.67€"))'`
- **Next 12 months.** Run `$S resize 1440 1600`, `$S proof page-months` and `$S resize 1440 1100`. In the picture, March has the longest bar, each bar has the colors of its categories, and Print Magazine is gray except for its yellow category. The list starts with the next calendar month. A month costs 32.90€, 10.00€ more when Course Platform falls on three days in it, and 120.00€ more in March. Compare a month with `$S feed`: Netflix and Course Platform have no access offset, so their events are their charges. Do not use the last month, because the feed ends 12 months from today.
- **Layouts.** Run `$S resize 402 1600` and `$S proof page-iphone`, `$S resize 834 1194` and `$S proof page-ipad`, then `$S resize 1440 1100`. The iPhone view is taller than the phone, so that the picture also shows the months. Below 760 px everything is one column. From 760 px the costs are beside the list, and from 1240 px each subscription is one line that also shows the payment method. Only an access note has its own line. Run `$S check --css '.list .row:has(.name:text-is("Print Magazine")) .payment:text-is("mBank VISA")'`.
- **Dark mode.** Run `$S theme dark`, then `$S proof page-dark`. The header is near-white on a black page. Return with `$S theme light`.
- **Empty state.** Needs `launch --empty`. Run `$S check --role heading --name "Nothing due"` and `$S check --text "Add a subscription to see its next charge here."`. Run `$S check --css .side --absent`: no category or month is listed. Run `$S proof page-empty`. Then run `$S click --role button --name "Log out"` and `$S check --text "There is no active subscription."`: a guest cannot add one.

## Gotchas

- The page shows billing dates. The calendar feed shows access dates, so Cloud Storage differs by three days between them.
- The next charge is only in the header when sorted by date. The other orders list every subscription, so it appears twice in `rows`.
- An unknown `?sort=` value shows the date order.
