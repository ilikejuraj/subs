# Edit, cancel and reactivate

Choosing a subscription opens it in a dialog with its own address. Cancelling calculates an end date and locks the billing details until the subscription is active again.

## Sub-features

- `edit-open` opens from the service name, the row, or a direct address.
- `edit-close` closes with Escape, the close button, Cancel, or browser Back.
- `edit-save` stores changes.
- `edit-cancel` sets the end date to the end of the paid period.
- `edit-locked` allows only the service name and image URL to change while cancelled.
- `edit-reactivate` clears the end date.

## How to get to it (user POV)

- Choose a service name or anywhere else on its row or card.
- Open `/subscriptions/<id>`.

## Driving it with control-subs

Preconditions:

- Logged in, and `Verify Radio` exists as created by the [add recipe](./add-subscription.md).

- **Open and close.** Run `$S click --role button --name "Edit Verify Radio"`. It ends `at: /subscriptions/<id>`. Run `$S press Escape`, then `$S check --css '#subscription-editor[open]' --absent`. Reopen and repeat with `$S back`.
- **Direct address.** Run `$S goto /subscriptions/1 --then-text "Edit subscription"`. The heading is `Netflix`. Return with `$S goto /`.
- **Unknown address.** Run `$S goto /subscriptions/999 --then-text "could not be found"`. It ends `at: /`.
- **Cancel with a new cost.** Open Verify Radio. Run `$S fill --label Cost --within '#subscription-editor' --value 11`, `$S select --label Status --within '#subscription-editor' --value false`, `$S check --label Cost --within '#subscription-editor' --disabled`, then `$S click --css '#save-subscription' --then-text "was updated."`.
- **Confirm.** Run `$S sql "SELECT active, end_date, cost FROM subscriptions WHERE service = 'Verify Radio'" --save edit-cancel`. `active` is `f`, `cost` is `11.00`, and `end_date` is the next charge date after today plus two days.
- **Locked while cancelled.** Reopen it. Run `$S check --label Category --within '#subscription-editor' --disabled`. Rename it with `$S fill --label Service --within '#subscription-editor' --value "Verify Radio 2"` and save. The rename is stored and the other values are unchanged.
- **Reactivate.** Open `Edit Verify Radio 2`, run `$S select --label Status --within '#subscription-editor' --value true`, and save. In `sql`, `active` is `t` and `end_date` is empty.
- **Proof.** Run `$S proof edit-cancel` after cancelling.

## Gotchas

- Status values are `true` and `false`; the labels are Active and Cancelled.
- Changes made to the billing fields just before choosing Cancelled are saved, even though the fields then look disabled. This is intended.
- Netflix is ID 1 only in a fresh seeded instance.
