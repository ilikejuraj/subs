# UI

Status: built. The design is A2, and the end of this file explains how it was chosen.

## The design

[notes.md](../prototypes/a2-agenda/notes.md) lists every change, the final palette, and the color rules.

![A2 on iPhone](../prototypes/a2-agenda/iphone.webp)
![A2 on iPad](../prototypes/a2-agenda/ipad.webp)
![A2 on MacBook](../prototypes/a2-agenda/macbook.webp)

The header on seven different days, in light and dark mode.

![Header on seven days](../prototypes/a2-agenda/headers.webp)

## The editor

![The editor for six services, in light and dark mode](../prototypes/a2-agenda/editor.webp)

## How controls react

Pointing tints, pressing deepens the tint, and selected is filled. [notes.md](../prototypes/a2-agenda/notes.md) has the details and the two ideas that lost. The finished styles are in [states/fill.css](../prototypes/a2-agenda/states/fill.css).

The fill of the status and the category is one highlight that slides to the new choice. With reduced motion it does not slide.

## Where the app differs from the prototype

- The status and category highlight slides, and the three categories have the same width.
- A cancelled subscription is gray, but its category keeps its full color.
- Every date in the list has the same weight. In the prototype, nearer dates are bolder.
- The footer says "Made by Juraj".
- The subscriptions in the header have a category dot too, with an outline.

## What the build must keep

- iOS Safari may ignore pressed styles unless the page listens for touches. Add an empty `touchstart` listener.
- Saving reloads the page, so the server puts the notification into the new page and the script fades it in. Without JavaScript it stays visible.
- A click outside the editor closes it only when the press also started outside. Otherwise, selecting text and letting go outside the editor closes it and loses the edits.

## What the server computes

- **Header.** The next billing date of any active subscription, and every subscription charged on that day. The one with the highest yearly cost comes first and sets the color.
- **Groups, sorted by date.** "Later this week" up to Sunday, then the rest of the month, then "Later". If this week reaches into a new month, the second group is that new month. Last comes "Ended", for cancelled subscriptions whose access is over. The subscriptions in the header are not repeated. "Later this week" shows its sum to the owner.
- **Groups, sorted by cost or name.** Active subscriptions, then cancelled ones.
- **Sorting.** Each sort word is a link, such as `/?sort=cost`, so the server groups the list and sorting works without JavaScript. There is no filter, because cancelled subscriptions are always apart.
- **Rows sorted by cost.** The owner sees the monthly cost first and the real price beside it, under "Cost per month". A guest sees the share in percent, under "Share of cost".
- **Totals.** The owner sees the monthly and yearly sum. A guest sees the number of active and cancelled subscriptions.
- **Categories.** The share of each category in percent, and its monthly amount for the owner.
- **The access note.** It appears only for active subscriptions with an offset that is not zero. The end date of a cancelled one already includes the offset. Its date is the billing date shown in the row plus the offset. It says "Access renews", or "Access renewed" when that date is past. Do not use `Schedule.next_access_date` with the offset for it, because that can belong to a different charge.
- **Letters.** The first letters of the first two words, or of the only word. The words "v", "a", "the", and "of" do not count.
- **Nothing active.** The header says "Nothing due" and asks the owner to add a subscription.
- **Next 12 months.** It starts with the next calendar month. List all charges once, with today as `as_of`, and then group them by month. Asking month by month loses a subscription that starts on the first of a month. Each month adds up the charges that fall in it by billing date, split by category. The owner gets sums, and a guest gets the number of charges.

The functions `render`, `row`, `dayList`, and `letters` in [the prototype](../prototypes/a2-agenda/index.html) show the exact wording and order.

The date logic must stay in Python. The prototype's JavaScript copy of it exists only because a prototype has no server.

## Pages besides the dashboard

- **Login.** `/login` is the guest page with the login form open.
- **Expired form.** `errors/csrf.html` has the black header, what to do, and a link to the page.

## Rules

- No logo and no branding for Subs.
- The icon sits on a light tile in both themes.
- The guest page must look finished. No blanks, dots, or blurred numbers where amounts would be.
- When a subscription is cancelled, the editor says how to unlock the locked fields.
- Do not use Tailwind, daisyUI, glass effects, stat cards, or uppercase labels.

## How the design was chosen

This part is history. Do not build from it.

You asked for iPhone first. A answers "what do I pay next, and how much" on the first phone screen, in date order, with seven full rows. It uses the system font, so nothing is downloaded. It is also the least work to build.

C was the runner-up, and the best of the four on iPad and MacBook.

### Comparison of the four designs

| | A Agenda | B Proportions | C Calendar | D Shelf |
| --- | --- | --- | --- | --- |
| Idea | What is charged next, in order | Each block's area is its share of spending | A wall calendar with the list beside it | The icons stand on shelves, one per category |
| Best at | Next charges, on any screen | Seeing where the money goes | The shape of a month | Recognition and character |
| Subscriptions fully visible on the first iPhone screen, of 17 | 7 | 3 | 2, plus the month grid | 9 |
| Page height on iPhone | 2,308 px | 1,871 px | 2,019 px | 1,488 px |
| Finding what is next | Immediate | One sentence at the top. On wide screens, sorting works only inside each category | Good early in a month, weaker near its end | Spread over three shelves |
| Guest view | Schedule replaces the price | Percentage replaces the price | The calendar without the blue amounts | Schedule replaces the price |
| Font | System | Archivo | Asap | Archivo |
| Extra work | A monthly forecast on the server | Two layouts, one list on phones and columns elsewhere | Month paging and day selection | Icon proportions, and black icons that turn white in dark mode |
| Needs from icons | Small tile | Small tile | Small tile | Large and sharp. A 128 px site icon is too small |

A, B, and D have no filter for active and cancelled subscriptions, because they always show cancelled ones in a separate place. C has the filter.

### Screenshots of the four designs

Each image shows owner, guest, editor, cancelled editor, add, and login. Light is on top and dark is below.

#### A, Agenda

![Agenda on iPhone](../prototypes/a-agenda/iphone.webp)
![Agenda on iPad](../prototypes/a-agenda/ipad.webp)
![Agenda on MacBook](../prototypes/a-agenda/macbook.webp)

#### B, Proportions

![Proportions on iPhone](../prototypes/b-proportions/iphone.webp)
![Proportions on iPad](../prototypes/b-proportions/ipad.webp)
![Proportions on MacBook](../prototypes/b-proportions/macbook.webp)

#### C, Calendar

![Calendar on iPhone](../prototypes/c-calendar/iphone.webp)
![Calendar on iPad](../prototypes/c-calendar/ipad.webp)
![Calendar on MacBook](../prototypes/c-calendar/macbook.webp)

#### D, Shelf

![Shelf on iPhone](../prototypes/d-shelf/iphone.webp)
![Shelf on iPad](../prototypes/d-shelf/ipad.webp)
![Shelf on MacBook](../prototypes/d-shelf/macbook.webp)

### What was checked

One script ran the same checks on all four, and all four pass:

- Login with a wrong and a right passphrase, edit, cancel, Escape, add, delete, and log out, on all three devices.
- No horizontal scroll at 11 widths from 320 to 1440 px.
- No WCAG A or AA violation that axe can detect, in light and dark.
- Touch targets of at least 44 px and input text of at least 16 px on iPhone and iPad.
- No amount, payment method, or calendar token in the guest page. The fake data file contains them, because a prototype has no server.

Not checked: Safari, a real iPhone, and VoiceOver.

Each design's palette, type, and rejected ideas are in its `notes.md`, next to the prototype.
