#!/usr/bin/env python3
"""flow move-to-github helper. Reads a files-tracker flywheel; never writes to GitHub.

  move.py parse  --root PROJECT_DIR --out DIR [--status PATH] [--index PATH] [--repo-dir PATH]
  move.py verify --plan DIR/move.json --repo OWNER/NAME --map PATH/published.json
                 [--decisions DIR/decisions.json] [--issues-file FILE] [--milestones-file FILE]
                 [--epic-label flow:epic]

parse reads STATUS.md, the root NEXT_SESSION.md and the workstream pointers, the epic files
and the requirement tables. It writes DIR/move.json and DIR/move.md: every item with its
state, the workstreams, the lines it could not place, and the parity of each requirement
(the status the table records against the status the GitHub tracker will derive).

verify reads the issues and milestones on GitHub after the publish. It fails when a story,
spike, infrastructure item or epic is open or closed against the plan, when a requirement's
derived status differs from the plan, or when the earliest open milestone is not the current
phase. decisions.json, which the session writes, holds the team's decisions on top of the
plan: {"stories": {"<STATUS.md line or map key>": {"key", "epic", "state", "requirements"}},
"requirements": {"<id>": "shipped|partial|open|none"}, "currentPhase": "<milestone title>",
"epics": {"<epic file>": "open|done"} for an epic a non-story unit keeps open,
"postMvp": ["<title>", ...] when the items come from another list than STATUS.md}.
--issues-file and --milestones-file read JSON lists instead of calling gh.

Keep DIR outside the repository: it holds the project's text. Run with `python3 -I`.
"""
import argparse, difflib, json, os, re, subprocess, sys

REQ_RE = re.compile(r"(?<![\w-])(N?FR-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*)")
DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
BOX_RE = re.compile(r"^\s*[-*]\s*\[( |x|X)\]\s*(.*)$")
ITEM_RE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+(.*)$")
ID_RE = re.compile(r"^(#\d+|[A-Za-z]{0,4}\d+(?:[.-][A-Za-z]{0,4}\d+)*|[A-Z]{1,4}-?[A-Za-z]{0,4}\d+(?:[.-][A-Za-z]{0,4}\d+)*)[:.]?\s+")
GIST_RE = re.compile(r"\s*(?:—|–|--?|\(|:)\s*\(?(\d{4}-\d{2}-\d{2})\)?\s*[:,—–-]?\s*")
EMOJI = {"✅": "done", "🟨": "building", "🟡": "building", "🚫": "blocked", "⬜": "todo"}
STATE_CAP = 6000
BLOCK_OVERHEAD = 450  # markers, headings and the JSON part of an empty state block


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def emoji_state(text):
    for e, s in EMOJI.items():
        if e in text:
            return s
    return None


def strip_emoji(text):
    for e in EMOJI:
        text = text.replace(e, "")
    return text.strip()


