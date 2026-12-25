"""Writes the output folder: post folders ready to paste, and the page that shows every post."""
import base64
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile

from PIL import Image, ImageOps

from . import links
from .checks import check, usage, worst
from .data import ASSETS, DataError, read_json, sha
from .sources import open_image

MARK = ".post-proof.json"
SIDE = "page-files"
PLAYS = {"h264", "vp8", "vp9", "av1"}
INLINE_VIDEO = 20 * 1024 * 1024


def write(path, text):
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")


def prepare(project):
    """Makes the output folder empty. Only a folder made by this tool is ever emptied, and only of the files it wrote."""
    out = project.out
    if out.exists() and not out.is_dir():
        raise DataError(f"{out.name} is a file, not a folder")
    mark = out / MARK
    if out.is_dir() and any(out.iterdir()):
        if not mark.is_file():
            raise DataError(f"the folder {out.name} is not empty and was not made by post-proof: choose another \"out\"")
        old = read_json(mark)
        for rel in old.get("files", []):
            f = (out / rel).resolve()
            if out in f.parents and f.is_file():
                f.unlink()
        for d in sorted((x for x in out.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)):
            if not any(d.iterdir()):
                d.rmdir()
    out.mkdir(parents=True, exist_ok=True)


def finish(project, extra):
    files = sorted(f.relative_to(project.out).as_posix() for f in project.out.rglob("*") if f.is_file() and f.name != MARK)
    write(project.out / MARK, json.dumps({"tool": "post-proof", "data": sha(project.file), **extra, "files": files}, indent=1))


# ---------------------------------------------------------------- post folders
def folder_name(p):
    return "_".join(x for x in (p["date"], p["id"]) if x)


def post_folder(project, p, results):
    """text.txt, title.txt, first-comment.txt, link.txt, alt-text.txt, picture-N, video, check.txt"""
    d = project.out / "posts" / folder_name(p)
    d.mkdir(parents=True)
    if p["body"]:
        write(d / "text.txt", p["body"])
    for name, value in (("title.txt", p["headline"]), ("first-comment.txt", p["comment"]), ("link.txt", p["link"]), ("button.txt", p["button"])):
        if value:
            write(d / name, value)
    if any(x["alt"] for x in p["pictures"]):
        write(d / "alt-text.txt", "\n".join(f"{i}. {x['alt'] or '(none)'}" for i, x in enumerate(p["pictures"], 1)))
    for i, x in enumerate(p["pictures"], 1):
        if x["file"].is_file():
            shutil.copyfile(x["file"], d / f"picture-{i}{x['file'].suffix.lower()}")
    if p["video"] and p["video"].is_file():
        dst = d / f"video{p['video'].suffix.lower()}"
        try:
            os.link(p["video"], dst)  # the same disk: no second copy of a large file
        except OSError:
            shutil.copyfile(p["video"], dst)
    name = project.table[p["platform"]]["name"]
    lines = [f"{p['id']} | {name} {p['format']} | {p['lang']} | {p['date'] or 'no date'} | {p['status']}", ""]
    lines += [f"[{level}] {msg}" for level, msg in results]
    if p["notes"]:
        lines += ["", "Notes:"] + [f"- {n}" for n in p["notes"]]
    write(d / "check.txt", "\n".join(lines))


