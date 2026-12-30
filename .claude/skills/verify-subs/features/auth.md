# Log in and out

A single passphrase unlocks the app. Without it, every page except the calendar feed leads to the login page.

## Sub-features

- `auth-guard` sends logged-out visitors to `/login`.
- `auth-reject` refuses a wrong passphrase.
- `auth-login` opens the page.
- `auth-logout` ends the session.

## How to get to it (user POV)

- Open any page while logged out.
- Choose the log out button at the top.

## Driving it with control-subs

Preconditions:

- Freshly launched and not logged in.

- **Guard.** Open a private page. Run `$S goto /subscriptions/1`. It ends `at: /login`.
- **Reject.** Submit a wrong passphrase. Run `$S fill --label Passphrase --value wrong`, then `$S click --role button --name "Log in" --then-text "Wrong passphrase. Try again."`. It stays `at: /login`.
- **Log in.** Run `$S login`. It fills the same form and ends `at: /`.
- **Skip login when logged in.** Run `$S goto /login`. It ends `at: /`.
- **Log out.** Run `$S click --role button --name "Log out" --then-text "Logged out"`. It ends `at: /login`. Then `$S goto /` also ends `at: /login`.
- **Proof.** Run `$S proof auth-logout`.

## Gotchas

- If the session ends while the page is open, choosing a subscription leads to `/login`.
- An expired form shows its own page. In the browser it appears after a login form was left open for more than an hour.
- `goto` prints the status after redirects, so a guarded page shows `HTTP 200`. Check the `at:` line.
- There is no rate limit locally. It is a Vercel Firewall rule.
