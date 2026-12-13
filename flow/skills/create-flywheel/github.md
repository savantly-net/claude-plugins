# create-flywheel — the GitHub tracker

**Read this file only when step 0 of `SKILL.md` chose the GitHub tracker.** It replaces
steps 1 to 4 of `SKILL.md`; the behavior rules there still apply, read for this tracker:
the board is the tracker, so the rule against installing a tracker forbids only a second
board.

The files tracker keeps the flywheel's state in files. That works for one developer or a
few workstreams. For a swarm of agents on one repository, every session edits the same few
files — the status table, the pointer index — and those files become the worst conflict
spots in the repo. **The GitHub tracker keeps flow's discipline and moves the state to
GitHub**, where each issue and each Project field is separate and never merge-conflicts.
The plan — spec, design docs, ADRs, the handbook — stays in files.

**The formats are defined once, in `../../reference/github-tracker.md`.** Read it before
you write anything. This skill writes the config file and the check it describes.

| flow (files) | flow (GitHub tracker) |
|---|---|
| A workstream and its `NEXT_SESSION.md` | An **epic issue** with sub-issues; its **state block** is the pointer |
| A story in `plan/epics/` | A **sub-issue** of its epic. After publishing, the issue is canonical |
| `STATUS.md` story lines | Sub-issue state and the Project's stage field |
| `STATUS.md` phases and gates | **Milestones**: one per phase; the gate is a checklist in its description |
| Requirement Status columns | **Derived**: each story issue names its FR/NFR ids; a requirement's status is read from its stories |
| `plan/dependencies.md` | Native **blocked-by** links between issues |
| The root index | The list of open epics (`gh issue list --label flow:epic`) and a Project view |
| "Files do not overlap" inside one batch | A **lease**: one epic owns its territory until the lease expires; an Action enforces it |
| Shared files in one lane | **Hot-file lanes**: one writer at a time, across the whole repository |
| `docs/HANDBOOK.md`, `docs/limits.json` | The same, in the repository |

## What this skill installs

**The person types `/flow:create-flywheel` and answers questions. The session does every
step.** The files to copy sit in this skill's base directory (the directory this `SKILL.md`
was loaded from), under `actions/`. The one command a person may need is the scope grant
for `gh`, given as a single `!` line.

| Path | What | Notes |
|---|---|---|
| `.github/flow.json` | The config: field map, hot-file lanes, tiers, verify commands | Format in the reference |
| `.github/flow/flow-check.mjs` | The check: PR leases, hot lanes, state-block lint; also a CLI for sessions | Copied from `actions/` beside this file, unchanged |
| `.github/workflows/flow.yml` | Runs the check on pull requests and epic edits | From `actions/flow-check.yml`; replace `flow:epic` when the label differs |
| `.github/workflows/flow-verify.yml` | Batch verify, only when `verify.mode` is `batch` | From `actions/flow-verify.yml`; the team fills in the setup steps |
| The pull request template | Adds the deploy-impact and `Closes #<unit>` prompts | Use the path the repository already has, in any case (`.github/PULL_REQUEST_TEMPLATE.md`, `docs/…`); append to it; never replace it |
| `docs/HANDBOOK.md`, `docs/limits.json`, the cap check | Standing knowledge and its caps | `templates-github.md` §3 and §4 |
| `AGENTS.md` (or `CLAUDE.md`) | The session protocol section | `templates-github.md` §1 — the load-bearing step |

On GitHub, after one approval (see step 5): the epic label, any Project field the field
map needs and the board lacks, and a board when the repository has none. **Nothing else.** Epics come from step 6, when a blueprint
exists, or from `/flow:adopt-backlog`, when the repository already has issues.

## Process

### 1. Read the repository and the board — read-only

**Already installed** (`.github/flow.json` names the GitHub tracker) → steps 2 to 5 are
done: skip them, and go to step 6 to publish the plan the argument names. A check script
or workflow older than the plugin's is `/flow:upgrade-flywheel`'s job; name it, never
overwrite it here. Step 1's backlog read is not needed for a publish.

**Locate first.** The repository is the current one's `origin` remote. **No remote** → ask
which GitHub repository holds the project; creating one is the developer's step. The plan
is `requirements/` and `plan/` at the root, under `docs/`, or under `projects/<name>/`; when
it exists, step 6 publishes it. Confirm the repository, the plan's path and the tracker in
one message.

