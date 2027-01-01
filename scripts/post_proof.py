#!/usr/bin/env python3
"""post-proof: one HTML page that shows planned social posts the way they will look, with notes on where everything comes from.

  python post_proof.py init FOLDER                 a starter project
  python post_proof.py import posts.csv            a CSV table or a folder of text files -> posts.json
  python post_proof.py check posts.json            limits and rules, nothing is written
  python post_proof.py sources posts.json          where the sentences and pictures come from, nothing is written
  python post_proof.py links posts.json            reads link preview cards from the web (the only command that goes online)
  python post_proof.py build posts.json            everything: page, notes, post folders
  python post_proof.py verify posts.json           checks a finished output folder
  python post_proof.py platforms [NAME]            the limits, with their sources

Exit codes: 0 fine, 1 problems found (a FAIL), 2 wrong input. "build" writes its files with exit code 0 or 1.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from postproof import build as builder  # noqa: E402
from postproof import importers, links, sources  # noqa: E402
from postproof.checks import check  # noqa: E402
from postproof.data import DataError, Project, fingerprint, platforms, read_json, sha, split_platform  # noqa: E402

__version__ = "1.0.1"


def report(project, checked, a, extra=(), result=None):
    """One line per problem. Returns the exit code."""
    problems = [(level, pid, msg) for pid, rows in checked.items() for level, msg in rows if level in ("FAIL", "WARN")]
    problems += [("WARN", "data", w) for w in [*project.warnings, *extra]]
    fails = sum(level == "FAIL" for level, _, _ in problems)
    warns = len(problems) - fails
    code = 1 if fails or (a.strict and warns) else 0
    states = {s: sum(p["status"] == s for p in project.posts) for s in ("ready", "question", "posted")}
    if a.json:
        print(json.dumps({"posts": len(project.posts), **states, "fail": fails, "warn": warns, "problems": [dict(zip(("level", "post", "message"), x)) for x in problems],
                          **(result or {}), "exit": code}, ensure_ascii=False, indent=1))
        return code
    for level, pid, msg in sorted(problems, key=lambda x: x[0]):
        print(f"{level} {pid}: {msg}")
    print(f"{len(project.posts)} posts on {len({p['platform'] for p in project.posts})} platforms: " + ", ".join(f"{n} {k}" for k, n in states.items() if n)
          + f" | {fails} FAIL, {warns} WARN")
    return code


def cmd_check(a):
    project = Project(a.data, a.out, a.allow)
    notes = sources.collect(project)
    return report(project, {p["id"]: check(project, p, notes["posts"][p["id"]]) for p in project.posts}, a, notes["warnings"])


def cmd_sources(a):
    project = Project(a.data, a.out, a.allow)
    notes = sources.collect(project)
    if a.json:
        print(json.dumps(notes, ensure_ascii=False, indent=1))
        return 0
    for w in notes["warnings"]:
        print(f"WARN {w}")
    for p in project.posts:
        d, k = notes["posts"][p["id"]], {}
        for r in d["text"]:
            k[r["k"]] = k.get(r["k"], 0) + 1
        media = [x["origin"] for x in d["pictures"] + ([d["video"]] if "video" in d else [])]
        print(f"{p['id']}: text " + (", ".join(f"{n} {x}" for x, n in k.items()) or "none") + "; pictures " + (", ".join(media) or "none"))
    print(f"compared with {notes['sources']} files | {sources.summary(notes)}")
    return 0


def cmd_build(a):
    project = Project(a.data, a.out, a.allow)
    stale = set()
    old = project.out / "notes.json"
    if a.keep_notes and old.is_file():
        notes = read_json(old)
        stale = {p["id"] for p in project.posts if notes["posts"].get(p["id"], {}).get("print") != fingerprint(p)}
    else:
        notes = sources.collect(project)
    pages, checked, warnings = builder.build(project, notes, stale, a.client, a.single_file, not a.no_folders, a.ui)
    if stale:
        warnings.append(f"notes are missing or older than the post: {', '.join(sorted(stale))}. Build without --keep-notes")
    paths = [str(project.out / n) for n in pages]
    code = report(project, checked, a, warnings, {"pages": paths})
    if not a.json:
        print(sources.summary(notes))
        print("\n".join(paths))
    return code


def cmd_verify(a):
    project = Project(a.data, a.out, a.allow)
    out, bad = project.out, []
    mark = out / builder.MARK
    if not mark.is_file():
        raise DataError(f"{out.name} has no output yet: run build first")
    made = read_json(mark)
    if made.get("data") != sha(project.file):
        bad.append("the page is older than the data file: run build again")
    bad += [f"missing file: {f}" for f in made["files"] if not (out / f).is_file()]
    notes = read_json(out / "notes.json")["posts"] if (out / "notes.json").is_file() else {}
    for p in project.posts:
        if notes.get(p["id"], {}).get("print") != fingerprint(p):
            bad.append(f"{p['id']}: the notes are older than the post")
        d = out / "posts" / builder.folder_name(p)
        if made.get("folders"):
            text = d / "text.txt"
            if p["body"] and (not text.is_file() or text.read_text(encoding="utf-8") != p["body"] + "\n"):
                bad.append(f"{p['id']}: text.txt in the post folder is not the text in the data")
    for page in sorted(out.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        found = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)
        data = json.loads(found.group(1)) if found else {"posts": [], "files": {}}
        if len(data["posts"]) != len(project.posts):
            bad.append(f"{page.name}: shows {len(data['posts'])} of {len(project.posts)} posts")
        for key, rel in data["files"].items():
            if not rel.startswith("data:") and not (out / rel).is_file():
                bad.append(f"{page.name}: {key} is missing")
        if re.search(r'"[A-Za-z]:\\\\|"/(?:home|Users)/|file://', html):
            bad.append(f"{page.name}: contains a path of this computer")
        if page.name == "client.html" and (data["withNotes"] or any("log" in p or "notes" in p for p in data["posts"])):
            bad.append("client.html: contains notes")
    if a.json:
        print(json.dumps({"problems": bad}, ensure_ascii=False, indent=1))
    else:
        print("\n".join(f"FAIL {b}" for b in bad) or f"clean: {len(made['files'])} files, {len(project.posts)} posts")
    return 1 if bad else 0


def cmd_links(a):
    project = Project(a.data, a.out, a.allow)
    known = project.raw.get("link_cards") or {}
    todo = [u for u in dict.fromkeys(p["page"] for p in project.posts if p["page"]) if a.all or not links.card(project, u)["title"]]
    folder, new, failed = project.root / "link-cards", {}, 0
    for u in todo:
        try:
            d = links.fetch(u, folder)
            if d.get("image"):
                d["image"] = "link-cards/" + d["image"]
            new[u] = d
            print(f"ok {u}: {d['title'] or '(no title)'}")
        except Exception as e:  # noqa: BLE001 - any network or picture error is reported for its address
            failed += 1
            print(f"FAIL {u}: {e}")
    if new:
        project.raw["link_cards"] = {**known, **new}
        project.file.write_text(json.dumps(project.raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(new)} read, {failed} failed, " + (f"saved in {project.file.name}" if new else "nothing saved"))
    return 1 if failed else 0


def cmd_import(a):
    target = Path(a.to) if a.to else (Path(a.input) / "posts.json" if Path(a.input).is_dir() else Path(a.input).with_suffix(".json"))
    n, warnings = importers.convert(a.input, target, a.brand, a.force)
    for w in warnings:
        print(f"WARN {w}")
    print(f"{n} posts -> {target}")
    if not a.brand:
        print('set "brand" in the new file, then run build')
    return 0


def cmd_init(a):
    f = importers.starter(a.folder, [k for k in re.split(r"[,; ]+", a.platforms or "") if k])
    print(f"{f}\nnext: python post_proof.py build \"{f}\"")
    return 0


def cmd_platforms(a):
    table = platforms()
    if a.json:
        print(json.dumps({k: v for k, v in table.items() if not a.name or k == split_platform(a.name, table)[0]}, ensure_ascii=False, indent=1))
        return 0
    if a.name:
        key = split_platform(a.name, table)[0]
        for fmt, f in table[key]["formats"].items():
            print(f"{key}/{fmt} (text counted as {f['count']})")
            for k, d in f["limits"].items():
                print(f"  {k}: {'about ' if d.get('approx') else ''}{d['value']}  [{d['checked']}] {d['source']}" + (f"\n      {d['note']}" if d.get("note") else ""))
            if not f["limits"]:
                print("  no published limit found")
        return 0
    print("platform/format            text      title  tags  pictures  shape   fold     (~ approximate, see: platforms NAME)")
    for key, v in table.items():
        for fmt, f in v["formats"].items():
            g = lambda *ks: next((("~" if f["limits"][k].get("approx") else "") + str(f["limits"][k]["value"]) for k in ks if k in f["limits"]), "-")
            shape = g("picture_ratio") if "picture_ratio" in f["limits"] else g("ratio_min") + ".." + g("ratio_max") if "ratio_min" in f["limits"] else "-"
            print(f"{key + '/' + fmt:26} {g('text_max'):9} {g('title_max'):6} {g('hashtags_max'):5} {g('pictures_max'):9} {shape:7} {g('fold_chars')}")
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="post_proof.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    def add(name, fn, text, data=True):
        s = sub.add_parser(name, help=text, description=text)
        s.set_defaults(fn=fn)
        if data:
            s.add_argument("data", help="the data file, posts.json")
            s.add_argument("--out", help='output folder (default: "out" in the data file, or proof)')
            s.add_argument("--allow", action="append", default=[], metavar="FOLDER", help="also allow files from this folder; can be repeated")
        s.add_argument("--json", action="store_true", help="print JSON")
        return s
    for name, fn, text in (("check", cmd_check, "limits and rules, nothing is written"), ("build", cmd_build, "page, notes and post folders")):
        s = add(name, fn, text)
        s.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
        if name == "build":
            s.add_argument("--client", action="store_true", help="also write client.html, a page without any notes in it")
            s.add_argument("--single-file", action="store_true", help="put pictures and videos inside the page")
            s.add_argument("--no-folders", action="store_true", help="leave out the post folders")
            s.add_argument("--keep-notes", action="store_true", help="reuse the notes of the last build (faster); outdated ones are marked")
            s.add_argument("--ui", default="en", help="language of the page itself: needs assets/ui.LANG.json (default en)")
    add("sources", cmd_sources, "where the sentences and pictures come from, nothing is written")
    add("verify", cmd_verify, "check a finished output folder")
    add("links", cmd_links, "read link preview cards from the web into the data file").add_argument("--all", action="store_true", help="read known cards again")
    s = add("import", cmd_import, "CSV table or folder of text files -> posts.json", data=False)
    s.add_argument("input")
    s.add_argument("--to", help="the file to write (default: beside the input)")
    s.add_argument("--brand", help='a JSON file with a "brand", for example an older posts.json')
    s.add_argument("--force", action="store_true", help="replace an existing file")
    s = add("init", cmd_init, "a starter project", data=False)
    s.add_argument("folder")
    s.add_argument("--platforms", help="comma separated, for example facebook,instagram/reel,x")
    add("platforms", cmd_platforms, "the limits, with their sources", data=False).add_argument("name", nargs="?")
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except DataError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
