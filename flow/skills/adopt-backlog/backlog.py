#!/usr/bin/env python3
"""flow adopt-backlog helper. Read-only against GitHub.

  backlog.py gather  --repo OWNER/NAME --out DIR
                     [--project-owner O --project-number N --stage-field F --stages "A,B,(none)" --rank-field R]
                     [--label L] [--limit 300]
  backlog.py propose --in DIR [--checkout PATH] [--config PATH/.github/flow.json]
                     [--max-pr-files N] [--hot-threshold N] [--chain-limit N] [--no-link "glob,glob"]

gather writes DIR/items.json and DIR/raw.jsonl. propose reads them and writes
DIR/proposal.json and DIR/proposal.md. Neither command writes to GitHub.
Keep DIR outside the repository: it holds issue text.
Run with `python3 -I`. Needs the gh CLI; a Projects v2 scope needs `read:project`.

The patterns that recognise a team's conventions live in the `adopt` section of the
config (see flow's GitHub tracker reference). The defaults follow GitHub's own links (a real
parent issue, closing keywords) and phrasing that open-source projects widely use.
A flag on the command line overrides the config for one run.
"""
import argparse, collections, functools, json, os, re, subprocess, sys

PATH_RE = re.compile(r"(?<![\w./-])((?:[\w.-]+/)+[\w.-]+\.[A-Za-z0-9-]+)")
SYMBOL_RE = re.compile(r"\b([A-Z][a-z0-9]+(?:[A-Z][A-Za-z0-9]*)+|[a-z][a-z0-9]+(?:[A-Z][a-z0-9]+){1,})\b")

# Defaults for the config's `adopt` section. Each pattern's first capture group is an issue number.
ADOPT_DEFAULTS = {
    "titleParentPatterns": [r"\b(?:part|sub-?issue) of #(\d+)"],
    "bodyParentPatterns": [r"^\s*(?:part of|tracked (?:in|by)|parent(?: issue)?:)\s*#(\d+)"],
    "scopeEndPatterns": [r"\bout of scope\b", r"\bnon-goals?\b", r"\bmust not (?:touch|change)\b", r"\bdo not (?:touch|change)\b"],
    "bigPrTitlePatterns": [],
    "maxPrFiles": 40,
    "bundleDirs": ["packages", "apps", "libs", "services", "modules", "components"],
    "noLink": [".github/**"],
    "hotThreshold": 5,
    "chainLimit": 8,
    "maxFilesPerSymbol": 6,
    "umbrellaPrLimit": 5,
}
BUNDLE_DIRS = set(ADOPT_DEFAULTS["bundleDirs"])


def adopt_settings(cfg, a=None):
    """The `adopt` section, filled from the defaults, then overridden by command-line flags."""
    s = {**ADOPT_DEFAULTS, **(cfg.get("adopt") or {})}
    if a is not None:
        for flag, key in (("max_pr_files", "maxPrFiles"), ("hot_threshold", "hotThreshold"), ("chain_limit", "chainLimit")):
            if getattr(a, flag, None) is not None:
                s[key] = getattr(a, flag)
        if getattr(a, "no_link", None) is not None:
            s["noLink"] = [g.strip() for g in a.no_link.split(",") if g.strip()]
    flags = re.I | re.M
    s["_title"] = [re.compile(x, flags) for x in s["titleParentPatterns"]]
    s["_body"] = [re.compile(x, flags) for x in s["bodyParentPatterns"]]
    s["_scope_end"] = [re.compile(x, flags) for x in s["scopeEndPatterns"]]
    s["_big_title"] = [re.compile(x, flags) for x in s["bigPrTitlePatterns"]]
    return s


def numbers(patterns, text):
    out = set()
    for rx in patterns:
        for m in rx.finditer(text or ""):
            g = next((x for x in m.groups() if x), None)
            if g and g.isdigit():
                out.add(int(g))
    return out


def gh(args, **kw):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"gh {' '.join(args[:3])}: {r.stderr.strip()[:500]}")
    return r.stdout


