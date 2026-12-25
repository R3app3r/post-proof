"""Reading posts.json: paths, defaults, one entry per platform. Raises DataError with a sentence a person can act on."""
import copy
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[2] / "assets"
STATUS = ("ready", "question", "posted")
ORIGINS = ("own", "client", "stock", "website", "drawn", "ai", "unknown")
TOP = {"brand", "out", "sources", "text_sources", "pictures", "link_cards", "rules", "posts"}
POST = {"id", "title", "topic", "platform", "platforms", "format", "lang", "date", "status", "headline", "text", "hashtags", "pictures",
        "video", "link", "comment", "button", "community", "notes", "posted_url", "overrides"}
RULES = {"avoid", "avoid_regex", "utm", "max_first_sentence", "require_alt"}
BRAND = {"name", "handle", "avatar", "avatar_square", "accent", "site", "platforms"}
ALIAS = {"fb": "facebook", "ig": "instagram", "li": "linkedin", "gbp": "google-business", "google": "google-business", "twitter": "x",
         "tt": "tiktok", "yt": "youtube", "wa": "whatsapp", "tg": "telegram", "pin": "pinterest", "bsky": "bluesky", "snap": "snapchat",
         "shorts": "youtube/short", "reels": "instagram/reel"}
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?$", re.I)


class DataError(Exception):
    """The data file cannot be used: exit code 2."""


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise DataError(f"cannot read {path}: {e.strerror or e}") from None
    except UnicodeDecodeError:
        raise DataError(f"{Path(path).name} is not UTF-8: save it as UTF-8 and try again") from None
    except ValueError as e:
        raise DataError(f"{Path(path).name} is not valid JSON: {e}") from None


def platforms():
    return read_json(ASSETS / "platforms.json")["platforms"]


def split_platform(key, table):
    """'instagram/story' -> ('instagram', 'story'); 'x' -> ('x', its first format)"""
    key = str(key).strip().lower().replace(" ", "-")
    key = ALIAS.get(key, key)
    name, _, fmt = key.partition("/")
    name = ALIAS.get(name, name)
    if name not in table:
        raise DataError(f"unknown platform '{key}': use one of {', '.join(table)}")
    fmt = fmt or next(iter(table[name]["formats"]))
    if fmt not in table[name]["formats"]:
        raise DataError(f"{name} has no format '{fmt}': use one of {', '.join(table[name]['formats'])}")
    return name, fmt