def norm(title):
    t = re.sub(r"[`*_\[\]]", "", title.lower())
    t = re.sub(r"^(?:story|spike|infra(?:structure)?)?\s*[a-z]{0,4}-?[a-z]{0,4}\d[\w.-]*\s*[:.—–-]\s*", "", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def split_line(text):
    """'E1-S2 Invoice totals — 2026-11-02: gist' -> (id, title, date, gist)."""
    text = strip_emoji(text)
    ident = None
    m = ID_RE.match(text)
    if m and re.search(r"\d", m.group(1)):
        ident, text = m.group(1), text[m.end():]
    m = GIST_RE.search(text)
    if m:
        return ident, text[:m.start()].strip(" —–-:"), m.group(1), text[m.end():].strip(" )")
    d = DATE_RE.search(text)
    parts = re.split(r"\s+[—–]\s+", text, maxsplit=1)
    return ident, parts[0].strip(" —–-:"), d.group(1) if d else None, parts[1].strip() if len(parts) > 1 else ""


def table_rows(lines, i):
    """Parse the markdown table that starts at lines[i]. Returns (header, rows, next index)."""
    def cells(l):
        return [c.strip() for c in l.strip().strip("|").split("|")]
    header = [c.lower() for c in cells(lines[i])]
    j, rows = i + 2, []
    while j < len(lines) and lines[j].strip().startswith("|"):
        rows.append(cells(lines[j]))
        j += 1
    return header, rows, j


# ---------- STATUS.md ----------

def parse_status(path):
    out = {"current_phase": None, "phases": [], "stories": [], "spikes": [], "infra": [],
           "decisions": [], "post_mvp": [], "unplaced": []}
    lines = read(path).splitlines()
    phase, sub, section = None, "stories", None
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        m = re.match(r"^\*\*Current phase:\s*(.+?)\*\*", s)
        if m:
            out["current_phase"] = m.group(1).strip()
        if s.startswith("## "):
            h = s[3:].strip()
            low = h.lower()
            if low.startswith("phase"):
                phase = {"name": h, "gate": "", "clauses": [], "gate_state": None}
                out["phases"].append(phase)
                section, sub = "phase", None
            elif "decision" in low:
                section, phase = "decisions", None
            elif "post-mvp" in low or "post mvp" in low or "backlog" in low:
                section, phase = "post_mvp", None
            else:
                section, phase = "other", None
            i += 1
            continue
        if s.startswith("### ") and section == "phase":
            low = s[4:].lower()
            sub = "spikes" if "spike" in low else "infra" if "infra" in low else "stories"
            i += 1
            continue
        if section == "phase" and phase is not None:
            m = re.match(r"^\*\*[^*]*gate[^*]*:?\*\*\s*:?\s*(.*)$", s, re.I)
            if m and not s.lower().startswith("**gate:**") and "phase" in s.lower():
                st = emoji_state(m.group(1))
                phase["gate_state"] = "done" if st == "done" else "open"
                i += 1
                continue
            m = re.match(r"^\**gate\b[^:*]*\**\s*:\**\s*(.*)$", s, re.I)
            if m:
                phase["gate"] = m.group(1).strip()
                sub = "gate"
                i += 1
                continue
            if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
                header, rows, i = table_rows(lines, i)
                if sub == "spikes" or "spike" in header:
                    for r in rows:
                        rec = dict(zip(header, r))
                        out["spikes"].append({
                            "phase": phase["name"], "id": rec.get("id", ""),
                            "title": rec.get("spike", rec.get("title", "")),
                            "blocks": rec.get("blocks", ""),
                            "state": emoji_state(rec.get("status", "")) or "todo",
                            "raw": " | ".join(r)})
                else:
                    out["unplaced"].append({"where": phase["name"], "line": "table: " + " | ".join(header)})
                continue
            m = BOX_RE.match(line)
            if m:
                done = m.group(1).lower() == "x"
                text = m.group(2)
                state = "done" if done else (emoji_state(text) or "todo")
                if sub == "gate":
                    phase["clauses"].append({"text": strip_emoji(text), "checked": done,
                                             "person": "👤" in text})
                else:
                    ident, title, date, gist = split_line(text)
                    rec = {"phase": phase["name"], "id": ident, "title": title, "state": state,
                           "date": date, "gist": gist, "raw": s}
                    out["infra" if sub == "infra" else "stories"].append(rec)
                i += 1
                continue
            if s and sub == "gate" and not s.startswith(("---", ">")):
                phase["gate"] += " " + s
        elif section == "decisions":
            m = BOX_RE.match(line)
            if m:
                out["decisions"].append({"text": m.group(2).strip(), "closed": m.group(1).lower() == "x"})
        elif section == "post_mvp":
            m = ITEM_RE.match(line)
            if m:
                out["post_mvp"].append({"title": m.group(1).strip(), "raw": s})
            elif s and not s.startswith((">", "---", "<")):
                parts = [x.strip() for x in re.split(r"\s+[·•;]\s+", s) if x.strip()]
                if len(parts) > 1:
                    out["post_mvp"] += [{"title": x, "raw": s} for x in parts]
                else:
                    out["unplaced"].append({"where": "post-MVP", "line": s})
        i += 1
    for p in out["phases"]:
        p["gate"] = p["gate"].strip()
        p["gate_form"] = "clauses" if p["clauses"] else "prose"
        if p["gate_state"] is None:
            p["gate_state"] = "open"
    return out


# ---------- epic files ----------

def parse_epics(epics_dir):
    epics = []
    if not os.path.isdir(epics_dir):
        return epics
    for fn in sorted(os.listdir(epics_dir)):
        if not fn.endswith(".md"):
            continue
        text = read(os.path.join(epics_dir, fn))
        m = re.search(r"^#\s+(?:Epic:\s*)?(.+)$", text, re.M)
        epic = {"file": fn, "title": m.group(1).strip() if m else fn[:-3], "stories": [],
                "dependencies": "", "published": None}
        m = re.search(r"^Dependencies:\s*(.*)$", text, re.M)
        if m:
            epic["dependencies"] = m.group(1).strip()
        m = re.search(r"^Published:\s*(.*)$", text, re.M)
        if m:
            epic["published"] = m.group(1).strip()
        parts = re.split(r"^###\s+(.+)$", text, flags=re.M)
        for k in range(1, len(parts), 2):
            heading, body = parts[k].strip(), parts[k + 1]
            refs = re.search(r"\*\*Refs:\*\*\s*(.*)", body)
            epic["stories"].append({
                "heading": heading, "key": f"{fn}#{heading}",
                "requirements": sorted(set(REQ_RE.findall(refs.group(1)))) if refs else [],
                "has_criteria": bool(re.search(r"\*\*Acceptance Criteria", body))})
        epics.append(epic)
    return epics


def split_epics(epics):
    return [e for e in epics if e["stories"]], [e["file"] for e in epics if not e["stories"]]


HEAD_ID_RE = re.compile(r"^([A-Za-z]{0,4}-?[A-Za-z]{0,4}\d+(?:[.-][A-Za-z]{0,4}\d+)*)[:.]?\s")
RANGE_RE = re.compile(r"(?<![\w.-])([A-Za-z]{0,4}-?)(\d+)\.(\d+)\s*(?:to|–|—)\s*(?:\1)?(\d+)\.(\d+)(?![\w.-])")


def line_ids(text, known):
    """The story ids a compacted line names: '0.2, 1.1 to 1.6, 10.4 Picker, 10.5 Stick (date)'.
    Only ids that head an epic story count, and only before the line's first date."""
    head = DATE_RE.split(strip_emoji(text), maxsplit=1)[0]
    found = []
    for m in RANGE_RE.finditer(head):
        pre, a1, a2, b1, b2 = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
        if a1 == b1 and a2 <= b2:
            found += [f"{pre}{a1}.{k}" for k in range(a2, b2 + 1)]
    for m in re.finditer(r"(?<![\w.-])([A-Za-z]{0,4}-?[A-Za-z]{0,4}\d+(?:[.-][A-Za-z]{0,4}\d+)*)(?![\w-]|\.\d)", head):
        found.append(m.group(1))
    out = []
    for f in found:
        if f.lower() in known and known[f.lower()] not in out:
            out.append(known[f.lower()])
    return out


def match_stories(status, epics):
    """Join STATUS.md story lines to epic stories: exact title, then the id in the heading, then close titles."""
    by_norm = {}
    for e in epics:
        for s in e["stories"]:
            by_norm.setdefault(norm(s["heading"]), []).append((e, s))
    known = {}
    for e in epics:
        for s in e["stories"]:
            m = HEAD_ID_RE.match(s["heading"])
            if m:
                known.setdefault(m.group(1).lower(), (e, s))
    used, matches = set(), []
    for line in status["stories"]:
        ids = line_ids(line["raw"], known)
        if len(ids) > 1:
            for e, s in ids:
                if s["key"] in used:
                    continue
                used.add(s["key"])
                matches.append({**line, "id": HEAD_ID_RE.match(s["heading"]).group(1), "title": s["heading"],
                                "key": s["key"], "epic": e["file"], "matched_by": "id list",
                                "requirements": s["requirements"]})
            continue
        cand, how = by_norm.get(norm(line["title"]), []), "title"
        if not cand and line["id"]:
            rx = re.compile(r"(?<![\w.-])" + re.escape(line["id"]) + r"(?![\w.-])", re.I)
            cand = [(e, s) for e in epics for s in e["stories"] if rx.search(s["heading"])]
            how = "id"
        if not cand:
            n = norm(line["title"])
            scored = sorted(((difflib.SequenceMatcher(None, n, k).ratio(), k) for k in by_norm), reverse=True)
            if scored and scored[0][0] >= 0.85:
                cand, how = by_norm[scored[0][1]], "close title (%.2f)" % scored[0][0]
        cand = [c for c in cand if c[1]["key"] not in used]
        if len(cand) == 1:
            e, s = cand[0]
            used.add(s["key"])
            matches.append({**line, "key": s["key"], "epic": e["file"], "matched_by": how,
                            "requirements": s["requirements"]})
        else:
            matches.append({**line, "key": None, "epic": None,
                            "matched_by": "ambiguous" if cand else "none", "requirements": []})
    unlisted = [{"key": s["key"], "epic": e["file"], "requirements": s["requirements"]}
                for e in epics for s in e["stories"] if s["key"] not in used]
    return matches, unlisted


# ---------- requirement tables ----------

def classify(raw):
    low = raw.lower()
    for e, c in (("✅", "shipped"), ("🟨", "partial"), ("🟡", "partial"), ("⬜", "open"), ("🚫", "open")):
        if e in raw:
            return c
    if "defer" in low:
        return "deferred"
    if "amend" in low:
        return "amended"
    if "partial" in low or "🟨" in raw or "🟡" in raw:
        return "partial"
    if "✅" in raw or "shipped" in low or re.search(r"\bdone\b", low):
        return "shipped"
    if "🚫" in raw or "blocked" in low:
        return "open"
    if "⬜" in raw or "open" in low or not raw.strip():
        return "open"
    return "unknown"


def parse_requirements(req_dir):
    rows = []
    if not os.path.isdir(req_dir):
        return rows
    for fn in sorted(os.listdir(req_dir)):
        if not fn.endswith(".md"):
            continue
        lines = read(os.path.join(req_dir, fn)).splitlines()
        i = 0
        while i < len(lines):
            if lines[i].strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
                header, body, i = table_rows(lines, i)
                if "status" not in header:
                    continue
                si = header.index("status")
                for r in body:
                    rid = next((m.group(1) for c in r for m in [REQ_RE.search(c)] if m), None)
                    if rid and si < len(r):
                        rows.append({"id": rid, "file": fn, "status": r[si], "class": classify(r[si])})
                continue
            i += 1
    return rows


def derive(states):
    """The status the GitHub tracker derives from the stories that cite a requirement."""
    if not states:
        return "none"
    done = sum(1 for s in states if s == "done")
    return "shipped" if done == len(states) else "partial" if done else "open"


def parity(rows, stories, unlisted):
    cites = {}
    for s in stories:
        if s["key"]:
            for r in s["requirements"]:
                cites.setdefault(r, []).append(s["state"])
    for s in unlisted:
        for r in s["requirements"]:
            cites.setdefault(r, []).append("todo")
    out = []
    for row in rows:
        d = derive(cites.get(row["id"], []))
        t = row["class"]
        if t == d or (t == "open" and d in ("open", "none")):
            finding = None
        elif t == "shipped" and d == "none":
            finding = "shipped, and no story carries it"
        elif t in ("deferred", "amended") and d in ("none", "open"):
            finding = None
        elif t == "partial" and d in ("partial", "open", "none"):
            finding = None if d == "partial" else "partial in the table; the stories say " + d
        elif t == "partial" and d == "shipped":
            finding = "partial in the table; every story that cites it is done"
        else:
            finding = f"the table says {t}; the stories say {d}"
        keep = t in ("deferred", "amended", "partial", "unknown") or bool(re.search(r"\b(?:amend|defer)", row["status"], re.I))
        out.append({**row, "derived": d, "finding": finding, "keep_as_amendment": keep})
    return out


# ---------- pointers ----------

def sections(text):
    out, key = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+)$", line)
        if m:
            h = m.group(1).lower()
            key = ("operational" if "operational" in h else "queue" if "need" in h else
                   "goal" if "goal" in h else "baseline" if "baseline" in h else None)
            if key:
                out[key] = ""
            continue
        if key:
            out[key] += line + "\n"
    return {k: v.strip() for k, v in out.items()}


