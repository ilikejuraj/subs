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

- Logged in, and `Verify Radio` exists under exactly this name, as the [edit recipe](./edit-subscription.md) leaves it.

- **Ask.** Run `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`, then `$S click --role link --name "Delete subscription" --then-text "Delete Verify Radio? You can't undo this."`. It ends `at: /subscriptions/<id>?delete=1`.
- **Keep.** Run `$S click --role link --name Keep`, then `$S check --css '#delete-question' --absent`. The editor stays open at `/subscriptions/<id>`. Run `$S sql "SELECT count(*) FROM subscriptions WHERE service = 'Verify Radio'" --save delete-keep`: `1`.
- **Delete.** Run `$S click --role link --name "Delete subscription" --then-text "Delete Verify Radio? You can't undo this."`, then `$S click --role button --name Delete --then-text "Verify Radio deleted"` and `$S proof delete-confirm`: the list no longer has Verify Radio.
- **Confirm.** Run `$S sql "SELECT service FROM subscriptions ORDER BY service" --save delete-confirm`: only the four subscriptions of the seed. `$S feed` no longer lists it.
- **Direct address.** Run `$S goto '/subscriptions/1?delete=1' --then-text "Delete Netflix? You can't undo this."`, then `$S check --css '#delete-question a:focus'`: `Keep` has the focus. Run `$S press Escape`. It ends `at: /`. Run `$S check --role link --name Netflix --loose`: nothing was deleted.
- **Rejected name.** The question has the saved name, and the editor keeps what was typed. Run:
  - `$S goto /subscriptions/1`
  - `$S fill --label Service --value "Cloud Storage"`
  - `$S click --css '#save-subscription' --then-text "Cloud Storage is already on your list."`
  - `$S click --role link --name "Delete subscription" --then-text "Delete Netflix? You can't undo this."`
  - `$S check --css '#delete-question a:focus'`: `Keep` has the focus.
  - `$S click --role link --name Keep`, which ends `at: /subscriptions/1`
  - `$S check --label Service --value "Cloud Storage"`
  - `$S goto /`
- **Without JavaScript.** Each step loads a page. Add Verify Radio again and cancel it, because the button must also work while the billing details are locked:
  - `$S javascript off` and `$S goto /subscriptions/add`
  - `$S fill --label Service --value "Verify Radio"`
  - `$S fill --label "Cost in €" --value 9.99`
  - `$S click --css '#save-subscription' --then-text "Verify Radio added"`
  - `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`
  - `$S click --text Cancelled --within '#subscription-editor'`
  - `$S click --css '#save-subscription' --then-text "Verify Radio saved"`

  Then repeat Ask, Keep, Delete and Confirm. Add `-nojs` to the names of the evidence, so the first files stay. Return with `$S javascript on` and `$S goto /`.

## Gotchas

- `--loose` is needed because the link of a subscription also contains its category, schedule, payment method and cost.
