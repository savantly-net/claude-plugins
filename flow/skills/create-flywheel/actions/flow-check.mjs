#!/usr/bin/env node
// flow check: leases, hot-file lanes and the epic state block.
// Installed by /flow:create-flywheel. Format: flow's reference/github-tracker.md.
// No dependencies. Node 20 or later.
//
// Commands:
//   pr <number>          Check one pull request (the Action runs this).
//   lint <issue>         Check one epic's state block.
//   leases               Print every active lease as JSON.
//   overlap <glob>...    Print the active leases whose territory overlaps the globs.
//   hot <lane>           Print the epic that holds a hot-file lane, or nothing.
//
// Environment: GITHUB_TOKEN (or GH_TOKEN), GITHUB_REPOSITORY (owner/name).
// A local run can use: GITHUB_TOKEN=$(gh auth token) GITHUB_REPOSITORY=o/r node flow-check.mjs leases

import { readFileSync, existsSync } from "node:fs";
import { execFileSync } from "node:child_process";

const START = "<!-- flow:state -->";
const END = "<!-- /flow:state -->";

// ---------- pure helpers (exported for tests) ----------

// Matching runs in O(glob x path) time: a regex built from a glob such as "**a**a**a**b" backtracks
// exponentially, and a territory is text anyone with the epic can edit.
function globTokens(glob) {
  const t = [];
  for (let i = 0; i < glob.length; i++) {
    const c = glob[i];
    if (c === "*" && glob[i + 1] === "*") {
      i++;
      if (glob[i + 1] === "/") { i++; t.push("**/"); } else t.push("**");
    } else if (c === "*") t.push("*");
    else if (c === "?") t.push("?");
    else t.push(c);
  }
  return t;
}

export function matches(file, glob) {
  const t = globTokens(glob), n = file.length;
  // cur[j]: the tokens so far can match file[0..j).
  let cur = new Array(n + 1).fill(false);
  cur[0] = true;
  for (const tok of t) {
    const next = new Array(n + 1).fill(false);
    if (tok === "**") {
      let any = false;
      for (let j = 0; j <= n; j++) { any = any || cur[j]; next[j] = any; }
    } else if (tok === "**/") {
      // Zero segments, or any text that ends in "/".
      let any = false;
      for (let j = 0; j <= n; j++) {
        if (cur[j]) next[j] = true;
        if (j > 0 && file[j - 1] === "/" && any) next[j] = true;
        any = any || cur[j];
      }
    } else if (tok === "*") {
      let run = false;
      for (let j = 0; j <= n; j++) {
        if (j > 0 && file[j - 1] === "/") run = false;
        run = run || cur[j];
        next[j] = run;
      }
    } else {
      for (let j = 1; j <= n; j++) next[j] = cur[j - 1] && (tok === "?" ? file[j - 1] !== "/" : file[j - 1] === tok);
    }
    cur = next;
  }
  return cur[n];
}

export function fixedPrefix(glob) {
  const i = glob.search(/[*?]/);
  return i < 0 ? glob : glob.slice(0, i);
}

const hasWildcard = (g) => /[*?]/.test(g);

export function globsOverlap(a, b, trackedFiles = []) {
  if (a === b) return true;
  if (trackedFiles.some((f) => matches(f, a) && matches(f, b))) return true;
  if (!hasWildcard(a) && matches(a, b)) return true;
  if (!hasWildcard(b) && matches(b, a)) return true;
  const pa = fixedPrefix(a), pb = fixedPrefix(b);
  if (hasWildcard(b) && pa.startsWith(pb)) return true;
  if (hasWildcard(a) && pb.startsWith(pa)) return true;
  return false;
}

export function territoriesOverlap(ta, tb, trackedFiles = []) {
  return ta.some((a) => tb.some((b) => globsOverlap(a, b, trackedFiles)));
}