def queue_entries(text):
    entries, cur = [], None
    for line in text.splitlines():
        m = ITEM_RE.match(line)
        if m and not line.startswith((" ", "\t")):
            cur = m.group(1).strip()
            entries.append(cur)
        elif cur is not None and line.strip():
            entries[-1] += " " + line.strip()
    return [e for e in entries if not e.lower().startswith("(none")]


def first_seen(repo_dir, path, entry):
    probe = re.sub(r"\s+", " ", re.sub(r"\(since[^)]*\)", "", entry)).strip()[:40]
    if not probe or not repo_dir:
        return None
    r = subprocess.run(["git", "-C", repo_dir, "log", "--format=%as", "--reverse", "-S", probe, "--", path],
                       capture_output=True, text=True)
    dates = r.stdout.split()
    return dates[0] if r.returncode == 0 and dates else None


def parse_pointers(index_path, stories, repo_dir):
    if not os.path.exists(index_path):
        return []
    base = os.path.dirname(index_path)
    text = read(index_path)
    lines = text.splitlines()
    streams = []
    for i, l in enumerate(lines):
        if l.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            header, rows, _ = table_rows(lines, i)
            if "pointer" in header:
                for r in rows:
                    rec = dict(zip(header, r))
                    p = re.search(r"`([^`]+)`", rec.get("pointer", ""))
                    streams.append({"name": rec.get("workstream", r[0]), "owner": rec.get("owner", ""),
                                    "index_state": rec.get("state", ""),
                                    "pointer": p.group(1) if p else rec.get("pointer", ""), "dormant": False})
            break
    dormant = re.split(r"^##\s+Dormant\s*$", text, flags=re.M | re.I)
    if len(dormant) > 1:
        for l in dormant[1].splitlines():
            m = ITEM_RE.match(l)
            if m:
                name = re.split(r"[\s—–:(]", m.group(1).strip().strip("*`"), maxsplit=1)[0]
                streams.append({"name": name, "owner": "", "index_state": m.group(1).strip(),
                                "pointer": "", "dormant": True})
    if not streams:  # one stream: the root file is the pointer
        streams.append({"name": "main", "owner": "", "index_state": "", "pointer": os.path.basename(index_path),
                        "dormant": False})
    ids = {s["id"]: s for s in stories if s.get("id")}
    for w in streams:
        w["parked"] = w["index_state"].lower().startswith("parked")
        path = None
        for cand in (os.path.join(base, w["pointer"]), os.path.join(repo_dir or base, w["pointer"])):
            if w["pointer"] and os.path.isfile(cand):
                path = cand
                break
        if not path and w["dormant"]:
            for cand in (os.path.join(base, "workstreams", w["name"], "NEXT_SESSION.md"),):
                if os.path.isfile(cand):
                    path = cand
        w["pointer_path"] = path
        if not path:
            w.update({"sections": {}, "queue": [], "names": [], "epics": [], "bytes": 0, "over_cap": False})
            continue
        sec = sections(read(path))
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(repo_dir)) if repo_dir else path
        q = []
        for e in queue_entries(sec.get("queue", "")):
            m = re.search(r"since\s+(\d{4}-\d{2}-\d{2})", e)
            q.append({"text": e, "since": m.group(1) if m else first_seen(repo_dir, rel, e),
                      "since_from": "entry" if m else "git log"})
        goal = sec.get("goal", "")
        named = []
        for sid, s in ids.items():
            if re.search(r"(?<![\w.-])" + re.escape(sid) + r"(?![\w.-])", goal):
                named.append(s)
        for s in stories:
            if s not in named and s["title"] and len(s["title"]) > 8 and s["title"].lower() in goal.lower():
                named.append(s)
        live = [s for s in named if s["state"] != "done" and s["epic"]]
        epics = []
        for s in live:
            if s["epic"] not in epics:
                epics.append(s["epic"])
        size = sum(len(v.encode()) for k, v in sec.items()) + BLOCK_OVERHEAD
        w.update({"sections": sec, "queue": q,
                  "names": [{"id": s["id"], "title": s["title"], "state": s["state"], "epic": s["epic"]} for s in named],
                  "epics": epics, "bytes": size, "over_cap": size > STATE_CAP})
    return streams