def overview(project, checked):
    safe = lambda s: "'" + s if s[:1] in "=+-@\t" else s  # a spreadsheet must not run a title as a formula
    with open(project.out / "overview.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "platform", "format", "id", "title", "language", "status", "check", "characters", "limit", "folder"])
        for p in sorted(project.posts, key=lambda p: (p["date"] or "9999", p["id"])):
            u = usage(p, project.spec(p))
            w.writerow([p["date"], p["platform"], p["format"], p["id"], safe(p["title"]), p["lang"], p["status"], worst(checked[p["id"]]),
                        u["used"], u["max"] or "", "posts/" + folder_name(p)])


# ---------------------------------------------------------------- pictures for the page
class Files:
    """Smaller copies without metadata, each stored once. ref() gives the key used in the page data."""
    def __init__(self, project, ffmpeg=True):
        self.project, self.made, self.table, self.ffmpeg, self.warnings = project, {}, {}, ffmpeg and bool(shutil.which("ffmpeg")), []
        self.dir = project.out / SIDE

    def _save(self, im, name, keep_alpha=True):
        self.dir.mkdir(exist_ok=True)
        icc = im.info.get("icc_profile")
        alpha = keep_alpha and ("A" in im.getbands() or "transparency" in im.info)
        im = im.convert("RGBA" if alpha else "RGB")
        im.thumbnail((1200, 1600))
        dst = self.dir / f"{name}.{'png' if alpha else 'jpg'}"
        im.save(dst, **({"optimize": True} if alpha else {"quality": 86, "optimize": True}), **({"icc_profile": icc} if icc else {}))
        return dst

    def _key(self, source, make):
        key = str(source)
        if key not in self.made:
            dst = make()
            self.made[key] = dst and dst.name
            if dst:
                self.table[dst.name] = f"{SIDE}/{dst.name}"
        return self.made[key]

    def picture(self, f):
        if not f or not f.is_file():
            return None

        def make():
            try:
                with open_image(f) as im:
                    return self._save(ImageOps.exif_transpose(im), "picture-" + sha(f)[:12])  # no file names: they can say too much
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                return None
        return self._key(f, make)

    def video(self, f):
        """The file itself when browsers play it, otherwise a small copy (needs ffmpeg)."""
        def make():
            self.dir.mkdir(exist_ok=True)
            codec = ""
            if shutil.which("ffprobe"):
                codec = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(f)],
                                       capture_output=True, text=True, timeout=60).stdout.strip()
            name = "video-" + sha(f)[:8]
            if codec and codec not in PLAYS and self.ffmpeg:
                dst = self.dir / (name + ".mp4")
                r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf", "scale=540:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "27",
                                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-map_metadata", "-1", str(dst)],
                                   capture_output=True, text=True, timeout=900)
                if r.returncode == 0:
                    return dst
                self.warnings.append(f"no browser copy of {self.project.short(f)}: {r.stderr.strip().splitlines()[-1:]}")
            elif codec and codec not in PLAYS:
                self.warnings.append(f"{self.project.short(f)} is {codec}: some browsers cannot play it, and ffmpeg is not installed to make a copy")
            dst = self.dir / (name + f.suffix.lower())
            shutil.copyfile(f, dst)
            return dst
        return self._key(f, make) if f and f.is_file() else None

    def frame(self, f):
        """The first good frame of a video, for posts that give no cover picture."""
        def make():
            self.dir.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                shot = os.path.join(tmp, "frame.png")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf", "thumbnail", "-frames:v", "1", shot], capture_output=True, timeout=300)
                if not os.path.exists(shot):
                    return None
                with Image.open(shot) as im:
                    return self._save(im, "cover-" + sha(f)[:8])
        return self._key(f"{f}#frame", make) if self.ffmpeg and f and f.is_file() else None

    def inline(self):
        """The same table with the files inside the page."""
        out = {}
        kinds = {".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
        for name, rel in self.table.items():
            f = self.project.out / rel
            if f.stat().st_size > INLINE_VIDEO:
                self.warnings.append(f"{name} is too large for the single file: its cover picture is shown instead")
                continue
            out[name] = f"data:{kinds[f.suffix]};base64," + base64.b64encode(f.read_bytes()).decode()
        return out


# ---------------------------------------------------------------- the page
def ui_strings(lang):
    """English, with the strings of ui.<lang>.json on top. Missing strings stay English."""
    base = read_json(ASSETS / "ui.en.json")
    f = ASSETS / f"ui.{lang.lower()}.json"
    f = f if f.is_file() else ASSETS / f"ui.{lang.lower().partition('-')[0]}.json"
    if f.is_file() and f.name != "ui.en.json":
        more = read_json(f)
        base = {k: {**v, **more.get(k, {})} for k, v in base.items()}
    return base


def _card(files, c):
    return {"title": c["title"], "description": c["description"], "host": c["host"], "img": files.picture(c["image"])}


def page_data(project, checked, notes, stale, files, ui):
    brand = project.brand
    own = brand.get("platforms") or {}
    round_, square = (files.picture(project.path(brand[k], f"brand.{k}")) if brand.get(k) else None for k in ("avatar", "avatar_square"))
    names = {}
    for key in {p["platform"] for p in project.posts}:
        o = own.get(key, {})
        names[key] = {"name": o.get("name", brand["name"]), "handle": str(o.get("handle", brand.get("handle", ""))).lstrip("@"),
                      "avatar": files.picture(project.path(o["avatar"], "brand.platforms")) if o.get("avatar") else
                      (square or round_) if project.table[key]["avatar"] == "square" else round_}
    posts, cards = [], {}
    for p in project.posts:
        spec = project.spec(p)
        shown = [files.picture(x["file"]) for x in p["pictures"]]
        video = files.video(p["video"])
        d = {k: p[k] for k in ("id", "topic", "title", "platform", "format", "lang", "date", "status", "headline", "comment", "button", "community", "link", "body")}
        d |= {"layout": spec["layout"], "pics": shown, "alts": [x["alt"] for x in p["pictures"]], "video": video, "hasVideo": bool(p["video"]),
              "poster": shown[0] if shown else files.frame(p["video"]) if video else None, "fold": usage(p, spec)["fold"], "noText": bool(spec.get("no_text"))}
        if spec["layout"] == "instagram" and p["pictures"] and p["pictures"][0]["file"].is_file():
            try:
                with open_image(p["pictures"][0]["file"]) as im:
                    w, h = ImageOps.exif_transpose(im).size
                d["shape"] = round(min(max(w / h, 0.75), 1.91), 4)
            except (OSError, ValueError, SyntaxError):
                pass
        if p["link"]:
            if p["page"] not in cards:
                cards[p["page"]] = _card(files, links.card(project, p["page"]))
            d["page"] = p["page"]
        if notes is not None:
            n = notes["posts"].get(p["id"])
            u = usage(p, spec)
            d |= {"notes": p["notes"], "posted": p["posted_url"], "checks": checked[p["id"]], "use": [u["used"], u["max"], u["approx"]], "log": n and {k: v for k, v in n.items() if k != "print"},
                  "stale": p["id"] in stale, "folder": "posts/" + folder_name(p)}
        else:
            d["status"] = ""  # the client page has no working notes at all, not even hidden ones
        posts.append(d)
    langs = {p["lang"] for p in posts}
    return {"brand": names, "site": brand.get("site", ""), "names": {k: v["name"] for k, v in project.table.items() if k in names}, "cards": cards, "posts": posts,
            "ui": ui, "mock": {k: ui_strings(k)["mock"] for k in langs}, "withNotes": notes is not None}


def on_accent(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#ffffff" if 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.05 else "#111111"


def page(project, data, table, lang):
    """The HTML. All texts travel as JSON and are escaped when shown; the script is pinned by its hash."""
    js = (ASSETS / "page.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    css = (ASSETS / "page.css").read_text(encoding="utf-8").replace("\r\n", "\n")
    accent = project.brand.get("accent", "#2f3b45")
    css = css.replace("--accent:#2f3b45;--on-accent:#fff", f"--accent:{accent};--on-accent:{on_accent(accent)}")
    payload = json.dumps({**data, "files": table}, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    body = "\n" + js + "\n"
    digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    t = data["ui"]["page"]
    parts = {"LANG": esc(lang), "DIR": "rtl" if lang.partition("-")[0] in ("ar", "he", "fa", "ur") else "ltr", "HASH": digest,
             "TITLE": esc(t["title"].replace("{brand}", project.brand["name"])), "CSS": css, "DATA": payload, "JS": body}
    html = (ASSETS / "page.html").read_text(encoding="utf-8").replace("\r\n", "\n")
    return re.sub(r"%%([A-Z]+)%%", lambda m: parts[m.group(1)], html)


def build(project, notes, stale, client=False, single=False, folders=True, lang="en"):
    """Returns (paths written, worst results per post, warnings)."""
    prepare(project)
    checked = {p["id"]: check(project, p, notes["posts"].get(p["id"]) if p["id"] not in stale else None) for p in project.posts}
    if folders:
        for p in project.posts:
            post_folder(project, p, checked[p["id"]])
        overview(project, checked)
    files, ui = Files(project), ui_strings(lang)
    data = page_data(project, checked, notes, stale, files, ui)
    pages = [("index.html", data)]
    if client:
        pages.append(("client.html", page_data(project, checked, None, (), files, ui)))
    table = files.inline() if single else files.table
    for name, d in pages:
        write(project.out / name, page(project, d, table, lang))
    if single:
        shutil.rmtree(files.dir, ignore_errors=True)
    write(project.out / "notes.json", json.dumps(notes, ensure_ascii=False, indent=1))
    finish(project, {"posts": len(project.posts), "single": single, "folders": folders})
    return [n for n, _ in pages], checked, files.warnings + notes.get("warnings", [])
