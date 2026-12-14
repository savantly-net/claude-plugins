---
name: create-flywheel
description: Scaffold the session-flywheel dev process for a project — tracked requirement tables, STATUS.md, per-workstream NEXT_SESSION pointers, HANDBOOK, and the session protocol written into AGENTS.md. Works on fresh /create-blueprint output (greenfield mode) or an existing codebase (adopt mode, with an optional two-direction spec audit). Multi-developer safe. With the GitHub tracker, the status lives in GitHub instead — epics are issues, stories are sub-issues, phases are milestones, dependencies are blocked-by links, and a lease with a PR check keeps a swarm of agents off each other's files; it publishes the blueprint to GitHub, or hands off to /adopt-backlog for an existing issue backlog.
argument-hint: [path/to/project-or-repo]
allowed-tools: Read Grep Glob Write Edit Bash
---

# Session Flywheel

You are scaffolding a documentation-driven dev process whose core loop is: **every session cold-starts from a `NEXT_SESSION.md` pointer, and every session's last act is rewriting it** — so context compounds across sessions instead of evaporating. The system was extracted from the viddry project (2026-07, Jeremy) after its lessons were learned the hard way; you are installing the *end state*, including the fixes.

## The architecture — one fact, one home

| File | Holds | Changes when |
|---|---|---|
| `requirements/functional.md`, `non-functional.md` | The spec, **with a per-row Status column** — the authoritative per-requirement view | A story lands or a requirement-level decision is made (same commit) |
| `STATUS.md` | Phases, gates, spikes, infrastructure, open decisions, story one-liners | Work lands |
| `<workstream>/NEXT_SESSION.md` | **Session state only**: goal, human's decision queue, live workspace/infra state, baseline | Rewritten at every session end |
| Root `NEXT_SESSION.md` | **Index of active workstreams** — one line each: owner, goal, state | A workstream's state changes |
| `docs/HANDBOOK.md` | **Standing knowledge**: framework traps, test rules, how to run things, conventions | Something is learned — and an entry is replaced or merged to make room, because the file is capped |
| `docs/limits.json` | **A byte cap for each tracked document**, enforced by a test | A session compacts a file and lowers its cap |
| Epic files (`plan/epics/`) | Frozen spec + dated amendment annotations; AC checkboxes are the *definition of done*, never a maintained status | A spec-level divergence is discovered |

The failure modes this prevents (all observed): status duplicated into epic checkboxes drifts silently; requirement docs never amended while design docs move (a loosened gate still stated as hard); NEXT_SESSION ballooning into a handbook that gets error-prone full rewrites every session; narratives bloating the tracker until it stops being scannable.

**And the one this system produced by itself, measured on untethered 2026-09-22.** Every tracked file grew 10× to 75× in 23 days: the handbook took 5 483 insertions against 86 deletions across 143 sessions, one `CLAUDE.md` line reached 84 476 characters, and one requirement row reached 21 467. No session broke a rule — the rule said append, and one correct append cannot see the file. A full rewrite does not bound it either: the pointer is rewritten at every close and still grew 10×. **A file is bounded by a cap a test enforces, and by correcting a knowledge file in place instead of amending it.**

## Why there is no per-story history file

Earlier versions wrote `docs/history/<story-id>.md` at every landing. Four of its six sections repeated what the close already writes — the STATUS line, the design-doc amendments, the handbook, the pull request — and the file was read only when a later story happened to touch the same surface. It cost every close and paid back rarely.

Two facts in it are not recoverable from git, and they now go where a reader already looks:

- **A rejected option goes into the design doc** as a `Rejected (<date>):` line under the section it constrains — or into the epic file's dated amendments when the story has no design doc. A session opening a story reads the design doc anyway, and that is the moment the obvious approach needs to say it was already refused.
- **What was not exercised goes into the pull request body and the commit message**, beside the deploy impact. A gap that outlives the story is also a 🟨 on the `STATUS.md` line or a note at the function that carries it.

**The reasoning for an amendment goes into the pull request body and the commit message that make it**: `git blame` on the row finds the commit, and the pull request survives a squash merge. A story with no rejected option and no gap writes nothing extra. A project that already has `docs/history/` keeps it as read-only record.

## Process

### 0. Choose the tracker — a decision, so ask

The tracker is where status, the pointer and the claims live. The plan (requirements,
design docs, ADRs, the handbook) stays in files under both.

| | **Files** (default) | **GitHub** |
|---|---|---|
| Status, pointer | `STATUS.md`, `NEXT_SESSION.md` | Issues, sub-issues, milestones, a state block in each epic |
| Fits | One developer, or a few workstreams with one owner each | Many agents on one repository; a team that already works from GitHub issues and a board |
| Claims on files | One workstream per owner, by convention | A lease per epic, enforced by a PR check |

Recommend **GitHub** when the repository already has a live board or a large issue backlog,
or when several agents will work it at once; otherwise **files**. **With GitHub, read
`github.md` beside this file now: it replaces steps 1 to 4 below**, and it finds the
blueprint itself when one exists. With files, ask the tracker in the same message as step
1's mode and layout: one confirmation, not two.