class Project:
    def __init__(self, file, out=None, allow=()):
        self.file = Path(file).resolve()
        self.root = self.file.parent
        self.allow = [self.root, *(Path(a).resolve() for a in allow)]
        self.raw = read_json(self.file)
        if not isinstance(self.raw, dict) or not isinstance(self.raw.get("posts"), list):
            raise DataError('the data file must be an object with a "posts" list')
        self.warnings = [f'unknown key "{k}" at the top of the file' for k in self.raw if k not in TOP and not k.startswith("_")]
        self.brand = self._section("brand", BRAND)
        if not self.brand.get("name"):
            raise DataError('"brand" needs a "name"')
        if self.brand.get("accent") and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(self.brand["accent"])):
            raise DataError('"brand.accent" must look like "#7a2a22"')
        self.rules = self._section("rules", RULES)
        for rx in self.rules.get("avoid_regex", []):
            try:
                re.compile(rx)
            except re.error as e:
                raise DataError(f'"rules.avoid_regex": {rx!r} is not a valid pattern: {e}') from None
        self.table = platforms()
        self.out = Path(out).resolve() if out else self.path(self.raw.get("out", "proof"), "out")
        if self.out == self.root or self.out in self.root.parents:
            raise DataError("the output folder must be a folder of its own, not the one the data file is in")
        self.pictures = self._pictures()
        self.posts = self._posts()

    def _section(self, name, known):
        d = self.raw.get(name) or {}
        if not isinstance(d, dict):
            raise DataError(f'"{name}" must be an object')
        self.warnings += [f'unknown key "{k}" in "{name}"' for k in d if k not in known and not k.startswith("_")]
        return d

    # ------------------------------------------------------------ paths
    def path(self, value, what="path"):
        """A path from the data file. It must stay inside the folder of the data file, or one given with --allow."""
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise DataError(f"{what}: a path is missing")
        p = (self.root / value.replace("\\", "/")).resolve()
        if not any(p == a or a in p.parents for a in self.allow):
            raise DataError(f"{what}: '{value}' is outside the project folder. Move the file in, or run with --allow FOLDER")
        return p

    def short(self, path):
        """The path as shown on the page: relative to the project, never absolute."""
        for a in self.allow:
            try:
                return Path(path).resolve().relative_to(a).as_posix()
            except ValueError:
                continue
        return Path(path).name

    def _pictures(self):
        out = {}
        for key, d in (self.raw.get("pictures") or {}).items():
            if key.startswith("_"):
                continue
            if not isinstance(d, dict):
                raise DataError(f'"pictures": the entry for {key} must be an object')
            if d.get("origin", "unknown") not in ORIGINS:
                raise DataError(f'"pictures": {key} has origin "{d["origin"]}": use one of {", ".join(ORIGINS)}')
            out[key.replace("\\", "/")] = d
        return out

    # ------------------------------------------------------------ posts
    def _posts(self):
        out, seen = [], set()
        for i, raw in enumerate(self.raw["posts"], 1):
            if not isinstance(raw, dict):
                raise DataError(f"post {i} must be an object")
            pid = str(raw.get("id") or "").strip()
            if not pid:
                raise DataError(f'post {i} needs an "id"')
            if not re.fullmatch(r"\w[\w.-]{0,79}", pid) or pid.endswith(".") or RESERVED.match(pid):
                raise DataError(f"post id '{pid}': use letters, digits, - and _ (at most 80)")
            self.warnings += [f'{pid}: unknown key "{k}"' for k in raw if k not in POST and not k.startswith("_")]
            keys = raw.get("platforms") or ([raw["platform"] + ("/" + raw["format"] if raw.get("format") else "")] if raw.get("platform") else [])
            if not keys or not isinstance(keys, list):
                raise DataError(f'{pid}: needs a "platform", or a "platforms" list')
            for key in keys:
                name, fmt = split_platform(key, self.table)
                changes = {}
                for k, v in (raw.get("overrides") or {}).items():
                    n, f = split_platform(k, self.table)
                    if n == name and (f == fmt or "/" not in ALIAS.get(k, k)):
                        changes.update(v)
                one = {**copy.deepcopy(raw), **copy.deepcopy(changes)}
                suffix = f"{name}-{fmt}" if fmt != next(iter(self.table[name]["formats"])) else name
                p = self._post(one, pid if len(keys) == 1 and not raw.get("platforms") else f"{pid}-{suffix}", name, fmt)
                p["topic"] = str(raw.get("topic") or pid)
                if p["id"].casefold() in seen:
                    raise DataError(f"the id '{p['id']}' is used twice")
                seen.add(p["id"].casefold())
                out.append(p)
        if not out:
            raise DataError("there are no posts in the file")
        return out

    def _post(self, d, pid, name, fmt):
        def text(v, what):
            if v is None:
                return ""
            if isinstance(v, list):
                v = "\n\n".join(str(x) for x in v)
            if not isinstance(v, str):
                raise DataError(f'{pid}: "{what}" must be text')
            return v.replace("\r\n", "\n").replace("\r", "\n").strip()

        def many(v, what):
            v = [v] if isinstance(v, (str, dict)) else v or []
            if not isinstance(v, list):
                raise DataError(f'{pid}: "{what}" must be a list')
            return v
        p = {"id": pid, "platform": name, "format": fmt, "title": text(d.get("title"), "title") or pid, "lang": str(d.get("lang") or "en"),
             "status": d.get("status") or "ready", "date": str(d.get("date") or ""), "headline": text(d.get("headline"), "headline"),
             "text": text(d.get("text"), "text"), "button": text(d.get("button"), "button"), "community": text(d.get("community"), "community"),
             "notes": [text(n, "notes") for n in many(d.get("notes"), "notes")]}
        if p["status"] not in STATUS:
            raise DataError(f'{pid}: status "{p["status"]}" is not one of {", ".join(STATUS)}')
        if not re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", p["lang"]):
            raise DataError(f'{pid}: "lang" must be a code such as en or pt-BR')
        if p["date"]:
            try:
                dt.date.fromisoformat(p["date"])
            except ValueError:
                raise DataError(f'{pid}: date "{p["date"]}" must look like 2027-01-31') from None
        for key in ("link", "posted_url"):
            p[key] = text(d.get(key), key)
            if p[key] and not re.match(r"https?://[^\s/]+", p[key]):
                raise DataError(f'{pid}: "{key}" must start with http:// or https://')
        p["page"] = p["link"].partition("#")[0]
        if p["link"] and self.rules.get("utm"):
            p["link"] = utm(p["link"], self.table[name]["utm"], p.get("topic") or str(d.get("topic") or d.get("id")))
        tags = [("" if t.startswith("#") else "#") + t.strip() for t in map(str, many(d.get("hashtags"), "hashtags")) if t.strip()]
        p["text"] = p["text"].replace("{link}", p["link"])
        p["comment"] = text(d.get("comment"), "comment").replace("{link}", p["link"])
        p["body"] = "\n\n".join(x for x in (p["text"], " ".join(tags)) if x)
        p["pictures"] = []
        for x in many(d.get("pictures"), "pictures"):
            x = {"file": x} if isinstance(x, str) else x
            p["pictures"].append({"file": self.path(x.get("file"), f"{pid}: picture"), "alt": text(x.get("alt"), "alt")})
        p["video"] = self.path(d["video"], f"{pid}: video") if d.get("video") else None
        return p

    def spec(self, p):
        return self.table[p["platform"]]["formats"][p["format"]]


def utm(url, source, campaign):
    base, _, frag = url.partition("#")
    if "utm_source=" in base:
        return url
    slug = re.sub(r"[^\w-]+", "-", campaign).strip("-").lower()
    return f"{base}{'&' if '?' in base else '?'}utm_source={source}&utm_medium=social&utm_campaign={slug}" + (f"#{frag}" if frag else "")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fingerprint(p):
    """Changes when a text, a picture or the video of the post changes: tells whether notes are out of date."""
    files = [x["file"] for x in p["pictures"]] + ([p["video"]] if p["video"] else [])
    parts = [p["headline"], p["text"], p["comment"], *(sha(f) if f.is_file() else "missing" for f in files)]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