# ---------- commands ----------

def find(root, *names):
    for n in names:
        p = os.path.join(root, n)
        if os.path.exists(p):
            return p
    return None


def parse(a):
    root = os.path.abspath(a.root)
    status_path = a.status or find(root, "STATUS.md", "docs/STATUS.md")
    if not status_path:
        sys.exit(f"No STATUS.md under {root}. Pass --status.")
    index_path = a.index or find(root, "NEXT_SESSION.md", "docs/NEXT_SESSION.md") or ""
    repo_dir = a.repo_dir
    if not repo_dir:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        repo_dir = r.stdout.strip() if r.returncode == 0 else None
    status = parse_status(status_path)
    epics, not_epics = split_epics(parse_epics(os.path.join(root, "plan", "epics")))
    stories, unlisted = match_stories(status, epics)
    rows = parse_requirements(os.path.join(root, "requirements"))
    par = parity(rows, stories, unlisted)
    streams = parse_pointers(index_path, stories, repo_dir)
    phase_of = {}
    for s in stories:
        if s["epic"]:
            phase_of.setdefault(s["epic"], [])
            if s["phase"] not in phase_of[s["epic"]]:
                phase_of[s["epic"]].append(s["phase"])
    for e in epics:
        ph = phase_of.get(e["file"], [])
        e["phases"] = ph
        e["counts"] = {k: sum(1 for s in stories if s["epic"] == e["file"] and s["state"] == k)
                       for k in ("done", "building", "blocked", "todo")}
        e["counts"]["unlisted"] = sum(1 for s in unlisted if s["epic"] == e["file"])
        total = sum(e["counts"].values())
        e["all_done"] = total > 0 and e["counts"]["done"] == total
    infra_ids = {i["id"] for i in status["infra"] if i["id"] and i["id"].startswith("#")}
    hash_refs = []
    def scan(where, text):
        for m in re.finditer(r"(?<![\w&/])#\d+\b", text or ""):
            if m.group(0) in infra_ids:
                hash_refs.append({"where": where, "ref": m.group(0)})
    for w in streams:
        for k, v in w["sections"].items():
            scan(f"pointer {w['name']}: {k}", v)
    for s in stories:
        scan(f"STATUS.md: {s['raw']}", s["gist"])
    for sp in status["spikes"]:
        scan(f"spike {sp['id']}", sp["blocks"])
    plan = {"root": root, "status": status_path, "index": index_path or None,
            "current_phase": status["current_phase"], "phases": status["phases"], "epics": epics,
            "stories": stories, "unlisted_stories": unlisted, "spikes": status["spikes"],
            "infra": status["infra"], "decisions": status["decisions"], "post_mvp": status["post_mvp"],
            "unplaced": status["unplaced"], "requirements": par, "workstreams": streams,
            "infra_hash_refs": hash_refs, "not_epics": not_epics}
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "move.json"), "w") as f:
        json.dump(plan, f, indent=1, ensure_ascii=False)
    with open(os.path.join(a.out, "move.md"), "w") as f:
        f.write(report(plan))
    print(os.path.join(a.out, "move.md"))


