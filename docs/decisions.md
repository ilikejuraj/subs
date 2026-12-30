# Decisions

Everything is settled as of 30 December 2026.

## Defaults I chose

Say so if you disagree with any of these.

- The page tells search engines not to index it.
- Guests see cancelled subscriptions.
- Shares are whole percents for everyone.
- Sorting by monthly cost and by yearly cost becomes one "Cost" option, because the order is always the same.
- The date field becomes the native date picker.
- The copy button for the calendar link stops working over plain HTTP, except on localhost.
- Each sort word is a link, and the server sorts the list.
- The editor asks the server for the next charges and the end date while you type.
- **Delete subscription** asks inside the editor, as in the prototype, also without JavaScript.
- The owner tries the new design on an iPhone after it is deployed. Problems are fixed before the next pull request starts.
- Simple Icons is the second catalog. This replaces the lookup by service link.
- The server reads the logo color, which adds `resvg-py` and Pillow.
- Text on the header is black where white would be hard to read, such as on YouTube red.

## Settled by you

- The UI is design A2. The header uses the full icon color in light and dark mode.
- Categories have small dots, and the monthly chart is split by category. In the header, the dot has an outline in the color of the text, because the logo can have the color of the category.
- The service link goes away.
- The frontend uses no framework. Flask renders the HTML, with small TypeScript modules and plain CSS.
- Icons come from dashboard-icons, and the server stores a copy.
- One module builds the page, and private data is one object that guests never get.
- The calendar feed keeps access dates.
- The navbar has icons for the calendar link and logout, a worded Add button, and no menu.
- The list sorts by billing date. Cancelled subscriptions use the date access ends. The access date is a note.
- The footer says "Made by Juraj". It links to your website and to the GitHub repository, and both open in a new tab.
- Essential is indigo `#273be2`, Entertainment is yellow `#ffd43a`, and Professional is raspberry `#df2b4b`.
- The header and the editor use the average of the logo's main color family.
- The category buttons in the editor have no dots.
- The highlight of the status and the category slides to the new choice.
- A cancelled subscription is gray in the list, but its category keeps its full color.
- Every date in the list has the same weight.
- A name with a plan, such as Apple Music Student, gets the icon of its service.
- The app's own texts name no service as an example.
- Notifications are solid, in the color of the service, and fade in and out.
- Every control follows the Fill rule. Pointing tints, pressing deepens the tint, and selected is filled.
- Active is green and Cancelled is raspberry, without check marks. Delete uses the same raspberry.
- There is no fallback color. A service without an icon is black in light mode and near-white in dark mode, like a black logo.
- One pull request at a time. Each one is reviewed by the agent in charge or a review agent, and by CodeRabbit, before the next one starts.
- The agent in charge merges by itself when every condition in [handoff.md](handoff.md) is met. Only PR 7 needs the owner, because it deletes data.
- Agents commit often. When something breaks, they go back to the last good commit and do not patch on top.
- Subs stays single-user, and the backend stays Flask.
- The passphrase stays the only login, and it moves into the navbar.
- Guests see everything except amounts and payment methods. Chart proportions and cost order may stay visible, even though they hint at prices.
- Guest access protects against people on other machines. What stays in the owner's own browser after a logout does not hold up a release. [guest-access.md](specs/guest-access.md) lists it.
- The frontend becomes TypeScript. Code that the new UI replaces is not converted.
- Tailwind and daisyUI go.
- iPhone comes first, then iPad, then MacBook.
- Subs has no logo or branding. Service icons are welcome. The icon in the browser is a white S on a black tile, like the letters in the list.
- The icon field overrides the found icon. Without either, the page shows letters.