def gather(a):
    os.makedirs(a.out, exist_ok=True)
    owner, name = a.repo.split("/")
    items = []
    if a.project_number:
        data = json.loads(gh(["project", "item-list", str(a.project_number), "--owner", a.project_owner or owner,
                              "--limit", "5000", "--format", "json"]))
        stages = {s.strip() for s in (a.stages or "").split(",") if s.strip()}
        key = (a.stage_field or "").lower()
        for it in data["items"]:
            c = it.get("content") or {}
            if c.get("type") != "Issue" or c.get("repository", a.repo) not in (a.repo, None):
                continue
            stage = it.get(key) if key else None
            # "(none)" selects the items that have no value in the stage field.
            if stages and (stage or "(none)") not in stages:
                continue
            fields = {k: v for k, v in it.items() if k not in ("content", "id", "title")}
            rank = it.get(a.rank_field.lower()) if a.rank_field else None
            items.append({"n": c["number"], "title": it.get("title"), "stage": stage, "rank": rank, "fields": fields})
    else:
        q = ["issue", "list", "-R", a.repo, "--state", "open", "--limit", str(a.limit), "--json", "number,title,labels"]
        if a.label:
            q += ["--label", a.label]
        for i in json.loads(gh(q)):
            items.append({"n": i["number"], "title": i["title"], "stage": None,
                          "fields": {"labels": [l["name"] for l in i["labels"]]}})
    json.dump(items, open(os.path.join(a.out, "items.json"), "w"), indent=1)
    pr_frag = "... on PullRequest{number state isDraft title changedFiles repository{nameWithOwner} files(first:100){nodes{path}}}"
    json.dump({"repo": a.repo}, open(os.path.join(a.out, "meta.json"), "w"))
    with open(os.path.join(a.out, "raw.jsonl"), "w") as out:
        nums = [i["n"] for i in items]
        for k in range(0, len(nums), 15):
            parts = [
                f'i{n}: issue(number:{n}){{number state title body parent{{number}} subIssues(first:50){{nodes{{number}}}} '
                f'timelineItems(first:60,itemTypes:[CONNECTED_EVENT,CROSS_REFERENCED_EVENT]){{nodes{{'
                f'... on CrossReferencedEvent{{willCloseTarget source{{{pr_frag}}}}} ... on ConnectedEvent{{subject{{{pr_frag}}}}}}}}}}}'
                for n in nums[k:k + 15]]
            q = f'{{repository(owner:"{owner}",name:"{name}"){{{" ".join(parts)}}}}}'
            data = json.loads(gh(["api", "graphql", "-f", f"query={q}"]))
            for v in data["data"]["repository"].values():
                if v:
                    out.write(json.dumps(v) + "\n")
    print(f"gathered {len(items)} items into {a.out}")


def load_config(path):
    if path and os.path.exists(path):
        return json.load(open(path))
    return {}


def glob_match(f, g):
    return _glob_rx(g).fullmatch(f) is not None


@functools.lru_cache(maxsize=None)
def _glob_rx(g):
    rx = ""
    i = 0
    while i < len(g):
        c = g[i]
        if c == "*":
            if g[i + 1:i + 2] == "*":
                i += 1
                if g[i + 1:i + 2] == "/":
                    i += 1
                    rx += "(?:.*/)?"
                else:
                    rx += ".*"
            else:
                rx += "[^/]*"
        elif c == "?":
            rx += "[^/]"
        else:
            rx += re.escape(c)
        i += 1
    return re.compile(rx)


def component(f):
    """The unit two cards must not both change: a module directory, or a file stem."""
    parts = f.split("/")
    stem = re.sub(r"(?:Test|Tests|_test|\.test|\.spec)$", "", parts[-1].split(".")[0])
    # A bundle directory (packages/<name>/..., components/<name>/...) is one component.
    for i, p in enumerate(parts[:-1]):
        if p in BUNDLE_DIRS and i + 1 < len(parts) - 1:
            return "/".join(parts[:i + 2])
    return "/".join(parts[:-1] + [stem])


