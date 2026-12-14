# turn-flywheel — the GitHub tracker

**Read this file only when the repository has `.github/flow.json` with `"tracker": "github"`.**
It replaces the parts of `SKILL.md` that read or write the tracker. **Every other rule in
`SKILL.md` applies unchanged**: verify before trusting, the one-candidate test, batches,
who acts and asking once, presenting a decision, parked and dormant, the three-close rule,
when to close, loop outcomes and the choices a loop session takes, and the standing rules.

| `SKILL.md` section | Under the GitHub tracker |
|---|---|
| Mode detection | The argument may be an epic number. The "no `STATUS.md`" stop becomes "no `.github/flow.json`". |
| 1. Orient | **§1 below**: the epic and its state block replace the index and the pointer |
| 2. Verify | **§2 below** adds rows; the rest of section 2 applies |
| — (new) | **§3 below: the lease**, before any file changes |
| 3. Choose the work | Candidates are the epic's ready sub-issues; **§4 below** |
| Closing a phase gate | The gate is the milestone's checklist; **§4 below** |
| 4. Work | **§5 below** adds the lease and pull request rules |
| CLOSE mode | **§6 below** replaces Parts 1 and 2 |
| LOOP MODE | Outcomes and choices are unchanged; the pointer fields differ, **§7 below** |

The formats — the state block, the lease, the config — are in
`../../reference/github-tracker.md`. Read it once per session.

**Why it is built this way.** Many agents on one backlog fail in three ways: they collide
on files, they pay the fixed cost of a small card many times over, and they coordinate by
conversation until the thread costs more to read than the work. The lease removes the
collision before it happens. The epic batch pays the fixed cost once. The state block
replaces the thread: a session reads 40 lines, not 40 comments.

**A workstream is an epic.** The state block in the epic's body is its pointer. A session
works one epic at a time; when the epic is done, the next session takes another.

**Your holder name.** The lease names its holder as `<tool>:<name>`. Use `FLOW_HOLDER`
when it is set. Otherwise use `claude:<git user.name>` plus a short suffix the user gives
you once; two sessions of one person need two names. Say the name you use.

The check script runs as a CLI for sessions:
`GITHUB_TOKEN=$(gh auth token) GITHUB_REPOSITORY=<owner/repo> node .github/flow/flow-check.mjs <command>`.
Below, `check <command>` means that line.

## 1. Orient — read in this order, and stop there

Run these at the same time:

1. **The active leases**: `check leases`. It also lists epics whose state block is broken.
2. **The open epics**: `gh issue list --label <epicLabel> --state open --json number,title,milestone,updatedAt`,
   with their rank when the field map names one.
3. **The open milestone with the earliest due date or lowest number** — the current phase.
   No milestones (an adopted backlog) → there is no phase gate; say so once.
4. **`docs/HANDBOOK.md`** — skim for what the epic will touch, once you have the epic.

**Which epic:**

- The argument names one → that epic.
- An active lease names you as holder → that epic. **Never open a second epic while you hold
  a lease on one.**
- Otherwise → the free epics: no active lease, at least one ready unit that nothing blocks,
  in the current milestone first. **Taking the first by rank is an ordering choice, not a
  decision**; say which and why. When the epics have no rank and more than one is free, stop
  with the choice.

Then read **the epic**, and only the epic:

- `gh issue view <epic> --json body,title,state,labels,milestone,updatedAt` — the spec above
  the block, and the block.
- The sub-issues, their state and what blocks them:
  `gh api graphql -f query='{repository(owner:"<o>",name:"<r>"){issue(number:<epic>){subIssues(first:100){nodes{number title state body blockedBy(first:20){nodes{number state}}}}}}}'`,
  and each unit's stage on the board.
- **Comments by people since the block's `Last close` date** — they hold answers to the
  queue. Not the bot comments, and not the comments before that date: what mattered then is
  in the block.

## 2. Verify — the rows the GitHub tracker adds

| Claim | How to check |
|---|---|
| The branch and pull request in **Operational state** | `gh pr view <n> --json state,isDraft,headRefName,mergeable,statusCheckRollup`, `git branch -a` |
| A unit is open, ready, not started | The sub-issue's state, its stage, and `gh pr list --state open --search "<unit> in:body"` |
| **Nobody else works the territory** | `gh pr list --state open --limit 1000 --json number,author,files`, filtered to files that match the territory. An open pull request outside this epic that touches the territory is a divergence. |
| The lease | `check leases`: yours, someone else's, expired, or none |
| An open `flow:verify-red` issue | `gh issue list --label flow:verify-red --state open` |

