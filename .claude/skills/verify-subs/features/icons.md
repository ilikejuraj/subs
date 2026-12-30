# Icons

Subs finds the icon of a service, stores a copy, and colors the header, the editor and the notification from the logo.

## Sub-features

- `icons-name` finds an icon for the name of a service.
- `icons-plan` finds an icon for a name that contains a plan.
- `icons-website` uses the icon of a website from the icon field.
- `icons-link` uses an image link from the icon field.
- `icons-large` stores a small copy of a large picture.
- `icons-failed` saves the subscription with letters when no icon loads.
- `icons-colors` colors the header, the editor and the notification, in light and dark mode.
- `icons-refresh` looks up the icons of all saved subscriptions.

## How to get to it (user POV)

- Type a name or fill in the icon field in the editor, then save.
- `refresh-icons` is a command for the owner, not a part of the page.

## Driving it with control-subs

Preconditions:

- Logged in, with exactly the four subscriptions of the seed. The delete recipe leaves them.

- **Refresh.** Needs the network. No subscription has an icon yet. Run `$S refresh-icons`. It prints one line for each subscription, in order of name:
  - `Cloud Storage: nothing found, shows letters`
  - `Course Platform: nothing found, shows letters`
  - `Netflix: icon found`
  - `Print Magazine: nothing found, shows letters`

  Run `$S sql "SELECT service, image_url, left(icon, 26) AS icon, icon_color FROM subscriptions ORDER BY service" --save icons-refresh`: Netflix has an SVG and a color, and no `image_url`. The others have nothing. Run `$S goto /`, `$S check --css 'a.row:has-text("Netflix") .icon img'` and `$S proof icons-refresh`.
- **Only the app looks up.** Another website can open an address, but it cannot send the header `Look-Up-Icon`. Run `$S goto '/subscriptions/preview?service=Spotify&look_up_icon=1'`, then `$S check --text '"icon":null' --loose`.
- **Name with a plan.** Needs the network. No catalog has this name, so the icon is the one of Apple Music. Nothing is saved. Run:
  - `$S goto /subscriptions/add`
  - `$S fill --label Service --value "Apple Music Student"`
  - `$S check --text "Icon found for Apple Music Student."`
  - `$S check --css '#subscription-editor form[style*="--logo: #fb4359"] .icon img'`
- **By name.** Needs the network. Run:
  - `$S goto /subscriptions/add`
  - `$S check --text "Type a name to look for an icon."`
  - `$S fill --label Service --value Spotify`
  - `$S check --text "Icon found for Spotify."`
  - `$S check --css '#subscription-editor form[data-logo=bright][style*="--logo: #1ed760"] .icon:not(.full) img[src^="data:image/svg+xml;base64,"]'`
  - `$S fill --label "Cost in €" --value 12.99`
  - `$S click --css '#save-subscription' --then-text "Spotify added"`
  - `$S sql "SELECT service, image_url, left(icon, 26) AS icon, icon_color FROM subscriptions WHERE service = 'Spotify'" --save icons-name`: no `image_url`, an SVG and `#1ed760`.
- **By website.** Needs the network. Run:
  - `$S click --role link --name Spotify --loose --then-text "Edit"`
  - `$S fill --label Service --value Voyo`
  - `$S check --text "No icon found for this name, so it shows letters."`
  - `$S fill --label Icon --value voyo.sk`
  - `$S check --text "Using the icon from voyo.sk."`
  - `$S fill --label Icon --value nonsense` and `$S check --css '[data-icon-note]:text-is("Enter an image link or a website.")'`: the note of the last value is gone.
  - `$S fill --label Icon --value https://voyo.sk/`
  - `$S check --text "Using the icon from voyo.sk."`: an address without a path is a website too.
  - `$S proof icons-website`: the icon fills its tile, and the top of the editor is blue.
  - `$S click --css '#save-subscription' --then-text "Voyo saved"`
  - `$S sql "SELECT service, image_url, left(icon, 22) AS icon, icon_color FROM subscriptions WHERE service = 'Voyo'" --save icons-website`: `https://voyo.sk/`, a PNG and `#5178f7`.