// Returns { ok, errors, state, bytes }.
export function parseStateBlock(body, maxBytes = 6000) {
  const errors = [];
  body = body || "";
  const starts = body.split(START).length - 1;
  const ends = body.split(END).length - 1;
  if (starts !== 1 || ends !== 1) {
    errors.push(`The body must hold "${START}" and "${END}" exactly once each (found ${starts} and ${ends}).`);
    return { ok: false, errors, state: null, bytes: 0 };
  }
  const s = body.indexOf(START), e = body.indexOf(END);
  if (e < s) {
    errors.push("The end marker comes before the start marker.");
    return { ok: false, errors, state: null, bytes: 0 };
  }
  const block = body.slice(s, e + END.length);
  const bytes = Buffer.byteLength(block, "utf8");
  if (bytes > maxBytes) errors.push(`The state block holds ${bytes} bytes against a cap of ${maxBytes}. To add text, remove as much as you add.`);
  const fences = [...block.matchAll(/```json[^\n]*\n([\s\S]*?)\n```/g)];
  if (fences.length !== 1) {
    errors.push(`The state block must hold exactly one fenced json block (found ${fences.length}).`);
    return { ok: false, errors, state: null, bytes };
  }
  let state;
  try { state = JSON.parse(fences[0][1]); } catch (err) {
    errors.push(`The json block does not parse: ${err.message}`);
    return { ok: false, errors, state: null, bytes };
  }
  if (state === null || typeof state !== "object" || Array.isArray(state)) {
    errors.push("The json block must hold an object.");
    return { ok: false, errors, state: null, bytes };
  }
  if (state.flowState !== 1) errors.push(`"flowState" must be 1.`);
  const l = state.lease;
  const before = errors.length;
  if (l !== null && l !== undefined) {
    if (typeof l !== "object" || Array.isArray(l)) errors.push(`"lease" must be an object or null.`);
    else {
      if (typeof l.holder !== "string" || !l.holder.trim()) errors.push(`"lease.holder" must be a non-empty string.`);
      if (!Array.isArray(l.territory) || l.territory.some((g) => typeof g !== "string" || !g.trim() || g.startsWith("/")))
        errors.push(`"lease.territory" must be an array of repository-relative globs.`);
      if (l.hot !== undefined && (!Array.isArray(l.hot) || l.hot.some((h) => typeof h !== "string")))
        errors.push(`"lease.hot" must be an array of lane names.`);
      if (typeof l.expires !== "string" || Number.isNaN(Date.parse(l.expires)) || !/Z$|[+-]\d\d:\d\d$/.test(l.expires))
        errors.push(`"lease.expires" must be an ISO 8601 time with a zone, for example 2026-12-13T18:00:00Z.`);
    }
  } else if (l === undefined) errors.push(`"lease" must be present (use null for no lease).`);
  // leaseOk: the lease can be enforced, even when the block breaks another rule (its size).
  return { ok: errors.length === 0, errors, state, bytes, leaseOk: errors.length === before };
}

// A lease is active until it expires, and past that while an open pull request names its epic:
// unmerged work keeps its files. The pin protects the files from other epics only.
export function isActive(lease, now = Date.now(), pinned = false) {
  return !!lease && (pinned || Date.parse(lease.expires) > now);
}

export function epicOf(prBody) {
  const m = /^\s*Epic:\s*#(\d+)\s*$/im.exec(prBody || "");
  return m ? Number(m[1]) : null;
}

// The epic of a pull request. The standard link comes first: the PR closes a unit
// ("Closes #42"), and the unit's parent issue is the epic. An "Epic: #n" line in the body
// is an optional override. epicParents: the parent numbers of the closed units that carry
// the epic label. Returns { epic, errors }.
export function resolveEpic(prBody, epicParents = []) {
  const line = epicOf(prBody);
  const parents = [...new Set(epicParents)];
  if (line !== null) {
    if (parents.length && !parents.every((p) => p === line))
      return { epic: null, errors: [`The "Epic: #${line}" line disagrees with the epic of the closed units (#${parents.join(", #")}).`] };
    return { epic: line, errors: [] };
  }
  if (parents.length > 1)
    return { epic: null, errors: [`The PR closes units of more than one epic (#${parents.join(", #")}). One PR serves one epic.`] };
  return { epic: parents.length ? parents[0] : null, errors: [] };
}

export function tierOf(file, tiers = {}) {
  if ((tiers["2"] || []).some((g) => matches(file, g))) return 2;
  if ((tiers["0"] || []).some((g) => matches(file, g))) return 0;
  return 1;
}

export function hotLanesOf(file, hotFiles = []) {
  return hotFiles.filter((h) => h.globs.some((g) => matches(file, g))).map((h) => h.lane);
}