| | No issue backlog | An issue backlog already exists |
|---|---|---|
| **Files tracker** | Greenfield or adopt mode, below | Adopt mode, below; the issues stay where they are |
| **GitHub tracker** | `github.md`; it publishes the blueprint | `github.md`, then `/flow:adopt-backlog` turns the issues into epics |

**A project that already runs on the files tracker** and moves to GitHub needs `/flow:move-to-github`, not this skill: publishing its plan here would open every done story again.

### 1. Locate and classify

If arguments were provided, treat `$ARGUMENTS` as the project directory. Otherwise look for `requirements/` + `plan/` (create-spec / create-blueprint output) at the repo root or under `docs/` or `projects/<name>/`; if ambiguous, ask.

Determine the mode and confirm both mode and target layout with the user before writing anything:

- **Greenfield** — fresh `/create-spec` + `/create-blueprint` output, no meaningful code yet. All statuses start ⬜; `NEXT_SESSION.md`'s goal is the first phase's first stories/spikes.
- **Adopt** — an existing codebase. Offer the **two-direction audit** first (recommended): (a) spec→code — every FR/NFR traced to shipped code, a tracked-open item, or a written deferral; anything with no disposition is flagged to the human; (b) code→spec — every built surface traced back to a requirement/story; flag inventions and violations of explicit out-of-scope lists. Populate the Status columns from audit *findings*, never from optimism. Dispositions for the flagged items are the human's call.

### 2. Scaffold (templates in `templates.md`)

1. **Add the Status column** to `requirements/functional.md` and `non-functional.md`, with the tracked-table preamble. `business.md` gets a note that BRs are goals tracked through the rows citing them.
2. **Generate `STATUS.md`** mechanically from `plan/phases.md` + `plan/epics/*` + `plan/spikes.md` + `plan/infrastructure.md`: one section per phase with its gate, story checkbox one-liners, spikes table, infra items, open decisions from `open-questions.md`.
3. **Create `docs/HANDBOOK.md`** (seeded with the universal conventions from `templates.md`; project-specific traps accumulate later), and **`docs/limits.json`** with the cap check wired into the project's test command (`templates.md` §8). Set each cap to the file's size now, rounded up to the next 1 000 bytes.
4. **Set up the pointers** — per the "Set up the pointers" section below. At minimum: a root `NEXT_SESSION.md` index and one workstream pointer.
5. **Annotate epic files** with the definition-of-done header note.
6. **Write the session protocol into `AGENTS.md`** (or `CLAUDE.md` if that's the repo's convention) — this is the load-bearing step; without it the files are furniture. Append, never overwrite; if a "where things live" section already exists, reconcile. Stamp the section heading with the plugin version, per `templates.md` §7.

### 3. Set up the pointers (ask before assuming)

Ask the user **how many parallel workstreams this project will have, and who owns them.** The answer decides the layout:

