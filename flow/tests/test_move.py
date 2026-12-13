"""Tests for move-to-github's helper: a files-tracker project read into a plan, and the plan checked against GitHub.
Run: python3 -I -m unittest discover -s flow/tests -p 'test_*.py'"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HELPER = os.path.join(HERE, "..", "skills", "move-to-github", "move.py")

STATUS = """# Demo — Build Status

> Legend: ⬜ not started · 🟨 in progress · ✅ done · 🚫 blocked

**Current phase: Phase 1 — Billing** (entered 2026-11-01).

---

## Phase 0 — Foundations

Gate: the app boots and the CI is green.
- [x] CI runs on every push
- [ ] 👤 The owner signs off the login screen

### Spikes
| Status | ID | Spike | Blocks |
|---|---|---|---|
| ✅ | S1 | Pick the PDF library | E2-S2 |

### Stories
- [x] E1-S1 Sign in with email — 2026-10-02: magic links
- [x] E1-S2 Sign out (2026-10-03) clears the session

### Infrastructure
- [x] #1 Staging database
- [ ] #2 Backups

**Phase 0 gate:** ✅

---

## Phase 1 — Billing

Gate: an invoice reaches a customer.

### Stories
- [ ] 🟨 E2-S1 Invoice totals
- [ ] 🚫 E2-S2 Invoice PDF — blocked by S1
- [ ] E2-S3 Ad hoc cleanup that no epic names

**Phase 1 gate:** ⬜

## Decisions still open (from open-questions.md & infra plan)

- [ ] Q3 Which tax service?

## Post-MVP backlog (not tracked here — see plan/mvp-scope.md)

- Multi-currency
- Dunning emails
"""

EPIC1 = """# Epic: Accounts
Covers: FR-1.1 through FR-1.2
Dependencies: none

## Stories

### Sign in with email
**Refs:** FR-1.1
**Acceptance Criteria:**
- [ ] a test signs in

### Sign out
**Refs:** FR-1.2, NFR-2
**Acceptance Criteria:**
- [ ] a test signs out
"""

EPIC2 = """# Epic: Billing
Dependencies: Accounts

## Stories

### E2-S1: Invoice totals
**Refs:** FR-2.1

### Invoice PDF
**Refs:** FR-2.2

### Invoice email
**Refs:** FR-2.3
"""

FUNCTIONAL = """# Functional

| ID | Requirement | Status |
|---|---|---|
| FR-1.1 | Sign in | ✅ shipped (E1-S1, 2026-10-02) |
| FR-1.2 | Sign out | ⬜ Open |
| FR-2.1 | Totals | ⬜ Open |
| FR-2.2 | PDF | ⬜ Open |
| FR-2.3 | Email | **Deferred** (2026-11-05, see plan/mvp-scope.md) |
| FR-9.9 | Audit log | ✅ shipped (adopt audit) |
"""

NONFUNCTIONAL = """# Non-functional

| ID | Requirement | Status |
|---|---|---|
| NFR-2 | Sessions expire | ✅ shipped |
"""

INDEX = """# Active Workstreams

| Workstream | Owner | Pointer | State |
|---|---|---|---|
| billing | Dana | `workstreams/billing/NEXT_SESSION.md` | E2-S1 totals, then E2-S2 |

## Dormant

- accounts — paused 2026-10-04: done for now
"""

POINTER = """# Next Session — billing

## ⚠️ Operational state — read before touching anything

