# Log in and out

A single passphrase unlocks the app. Without it, every page except the calendar feed leads to the login page.

## Sub-features

- `auth-guard` sends logged-out visitors to `/login`.
- `auth-reject` refuses an empty or a wrong passphrase.
- `auth-login` opens the page.
- `auth-logout` ends the session.
- `auth-ended` handles a page that is still open after its session ended.

## How to get to it (user POV)

- Open any page while logged out.
- Choose the log out button at the top.

## Driving it with control-subs

Preconditions:

- Freshly launched and not logged in.

- **Guard.** Open a private page. Run `$S goto /subscriptions/1`. It ends `at: /login`.
- **Reject.** Submit nothing, then a wrong passphrase. Run `$S click --role button --name "Log in" --then-text "Enter the passphrase."`, `$S fill --label Passphrase --value wrong`, then `$S click --role button --name "Log in" --then-text "Wrong passphrase. Try again."`. It stays `at: /login`.
- **Log in.** Run `$S login`. It fills the same form and ends `at: /`.
- **Skip login when logged in.** Run `$S goto /login`. It ends `at: /`.
- **Log out.** Run `$S click --role button --name "Log out" --then-text "Logged out"` and `$S proof auth-logout`. It ends `at: /login`. Then `$S goto /` also ends `at: /login`.
- **Ended session.** The browser restores the old page when you go back. Run `$S login`, `$S click --role button --name "Log out" --then-text "Logged out"` and `$S back`. It ends `at: /` and shows the subscriptions. Then `$S click --role link --name "Print Magazine" --loose --then-text "Passphrase"` ends `at: /login`.
- **Expired form.** Do the same, but send a form from the old page. Run `$S login`, `$S click --role button --name "Log out" --then-text "Logged out"`, `$S back`, `$S click --role button --name "Log out" --then-text "Your form has expired"` and `$S proof auth-expired`. Return with `$S click --role link --name "Open subscriptions"`, which ends `at: /login`.

## Gotchas

- The expired-form page has status 400, so it prints a console error. It appears when any form is sent after its session ended, or more than an hour after its page was loaded.
- `back` can print a console error about a WebSocket. That is Vite's connection, which closes while the page is stored.
- `goto` prints the status after redirects, so a guarded page shows `HTTP 200`. Check the `at:` line.
- There is no rate limit locally. It is a Vercel Firewall rule.
