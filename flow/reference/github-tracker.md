# The GitHub tracker: the state block, the lease, and the config file

flow keeps its status in files by default. **The GitHub tracker** keeps it in GitHub
instead; `.github/flow.json` with `"tracker": "github"` turns it on. The plan — requirements,
design docs, ADRs, the handbook — stays in files under both trackers.

`create-flywheel`, `adopt-backlog`, `move-to-github`, `turn-flywheel` and one Action read these formats. This
file defines them once. A change here is a change to all of them: sweep `skills/` and
`skills/create-flywheel/actions/` in the same commit.

## Where state lives

| Concept | Home | Who writes it |
|---|---|---|
| Epic (a workstream) | An open issue with the epic label (`flow:epic` by default) and real sub-issues | `/flow:create-flywheel` from a blueprint, `/flow:adopt-backlog` from existing issues, `/flow:move-to-github` from a files-tracker flywheel, or a person |
| Story (a unit) | A sub-issue of the epic. After a blueprint is published, the issue is canonical; the epic file keeps the frozen spec and a `Published:` map line | The same |
| Phase and its gate | A milestone; the gate is a `- [ ]` checklist in its description | `/flow:create-flywheel`; a session ticks a clause only with its evidence |
| Dependency | A native blocked-by link between two issues | `/flow:create-flywheel` from `plan/dependencies.md`, or a person |
| Requirement status | **Derived, never written**: the states of the story issues that name the requirement id (`Requirements: FR-…`) | Nobody; read it with the search and filter in `create-flywheel/github.md` step 6 |
| Epic spec (goal, acceptance criteria, Rejected lines) | The epic issue body, **above** the state block | A person, or a session with a dated amendment |
| Session state (the pointer) | The **state block**, at the bottom of the epic issue body | The session that holds the lease, at every close |
| Lease (who works which files) | The JSON part of the state block | The session that takes it |
| Unit status (one card) | The sub-issue's state and the Project stage field | The session, by the field map |
| Rank, views, lane | Project fields | People, and the session through the field map only |
| Standing knowledge | `docs/HANDBOOK.md` in the repo, capped | The session at close |

**The state block is canonical for the lease.** The Project `lease` field, when the field
map names one, is a mirror for board views. The check reads the issue body, because the
default Actions token can read issues and cannot read an organization's Projects.

**Comments are not state.** A session reads the state block and the epic spec. It does not
read the comment thread to orient. A comment holds a question for a person, a person's
answer, or a link to evidence.

## The state block

The block sits at the end of the epic issue body, between two markers. Each marker occurs
exactly once.

````markdown
<!-- flow:state -->
### Session state

**Goal:** #42, then #43: the invoice totals and the upload choice.

**Needs a human:**
- (since 2026-12-12) Does #42 read totals from the new pricing service in #57? Options: (1) wait for #57 to merge, costs a day; (2) build against the current service, costs a rework if #57 changes the shape. Recommendation: (2), because #57 is a draft with no review.

**Operational state:** branch `flow/e-40-invoices`, PR #61 (draft, pushed).

**Baseline:** `npm run test:unit` exit 0, 1 204 tests, 2026-12-12.

**Last close:** 2026-12-12.

**Choices the loop took:** (none)

```json
{
  "flowState": 1,
  "lease": {
    "holder": "claude:builder-1",
    "territory": ["src/invoices/**", "test/invoices/**"],
    "hot": [],
    "expires": "2026-12-13T18:00:00Z"
  }
}
```
<!-- /flow:state -->
````

**The prose sections** are the pointer from the file-based flywheel, with the same rules:
the goal, the human's decision queue (each entry a choice with its `since` date), the
operational state (branch and PR in flight, never a commit count or a SHA), the
baseline, the date of the last close, and the choices a loop session took. A session
reads comments by people newer than the last close, because they hold answers to the
queue; it reads no other comment to orient. A session rewrites every section at close.

**The JSON part** is the one fenced `json` block inside the markers. Fields:

| Field | Type | Meaning |
|---|---|---|
| `flowState` | `1` | Format version. |
| `lease` | object or `null` | `null` when no session works the epic. |
| `lease.holder` | string | The agent or person that works the epic, as `<tool>:<name>`. |
| `lease.territory` | array of globs | The files this epic may change. Globs are relative to the repository root. |
| `lease.hot` | array of lane names | The hot-file lanes this epic holds, from the config. At most one epic holds a lane. |
| `lease.expires` | ISO 8601 time, UTC | After this time the lease is void. A session renews the lease when it opens and at every push. |

**The block is capped** at `stateBlockMaxBytes` from the config (6 000 bytes by default).
To add text, remove as much as you add. The check enforces the cap.

## Glob rules

- `**` matches any characters, slashes included. `*` matches any characters except a slash.
  `?` matches one character except a slash. Every other character is literal.
- A glob with no wildcard names one file. The lint warns about a glob that matches no
  tracked file, unless it names a file the epic creates.
- **Two territories overlap** when one tracked file matches both, or when the fixed prefix of
  one (the text before its first wildcard) starts with the fixed prefix of the other, and
  the shorter one has a wildcard. The second test catches files that do not exist yet.

## A lease is active when

the epic issue is open, its state block parses, `lease` is not `null`, and **either**
`expires` is in the future **or** an open pull request belongs to the epic (see **The PR link**).
Unmerged work keeps its files: the pull request waits days for review and merge, and the
lease must not lapse under it. The pin protects the territory from other epics only. A
later session on the same epic may take over a lease whose `expires` has passed.

**An expired lease with no open pull request is void**: the check ignores it, and a
session may take the territory after it says so on the epic.

**Two leases written at the same moment** can overlap. The lint fails on an overlap. **The
epic with the higher number yields**: its session shrinks or releases its lease.

## The PR link

**A pull request finds its epic through GitHub's own links**: it closes a unit with a
closing keyword (`Closes #42`), and the unit's parent issue is the epic. No extra line is
needed. **`Epic: #123` on a line of its own is an optional override**, for a pull request
that closes no unit. When the line and the links disagree, or the closed units belong to two
epics, the check fails: one pull request serves one epic.

**GitHub reads closing keywords only on a pull request into the default branch.** A pull
request into another branch — a stacked pull request, a release or merge branch — has no
closed units, so it needs the `Epic: #<n>` line.

**A pull request with no epic is still checked**: it fails when it changes a file in an
active territory or a held hot-file lane. A missing epic is a warning, or an error when
`requireEpic` is `true`. A pull request whose files are all tier 0 needs no epic. **Tier 0
waives the epic, not a lease**: a tier 0 file in another epic's territory, or in a held lane,
fails like any other.

## The config file: `.github/flow.json`

```json
{
  "version": 1,
  "tracker": "github",
  "epicLabel": "flow:epic",
  "project": {
    "owner": "<org or user>",
    "number": 0,
    "fields": {
      "stage": "Status",
      "rank": null,
      "lease": null,
      "row": null
    },
    "stageValues": {
      "ready": ["Todo"],
      "building": "In Progress",
      "review": null,
      "done": "Done"
    },
    "labelMirror": null
  },
  "leaseHours": 24,
  "maxLanesPerBatch": 3,
  "stateBlockMaxBytes": 6000,
  "strictTerritory": false,
  "requireEpic": false,
  "hotFiles": [
    { "lane": "lockfile", "globs": ["package-lock.json", "pnpm-lock.yaml"] }
  ],
  "tiers": {
    "0": ["docs/**", "*.md"],
    "2": []
  },
  "adopt": {},
  "verify": {
    "fast": null,
    "full": null,
    "mode": "per-pr",
    "verifiedBranch": "verified",
    "batchEvery": "0 */2 * * *"
  }
}
```

