# Guests and login

Anyone who opens Subs sees the services, their dates, their schedules and the division of the spending. The passphrase adds the amounts, the payment methods, the calendar link and the editor.

## Sub-features

- `auth-guest` shows the page without anything private.
- `auth-guard` sends guests from a private address to the login form.
- `auth-form` opens and closes the login form in the header.
- `auth-reject` refuses an empty or a wrong passphrase.
- `auth-login` shows the private values.
- `auth-logout` hides them again, also after Back and from an old page, and leaves no passphrase in the form.
- `auth-ended` handles a page that is still open after its session ended.
- `auth-old-tab` logs in from a page that is older than its form's token.

## How to get to it (user POV)

- Open `/` while logged out.
- Choose `Log in` at the top, or open `/login`.
- Choose the log out button at the top.

## Driving it with control-subs

Preconditions:

- Freshly launched and not logged in, with unmodified seed data.

- **Guest page.** Run:
  - `$S goto /`
  - `$S rows`: the same headings, dates and services as for the owner. Each one ends with its schedule, such as `Monthly`.
  - `$S check --text "3 active"` and `$S check --text "1 cancelled"`
  - `$S check --css 'body:not(:has-text("€")):not(:has-text("mBank"))'`: no amount and no payment method.
  - `$S check --css 'body:not(:has(a[href^="/subscriptions"], dialog, [data-copy]))'`: no subscription is a link, and there is no `Add`, no editor and no calendar link.
- **Guest shares.** Run:
  - `$S click --role link --name Cost`, which ends `at: /?sort=cost`
  - `$S rows`: under `Share of cost`, Course Platform 49%, Netflix 29%, Cloud Storage 22%. Under `Cancelled`, Print Magazine with its schedule.
  - `$S proof auth-guest`: `Spending by category` has Essential 22%, Entertainment 29% and Professional 49%. `Charges by month` has the number of charges. A month has 3, one more when Course Platform falls on three days in it, and one more in March.
  - `$S goto /`
- **Guard.** Run `$S goto /subscriptions/1`. It ends `at: /login`. Run `$S check --css '[name=passphrase]:focus'`: the form is open. Run `$S resize 402 874`, `$S proof auth-form` and `$S resize 1440 1100`. On an iPhone the field and `Log in` are on one line, and the schedule of each service is at its right.
- **Open and close the form.** The page stays `at: /`. Run:
  - `$S goto /`
  - `$S click --role link --name "Log in"`, then `$S check --css '[name=passphrase]:focus'`
  - `$S press Escape`, then `$S check --label Passphrase --absent` and `$S check --css '[data-open-login]:focus'`
  - `$S click --role link --name "Log in"`, then `$S click --role link --name Cancel` and `$S check --label Passphrase --absent`
- **Reject.** Submit nothing, then a wrong passphrase. Both end `at: /login`. Run:
  - `$S click --role link --name "Log in"`
  - `$S click --role button --name "Log in" --then-text "Enter the passphrase."`
  - `$S fill --label Passphrase --value wrong`
  - `$S click --role button --name "Log in" --then-text "Wrong passphrase. Try again."`
  - `$S proof auth-reject`: the page is still the one for guests.
  - `$S reload`, then `$S check --text "Wrong passphrase. Try again." --absent`: the browser did not send the passphrase again.
- **Close after a rejection.** The passphrase and the error go away. Run:
  - `$S click --role button --name "Log in" --then-text "Enter the passphrase."`
  - `$S fill --label Passphrase --value typed`
  - `$S press Escape`, which ends `at: /`
  - `$S click --role link --name "Log in"`, then `$S check --label Passphrase --value ''`
  - `$S check --text "Enter the passphrase." --absent`
- **Log in.** Run `$S login`. It fills the same form and ends `at: /`. Run `$S check --text '44.57€ a month'`, then `$S doctor`: it says `logged in`.
- **Skip login when logged in.** Run `$S goto /login`. It ends `at: /`.
- **Log out.** Run `$S click --role button --name "Log out" --then-text "Logged out"` and `$S proof auth-logout`. It ends `at: /`. Run `$S check --css 'body:not(:has-text("€"))'`, then `$S doctor`: it says `logged out`.
- **Back.** Run `$S back`, then `$S check --css 'body:not(:has-text("€"))'`: the page of the owner does not come back.
- **Back to the login form.** Run `$S login` and `$S click --role button --name "Log out" --then-text "Logged out"`. Run `$S back` and once more `$S back`, which ends `at: /login`. Run `$S check --label Passphrase --value ''`: the passphrase is gone.
- **Ended session.** Run `$S login`, then `$S end-session`: the page still shows amounts. Run `$S check --text '44.57€ a month'`, then `$S click --role link --name "Print Magazine" --loose --then-text "Passphrase"`. It ends `at: /login`.
- **Log out on an old page.** Run `$S login`, `$S end-session` and `$S click --role button --name "Log out" --then-text "Logged out"`. It ends `at: /`.
- **Expired form.** Save an editor whose session ended. Run `$S login`, `$S goto /subscriptions/1`, `$S end-session`, `$S click --css '#save-subscription' --then-text "Your form has expired"` and `$S proof auth-ended`. Return with `$S click --role link --name "Open subscriptions"`, which ends `at: /`.
- **Old tab.** A login in a second tab makes the token of this page invalid, and the form gets a new one before it is sent. Run:
  - `$S goto /`, then `$S end-session`
  - `$S click --role link --name "Log in"`
  - `$S fill --label Passphrase --value "verify subs passphrase"`
  - `$S click --role button --name "Log in"`, which ends `at: /`
  - `$S check --text '44.57€ a month'`
  - `$S click --role button --name "Log out" --then-text "Logged out"`
- **Without JavaScript.** The form is on its own address. Run:
  - `$S javascript off` and `$S goto /`
  - `$S click --role link --name "Log in"`, which ends `at: /login`
  - `$S click --role link --name Cancel`, which ends `at: /`
  - `$S goto /login` and `$S fill --label Passphrase --value wrong`
  - `$S click --role button --name "Log in" --then-text "Wrong passphrase. Try again."`
  - `$S reload`, then `$S check --text "Wrong passphrase. Try again." --absent`: the browser did not send the passphrase again. Here only the redirect prevents it.
  - `$S login`, then `$S click --role button --name "Log out" --then-text "Logged out"`
  - `$S javascript on` and `$S goto /`

## Gotchas

- The expired-form page has status 400, so it prints a console error. It appears when a form is sent after its session ended, or more than an hour after its page was loaded. The login form avoids it with JavaScript, and the log out button never leads to it.
- `goto` prints the status after redirects, so a private address shows `HTTP 200`. Check the `at:` line.
- `check --absent` ignores what is hidden, so `auth-guest` uses `:not(:has(...))`.
- Safari can show the page of the owner after Back over HTTP, although it is sent with `no-store`. Over HTTPS, as in production, it does not.
- A logout while a save is still running needs two commands at the same time, so no recipe shows it. `tests/test_auth.py` covers it.
- There is no rate limit locally. It is a Vercel Firewall rule.