def report(p):
    L = ["# The move to GitHub — what the helper read", ""]
    L.append(f"Current phase: {p['current_phase'] or '(not stated)'}")
    L += ["", "## Phases", "", "| Phase | Gate | Clauses checked | Finding |", "|---|---|---|---|"]
    for ph in p["phases"]:
        c = ph["clauses"]
        n = sum(x["checked"] for x in c)
        bad = "gate done, a clause unchecked" if ph["gate_state"] == "done" and n < len(c) else ""
        L.append(f"| {ph['name']} | {ph['gate_state']} | {n}/{len(c)} | {bad} |")
    L += ["", "## Epics", "", "| Epic file | Phases | Done | Building | Blocked | To do | Not in STATUS.md |",
          "|---|---|---|---|---|---|---|"]
    for e in p["epics"]:
        c = e["counts"]
        L.append(f"| {e['file']} | {', '.join(e['phases']) or '(none)'} | {c['done']} | {c['building']} | "
                 f"{c['blocked']} | {c['todo']} | {c['unlisted']} |")
    lists = [s for s in p["stories"] if s["matched_by"] == "id list"]
    if lists:
        L += ["", f"{len(lists)} stories came from lines that list several ids. Each takes its line's state."]
    odd = [s for s in p["stories"] if s["matched_by"] not in ("title", "id list")]
    if odd:
        L += ["", "## Story lines to check", ""]
        for s in odd:
            L.append(f"- `{s['raw']}` — matched by {s['matched_by']}" + (f" to `{s['key']}`" if s["key"] else ""))
    if p["unlisted_stories"]:
        L += ["", "## Epic stories with no STATUS.md line", ""]
        L += [f"- `{s['key']}`" for s in p["unlisted_stories"]]
    L += ["", f"## Spikes: {len(p['spikes'])} · Infrastructure items: {len(p['infra'])} · "
          f"Open decisions: {sum(not d['closed'] for d in p['decisions'])} · Post-MVP items: {len(p['post_mvp'])}"]
    if p["infra_hash_refs"]:
        L += ["", "## Infrastructure ids that GitHub would read as issue numbers", ""]
        L += [f"- `{h['ref']}` in {h['where']}" for h in p["infra_hash_refs"]]
    if p.get("not_epics"):
        L += ["", "Files in `plan/epics/` with no stories (not published as epics): " + ", ".join(p["not_epics"])]
    done_epics = [e["file"] for e in p["epics"] if e["all_done"]]
    if done_epics:
        L += ["", "Epics with every story done (closed after the publish): " + ", ".join(done_epics)]
    if p["unplaced"]:
        L += ["", "## Lines the helper could not place", ""]
        L += [f"- {u['where']}: `{u['line']}`" for u in p["unplaced"]]
    f = [r for r in p["requirements"] if r["finding"]]
    L += ["", f"## Requirement parity: {len(p['requirements'])} rows, {len(f)} findings", ""]
    if f:
        L += ["| Row | File | Table | Stories | Finding |", "|---|---|---|---|---|"]
        L += [f"| {r['id']} | {r['file']} | {r['status']} | {r['derived']} | {r['finding']} |" for r in f]
    k = [r["id"] for r in p["requirements"] if r["keep_as_amendment"]]
    if k:
        L += ["", "Rows whose status becomes a dated amendment: " + ", ".join(k)]
    L += ["", "## Workstreams", "", "| Workstream | State | Epics its goal names | Queue entries | Block bytes |",
          "|---|---|---|---|---|"]
    for w in p["workstreams"]:
        st = "dormant" if w["dormant"] else "parked" if w["parked"] else "active"
        no_since = sum(1 for q in w["queue"] if not q["since"])
        qs = f"{len(w['queue'])}" + (f" ({no_since} with no date)" if no_since else "")
        size = f"{w['bytes']}" + (" — over the cap" if w["over_cap"] else "")
        L.append(f"| {w['name']} | {st} | {', '.join(w['epics']) or '(none)'} | {qs} | {size} |")
    return "\n".join(L) + "\n"


