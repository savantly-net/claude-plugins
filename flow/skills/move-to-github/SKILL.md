---
name: move-to-github
description: Move a running files-tracker flywheel to the GitHub tracker and keep its state — done stories become closed issues, so the requirement status GitHub derives matches the tables; open stories stay ready, with the ones in progress first in their epic's goal and the blocked ones still blocked; checked gate clauses, spikes, infrastructure items and the post-MVP list move too; each workstream pointer becomes the state block of its epic. Checks that no work is in flight, compares every requirement row with the status the stories will derive, and shows the plan before it writes. Then it publishes after one approval, verifies the result on GitHub, and opens one pull request that installs the tracker and removes STATUS.md and the pointers. Merging that pull request is the switch. Not for a new blueprint (use /flow:create-flywheel) or an existing issue backlog (use /flow:adopt-backlog).
argument-hint: [path/to/project-or-repo]
allowed-tools: Read Grep Glob Write Edit Bash
---

# Move a flywheel to GitHub

The files tracker keeps status in `STATUS.md`, the requirement tables and one
`NEXT_SESSION.md` per workstream. The GitHub tracker keeps it in issues, milestones, a board
and a state block in each epic. **This skill moves a project that runs on files to GitHub,
with its state.**

`/flow:create-flywheel` publishes a blueprint as new work: every story is open and ready.
That is wrong for a project that has run for weeks. Under the GitHub tracker, **a
requirement's status is derived from the story issues that cite it**. When the done stories
are not closed issues, every ✅ in the requirement tables is gone. The pointers hold the
human's decision queue, with the `since` dates that the three-closes rule counts. The gates
hold clauses that a person checked. This skill carries all of it.

**The move is one way.** Two live trackers is the drift the flywheel exists to prevent. The
switch is the merge of one pull request, and no session runs on the files tracker after that
pull request opens.

**Formats: `../../reference/github-tracker.md`. The install and the publish:
`../create-flywheel/github.md`, steps 1 to 6. The epic body: `../create-flywheel/templates-github.md` §2.**
This skill adds only what a running project needs: the freeze, the state of each item, the
parity of each requirement, the state blocks, and the switch.

**The word is "move", never "migration".** In these skills a migration is a database
migration.

## The helper — the session runs it, never the person

**The person types `/flow:move-to-github` and answers questions. Nothing else.** The one
command a person may need is the scope grant for `gh` in `github.md` step 1.

`move.py` sits in this skill's base directory (the directory this `SKILL.md` was loaded
from). It reads the project's files and writes only to the directory you give it. **Make
that directory outside the repository**, under the session's scratch or temp directory.

```sh
H=<this skill's base directory>/move.py
OUT=<a scratch directory outside the repository>
python3 -I $H parse --root <project dir> --out $OUT            # writes move.json and move.md
python3 -I $H verify --plan $OUT/move.json --decisions $OUT/decisions.json \
  --repo <owner/repo> --map <plan dir>/published.json
```

`--root` is the directory that holds `requirements/` and `plan/`. Pass `--status` and
`--index` when `STATUS.md` or the root `NEXT_SESSION.md` is not in that directory or its
`docs/`.

**You write `$OUT/decisions.json`** as the team decides in steps 3 and 4; `verify` holds the
publish to it. Its form is in the helper's header: a story line you placed or whose state
the team changed, the derived status the team chose for a requirement row, and the
current phase when the team changed it.

## Process

### 1. Locate and freeze — read-only

Find `STATUS.md`, the root `NEXT_SESSION.md` and the protocol file (`AGENTS.md`, or
`CLAUDE.md`) as `/flow:upgrade-flywheel` step 1 does.

- **`.github/flow.json` names the GitHub tracker and `STATUS.md` is gone** → the move is done.
  Name `/flow:turn-flywheel` and stop.
- **Both exist** → a move that stopped halfway. Continue: every write reads first, and
  `plan/published.json` on the move branch holds what exists.
- **No `STATUS.md`** → not a files-tracker flywheel. Name `/flow:create-flywheel`.

**The freeze: no work in flight.** Check all of these, at the same time:

- `git status`: the working tree is clean, and the default branch is current with its remote.
- `gh pr list --state open --json number,title,headRefName,body,files`. **Stop on an open
  pull request that is flywheel work**: it changes `STATUS.md`, a pointer or a requirement
  table, or its title or body names a story, or a pointer names its branch. The team lands
  or closes it, then runs this skill again. List the other open pull requests (a dependency
  bot, a contributor) and go on: they do not hold flywheel state.
