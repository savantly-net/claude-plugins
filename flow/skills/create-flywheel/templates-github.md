# GitHub tracker templates

`<version>` is the `version` of this plugin's `.claude-plugin/plugin.json`. `<date>` is
today. `<label>` is `epicLabel` from the config. `<stage field>` is `project.fields.stage`.

## 1. `AGENTS.md` section (append; reconcile if one exists)

```markdown
## Dev process — the GitHub flywheel (flow <version>, installed <date>)

**Where things live:**

- **Epics**: open issues with the label `<label>`. An epic's sub-issues are its units of work. The epic body holds the spec above the state block.
- **Session state**: the state block at the bottom of the epic body, between `<!-- flow:state -->` and `<!-- /flow:state -->`. It is the pointer. Read it, not the comment thread.
- **Who works which files**: the lease in the state block's JSON. Format: `.github/flow.json`; the full reference is `reference/github-tracker.md` in the flow plugin.
- **Unit status**: the sub-issue's state and the Project field `<stage field>`. **Standing knowledge**: `docs/HANDBOOK.md`. **Caps**: `docs/limits.json`.
- **Phases**: milestones; a gate is the checklist in the milestone description. **Dependencies**: blocked-by links; never start a unit that an open issue blocks. **Requirement status**: read from the story issues that name the requirement id; never write it.
- **The plan** (requirements, design docs, ADRs) stays in files. After a story is published, its issue is canonical.

**The session protocol:**

- **Session start:** list the open epics and the active leases (`GITHUB_TOKEN=$(gh auth token) GITHUB_REPOSITORY=<owner/repo> node .github/flow/flow-check.mjs leases`; every command of the script needs both). Resume the epic whose lease you hold, or take a free epic by rank. Read its body, its sub-issues, and comments by people since the block's last close. Verify the block's claims against GitHub and the code before you trust them.
- **The lease:** before you change a file, hold an active lease on the epic whose territory contains it. To take one, run `node .github/flow/flow-check.mjs overlap <globs>`; on no overlap, write the lease JSON with `expires` set `leaseHours` ahead. Renew it at every push. Never change a file in another epic's active territory. A hot-file lane has one holder at a time. When the lint reports an overlap, the epic with the higher number yields.
- **Choosing the work:** the open sub-issues of your epic that are ready, unblocked, and specific enough to build. Several live units inside the territory → build them together, in one pull request. Two epics, an open decision, or scope you would have to invent → present the options and stop.
- **The pull request:** one for each batch. The body starts with the deploy impact, then `Closes #<unit>` for each unit, then what was not exercised. The closed units link the pull request to its epic. Add `Epic: #<n>` when it closes no unit, or when its base is not the default branch — GitHub reads closing keywords only there. Run `verify.fast` before every push.
- **The close fires at a landing point**: the units met their criteria, a blocker halts the work with nothing else startable, or the context is consumed. Rewrite the state block whole: goal, needs a human (each entry a choice, with its `since` date), operational state, baseline, last close date. Set the stage field of each unit. Keep the lease when the goal names a next unit for you, or while the epic has an open pull request; otherwise set it to `null`.
- **An answer that comes after the close goes into the block.** First the file: the decision where it belongs, in a commit under the lease, on the epic's open pull request or a new one. Then the block: its **Needs a human** entry removed or changed. It is not a reopen. An answer left in the conversation is lost at `/clear`.
- **Who acts:** a decision is always the developer's. An action runs by its class in **Action classes** below. A class that is not listed is `ask`.
- **Comments are for people.** Post a question for a person, a person's answer, or a link to evidence. Never post session state as a comment; it goes in the block.
- **No self-invalidating facts in the block:** no commit counts and no SHAs. Record the branch and pull request in flight.
- **Every tracked document has a byte cap**, and the state block has `stateBlockMaxBytes`. To add text, remove as much as you add.
- **A decision of record is amended; a knowledge file is replaced.** The epic spec keeps dated amendments and `Rejected (<date>):` lines. The handbook, this section and the state block are corrected by replacement.
- **Every stop is a choice, not a question**: the two or three real options, what each costs, and a recommendation with its reasoning. The last thing in the message is the next action.
- **When an issue labelled `flow:verify-red` is open**, check whether a failing test touches your territory. When one does, the fix or the revert is your next unit.
- **Then `/clear`.** Every session starts cold from the state block.

**Action classes** (the developer fills these in; a class that is not listed is `ask`; `local` is always `run`):