// Decide a pull request. Pure: every input is passed in.
// leases: [{ epic, lease }] for every active lease, own epic included.
export function judgePr({ prNumber, prBody, epicParents = [], baseIsDefault = true, files, config, ownEpic, ownState, leases, trackedFiles = [] }) {
  const errors = [], warnings = [];
  const tiers = config.tiers || {};
  const allTier0 = files.length > 0 && files.every((f) => tierOf(f, tiers) === 0);
  const resolved = resolveEpic(prBody, epicParents);
  if (resolved.errors.length) return { ok: false, errors: resolved.errors, warnings };
  const epicNo = resolved.epic;
  if (epicNo === null) {
    // A pull request outside the flywheel must still keep out of leased files and held lanes.
    if (!allTier0) {
      const stacked = !baseIsDefault && /\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#\d+/i.test(prBody || "");
      const msg = stacked
        ? `PR #${prNumber} has no epic. Its base is not the default branch, so GitHub ignores its "Closes #" lines. Add a line "Epic: #<issue>".`
        : `PR #${prNumber} has no epic: it closes no sub-issue of an epic. Add "Closes #<unit>" for a unit of the epic, or a line "Epic: #<issue>".`;
      (config.requireEpic ? errors : warnings).push(msg);
    }
    // Tier 0 waives the epic, not another epic's territory or a held lane.
    for (const f of files) {
      for (const lane of hotLanesOf(f, config.hotFiles)) {
        const holder = leases.find((x) => (x.lease.hot || []).includes(lane));
        if (holder) errors.push(`${f}: hot-file lane "${lane}" is held by epic #${holder.epic} (${holder.lease.holder}).`);
      }
      const taker = leases.find((x) => x.lease.territory.some((g) => matches(f, g)));
      if (taker) errors.push(`${f} is in the territory of epic #${taker.epic} (${taker.lease.holder}). Coordinate on that epic before you change it.`);
    }
    return { ok: errors.length === 0, errors, warnings };
  }
  if (!ownEpic) {
    errors.push(`Epic #${epicNo} is not an open issue with the label "${config.epicLabel || "flow:epic"}".`);
    return { ok: false, errors, warnings };
  }
  if (!ownState.ok) {
    errors.push(...ownState.errors.map((e) => `Epic #${epicNo}: ${e}`));
    return { ok: false, errors, warnings };
  }
  const own = ownState.state.lease;
  if (!own || Date.parse(own.expires) <= Date.now()) {
    errors.push(`Epic #${epicNo} holds no active lease. The session renews the lease before it pushes.`);
    return { ok: false, errors, warnings };
  }
  const others = leases.filter((x) => x.epic !== epicNo);
  for (const f of files) {
    const lanes = hotLanesOf(f, config.hotFiles);
    if (lanes.length) {
      for (const lane of lanes) {
        if (!(own.hot || []).includes(lane)) errors.push(`${f} is in hot-file lane "${lane}", and epic #${epicNo} does not hold that lane.`);
        const holder = others.find((x) => (x.lease.hot || []).includes(lane));
        if (holder) errors.push(`${f}: hot-file lane "${lane}" is held by epic #${holder.epic} (${holder.lease.holder}).`);
      }
      continue;
    }
    const taker = others.find((x) => x.lease.territory.some((g) => matches(f, g)));
    if (taker) {
      errors.push(`${f} is in the territory of epic #${taker.epic} (${taker.lease.holder}, until ${taker.lease.expires}).`);
      continue;
    }
    if (tierOf(f, tiers) !== 0 && !own.territory.some((g) => matches(f, g))) {
      const msg = `${f} is outside the territory of epic #${epicNo}. Widen the lease, or move the change to the epic that owns the file.`;
      (config.strictTerritory ? errors : warnings).push(msg);
    }
  }
  // Two active leases must never overlap; report it, because the PR rides on one of them.
  for (const x of others) {
    if (territoriesOverlap(own.territory, x.lease.territory, trackedFiles))
      warnings.push(`The territory of epic #${epicNo} overlaps the territory of epic #${x.epic}. One of the two leases must shrink.`);
  }
  return { ok: errors.length === 0, errors, warnings };
}

// ---------- IO ----------

function env(name) {
  return process.env[name] || "";
}

function loadConfig() {
  const p = ".github/flow.json";
  if (!existsSync(p)) throw new Error(`${p} not found. Run the check from the repository root.`);
  return JSON.parse(readFileSync(p, "utf8"));
}

function trackedFiles() {
  try { return execFileSync("git", ["ls-files"], { encoding: "utf8", maxBuffer: 256 * 1024 * 1024, stdio: ["ignore", "pipe", "ignore"] }).split("\n").filter(Boolean); }
  catch { return []; }
}