- **Large picture.** The [large icon](../fixtures/large-icon.png) has 1024 px. Run:
  - `$S click --role link --name Voyo --loose --then-text "Edit"`
  - `$S fill --label Icon --value '{fixtures}/large-icon.png'`
  - `$S check --text "Using your image link."`
  - `$S check --css '#subscription-editor form[style*="--logo: #df2b4b"] .icon.full img[src^="data:image/webp;base64,"]'`
  - `$S proof icons-large`: a sharp red circle, about 46 of the 64 px of the tile wide.
  - `$S click --css '#save-subscription' --then-text "Voyo saved"`
  - `$S sql "SELECT service, left(icon, 23) AS icon, length(icon) BETWEEN 3000 AND 5000 AS is_small, icon_color FROM subscriptions WHERE service = 'Voyo'" --save icons-large`: a WebP, `t` and `#df2b4b`. A copy of 128 px or of 256 px gives `f`.
- **Failed lookup.** The new icon field has no icon, so the old one must go. Run:
  - `$S click --role link --name Voyo --loose --then-text "Edit"`
  - `$S fill --label Icon --value '{fixtures}/missing.svg'`
  - `$S check --text "That icon did not load, so letters are used."`
  - `$S check --css '#subscription-editor form[data-logo]' --absent`
  - `$S click --css '#save-subscription' --then-text "Voyo saved"`
  - `$S sql "SELECT service, icon, icon_color FROM subscriptions WHERE service = 'Voyo'" --save icons-failed`: no icon and no color.
  - `$S check --css 'a.row:has-text("Voyo") .icon:text-is("V")'`
- **Header color.** Netflix is charged every day here, so it is always the next charge. The icon also survives a rejected save. Run:
  - `$S goto /subscriptions/1`
  - `$S fill --label Icon --value '{fixtures}/icon.svg'`
  - `$S check --text "Using your image link."`
  - `$S fill --label "Cost in €" --value ''`
  - `$S click --css '#save-subscription' --then-text "Enter an amount, like 9.99."`
  - `$S check --css '#subscription-editor form[style*="--logo: #df2b4b"] .icon img'`
  - `$S fill --label "Cost in €" --value 12.90`
  - `$S fill --label "Repeats every" --value 1`
  - `$S select --css '[name=billing_period]' --value day`
  - `$S click --css '#save-subscription' --then-text "Netflix saved"`
  - `$S check --css 'header.today[data-logo=bright][style*="--logo: #df2b4b"]'`
  - `$S proof icons-light`: the header is red.
  - `$S theme dark` and `$S proof icons-dark`: the header is the same red.
- **Very dark logo.** Still in dark mode, run:
  - `$S goto /subscriptions/1`
  - `$S fill --label Icon --value '{fixtures}/dark-icon.svg'`
  - `$S check --css '#subscription-editor form[data-logo=dark][style*="--logo: #1a1d29"]'`
  - `$S click --css '#save-subscription' --then-text "Netflix saved"`
  - `$S proof icons-very-dark-dark`: the header is near-white.
  - `$S theme light` and `$S proof icons-very-dark-light`: the header is dark blue.
- **Notification.** It has the color and the icon of the service. After a deletion the icon is gone, and it shows letters. Run:
  - `$S goto /subscriptions/1`
  - `$S click --css '#save-subscription' --then-text "Netflix saved"`
  - `$S check --css '.toast[data-logo=dark] .icon img'`
  - `$S click --role link --name Voyo --loose --then-text "Edit"`
  - `$S fill --label Icon --value '{fixtures}/icon.svg'`
  - `$S check --text "Using your image link."`
  - `$S click --css '#save-subscription' --then-text "Voyo saved"`
  - `$S click --role link --name Voyo --loose --then-text "Edit"`
  - `$S click --role link --name "Delete subscription" --then-text "Delete Voyo? You can't undo this."`
  - `$S click --role button --name Delete --then-text "Voyo deleted"`
  - `$S check --css '.toast[data-logo=bright] .icon:text-is("V")'`
- **Restore.** Needs the network. An empty icon field brings back the icon by name. Run:
  - `$S goto /subscriptions/1`
  - `$S fill --label Icon --value ''`
  - `$S check --text "Icon found for Netflix."`
  - `$S select --css '[name=billing_period]' --value month`
  - `$S click --css '#save-subscription' --then-text "Netflix saved"`
  - `$S sql "SELECT image_url, left(icon, 26) AS icon, billing_period FROM subscriptions WHERE service = 'Netflix'" --save icons-restore`: no `image_url`, an SVG and `month`.

## Gotchas

- Colors of real logos change when a catalog or a website changes its picture. Compare them with the picture before you report a failure.
- `$S rows` prints the letters of a subscription, and nothing for an image.
- The recipe does not cover a `refresh-icons` that keeps a stored icon, because no source here fails on demand. `tests/test_icons.py` covers it.
