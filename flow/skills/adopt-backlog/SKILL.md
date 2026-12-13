---
name: adopt-backlog
description: Turn a brownfield GitHub backlog into flow epics — gather the open issues in the chosen stages, group them by the parents their titles name and the files their specs and pull requests touch, keep hot files out of the grouping, and present proposed epics with their territory, hot-file lanes, open pull requests and board drift. Read-only until the team approves; then it creates the epic issues, links the cards as sub-issues, and adds the epics to the board. Run after /flow:create-flywheel, or before it as a read-only dry run.
argument-hint: [owner/repo] [stage, stage…]
allowed-tools: Read Grep Glob Write Bash
---

# Adopt a backlog

A brownfield backlog is many small cards. Each card pays a fixed cost: its own test run,
its own review, its own merge slot. Cards that change the same component also collide when
several agents build them at once. **An epic batches the cards that belong together**: one
session, one lease on their files, one pull request, one verification.

This skill proposes epics from the evidence and lets the team decide. It never edits a card,
a pull request, or a stage.

**Formats: `../../reference/github-tracker.md`. The epic body: `../create-flywheel/templates-github.md` §2.**

## The helper — the session runs it, never the person

**The person types `/flow:adopt-backlog` and answers questions. Nothing else.** If a
step would need the person to run a command, the step is wrong: run it yourself.

`backlog.py` sits in this skill's base directory (the directory this `SKILL.md` was loaded
from). It does the reading and the grouping, and it writes only to the directory you give
it. **Make that directory outside the repository** — it holds issue text — for example
under the session's scratch or temp directory.

```sh
H=<this skill's base directory>/backlog.py
OUT=<a scratch directory outside the repository>
python3 -I $H gather --repo <owner/repo> --out $OUT \
  --project-owner <owner> --project-number <n> --stage-field "<stage field>" --stages "<stage>,<stage>" \
  --rank-field "<rank field>"
python3 -I $H propose --in $OUT --config <config> --checkout <local clone>
```

- With no board, `gather` takes `--label` instead, or every open issue up to `--limit`.
- `--stages` takes `(none)` for the items that have no value in the stage field.
- `--rank-field` is any field the team orders by: a number, or a single-select such as Priority.
- `--checkout` resolves class and component names written in a spec to the files that hold
  them. **Use the repository the session runs in** when it is a clone of the target. When it
  is not, clone the target yourself into the scratch directory (`gh repo clone <repo> <dir>
  -- --depth 1`): it is read-only and costs nothing outside the machine.
- `--config` is `.github/flow.json` when the flywheel is installed. **Before the install,
  write a draft config in the scratch directory** with the hot-file lanes and `adopt`
  patterns you propose, and pass that. Never write the draft into the repository.
- **Missing access is a measurement, then one instruction.** When `gh` lacks the
  `read:project` scope, say so and give the one line the person types:
  `! gh auth refresh -h github.com -s read:project`. That is the only command a person ever
  runs in this skill.

## Process

### 1. Scope — ask

Find the answers yourself first, then confirm them in one message: the repository (the
current one by default); the board and its stage field (from `.github/flow.json` when it
exists). **A board is the scope only when it holds most of the open issues**; count them. A
board the flywheel has just created holds none: use no board. A
topic board that holds a few (a roadmap, one feature) is not the backlog: use no board.
**Which stages to adopt** — propose the stage that means "ready" and the one that means
"needs a spec", or, on a board with only Backlog / In progress / In review / Done, Backlog
and `(none)`. Leave out done, after-launch, and anything in progress, review or test: that
work is in flight. **With no board**, take every open issue (or one label the team names);
`propose` reports the cards that already have an open pull request, so in-flight work shows
up there.

### 2. Gather and propose — read-only

Run the helper yourself. Read `proposal.md`. Then read `proposal.json` for the groups you
need to judge. The helper's numbers are evidence, not the proposal. You make the proposal,
and the person sees only the proposal — never the helper's command lines or raw output.

**The helper groups in two passes.** First by parents that people wrote: GitHub's real
parent link, and the title and body forms in the config's `adopt` section (by default
`Part of #123`, `Tracked by #123`, `Parent: #123`). Then by shared components, on strong
evidence only: a path the spec names, the item the title names, or a file of a pull request
that closes the card. Hot-file lanes, tier 0 files, `noLink` globs, components that
`hotThreshold` or more cards touch, and umbrella issues never join two cards through files.

**The territory comes from the same strong evidence.** Names in a body that resolve to files
are listed as `territory_hints`: read them, and add one to the territory only when the spec
says the card changes it.

**Umbrella issues are epics already.** A card with sub-issues, or with many linked pull
requests ("Tracking issue: …", a dependency dashboard), is marked `(umbrella)`. Its own
sub-issues stay with it through the parent link; nothing joins it through files. Propose it
as an epic with its sub-issues, or leave it out. **Adopting an umbrella** is one listed
write in step 5: add the epic label, and append the state block to the end of its body —
the only change to an existing issue body this skill makes, so name it in the approval.
Its sub-issues keep their parent. An umbrella under another umbrella (a
tracking issue with tracking sub-issues) is too big for one epic: propose its leaf
sub-issues, one epic per sub-tree.