- Each pointer's **Operational state** names no branch or pull request in flight.
- `git branch -r --no-merged origin/<default branch>`: a branch that changed `STATUS.md` or a
  pointer since its merge base will conflict after the switch. Name each one, with its last
  commit date. The team decides; most are stale.

Say what the freeze found in a few lines. A failed freeze is a stop with the action that
clears it.

### 2. Agree the install — `github.md` steps 1 to 3, read-only

Run `../create-flywheel/github.md` steps 1 to 3 as they are written: read the repository and
the board, map the fields, agree the rules. **Write nothing yet.** Step 8 writes step 4's
files, after the approval, with these changes:

- **No separate install pull request.** Step 8 opens one pull request for everything.
- **`AGENTS.md`: do not append.** Step 8 replaces the files-tracker section.
- **`requireEpic`**: propose `true` when the freeze found no open pull request outside the
  flywheel; the work before the move went through the flywheel. Propose `false` when bots or
  contributors open pull requests: theirs then get a warning, not a failure.
- **The territory of each epic** comes from its design docs, as in `github.md` step 6.3.

Hold step 5's GitHub writes for this skill's one approval in step 6.

### 3. Read the project — the helper

Run `parse`. Read `move.md`, then `move.json` for what you must judge. The helper's output is
evidence, not the plan. The person sees only the plan.

- **Compacted lines.** A `STATUS.md` that its cap compacted lists several stories on one
  line (`0.2, 1.1 to 1.6, 2.1 (dates)`). The helper expands the ids and ranges that head an
  epic story, and each story takes the line's state. Check the count against the pointer's
  own count, when it gives one.
- **Story lines to check.** A line matched by its id or by a close title: read the line and the
  epic story, and confirm the match. **A line with no epic story** (an ad hoc fix, a story
  added after the blueprint) still needs an issue: propose the epic it belongs to, from its
  files or its phase, and say why. An ambiguous line is a question.
- **Epic stories with no `STATUS.md` line**: added to an epic after `STATUS.md` was made, or
  taken out of it on purpose. Read `git log -S "<heading>" -- STATUS.md`, and ask.
- **Lines the helper could not place**: read each one in `STATUS.md`. Place it, or name it.
- **A gate marked done with a clause unchecked**: a finding. Copy the clauses as they stand.
- **Never fabricate a status.** A line you cannot place is a question, not a ⬜.

### 4. Plan the state — decisions, with a proposal for each

**Each item, by its state in `STATUS.md`:**

| Files tracker | GitHub tracker |
|---|---|
| ✅ story or spike | An issue, **closed as completed** right after it is created. Its body ends with `Landed before the move: <date> — <gist>` |
| 🟨 story | Open; stage `ready`, and **first in its epic's Goal**: `#<n> was in progress before the move.` A session takes only ready units, and every lease starts `null`, so `building` would strand it |
| 🚫 story | Open; stage `ready`. A blocker that is a story or a spike → a blocked-by link. Any other blocker → a **Needs a human** entry in its epic's state block, `since` the date `git log -S` gives for the 🚫. Either one keeps a session off the unit |
| ⬜ story | Open; stage `ready` (the first `ready` option) |
| Epic | Open. **An epic whose units are all done** is closed after them, with the Goal `Done before the move.` An open infrastructure item or follow-up unit keeps its epic open: record it under `epics` in the decisions file. Its milestone is the phase of its first open unit, else of its last unit |
| Infrastructure item | A unit titled `Infra: <item>`: a sub-issue of the epic whose component it serves (`plan/infrastructure.md`), else of the first epic of its phase; its phase's milestone; its state as a story |
| Post-MVP item | An issue with no milestone, no parent and no stage, its body `Post-MVP, from plan/mvp-scope.md. Not scheduled.` and the change id when the scope names one. When the plan keeps a fuller list (a deferred-epics table), use it, and name its items under `postMvp` in the decisions file |
| Open decision | Stays in `plan/open-questions.md`. A decision that a pointer's queue holds moves with that queue |
| Phase | A milestone, created in plan order, titled with the phase heading. The gate is its checklist |

**Gates come in two forms.** The scaffold writes a gate as one prose line (`Gate: …`); a
session may have split it into `- [ ]` clauses since. **Clauses** → copy each `[x]` exactly,
and a 👤 clause keeps its 👤. **Prose** → split it into one clause per sentence in the author's
words, as `github.md` step 6 does. Each clause takes the state of the gate line: all checked
when the line is ✅, none when it is ⬜. That is a reading of the line, not an inference. **A
gate is done** when every clause is checked; its milestone is closed.