Run these at the same time:

- `gh repo view <repo> --json name,defaultBranchRef,visibility` and the default branch's CI
  (`.github/workflows/`).
- `AGENTS.md`, `CLAUDE.md`, `docs/HANDBOOK.md`, and the pull request template —
  `git ls-files | grep -i pull_request_template`, because its case varies.
- **The backlog**, when the repository has open issues: run `adopt-backlog`'s helper
  `gather` and `propose` now, read-only, into a scratch directory. Step 3 reads its hot-lane
  candidates and title forms, and `/flow:adopt-backlog` reuses the output.
- **The repository's own rules for agents** in `AGENTS.md` (for example "no emojis", "do not
  write PR descriptions"). They govern style. The flywheel's required content — the deploy
  impact and `Closes #<unit>` in a pull request — stays; say so when a rule conflicts.
- The boards: `gh project list --owner <owner>` and, for each open board,
  `gh project field-list <n> --owner <owner> --format json`. **This needs the `read:project`
  scope.** When it fails, say so and give the user the one line they type:
  `! gh auth refresh -h github.com -s read:project,project`. **This scope grant is the only
  command a person ever types in this skill.**
- Labels: `gh label list -R <repo> --limit 300`. A team that keeps status in labels
  (`stage: …`) needs the label mirror, one way only.

**No board** (a greenfield repository) → propose one in step 5's approval. A new board
already has a `Status` field with Todo, In Progress and Done: map `ready` to Todo, `building`
to In Progress, `done` to Done, and `review` to `null`. Do not rename its options. **Several boards** → a board is
the tracker only when it holds most of the open issues; a topic board is not.

**Report what you found before you propose anything**: which board is live (most items,
most recent update), its fields and their options, the labels that carry status, and any
field that already looks like a flow concept — a lease, a rank, a parent, a requirement
row. **An existing field that is empty is a finding**: someone designed it and never used
it. Ask what it was meant for before you map a concept onto it.

### 2. Map the concepts onto the board — a decision, so ask

Propose the field map with your reasons, and let the user confirm or edit it:

| Concept | Look for | When the board lacks it |
|---|---|---|
| `stage` | The single-select field the team moves cards through | Required. Use `Status`. |
| `stageValues` | Its options for ready, building, review, done | `ready` may hold several options |
| `rank` | A number field the team orders by | Optional; `null` |
| `lease` | A text field, as a mirror for views | Optional; propose creating `Lease` |
| `row` | A requirement id field | Optional; `null` |

**Never rename, delete or repurpose a field or an option.** The board belongs to the team.
**Never create a second board** when one is live. When two stage fields exist (an old one
and a new one), name both and ask which is canonical.

### 3. Agree the rules — decisions, so ask, with a proposal for each

Present these together, each with a recommendation:

- **Hot-file lanes.** Propose lanes from the files that most changes touch: lockfiles, the
  database schema and its migrations, permission catalogs, policy registries, generated
  manifests. Measure it: `git log --since=60.days --name-only --format= | sort | uniq -c |
  sort -rn | head -40` on the default branch. When the history is short (a fresh import),
  use the helper's hot-lane candidates and the generated and lock files by name. When the
  team already serializes a kind of file by hand, that is a lane. **A lane glob claims
  everything under its fixed prefix**: `crates/*/src/generated/**` claims all of `crates/`.
  Write each lane as exact paths or globs whose wildcard comes late, and run `check overlap`
  with a typical territory before you commit the config.
- **Tiers.** Tier 0 (no epic needed): docs — `docs/**`, the Markdown files at the root, and
  the plan's directories (`requirements/**`, `plan/**`, or `projects/*/…`).
  **Never `**/*.md` in a repository that keeps test fixtures or source in Markdown**: count
  what each tier 0 glob matches with `git ls-files`. Tier 2 (full verification on every PR): the
  changes the team already reviews hardest — guards, money, access, workflows. Everything
  else is tier 1.