**Board drift is a divergence too**: a unit closed but still staged ready, or a stage that
lags an open pull request. The close corrects the stage; it is a `tracker` write.

## 3. The lease — take it before you change a file

**Never change a file under another epic's active territory, and never write a file in a
hot-file lane you do not hold.** The check fails the pull request when you do, and by then the
work is spent.

- **Your lease is active** → renew it: set `expires` to now plus `leaseHours`.
- **No lease, or an expired one** → take it:
  1. Propose the territory: the epic's **Territory** section, narrowed to what this batch
     touches. Add the hot-file lanes the batch needs.
  2. `check overlap <glob> <glob>…` — exit 0 means no active lease overlaps and no glob
     reaches into a hot lane. For each lane, `check hot <lane>` prints the holder, or nothing.
  3. Write the lease into the block's JSON, and mirror it to the Project `lease` field when
     the map names one, as `<holder> until <expires>`. Set the batch's units and the epic to
     the `building` stage. Then `check lint <epic>`. **When the lint reports an overlap** — two
     sessions wrote leases at the same moment — the epic with the higher number yields:
     when it is yours, shrink the territory or set the lease to `null`, and say so.
  4. An expired lease that names someone else: comment once on the epic that you take it, and
     why. That comment is the record.
- **Someone else holds an active lease on this epic** → do not open it. Choose another free
  epic, or stop. **A lease that is active only because an open pull request pins it** is
  open to a session of the same epic: take it over, and comment once on the epic.
- **Your territory overlaps an active lease, or a lane you need is held** → stop with a
  choice: shrink the territory and leave the shared files for later; wait for the lease to
  expire (say when); or ask the holder on their epic. Recommend shrinking when the batch still
  has live units without the shared files.

**The `tracker` action class** covers the session's own epic: its state block, its lease,
its units' stage fields, and a comment on it. The project maps it in `AGENTS.md`; `run` is
the recommended mapping, because the protocol cannot work if every close asks. When it maps
to `ask`, the first approval of the session covers every tracker write of the session.

## 4. Choose the work

**The candidates are the epic's open sub-issues in a ready stage.** The one-candidate test
of `SKILL.md` applies, read this way:

- **Specific**: the card says what done means, and its files are inside the territory, or
  the territory can grow to them without overlap.
- **Unblocked**: no `blockedBy` link to an open issue, no `Depends on #` line naming an open
  card, and no entry in **Needs a human** that it needs. **Never override a declared
  dependency.**
- **No divergence**: no open pull request by someone else changes its files.

**A batch is every unit that passes, in one pull request** — that is where the fixed cost
is paid once. Lanes follow disjoint files, at most `maxLanesPerBatch`.

**A phase gate is the milestone's checklist.** Close it as `SKILL.md`'s **Closing a phase
gate** says, with these changes: tick a clause in the milestone description only with the
evidence named beside it; never tick a 👤 clause; close the milestone (`gh api -X PATCH
repos/<repo>/milestones/<n> -f state=closed`) only when every clause is ticked. Closing a
milestone is `shared-change`.

**Where a requirement stands** is read, never written: `gh issue list -R <repo> --state all --search "<FR-id> -label:flow:epic" --json number,state,body --jq '[.[]|select(.body|test("(?m)^Requirements:(.*[ ,])?<FR-id>([ ,.]|$)"))|{number,state}]'`
— search alone is not enough: it splits `FR-101` into two words, so it also returns a story
that cites `FR-102` and `NFR-101`. The filter keeps only an exact id on the `Requirements:`
line.

## 5. Work — the rules the GitHub tracker adds

- **Stay inside the lease.** A file outside the territory → widen the lease first (§3), or
  leave the change for the epic that owns the file and say so in the block.
- **Renew the lease at every push.** Run `verify.fast` before every push. **Tier 2 files** run
  `verify.full` before the pull request leaves draft, whatever the mode.
- **Opening a draft pull request and marking it ready are `branch-share`.** Requesting a
  review from a person is `shared-change`.
- **The repository's own template and rules come first.** When the repository has a pull
  request template or rules for its body, keep them, and put the flywheel's lines into it:
  the deploy impact at the top, and the `Closes` lines. A rule that forbids a body is a
  conflict with the protocol: present it as a choice once, and record the answer in the
  handbook.
- **One pull request for the batch.** Body, in this order: the deploy impact; `Closes #<unit>`
  for each unit — the closed units are what link the pull request to the epic; what was not
  exercised; test numbers. **Add `Epic: #<epic>`** for a pull request that closes no unit,
  and for every pull request whose base is not the default branch (a stacked pull request):
  GitHub reads closing keywords only on pull requests into the default branch.
