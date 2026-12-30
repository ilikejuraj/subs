# Subs verification map

This directory is the maintained source for verifying what a Subs user can see and do. Read this index, then follow the matching feature file.

## Baseline preconditions

- `S=.claude/skills/verify-subs/scripts/control-subs`, run from the repo root.
- `$S launch` succeeded and `$S doctor` has no `FAIL`.
- `$S login` has been run, unless the feature file says otherwise.
- The database holds the seed listed in [SKILL.md](../SKILL.md#launch).
- Never drive an instance that this run did not launch.

## Driving conventions

- Treat commands as literal, and run the steps in order. Names are matched exactly, unless the command has `--loose`.
- Start with the default view: 1440 x 1100, light, JavaScript on. A recipe that changes it says how to return.
- Recipes start from the seed, unless their preconditions say otherwise. Add, edit and delete belong together and run in that order: the first adds `Verify Radio`, and the last removes it. For a clean start, use `cleanup` and `launch`.
- Expected dates depend on today in Europe/Bratislava. The app has no clock override, so work out the expected date first.

## Proof and skip reporting

- Exit 0 is not a pass. Compare every printed value with the recipe, and open every proof.
- Save a `proof` after the action, and confirm mutations with `sql`.
- Name proofs after the sub-feature ID, such as `add-save`.
- If an entry point cannot be reached, report the command and the unmet precondition. Do not count it as verified through another entry point.

## Feature entry contract

Each file has an H1, one paragraph, then exactly these H2s: `Sub-features`, `How to get to it (user POV)`, `Driving it with control-subs`, `Gotchas`.

## Features

- [Guests and login](./auth.md) covers the page without a login, private addresses, the passphrase, logout, an ended session, an expired form and an old tab.
- [Page](./dashboard.md) covers the next charge, the groups, sorting, spending, the next 12 months, the layouts, dark mode and the empty state.
- [Add a subscription](./add-subscription.md) covers the editor for a new subscription, the preview while typing, an image link, validation, duplicates and the notification.
- [Edit, cancel and reactivate](./edit-subscription.md) covers the editor, its addresses, locked fields, an ended subscription and the same steps without JavaScript.
- [Delete a subscription](./delete-subscription.md) covers the question before deleting, with and without JavaScript.
- [Icons](./icons.md) covers the lookup by name, website and image link, the small copy of a large picture, the colors from the logo, the notification and `refresh-icons`.
- [Calendar feed](./calendar-feed.md) covers copying the link and the events it serves.