- **Verify.** `fast`: the command a session runs before it pushes. `full`: the slow suite.
  **Measure `full` first** — its time on the last ten runs, and the environments it needs —
  and the merges a day. Then propose a `mode`, in this order:
  - **`per-pr`** (the default): every pull request runs `full` before it merges. It keeps
    the team's current gate — or, when the repository has no CI, `verify.fast` and
    `verify.full` are run by sessions only; say so.
  - **`queue`** (recommended when `full` is slow or merges collide): GitHub's merge queue.
    It tests queued pull requests together on top of the main branch and merges only what
    passes, so the main branch stays green. It needs the team's CI workflows to run on
    `merge_group` as well as `pull_request` — add the trigger in step 4 — and a ruleset with
    the merge queue rule (step 5). **GitHub offers it only on organization repositories,
    and on private ones only on some plans**: try it, and when the rule is refused, say so
    and propose `per-pr`.
  - **`batch`** (advanced): tier 0 and 1 merge on `fast`; `flow-verify.yml` runs `full` on
    the main branch on a schedule and moves `verifiedBranch` forward on green, and deploys
    read only from that branch. **Propose it only when the measurement rules out `queue`** —
    `full` takes hours, or needs environments too scarce to run it per queue group. Name its
    costs when you propose it: the main branch can be red for hours, someone must find and
    revert the culprit, the deploy must read from `verifiedBranch`, and a rule that requires
    tests before a merge (an audit control) no longer holds. **It is the team's decision,
    never a default.** When the slow suite runs on a pool of environments, `full` is the
    command that reserves one, runs, and releases it.
- **Lease hours** (24 by default) and **lanes per batch** (3).
- **`requireEpic`**. On a greenfield repository, propose `true`: there are no pull requests
  from before the flywheel. On a brownfield repository, propose `false`: a pull request with no
  epic gets a warning, and still fails when it enters a lease or a held lane. The team turns
  it on after the open pull requests from before the flywheel have drained.
- **The `adopt` patterns.** Keep the defaults unless the team's own backlog shows another
  convention: a slice-title form, a word for bundled pull requests, a framework's component
  folders. Propose those from the data, as additions to the config. **Never ask a team to
  rename issues or change how it links them** — the plugin reads the team's conventions; it
  does not set them.
- **Action classes** (`templates-github.md` §1): `run`, `ask` or `human` for each. Propose `run`
  for `tracker` — a session's writes to its own epic's state block, its sub-issues' stage
  and its lease — because the protocol cannot work if every close asks.

### 4. Write the files — locally, on a branch

Create a branch, write every file in the table above, and run the cap check and
`node --check .github/flow/flow-check.mjs`. **Measure the cap check before you trust
it**: append 1 000 bytes to a capped file, run it, read the failure, revert.

- **`AGENTS.md` is someone's decisions.** Append the protocol section; never restyle or
  shorten the existing text. When the file is long (over ~20 KB), say so with its size and
  offer, as a separate decision, to move standing knowledge into `docs/HANDBOOK.md`. Every
  agent reads `AGENTS.md` at every start, so its size is a cost on every session.
- **The check runs from the base branch**, so a pull request cannot change its own check.
- **Agents that do not run Claude Code skills** read `AGENTS.md` and meet the Action. The
  protocol section therefore says how to take a lease by hand: edit the JSON in the state
  block, after `node .github/flow/flow-check.mjs overlap <globs>` shows no overlap.

### 5. The GitHub writes — one approval for all of them

These are `shared-change` actions. Collect them and ask once, listing each one. **Read
before each write and skip what exists**, so a second run is safe: `gh label list`, `gh
project list`, `gh project field-list`.

- **No board**: `gh project create --owner <owner> --title "<repo name>" --format json`
  (its `number` goes into `project.number` in the config, in a second commit on the same
  branch), then `gh project link <n> --owner <owner> --repo <repo>`.
