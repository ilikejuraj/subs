# Edit, cancel and reactivate

Choosing a subscription opens it in the editor, which has its own address. Cancelling shows the end date and locks the billing details until the subscription is active again.

## Sub-features

- `edit-open` opens from a subscription without loading a page, or from a direct address.
- `edit-close` closes with Escape, `Close`, browser Back, or a click outside. Below 760 px the editor fills the screen, so there is no outside.
- `edit-save` stores changes, or explains why it cannot.
- `edit-cancel` sets the end date to the end of the paid period.
- `edit-locked` allows only the service name and the icon to change while cancelled.
- `edit-reactivate` clears the end date.
- `edit-ended` lists a subscription under `Ended` once its end date has passed.

## How to get to it (user POV)

- Choose a subscription in the list or in the header.
- Open `/subscriptions/<id>`.

## Driving it with control-subs

Preconditions:

- Logged in, and `Verify Radio` exists as created by the [add recipe](./add-subscription.md).

- **Open and close.** Run `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`. It ends `at: /subscriptions/<id>`. Close it in four ways. Each one ends `at: /`, and `forward` opens it again:
  - `$S press Escape`, `$S check --css '#subscription-editor[open]' --absent`, `$S forward`, `$S check --css '#subscription-editor[open]'`
  - `$S back`, `$S check --css '#subscription-editor[open]' --absent`, `$S forward`, `$S check --css '#subscription-editor[open]'`
  - `$S click --role link --name Close`, `$S check --css '#subscription-editor[open]' --absent`, `$S forward`, `$S check --css '#subscription-editor[open]'`
  - `$S click --css body`, `$S check --css '#subscription-editor[open]' --absent`. This clicks the middle of the page, which is outside the editor at 1440 px.
- **Direct address.** Run `$S goto /subscriptions/1`, then `$S check --label Service --value Netflix`.
- **Select text too far.** Letting go outside must not close the editor, or the edits are lost. Run `$S drag-out --label Service`, then `$S check --css '#subscription-editor[open]'`. Run `$S press Escape`. It ends `at: /`.
- **Cancelled earlier.** Run `$S goto /subscriptions/4` and `$S proof edit-cancelled`: `End date` is 20 days after launch, the same as in `$S sql "SELECT end_date FROM subscriptions WHERE id = 4"`. Return with `$S goto /`.
- **Unknown address.** Run `$S goto /subscriptions/999 --then-text "That subscription could not be found."`. It ends `at: /`.
- **Rejected edit.** Run `$S goto /subscriptions/1`, `$S fill --label Service --value "Cloud Storage"`, then `$S click --css '#save-subscription' --then-text "Cloud Storage is already on your list."`. It stays `at: /subscriptions/1`. Run `$S check --css '#service:focus'`: the wrong field has the focus. Run `$S reload --then-text "Edit"`, then `$S check --label Service --value Netflix`: the editor shows the saved values, and the browser did not send the form again. Return with `$S goto /`.
- **Cancel with a new cost.** Run:
  - `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`
  - `$S fill --label "Cost in €" --value 11`
  - `$S select --label "Paid with" --value "mBank MasterCard"`
  - `$S click --text Essential --within '#subscription-editor'`
  - `$S click --text Cancelled --within '#subscription-editor' --then-text "The details below are locked."`
  - `$S check --css '#billing-details:has([name=category]):not(:has(:is(input, select):enabled))'`: every billing detail is locked.
  - `$S proof edit-cancel`
  - `$S click --css '#save-subscription' --then-text "Verify Radio saved"`
