"""Where every sentence and picture comes from, and what was changed on it.

Text: each sentence is compared with the documents, web pages and earlier drafts named in the data file.
  same      the same words, in the same order (case and punctuation may differ)
  reworded  at least 75% alike, five words or more; or an entry in "text_sources" that a person has checked
  new       no match: written for this post, by a person or a model
Pictures: the origin given in the data file, marks left by image generators, camera data, and a comparison with the
original file when one is given.
"""
import datetime as dt
import difflib
import fnmatch
import html
import json
import re
import shutil
import subprocess
import unicodedata
import zipfile

from PIL import Image, ImageOps, ImageStat

from . import ai_marks
from .data import DataError, fingerprint

KINDS = ("document", "website", "draft")
READS = (".txt", ".md", ".docx", ".html", ".htm", ".pdf", ".json", ".csv")
END = re.compile(r"(?<=[.!?…؟۔])[\"'”’»)\]]*\s+|(?<=[。！？])|\n+")
BULLET = re.compile(r"^(?:[-*•–]|#{1,6}|\d{1,2}[.)])\s+")
ABBREV = re.compile(r"(?:^|\s)(?:\d{1,3}|[IVX]+|[^\W\d_]|e\.g|i\.e|etc|vs|approx|no|nr|dr|mr|mrs|ms|st|z\.\s?b|bzw|ca)\.$", re.I)
WIDE = re.compile(r"[\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")  # scripts written without spaces: one word per letter
FORMATS = ["PNG", "JPEG", "WEBP", "GIF"]


def sentences(text):
    out, at = [], 0
    text = re.sub(r"https?://\S+", lambda m: m.group(0).replace(".", "\ue000"), text)
    for m in [*END.finditer(text), None]:
        piece = text[at:m.start() if m else len(text)]
        tail = m.group(0) if m else ""
        piece += re.match(r"[\"'”’»)\]]*", tail).group(0)
        at = m.end() if m else len(text)
        piece = piece.replace("\ue000", ".")
        if out and out[-1][1] and piece.strip() and (ABBREV.search(out[-1][0]) or piece.lstrip()[:1].islower()):
            out[-1][0] += " " + piece.strip()
            out[-1][1] = "\n" not in tail
        elif piece.strip():
            out.append([piece.strip(), "\n" not in tail])
    return [s for s, _ in out]


def words(s):
    s = unicodedata.normalize("NFKC", re.sub(r"https?://\S+", " ", s)).casefold().replace("’", "'")
    s = "".join(c if unicodedata.category(c)[0] in "LNM" else "" if c == "'" else " " for c in s)
    return WIDE.sub(lambda m: f" {m.group(0)} ", s).split()


def numbers(s):
    return {re.sub(r"[.,\s\u00a0](?=\d{3}\b)", "", n).replace(",", ".") for n in re.findall(r"\d+(?:[.,\u00a0]\d+)*", s)}


# ---------------------------------------------------------------- reading the sources
def _html_text(s):
    s = re.sub(r"<(script|style|template|noscript)\b.*?</\1\s*>|<!--.*?-->", "", s, flags=re.S | re.I)
    s = re.sub(r"</(p|h\d|li|div|summary|figcaption|a|dt|dd|td|th|button|title)\s*>|<br\b[^>]*>", "\n", re.sub(r"\s+", " ", s), flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def _docx_text(f):
    with zipfile.ZipFile(f) as z:
        if z.getinfo("word/document.xml").file_size > 50_000_000:
            raise ValueError("too large")
        xml = z.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"<w:(?:br|tab)\b[^>]*/>", " ", xml)
    return "\n".join(html.unescape(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S))


def _strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, (dict, list)):
        for v in o.values() if isinstance(o, dict) else o:
            yield from _strings(v)


def read_text(f):
    kind = f.suffix.lower()
    if kind == ".pdf":
        if not shutil.which("pdftotext"):
            raise ValueError("needs the pdftotext program")
        t = subprocess.run(["pdftotext", "-enc", "UTF-8", str(f), "-"], capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
        return re.sub(r"(?<![.!?:\n])\n(?!\n)", " ", t)
    if kind == ".docx":
        return _docx_text(f)
    t = f.read_text(encoding="utf-8-sig", errors="replace")
    if kind == ".json":
        return "\n".join(_strings(json.loads(t)))
    if kind in (".html", ".htm"):
        return _html_text(t)
    if kind == ".md":
        t = re.sub(r"[*_`]{1,3}(\S(?:.*?\S)?)[*_`]{1,3}", r"\1", re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t))
        t = re.sub(r"(?<![.!?:\n])\n(?=[^\W\d_])", " ", t.replace("\r\n", "\n"))  # a wrapped line, not a new sentence
    return t


