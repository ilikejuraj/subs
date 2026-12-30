# Simplifications

Status: done in PR 1 to 4 and PR 7 of [plan.md](plan.md). "Today" is commit `4adaacd`, before the overhaul.

Everything here keeps the app's behavior the same unless the row says otherwise.

## Do first, before the new UI

| # | Change | Evidence | Risk |
| --- | --- | --- | --- |
| 1 | Delete `get_active_subscriptions` and `get_cancelled_subscriptions` | Defined in `repositories/subscription.py`, used nowhere in `src`, `assets`, or `tests` | None |
| 2 | Delete the `submit` fields in both subscription forms | Only `LoginForm.submit` is rendered | None |
| 3 | Replace `ActionForm` with `csrf_token()` in the template, and delete `forms/action.py` | The class is empty. `CSRFProtect` already checks every post | Low. Test a post without a token |
| 4 | Handle `SubscriptionNotFoundError` once with an error handler | The same message and redirect appear four times in `blueprints/subscriptions.py` | Low. `test_missing_record_redirects_with_error` covers it |
| 5 | Give `format_eur` one path that converts to `Fraction` | Both paths gave the same text for 200,000 random decimals | Low |
| 6 | Pass the date in from the route, and remove the `as_of=None` defaults | `local_today(current_app.config["TIMEZONE"])` is repeated in four places, and services read Flask config | Low. Several tests change how they call |
| 7 | Remove `range_start` from the renewal functions | Production always passes the same value for `range_start` and `as_of` | Medium. Three tests cover the unused combinations and would go |
| 8 | Return only the end date from `get_billing_and_expiration_date` | The one caller discards the billing date | Low. Two tests change |
| 9 | Put start date, period, interval, and offset in one frozen `Schedule` | The same four values pass through six functions | Medium. It touches all date logic, but `test_recurrence.py` covers it well |
| 10 | Move `SubscriptionInput` to the services and use it for create and update | A new field must be added in about six places today | Medium. Check that `ty` accepts `Unpack` first |
| 11 | Compute monthly cost from yearly cost in one place | Five dataclasses store both, and monthly is always yearly divided by 12 | Low |
| 12 | Clean `package.json` | `main` names an `index.js` that does not exist, and `preview` has nothing useful to serve | None |
| 13 | Remove `RATELIMIT_STORAGE_URI` from `test_factory.py`, and rename the test | It is left over from the rate limiter that commit `f361108` removed | None |

Do 9 in its own pull request. The others fit in one or two.

## The service link

You do not use it, so it goes. It appears in the form, the editor values, `create_subscription`, `update_subscription`, the calendar event, two places in the dashboard template, and the tests. This is a behavior change. PR 7 drops the database column, after the icon command has used the old links.

## Comes free with the new UI

| What goes away | Size today | Why |
| --- | --- | --- |
| Subscriptions rendered twice, as a table and as cards | About 110 template lines, plus code that keeps both in order | One list that CSS lays out for each width |
| `chart.js`, `chart.mjs`, `theme.mjs`, and the chart JSON | 137 lines of JavaScript and most of the 59.3 kB bundle | Shares become a CSS width |
| Subscription JSON, `editor_values`, and the browser code that fills the form | About 90 lines of Python and 194 of JavaScript | The server renders the editor |
| Seven separate locked fields in the template | Seven flags | One `<fieldset disabled>` |
| Tailwind, daisyUI, glass panels, and blurred shapes | 253 CSS lines and two packages | Plain CSS |
| Separate monthly and yearly sorting | Two sort options | Behavior change. The two orders are always identical, so one "Cost" option replaces them |
| The `execCommand` copy fallback | About 15 lines | Behavior change. Copying would stop working over plain HTTP, except on localhost. Production uses HTTPS |

The rule about cancelled subscriptions still has to exist in two places. The service enforces it, and the form shows it.

## Looked at and kept

- **The duplicate-name check before saving.** The database constraint is case-sensitive and the check is not, so they are not the same rule.
- **`str, Enum` classes.** `StrEnum` is shorter, but it changes what `str()` returns. The gain is three lines.
- **Exact `Fraction` costs.** They look heavy but they stop rounding errors in totals.
- **Separate repository and service layers.** The test suite replaces the repository, so merging them would cost more than it saves.
- **The config checks in `create_app`.** They are long but they fail early with a clear message.
