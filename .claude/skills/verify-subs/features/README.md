# Subs verification map

This directory is the maintained source for verifying what a Subs user can see and do. Read this index, then follow the matching feature file.

## Baseline preconditions

- `S=.claude/skills/verify-subs/scripts/control-subs`, run from the repo root.
- `$S launch` succeeded and `$S doctor` has no `FAIL`.
- `$S login` has been run, unless the feature file says otherwise.
- The database holds the seed listed in [SKILL.md](../SKILL.md#launch).
- Never drive an instance that this run did not launch.

## Driving conventions

- Treat commands as literal. Names are matched exactly.
- Every recipe starts from the seed. Recipes that add data use the service name `Verify Radio` and say how to remove it. For a clean start, use `cleanup` and `launch`.
- Dates marked "relative" depend on today in Europe/Bratislava. The app has no clock override, so work out the expected date first.

## Proof and skip reporting

- Save a `proof` after the action, and confirm mutations with `sql`.
- Name proofs after the sub-feature ID, such as `add-save`.
- If an entry point cannot be reached, report the command and the unmet precondition. Do not count it as verified through another entry point.

## Feature entry contract

Each file has an H1, one paragraph, then exactly these H2s: `Sub-features`, `How to get to it (user POV)`, `Driving it with control-subs`, `Gotchas`.

## Features

- [Log in and out](./auth.md) covers the passphrase, protected pages and logout.
- [Dashboard](./dashboard.md) covers spending totals, filters, sorting, the chart, the card layout and the empty state.
- [Add a subscription](./add-subscription.md) covers the add dialog, validation and duplicates.
- [Edit, cancel and reactivate](./edit-subscription.md) covers the edit dialog, its URLs, and locked fields.
- [Delete a subscription](./delete-subscription.md) covers the confirmation dialog.
- [Calendar feed](./calendar-feed.md) covers copying the link and the events it serves.