- **One open pull request for each epic at a time.** While it is a draft, the next batch
  joins it. After review has started, the next batch waits, or branches from its head as a
  stacked pull request that names the first in its body. Never branch a second batch from
  the main branch while the first is unmerged.
- **The session never merges** unless `shared-change` maps to `run`. **Adding a pull request to
  the merge queue is a merge** (`queue` mode): the same class applies. `gh pr merge` queues
  only when the repository allows auto-merge; otherwise `gh api graphql -f
  query='mutation($p:ID!){enqueuePullRequest(input:{pullRequestId:$p}){mergeQueueEntry{position}}}'
  -f p=<pull request node id>`.
- **`batch` mode**: before you push, read the open `flow:verify-red` issue. While the main
  branch is red, a batch that does not fix it waits, or branches from `verifiedBranch`.
- **Parallel lanes**: the main session alone writes to GitHub. **No subagent edits the state
  block, the lease, a stage or a comment.**

## 6. CLOSE mode — replaces Parts 1 and 2 of `SKILL.md`

**Part 1 — per unit, before the pull request leaves draft:**

1. The unit's stage → the `review` option of the map. When the map has no `review` option,
   it stays `building` while its pull request is open; that is not drift. The epic goes to
   `done` when its last unit closes, and otherwise stays `building` while it has a lease or
   an open pull request. A unit closes through `Closes #` at the merge; never close it by hand first.
2. A rejected option → a `Rejected (<date>): <option> — <why>` line in the design document,
   or in the epic's **Notes and amendments** when there is none.
3. A diverged design doc → amend it in the same pull request, in both directions.
4. What was not exercised → the pull request body.

**Part 2 — once, the state block:**

5. **Rewrite the block whole** — not a patch. **Goal**: the next unit or batch, or
   `Parked: waits on <person> to <action>`. **Needs a human**: each entry a choice with its
   `since` date. **Operational state**: branch, pull request number and state, what is
   pushed, what fires. **Baseline**: the `verify.fast` result with its date. **Last close**:
   today's date. **Choices the loop took**: carry entries until the developer has seen them.
6. **The lease**: keep it, renewed, when the goal names a next unit for you. **Keep it, too,
   while the epic has an open pull request** — the pull request pins it after it expires,
   and unmerged work must keep its files. Otherwise set `"lease": null` — **a held lease
   that nobody works blocks the swarm.** Mirror the field.
7. **Lint**: `check lint <epic>`. The block must pass, inside its cap.
8. **New traps and conventions → `docs/HANDBOOK.md`**, never into the block. Grep for the
   concept's nouns first and correct the entry that exists. Mind its cap.
9. **Where the epic stands**: count its sub-issues — done, remaining, blocked, needing a
   person — and say it. Count; never carry a number forward.

Then report which steps ran and which were N/A, and why. The last line of the close follows
`SKILL.md`: `/clear`, or the person's action when the close parked the epic.

**An answer that comes after the close** (`SKILL.md`, **Last line of a close**) goes into the
state block. **First the file, then the block.** A decision that belongs in a file — a
requirement row, a design doc, the epic's **Notes and amendments** — goes in a commit, under
the epic's lease (§3): on the branch of the epic's open pull request, or on a new branch
with its own pull request when none is open. Then edit the block as a `tracker` write:
remove or change the entry under **Needs a human**, and lint it. In this order, the block
never names a decision that the repository does not hold.

## 7. LOOP MODE — the fields that differ

The outcomes, the choices a loop session takes itself, and the record are `SKILL.md`'s.
Two fields differ, both optional and raising no version:

- `story` and `stories` name units as `#<issue>`.
- `pointer.path` is `github:<owner>/<repo>#<epic>`, and `pointer.epic` carries the epic
  number. A runner that reads files reads the pointer from the issue instead.

**`landed` means the pull request is open and its checks pass**, because a session does not
merge by default. Say so in the prose. **A lease overlap or a held lane with no other free
epic is a `decision`** (shrink, wait, ask the holder). **An open question that blocks every
remaining unit is a `decision` too** — `SKILL.md`'s rule: the one question that unblocks the
most work. **No free epic is `done` only when no answer would free one**, and `reason` names
it. A choice the loop took goes under **Choices the loop took** in the state
block, beside `decided` and the commit message.

## Rules the GitHub tracker adds

- **The lease comes before the edit**, and it is released when nobody works the epic and no
  pull request of the epic is open.
- **The block is the pointer; comments are for people.** Never post session state as a
  comment, and never orient from the thread.
- **Stay in your epic.** Another epic's block, lease, units and pull requests are not yours.
  Evidence that one is wrong goes to its epic as one comment.