| Key | Meaning |
|---|---|
| `tracker` | `"github"`. Without it, flow uses the files tracker. |
| `epicLabel` | The label that marks an epic issue. |
| `project.fields` | The field map: the name of the Project field for each concept, or `null` when the board has none. The skills never assume a field name. |
| `project.stageValues` | The option of the stage field for each state. `ready` is a list, because a board can have more than one ready option. `null` means "do not set". |
| `project.labelMirror` | `null`, or a prefix such as `"stage: "`. When it is set, a session writes the label `<prefix><stage option>` beside the field, one way only. |
| `leaseHours` | The lifetime of a new or renewed lease. |
| `maxLanesPerBatch` | The most lanes one session builds at once. |
| `strictTerritory` | `true`: a PR fails when it changes a file outside its own lease. `false`: the check warns. |
| `requireEpic` | `true`: a PR with tier 1 or 2 files fails when it has no epic — it closes no unit of an epic and has no `Epic:` line. The default for a greenfield repository. `false` (the default for a brownfield repository): the check warns, and still fails a PR that enters a lease or a held lane. |
| `hotFiles` | Files that most changes touch. Each lane has one writer at a time, and no territory may claim them. |
| `tiers` | Globs for tier 0 (no epic needed) and tier 2 (full per-PR verification). Every other file is tier 1. |
| `verify.fast` | The command a session runs before it pushes. |
| `verify.full` | The slow suite. `null` when the project has none. |
| `verify.mode` | `per-pr` (default): every PR runs `full` before merge. `queue`: GitHub's merge queue tests queued PRs together on top of the main branch and merges only what passes; the check workflow reports on `merge_group`. `batch` (advanced, when `full` is too slow even for a queue): tier 0 and 1 merge on `fast`, and the verify job runs `full` on the main branch and advances `verifiedBranch` on green. |
| `verify.verifiedBranch` | The branch that only ever holds verified commits. Deploys read from it in `batch` mode. |
| `verify.batchEvery` | The cron schedule of the verify job in `batch` mode. |
| `adopt` | How `/flow:adopt-backlog` reads the backlog. Optional; see below. |

## The `adopt` section

The defaults follow GitHub's own links and phrasing that open-source projects widely use.
**A team adds its own conventions here; the plugin never asks a team to change them.** Each
pattern is a regular expression, matched without regard to case; its first capture group is
an issue number.

| Key | Default | Meaning |
|---|---|---|
| `titleParentPatterns` | `\b(?:part\|sub-?issue) of #(\d+)` | A title that names the card's parent. GitHub's real parent link always counts too. |
| `bodyParentPatterns` | a line `Part of #N`, `Tracked in #N`, `Tracked by #N` or `Parent: #N` | A body line that names the card's parent. |
| `scopeEndPatterns` | `out of scope`, `non-goals`, `must not touch`, `do not touch` | Where a spec starts to list what the card must not change. Paths after it are not evidence. |
| `bigPrTitlePatterns` | none | Titles of pull requests that bundle other pull requests, such as a release or merge train. They are not evidence. |
| `maxPrFiles` | `40` | A pull request with more files is not evidence. |
| `bundleDirs` | `packages`, `apps`, `libs`, `services`, `modules`, `components` | A directory under one of these is one component, and its territory is `<dir>/**`. |
| `noLink` | `.github/**` | Files that never join two cards. |
| `hotThreshold` | `5` | A component that this many cards touch is a hot-lane candidate. |
| `chainLimit` | `8` | A group of several families is flagged CHAINED when it holds more cards than this, or more than 3 families. One family is one epic, however large. |
| `maxFilesPerSymbol` | `6` | A name in a card that more files share is not evidence. |
| `umbrellaPrLimit` | `5` | A card with sub-issues, or with more linked pull requests, is an umbrella: an existing epic, not a unit. Its files join no cards. |

**Only strong evidence joins two cards**: a parent link, a path the spec names, the item the
title names, and the files of a pull request that closes the card. A name in the body and a
pull request that only mentions the card add to the territory; they join nothing. Pull
requests from another repository (a fork) are not evidence.

An example for a team whose follow-up cards are titled `[#123] …`, and whose release bot
opens "Version Packages" pull requests that bundle many changes:

```json
"adopt": {
  "titleParentPatterns": ["^\\s*\\[#(\\d+)\\]", "\\b(?:part|sub-?issue) of #(\\d+)"],
  "bigPrTitlePatterns": ["^version packages\\b"]
}
```

A key that the section sets replaces the default for that key.