- **Confirm.** Run `$S sql "SELECT * FROM subscriptions WHERE service = 'Verify Radio'" --save edit-cancel`. `active` is `f`, `cost` is `11.00`, `payment_method` is `mBank MasterCard`, `category` is `Essential`, and `end_date` is two days after the first charge that follows today, the date that the editor showed. Run `$S feed`: Verify Radio has one event, on that date.
- **Locked while cancelled.** Run:
  - `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`
  - `$S check --css '#billing-details:has([name=category]):not(:has(:is(input, select):enabled))'`: every billing detail is locked.
  - `$S click --text Active --within '#subscription-editor'`
  - `$S fill --label "Cost in €" --value 99`
  - `$S click --text Cancelled --within '#subscription-editor'`
  - `$S check --label "Cost in €" --value 11.00`: the saved cost is back.
  - `$S fill --label Service --value "Verify Radio 2"`
  - `$S fill --label Icon --value '{fixtures}/icon.svg'`
  - `$S press Enter --then-text "Verify Radio 2 saved"`: Enter saves, and does not delete.
  - `$S sql "SELECT * FROM subscriptions WHERE service = 'Verify Radio 2'" --save edit-locked`: only the name, `image_url`, `icon` and `icon_color` changed.
- **Reactivate.** Run:
  - `$S click --role link --name "Verify Radio 2" --loose --then-text "Edit"`
  - `$S click --text Active --within '#subscription-editor'`
  - `$S click --css '#save-subscription' --then-text "Verify Radio 2 saved"`
  - `$S sql "SELECT active, end_date, cost FROM subscriptions WHERE service = 'Verify Radio 2'" --save edit-reactivate`: `t`, empty, `11.00`.
- **Ended.** An offset of -40 days puts the end date in the past. Run:
  - `$S click --role link --name "Verify Radio 2" --loose --then-text "Edit"`
  - `$S fill --label "Access offset" --value -40`
  - `$S click --text Cancelled --within '#subscription-editor'`
  - `$S proof edit-ended-date`: `End date` is 40 days before the first charge that follows today.
  - `$S click --css '#save-subscription' --then-text "Verify Radio 2 saved"`
  - `$S check --role heading --name Ended`, `$S rows` and `$S proof edit-ended`: Verify Radio 2 is the only one under `Ended`.
  - `$S sql "SELECT active, end_date FROM subscriptions WHERE service = 'Verify Radio 2'" --save edit-ended`: `f`, and the date that the editor showed.
  - `$S feed`: Verify Radio 2 has no event.
  - `$S click --role link --name "Verify Radio 2" --loose --then-text "Edit"`
  - `$S click --text Active --within '#subscription-editor'`
  - `$S fill --label "Access offset" --value 2`
  - `$S click --css '#save-subscription' --then-text "Verify Radio 2 saved"`
- **Without JavaScript.** The details lock only after saving, and reactivating keeps the saved details. Run:
  - `$S javascript off` and `$S goto /`
  - `$S click --role link --name "Verify Radio 2" --loose --then-text "Edit"`
  - `$S fill --label "Cost in €" --value 12`
  - `$S click --text Cancelled --within '#subscription-editor'`
  - `$S click --css '#save-subscription' --then-text "Verify Radio 2 saved"`
  - `$S click --role link --name "Verify Radio 2" --loose --then-text "The details below are locked."`
  - `$S check --css '#billing-details:has([name=category]):not(:has(:is(input, select):enabled))'`: every billing detail is locked.
  - `$S fill --label Service --value "Verify Radio"`
  - `$S click --text Active --within '#subscription-editor'`
  - `$S click --css '#save-subscription' --then-text "Verify Radio saved"`
  - `$S sql "SELECT active, end_date, cost, category, payment_method FROM subscriptions WHERE service = 'Verify Radio'" --save edit-nojs`: `t`, empty, `12.00`, `Essential`, `mBank MasterCard`.
  - `$S javascript on` and `$S goto /`

## Gotchas

- Changes made to the billing details just before choosing Cancelled are saved, even though the fields then look disabled. This is intended.
- Netflix is ID 1 and Print Magazine is ID 4 only in a fresh seeded instance.
- Without JavaScript, Escape and a click outside do nothing. `Close` and Back work.