- **One developer, one stream** — a single `NEXT_SESSION.md` at the project root, plus a root index with one line. The index costs nothing now and means adding a second stream later is not a migration.
- **Two or more streams** — one directory per workstream (`workstreams/<slug>/NEXT_SESSION.md`, or the project's existing per-project directories), plus the root `NEXT_SESSION.md` index. **This is what keeps parallel developers out of each other's way**: the pointer is rewritten wholesale at every close, which is the worst possible input to a git merge, so two developers must never share one.

Both pointers are **committed, not ignored**. Ignoring them would take the decision queue ("things that need a human") and the handoff context out of the team's hands — which is precisely the value the pointer exists to create. Separation comes from *one pointer per stream*, not from hiding them from git.

The root index is line-oriented and merges cleanly. Each line is owned by its workstream; a session corrects another workstream's line only with direct evidence, and says that it did.

### 4. Hand off

Summarize what was created and state the first pointer's goal. Remind the user: the flywheel only works if session-end rewrites are non-negotiable — a half-updated pointer misdirects the next session worse than no pointer.

## The session protocol (written into AGENTS.md verbatim from `templates.md`)

- **Session start:** read the root `NEXT_SESSION.md` index, then your workstream's pointer. Verify its claims against the code/DB before trusting them — it records what was true at last close, and humans work between sessions. **A third-party fact you cannot read is not one you cannot measure**: before writing "only a human can settle this", name the cheapest reversible action that would make the system answer, and **prefer the running application's own output over the platform's metadata.**
- **Choosing the work:** one specific, unblocked, buildable unit with no divergence touching it → say what you are starting and start; a single candidate is not a choice. Two live candidates, an open decision or spike, or scope that would have to be invented → present and stop.
- **When a story lands, in the same commit:** check its `STATUS.md` line (date + one-line gist) · a rejected option → a `Rejected (<date>):` line in the design doc · what was NOT exercised → the pull request body and the commit message · update the affected FR/NFR Status rows · amend any diverged design doc in both directions · **state the unit's deploy impact at the top of the pull request body**, read off the plan's own deployment decisions.
- **Requirement-level decisions** (loosening a gate, deferring a clause) are dated amendments **on the requirement row itself** — a design doc may carry the reasoning but must never contradict the row.
- **The close is not a command you wait for** — it fires at a landing point: the unit's ACs are met and the work is about to be committed, a blocker halts it with nothing else startable, or context is materially consumed. One batch per session — one unit, or several live units whose files do not overlap; the session does not reopen in the same context.
- **A stop is not a close.** A stop ends the turn and waits for the answer in the same context — no pointer rewrite, no close checklist, no `/clear` in a message that asks a question.
- **An answer that comes after the close goes into the pointer** — at once, in one small commit, with the decision where it belongs. It is not a reopen; an answer left in the conversation is lost at `/clear`.
- **A dormant workstream gets a verify-and-report, not a session.** Verify the pointer, report in a few lines, present what its decision queue still holds as a choice, and end; rewrite the pointer only on a divergence, and do not run the close.
- **Who acts:** a decision is always the developer's; an action runs by the class the project maps it to in `AGENTS.md` — `run`, `ask` (one approval for the batch), or `human` — and an unmapped class is `ask`. Never park on an `ask` action.
- **A parked workstream waits on one action by a person.** When no session can start a unit and every remaining item needs a person, the close parks the workstream: it names the one action that wakes it, in the pointer and on the index line, and first looks for a prep step that makes that action smaller. A parked open whose action is not done is a verify-and-report; one whose action is done gets a short close.
- **Session end:** rewrite your workstream's `NEXT_SESSION.md` — every section, against the new state. Update your line in the root index. New traps/conventions learned go to `docs/HANDBOOK.md`, not into the pointer. Grep that file for the concept's nouns first and correct the entry that exists.
- **Every tracked document has a byte cap in `docs/limits.json`, and a test enforces it.** To add, remove as much as you add. A session that compacts a file lowers its cap in the same commit; a session that raises one says so.
- **A decision of record is amended; a knowledge file is replaced.** Requirement rows, ADRs and epic files keep the dated amendment — one sentence for the decision, the reasoning in the pull request body and the commit message. The handbook, `STATUS.md`, `AGENTS.md`, design docs and the pointer are corrected by replacement: write what is true now and let git hold the sentence you replaced.
- **No self-invalidating facts** in the pointer or `STATUS.md`. The test: **would the next ordinary action make this wrong?** Commit counts and HEAD SHAs fail it. **Record what is in flight, never a history of what was** — the branch and pull request a reader could still commit to, and the last landed story ID. **A spent branch name goes stale at the next merge**, and a reader cannot tell a stale one from a live one.
- **Then `/clear` — or the person's action, when the close parked the workstream.** Every session starts cold. A context carried across the boundary means the next turn runs on memory rather than the pointer — which hides a stale pointer until someone opens it cold weeks later.
- **Every stop is a choice, not a question:** name the two or three real options, what each costs, and the recommendation with its reasoning where there are grounds — in the session and in the pointer's decision queue alike. Say plainly when there are no grounds. **The last thing in the message is the next action** — evidence first, then the live choice, the `/clear` sentence, or a parked workstream's action at the bottom.
- **A queue entry that has blocked the next unit for three closes, unchanged, is itself a finding.** Count the entry by its `since <date>`, not a repeated pointer sentence. Do not copy it forward a fourth time: **measure it, prep it, reframe it** (propose an amendment of the clause), **or park the workstream** — and **say the count out loud** with the exit.
- **Never merge a branch that touches migrations**, and never treat "just push it and see" as free until you have said what the push and the merge do outside the repository.
- **Conflicts between two decided documents** get a memo with the options and a recommendation; the pick stays human.

## Behavior rules

- **Never overwrite existing files without asking** — especially requirements/plan docs (they are someone's decisions) and any existing STATUS/NEXT_SESSION (offer merge). A project that an earlier version already scaffolded needs `/upgrade-flywheel`, not a second scaffold — except a GitHub-tracker project that brings a new plan to publish, which `github.md` handles without reinstalling.
- **Never fabricate a status.** Greenfield rows are ⬜; adopt-mode rows come from the audit or stay flagged. A wrong ✅ is worse than a stale ⬜.
- **Scaffolded text is one sentence per rule.** No restatement, no persuasion, no second sentence that says the first one again. The scaffold is read every session by every developer, and it is capped.
- **Write every scaffolded file in Simplified Technical English** — the rules are in `../../reference/writing-style.md`, and they are installed into the project's `HANDBOOK.md` and `AGENTS.md` so later sessions keep to them. Existing requirement and plan text is **not** restyled: its wording is someone's decision.
- **Respect the repo's layout** — `docs/` at root, `projects/<name>/`, whatever exists. The system is the seven roles, not the seven paths.
- **Never write a self-invalidating fact into a scaffolded file** — no commit counts, no HEAD SHAs in `STATUS.md` or any pointer, and no list of spent branch names. The test is whether the next ordinary action makes it wrong.
- **Never gitignore a pointer.** If parallel developers are colliding, the fix is one pointer per workstream, not an untracked one.
- **Install no tracker but the one step 0 chose.** The files tracker is files-in-git by design: status updates ride the same commits as the work they describe. The GitHub tracker uses the team's existing board, or one board it proposes when there is none — never a second one.