def territory_globs(files, tracked=None):
    """Lease globs for a set of files. A bundle directory becomes `<dir>/**`. A single file
    stays an exact path, joined by its test and metadata siblings when a checkout lists them."""
    tracked = tracked if tracked is not None else TRACKED
    out = set()
    for f in files:
        c = component(f)
        if f.startswith(c + "/"):
            out.add(c + "/**")
            continue
        out.add(f)
        d, stem = os.path.dirname(f), re.sub(r"(?:Test|Tests|_test|\.test|\.spec)$", "", os.path.basename(f).split(".")[0])
        # Tests that live in their own directory, named after the item (Rust spec folders,
        # `__tests__/<name>/`): tests/specs/<group>/<camelName>/ for <snake_name>.rs.
        words = [w for w in stem.split("_") if w]
        names = {stem} | ({words[0] + "".join(w[:1].upper() + w[1:] for w in words[1:])} if words else set())
        for name in names:
            for td in TEST_DIRS_BY_NAME.get(name, []):
                out.add(td + "/**")
        for t in (TRACKED_BY_DIR.get(d, []) if tracked is TRACKED else tracked):
            if os.path.dirname(t) == d and re.fullmatch(re.escape(stem) + r"(?:Test|Tests|_test|\.test|\.spec)?", os.path.basename(t).split(".")[0]):
                out.add(t)
    return sorted(out)


TRACKED = []
TRACKED_SET = set()
TRACKED_BY_DIR = collections.defaultdict(list)
TEST_DIRS_BY_NAME = collections.defaultdict(list)
TRACKED_DIRS = set()


