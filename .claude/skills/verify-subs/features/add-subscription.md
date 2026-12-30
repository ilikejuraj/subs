# Add a subscription

The editor creates a subscription, shows its letters and next charges while you type, reports invalid fields in place, and refuses a duplicate service name.

## Sub-features

- `add-open` opens an empty editor.
- `add-validate` reports field errors and keeps the editor open.
- `add-duplicate` refuses an existing service name.
- `add-preview` shows the letters and the next charges while typing.
- `add-icon` shows an image link as the icon, or says why it cannot. [Icons](./icons.md) has the other sources.
- `add-save` stores the subscription, shows it in the list and confirms it with a notification.

## How to get to it (user POV)

- Choose `Add` at the top, or open `/subscriptions/add`.

## Driving it with control-subs

Preconditions:

- Logged in. No service is named `Verify Radio`.

- **Open.** Run `$S click --role link --name Add --then-text "New subscription"`. It ends `at: /subscriptions/add`. Run `$S check --css '#subscription-editor [name=service]:focus'`: you can type at once.
- **Validate.** Submit it blank. Run `$S click --css '#save-subscription' --then-text "Enter a name."` and `$S check --text "Enter an amount, like 9.99."`.
- **Duplicate.** Run `$S fill --label Service --value netflix`, `$S fill --label "Cost in €" --value 5`, then `$S click --css '#save-subscription' --then-text "netflix is already on your list."`. Capital letters make no difference.
- **Fill in.** Run:
  - `$S fill --label Service --value "Verify Radio"`
  - `$S fill --label "First charge" --value 2026-01-31`
  - `$S click --text Professional --within '#subscription-editor'`
  - `$S fill --label "Access offset" --value 2`
  - `$S fill --label "Cost in €" --value 9,99`
  - `$S select --label "Paid with" --value "mBank VISA"`
- **Preview.** Run `$S check --css '#subscription-editor .icon:text("VR")'` and `$S proof add-preview`. `Next charges` lists the next three month ends, and today counts. The dates follow the period: run `$S select --css '[name=billing_period]' --value year`, `$S check --css '[data-next-charges]:text("31 Jan 20")'` and `$S select --css '[name=billing_period]' --value month`. The dates show the year when three charges span more than a year. Run `$S fill --label "Repeats every" --value ""`, then `$S check --css '[data-next-charges]:empty'`: the dates are gone. Run `$S fill --label "Repeats every" --value 1`, then `$S check --css '[data-next-charges]:not(:empty)'`: they are back.
- **Icon.** Vite serves the [test icon](../fixtures/icon.svg), and `fill` puts its address in place of `{fixtures}`. Run:
  - `$S check --text "No icon found for this name, so it shows letters."`
  - `$S fill --label Icon --value '{fixtures}/missing.svg'`
  - `$S check --text "That icon did not load, so letters are used."`
  - `$S fill --label Icon --value nonsense`
  - `$S check --css '[data-icon-note]:text-is("Enter an image link or a website.")'`
  - `$S click --css '#save-subscription'`
  - `$S check --css '#image_url-error:text-is("Enter an image link or a website.")'` and `$S check --css '#image_url:focus'`: the error is in view.
  - `$S fill --label Icon --value '{fixtures}/icon.svg'`
  - `$S check --text "Using your image link."`
  - `$S check --css '#subscription-editor .icon img'`
  - `$S proof add-icon`: the tile and the top of the editor are red.
- **iPhone.** Run `$S resize 402 874`, `$S proof add-iphone` and `$S resize 1440 1100`. The editor fills the screen, `Save` is visible and nothing is cut off.
- **Save.** Run `$S click --css '#save-subscription' --then-text "Verify Radio added"`. It ends `at: /`.
- **Notification.** Directly after Save, run `$S check --css '.toast .icon img'` and `$S proof add-notification`: it is at the bottom, and as red as its icon. It disappears by itself, and its live region stays in the page. Run `$S check --css '#notifications[role=status] .toast' --absent`, then `$S check --css 'body:has(> #notifications[role=status]):not(:has(.toast))'`.
- **Confirm.** Run `$S goto '/?sort=name'` and `$S rows`: under `Active`, Verify Radio has a month end as its date and costs 9.99€, and its access renews two days later. Return with `$S goto /`. Run `$S sql "SELECT * FROM subscriptions WHERE service = 'Verify Radio'" --save add-save`: `Professional`, `9.99`, `mBank VISA`, active without an end date, every `1` `month` with offset `2`, the address of the test icon, an SVG and `#df2b4b`.
- **Proof.** Run `$S check --css 'a.row:has-text("Verify Radio") .icon img'`: its row shows the icon. Run `$S proof add-save`.
- **Without JavaScript.** Verify Radio still exists, and saving it again would report a duplicate. Delete it first:
  - `$S goto /`
  - `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`
  - `$S click --role link --name "Delete subscription" --then-text "Delete Verify Radio? You can't undo this."`
  - `$S click --role button --name Delete --then-text "Verify Radio deleted"`

  Run `$S javascript off` and `$S goto /subscriptions/add`, then repeat Validate, Duplicate, Fill in and Save. The notification stays until the next page: more than 3 seconds later, run `$S check --css '#notifications[role=status] .toast'` and `$S proof add-notification-nojs`: it is black, with `VR`. Then run `$S goto '/?sort=name'` and `$S check --css '#notifications[role=status] .toast' --absent`. Run `$S rows`: Verify Radio has the same date, cost and access note as in Confirm. Run `$S sql "SELECT * FROM subscriptions WHERE service = 'Verify Radio'" --save add-save-nojs`: the same values, without an icon address, an icon and a color. Return with `$S javascript on` and `$S goto /`.
- **Restore.** The [edit](./edit-subscription.md) and [delete](./delete-subscription.md) recipes use Verify Radio, and the delete recipe removes it. If you do not run them, delete it with the commands above.

## Gotchas

- A rejected form prints a console error for `422`. This is expected.
- `fill` on a date takes `YYYY-MM-DD`, whatever format the browser shows.
- The category buttons are radio buttons. Click their text, because the inputs themselves are hidden. The status buttons in the editor of a saved subscription work the same way.
