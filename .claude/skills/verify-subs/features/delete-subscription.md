# Delete a subscription

A subscription can be removed permanently from its editor, after a question in the same place.

## Sub-features

- `delete-keep` backs out without deleting.
- `delete-confirm` removes the subscription from the page and the calendar feed.

## How to get to it (user POV)

- Open a subscription, then choose `Delete subscription` at the bottom.
- Open `/subscriptions/<id>?delete=1`.

## Driving it with control-subs

Preconditions:

- Logged in, and `Verify Radio` exists. Use its current name if it was renamed.

- **Ask.** Run `$S click --role link --name "Verify Radio" --loose`, then `$S click --role link --name "Delete subscription" --then-text "Delete Verify Radio? You can't undo this."`. It ends `at: /subscriptions/<id>?delete=1`.
- **Keep.** Run `$S click --role link --name Keep`, then `$S check --css '#delete-question' --absent`. The editor stays open at `/subscriptions/<id>`.
- **Delete.** Ask again, then run `$S click --role button --name Delete --then-text "Verify Radio deleted"`.
- **Confirm.** Run `$S sql "SELECT count(*) FROM subscriptions WHERE service = 'Verify Radio'" --save delete-confirm`: `0`. `$S feed` no longer lists it.
- **Proof.** Run `$S proof delete-confirm`.
- **Without JavaScript.** Run `$S javascript off` before opening the page. The same steps work, and each one loads a page. Return with `$S javascript on`.

## Gotchas

- `--loose` is needed because the link of a subscription also contains its date, category and cost.
