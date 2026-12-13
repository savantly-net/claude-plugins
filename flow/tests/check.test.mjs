import assert from "node:assert/strict";
import { test } from "node:test";
import * as c from "../skills/create-flywheel/actions/flow-check.mjs";

test("globs", () => {
  assert.ok(c.matches("src/a/b.js", "src/**"));
  assert.ok(c.matches("src/b.js", "src/**/*.js"));
  assert.ok(c.matches("src/x/y/b.js", "src/**/*.js"));
  assert.ok(!c.matches("src/x/b.js", "src/*.js"));
  assert.ok(c.matches("a.md", "**/*.md"));
  assert.ok(c.matches("docs/x/a.md", "**/*.md"));
  assert.ok(!c.matches("srcx/a.js", "src/**"));
  assert.ok(c.matches("p.lock", "p.lock"));
  assert.ok(c.matches("a+b(1).txt", "a+b(1).txt"));
});
test("overlap", () => {
  assert.ok(c.globsOverlap("src/a/**", "src/**"));
  assert.ok(!c.globsOverlap("src/a/**", "src/b/**"));
  assert.ok(c.globsOverlap("src/a/x.js", "src/a/*.js"));
  assert.ok(c.globsOverlap("src/*/x.js", "src/a/**", ["src/a/x.js"]));
  assert.ok(!c.globsOverlap("src/a.js", "src/b.js"));
});
const block = (lease, extra = "") => `spec\n<!-- flow:state -->\n### Session state\n${extra}\n\`\`\`json\n${JSON.stringify({ flowState: 1, lease })}\n\`\`\`\n<!-- /flow:state -->\n`;
const future = new Date(Date.now() + 3600e3).toISOString(), past = new Date(Date.now() - 3600e3).toISOString();
test("parse", () => {
  assert.ok(c.parseStateBlock(block(null)).ok);
  assert.ok(c.parseStateBlock(block({ holder: "a", territory: ["src/**"], hot: [], expires: future })).ok);
  assert.ok(!c.parseStateBlock("no markers").ok);
  assert.ok(!c.parseStateBlock(block({ holder: "", territory: ["src/**"], expires: future })).ok);
  assert.ok(!c.parseStateBlock(block({ holder: "a", territory: ["/abs"], expires: future })).ok);
  assert.ok(!c.parseStateBlock(block({ holder: "a", territory: [], expires: "tomorrow" })).ok);
  assert.ok(!c.parseStateBlock(block(null, "x".repeat(7000))).ok, "cap");
  assert.ok(!c.parseStateBlock(block(null) + block(null)).ok, "two blocks");
  assert.ok(!c.isActive({ expires: past }));
});
const config = { epicLabel: "flow:epic", tiers: { "0": ["docs/**"] }, hotFiles: [{ lane: "perm", globs: ["perm/**"] }], strictTerritory: false };
const own = (lease) => ({ ownEpic: { number: 1 }, ownState: c.parseStateBlock(block(lease)) });
const L = (t, hot = [], exp = future) => ({ holder: "h", territory: t, hot, expires: exp });
test("judge", () => {
  const base = { prNumber: 9, config };
  assert.ok(c.judgePr({ ...base, prBody: "x", files: ["docs/a.md"], ...own(null), leases: [] }).ok, "tier0 no epic");
  let n = c.judgePr({ ...base, prBody: "x", files: ["src/a.js"], ...own(null), leases: [] });
  assert.ok(n.ok && n.warnings.length === 1, "no epic, free files -> warning only");
  assert.ok(!c.judgePr({ ...base, config: { ...config, requireEpic: true }, prBody: "x", files: ["src/a.js"], ...own(null), leases: [] }).ok, "no epic, required");
  assert.ok(!c.judgePr({ ...base, prBody: "x", files: ["lib/x.js"], ...own(null), leases: [{ epic: 2, lease: L(["lib/**"]) }] }).ok, "no epic, leased file");
  assert.ok(!c.judgePr({ ...base, prBody: "x", files: ["perm/a.xml"], ...own(null), leases: [{ epic: 2, lease: L(["z/**"], ["perm"]) }] }).ok, "no epic, held lane");
  assert.ok(c.isActive(L(["a/**"], [], past), Date.now(), true), "pinned by an open PR");
  assert.ok(!c.isActive(L(["a/**"], [], past), Date.now(), false), "expired, not pinned");
  assert.ok(!c.judgePr({ ...base, prBody: "Epic: #1", files: ["src/a.js"], ...own(null), leases: [] }).ok, "no lease");
  assert.ok(!c.judgePr({ ...base, prBody: "Epic: #1", files: ["src/a.js"], ...own(L(["src/**"], [], past)), leases: [] }).ok, "expired");
  let r = c.judgePr({ ...base, prBody: "Epic: #1", files: ["src/a.js"], ...own(L(["src/**"])), leases: [{ epic: 1, lease: L(["src/**"]) }] });
  assert.ok(r.ok && r.warnings.length === 0, "own territory");
  r = c.judgePr({ ...base, prBody: "Epic: #1", files: ["lib/x.js"], ...own(L(["src/**"])), leases: [{ epic: 2, lease: L(["lib/**"]) }] });
  assert.ok(!r.ok && /epic #2/.test(r.errors[0]), "other's territory");
  r = c.judgePr({ ...base, prBody: "Epic: #1", files: ["other/x.js"], ...own(L(["src/**"])), leases: [] });
  assert.ok(r.ok && r.warnings.length === 1, "outside -> warn");
  r = c.judgePr({ ...base, config: { ...config, strictTerritory: true }, prBody: "Epic: #1", files: ["other/x.js"], ...own(L(["src/**"])), leases: [] });
  assert.ok(!r.ok, "outside strict -> fail");
  r = c.judgePr({ ...base, prBody: "Epic: #1", files: ["perm/a.xml"], ...own(L(["src/**"])), leases: [] });
  assert.ok(!r.ok, "hot not held");
  r = c.judgePr({ ...base, prBody: "Epic: #1", files: ["perm/a.xml"], ...own(L(["src/**"], ["perm"])), leases: [] });
  assert.ok(r.ok, "hot held");
  r = c.judgePr({ ...base, prBody: "Epic: #1", files: ["perm/a.xml"], ...own(L(["src/**"], ["perm"])), leases: [{ epic: 3, lease: L(["z/**"], ["perm"]) }] });
  assert.ok(!r.ok, "hot double held");
  r = c.judgePr({ ...base, prBody: "Fixes x\nEpic: #1\n", files: ["src/a.js"], ...own(L(["src/**"])), leases: [{ epic: 4, lease: L(["src/a/**"]) }] });
  assert.ok(r.ok && r.warnings.some((w) => /overlaps/.test(w)), "overlap warning");
});

test("epic from the standard link", () => {
  assert.deepEqual(c.resolveEpic("Closes #42", [7]), { epic: 7, errors: [] }, "a closed unit's parent is the epic");
  assert.equal(c.resolveEpic("x", []).epic, null);
  assert.equal(c.resolveEpic("Epic: #7", []).epic, 7, "the line works without a link");
  assert.equal(c.resolveEpic("Epic: #7", [7, 7]).epic, 7, "line and link agree");
  assert.ok(c.resolveEpic("Epic: #8", [7]).errors.length, "line and link disagree");
  assert.ok(c.resolveEpic("Closes #1, #2", [7, 9]).errors.length, "two epics in one PR");
  const base = { prNumber: 9, config, ...own(L(["src/**"])) };
  assert.ok(c.judgePr({ ...base, prBody: "Closes #42", epicParents: [1], files: ["src/a.js"], leases: [{ epic: 1, lease: L(["src/**"]) }] }).ok, "standard link, own territory");
  assert.ok(!c.judgePr({ ...base, prBody: "Closes #42", epicParents: [1, 2], files: ["src/a.js"], leases: [] }).ok, "two epics fails");
});

test("a stacked PR is told why its Closes line does not count", () => {
  const r = c.judgePr({ prNumber: 9, prBody: "Closes #5", baseIsDefault: false, files: ["x.js"], config: {}, ownEpic: null, ownState: null, leases: [] });
  assert.match(r.warnings.join(" "), /not the default branch/);
  const d = c.judgePr({ prNumber: 9, prBody: "Closes #5", files: ["x.js"], config: {}, ownEpic: null, ownState: null, leases: [] });
  assert.doesNotMatch(d.warnings.join(" "), /not the default branch/);
});

test("glob matching keeps the old meaning and stays fast on a hostile glob", () => {
  const cases = [
    ["src/a.js", "src/*.js", true], ["src/x/a.js", "src/*.js", false],
    ["src/x/a.js", "src/**", true], ["src/a.js", "src/**/a.js", true], ["src/x/y/a.js", "src/**/a.js", true],
    ["srcx/a.js", "src/**/a.js", false], ["a.md", "*.md", true], ["docs/a.md", "*.md", false],
    ["Cargo.lock", "Cargo.lock", true], ["crates/x/src/generated/y.rs", "crates/*/src/generated/**", true],
    ["ab", "a?", true], ["a/", "a?", false], ["x.rs", "**/*.rs", true], ["a/b/x.rs", "**/*.rs", true],
  ];
  for (const [f, g, want] of cases) assert.equal(c.matches(f, g), want, `${f} ~ ${g}`);
  const t0 = Date.now();
  assert.equal(c.matches("a".repeat(200), "**a".repeat(12) + "**b"), false);
  assert.ok(Date.now() - t0 < 200);
});

test("a json block that is not an object is a parse error, not a crash", () => {
  for (const v of ["null", "5", "[]"]) {
    const p = c.parseStateBlock("<!-- flow:state -->\n```json\n" + v + "\n```\n<!-- /flow:state -->");
    assert.equal(p.ok, false);
    assert.equal(p.state, null);
  }
});

test("a malformed lease is not enforced; an oversized block keeps its lease", () => {
  const bad = c.parseStateBlock('<!-- flow:state -->\n```json\n{"flowState":1,"lease":{"holder":"a","territory":null,"expires":"2099-01-01T00:00:00Z"}}\n```\n<!-- /flow:state -->');
  assert.equal(bad.leaseOk, false);
  const big = c.parseStateBlock('<!-- flow:state -->\n```json\n{"flowState":1,"lease":{"holder":"a","territory":["x/**"],"expires":"2099-01-01T00:00:00Z"},"notes":"' + "n".repeat(100) + '"}\n```\n<!-- /flow:state -->', 50);
  assert.equal(big.ok, false);
  assert.equal(big.leaseOk, true);
});

test("tier 0 waives the epic, not another epic's lease or lane", () => {
  const config = { tiers: { 0: ["docs/**", "*.md"] }, hotFiles: [{ lane: "log", globs: ["CHANGELOG.md"] }] };
  const leases = [{ epic: 7, lease: { holder: "h", territory: ["docs/spec/**"], hot: ["log"], expires: "2099-01-01T00:00:00Z" } }];
  const r = c.judgePr({ prNumber: 1, prBody: "", files: ["docs/spec/a.md", "CHANGELOG.md"], config, ownEpic: null, ownState: null, leases });
  assert.equal(r.ok, false);
  assert.match(r.errors.join(" "), /territory of epic #7/);
  assert.match(r.errors.join(" "), /lane "log"/);
  const free = c.judgePr({ prNumber: 1, prBody: "", files: ["docs/other.md"], config, ownEpic: null, ownState: null, leases });
  assert.equal(free.ok, true);
  assert.equal(free.warnings.length, 0);
});

// The documented examples must pass the parser the Action uses.
import { readFileSync } from "node:fs";
const root = new URL("../", import.meta.url);
test("documented examples parse", () => {
  for (const f of ["reference/github-tracker.md", "skills/create-flywheel/templates-github.md"]) {
    const s = readFileSync(new URL(f, root), "utf8");
    const start = s.lastIndexOf("<!-- flow:state -->"), end = s.lastIndexOf("<!-- /flow:state -->") + "<!-- /flow:state -->".length;
    const r = c.parseStateBlock(s.slice(start, end));
    assert.ok(r.ok, `${f}: ${r.errors.join("; ")}`);
  }
  const ref = readFileSync(new URL("reference/github-tracker.md", root), "utf8");
  JSON.parse(ref.match(/## The config file[\s\S]*?```json\n([\s\S]*?)\n```/)[1]);
});
