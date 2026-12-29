# Delete a subscription

A subscription can be removed permanently from its edit dialog, after a second confirmation.

## Sub-features

- `delete-keep` backs out without deleting.
- `delete-confirm` removes the subscription from the dashboard and the calendar feed.

## How to get to it (user POV)

- Open a subscription, then choose `Delete subscription` at the bottom of the dialog.

## Driving it with control-subs

Preconditions:

- Logged in, and `Verify Radio` exists. Use its current name if it was renamed.

- **Ask.** Run `$S click --role button --name "Edit Verify Radio"`, then `$S click --css '#request-delete' --then-text "Delete Verify Radio?"`.
- **Keep.** Run `$S click --role button --name "Keep subscription"`, then `$S check --css '#delete-confirmation[open]' --absent`. The edit dialog stays open.
- **Delete.** Run `$S click --css '#request-delete' --then-text "Delete Verify Radio?"`, then `$S click --role button --name "Delete permanently" --then-text "was permanently deleted."`.
- **Confirm.** Run `$S sql "SELECT count(*) FROM subscriptions WHERE service = 'Verify Radio'" --save delete-confirm`: `0`. `$S feed` no longer lists it.
- **Proof.** Run `$S proof delete-confirm`.

## Gotchas

- The delete request is only possible through the confirmation dialog. `Delete permanently` is disabled until it opens.