- `tracker`: (writes to your own epic's state block and lease, its sub-issues' stage fields, and comments on your own epic)
- `branch-share`:
- `shared-change`:
- `publish`:
- `test-environment`:
- `production`:
- `spend`:
```

## 2. Epic issue body

`/flow:create-flywheel` writes this when it publishes a blueprint, and `/flow:adopt-backlog` when it adopts issues. A person may write one by hand.

````markdown
## Goal

<one or two sentences: what is true when this epic is done>

## Units

The sub-issues of this epic. Each one closes with the pull request that lands it.

## Done means

- [ ] <one testable condition each; name what verifies it>

## Territory

<the files this epic may change, as globs, one line each, with the reason; this is the proposal the lease copies>

Hot lanes: <the lanes a batch of this epic needs, or none>

## Notes and amendments

<dated amendments, and `Rejected (<date>): <option> — <why>` lines>

<!-- flow:state -->
### Session state

**Goal:** <the first unit, or the first batch>

**Needs a human:** (none)

**Operational state:** (none yet)

**Baseline:** (established in the first session)

**Last close:** (none yet)

**Choices the loop took:** (none)

```json
{
  "flowState": 1,
  "lease": null
}
```
<!-- /flow:state -->
````

## 3. `docs/HANDBOOK.md` seed

When the repository has a handbook, reconcile: add only the sections it lacks.

```markdown
# <project> — Session Handbook (standing knowledge)

> Everything here is **knowledge, not state**. Session state lives in each epic's state block.

## Running the thing

(how to build, test and run; the `verify.fast` and `verify.full` commands and what each costs in time)

## Verification principles

- A screen that shows you what it was told cannot verify itself: verify effects in the data, not on the screen.
- Read the system before you trust a status. A board stage is a claim; the pull request, the branch and the code are evidence.
- "I cannot read it" is not "I cannot measure it": name the cheapest reversible action that makes the system answer.

## Writing rules for these documents

- One topic per sentence. Instructions 20 words or fewer; descriptive text 25 or fewer.
- Active voice, with the actor named. One word, one meaning. Noun clusters of three words maximum.
- One testable condition per acceptance criterion, and name what verifies it.
- Specific quantities with units. "About" and "quickly" are defects in a requirement.
- Not governed: conversation, quoted material, and the wording of a decided document.

## Caps, and how a document is corrected

`docs/limits.json` names a byte cap for each tracked document. To add text, remove as much as you add. A knowledge file is corrected by replacement; a decision of record keeps the dated amendment.

## Hot-file lanes

(one line for each lane in `.github/flow.json`: what it holds and why one writer at a time)

## Framework & tooling traps

(one line each, with the fix; grep before you add)

## Conventions established

(one line each)
```

## 4. `docs/limits.json` and the cap check

Seed one entry for `AGENTS.md` (or `CLAUDE.md`) and `docs/HANDBOOK.md`. Set each cap to the
file's size now, rounded up to the next 1 000 bytes. **The check skips a path it cannot
find**, so a typo reads as a pass.

```json
{
  "rule": "To add text to a capped file, remove as much text as you add. A session that compacts a file lowers its cap in the same commit. A session that raises a cap says so in its report.",
  "measuredIn": "bytes",
  "maxBytes": {
    "AGENTS.md": 0,
    "docs/HANDBOOK.md": 0
  }
}
```

The check script and the rule to wire it into the test command are the same as in
`/flow:create-flywheel` (`flow/skills/create-flywheel/templates.md` §8):

```sh
#!/bin/sh
# scripts/check-doc-limits.sh — fails when a tracked document is above its cap.
set -eu
status=0
while read -r file cap; do
  [ -f "$file" ] || continue
  size=$(wc -c < "$file" | tr -d ' ')
  if [ "$size" -gt "$cap" ]; then
    echo "$file holds $size bytes against a cap of $cap. To add text, remove as much as you add." >&2
    status=1
  fi
done <<ENTRIES
$(sed -n 's/^ *"\(.*\)": \([0-9][0-9]*\),*$/\1 \2/p' docs/limits.json)
ENTRIES
exit $status
```

## 5. Pull request template line

Append to `.github/pull_request_template.md`, or create it with these lines. Keep the
team's existing template; add only what it lacks.

```markdown
<!-- Deploy impact first: what landing this does outside the repository. "Nothing" is a valid answer. -->

<!-- Closes #<unit> for each unit: the units link this pull request to its epic. Then: what was not exercised. -->
```
