# Service icons

Status: built. The numbers about 60 icons are from the spike.

## Behavior

The first match wins:

1. The icon field, when you fill it. It takes an image link, or a website such as `voyo.sk`.
2. An icon in dashboard-icons with the service's name.
3. An icon in Simple Icons with the service's name.
4. The same two sources again without the last word of the name, until one word is left.
5. One or two letters from the name.

A website in the icon field loads that site's own icon through Google's favicon address. An address without a path, such as `https://voyo.sk/`, is a website too, because people copy it from the browser. An address with a path is an image link.

The last words of a name are often a plan. Apple Music Student finds Apple Music, and ChatGPT Go finds ChatGPT. A shorter name can also match a different product of the same brand. The editor shows the icon before you save, so you can enter a website instead.

A filled icon field never falls back to the name. If its icon does not load, the page shows letters, so you notice.

The server does the lookup when you save and stores a copy of the image. Visitors load icons only from Subs. If a source disappears, saved icons keep working.

## Why these sources

The service link is gone, so the lookup has only the name to work with. The name finds 49 of the 60 test services. dashboard-icons finds 40 of them, and Simple Icons adds HBO Max, Claude, Cursor, JetBrains, DigitalOcean, Audible, O2, Revolut, and Raycast. Neither needs a credit on the page.

The other 11 need a website in the icon field, and all 11 then get an icon. They are Kindle Unlimited, The New York Times, SkyShowtime, Voyo, SME, Denník N, Bolt Plus, Wolt+, Alza Plus+, Rohlík, and MultiSport.

| Source | Services found, of 60 | License | Notes |
| --- | --- | --- | --- |
| Simple Icons | 39 | CC0 | One color. Has no Disney+, Microsoft, Adobe, Amazon, ChatGPT, Xbox, or Nintendo |
| dashboard-icons | 42, or 40 by guessing the file name | Apache-2.0 | Full color, 3,960 SVG files |
| selfh.st/icons | 45, or 44 by guessing the file name | CC BY 4.0 | Full color, 7,811 SVG files. Needs a visible credit |
| svgl | 33 | MIT | |
| Iconify logos | 27 | CC0 | |
| LobeHub | 15 | MIT | AI companies |
| DuckDuckGo favicons | 54, only 10 at 64 px or more | None published | Too small |
| Google favicons | 60, of which 48 at 64 px or more | None published | Unofficial address. Works for every Slovak service in the list |
| The site's own `apple-touch-icon` | 34 | None published | Many sites block automated requests |
| Clearbit | 0 | | The address no longer resolves |
| logo.dev, Brandfetch | Not tested | Account needed | |

All six catalogs together miss Voyo, SME, Denník N, Wolt, Alza, Rohlík, and MultiSport. Only the site icon covers them.

Two services end up with a blurry icon, because their site icon is under 64 px: Kindle Unlimited and MultiSport. An image link fixes those.

A license on a catalog does not cover the trademarks in it. Every catalog says so. Showing a logo to identify the service is the normal use.

These counts are from 29 December 2026. The 49 and the 40 are from 30 December, when the lookup started to drop the last words of a name. Adobe Creative Cloud finds Adobe since then. The list of 60 is my guess at services you might have. I did not read your database.

## Guessing the catalog file name

No index file is needed. Make a slug from the name and request it. Then drop the last word and try again, until one word is left.

```python
def slugs(name: str) -> list[str]:
    text = unicodedata.normalize("NFKD", name.lower().replace("+", " plus"))
    text = "".join(char for char in text if not unicodedata.combining(char))
    words = re.findall(r"[a-z0-9]+", text)
    return ["-".join(words[:count]) for count in range(len(words), 0, -1)]
```

Request `https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/<slug>.svg`, then the `webp` folder. For Simple Icons, remove the hyphens and request `https://cdn.simpleicons.org/<slug>`. For a website, request `https://www.google.com/s2/favicons?sz=128&domain=<domain>`. All three return an error for an unknown name.

Ask both catalogs for one slug before you go on to the shorter one. Only Simple Icons has `hbomax`, but dashboard-icons has `hbo`. If dashboard-icons came first for all slugs, HBO Max would get the icon of HBO.

A name of five words has 15 addresses. One request after another took 3.8 to 7.8 seconds for them, so six requests run at the same time. The first icon in the order above wins, not the first that arrives.

## Storage

One nullable `icon` text column holds a data URI. The page puts it straight into `<img src>`, so there is no icon route and no extra request. An SVG inside `<img>` cannot run scripts.

The 60 icons total 111 KB. The median is 1.2 KB and the largest is 17 KB.

