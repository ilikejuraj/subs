# Subs overhaul

Status on 30 December 2026: the design and all decisions are settled. No production code has changed.

If you will build this, start with [handoff.md](handoff.md). Otherwise start with [decisions.md](decisions.md).

In these files, "you" is the owner, Juraj, and "I" is the agent that planned the work. `handoff.md` is the exception. There, "you" is the agent that runs the build.

| File | What it holds |
| --- | --- |
| [decisions.md](decisions.md) | What you settled and what I assumed |
| [handoff.md](handoff.md) | How to run the build, for the agent in charge |
| [plan.md](plan.md) | Every pull request with its checks, and the progress |
| [simplifications.md](simplifications.md) | What to simplify, with evidence and risk |
| [specs/ui.md](specs/ui.md) | The design to build, A2, and what the server computes for it |
| [specs/frontend.md](specs/frontend.md) | The stack comparison, and how the editor works without a framework |
| [specs/guest-access.md](specs/guest-access.md) | What guests see, how it is enforced, and the tests |
| [specs/icons.md](specs/icons.md) | The icon sources, the lookup rules, and the logo color |
| [knowledge.md](knowledge.md) | Constraints and traps to know before changing anything |
| [spikes.md](spikes.md) | Source of the working spikes, for reference |
| [prototypes/](prototypes/) | The clickable designs |