**A gate marked ✅ with a clause unchecked** is a decision. `/flow:turn-flywheel` takes the
earliest open milestone as the current phase, so that milestone stays current. Propose one:
the person checks the clause, the clause is deferred by a dated amendment, or the phase stays
open. Record the current phase in the decisions file when it changes.

**Infrastructure ids such as `#2` are not issue numbers.** On GitHub, `#2` links to issue 2
and adds an event to it. The helper lists each one in text that moves (a pointer, a gist).
Replace it with the new issue number of that item, or with the item's name.

**A story's milestone is the phase its `STATUS.md` line sits in.** An epic can span phases,
so the story's own phase is the better record.

**Every issue ends its body with its source key**, as in `github.md` step 6.3. The map
`plan/published.json` adds two keys to step 6.1's format: `"infra":{"<item>":<n>}` and
`"postMvp":{"<item>":<n>}`.

**Each workstream pointer becomes one state block.** The helper names the epics that the
pointer's goal names.

- **One epic** → the pointer goes into that epic's block: **Goal** (story ids replaced by issue
  numbers after the publish), **Needs a human** (each entry with its `since` date — the
  helper takes a missing date from `git log`), **Operational state**, **Baseline**, **Last
  close** (`git log -1 --format=%as -- <pointer>`). The lease is `null`.
- **Several epics** → a decision: give each epic the part of the goal that names its units,
  and each queue entry to the epic it blocks; or one epic holds all of it. Propose one.