Backups (#2) are not set up yet; PR #61 merged.

## ⚠️ Things that need Dana

- (since 2026-11-10) Which tax service? Options: (1) Stripe Tax; (2) a table. Recommendation: (1).
- Should totals round per line? Options: (1) per line; (2) per invoice.

## Goal

E2-S1, then E2-S2 when S1 lands.

## Baseline at close

`npm test` exit 0, 41 tests.
"""


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


class Move(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.out = tempfile.mkdtemp()
        r = cls.root
        write(r, "STATUS.md", STATUS)
        write(r, "plan/epics/epic-01-accounts.md", EPIC1)
        write(r, "plan/epics/epic-02-billing.md", EPIC2)
        write(r, "requirements/functional.md", FUNCTIONAL)
        write(r, "requirements/non-functional.md", NONFUNCTIONAL)
        write(r, "NEXT_SESSION.md", INDEX)
        write(r, "workstreams/billing/NEXT_SESSION.md", POINTER)
        git = ["git", "-C", r, "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", "init", "-q", r], check=True)
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "seed", "--date", "2026-11-12T00:00:00"], check=True,
                       env={**os.environ, "GIT_COMMITTER_DATE": "2026-11-12T00:00:00"})
        subprocess.run([sys.executable, "-I", HELPER, "parse", "--root", r, "--out", cls.out],
                       check=True, capture_output=True)
        cls.p = json.load(open(os.path.join(cls.out, "move.json")))

    def story(self, ident):
        return next(s for s in self.p["stories"] if s["id"] == ident)

    def test_story_states_and_matches(self):
        self.assertEqual(self.story("E1-S1")["state"], "done")
        self.assertEqual(self.story("E1-S1")["date"], "2026-10-02")
        self.assertEqual(self.story("E1-S1")["key"], "epic-01-accounts.md#Sign in with email")
        self.assertEqual(self.story("E1-S2")["date"], "2026-10-03")
        self.assertEqual(self.story("E2-S1")["state"], "building")
        self.assertEqual(self.story("E2-S1")["key"], "epic-02-billing.md#E2-S1: Invoice totals")
        self.assertEqual(self.story("E2-S1")["matched_by"], "title")
        self.assertEqual(self.story("E2-S2")["state"], "blocked")
        self.assertIsNone(self.story("E2-S3")["key"])  # a line no epic names is reported, never guessed
        self.assertEqual([s["key"] for s in self.p["unlisted_stories"]], ["epic-02-billing.md#Invoice email"])

    def test_phases_gates_spikes_infra(self):
        ph0, ph1 = self.p["phases"]
        self.assertEqual(ph0["gate_state"], "done")
        self.assertEqual([c["checked"] for c in ph0["clauses"]], [True, False])
        self.assertTrue(ph0["clauses"][1]["person"])
        self.assertEqual(ph1["gate_state"], "open")
        self.assertEqual((ph0["gate_form"], ph1["gate_form"]), ("clauses", "prose"))
        self.assertEqual(ph1["gate"], "an invoice reaches a customer.")
        self.assertEqual(self.p["infra"][1]["title"], "Backups")
        self.assertEqual([h["ref"] for h in self.p["infra_hash_refs"]], ["#2"])  # #61 is a real PR, not an infra id
        self.assertEqual([e["all_done"] for e in self.p["epics"]], [True, False])
        self.assertEqual(self.p["spikes"][0]["state"], "done")
        self.assertEqual([(i["id"], i["state"]) for i in self.p["infra"]], [("#1", "done"), ("#2", "todo")])
        self.assertEqual([x["title"] for x in self.p["post_mvp"]], ["Multi-currency", "Dunning emails"])
        self.assertEqual(len(self.p["decisions"]), 1)

    def test_parity(self):
        rows = {r["id"]: r for r in self.p["requirements"]}
        self.assertIsNone(rows["FR-1.1"]["finding"])
        self.assertIn("stories say shipped", rows["FR-1.2"]["finding"])  # drift: the row was never updated
        self.assertEqual(rows["FR-9.9"]["finding"], "shipped, and no story carries it")
        self.assertIsNone(rows["FR-2.3"]["finding"])
        self.assertTrue(rows["FR-2.3"]["keep_as_amendment"])
        self.assertIsNone(rows["NFR-2"]["finding"])
        self.assertEqual(rows["FR-2.1"]["derived"], "open")

    def test_workstreams(self):
        ws = {w["name"]: w for w in self.p["workstreams"]}
        b = ws["billing"]
        self.assertEqual(b["epics"], ["epic-02-billing.md"])
        self.assertEqual(b["queue"][0]["since"], "2026-11-10")
        self.assertEqual(b["queue"][1]["since"], "2026-11-12")  # from git log, when the entry has no date
        self.assertEqual(b["queue"][1]["since_from"], "git log")
        self.assertFalse(b["over_cap"])
        self.assertTrue(ws["accounts"]["dormant"])

    DECISIONS = {
        "stories": {"- [ ] E2-S3 Ad hoc cleanup that no epic names":
                    {"key": "epic-02-billing.md#Ad hoc cleanup", "epic": "epic-02-billing.md", "state": "todo"}},
        "requirements": {"FR-9.9": "shipped"},
        "currentPhase": "Phase 1 — Billing",
    }
    REFS = {"epic-01-accounts.md#Sign in with email": "FR-1.1", "epic-01-accounts.md#Sign out": "FR-1.2, NFR-2",
            "epic-02-billing.md#E2-S1: Invoice totals": "FR-2.1", "epic-02-billing.md#Invoice PDF": "FR-2.2",
            "epic-02-billing.md#Invoice email": "FR-2.3", "epic-02-billing.md#Ad hoc cleanup": None}

    def publish(self, override=None, baseline=True):
        """A faithful publish of the plan and the decisions, as issues, a map and milestones."""
        n, out, pub = [100], [], {"stories": {}, "spikes": {}, "infra": {}, "epics": {}, "postMvp": {}}
        override = override or {}

        def add(kind, key, closed, body="text", labels=()):
            n[0] += 1
            state = override.get(key, "CLOSED" if closed else "OPEN")
            out.append({"number": n[0], "state": state, "stateReason": "COMPLETED" if state == "CLOSED" else None,
                        "body": body, "labels": [{"name": l} for l in labels]})
            if kind:
                pub[kind][key] = n[0]
        done = {s["key"] for s in self.p["stories"] if s["state"] == "done"}
        for k, refs in self.REFS.items():
            add("stories", k, k in done, f"text\n\nRequirements: {refs}" if refs else "text")
        for sp in self.p["spikes"]:
            add("spikes", sp["title"], sp["state"] == "done")
        for it in self.p["infra"]:
            add("infra", it["title"], it["state"] == "done")
        for e in self.p["epics"]:
            add("epics", e["file"], e["all_done"], "Requirements: FR-2.1", ["flow:epic"])  # epics never count
        for pm in self.p["post_mvp"]:
            add("postMvp", pm["title"], False)
        if baseline:
            add(None, "baseline", True, "Shipped before the move.\n\nRequirements: FR-9.9")
        return out, pub

    def run_verify(self, issues, pub, decisions=DECISIONS, milestones=("Phase 1 — Billing",)):
        files = {}
        for name, data in (("issues", issues), ("published", pub), ("decisions", decisions),
                           ("milestones", [{"number": i + 1, "title": t, "due_on": None} for i, t in enumerate(milestones)])):
            files[name] = os.path.join(self.out, name + ".json")
            json.dump(data, open(files[name], "w"))
        return subprocess.run([sys.executable, "-I", HELPER, "verify", "--plan", os.path.join(self.out, "move.json"),
                               "--issues-file", files["issues"], "--map", files["published"],
                               "--decisions", files["decisions"], "--milestones-file", files["milestones"]],
                              capture_output=True, text=True)

    def test_verify_passes_on_a_faithful_publish(self):
        r = self.run_verify(*self.publish())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_verify_fails_when_a_done_story_is_open(self):
        r = self.run_verify(*self.publish({"epic-01-accounts.md#Sign in with email": "OPEN"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("the plan says closed", r.stdout)
        self.assertIn("FR-1.1: GitHub derives open", r.stdout)

    def test_verify_fails_when_a_done_epic_or_infra_item_is_open(self):
        r = self.run_verify(*self.publish({"epic-01-accounts.md": "OPEN", "Staging database": "OPEN"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("(epic-01-accounts.md): open", r.stdout)
        self.assertIn("(Staging database): open", r.stdout)

    def test_verify_holds_the_team_to_its_parity_decision(self):
        r = self.run_verify(*self.publish(baseline=False))  # the team chose a baseline issue; none was made
        self.assertEqual(r.returncode, 1)
        self.assertIn("FR-9.9: GitHub derives none; the plan says shipped", r.stdout)

    def test_verify_checks_the_current_phase(self):
        issues, pub = self.publish()
        r = self.run_verify(issues, pub, milestones=("Phase 0 — Foundations", "Phase 1 — Billing"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("earliest open milestone is 'Phase 0 — Foundations'", r.stdout)

    def test_report_names_the_findings(self):
        md = open(os.path.join(self.out, "move.md")).read()
        self.assertIn("E2-S3 Ad hoc cleanup", md)
        self.assertIn("shipped, and no story carries it", md)
        self.assertIn("gate done, a clause unchecked", md)  # copied as it stands, and shown to the team
        self.assertIn("`#2` in pointer billing: operational", md)



COMPACT_STATUS = """# Demo — Build Status

**Current phase: Phase 2 — Play.** Gate 1 closed.

## Phase 1 — Core

Gate (machine only):
- [x] The unit tests pass in CI.

### Stories
- [x] 1.1 to 1.3, 2.1 (2026-12-09 to 2026-12-10). Gists: design docs. 2.7e-14 m max error.
- [x] 2.2 Picker (default `blue`), 2.3 Stick, 2.4 Roll (2026-12-12).

**Phase 1 gate:** ✅ (2026-12-10).

## Phase 2 — Play

Gate:
- [ ] 👤 The developer plays a rack on a phone.

### Stories
- [ ] 2.5 Phone check (👤)

**Phase 2 gate:** ⬜

## Post-MVP backlog (plan/mvp-scope.md)

CH-1 other rule sets · CH-2 two players · CH-A more themes
"""

COMPACT_EPIC1 = "# Epic: Core\n\n### 1.1 Table model\n**Refs:** FR-1\n\n### 1.2 Motion\n**Refs:** FR-1\n\n### 1.3 Collisions\n**Refs:** FR-2\n"
COMPACT_EPIC2 = ("# Epic: Play\n\n### 2.1 Aim\n**Refs:** FR-3\n\n### 2.2 Picker\n\n### 2.3 Stick\n\n### 2.4 Roll\n\n"
                 "### 2.5 Phone check\n**Refs:** FR-3\n\n### 2.7 Unrelated\n")
COMPACT_REQ = """| ID | Requirement | Status |
|---|---|---|
| FR-1 | Table | ✅ Done (1.1, 1.2). |
| FR-2 | Collide | 🟨 Sim only (1.3). No browser check. |
| FR-3 | Aim | ✅ 2.1. Amended (12-12): auto-aim is on. |
"""


class Compacted(unittest.TestCase):
    """The shapes a capped STATUS.md takes in a real project."""

    @classmethod
    def setUpClass(cls):
        r, cls.out = tempfile.mkdtemp(), tempfile.mkdtemp()
        write(r, "STATUS.md", COMPACT_STATUS)
        write(r, "plan/epics/epic-01-core.md", COMPACT_EPIC1)
        write(r, "plan/epics/epic-02-play.md", COMPACT_EPIC2)
        write(r, "plan/epics/post-mvp.md", "# Deferred epics\n\n| Epic | Change |\n|---|---|\n| Rules | CH-1 |\n")
        write(r, "requirements/functional.md", COMPACT_REQ)
        subprocess.run([sys.executable, "-I", HELPER, "parse", "--root", r, "--out", cls.out, "--repo-dir", r],
                       check=True, capture_output=True)
        cls.p = json.load(open(os.path.join(cls.out, "move.json")))

    def test_id_lists_and_ranges_expand(self):
        state = {s["key"].split("#")[1]: s["state"] for s in self.p["stories"] if s["key"]}
        for h in ("1.1 Table model", "1.2 Motion", "1.3 Collisions", "2.1 Aim", "2.2 Picker", "2.3 Stick", "2.4 Roll"):
            self.assertEqual(state.get(h), "done", h)
        self.assertEqual(state["2.5 Phone check"], "todo")
        self.assertNotIn("2.7 Unrelated", state)  # 2.7e-14 is a number, not a story id
        self.assertEqual([s["key"] for s in self.p["unlisted_stories"]], ["epic-02-play.md#2.7 Unrelated"])

    def test_a_gate_with_a_qualifier(self):
        self.assertEqual(len(self.p["phases"][0]["clauses"]), 1)
        self.assertTrue(all("unit tests" not in s["raw"] for s in self.p["stories"]))

    def test_post_mvp_on_one_line_and_files_that_are_not_epics(self):
        self.assertEqual([x["title"] for x in self.p["post_mvp"]], ["CH-1 other rule sets", "CH-2 two players", "CH-A more themes"])
        self.assertEqual(self.p["not_epics"], ["post-mvp.md"])

    def test_the_emoji_decides_and_an_amendment_is_kept(self):
        rows = {r["id"]: r for r in self.p["requirements"]}
        self.assertEqual(rows["FR-3"]["class"], "shipped")
        self.assertTrue(rows["FR-3"]["keep_as_amendment"])
        self.assertEqual(rows["FR-2"]["finding"], "partial in the table; every story that cites it is done")
        self.assertIsNone(rows["FR-1"]["finding"])


if __name__ == "__main__":
    unittest.main()
