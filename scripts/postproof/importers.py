"""Starter files, and plain inputs: a CSV table, or a folder of text files with pictures."""
import csv
import io
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw

from .data import POST, DataError, platforms, read_json, split_platform

LISTS = {"pictures": ";", "alt": "|", "platforms": ";", "notes": "|", "hashtags": " "}
NAMES = {"caption": "text", "copy": "text", "message": "text", "network": "platform", "channel": "platform", "type": "format", "language": "lang",
         "publish date": "date", "name": "title", "image": "pictures", "images": "pictures", "picture": "pictures", "photo": "pictures",
         "photos": "pictures", "media": "pictures", "alt text": "alt", "alts": "alt", "url": "link", "first comment": "comment", "first_comment": "comment",
         "tags": "hashtags", "note": "notes", "post": "text", "content": "text"}
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".gif")
VIDEOS = (".mp4", ".mov", ".m4v", ".webm")


def slug(s):
    return re.sub(r"[^\w]+", "-", s.lower()).strip("-_")[:60].rstrip("-")


def _entry(row, n, table):
    """One post from plain text fields."""
    d = {}
    for k, v in row.items():
        v = (v or "").strip()
        if not v:
            continue
        if k in LISTS:
            sep = "|" if k == "pictures" and ";" not in v and "|" in v else LISTS[k]
            d[k] = [x.strip() for x in (v.split() if k == "hashtags" else v.split(sep)) if x.strip()]
        else:
            d[k] = v
    keys = [k.strip() for k in re.split(r"[;,|+]", d.pop("platform", "")) if k.strip()] + d.pop("platforms", [])
    if not keys:
        raise DataError(f"row {n}: no platform")
    if "format" in d:
        keys = [k if "/" in k else f"{k}/{d['format']}" for k in keys]
        d.pop("format")
    keys = ["/".join(split_platform(k, table)) for k in keys]
    keys = [k.partition("/")[0] if k.partition("/")[2] == next(iter(table[k.partition("/")[0]]["formats"])) else k for k in keys]
    alts = d.pop("alt", [])
    if "pictures" in d:
        d["pictures"] = [{"file": f.replace("\\", "/"), "alt": alts[i] if i < len(alts) else ""} for i, f in enumerate(d["pictures"])]
    if "status" in d:
        d["status"] = {"draft": "question", "open": "question", "published": "posted", "done": "ready"}.get(d["status"].lower(), d["status"].lower())
    d["id"] = slug(d.get("id") or "-".join(x for x in (d.get("title") or d.get("text", "")[:40],) if x)) or f"post-{n}"
    return {"id": d.pop("id"), **({"platforms": keys} if len(keys) > 1 else {"platform": keys[0]}), **d}


def from_csv(path):
    text = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-16") if text[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig",):
        try:
            text = text.decode(enc) if isinstance(text, bytes) else text
        except UnicodeDecodeError:
            pass
    if isinstance(text, bytes):
        raise DataError(f"{Path(path).name} is not UTF-8: in a spreadsheet choose \"CSV UTF-8\" when saving")
    head = text.partition("\n")[0]
    delimiter = max(",;\t", key=head.count)
    table, posts, ignored = platforms(), [], []
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    names = {}
    for h in reader.fieldnames or []:
        k = (h or "").strip().lower()
        k = NAMES.get(k, k)
        if k in POST or k == "alt":
            names[h] = k
        elif k:
            ignored.append(h)
    if "platform" not in names.values() and "platforms" not in names.values():
        raise DataError("the table needs a column named platform")
    for n, row in enumerate(reader, 2):
        row = {names[h]: v for h, v in row.items() if h in names and isinstance(v, str)}
        if any(v.strip() for v in row.values()):
            posts.append(_entry(row, n, table))
    return posts, [f"column not used: {h}" for h in ignored]


