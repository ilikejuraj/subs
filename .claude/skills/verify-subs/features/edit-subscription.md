# Edit, cancel and reactivate

Choosing a subscription opens it in the editor, which has its own address. Cancelling shows the end date and locks the billing details until the subscription is active again.

## Sub-features

- `edit-open` opens from a subscription or a direct address, without loading a page.
- `edit-close` closes with Escape, `Close`, a click outside, or browser Back.
- `edit-save` stores changes.
- `edit-cancel` sets the end date to the end of the paid period.
- `edit-locked` allows only the service name and the icon to change while cancelled.
- `edit-reactivate` clears the end date.

## How to get to it (user POV)

- Choose a subscription in the list or in the header.
- Open `/subscriptions/<id>`.

## Driving it with control-subs

Preconditions:

- Logged in, and `Verify Radio` exists as created by the [add recipe](./add-subscription.md).

- **Open and close.** Run `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`. It ends `at: /subscriptions/<id>`. Run `$S press Escape`, then `$S check --css '#subscription-editor[open]' --absent`. Reopen and repeat with `$S back`, and with `$S click --role link --name Close`. Each ends `at: /`.
- **Direct address.** Run `$S goto /subscriptions/1`, then `$S check --label Service --value Netflix`. Return with `$S goto /`.
- **Unknown address.** Run `$S goto /subscriptions/999 --then-text "That subscription could not be found."`. It ends `at: /`.
- **Cancel with a new cost.** Open Verify Radio. Run `$S fill --label "Cost in €" --value 11`, `$S click --text Cancelled --within '#subscription-editor' --then-text "The details below are locked."`, `$S check --label "Cost in €" --disabled`, `$S proof edit-cancel`, then `$S click --css '#save-subscription' --then-text "Verify Radio saved"`.
- **Confirm.** Run `$S sql "SELECT active, end_date, cost, category FROM subscriptions WHERE service = 'Verify Radio'" --save edit-cancel`. `active` is `f`, `cost` is `11.00`, `category` is still `Professional`, and `end_date` is the next charge date after today plus two days, the date that the editor showed.
- **Locked while cancelled.** Reopen it. Run `$S check --label "Cost in €" --disabled`. Rename it with `$S fill --label Service --value "Verify Radio 2"` and save. The rename is stored and the other values are unchanged.
- **Reactivate.** Open Verify Radio 2, run `$S click --text Active --within '#subscription-editor'`, and save. In `sql`, `active` is `t` and `end_date` is empty.
- **Without JavaScript.** Run `$S javascript off`, then `$S goto /`. Cancel, rename and reactivate once more. The details lock only after saving, and reactivating keeps the saved details. Return with `$S javascript on`.

## Gotchas

- Changes made to the billing details just before choosing Cancelled are saved, even though the fields then look disabled. This is intended.
- Choosing Active and then Cancelled again on a cancelled subscription brings back its saved details.
- Netflix is ID 1 only in a fresh seeded instance.