async function gh(path) {
  const token = env("GITHUB_TOKEN") || env("GH_TOKEN");
  const out = [];
  let url = path.startsWith("http") ? path : `https://api.github.com${path}`;
  while (url) {
    const res = await fetch(url, { headers: { accept: "application/vnd.github+json", ...(token ? { authorization: `Bearer ${token}` } : {}), "x-github-api-version": "2022-11-28" } });
    if (!res.ok) throw new Error(`GET ${url}: ${res.status} ${await res.text()}`);
    const data = await res.json();
    if (!Array.isArray(data)) return data;
    out.push(...data);
    const next = /<([^>]+)>;\s*rel="next"/.exec(res.headers.get("link") || "");
    url = next ? next[1] : null;
  }
  return out;
}

const repo = () => {
  const r = env("GITHUB_REPOSITORY");
  if (!/^[^/]+\/[^/]+$/.test(r)) throw new Error("Set GITHUB_REPOSITORY to owner/name.");
  return r;
};

async function gql(query, variables) {
  const token = env("GITHUB_TOKEN") || env("GH_TOKEN");
  const res = await fetch("https://api.github.com/graphql", {
    method: "POST",
    headers: { "content-type": "application/json", ...(token ? { authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify({ query, variables }),
  });
  const data = await res.json();
  if (!res.ok || data.errors) throw new Error(`GraphQL: ${res.status} ${JSON.stringify(data.errors || data).slice(0, 500)}`);
  return data.data;
}

const PR_LINKS = `number body baseRefName repository { defaultBranchRef { name } } closingIssuesReferences(first: 50) { nodes { number parent { number labels(first: 30) { nodes { name } } } } }`;

function epicParentsOf(pr, label) {
  return (pr.closingIssuesReferences?.nodes || [])
    .map((u) => u.parent)
    .filter((p) => p && p.labels.nodes.some((l) => l.name === label))
    .map((p) => p.number);
}

// Epic number -> open PR numbers, by the standard link and by the override line.
async function openPrEpics(config) {
  const [owner, name] = repo().split("/");
  const label = config.epicLabel || "flow:epic";
  const m = new Map();
  let after = null;
  do {
    const d = await gql(`query($o:String!,$n:String!,$a:String){repository(owner:$o,name:$n){pullRequests(states:OPEN,first:50,after:$a){pageInfo{hasNextPage endCursor} nodes{${PR_LINKS}}}}}`, { o: owner, n: name, a: after });
    const page = d.repository.pullRequests;
    for (const pr of page.nodes) {
      const r = resolveEpic(pr.body, epicParentsOf(pr, label));
      if (r.epic !== null) m.set(r.epic, [...(m.get(r.epic) || []), pr.number]);
    }
    after = page.pageInfo.hasNextPage ? page.pageInfo.endCursor : null;
  } while (after);
  return m;
}

async function activeLeases(config) {
  const label = encodeURIComponent(config.epicLabel || "flow:epic");
  const issues = await gh(`/repos/${repo()}/issues?state=open&labels=${label}&per_page=100`);
  const pins = await openPrEpics(config);
  const out = [], broken = [];
  for (const i of issues) {
    if (i.pull_request) continue;
    const p = parseStateBlock(i.body, config.stateBlockMaxBytes || 6000);
    if (!p.ok) broken.push({ epic: i.number, errors: p.errors });
    if (!p.state || !p.leaseOk) continue;
    const pinnedBy = pins.get(i.number) || [];
    if (isActive(p.state.lease, Date.now(), pinnedBy.length > 0))
      out.push({ epic: i.number, title: i.title, lease: p.state.lease, ...(pinnedBy.length ? { pinnedBy } : {}) });
  }
  return { leases: out, broken };
}

async function cmdPr(n) {
  const config = loadConfig();
  const [owner, name] = repo().split("/");
  const label = config.epicLabel || "flow:epic";
  const pr = (await gql(`query($o:String!,$n:String!,$p:Int!){repository(owner:$o,name:$n){pullRequest(number:$p){${PR_LINKS}}}}`, { o: owner, n: name, p: n })).repository.pullRequest;
  const epicParents = epicParentsOf(pr, label);
  const files = (await gh(`/repos/${repo()}/pulls/${n}/files?per_page=100`)).flatMap((f) => (f.previous_filename ? [f.filename, f.previous_filename] : [f.filename]));
  const epicNo = resolveEpic(pr.body, epicParents).epic;
  let ownEpic = null, ownState = { ok: false, errors: ["not read"], state: null };
  if (epicNo !== null) {
    try {
      const i = await gh(`/repos/${repo()}/issues/${epicNo}`);
      if (i.state === "open" && !i.pull_request && i.labels.some((l) => l.name === label)) {
        ownEpic = i;
        ownState = parseStateBlock(i.body, config.stateBlockMaxBytes || 6000);
      }
    } catch { /* stays null */ }
  }
  const { leases } = await activeLeases(config);
  const baseIsDefault = pr.baseRefName === pr.repository?.defaultBranchRef?.name;
  const r = judgePr({ prNumber: n, prBody: pr.body, epicParents, baseIsDefault, files, config, ownEpic, ownState, leases, trackedFiles: trackedFiles() });
  report(r);
}

async function cmdLint(n) {
  const config = loadConfig();
  const i = await gh(`/repos/${repo()}/issues/${n}`);
  const p = parseStateBlock(i.body, config.stateBlockMaxBytes || 6000);
  const warnings = [];
  const pinned = p.ok && p.state.lease ? ((await openPrEpics(config)).get(n) || []).length > 0 : false;
  if (p.ok && isActive(p.state.lease, Date.now(), pinned)) {
    const { leases } = await activeLeases(config);
    const tracked = trackedFiles();
    for (const g of p.state.lease.territory)
      if (tracked.length && !tracked.some((f) => matches(f, g)))
        warnings.push(`The glob "${g}" matches no tracked file. Check the path, or keep it only for a file this epic creates.`);
    for (const x of leases.filter((x) => x.epic !== n)) {
      // Two sessions can write leases at the same moment; the lint is the guard. The higher epic number yields.
      if (territoriesOverlap(p.state.lease.territory, x.lease.territory, tracked))
        p.errors.push(`The territory overlaps the territory of epic #${x.epic} (${x.lease.holder}).${n > x.epic ? " This epic has the higher number, so it yields: shrink or release the lease." : ""}`);
      for (const lane of p.state.lease.hot || [])
        if ((x.lease.hot || []).includes(lane)) p.errors.push(`Hot-file lane "${lane}" is also held by epic #${x.epic}.`);
    }
    for (const lane of p.state.lease.hot || [])
      if (!(config.hotFiles || []).some((h) => h.lane === lane)) p.errors.push(`Hot-file lane "${lane}" is not in .github/flow.json.`);
  }
  report({ ok: p.errors.length === 0, errors: p.errors, warnings });
}

async function cmdLeases() {
  const config = loadConfig();
  console.log(JSON.stringify(await activeLeases(config), null, 2));
}

async function cmdOverlap(globs) {
  const config = loadConfig();
  const { leases } = await activeLeases(config);
  const tracked = trackedFiles();
  const hits = leases.filter((x) => territoriesOverlap(globs, x.lease.territory, tracked));
  const hot = (config.hotFiles || []).filter((h) => territoriesOverlap(globs, h.globs, tracked)).map((h) => h.lane);
  console.log(JSON.stringify({ overlaps: hits, hotLanesClaimed: hot }, null, 2));
  if (hits.length || hot.length) process.exitCode = 1;
}

async function cmdHot(lane) {
  const config = loadConfig();
  const { leases } = await activeLeases(config);
  const h = leases.find((x) => (x.lease.hot || []).includes(lane));
  if (h) console.log(JSON.stringify(h, null, 2));
}

function report(r) {
  for (const w of r.warnings) console.log(`::warning::${w}`);
  for (const e of r.errors) console.log(`::error::${e}`);
  console.log(r.ok ? "flow check: pass" : "flow check: FAIL");
  if (!r.ok) process.exitCode = 1;
}

const isMain = import.meta.url === `file://${process.argv[1]}` || process.argv[1]?.endsWith("flow-check.mjs");
if (isMain) {
  const [cmd, ...args] = process.argv.slice(2);
  const run = { pr: () => cmdPr(Number(args[0])), lint: () => cmdLint(Number(args[0])), leases: cmdLeases, overlap: () => cmdOverlap(args), hot: () => cmdHot(args[0]) }[cmd];
  if (!run) { console.error("usage: flow-check.mjs pr <n> | lint <issue> | leases | overlap <glob>... | hot <lane>"); process.exit(2); }
  run().catch((e) => { console.error(e.message); process.exit(2); });
}
