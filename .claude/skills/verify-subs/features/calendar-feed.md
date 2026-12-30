# Calendar feed

Subs publishes an iCalendar feed with the next 12 months of renewals and the end dates of cancelled subscriptions. Anyone with the secret link can read it without logging in.

## Sub-features

- `feed-copy` copies the link from the page.
- `feed-events` lists renewals and expirations.
- `feed-secret` returns 404 for a wrong link.

## How to get to it (user POV)

- Choose the calendar button at the top, then subscribe to the copied link in a calendar app.

## Driving it with control-subs

Preconditions:

- Logged in for `feed-copy`. The other steps need no session.

- **Copy.** Run `$S click --role link --name "Copy calendar link" --then-text "Calendar link copied"`, then `$S clipboard`. It prints `http://localhost:<port>/calendar/<token>.ics`.
- **Read.** Run `$S feed --save feed-events`. It prints `HTTP 200 text/calendar; charset=utf-8` and one `YYYYMMDD <service>` line per event. With the seed: Netflix falls on the last day of each month, 12 times (13 if the window starts and ends on such a day); Cloud Storage appears once, on 18 March (twice if today is 18 March, because both ends of the window count); Course Platform appears every 14 days, 26 or 27 times; Print Magazine appears once, 20 days after launch.
- **Details.** Run `grep -E '^(NAME|DESCRIPTION)' <file> | sort -u` with the path that `feed` printed. The four events differ only in these details, and `\n` is written as text:
  - `NAME:Subscriptions`
  - `DESCRIPTION:Entertainment\nEvery month\n12.90€\nmBank MasterCard`
  - `DESCRIPTION:Entertainment\nEvery month\n7.50€\nmBank VISA`
  - `DESCRIPTION:Essential\nEvery year\n120.00€\nmBank VISA`
  - `DESCRIPTION:Professional\nEvery 2 weeks\n10.00€\nmBank MasterCard`
- **Follow the copied link.** Run `$S feed --path /calendar/<token>.ics` with the path from the clipboard. The events are the same.
- **Wrong link.** Run `$S feed --path /calendar/wrong.ics --expect-status 404`. It prints `HTTP 404 text/html; charset=utf-8`.

## Gotchas

- `feed` groups events by subscription, not by date.
- Events are on access dates, while the page shows billing dates.
- Without JavaScript the button is a plain link to the feed.
- The window starts today, so a renewal due today is included, except the very first charge of a subscription with no offset that starts today.
- The token is random for each launch, and it appears in the evidence. Never use a real feed link here.
- `feed` prints only the date and the service of each event. The other details are in the file from `--save`.
