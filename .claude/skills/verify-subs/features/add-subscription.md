# Add a subscription

The editor creates a subscription, shows its letters and next charges while you type, reports invalid fields in place, and refuses a duplicate service name.

## Sub-features

- `add-open` opens an empty editor.
- `add-validate` reports field errors and keeps the editor open.
- `add-duplicate` refuses an existing service name.
- `add-preview` shows the letters and the next charges while typing.
- `add-save` stores the subscription, shows it in the list and confirms it with a notification.

## How to get to it (user POV)

- Choose `Add` at the top, or open `/subscriptions/add`.

## Driving it with control-subs

Preconditions:

- Logged in. No service is named `Verify Radio`.

- **Open.** Run `$S click --role link --name Add --then-text "New subscription"`. It ends `at: /subscriptions/add`.
- **Validate.** Submit it blank. Run `$S click --css '#save-subscription' --then-text "Enter a name."` and `$S check --text "Enter an amount, like 9.99."`.
- **Duplicate.** Run `$S fill --label Service --value Netflix`, `$S fill --label "Cost in €" --value 5`, then `$S click --css '#save-subscription' --then-text "Netflix is already on your list."`.
- **Fill in.** Run:
  - `$S fill --label Service --value "Verify Radio"`
  - `$S fill --label "First charge" --value 2026-01-31`
  - `$S click --text Professional --within '#subscription-editor'`
  - `$S fill --label "Access offset" --value 2`
  - `$S fill --label "Cost in €" --value 9,99`
- **Preview.** Run `$S check --css '#subscription-editor .icon:text("VR")'` and `$S proof add-preview`. `Next charges` lists the next three month ends. Run `$S fill --label "Repeats every" --value ""`, then `$S check --css '[data-next-charges]:empty'`: the dates are gone. Run `$S fill --label "Repeats every" --value 1`: they return.
- **Save.** Run `$S click --css '#save-subscription' --then-text "Verify Radio added"`. It ends `at: /`.
- **Confirm.** Run `$S rows`: Verify Radio is listed on a month end at 9.99€, and its access renews two days later. Run `$S sql "SELECT * FROM subscriptions WHERE service = 'Verify Radio'" --save add-save`.
- **Notification.** It is a live region that stays in the page. Run `$S check --css '#notifications[role=status] .toast' --absent` more than 3 seconds after saving.
- **Proof.** Run `$S proof add-save`.
- **Without JavaScript.** Verify Radio still exists, and saving it again would report a duplicate. Delete it first:
  - `$S goto /`
  - `$S click --role link --name "Verify Radio" --loose --then-text "Edit"`
  - `$S click --role link --name "Delete subscription" --then-text "Delete Verify Radio? You can't undo this."`
  - `$S click --role button --name Delete --then-text "Verify Radio deleted"`

  Run `$S javascript off` and `$S goto /subscriptions/add`, then repeat Validate, Duplicate, Fill in, Save and Confirm. In Confirm, use `--save add-save-nojs`. The notification stays until the next page: more than 3 seconds after saving, run `$S check --css '#notifications[role=status] .toast'`. Then run `$S goto /` and the same check with `--absent`. Return with `$S javascript on` and `$S goto /`.
- **Restore.** The [edit](./edit-subscription.md) and [delete](./delete-subscription.md) recipes use Verify Radio, and the delete recipe removes it. If you do not run them, delete it with the commands above.

## Gotchas

- A rejected form prints a console error for `422`. That is expected.
- `fill` on a date takes `YYYY-MM-DD`, whatever format the browser shows.
- The category and status buttons are radio buttons. Click their text, because the inputs themselves are hidden.
