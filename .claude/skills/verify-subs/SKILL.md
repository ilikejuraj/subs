---
name: verify-subs
description: Launch and drive the real Subs web app (Flask, Vite, PostgreSQL) in a disposable local instance and capture proof. Use to verify a change to login, the dashboard, the subscription editor, deletion, the calendar feed, migrations or frontend assets, beyond what the database-free pytest suite covers.
---

# Verify Subs

Everything goes through one executable. Run it from the repo root:

```bash
S=.claude/skills/verify-subs/scripts/control-subs
$S --help
```

It is a self-contained `uv` script. PostgreSQL 16 and Playwright come from its inline dependencies, not from the project's. It needs `uv`, Bun, network access on first use, and Node 26 (directly or through `mise`).

**Never verify with a plain `flask run`.** The checkout's `.env` can point at the real remote database. `control-subs` replaces every setting with disposable values and refuses to launch if `.env` or `.env.example` contains a key it does not know. If that happens, add a disposable value to `app_env()` in the script.

## Launch

```bash
$S launch           # migrated and seeded
$S launch --empty   # migrated, no subscriptions
```

`launch` returns only when the app is usable: database created, all migrations applied, data seeded, Flask, Vite and headless Chromium answering, and the login form loaded. It prints `ready: http://localhost:<port>`, the passphrase, and the evidence directory. If it fails, it stops what it started and prints the failing log. The first run also downloads Chromium to Playwright's user cache. Every launch prints two console errors for status 404. They are the icons of the app, which only Vercel serves.

- Flask runs without a reloader. After changing Python, templates or migrations, run `cleanup` and `launch` again. Vite serves JS and CSS changes live; reload with `goto`.
- One instance per checkout. A second `launch` is refused, so do not drive an instance another agent is using. Separate worktrees can run at the same time.
- Vite runs only once per checkout. While `bun run dev` runs in this one, `launch` fails with "Found another Vite dev process". Ask the owner to stop that server, or launch from a new worktree. `git worktree add --detach <path> HEAD` creates one at your commit. It has no uncommitted changes, so copy yours into it before `launch`, and compare `git diff` in both.

The seed (`scripts/seed.sql`):

| Service | Category | Schedule | Cost | State |
| --- | --- | --- | --- | --- |
| Netflix | Entertainment | monthly from 31 Jan 2026 | 12.90€ | active |
| Cloud Storage | Essential | yearly from 15 Mar 2025, offset +3 days | 120.00€ | active |
| Course Platform | Professional | every 2 weeks from 5 Jan 2026 | 10.00€ | active |
| Print Magazine | Entertainment | monthly from 1 Jun 2025 | 7.50€ | cancelled, ends 20 days after launch |

No row has an icon at first, so every service shows letters.

## Doctor

```bash
$S doctor
```

Read-only. Run it after `launch` and whenever something looks wrong. It checks that our processes own their ports, that the commit and server code match what was launched, that Flask is connected to the disposable database, and that the browser loads assets from our Vite. It also reports the current page and whether the browser is logged in. Any `FAIL` exits 1: run `cleanup`, then `launch`.

## Drive

Page state persists between commands. Each command exits 1 on failure and prints browser console errors.

```bash
$S login                                                  # through the real login form
$S end-session                                            # log out in a second tab; this page stays open
$S goto /                                                 # also: back, forward, reload, press Escape
$S check --text '44.57€ a month'                          # or --absent, --disabled, --value V
$S click --role link --name Netflix --loose               # exact name or text unless --loose
$S fill --label "Cost in €" --value 9.99
$S select --label "Paid with" --value "mBank VISA"
$S click --text Cancelled --within '#subscription-editor'
$S click --css '#save-subscription' --then-text "Netflix saved"
$S drag-out --label Service                               # press on a field, let go in the middle of the page
$S rows                                                   # the page heading, the next charge, then the list with its headings and dates
$S click --role link --name "Copy calendar link" --then-text "Calendar link copied"
$S clipboard                                              # the copied link
$S resize 402 874                                         # true widths from 320 px; the layout changes at 760 and 1240 px
$S theme dark                                             # or light
$S javascript off                                         # from the next page load; turn it on again afterwards
$S feed                                                   # fetch the calendar without a session
$S sql "SELECT service, active, end_date FROM subscriptions"   # read-only session
$S fill --label Icon --value '{fixtures}/icon.svg'        # an image that needs no outside service
$S refresh-icons                                          # the maintenance command, needs the network
```

Targets are `--role`/`--name`, `--label`, `--text` or `--css`, optionally scoped with `--within`. Open a subscription with `--role link --loose`, because its link also contains the category and the cost. Use `--then-text` for notifications: they disappear after 3 seconds, and errors after 6. `resize`, `theme` and `javascript` last until they are changed or the instance is cleaned up.

Pick recipes from [the feature map](features/README.md).

## Evidence

```bash
$S proof edit-saved          # edit-saved.png and edit-saved.aria.txt, with URL and commit
$S feed --save feed-after    # feed-after.ics
$S sql "SELECT ..." --save row-after
```

Files go to `tmp/verify-subs/<timestamp>/` in the repo (gitignored). `transcript.log` there records every command that reached the instance, with its output and exit code. The `.png` shows only the visible part of the page, and the `.aria.txt` covers all of it. The files contain the calendar token of this launch, which is worthless after `cleanup`.

A proof must:

- use the real user path: click and type, never insert rows or call services to reach the state being proved;
- show the action and the resulting state (the transcript plus `proof`);
- confirm mutations a second way, with `sql` after the UI reports success, and `feed` when dates or status changed;
- mock nothing.

Flask looks up icons at jsDelivr, Simple Icons and Google. Saving a new name or icon therefore uses the network. Without it, the save still works and the page shows letters. A step that needs the network says so.

Not covered here: Safari, touch, the Back button over HTTPS, a copy that the browser blocks (every command grants the clipboard permission), production asset URLs, secure cookies, the Vercel build, and the Vercel Firewall login limit. Report those as unverified.

## Cleanup

```bash
$S cleanup
```

Stops only the process groups that `launch` recorded and deletes the scratch directory with its database. Evidence is kept. Always run it, including after a failed run. `cleanup` with nothing running is harmless.
