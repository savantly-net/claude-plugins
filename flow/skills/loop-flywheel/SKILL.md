---
name: loop-flywheel
description: Run /flow:turn-flywheel in a loop, one fresh subagent per session, until the work needs the developer or runs out. This conversation becomes the runner — it starts each session cold, reads its outcome block, starts the next one, and brings every decision to the developer and the answer back to the session that asked. Use when the user asks to run or turn the flywheel in a loop, with a subagent, unattended, or "and keep going". Not for a single session (use /turn-flywheel), and not for an unscaffolded project (use /create-flywheel).
argument-hint: [workstream-slug | epic-number] [max=N] [limits for this run]
---

# Loop the Flywheel

`/turn-flywheel` runs **one** session. This skill runs **session after session**, each in a
new subagent, so each one starts cold from the pointer. The new subagent does the job of
`/clear`.

**Three roles. Keep them apart:**

| Role | Who | Owns |
|---|---|---|
| **Runner** | This conversation | Starts sessions, reads outcome blocks, talks to the developer |
| **Session** | One subagent for each turn | Everything `/turn-flywheel` gives to the "main session": the work, the commits, the close, the outcome block |
| **Lane helper** | A subagent that a session starts | One lane or part, and nothing else |

**A session never invokes this skill**, and neither does a lane helper. A subagent that was told
to run one session uses `/turn-flywheel`.

**The runner does no flywheel work.** It edits no file, makes no commit, and does not read
the epics, the designs or the diffs. Its context must last for the whole run, and a runner
that reads the work fills up and starts to steer it.

## The argument

- **A workstream slug, a path or an epic number** scopes the run. Pass it to every session.
- **`max=N`** stops the run after N sessions. Without it, only the outcomes stop the run. A
  bare number is an epic number, never a limit.
- **Anything else is a limit for this run** ("do not push", "stop before phase 3"). Pass it to
  every session word for word.

**Only the scope and the word `loop` go into the arguments of `/turn-flywheel`.** Limits go into
the body of the prompt: a stray `close`, `end`, `wrap` or `ask` in the arguments changes the
mode of the session.

When the whole argument is `ask` or `close`, do not start a loop. Name `/flow:turn-flywheel`,
which has those modes. Inside a sentence ("ask me before any push") the word is a limit.

## Before the first session

1. **Check that the project has a flywheel**: `STATUS.md` and a `NEXT_SESSION.md`, or
   `.github/flow.json` with `"tracker": "github"`. Neither → stop, and name
   `/flow:create-flywheel`.
2. **Check the working tree**: `git status --short` and the branch. Uncommitted changes can
   belong to the developer or to another agent. Show them and ask before you start.
3. **With the GitHub tracker, fix one holder name for the run**: `FLOW_HOLDER` when it is set,
   otherwise ask once. Every session uses that name, or the next one cannot continue the
   lease of the last one.
4. **Say in two lines what starts**: the scope, the limits, and that the developer can
   interrupt or send a message at any time. Then start. The command was the approval; do not
   ask for another.

## One turn

**Run one session at a time.** Two sessions in one working tree overwrite each other's
pointer. A session finds the parallel work itself, as a batch.

Start a **new** `general-purpose` subagent with the Agent tool. Give it a `name` that is new
in this conversation (`flywheel-1`, `flywheel-2`), and no model override unless the developer
asks for one. The prompt:

```
You are one flywheel session, started cold, in <absolute path of the repository>.
A runner started you and reads your final message.

Invoke the skill `flow:turn-flywheel` with the arguments `<scope> loop` and follow it.
For that skill you are the MAIN SESSION: you own the verification, the commits, the close
and the outcome block. What it says a subagent must not do applies to the helpers that you
start, not to you. If you cannot start helpers, build the lanes in sequence.

You cannot ask the developer directly. When the skill says to stop with a choice, end your
turn with a `decision` block. The runner sends you the answer here, and you continue.

<Holder name for the lease: ... — GitHub tracker only>
<Limits for this run, in the developer's words: ...>
<What the developer said since the last close, in their words: ...>

End with your ordinary report, then exactly one `untethered-outcome` block as the last
thing in the message.
```

Leave out a line that has no content. **Do not name the unit, summarize the last session, or
add advice about the work.** The pointer does that. A brief that repeats it hides a bad
pointer, which is the failure that a cold start exists to expose. The one exception is a
fact that the repository does not hold yet.

**Do not start the next session until this one ends.** After a compaction, or whenever you are
not sure, check which agents still run before you start one.

## Read the outcome

The block is the last `untethered-outcome` fence of the session's final message. Its forms
are defined in **LOOP MODE** of `../turn-flywheel/SKILL.md`; that text governs.

| Outcome | What the runner does |
|---|---|
| `continue` | Run the stall check below, report the turn, and start a **new** subagent |
| `continue` with `pointer.blockedBy` | Start **one** more session, so that it raises the blocking decision. If that one lands nothing and raises no decision, stop |
| `decision` | Ask the developer, then resume the **same** subagent. See below |
| `done` | Stop |
| No block, or one that does not parse | Resume the same subagent once and ask for the block only. Still none → stop and show its report. **Never infer an outcome from the prose** |
| The subagent failed or was stopped | Stop. Report what the working tree and the branch hold. Do not start a new session on top of half-finished work |

**The stall check, on every `continue`.** Stop when one of these is true, and say which:

- No branch has a commit that is newer than the start of the turn.
- `pointer.story` names a unit that this run already landed.

A loop that lands nothing spends tokens and reports progress.

**Report each turn in two or three lines**: the units landed, each entry of `decided` (the
developer has not seen those choices), the `progress` numbers when the block has them, and
what starts next.

## A decision

🔴 **The runner never answers a decision**, not even when the recommendation is obvious. The
session already took every choice that it was allowed to take, so what arrives here belongs
to the developer. An approval for an `ask` action is a decision too.

1. **Ask with the options of the block**, in its order, with the structured choice prompt when
   it is available. That prompt takes four options at most; write a longer list in the message. Add what each option costs, and the recommendation with its reason, from
   the session's report. For an `ask` action, show every step and what it does outside the
   repository.
2. **Wait.** Start no other session while the question is open.
3. **Resume the same subagent** with SendMessage: the key, the label, and the developer's own
   words. **A stop writes no pointer**, so only that subagent holds the question and the work
   behind it.
4. **When it cannot be resumed**, start a new session and put the question and the answer in
   the prompt, word for word.

An approval covers the steps that the question listed, once. Never carry it to a later
session.

## While a session runs

- **The developer says something about the work** → send it to the running session, in their
  words. Mark anything that you add as your reading. A correction or a "stop" goes at once.
- **The developer answers a queued choice when no session runs** → resume the last session, so
  that it records the answer in the repository at once, per **An answer that comes after the
  close** in `/turn-flywheel`. Wait for it before you start the next session.
- **The developer asks to stop the run** → let the session reach its close, unless they say
  "now". A closed session leaves a pointer; a killed one leaves half a unit. After "now",
  report what is uncommitted.
- **A lane helper reports to you instead of its session** → forward the report to the session,
  as a claim that you did not check.

## When the run ends

Report, in this order:

1. **What landed**: the units in order, with their branches and pull requests. With the GitHub
   tracker, `landed` means that the pull request is open, not merged. Say so.
2. **The choices the sessions took**, from `decided`, for review.
3. **What was not exercised**, and any failure, as the sessions reported it.
4. **Why the run stopped**: the `reason` of the `done` block, the stall, the `max`, or the
   developer.
5. **Last line: the next action.** It is the person's action when a workstream is parked, and
   otherwise the command that continues the run.
