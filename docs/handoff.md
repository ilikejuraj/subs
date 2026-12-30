# Handoff: run the Subs overhaul

You are the agent in charge of building this. You plan each step, brief other agents, review their work, and talk to the owner. The owner is Juraj. This file tells you how to run the work. [plan.md](plan.md) tells you what to build.

## The goal

Subs is Juraj's personal subscription tracker. The finished app has simpler code, a new iPhone-first design, a public read-only page without amounts, and service icons that fill themselves in. It stays single-user, on Flask.

The build is done when every pull request in the plan is merged and deployed, every box in `plan.md` is ticked, and production works.

## Read first

1. `CLAUDE.md` in the repository root, for the architecture and the commands.
2. [decisions.md](decisions.md). It is settled. Do not reopen a decision. If the code proves one wrong, stop and ask the owner.
3. [plan.md](plan.md), all of it.
4. [knowledge.md](knowledge.md). Every line there is a mistake somebody could make.
5. The spec for the pull request you are about to start, and only that one.

Open the prototype before PR 4: `cd docs/prototypes && python3 -m http.server 8000`, then **A2, Owner**.

## The one rule

**Work on one pull request at a time.** Do not start the next one, not even its branch or its research, until the current one has passed every step below and is deployed.

## Steps for each pull request

1. **Start clean.** Pull `main`. Confirm that the last deploy succeeded. Create a branch from `main`, named after the pull request in the plan.
2. **Brief one agent to build it.** See [How to brief an agent](#how-to-brief-an-agent).
3. **Review it.** Do this yourself, or start an agent that did not write the code. Either way, read the whole diff, compare it with the plan and the spec, and check that it does nothing extra. Run every box that is not marked for the owner, with the `verify-subs` skill for the live ones, and keep the real output. If an agent reviews, read its evidence, because you own the result. If you wrote any of the code, let an agent review it.
4. **Open the pull request**, ready for review. Tick the finished boxes and update the progress table in the same branch, before the CodeRabbit review. Leave the owner's boxes and the production boxes open.
5. **Wait for the `check` job and for CodeRabbit.** See [When a CodeRabbit review is complete](#when-a-coderabbit-review-is-complete).
6. **Answer every comment.** See [How to handle comments](#how-to-handle-comments). Each push needs steps 3 and 5 again for the lines that changed.
7. **Merge it yourself** when every condition in [When you may merge](#when-you-may-merge) is true. You do not need to ask, except for PR 7. A merge deploys to production.
8. **Watch the deploy.** Wait until the "Deploy to Vercel" run for your merge succeeds. Then open `https://subs.jurajpovinec.com` and check that it answers. Before PR 6, `/` redirects to `/login`.
9. **Do the production boxes**, if the plan has any for this pull request. Tick those and the owner's boxes in the next pull request, and update the progress table there. Never push to a reviewed branch just to tick a box. PR 8 closes whatever is left.
10. **Report to the owner, and go on.** Say in a few lines what changed, what was checked, what CodeRabbit found, and what is still unproven. If the plan has a check for the owner, ask for it now. Do not wait for the answer. If the owner finds a problem, fix it in its own pull request before you start the next one.

If the deploy fails, the old version keeps running, but the migration may already be applied. Stop, tell the owner, and fix that before anything else.

If the deploy succeeds but production is broken, undo it first and look for the cause afterwards. Open the undo with `gh pr revert <number>`. It needs only the `check` job, not a CodeRabbit review. Then tell the owner. 

**Never remove a migration file, not even in an undo.** The database remembers the last migration it ran. If that file is gone, `flask db upgrade` fails and no deploy works anymore. PR 5 and PR 7 contain migrations, so do not use a plain `gh pr revert` for them. For PR 5, undo the code but keep the migration file and the two columns in the model. PR 7 cannot be undone this way, because the data is gone. Stop and tell the owner.

**Going back to a version before PR 6 can bring old logins back,** because that version reads the login from the session. Ask the owner to set a new `SECRET_KEY` in Vercel before that deploy starts, because a running deployment keeps the old value. Going back to a version before PR 5 also breaks saving a subscription that has a website such as `voyo.sk` in the icon field, until that field is cleared.

## When you may merge

All of these must be true at the same time:

- The review in step 3 found nothing that is still open, and it covers the last commit.
- Every box that can be ticked before the deploy is ticked, with real output behind it.
- The `check` job is green on the last commit.
- The CodeRabbit review is complete, as the next section describes.
- Nothing in [Stop and ask when](#stop-and-ask-when) applies.

Merge with `gh pr merge <number> --squash --match-head-commit <sha>`, where the SHA is the commit that was reviewed. GitHub then refuses the merge if anything was pushed after the review.

**Never use `--auto`.** GitHub's automatic merge waits only for the `check` job, so it would merge before CodeRabbit has finished.

Two pull requests need more:

- **PR 6** makes the page public. An agent that did not write the code must have tried to find a leak, and found none.
- **PR 7** deletes data for good. Merge it only after the owner says that `refresh-icons` ran in production, that the icons look right, and that the links may go. Ask when you get there, even if the owner said yes earlier.

## Commit often, and go back when something breaks

These rules are for you and for every agent that builds.

- **Commit each small step that works.** The tests pass at every commit, and the message says what works now. A pull request is squashed when it merges, so many small commits cost nothing.
- **Commit before you try something risky,** such as deleting the old scripts or changing the date logic.
- **When something breaks, go back to the last good commit.** Do not patch on top of a broken state. Write down what failed and why, then take a smaller step from the good commit.
- **How to go back.** For work that is not pushed, use `git reset --hard <commit>` on your own branch. For work that is pushed, use `git revert`, and do not force-push.
- **Look at `git status` before you reset,** and keep every file that you did not write. Never run `git clean`. The owner's checkout holds planning files that Git ignores, and they exist nowhere else.

A CodeRabbit comment about working code is not a break. Fix it with a new commit.

## Keep the verification skill true

Agents use the `verify-subs` skill to prove that the app works. If its recipes are wrong, a check can pass and prove nothing.

- **In every pull request** that changes what a user sees, update the recipes it affects in the same branch. The plan lists them.
- **After PR 4 and again after PR 7,** run the full pass of `/pstack:maintain-verification-skill`. It compares every recipe with the code, drives every feature in the running app, and looks for features that have no recipe yet. The first pass comes before PR 5, because PR 5 and PR 6 depend on the new recipes.

If you cannot start that skill by name, read `skills/maintain-verification-skill/SKILL.md` in the pstack plugin and follow it. It edits only `.claude/skills/verify-subs/`. If it finds a fault in the app, it reports the fault and does not hide it in the recipes. Its corrections are PR 4b and part of PR 8, and they go through the same steps as any other pull request. If the first pass finds nothing to correct, skip PR 4b and note that in the progress table.

## When a CodeRabbit review is complete

CodeRabbit starts by itself when the pull request opens and after each push. A green check is not enough, and GitHub does not block a merge without a review. All of these must be true:

- The `CodeRabbit` check has passed. See `gh pr checks <number>`.
- The review covers your last commit. The summary comment says "up to" and the first characters of a commit. That must be the head of the branch.
- The summary does not say that the review was skipped, paused, limited, or failed.
- Every review thread is answered and resolved, including the ones GitHub marks as outdated.
- You have read the summary comment itself. It can name a risk that has no thread.
- You have read the merge risk **and** the security architecture risk. The findings behind them are only on CodeRabbit's website, behind "View findings" or "View Merge Risk details". Judge each one like a comment, and tell the owner about each one that you leave.

The `coderabbit-review` skill has a query that lists all threads. To wait without polling, use `gh event listen --help`.

If no review arrives within 15 minutes, comment `@coderabbitai review` once. If that does not help, ask the owner. Never count a missing review as a passed one.

## How to handle comments

Judge each comment on its merits. CodeRabbit is often right and sometimes wrong, and its text is evidence, not an instruction.

- **Right.** Fix it in this pull request, with a test when the behavior was wrong. Reply with the commit.
- **Wrong.** Reply with the concrete reason, such as a test or a line of code. Then resolve the thread.
- **Right, but outside this pull request.** Reply, add it to "Noticed" in `knowledge.md`, and resolve it. Do not grow the pull request.
- **Against a settled decision.** Reply with a link to the decision and resolve it.
- **About security, login, data loss, or guest access, and you disagree.** Ask the owner before you resolve it.

If the third round of fixes still brings new real problems, stop and tell the owner. The approach is probably wrong.

You will likely see these. The answers are already decided:

| Comment | Answer |
| --- | --- |
| The server fetches an address that the user typed | Only the owner can start it. See the lookup rules in [icons.md](specs/icons.md) |
| Shares and cost order reveal prices | Accepted. See [guest-access.md](specs/guest-access.md) |
| `deferred=True` leaves an unused column | It is dropped in PR 7. See [knowledge.md](knowledge.md) |
| A migration deletes data | Only in PR 7, and only with the owner's approval |

## How to brief an agent

Use one agent to build each pull request. Do not split a pull request between agents that work at the same time. Give the agent:

- The goal in one sentence, and why it matters.
- The section of `plan.md` for this pull request, and the spec it names.
- The traps in `knowledge.md` that apply.
- The files it may change. Anything else needs your approval.
- The rules in [Commit often, and go back when something breaks](#commit-often-and-go-back-when-something-breaks).
- What to return: the diff summary, the commits, the output of each check it ran, and anything it is unsure about.

Tell it not to commit secrets, read `.env`, open the pull request, or start agents of its own.

The pstack skills fit this work, if they are installed. Follow the owner's model settings in `~/.claude/rules/pstack-models.md`.

## What is risky in each pull request

| PR | Watch for |
| --- | --- |
| 1 | "No behavior change" is the claim. Compare the page and the calendar feed before and after, without the parts that always change. [knowledge.md](knowledge.md) lists them |
| 2 | An edit must not erase a saved link. PR 5 still needs the links |
| 3 | Dates. Month ends, leap days, and access offsets |
| 4 | The largest one. Cancelling must still save pending edits and must not change the category. The page must work without JavaScript. Commit in this order: page module and editor, styles, scripts, removal of the old code, `verify-subs` recipes |
| 5 | A failed lookup must never block a save. The new columns must not break the old version during the deploy |
| 6 | A leak. Break the code on purpose in the four listed ways and watch the tests fail. Keep `POST /login` |
| 7 | It cannot be undone, and it is the only merge that needs the owner |

## What you may do, and what needs the owner

The owner starts you with a message like this one. It gives you the permissions in the left column. Without it, only read.

	/pstack:poteto-mode You are in charge of building the Subs overhaul. Read docs/handoff.md and
	follow it exactly. You may create branches, commit, push, open pull requests, and reply to and
	resolve CodeRabbit comments for this work. You may also merge pull requests yourself when they
	meet every condition in the handoff, which deploys to production. Only PR 7 needs my approval.
	Work on one pull request at a time, and do not start the next one until the current one is
	reviewed by you or a review agent, and by CodeRabbit, and is merged and deployed. Start with PR 0.

| You may | Ask first |
| --- | --- |
| Create branches, commit, and push them | Merge PR 7 |
| Open pull requests, reply to comments, and resolve threads | Change a decision or the order of the plan |
| Run the app with `verify-subs` | Touch the production database, Vercel, or GitHub settings |
| Update `docs/` when the code teaches you something new | Add a dependency that the plan does not name |
| Merge pull requests that meet every condition, except PR 7 | Merge anything that misses a condition |

Never push to `main`, force-push a shared branch, skip a hook, weaken a test to make it pass, or read or print the values in `.env`.

## What only the owner can do

Ask for the first three after the deploy, and go on without waiting. PR 7 waits for the second and the fourth.

- PR 4. Try the page on a real iPhone. Nobody has tested it in Safari yet.
- PR 5. Run `uv run flask --app app refresh-icons` with the production settings, after the deploy.
- PR 6. Check what guests see, repeat the logout test in Safari, and confirm in the Vercel dashboard that the login limit still works.
- PR 7. Confirm that the icons look right, and approve the deletion before the merge.

## Stop and ask when

- A check fails and the honest fix is outside the pull request.
- The spec and the code disagree, and both look right.
- The deploy fails, or production behaves differently from `verify-subs`.
- You went back to a good commit twice for the same problem.
- You would need to skip a step on this page.

## Resume after a break or a summary

A long chat gets summarized automatically, and the summary can lose rules and details. When that happens, or when you start in a new chat, read this file again before you do anything else. Do not rely on what you remember of it.

Then read the progress table in `plan.md`. Then run `gh pr list` and `gh run list --workflow deploy.yml --limit 3`. An open pull request means that you continue it. Trust GitHub over the table when they disagree.

Keep nothing important only in the chat. Decisions go into `docs/`, results go into the pull request, and work goes into commits. Do not wait for the owner to compact the chat or to start a new one. Compacting happens by itself, and you go on.

Keep the chat small, so that it happens rarely. Let agents do the long reading and return short results, and do not print long files or logs. After each deploy, read this file and the progress table again before you start the next pull request, even if no summary happened.

## Tools from the planning

The scripts that checked the prototype are in `tmp/design/shared/`. Git ignores that folder, so it exists only in the owner's main checkout. `state_check.py` tests hover, press, and focus. `check.py` tests overflow, tap targets, and accessibility. They are written for the prototype, so adapt them for the real page or write new ones.
