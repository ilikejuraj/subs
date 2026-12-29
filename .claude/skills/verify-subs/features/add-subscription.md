# Add a subscription

A dialog on the dashboard creates a subscription, reports invalid fields in place, and refuses a duplicate service name.

## Sub-features

- `add-open` opens a blank dialog.
- `add-validate` reports field errors and keeps the dialog open.
- `add-duplicate` refuses an existing service name.
- `add-save` stores the subscription and shows it in the list.

## How to get to it (user POV)

- Choose `Add subscription` below the list.

## Driving it with control-subs

Preconditions:

- Logged in. No service is named `Verify Radio`.

- **Open.** Run `$S click --css '#add-subscription'`, then `$S check --role heading --name "Add subscription"`.
- **Validate.** Submit it blank. Run `$S click --css '#save-subscription' --then-text "Service name is required."` and `$S check --text "Cost is required."`.
- **Duplicate.** Run `$S fill --label Service --within '#subscription-editor' --value Netflix`, `$S fill --label Cost --within '#subscription-editor' --value 5`, then `$S click --css '#save-subscription' --then-text "already exists"`.
- **Fill in.** Run:
  - `$S fill --label Service --within '#subscription-editor' --value "Verify Radio"`
  - `$S fill --label "Original charge date" --within '#subscription-editor' --value 31.01.2026`
  - `$S select --label Category --within '#subscription-editor' --value Professional`
  - `$S fill --label "Access offset in days" --within '#subscription-editor' --value 2`
  - `$S fill --label Cost --within '#subscription-editor' --value 9.99`
- **Save.** Run `$S click --css '#save-subscription' --then-text "Verify Radio was added."`. It ends `at: /`.
- **Confirm.** Run `$S rows`: Verify Radio is Active at 9.99€ monthly and 119.88€ yearly, and its next event is two days after a month-end charge date. Run `$S sql "SELECT * FROM subscriptions WHERE service = 'Verify Radio'" --save add-save`.
- **Proof.** Run `$S proof add-save`.
- **Restore.** Delete it with the [delete recipe](./delete-subscription.md).

## Gotchas

- The header button and the dialog's submit button share the name `Add subscription`. Use `#add-subscription` and `#save-subscription`.
- A rejected form prints a console error for `422`. That is expected.
- After a rejected form the address is `/subscriptions/add`, which cannot be opened directly.
- Dates are `DD.MM.YYYY`.