- **No epic** (the goal names no live unit) → ask which epic continues the stream.
- **Dormant** → its epic's goal is `Dormant since <date>: <why>`. **Parked** → `Parked: waits
  on <person> to <action>`, as the index line says.
- **Over the cap** (`stateBlockMaxBytes`): propose the cut. Knowledge goes to
  `docs/HANDBOOK.md`; history is in git.
- **An epic that no pointer names** gets the empty block of `templates-github.md` §2, and its
  goal is its first open unit.

**Requirement parity.** The helper compares each row's Status with the status its stories
will derive.

- **The table and the stories disagree** (a ✅ story whose row says open, a ✅ row whose
  stories are open): one of them drifted. Read the code and the landing commit, and propose
  which is true. The team decides. The decision changes the item state in this plan; it never
  changes the code.
- **Shipped, and no story carries it** (common after an adopt-mode audit). Recommend one
  closed issue, `Shipped before the move to GitHub`, with no parent and no milestone, and a
  `Requirements:` line that lists these rows. Their derived status then reads shipped. The
  other option is an amendment on each row; then GitHub derives "no story".
- **Partial in the table, and every story that cites it is done.** The row records a gap
  that no story carries: a check not run, a half not built ("no browser check", "phone
  open"). GitHub would derive shipped and lose it. Recommend **a follow-up unit for each kind
  of gap**, open and ready, with a `Requirements:` line that lists its rows (for example one
  `Browser checks` unit, one `Phone checks` unit), in the epic that owns most of the rows.
  The derived status then reads partial. The other option is an amendment on each row; then
  GitHub derives shipped.
- **Deferred, amended, partial or unknown** rows keep their disposition as a dated amendment
  when step 8 removes the Status column: `(<the status text>; recorded at the move to GitHub, <date>)`
  at the end of the requirement's text.

### 5. Present — a decision, so stop

Show:

- **Milestones**: each phase, its gate clauses checked, open or closed.
- **Epics**: each one with its units by state (done, in progress before the move, blocked, ready), the
  workstream whose pointer it receives, and its territory.
- **Spikes, infrastructure items and post-MVP items**: counts, and each one you placed by
  judgment.
- **Requirement parity**: each finding with your proposal.
- **The freeze**: the open pull requests that stay, and the stale branches.
- **The cost**: the number of issues this creates. Each one notifies the repository's
  watchers, a closed one too. Say so before the approval.

Ask the team to approve or edit. **A recommendation is never a default.** **A dry run ends
here**: save the plan where the user asks, outside the repository unless they say
otherwise.

### 6. Write — one approval for all of it

These are `shared-change` actions. List them, then ask once:

1. `github.md` step 5's writes: the label, the board when there is none, the fields the map
   needs, the merge queue ruleset when the mode is `queue`.
2. `github.md` step 6, items 1 to 6, with the plan of step 4:
   - **Milestones** in plan order, with the gate checklists as they stand.
   - **Epics**, each with its state block.
   - **Stories, spikes and infrastructure items.** **Close a done item right after you create
     it**, and write its number to the map before the next call:
     `gh issue close <n> -R <repo> --reason completed`. A rerun closes a done item that it
     finds open.
   - **The post-MVP issues** and, when the team chose it, the `Shipped before the move` issue.
   - **Links**: sub-issues and blocked-by links, as step 6.5 does.
   - **The board**: add each issue. Set the stage by its state **only on items this run
     added**. A closed item gets the `done` option when the board's own workflow has not set
     it.
   - Then **close each milestone** whose gate is done:
     `gh api -X PATCH repos/<repo>/milestones/<n> -f state=closed`.
3. **Replace the story ids** in each state block's goal with the issue numbers, now that they
   exist.

**Pace the creates.** GitHub limits how fast one account creates content. On a "secondary
rate limit" error, wait a minute and continue. A rerun creates only what is missing.

Stop at the first write that fails, and report what was written and what was not.

### 7. Verify — before the switch

Run `verify` with the map and the decisions file. **Exit 0 is required before step 8.** It
checks that each story, spike, infrastructure item and epic is closed when the plan says done
and open when it does not; that each requirement's derived status equals the plan, after the
team's decisions; and that the earliest open milestone is the current phase. Run `node .github/flow/flow-check.mjs lint <epic>` (with
`GITHUB_TOKEN=$(gh auth token)` and `GITHUB_REPOSITORY=<owner/repo>`) on each epic. Fix a
mismatch on GitHub and run both again.

### 8. Switch — one pull request

Create the branch `flow/move-to-github`, and write `github.md` step 4's files with step 2's
changes. Then:

- **`AGENTS.md` (or `CLAUDE.md`)**: replace the section `Dev process — the session flywheel
  (flow …)` with `templates-github.md` §1. Fill in `<date>` in the heading only: the rule
  text keeps `Rejected (<date>):` as a placeholder. **Keep the filled-in Action classes**, and
  add `tracker` as `run`. A line outside the section that sends the reader to a pointer
  ("start each session at `NEXT_SESSION.md`") is corrected; every other line stays.
- **Remove** `STATUS.md`, the root `NEXT_SESSION.md` and each workstream's `NEXT_SESSION.md`.
  Other files in a workstream directory stay. Git holds the history.
- **The requirement tables**: remove the Status column and the tracked-table preamble, and
  add the amendments of step 4. Add one line under each title: `Status is derived from the
  story issues that cite a row; see AGENTS.md.`
- **Each epic file**: replace the header note (`templates.md` §6) with `> **Published to
  GitHub.** The issues are canonical for status and edits. This file keeps the frozen spec.`
  and the `Published:` line of `github.md` step 6.7.
- **`plan/published.json`**, as written in step 6.
- **`docs/limits.json`**: remove the entries of the removed files. **`docs/HANDBOOK.md`**: add
  the **Hot-file lanes** section of `templates-github.md` §3 when it has none.
- **Other references**: `git grep -n "STATUS.md\|NEXT_SESSION"`. Correct scaffold text — the
  handbook's fixed sections name `STATUS.md` and the pointer in two or three lines — and name
  the rest (a README, a script, a CI step) in the pull request body. A cap the new text
  passes rises in the same commit, and the pull request body says so.

Run the cap check and `node --check .github/flow/flow-check.mjs`. Then open the pull request.
Its body starts with the deploy impact: "Nothing deploys. Adds a non-required check and a
config file, and moves the flywheel's status from files to GitHub." Then: **merging it is the
switch; run no session until it merges.** When a session ran anyway and changed the files, run
this skill again. It creates what is missing and closes what is done. A changed stage or
pointer is a finding it shows: the team decides, and `verify` must pass again.

**Merging is the team's step.** Do not make the check required.

### 9. Hand off

Report the milestones, epics and issues with their links, what was closed, and the parity
decisions. After the merge, the next step is `/flow:turn-flywheel`: it opens the epic whose
state block holds the active workstream.

## Behavior rules

- **Read-only until step 6's approval.** Before it, nothing is written to GitHub or to the
  repository; only the scratch directory holds the plan.
- **Never fabricate a status.** A ✅ comes from `STATUS.md` or a parity decision by the team.
  A gate clause is copied, never inferred.
- **Never move a status in the files during the move.** A drift finding is settled in the plan,
  and the pull request body records the decision.
- **One tracker at a time.** The switch removes the files tracker in the same pull request that
  installs the GitHub tracker.
- **Never edit someone else's pull request**, and never close one.
- **Write every installed file and every issue body in Simplified Technical English**
  (`../../reference/writing-style.md`). Quoted pointer text and decided documents keep their
  wording.
- **Name no customer or project in the plugin.** The config file holds the project's facts.