**When the team uses its own conventions, read them from the data and add them to the
config** — never ask the team to change them. Look at the titles of the cards in scope for a
repeated parent form (`#123 S2: …`, `[123 Batch 2] …`), and at the titles of the largest pull
requests for a word that marks a bundle (`Release …`, `Version packages …`) — only when such
a pull request is under `maxPrFiles` files; larger ones are ignored already. Add each pattern
to the draft config, rerun `propose`, and show the person the pattern with the cards it
joined — a decision they confirm, not a command they run.

### 3. Curate — your judgment, written down

For each group of two cards or more:

- **A group marked CHAINED** joined several families through shared code. Do not propose
  it as one epic. Start from its `split_by_family`. Then join two families only when their
  cards must land together. When every family holds one card (a backlog with few parent
  links), propose each set in `split_by_title_item` — the cards whose titles name the same
  item (a rule, a class) — as an epic, and each set of cards that share a closing pull
  request. A card in neither stays single.
- **A hot-lane candidate that most of its cards name in their titles is an epic, not a
  lane**: several bugs in one rule. A lane is a file that unrelated cards all change (a
  registry, a generated list, a lockfile).
- **Cards that must land together are one epic.** A change and the guard or test that
  checks it; a removal and the cleanup it needs; a screen and its controller when separate
  cards split them. Separate cards like these each pay the full fixed cost and
  still cannot ship apart.
- **Territory** is a list of globs, as narrow as the evidence allows. The helper proposes
  one: a bundle directory as `<dir>/**`, and each other file as its exact path, joined by its
  test and metadata siblings when `--checkout` lists them. Tighten it; never widen it past
  the evidence. Never claim a hot-file lane as territory; list the lanes the epic needs
  separately. **A glob with no wildcard names one file**, so a path fragment protects
  nothing.
- **Tier**: an epic with tier 2 files says so, because its pull request runs the full
  verification.
- **In flight**: cards with an open pull request. The epic adopts the card; once the card
  is a sub-issue, the pull request's `Closes #<card>` links it to the epic with no edit.
  **Never edit someone else's pull request.**
- **Check every group against open pull requests outside it**: `gh pr list --state open
  --limit 1000 --json number,title,files` and compare files with the territory. An open draft that
  touches the territory is a conflict the team must know about before the epic starts.

Then the rest:

- **Board drift**: cards closed but still staged, cards whose stage lags an open pull
  request, two stage fields that disagree. Report it; do not fix it.
- **Single cards** stay single unless the team wants one-card epics. A card with no file
  evidence needs its spec, not an epic.

### 4. Present — a decision, so stop

Show one table for each proposed epic:

| Epic | Cards | Open PRs | Territory | Hot lanes | Tier | Why these belong together |
|---|---|---|---|---|---|---|

Then the drift list, the unplaced cards, and the conflicts with open pull requests outside
the epics. Recommend the **first epic for a proof run**: ready cards, no open pull request,
narrow territory, no hot lane, tier 1. Ask the team to approve, edit or drop each epic.
**A recommendation is never a default.**

**A dry run ends here.** Save the proposal where the user asks, outside the repository
unless they say otherwise.

### 5. Write — after approval, one approval for all of it

These are `shared-change` actions. List every write, then ask once:

**Every write reads first and skips what exists**, so a second run is safe: an open issue
with the epic label and the same title is the epic; a card with a parent is linked.

1. **Create each epic issue** with the body from `templates-github.md` §2 — goal, done means,
   territory, and a state block with `"lease": null` — and the epic label:
   `gh issue create -R <repo> --title "<epic title>" --label <label> --body-file <file>`.
2. **Link each card as a sub-issue**. A card has one parent at most; when a card already has
   one, skip it and report it.
   ```sh
   P=$(gh issue view <epic> -R <repo> --json id --jq .id)
   C=$(gh issue view <card> -R <repo> --json id --jq .id)
   gh api graphql -f query='mutation($p:ID!,$c:ID!){addSubIssue(input:{issueId:$p,subIssueId:$c}){issue{number}}}' -f p=$P -f c=$C
   ```
3. **Add each epic to the board**: `gh project item-add <n> --owner <owner> --url <epic url>`.
   Set fields only when the team asked for it; read the field and option ids from
   `gh project field-list <n> --owner <owner> --format json`.
4. **Lint each epic**: `node .github/flow/flow-check.mjs lint <epic>` when the check is
   installed.

Stop at the first write that fails, and report what was written and what was not.
**Do not change any card's body, stage, labels or assignee.** The cards keep their history.

### 6. Hand off

Report the epics with their links, the cards linked, and the cards skipped. The next step
is `/flow:turn-flywheel <epic>` on the proof-run epic. Before the team switches more
epics on, measure the proof run against the backlog's baseline: merged pull requests per
week, the time from ready to merged, and comments per card.

## Behavior rules

- **Read-only until step 5's approval.** A dry run writes nothing to GitHub.
- **Never fabricate evidence.** A territory comes from files a spec names, a closing pull
  request changed, or a symbol resolved in the checkout. Say which.
- **Big pull requests are not evidence.** The helper ignores pull requests over
  `maxPrFiles` files, and pull requests whose titles match `bigPrTitlePatterns`; they bundle
  other work and touch everything.
- **Name the customer nowhere in the plugin**, and keep issue text out of the plugin's
  repository.
- **The proposal is for the team.** Write it in plain words; write epic bodies in
  Simplified Technical English (`../../reference/writing-style.md`).