def propose(a):
    global TRACKED, BUNDLE_DIRS
    cfg = load_config(a.config)
    ad = adopt_settings(cfg, a)
    BUNDLE_DIRS = set(ad["bundleDirs"])
    hot_cfg = cfg.get("hotFiles", [])
    tier0 = cfg.get("tiers", {}).get("0", ["docs/**", "**/*.md"])
    items = {i["n"]: i for i in json.load(open(os.path.join(a.inp, "items.json")))}
    raw = [json.loads(l) for l in open(os.path.join(a.inp, "raw.jsonl"))]
    meta_path = os.path.join(a.inp, "meta.json")
    this_repo = json.load(open(meta_path)).get("repo") if os.path.exists(meta_path) else None
    tracked = []
    by_stem = collections.defaultdict(list)

    def is_path(p):
        """A path a spec names. With a checkout, it must exist there (a version string such as
        `node/20.1.0` or a URL fragment does not). Without one, its extension must hold a letter."""
        if p.startswith(("http", "www.")):
            return False
        if TRACKED:
            # A file the card creates does not exist yet; its directory does.
            return p in TRACKED_SET or os.path.dirname(p) in TRACKED_DIRS
        return re.search(r"\.[A-Za-z][A-Za-z0-9-]*$", p) is not None
    if a.checkout:
        tracked = subprocess.run(["git", "-C", a.checkout, "ls-files"], capture_output=True, text=True).stdout.split()
        TRACKED = tracked
        TRACKED_SET.update(tracked)
        TRACKED_DIRS.update(os.path.dirname(f) for f in tracked)
        for f in tracked:
            TRACKED_BY_DIR[os.path.dirname(f)].append(f)
        for d in TRACKED_DIRS:
            if re.search(r"(?:^|/)(?:tests?|specs?|__tests__)(?:/|$)", d):
                TEST_DIRS_BY_NAME[os.path.basename(d)].append(d)
        for f in tracked:
            stem = os.path.basename(f).split(".")[0]
            by_stem[stem].append(f)
            if "_" in stem.strip("_"):
                # Rust, Python and Go name files in snake_case; specs name the item in camelCase.
                words = [w for w in stem.split("_") if w]
                camel = words[0] + "".join(w[:1].upper() + w[1:] for w in words[1:])
                for k in {camel, camel[:1].upper() + camel[1:]}:
                    by_stem[k].append(f)
            if len(f.split("/")) > 2 and f.split("/")[-3] in BUNDLE_DIRS:
                by_stem[f.split("/")[-2]].append(f)
    recs, drift = [], []
    for r in raw:
        n = r["number"]
        if r["state"] != "OPEN":
            drift.append({"n": n, "title": r["title"], "issue": "closed, but still in the selected stages"})
            continue
        body = r["body"] or ""
        cuts = [m for rx in ad["_scope_end"] for m in [rx.search(body)] if m]
        cut = min(cuts, key=lambda m: m.start()) if cuts else None
        scope_text, forbidden_text = (body[:cut.start()], body[cut.start():cut.start() + 2000]) if cut else (body, "")
        named = {p for p in (x.rstrip(".,)`") for x in PATH_RE.findall(scope_text)) if is_path(p)}
        forbidden = {p for p in (x.rstrip(".,)`") for x in PATH_RE.findall(forbidden_text)) if is_path(p)}
        title_symbols = set(SYMBOL_RE.findall(r["title"] or ""))
        symbols, resolved, title_resolved = title_symbols | set(SYMBOL_RE.findall(scope_text)), set(), set()
        if by_stem:
            for s in symbols:
                hits = by_stem.get(s, [])
                # A name that many files share (a rule name in fixtures, a common class name)
                # tells nothing about which file a card changes.
                if 0 < len(hits) <= ad["maxFilesPerSymbol"]:
                    resolved.update(hits)
                    if s in title_symbols:
                        title_resolved.update(hits)
        prs, open_prs, linked = [], [], set()
        pr_files = set()
        for t in r["timelineItems"]["nodes"]:
            pr = t.get("source") or t.get("subject")
            if not pr or not pr.get("number"):
                continue
            # A cross-reference from a fork or another project is not this repository's work.
            if this_repo and (pr.get("repository") or {}).get("nameWithOwner", this_repo).lower() != this_repo.lower():
                continue
            linked.add(pr["number"])
            big = (pr.get("changedFiles") or 0) > ad["maxPrFiles"] or any(rx.search(pr["title"] or "") for rx in ad["_big_title"])
            closes = t.get("willCloseTarget", True) if "source" in t else True
            if pr["state"] == "OPEN":
                open_prs.append(pr["number"])
            # Only a pull request that closes the card is evidence of the card's files.
            # One that merely mentions it may be about something else.
            if big or not closes:
                continue
            prs.append(pr["number"])
            pr_files |= {x["path"] for x in pr["files"]["nodes"]}
        files = sorted((named | resolved | pr_files) - forbidden)
        # Strong evidence joins cards: a path the spec names, the item the title names, the
        # files of a closing pull request. A name in the body only hints at the territory.
        link_files = sorted((named | title_resolved | pr_files) - forbidden)
        refs = numbers(ad["_title"], r["title"]) | numbers(ad["_body"], body)
        # An umbrella is an epic already: it has sub-issues, or many pull requests point at it.
        # Its files say nothing about one unit of work, so they never join two cards.
        umbrella = bool((r.get("subIssues") or {}).get("nodes")) or len(linked) > ad["umbrellaPrLimit"]
        recs.append({"n": n, "title": r["title"], "stage": items.get(n, {}).get("stage"),
                     "rank": items.get(n, {}).get("rank"),
                     "parents": sorted(refs - {n}), "gh_parent": (r.get("parent") or {}).get("number"),
                     "files": files, "link_files": link_files,
                     "title_items": sorted({component(f) for f in title_resolved}), "named_paths": sorted(named), "resolved": sorted(resolved),
                     "prs": sorted(set(prs)), "open_prs": sorted(set(open_prs)), "umbrella": umbrella,
                     "symbols_unresolved": sorted(symbols)[:30] if not by_stem else []})
    if not recs:
        sys.exit("No open items in scope.")


    def is_tier0(f):
        return any(glob_match(f, g) for g in tier0)

    def hot_lane(f):
        for h in hot_cfg:
            if any(glob_match(f, g) for g in h["globs"]):
                return h["lane"]
        return None

    comp_count = collections.Counter(c for r in recs if not r["umbrella"] for c in {component(f) for f in r["link_files"]
                                                                if not (is_tier0(f) or hot_lane(f) or any(glob_match(f, g) for g in ad["noLink"]))})
    discovered_hot = sorted(c for c, k in comp_count.items() if k >= ad["hotThreshold"])

    no_link = ad["noLink"]

    def link_key(f):
        if is_tier0(f) or hot_lane(f) or any(glob_match(f, g) for g in no_link):
            return None
        c = component(f)
        return None if c in discovered_hot else c

    nums = {r["n"] for r in recs}
    parent_of = {r["n"]: (r["gh_parent"] or (r["parents"][0] if r["parents"] else None)) for r in recs}

    def family_root(n):
        """Follow parent links to the top; a parent outside the scope is still the family name."""
        seen = set()
        while parent_of.get(n) and n not in seen:
            seen.add(n)
            n = parent_of[n]
        return n

    par = {n: n for n in nums}

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def union(x, y):
        par[find(x)] = find(y)

    # Parent links first: they are what a person wrote.
    fam = collections.defaultdict(set)
    for r in recs:
        fam[r["gh_parent"] or (r["parents"][0] if r["parents"] else r["n"])].add(r["n"])
        for p in r["parents"]:
            if p in nums:
                union(r["n"], p)
    for root, ns in fam.items():
        ns = list(ns | ({root} & nums))
        for x in ns[1:]:
            union(ns[0], x)
    # Component links second.
    by_comp = collections.defaultdict(set)
    for r in recs:
        if r["umbrella"]:
            continue
        for f in r["link_files"]:
            k = link_key(f)
            if k:
                by_comp[k].add(r["n"])
    comp_unions = collections.defaultdict(set)
    for k, ns in by_comp.items():
        ns = sorted(ns)
        for x in ns[1:]:
            if find(x) != find(ns[0]):
                comp_unions[k].update(ns)
            union(ns[0], x)
    groups = collections.defaultdict(list)
    for r in recs:
        groups[find(r["n"])].append(r)

    def split_by_title(g):
        """Inside a chain, the cards whose titles name the same item (a rule, a class)."""
        by_item = collections.defaultdict(set)
        for r in g:
            if not r["umbrella"]:
                for it in r["title_items"]:
                    by_item[it].add(r["n"])
        return {it: sorted(ns) for it, ns in sorted(by_item.items()) if len(ns) > 1}
    out = []
    for g in sorted(groups.values(), key=lambda g: (-len(g), min((x["rank"] if isinstance(x["rank"], (int, float)) else 1e9) for x in g))):
        ns = {r["n"] for r in g}
        # The territory comes from strong evidence. A name in a body only hints: a card that
        # lists twenty rule names must not lease every one of them.
        files = {f for r in g if not r["umbrella"] for f in r["link_files"]}
        hints = sorted({f for r in g if not r["umbrella"] for f in r["files"]} - files)
        territory = territory_globs([f for f in files if link_key(f)])
        hot = sorted({hot_lane(f) for f in files if hot_lane(f)} | {component(f) for f in files if component(f) in discovered_hot})
        fam_of = {r["n"]: family_root(r["n"]) for r in g}
        families = sorted(set(fam_of.values()))
        split = collections.defaultdict(list)
        for r in g:
            split[fam_of[r["n"]]].append(r["n"])
        out.append({
            "cards": [{k: r[k] for k in ("n", "title", "stage", "rank", "open_prs", "umbrella")} for r in sorted(g, key=lambda r: r["n"])],
            "territory": territory, "territory_hints": hints[:40], "hot": hot, "families": families,
            # One family is one epic however large. Several families joined only by shared
            # code are a chain to split.
            "chained": len(families) > 1 and (len(g) > ad["chainLimit"] or len(families) > 3),
            "linked_by_components": sorted(k for k, v in comp_unions.items() if v & ns)[:20],
            "no_files": [r["n"] for r in g if not r["files"]],
            "split_by_family": {str(k): sorted(v) for k, v in sorted(split.items())},
            "split_by_title_item": split_by_title(g),
        })
    for i, e in enumerate(out, 1):
        e["id"] = f"E{i}"
    report = {
        "scope": len(raw), "open": len(recs), "drift": drift,
        "with_open_pr": [r["n"] for r in recs if r["open_prs"]],
        "no_files": [r["n"] for r in recs if not r["files"]],
        "discovered_hot_components": discovered_hot,
        "umbrellas": [{"n": r["n"], "title": r["title"]} for r in recs if r["umbrella"]],
        "groups": out,
        "cards": recs,
    }
    json.dump(report, open(os.path.join(a.inp, "proposal.json"), "w"), indent=1)
    md = [f"# adopt-backlog proposal (read-only)\n",
          f"- Items in scope: {len(raw)}; open: {len(recs)}; closed but still staged: {len(drift)}",
          f"- Open cards with an open PR already: {len(report['with_open_pr'])}",
          f"- Open cards with no file evidence: {len(report['no_files'])}",
          f"- Umbrella issues (sub-issues, or more than {ad['umbrellaPrLimit']} linked pull requests) — existing epics, not units: "
          f"{', '.join('#' + str(u['n']) for u in report['umbrellas']) or 'none'}",
          f"- Components that {ad['hotThreshold']} or more cards touch (hot-lane candidates; titled = how many of those cards name it "
          f"in the title — mostly titled means an epic, not a lane): "
          f"{', '.join(c + ' (' + str(comp_count[c]) + ', titled ' + str(sum(c in r['title_items'] for r in recs)) + ')' for c in discovered_hot) or 'none'}\n"]
    for e in out:
        if len(e["cards"]) < 2:
            continue
        flag = " — CHAINED: split it by family before you propose it" if e["chained"] else ""
        md.append(f"## {e['id']}: {len(e['cards'])} cards, families {', '.join('#'+str(f) for f in e['families'])}{flag}\n")
        md.append("| Card | Stage | Open PRs | Title |\n|---|---|---|---|")
        for c in e["cards"]:
            md.append(f"| #{c['n']}{' (umbrella)' if c.get('umbrella') else ''} | {c['stage'] or ''} | {', '.join('#'+str(p) for p in c['open_prs'])} | {(c['title'] or '')[:90]} |")
        md.append(f"\nTerritory ({len(e['territory'])}): {', '.join(e['territory'][:15])}{' …' if len(e['territory']) > 15 else ''}")
        md.append(f"Hot: {', '.join(e['hot']) or 'none'}")
        if e["chained"]:
            md.append("Suggested split by family: " + "; ".join(
                f"#{k}: {', '.join('#'+str(n) for n in v)}" for k, v in e["split_by_family"].items()))
            if e["split_by_title_item"]:
                md.append("Cards whose titles name the same item: " + "; ".join(
                    f"{k}: {', '.join('#'+str(n) for n in v)}" for k, v in e["split_by_title_item"].items()))
        if e["linked_by_components"]:
            md.append(f"Joined by shared components: {', '.join(e['linked_by_components'][:8])}")
        md.append("")
    singles = [e for e in out if len(e["cards"]) == 1]
    md.append(f"## Single cards: {len(singles)}\n")
    md.append("| Card | Stage | Files | Open PRs | Title |\n|---|---|---|---|---|")
    for e in singles:
        c = e["cards"][0]
        nf = next(len(r["files"]) for r in recs if r["n"] == c["n"])
        md.append(f"| #{c['n']} | {c['stage'] or ''} | {nf} | {', '.join('#'+str(p) for p in c['open_prs'])} | {(c['title'] or '')[:80]} |")
    if drift:
        md.append("\n## Board drift\n")
        md += [f"- #{d['n']} {d['issue']}: {d['title'][:80]}" for d in drift]
    open(os.path.join(a.inp, "proposal.md"), "w").write("\n".join(md) + "\n")
    print(f"open {len(recs)}; groups {sum(1 for e in out if len(e['cards']) > 1)} covering "
          f"{sum(len(e['cards']) for e in out if len(e['cards']) > 1)} cards; single {len(singles)}; "
          f"chained {sum(1 for e in out if e['chained'])}; drift {len(drift)}; with open PR {len(report['with_open_pr'])}")
    print(f"wrote {os.path.join(a.inp, 'proposal.md')}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    g = s.add_parser("gather")
    g.add_argument("--repo", required=True)
    g.add_argument("--out", required=True)
    g.add_argument("--project-owner")
    g.add_argument("--project-number", type=int)
    g.add_argument("--stage-field")
    g.add_argument("--stages")
    g.add_argument("--rank-field", help="the Project field the team orders by (a number, or a single-select such as Priority)")
    g.add_argument("--label")
    g.add_argument("--limit", type=int, default=300)
    q = s.add_parser("propose")
    q.add_argument("--in", dest="inp", required=True)
    q.add_argument("--checkout")
    q.add_argument("--config")
    q.add_argument("--max-pr-files", type=int)
    q.add_argument("--hot-threshold", type=int)
    q.add_argument("--chain-limit", type=int)
    q.add_argument("--no-link",
                   help="comma-separated globs whose files never join two cards (CI scripts, manifests)")
    a = p.parse_args()
    gather(a) if a.cmd == "gather" else propose(a)


if __name__ == "__main__":
    main()