def load_gh(args, what):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{what}: " + r.stderr.strip()[:500])
    return json.loads(r.stdout)


def expected(plan, dec):
    """The plan with the team's decisions on top: the state each published item must have."""
    over = dec.get("stories", {})
    stories = []
    for s in plan["stories"]:
        d = over.get(s["raw"]) or (over.get(s["key"]) if s["key"] else None) or {}
        key = d.get("key", s["key"])
        if key:
            stories.append({"key": key, "epic": d.get("epic", s["epic"]), "state": d.get("state", s["state"]),
                            "requirements": d.get("requirements", s["requirements"])})
    for s in plan["unlisted_stories"]:
        d = over.get(s["key"], {})
        stories.append({"key": s["key"], "epic": s["epic"], "state": d.get("state", "todo"),
                        "requirements": s["requirements"]})
    return stories


def verify(a):
    plan = json.load(open(a.plan))
    dec = json.load(open(a.decisions)) if a.decisions else {}
    if a.issues_file:
        issues = json.load(open(a.issues_file))
    else:
        # gh issue list has no stateReason; the REST list has state_reason
        r = subprocess.run(["gh", "api", f"repos/{a.repo}/issues?state=all&per_page=100", "--paginate", "--jq",
                            '.[]|select(.pull_request==null)|{number, state:(.state|ascii_upcase), '
                            'stateReason:((.state_reason // "")|ascii_upcase), body, labels:[.labels[]|{name}]}|@json'],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit("gh api issues: " + r.stderr.strip()[:500])
        issues = [json.loads(l) for l in r.stdout.splitlines() if l.strip()]
    if a.milestones_file:
        milestones = json.load(open(a.milestones_file))
    elif a.repo:
        milestones = load_gh(["api", f"repos/{a.repo}/milestones?state=open&per_page=100"], "gh api milestones")
    else:
        milestones = None
    by_n = {i["number"]: i for i in issues}
    m = json.load(open(a.map)) if a.map else {}
    problems = []
    stories = expected(plan, dec)

    def check(kind, key, done):
        n = m.get(kind, {}).get(key)
        if n is None:
            problems.append(f"{key}: not in the map's {kind}")
            return
        i = by_n.get(n)
        if i is None:
            problems.append(f"#{n} ({key}): not found")
            return
        want = "CLOSED" if done else "OPEN"
        if i["state"] != want:
            problems.append(f"#{n} ({key}): {i['state'].lower()}, the plan says {want.lower()}")

    if a.map:
        for s in stories:
            check("stories", s["key"], s["state"] == "done")
        for sp in plan["spikes"]:
            check("spikes", sp["title"], sp["state"] == "done")
        for it in plan["infra"]:
            check("infra", it["title"], it["state"] == "done")
        for e in plan["epics"]:
            mine = [s for s in stories if s["epic"] == e["file"]]
            done = bool(mine) and all(s["state"] == "done" for s in mine)
            check("epics", e["file"], dec.get("epics", {}).get(e["file"], "done" if done else "open") == "done")
        for title in dec.get("postMvp") or [pm["title"] for pm in plan["post_mvp"]]:
            if title not in m.get("postMvp", {}):
                problems.append(f"{title}: not in the map's postMvp")
    cites = {}
    for i in issues:
        if any(l["name"] == a.epic_label for l in i.get("labels", [])):
            continue
        if i["state"] == "CLOSED" and (i.get("stateReason") or "COMPLETED") != "COMPLETED":
            continue
        for line in re.findall(r"(?m)^Requirements:(.*)$", i.get("body") or ""):
            for rid in set(REQ_RE.findall(line)):
                cites.setdefault(rid, []).append("done" if i["state"] == "CLOSED" else "todo")
    planned = {}
    for s in stories:
        for rid in s["requirements"]:
            planned.setdefault(rid, []).append(s["state"])
    want_req = dec.get("requirements", {})
    agree = 0
    for r in plan["requirements"]:
        want = want_req.get(r["id"], derive(planned.get(r["id"], [])))
        live = derive(cites.get(r["id"], []))
        if live == want:
            agree += 1
        else:
            problems.append(f"{r['id']}: GitHub derives {live}; the plan says {want}; the table said {r['class']}")
    phase = dec.get("currentPhase", plan.get("current_phase"))
    if milestones is not None and phase:
        first = sorted(milestones, key=lambda x: (x.get("due_on") or "9999", x["number"]))
        got = first[0]["title"] if first else None
        if norm(got or "") != norm(phase):
            problems.append(f"current phase: the earliest open milestone is {got!r}; the plan says {phase!r}")
    print(f"{len(plan['requirements'])} requirement rows, {agree} agree.")
    for p in problems:
        print("MISMATCH " + p)
    sys.exit(1 if problems else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("parse")
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--status")
    p.add_argument("--index")
    p.add_argument("--repo-dir")
    p.set_defaults(fn=parse)
    v = sp.add_parser("verify")
    v.add_argument("--plan", required=True)
    v.add_argument("--repo")
    v.add_argument("--map")
    v.add_argument("--issues-file")
    v.add_argument("--milestones-file")
    v.add_argument("--decisions")
    v.add_argument("--epic-label", default="flow:epic")
    v.set_defaults(fn=verify)
    a = ap.parse_args()
    if a.cmd == "verify" and not (a.repo or a.issues_file):
        sys.exit("verify needs --repo or --issues-file")
    a.fn(a)


if __name__ == "__main__":
    main()