Every load of the page sends all icons again, so Subs stores a small copy of a large picture. The shorter side of the copy has 192 px. That is the largest tile, 64 px, on a screen with 3 pixels per point. The shorter side counts, because a picture from the icon field fills its tile. The copy is a lossless WebP. A photo is stored upright, and an animation as its first picture.

These pictures are stored as they are:

- Every SVG.
- A picture whose shorter side has 192 px or less, however long the other side is.
- A picture whose copy would not be smaller, or cannot be made. A WebP has at most 16,383 px on a side, and Pillow cannot turn a photo with damaged EXIF data.
- A picture whose colors would change in the copy. This is one with CMYK colors, 16-bit gray, or a color profile that is not RGB. An RGB profile, such as Display P3, goes into the copy.

The existing `image_url` column holds the icon field. Its validation must also accept a website.

## Logo color

The header and the editor take their color from the logo. The server reads it when it stores the icon, and saves it in a second nullable column, `icon_color`.

![The colors read from 60 logos](../prototypes/a2-agenda/logo-colors.webp)

The color comes from the original picture, not from the small copy.

The rule has four steps:

1. Draw the icon at 256 px and count its colors. Ignore pixels with an alpha of 250 or less. Ignore near-white pixels, where red, green, and blue are all 240 or more.
2. If less than 12% of the logo has a tint, use its most common color. This gives black for GitHub Copilot and `#1a1d29` for Disney+.
3. Otherwise find the main family of similar colors. Count each pixel by how vivid it is, so a small vivid shape can beat a large dull one.
4. Average that family by area. If one shade fills at least 90% of the family, use that exact shade.

It ran on 60 logos at about 10 ms each. 40 of them have one shade or are black, and keep their exact color. 17 change visibly compared with the most vivid shade, such as iCloud+, Wolt, and Netflix.

Do not average the whole logo. The red, blue, green, and yellow of Google would turn brown.

Do not choose the family by area alone. Canva would turn from purple to cyan, and Mullvad VPN from yellow to navy.

A logo comes out black when step 1 ignores all its pixels.

This uses two Python packages. `resvg-py` draws SVG files, has an MIT license, and is 1.5 MB. Pillow reads PNG, WebP, and ICO files. The browser could do the same work without them, but then `refresh-icons` could not fill in the colors of your existing subscriptions.

The code is in `services/icons.py`.

## Colors around the logo color

Python turns `icon_color` into four CSS variables, and the page puts them on the header, the editor, and the notification.

- `--day` is the color itself, unchanged.
- `--day-ink` is white if white has at least 4.5:1 contrast on it, else black.
- `--day-soft` is the ink mixed toward the color in steps of 2%, up to 48%, while the contrast stays at least 4.6:1. If the ink itself has less than 4.6:1, `--day-soft` is the ink.
- `--day-line` is the color mixed 28% toward the ink.

Without a color, the stylesheet's defaults apply. They are black in light mode and `#f2f2f2` in dark mode.

A very dark logo is one whose red, green, and blue values are all below 48. It keeps its own color in light mode, such as `#1a1d29` for Disney+, and gets the `#f2f2f2` defaults in dark mode. Variables in a `style` attribute win over the stylesheet, so send the colors under other names, such as `--logo`, and mark very dark logos with an attribute. The stylesheet then sets `--day` from them for each mode. The function `paint` in [the prototype](../prototypes/a2-agenda/index.html) shows the same rule.

## Rules for the lookup

- A failed lookup never blocks a save. The icon stays empty and the page shows letters.
- A failed `refresh-icons` keeps the icon that is already stored.
- Skip the lookup when the name and the icon field did not change.
- Stop after 3 seconds in total. A match by name took 0.3 seconds at the median, and no match took 0.5 seconds. The slowest of 300 lookups took 2.2 seconds.
- Accept only image content types, and at most 200 KB.
- Request only `http` and `https` addresses. Only the owner can start a lookup, so private addresses are not blocked. This is a choice, not an oversight. A save needs a CSRF token and the [preview](#editor-preview) needs a header, because another website can send the owner's browser to an address of Subs.
- Send only the service name or the website.
- Render every icon on a light tile in both themes. GitHub, Apple, Notion, and Vercel are black on transparent and disappear on a dark background.

## Editor preview

The editor asks `GET /subscriptions/preview`, which [frontend.md](frontend.md#the-editor-preview) describes. The server looks an icon up only when the request has the header `Look-Up-Icon`. A link, a form or an image on another website cannot send a header, and a script there needs a CORS permission that Subs never gives. Python stays the only place that knows the letter rule and the color rule.

## Existing subscriptions

`flask --app app refresh-icons` runs the lookup for every row. The **Refresh icons** workflow runs it on production, and only by hand. A migration must not make network requests.