- **`queue` mode**: a ruleset on the default branch with the merge queue rule — `gh api -X
  POST repos/<repo>/rulesets --input <file>`, with `{"name":"merge queue","target":"branch",
  "enforcement":"active","conditions":{"ref_name":{"include":["~DEFAULT_BRANCH"],"exclude":[]}},
  "rules":[{"type":"merge_queue","parameters":{"merge_method":"SQUASH",
  "grouping_strategy":"ALLGREEN","max_entries_to_build":5,"min_entries_to_merge":1,
  "max_entries_to_merge":5,"min_entries_to_merge_wait_minutes":5,
  "check_response_timeout_minutes":60}}]}` — plus the team's required checks, when it has
  none yet. This changes how everyone merges: it needs an admin, and it is the team's
  decision. **"Invalid rule 'merge_queue'" means the plan does not offer it.** The required
  checks must report on `merge_group` — the flow check does; add the trigger to each of the
  team's required workflows, or the queue waits until the timeout and drops the pull request.
- `gh label create flow:epic --color 5319E7 --description "flow epic: a workstream with a state block" -R <repo>`
- `gh project field-create <n> --owner <owner> --name Lease --data-type TEXT`, for each
  field the map needs and the board lacks.

Then open the pull request for the files. Its body states the deploy impact: "Adds a
non-required check and a config file", and names every existing file it changes (the
test command that runs the cap check, the template). **Do not make the check required**;
that is the team's step, after they have watched it on real pull requests.

### 6. Publish the blueprint — when `plan/` exists

A blueprint from `/flow:create-blueprint` becomes the tracker's content. **Plan it, show
it, then write it after one approval** (`shared-change`). Read `plan/phases.md`,
`plan/epics/*.md` and `plan/dependencies.md`, and present a table: each milestone, each
epic with its stories, and each blocked-by link. **Check the plan against the open epics**
first: a story whose title or files repeat an open unit is a finding for the table, not a
reason to skip it. Then, in this order:

**What the plan does not say is a proposal in the table, not a guess.** Which phase each
epic belongs to (from `plan/phases.md`; when it names none, propose one), each milestone's
title (the phase heading), how a gate splits into clauses (one clause per sentence, in the
author's words), and each epic's **Goal** and **Done means** (the epic file's opening text,
or one sentence that sums its stories; **Goal** names the first story by its heading, and the
first session replaces it with its number). Titles are the epic and story headings,
unchanged. A story's body is its text under the heading, or its acceptance criteria alone
when it has none; its milestone is its epic's. Publish only the edges the plan writes as
lines — a critical path is a summary, not an edge.

**A rerun asks again only when it would create something.** When everything exists, it
reports that and writes nothing.

**Every write reads first and skips what exists**, and every created number goes into the
map at once — so a run that fails halfway, run again, creates only what is missing. Use
the REST lists, not search: search lags by minutes.

1. **The map file**: `plan/published.json` beside the plan, `{"milestones":{"<phase>":<n>},
   "epics":{"<epic file name>":<n>},"stories":{"<epic file name>#<story heading>":<n>},
   "spikes":{"<spike title>":<n>}}`. `/flow:move-to-github` adds `infra` and `postMvp`, in the same form.
   Read it first — from disk, then from the default branch and the open publish branch.
   Write it to disk after **every** create, before the next call. At the end, commit it with
   the `Published:` lines on a branch `flow/publish-<plan name>` (or the install branch, when
   the install is in the same run) and open one pull request. The plan's directory is tier 0,
   so that pull request needs no epic; add it to tier 0 when it is not.
2. **Milestones**: one per phase. Exists? `gh api "repos/<repo>/milestones?state=all" --paginate` (quote the URL),
   match the title. Else `gh api repos/<repo>/milestones -f title="<phase>" -f
   description="<gate checklist>"`. The gate's clauses are a `- [ ]` list; a 👤 clause keeps
   its 👤.
3. **Epics**: one issue per epic file, with the body from `templates-github.md` §2, the label
   `flow:epic`, and the phase's milestone. The **Territory** comes from the epic's design
   docs; when they name no files, write `none yet` — the first session proposes it. **No
   requirement ids in an epic body**: they belong to its stories. **Every issue this step
   creates ends its body with its source key** — `<!-- flow:source <map key> -->`, the key it
   has in the map — because titles repeat: two epics can each hold a story called "Add
   tests". Exists? the map, then
   `gh api "repos/<repo>/issues?milestone=<n>&state=all&per_page=100" --paginate`, match the
   source key in the body — never the title alone. Else `gh issue create -R <repo> --title … --label flow:epic --milestone
   "<title>" --body-file <file>`.
4. **Stories**: one issue per story, found and created the same way. The body is the story
   text, its acceptance criteria as a `- [ ]` list, and a line `Requirements: FR-…, NFR-…`.
   **Spikes** (`plan/spikes.md`) are units too, or the stories they block have nothing to
   wait on: one issue per spike, titled `Spike: <title>`, its body the question, the
   approach and the success criteria, with the milestone of the earliest phase it blocks. It
   is a sub-issue of the first epic it blocks (a spike that blocks no epic: of the first
   epic of the first phase). Each story or epic it blocks gets a blocked-by link to it in
   step 5. A decision spike's body says `Needs a human:` and the choice.
5. **Links**: get each issue's node id with `gh issue view <n> -R <repo> --json id --jq .id`.
   Read what is linked first: `gh api graphql -f query='{repository(owner:"<o>",name:"<r>"){issue(number:<n>){subIssues(first:100){nodes{number}} blockedBy(first:50){nodes{number}}}}}'`.
   Then, for each link that is missing:
   - sub-issue: `gh api graphql -f query='mutation($p:ID!,$c:ID!){addSubIssue(input:{issueId:$p,subIssueId:$c}){issue{number}}}' -f p=<epic id> -f c=<story id>`
   - blocked-by: `gh api graphql -f query='mutation($b:ID!,$k:ID!){addBlockedBy(input:{issueId:$b,blockingIssueId:$k}){clientMutationId}}' -f b=<blocked id> -f k=<blocking id>`
   Publish each edge of `plan/dependencies.md` between stories, and each `Dependencies:`
   line of an epic file as an edge between the epic issues. **A story depends on another
   only when it reads, calls or extends what the other builds**; publish the edges the
   blueprint wrote, and invent none.
6. **The board**: `gh project item-add <n> --owner <owner> --url <issue url> --format json`
   for each epic and story that is not on it, then set the stage to the `ready` option **only
   on the items this run added** — a card already on the board may have been moved by a
   person: `gh project item-edit --id <item id> --project-id <project id> --field-id
   <stage field id> --single-select-option-id <option id>` (the ids come from `gh project
   view <n> --owner <owner> --format json` and `gh project field-list`).
7. **The map back**: in each epic file, under its title, write
   `Published: #<epic>; stories #<a>, #<b>, …` — or correct the line that exists — on the
   branch of step 1. **From now on the
   issue is the story**: the file keeps the frozen spec and the map. Edits happen on GitHub.

Report what was created and what existed. A story added to the blueprint later is published
the same way.

**Requirement status is derived, never written.** To say where a requirement stands, list
the story issues that cite its id:
`gh issue list -R <repo> --state all --search "<id> -label:flow:epic" --json number,state,body --jq '[.[]|select(.body|test("(?m)^Requirements:(.*[ ,])?<id>([ ,.]|$)"))|{number,state}]'`
— search alone is not enough: it splits `FR-101` into two words, so it also returns a story
that cites `FR-102` and `NFR-101`. The filter keeps only an exact id on the `Requirements:`
line. The requirement files carry no Status column under
this tracker.

### 7. Hand off

Summarize what was installed and what was not, then name one skill:

- **A blueprint was published** → `/flow:turn-flywheel`. It opens the first epic that
  nothing blocks.
- **The repository has issues and no blueprint** → `/flow:adopt-backlog`. It proposes
  epics from the existing issues, read-only, and writes them only after the team approves.
- **Both** → `/flow:adopt-backlog` for the backlog, then the blueprint's new work goes
  through step 6 again.

**Never hand the person a command to run**, apart from the scope grant in step 1; when a
step needs one, the session runs it.

## Behavior rules

- **Read-only until step 4, and nothing on GitHub until step 5's approval.**
- **Never overwrite a file without asking.** Reconcile an existing handbook, template or
  protocol section; offer a merge.
- **Never fabricate a mapping.** A concept with no field is `null`, and the skills handle
  `null`.
- **Write every installed file in Simplified Technical English** — `../../reference/writing-style.md`.
  Existing text is not restyled.
- **Name no customer or project in the plugin.** The config file holds the project's facts.
- **Do not install a second tracker.** The board is the tracker; the state block is the
  pointer; the repository holds standing knowledge.
