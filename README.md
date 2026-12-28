# Savantly Claude Code Plugins

Open-source Claude Code plugins from [Savantly](https://savantly.net). We built them for our own team and use them on client and internal projects.

Currently one plugin: **`flow`** — the spec-to-shipped workflow, nine skills that hand off to each other. They plan the requirements, scope and architecture before any code gets written, then carry the design decisions from one session to the next, so a project stays well architected as it gets large. Status lives in files by default, or in GitHub — issues, milestones and a board — for a team or a swarm of agents that works from GitHub.

## Install

```
/plugin marketplace add savantly-net/claude-plugins
/plugin install flow@savantly
```

To give a whole project team the skills on clone, commit this to the project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "savantly": {
      "source": { "source": "github", "repo": "savantly-net/claude-plugins" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": { "flow@savantly": true }
}
```

## The pipeline

Alphabetical order in the `/` menu doesn't match the order you use these in. This is the order:

```
        new project                     existing codebase
             │                                 │
     /flow:create-spec                 /flow:analyze-fit
   idea → requirements,              idea → same, but graded
   architecture, ADRs                against the real code
             │                                 │
             └────────────┬────────────────────┘
                          ▼
               /flow:create-blueprint
          requirements → MVP scope, epics,
          designs, phases, dependencies
                          │
                          ▼
               /flow:create-flywheel
           plan → the dev process itself
        (installs it; run once per project)
                          │
                          ▼
                /flow:turn-flywheel
          open a session · do the work · close it
       (open it each session; it closes itself)
                          │
                          ▼
                /flow:loop-flywheel
        the same, session after session, each
        in a fresh subagent, until it needs you

               /flow:upgrade-flywheel
        brings an installed process up to the
       current plugin version (after an update)

               /flow:move-to-github
        moves a running files-tracker flywheel
          to the GitHub tracker, with its state
```

| Skill | Takes | Produces |
|---|---|---|
| `/flow:create-spec` | A charter, idea, or brief | `requirements/`, `architecture/`, ADRs |
| `/flow:analyze-fit` | A feature idea + the current codebase | The same, plus an impact map, a constraint check, and approach options — including "don't build this" |
| `/flow:create-blueprint` | Either of the above | `plan/` — MVP scope, epics, stories, designs, phases |
| `/flow:create-flywheel` | A plan, or an existing codebase | The tracked docs and the session protocol in `AGENTS.md` |
| `/flow:turn-flywheel` | A scaffolded project | An oriented session at the start — working on the next unit already, if only one is live — and a landed one at the end |
| `/flow:loop-flywheel` | A scaffolded project with a backlog | Session after session, each in a fresh subagent, until a decision needs you or nothing is left — then a report of what landed |
| `/flow:adopt-backlog` | An existing GitHub issue backlog (GitHub tracker) | Proposed epics: cards grouped by their parent links and the files they touch, with territory, hot lanes, open PRs and board drift. Read-only until the team approves; then epic issues with sub-issues |
| `/flow:upgrade-flywheel` | A project an earlier version scaffolded | The current protocol, caps and Action classes block, in one commit, with every project fact kept |
| `/flow:move-to-github` | A project that runs on the files tracker | The same project on the GitHub tracker: done stories as closed issues, open ones ready (in-progress first in their epic's goal), gates as milestones, each pointer as an epic's state block — checked for parity with the requirement tables before the switch, and switched in one pull request |

Each skill except `loop-flywheel` is interactive and stops for human review between phases. None of them estimate time or cost.

**Every file they write is in Simplified Technical English.** The rules live in `flow/reference/writing-style.md` — the enforceable core of ASD-STE100: one topic per sentence, 20/25-word limits, active voice with the actor named, one word per meaning, noun clusters of three or fewer, one obligation per requirement row, no vague quantities. The approved 900-word dictionary is not applied and the artifacts don't claim conformance. It governs generated files only: conversation stays normal prose, quoted material is reproduced verbatim, and an already-decided document is amended by appending — never restyled, because its wording is someone's decision.

## Using them

### Picking an entry point

One question: **does the code exist yet?**

- **No** — new product, new service, a greenfield rewrite → `/flow:create-spec`
- **Yes** — a feature, integration, or capability landing in something you already run → `/flow:analyze-fit`

Rule of thumb: if answering "should we build this?" makes you say *"well, it depends how X currently works"* — that's `analyze-fit`. It reads the actual code before it grades the idea, and "don't build this" is one of the outcomes it's allowed to reach.

### When to reach for each

| Skill | Reach for it when | Have ready | Run it |
|---|---|---|---|
| `create-spec` | A charter, RFP, or napkin idea needs to become something you can plan against | The source doc, or be ready to talk it through | Once per project |
| `analyze-fit` | Someone asks "can we add X?" and the honest answer needs the codebase | A description of the idea; run it **from the repo in question** | Once per feature idea |
| `create-blueprint` | Requirements are settled and you need scope, epics, and a build order | A directory with `requirements/` + `architecture/` | Once per project (again after a major re-scope) |
| `create-flywheel` | A plan is ready to be worked — or an existing project needs the process retrofitted | The plan directory, or just the repo | **Once per project, ever** — later versions arrive through `upgrade-flywheel` |
| `turn-flywheel` | You're sitting down to work | Nothing | **Once at the start — the close fires itself** |
| `loop-flywheel` | The backlog holds several units and you want them built without a `/clear` between each | A clean working tree | Whenever you would open several sessions in a row |
| `upgrade-flywheel` | The plugin updated and the project's `AGENTS.md` protocol lags behind it | A clean working tree | After a plugin update that changed the scaffold |
| `move-to-github` | A files-tracker project outgrows one owner per workstream: several agents, or a team that works from a board | No work in flight: no open flywheel pull request | Once, at a quiet point |

### What a run feels like

The first three are **long interactive sessions**, not one-shot generators. Each works through 7 phases, presents its output, and waits for you before moving on. Expect to actually participate — the phases where you push back are the ones that make the artifacts worth having.

- **Nothing is written until the end.** You can bail after any phase and lose only the conversation.
- **Technology choices are never finalized without you.** Anything unconfirmed is marked `PROPOSED`.
- **Vague input gets flagged, not filled in.** If the brief is thin, the skill says so rather than inventing acceptance criteria.
- **Type them explicitly.** These are heavy workflows — invoke them on purpose rather than letting them fire off a passing mention.

### A greenfield run

```
/flow:create-spec docs/charter.md          # → requirements/, architecture/, ADRs, open-questions.md
/flow:create-blueprint projects/thing/     # → plan/: MVP scope, epics, designs, phases
/flow:create-flywheel projects/thing/      # → STATUS.md, HANDBOOK, pointers, AGENTS.md protocol
/flow:turn-flywheel                        # → first session opens
```

### A feature on an existing codebase

```
cd the-repo
/flow:analyze-fit "let franchisees export their territory map as a PDF"
```

That alone may be the whole job — an impact map, a constraint check, and three approach options is often enough to decide. If it turns into real work:

```
/flow:create-blueprint docs/use-cases/territory-pdf-export/
/flow:turn-flywheel                        # the repo already has the flywheel installed
```

### The daily loop

Once a project is scaffolded, `turn-flywheel` is the only one you type regularly (or `loop-flywheel`, which runs it for you — see **Letting it run**):

```
/flow:turn-flywheel                # start of session: orient, verify, then start the next story — or stop for your pick
...ordinary engineering...
                                   # the close fires by itself when the story lands:
                                   # STATUS line, requirement rows, design amendments, rewrite the pointer
/clear                             # then wipe the context — the next turn must cold-start from the pointer
                                   # (or, when only you can act next, the close parks the workstream and names your action)
```

**It starts the work when there's nothing to pick.** If the pointer names one specific story, it's unblocked, nothing diverged, and its ACs are specific enough to build against, the session says what it's starting and starts. Stopping to ask about a single candidate spends your attention on a rubber stamp. It still stops — every time — for two live candidates, an open decision or spike, a divergence the verification turned up, or scope it would have to invent. `/flow:turn-flywheel ask` forces the propose-and-stop behavior on any run.

**When it stops, it stops with a choice.** Every stop — the pick between candidates, a divergence needing a disposition, an item going into the pointer's decision queue — comes as two or three named options, what each costs and unblocks, and a recommendation with its reasoning where there are grounds for one. It says plainly when there aren't. A recommendation is never a default: it won't start the recommended option while waiting on you.

**It closes itself.** The close isn't a command you have to remember: it fires when the story's ACs are met and the work is about to be committed (that commit carries the STATUS line and the requirement rows), when a blocker halts the work with nothing else startable, or when the context is materially consumed. One batch per session — one unit, or several live units whose files don't overlap, built in parallel lanes and committed one unit at a time — and after the close the session is over and doesn't reopen in the same context. `/flow:turn-flywheel close` still works when you want to land early.

**Close every session, including the ones where nothing landed.** A session that only discovered a blocker produces the most valuable pointer update available — and skipping the close is the single thing that degrades the whole system into three files nobody trusts.

**Then `/clear`.** This isn't just about keeping the context window lean, though it does that. The pointer only works if it is genuinely the thing the next session starts from. Carry a warm context across the boundary and the next turn quietly runs on remembered detail instead — so a pointer that is thin, stale, or wrong still *feels* fine, and you find out weeks later when someone else opens it cold. Clearing is what proves the pointer carries its own weight.

**Unless the next move is yours.** When no session can start anything and every remaining item needs a person — a 👤 check, an account, a step on hardware — the close *parks* the workstream: it names the one action that wakes it, and that action is the last line, not `/clear`. Before it parks, it looks for prep that makes your part smaller (screenshots for a check, a rehearsal of the steps, then one approval request for the steps it can take itself). Opening a parked workstream before you act gets a few-line report; telling it the action is done gets a short close that ticks the clause.

**Decisions stay yours; actions don't wait on you.** Every stop is one of three kinds. A *decision* — an architecture choice, a business rule, a contract, a requirement — always comes to you. An *action* that a decision already fixes runs by its class: your project's `AGENTS.md` maps each class (pushing a work branch, merging into a shared branch, publishing, changing a test environment, changing production, spending money) to `run`, `ask` or `human`. An unmapped class is `ask`: the session collects every step the work needs and asks you once, then runs them. Only a `human` action, or one the session measurably cannot reach, parks the workstream.

It also keeps the close honest in the other direction: if you can still see the whole session, it's tempting to skip the rejected option or the untested path because everything is obviously in your head. It won't be tomorrow.

### Letting it run

```
/flow:loop-flywheel                      # keep turning until it needs you
/flow:loop-flywheel billing max=3        # one workstream, three sessions at most
/flow:loop-flywheel do not push          # anything else is a limit every session gets
```

Your conversation becomes the runner. Each session runs in a new subagent, so it cold-starts from the pointer exactly as it would after `/clear`. When a session reaches a decision, the runner asks you and takes your answer back to that same session; it never answers for you. It stops when nothing is left to build, when only you can act next, or when a turn lands nothing.

### You don't have to run the whole pipeline

`analyze-fit` ending in "don't build this" is a successful run. `create-spec` without a blueprint is fine if the project isn't funded yet. The only skill that expects its predecessor's output on disk is `create-blueprint`, and it will tell you what's missing rather than guess.

## What the flywheel installs

Seven roles, one fact in one home:

| File | Holds |
|---|---|
| `requirements/*.md` | The spec, with a per-row Status column |
| `STATUS.md` | Phases, gates, spikes, infra, open decisions |
| `<workstream>/NEXT_SESSION.md` | Session state only — the goal, the decision queue, the baseline (branch and PR, never commit counts) |
| Root `NEXT_SESSION.md` | Index of active workstreams, one line each |
| `docs/HANDBOOK.md` | Standing knowledge — traps, conventions, how to run things |
| `docs/limits.json` | A byte cap for each tracked document, enforced by a test |
| `plan/epics/*.md` | Frozen spec + dated amendments |

## Working in parallel

The flywheel was originally extracted from a solo project. One change makes it safe for a team:

**One `NEXT_SESSION.md` per workstream, plus a root index.** The pointer is rewritten *wholesale* at every session close, which is the worst possible input to a git merge — so two developers must never share one. Separation comes from one pointer per stream.

**Pointers are committed. Never gitignore them.** It's tempting — they look like scratch state. But the pointer holds the *decision queue*, which is a queue a human is supposed to read, and an untracked pointer makes a handoff (vacation, review, someone picking up your stream) impossible at exactly the moment the accumulated context is worth the most.

## Where the reasoning lives

Git records what happened. Two things it can't record, and the close writes them where a reader already looks:

- **Rejected options** — work that was considered and refused leaves no commit and no diff. It goes into the design doc as a dated `Rejected:` line, under the section it constrains, because that's what the next session reads before taking the obvious approach.
- **What was NOT exercised** — the negative space around a story's testing. It goes into the pull request body beside the deploy impact, and into the commit message.

The reasoning for a requirement amendment goes into the PR body and the commit message that make it. `git blame` on the row finds the commit, and the PR survives a squash merge. A story with nothing rejected and nothing untested writes nothing extra.

Earlier versions wrote a `docs/history/<story-id>.md` narrative at every landing. Most of it repeated the STATUS line, the design doc and the PR, and it was rarely read — so it's gone. A project that already has one keeps it as a read-only record.

## The GitHub tracker

By default the flywheel keeps its status in files: `STATUS.md`, the pointer index, requirement tables. With one developer, or a few workstreams with one owner each, that works. With a swarm of agents, every session edits the same few files, and they become the worst conflict spots in the repo. **The GitHub tracker keeps the discipline and moves the status to GitHub**, where each issue and each field is separate. `/flow:create-flywheel` asks which tracker to use; the plan — requirements, design docs, ADRs, the handbook — stays in files either way.

| Files tracker | GitHub tracker |
|---|---|
| A workstream and its `NEXT_SESSION.md` | An **epic issue** (`flow:epic`) with sub-issues; a capped **state block** at the bottom of its body is the pointer |
| A story in `plan/epics/` | A **sub-issue**. After publishing, the issue is the story; the epic file keeps the frozen spec and a map line |
| `STATUS.md` phases and gates | **Milestones**; the gate is a checklist in the milestone description |
| `plan/dependencies.md` | Native **blocked-by** links |
| Requirement Status columns | **Derived** from the story issues that name the requirement id |
| One workstream per owner | A **lease**: the epic's files, its holder and an expiry. A PR check fails a pull request that changes another epic's leased files. It runs from the base branch with the default token, so it needs no secret |

- **Greenfield**: `create-spec` → `create-blueprint` → `create-flywheel` (GitHub tracker) publishes the blueprint: milestones, epics, stories and dependencies, in one approval. Publishing runs again without duplicates when the blueprint grows.
- **Brownfield with a backlog**: `create-flywheel` installs the config and the check without touching the board, then `/flow:adopt-backlog` groups the existing issues into epics. GitHub's own links do the wiring (`Closes #42`, sub-issues, `Part of #N`); a team's own conventions go in the config's `adopt` section, and the plugin never asks a team to change them.
- **Already on the files tracker**: `/flow:move-to-github` moves the project with its state. Done stories become closed issues, so the requirement status GitHub derives matches the tables, and the helper checks that match before the switch. The switch is one pull request that installs the tracker and removes `STATUS.md` and the pointers.
- **Hot-file lanes** cover the files most changes touch (lockfiles, schemas, permission catalogs). Each lane has one writer at a time.
- **One pull request per epic batch**: the units that belong together pay for one test run, one review and one merge slot.
- **The fast track is optional.** In `batch` verify mode, ordinary changes merge on the fast checks; a scheduled job runs the slow suite on the main branch and moves a `verified` branch forward on green, and deploys read only from `verified`. `per-pr` stays the default.

Loop mode writes the same `untethered-outcome` block under both trackers. The formats are defined once, in `flow/reference/github-tracker.md`.

## Contributing

Skills live in `flow/skills/<name>/SKILL.md`, with supporting files (`phases.md`, `templates.md`, `output-structure.md`, `adr-template.md`) alongside. `flow/reference/writing-style.md` is shared by every skill that writes artifacts (all but `loop-flywheel`) — it is the one place the artifact writing rules are defined, and each of those skills points at it by relative path.

The skills reference each other by slash command. If you rename one, sweep every reference — a half-done rename breaks the handoff between skills silently, which is the failure mode this whole system is built to avoid:

```
grep -rn "/flow:\|/create-spec\|/analyze-fit\|/create-blueprint\|/create-flywheel\|/turn-flywheel\|/loop-flywheel\|/upgrade-flywheel\|/adopt-backlog\|/move-to-github" flow/skills/
```

Bump `version` in both `.claude-plugin/marketplace.json` and `flow/.claude-plugin/plugin.json` when you change a skill. A change to `flow/reference/github-tracker.md` is a change to every skill that reads it and to the check script: sweep them in the same commit. The GitHub tracker's tests run with `node --test flow/tests/check.test.mjs` and `python3 -I -m unittest discover -s flow/tests -p 'test_*.py'`. When a change to `create-flywheel/templates.md` changes what a project holds on disk, not only the protocol text, add it to **Changes that touch the files** in `upgrade-flywheel/SKILL.md`.

## License

Apache License 2.0. See [LICENSE](LICENSE).

Copyright 2026 Savantly LLC.

The files these skills generate in your project are yours.