class Corpus:
    def __init__(self, kind):
        self.kind, self.docs, self.items = kind, [], []

    def add(self, name, text):
        self.docs.append((name, " " + " ".join(words(text)) + " "))
        for s in sentences(text):
            s = BULLET.sub("", s)
            for part in dict.fromkeys((s, *re.split(r"(?<=:)\s+", s))):
                w = words(part)
                if len(w) > 2:
                    self.items.append((name, " ".join(part.split()), w, set(w)))

    def best(self, w):
        """(how, source, original) for a sentence given as words, or None"""
        if len(w) < 3:
            return None
        joined = " ".join(w)
        for name, doc in self.docs:
            if f" {joined} " in doc:
                return "same", name, ""
        if len(w) < 5:
            return None
        top, ws = (0, None), set(w)
        for name, part, q, qs in self.items:
            if len(ws & qs) < 0.25 * (len(w) + len(q)):
                continue
            r = difflib.SequenceMatcher(None, w, q, False).ratio()
            m = difflib.SequenceMatcher(None, joined, " ".join(q), False)
            if 0.95 * m.quick_ratio() > max(r, top[0], 0.749):  # upper bound first: the exact ratio is slow
                r = max(r, 0.95 * m.ratio())
            if r > top[0]:
                top = (r, (name, part))
        return ("reworded", *top[1]) if top[0] >= 0.75 else None


class Texts:
    def __init__(self, project):
        self.project, self.cache, self.warnings, self.corpora, self.files = project, {}, [], [], 0
        cfg = project.raw.get("sources") or {}
        for k in cfg:
            if k not in KINDS and not k.startswith("_"):
                raise DataError(f'"sources": unknown kind "{k}": use {", ".join(KINDS)}')
        for kind in KINDS:
            corpus = Corpus(kind)
            for entry in [cfg[kind]] if isinstance(cfg.get(kind), str) else cfg.get(kind, []):
                root = project.path(entry, "sources")
                if not root.exists():
                    raise DataError(f"sources: {entry} does not exist")
                for f in [root] if root.is_file() else sorted(x for x in root.rglob("*") if x.is_file() and x.suffix.lower() in READS):
                    if project.out in f.parents or f == project.file:
                        continue
                    try:
                        corpus.add(project.short(f), read_text(f))
                        self.files += 1
                    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as e:
                        self.warnings.append(f"source not read: {project.short(f)} ({e})")
            self.corpora.append(corpus)
        self.checked = project.raw.get("text_sources") or []
        for c in self.checked:
            if not isinstance(c, dict) or not c.get("contains") or not c.get("source") or c.get("kind", "document") not in KINDS:
                raise DataError('"text_sources": each entry needs "contains" and "source" (and "original", "kind": document, website or draft)')
        self.any = bool(self.files or self.checked)

    def origin(self, s):
        if s not in self.cache:
            self.cache[s] = self._origin(s)
        return dict(self.cache[s])

    def _origin(self, s):
        for c in self.checked:
            if c["contains"] in s:
                return self._with_numbers({"s": s, "k": c.get("kind", "document"), "how": "reworded", "src": c["source"], "orig": c.get("original", "")})
        if not self.any:
            return {"s": s, "k": "unchecked"}
        w = words(BULLET.sub("", s))
        hits = {c.kind: h for c in self.corpora if (h := c.best(w))}
        for how in ("same", "reworded"):
            for kind in KINDS:
                if kind in hits and hits[kind][0] == how:
                    d = {"s": s, "k": kind, "how": how, "src": hits[kind][1]}
                    return self._with_numbers({**d, "orig": hits[kind][2]}) if how == "reworded" else d
        return {"s": s, "k": "new"}

    @staticmethod
    def _with_numbers(d):
        if d["orig"] and (extra := numbers(d["s"]) - numbers(d["orig"])):
            d["numbers"] = sorted(extra)
        return d

    def rows(self, text):
        return [self.origin(s) for s in sentences(text) if words(s)]  # a line with only a link or an emoji has no origin


# ---------------------------------------------------------------- pictures
def open_image(f):
    im = Image.open(f, formats=FORMATS)
    return im