def from_folder(path):
    """YYYY-MM-DD_platform_name.txt with pictures named the same (name.jpg, name-2.jpg), or one sub-folder per post holding
    any .txt and its pictures. A text file may start with "key: value" lines and a line "---"."""
    root, table, posts, warnings = Path(path), platforms(), [], []
    texts = sorted([f for f in root.glob("*.txt")] + [f for f in root.glob("*/*.txt")])
    for n, f in enumerate(texts, 1):
        if f.stem.lower().endswith((".alt", "-alt")):
            continue
        in_folder = f.parent != root
        name = f.parent.name if in_folder else f.stem
        text = f.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        row, m = {}, re.match(r"((?:[A-Za-z_ ]+:[^\n]*\n)+)-{3,}[ \t]*\n", text)
        if m:
            for line in m.group(1).splitlines():
                k, _, v = line.partition(":")
                k = NAMES.get(k.strip().lower(), k.strip().lower())
                if k in POST or k == "alt":
                    row[k] = v.strip()
                else:
                    warnings.append(f"{f.name}: line not used: {line}")
            text = text[m.end():]
        rest = []
        for part in re.split(r"[_ ]+", name):
            if "date" not in row and re.fullmatch(r"\d{4}-\d\d-\d\d", part):
                row["date"] = part
            elif "platform" not in row and "platforms" not in row and _is_platform(part, table):
                row["platform"] = part
            else:
                rest.append(part)
        if not row.get("platform") and not row.get("platforms"):
            warnings.append(f"skipped {f.relative_to(root).as_posix()}: no platform in its name or first lines")
            continue
        row.setdefault("title", " ".join(rest).replace("-", " ").strip() or name)
        row.setdefault("id", name)
        row["text"] = text
        near = sorted((x for x in f.parent.iterdir() if x.is_file() and (in_folder or re.fullmatch(re.escape(f.stem) + r"(?:[-_ ]?\d+)?", x.stem))),
                      key=lambda x: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", x.name.lower())])
        rel = lambda x: x.relative_to(root).as_posix()
        entry = _entry(row, n, table)
        pics = [x for x in near if x.suffix.lower() in PICTURES]
        if pics and "pictures" not in entry:
            alt = next((x for x in f.parent.glob("*.txt") if x.stem in (f.stem + ".alt", f.stem + "-alt")), None)
            alts = [re.sub(r"^\d+\.\s*", "", a) for a in alt.read_text(encoding="utf-8-sig").splitlines() if a.strip()] if alt else row.get("alt", "").split("|")
            entry["pictures"] = [{"file": rel(x), "alt": alts[i].strip() if i < len(alts) else ""} for i, x in enumerate(pics)]
        if video := next((x for x in near if x.suffix.lower() in VIDEOS), None):
            entry.setdefault("video", rel(video))
        posts.append(entry)
    return posts, warnings


def _is_platform(s, table):
    try:
        split_platform(s, table)
        return True
    except DataError:
        return False


def convert(source, target, brand=None, force=False):
    """Writes a posts.json from a CSV file or a folder. Returns (number of posts, warnings)."""
    source, target = Path(source), Path(target)
    if not source.exists():
        raise DataError(f"{source} does not exist")
    if target.exists() and not force:
        raise DataError(f"{target.name} is there already: add --force to replace it")
    posts, warnings = from_folder(source) if source.is_dir() else from_csv(source)
    if not posts:
        raise DataError("no posts found in the input")
    base = (source if source.is_dir() else source.parent).resolve()
    home = target.resolve().parent
    if base != home:  # paths in the new file are relative to the new file
        try:
            prefix = base.relative_to(home).as_posix()
        except ValueError:
            prefix = None
            warnings.append(f"the pictures are outside {home.name}: write the new file into the input folder, or run build with --allow")
        for p in posts:
            join = lambda f: f"{prefix}/{f}" if prefix else str(base / f)
            for x in p.get("pictures", []):
                x["file"] = join(x["file"])
            if "video" in p:
                p["video"] = join(p["video"])
    seen = {}
    for p in posts:
        k = p["id"]
        seen[k] = seen.get(k, 0) + 1
        if seen[k] > 1:
            p["id"] = f"{k}-{seen[k]}"
    old = read_json(brand) if brand else {}
    old = old.get("brand", old) if isinstance(old, dict) else {}
    data = {"brand": old or {"name": "Your brand", "handle": "yourbrand", "site": "https://example.com"}, "out": "proof", "posts": posts}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return len(posts), warnings


def starter(folder, keys):
    """A small project that builds at once: posts.json, a source document and one drawn picture."""
    folder, table = Path(folder), platforms()
    target = folder / "posts.json"
    if target.exists():
        raise DataError(f"{target} is there already")
    keys = ["/".join(split_platform(k, table)) for k in keys] if keys else ["facebook", "instagram", "x"]
    (folder / "sources").mkdir(parents=True, exist_ok=True)
    (folder / "pictures").mkdir(exist_ok=True)
    (folder / "sources" / "about.md").write_text("# About\n\nWe repair bicycles in one day. Bring your bike before nine and take it home the same evening.\n", encoding="utf-8")
    im = Image.new("RGB", (1080, 1350), "#e9e4d8")
    d = ImageDraw.Draw(im)
    for x in (330, 750):
        d.ellipse((x - 170, 640, x + 170, 980), outline="#2f3b45", width=18)
    d.line([(330, 810), (470, 560), (680, 560), (540, 810), (330, 810)], fill="#b5512f", width=20, joint="curve")
    d.line([(470, 560), (540, 810)], fill="#b5512f", width=20)
    d.line([(750, 810), (660, 500), (740, 480)], fill="#b5512f", width=20, joint="curve")
    im.save(folder / "pictures" / "bicycle.png")
    data = {
        "brand": {"name": "Example Bikes", "handle": "examplebikes", "accent": "#2f3b45", "site": "https://example.com"},
        "out": "proof",
        "sources": {"document": ["sources"]},
        "pictures": {"pictures/bicycle.png": {"origin": "drawn"}},
        "rules": {"utm": True, "avoid": ["best in town"]},
        "posts": [{
            "id": "one-day-repair", "title": "One-day repair", "platforms": keys, "lang": "en", "date": "2027-01-11", "status": "ready",
            "text": ["We repair bicycles in one day.", "Bring your bike before nine and it goes home with you the same evening.", "What does yours need?"],
            "hashtags": ["bikerepair"], "comment": "Book a day: {link}",
            "overrides": {"instagram": {"comment": ""}, "x": {"comment": "", "text": ["We repair bicycles in one day. What does yours need?", "{link}"]}},
            "pictures": [{"file": "pictures/bicycle.png", "alt": "Drawing of a bicycle"}],
            "link": "https://example.com/repair"}]}
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return target
