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

(none)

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

    def run_verify(self, issues, published):
        f = os.path.join(self.out, "issues.json")
        m = os.path.join(self.out, "published.json")
        json.dump(issues, open(f, "w"))
        json.dump({"stories": published}, open(m, "w"))
        return subprocess.run([sys.executable, "-I", HELPER, "verify", "--plan", os.path.join(self.out, "move.json"),
                               "--issues-file", f, "--map", m], capture_output=True, text=True)

    def published(self):
        keys = [s["key"] for s in self.p["stories"] if s["key"]] + [s["key"] for s in self.p["unlisted_stories"]]
        return {k: 100 + i for i, k in enumerate(keys)}

    def issues(self, pub, override=None):
        refs = {"epic-01-accounts.md#Sign in with email": "FR-1.1", "epic-01-accounts.md#Sign out": "FR-1.2, NFR-2",
                "epic-02-billing.md#E2-S1: Invoice totals": "FR-2.1", "epic-02-billing.md#Invoice PDF": "FR-2.2",
                "epic-02-billing.md#Invoice email": "FR-2.3"}
        done = {s["key"] for s in self.p["stories"] if s["state"] == "done"}
        out = []
        for k, n in pub.items():
            state = (override or {}).get(k, "CLOSED" if k in done else "OPEN")
            out.append({"number": n, "state": state, "stateReason": "COMPLETED" if state == "CLOSED" else None,
                        "body": f"text\n\nRequirements: {refs[k]}", "labels": []})
        out.append({"number": 1, "state": "OPEN", "body": "Requirements: FR-1.1", "labels": [{"name": "flow:epic"}]})
        return out

    def test_verify_passes_on_a_faithful_publish(self):
        pub = self.published()
        r = self.run_verify(self.issues(pub), pub)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_verify_fails_when_a_done_story_is_open(self):
        pub = self.published()
        r = self.run_verify(self.issues(pub, {"epic-01-accounts.md#Sign in with email": "OPEN"}), pub)
        self.assertEqual(r.returncode, 1)
        self.assertIn("the plan says closed", r.stdout)
        self.assertIn("FR-1.1: GitHub derives open", r.stdout)

    def test_report_names_the_findings(self):
        md = open(os.path.join(self.out, "move.md")).read()
        self.assertIn("E2-S3 Ad hoc cleanup", md)
        self.assertIn("shipped, and no story carries it", md)
        self.assertIn("gate done, a clause unchecked", md)  # copied as it stands, and shown to the team


if __name__ == "__main__":
    unittest.main()