def _pct(x):
    return f"{round(x * 100)}%"


def compare(original, final):
    """Short notes on what differs between the original and the finished picture, by lining the two up."""
    with open_image(original) as a, open_image(final) as b:
        a, b = ImageOps.exif_transpose(a).convert("RGB"), ImageOps.exif_transpose(b).convert("RGB")
    (aw, ah), (bw, bh) = a.size, b.size
    n = 24
    small = a.resize((128, max(8, round(128 * ah / aw))), Image.BOX) if aw >= ah else a.resize((max(8, round(128 * aw / ah)), 128), Image.BOX)
    grey, sw, sh = small.convert("L"), *small.size
    cells = list(b.convert("L").resize((n, n), Image.BOX).tobytes())
    ratio = bw / bh

    def score(box):
        px = grey.resize((n, n), Image.BOX, box=box).tobytes()
        px = [px[i] for i in keep]
        m = sum(px) / len(px)
        dot = square = 0.0
        for p, g in zip(px, goal):
            p -= m
            dot += p * g
            square += p * p
        return dot / (norm * square ** 0.5) if norm and square else 0.0

    full_w, full_h = min(sw, sh * ratio), min(sh, sw / ratio)
    best = (-2.0, (0, 0, sw, sh), 1.0)

    def search(scales, cx=None, cy=None, reach=None, steps=7):
        nonlocal best
        for z in scales:
            w, h = full_w * z, full_h * z
            xs = [i * (sw - w) / (steps - 1) for i in range(steps)] if cx is None else [min(max(cx - w / 2 + d * reach, 0), sw - w) for d in range(-3, 4)]
            ys = [i * (sh - h) / (steps - 1) for i in range(steps)] if cy is None else [min(max(cy - h / 2 + d * reach, 0), sh - h) for d in range(-3, 4)]
            for x in dict.fromkeys(xs):
                for y in dict.fromkeys(ys):
                    s = score((x, y, x + w, y + h))
                    if s > best[0] + 1e-9:
                        best = (s, (x, y, x + w, y + h), z)
    for share in (0, 0.1, 0.2):  # when nothing fits: leave out the parts that stand out most, they may be an added logo or text box
        middle = sorted(cells)[len(cells) // 2]
        keep = sorted(sorted(range(len(cells)), key=lambda i: abs(cells[i] - middle))[:round(len(cells) * (1 - share))])
        mean = sum(cells[i] for i in keep) / len(keep)
        goal = [cells[i] - mean for i in keep]
        norm = sum(v * v for v in goal) ** 0.5
        best = (-2.0, (0, 0, sw, sh), 1.0)
        search([1.0, 0.92, 0.85, 0.77, 0.7, 0.62, 0.55, 0.47, 0.4], steps=9)
        for reach in (3.0, 1.0, 0.4):
            x0, y0, x1, y1 = best[1]
            z = best[2]
            search([min(1.0, z * k) for k in (0.95, 0.98, 1.0, 1.02, 1.05)], (x0 + x1) / 2, (y0 + y1) / 2, reach)
        if best[0] >= 0.85:
            break
    fit, box, _ = best
    out = []
    if fit < 0.85:
        return ["could not be lined up with the original: list the changes in the data file"]
    seen = (box[2] - box[0]) * (box[3] - box[1]) / (sw * sh)
    out.append(f"cropped: about {_pct(seen)} of the original is visible" if seen < 0.96 else "not cropped")
    if (aw, ah) != (bw, bh):
        out.append(f"resized from {aw}x{ah} to {bw}x{bh}" if seen >= 0.96 else f"saved at {bw}x{bh}")
    one, two = small.resize((n, n), Image.BOX, box=box), b.resize((n, n), Image.BOX)
    p1, p2 = list(zip(*(c.tobytes() for c in one.split()))), list(zip(*(c.tobytes() for c in two.split())))
    # the middle half of the differences: a logo or a text box must not count as a colour change
    shift = [sorted(q[c] - p[c] for p, q in zip(p1, p2))[len(p1) // 4:-(len(p1) // 4)] for c in range(3)]
    shift = [sum(s) / len(s) for s in shift]
    light = sum(shift) / 3
    if abs(light) >= 4:
        out.append("brightened" if light > 0 else "darkened")
    if max(abs(s - light) for s in shift) >= 4:
        out.append("colours changed")
    dev = lambda im: sum(ImageStat.Stat(im).stddev) / 3
    if dev(one) > 5 and abs(dev(two) / dev(one) - 1) >= 0.12:
        out.append("contrast changed")
    odd = sum(max(abs(q[c] - p[c] - shift[c]) for c in range(3)) > 45 for p, q in zip(p1, p2)) / len(p1)
    if odd >= 0.02:
        out.append(f"part of the picture differs (about {_pct(odd)} of it): text, logo or retouching")
    return out


def camera(f):
    """(camera and date, has a location) from the metadata"""
    try:
        with open_image(f) as im:
            ex = im.getexif()
            name = str(ex.get(272) or "").strip("\0 ")
            date = str(ex.get_ifd(0x8769).get(36867) or ex.get(306) or "")[:10].replace(":", "-")
            return " ".join(x for x in (name, date) if x) if name else "", bool(ex.get_ifd(0x8825))
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return "", False


class Pictures:
    def __init__(self, project, texts):
        self.project, self.texts, self.cache = project, texts, {}

    def entry(self, f):
        rel = self.project.short(f)
        if rel in self.project.pictures:
            return self.project.pictures[rel]
        return next((d for k, d in self.project.pictures.items() if fnmatch.fnmatchcase(rel, k)), {})

    def note(self, f):
        if f not in self.cache:
            self.cache[f] = self._note(f)
        return self.cache[f]

    def _note(self, f):
        d, rel = self.entry(f), self.project.short(f)
        out = {"name": rel, "origin": d.get("origin", "unknown"), "credit": str(d.get("credit") or ""), "done": [str(x) for x in d.get("changes", [])],
               "why": [], "warn": []}
        if not f.is_file():
            return {**out, "missing": True}
        mark = ai_marks.scan(f)
        out["why"] = mark["why"]
        orig = self.project.path(d["original"], f"original of {rel}") if d.get("original") else None
        if orig and not orig.is_file():
            out["warn"].append(f"original not found: {self.project.short(orig)}")
            orig = None
        if orig:
            more = ai_marks.scan(orig)
            if more["verdict"] in ("ai", "ai_edited") and mark["verdict"] not in ("ai", "ai_edited"):
                mark = more
                out["why"] = [f"in the original: {w}" for w in more["why"]]
            out["original"] = self.project.short(orig)
            try:
                out["done"] = compare(orig, f) + [x for x in out["done"]]
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as e:
                out["warn"].append(f"could not compare with the original ({e})")
        if mark["verdict"] == "ai":
            if out["origin"] not in ("ai", "unknown"):
                out["warn"].append(f'the data file says "{out["origin"]}", but the file carries the mark of an image generator')
            out["origin"] = "ai"
        out["mark"] = mark["verdict"]
        out["camera"], gps = camera(orig or f)
        if camera(f)[1] or (gps and not orig):
            out["warn"].append("the file contains the place where it was taken (GPS): remove it before posting")
        if d.get("words"):
            out["words"] = [self.texts.origin(str(w)) for w in ([d["words"]] if isinstance(d["words"], str) else d["words"])]
        return out


def collect(project):
    """Notes for every post: {"made", "posts": {id: {...}}, "warnings"}"""
    texts = Texts(project)
    pics = Pictures(project, texts)
    posts = {}
    for p in project.posts:
        d = {"print": fingerprint(p), "text": texts.rows(p["text"]), "headline": texts.rows(p["headline"]), "comment": texts.rows(p["comment"]),
             "pictures": [pics.note(x["file"]) for x in p["pictures"]]}
        if p["video"]:
            d["video"] = pics.note(p["video"])
        posts[p["id"]] = d
    return {"made": dt.datetime.now().isoformat(timespec="seconds"), "posts": posts, "warnings": texts.warnings, "sources": texts.files}


def summary(notes):
    """One line of counts for the console."""
    rows = {}
    pics = {}
    for d in notes["posts"].values():
        for r in d["text"]:
            rows[r["s"]] = r["k"] if r["k"] in ("new", "unchecked") else f'{r["k"]} {r["how"]}'
        for x in d["pictures"] + ([d["video"]] if "video" in d else []):
            pics[x["name"]] = x["origin"]
    tally = lambda d: ", ".join(f"{n} {k}" for k, n in sorted({v: list(d.values()).count(v) for v in d.values()}.items(), key=lambda x: -x[1])) or "none"
    return f"sentences: {tally(rows)}; pictures: {tally(pics)}"
