"""Round-trip test for adopt-backlog's helper: a proposed territory covers the files it came from.
Run: python3 -I -m unittest discover -s flow/tests -p 'test_*.py'"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HELPER = os.path.join(HERE, "..", "skills", "adopt-backlog", "backlog.py")
sys.path.insert(0, os.path.dirname(HELPER))
import backlog  # noqa: E402


def issue(n, title, body="", prs=(), state="OPEN", mentions=(), subs=(), repo=None):
    def pr(p, files, closes):
        src = {"number": p, "state": "OPEN", "isDraft": True, "title": f"PR {p}",
               "changedFiles": len(files), "files": {"nodes": [{"path": f} for f in files]}}
        if repo:
            src["repository"] = {"nameWithOwner": repo}
        return {"willCloseTarget": closes, "source": src}
    nodes = [pr(p, f, True) for p, f in prs] + [pr(p, f, False) for p, f in mentions]
    return {"number": n, "state": state, "title": title, "body": body, "parent": None,
            "subIssues": {"nodes": [{"number": x} for x in subs]}, "timelineItems": {"nodes": nodes}}


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        raw = [
            issue(10, "Invoices: totals", "Change src/invoices/totals.js and its test."),
            issue(11, "Invoice rounding", "Part of #10.", prs=[(90, ["src/invoices/round.js", "test/invoices/round.test.js"])]),
            issue(12, "Checklist screen", prs=[(91, ["ui/components/checklist/checklist.js", "ui/components/checklist/checklist.html"])]),
            issue(13, "Checklist upload", prs=[(92, ["ui/components/checklist/upload.js", "package-lock.json"])]),
            issue(14, "Old card", state="CLOSED"),
            issue(15, "Release train 7", prs=[(93, [f"src/f{i}.js" for i in range(60)])]),
            issue(20, "Exports: CSV"),
            issue(21, "[20 Batch 2] Exports: PDF"),
            issue(40, "Search: ranking", mentions=[(95, ["src/search/rank.js"])]),
            issue(41, "Search: typo tolerance", mentions=[(95, ["src/search/rank.js"])]),
            issue(50, "Tracking issue: reports", subs=[99], prs=[(96, ["src/reports/a.js"])]),
            issue(51, "Reports: totals row", prs=[(97, ["src/reports/a.js"])]),
            issue(52, "Reports: CSV", prs=[(98, ["src/reports/a.js"])], repo="someone/fork"),
        ]
        json.dump([{"n": r["number"], "title": r["title"], "stage": "Ready", "rank": None, "fields": {}} for r in raw],
                  open(os.path.join(self.d, "items.json"), "w"))
        json.dump({"repo": "acme/app"}, open(os.path.join(self.d, "meta.json"), "w"))
        with open(os.path.join(self.d, "raw.jsonl"), "w") as f:
            for r in raw:
                f.write(json.dumps(r) + "\n")
        json.dump({"tiers": {"0": ["docs/**"]}, "hotFiles": [{"lane": "lockfile", "globs": ["package-lock.json"]}]},
                  open(os.path.join(self.d, "cfg.json"), "w"))
        self.p = self.run_propose({})

    def run_propose(self, adopt):
        cfg = {"tiers": {"0": ["docs/**"]}, "hotFiles": [{"lane": "lockfile", "globs": ["package-lock.json"]}]}
        if adopt:
            cfg["adopt"] = adopt
        json.dump(cfg, open(os.path.join(self.d, "cfg.json"), "w"))
        subprocess.run([sys.executable, "-I", HELPER, "propose", "--in", self.d, "--config", os.path.join(self.d, "cfg.json")],
                       check=True, capture_output=True)
        return json.load(open(os.path.join(self.d, "proposal.json")))

    def test_groups(self):
        sets = sorted(sorted(c["n"] for c in g["cards"]) for g in self.p["groups"])
        self.assertIn([10, 11], sets, "'Part of #10' in the body joins a card to its parent")
        self.assertNotIn([20, 21], sets, "a team's own title convention is not a default")
        self.assertIn([12, 13], sets, "a shared component bundle joins two cards")
        self.assertEqual([d["n"] for d in self.p["drift"]], [14])

    def test_territory_covers_evidence(self):
        cards = {c["n"]: c for c in self.p["cards"]}
        for g in self.p["groups"]:
            for c in g["cards"]:
                if cards[c["n"]]["umbrella"]:
                    continue  # an umbrella's territory comes from its sub-issues
                for f in cards[c["n"]]["files"]:
                    if f == "package-lock.json":
                        continue
                    self.assertTrue(any(backlog.glob_match(f, t) for t in g["territory"]), f"{f} not in {g['territory']}")

    def test_hot_and_big(self):
        g = next(g for g in self.p["groups"] if any(c["n"] == 13 for c in g["cards"]))
        self.assertIn("lockfile", g["hot"])
        self.assertNotIn("package-lock.json", g["territory"])
        self.assertIn("ui/components/checklist/**", g["territory"])
        self.assertEqual(next(c for c in self.p["cards"] if c["n"] == 15)["files"], [], "a train PR is not evidence")

    def test_strong_evidence_only(self):
        sets = [sorted(c["n"] for c in g["cards"]) for g in self.p["groups"]]
        self.assertNotIn([40, 41], sets, "a pull request that only mentions two cards does not join them")
        self.assertNotIn([50, 51], sets, "an umbrella issue joins no cards through its files")
        self.assertEqual([u["n"] for u in self.p["umbrellas"]], [50])
        fork = next(c for c in self.p["cards"] if c["n"] == 52)
        self.assertEqual(fork["files"], [], "a pull request from a fork is not evidence")

    def test_project_patterns(self):
        p = self.run_propose({"titleParentPatterns": [r"^\s*\[(\d+)\b"]})
        sets = sorted(sorted(c["n"] for c in g["cards"]) for g in p["groups"])
        self.assertIn([20, 21], sets, "a pattern in the config's adopt section joins the team's own slices")
        self.assertIn([10, 11], sets, "the config replaces the title defaults only; the body default stays")


class Evidence(unittest.TestCase):
    """What counts as a file a card changes, against a small checkout."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        repo = os.path.join(self.d, "repo")
        files = ["crates/lint/src/rules/no_empty_block.rs", "crates/lint/src/lib.rs"] + \
                [f"crates/lint/tests/specs/sharedName/case{i}.js" for i in range(8)] + \
                [f"crates/lint/tests/specs/sharedName/sharedName{i}.js" for i in range(8)] + \
                ["crates/lint/tests/specs/rules/noEmptyBlock/valid.js"]
        for f in files:
            os.makedirs(os.path.dirname(os.path.join(repo, f)), exist_ok=True)
            open(os.path.join(repo, f), "w").close()
        for i in range(8):
            open(os.path.join(repo, "crates/lint/tests/specs", f"sharedName.{i}.js"), "w").close()
        subprocess.run(["git", "init", "-q", repo], check=True)
        subprocess.run(["git", "-C", repo, "add", "-A"], check=True)
        raw = [issue(30, "noEmptyBlock misses a case",
                     "Environment: node/20.1.0, bun/1.4.4\nSee sharedName. Add crates/lint/src/rules/new_rule.rs.")]
        json.dump([{"n": 30, "title": raw[0]["title"], "stage": None, "rank": None, "fields": {}}],
                  open(os.path.join(self.d, "items.json"), "w"))
        open(os.path.join(self.d, "raw.jsonl"), "w").write(json.dumps(raw[0]) + "\n")
        subprocess.run([sys.executable, "-I", HELPER, "propose", "--in", self.d, "--checkout", repo],
                       check=True, capture_output=True)
        self.card = json.load(open(os.path.join(self.d, "proposal.json")))["cards"][0]

    def test_version_strings_are_not_paths(self):
        self.assertFalse([f for f in self.card["files"] if f.startswith(("node/", "bun/"))])

    def test_new_file_in_existing_folder_counts(self):
        self.assertIn("crates/lint/src/rules/new_rule.rs", self.card["files"])

    def test_camel_case_name_finds_snake_case_file(self):
        self.assertIn("crates/lint/src/rules/no_empty_block.rs", self.card["files"])

    def test_spec_folder_named_after_the_item_joins_the_territory(self):
        p = json.load(open(os.path.join(self.d, "proposal.json")))
        terr = [t for g in p["groups"] for t in g["territory"]]
        self.assertIn("crates/lint/tests/specs/rules/noEmptyBlock/**", terr)

    def test_a_name_many_files_share_is_not_evidence(self):
        self.assertFalse([f for f in self.card["files"] if "sharedName" in f])


if __name__ == "__main__":
    unittest.main()
