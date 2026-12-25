"""Rule checks: the platform's limits and the project's own rules. Each result is (level, message)."""
import re
import shutil
import subprocess

from PIL import Image, ImageOps

from .sources import open_image
from .textcount import count, hashtags, urls, visible

PHONE = re.compile(r"(?<![\w/.-])\+?\d[\d ()\-/.]{7,}\d(?![\w-])")
LEVELS = ("FAIL", "WARN", "INFO", "OK")
VIDEO = (".mp4", ".mov", ".m4v", ".webm")


def ratio(s):
    a, b = str(s).split(":")
    return float(a) / float(b)


def size(f):
    with open_image(f) as im:
        return ImageOps.exif_transpose(im).size


def seconds(video):
    """Length of a video, or None when ffprobe is not installed."""
    if not shutil.which("ffprobe"):
        return None
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


def fold(p, spec):
    lim = spec["limits"]
    text_only = not p["pictures"] and not p["video"]
    get = lambda k: (lim.get(k + "_text_only") if text_only else None) or lim.get(k)
    chars, lines = get("fold_chars"), get("fold_lines")
    return visible(p["body"], chars and chars["value"], lines and lines["value"])


def first_sentence(text):
    m = re.match(r".+?[.!?…。！？](?=\s|$|[^\x00-\u2fff])", text.strip(), re.S)
    return (m.group(0) if m else text.strip().split("\n")[0]).strip()


def text_limit(p, spec):
    lim = spec["limits"]
    if p["video"] and "text_max_video" in lim:
        return lim["text_max_video"]
    if (p["pictures"] or p["video"]) and "caption_max" in lim:
        return lim["caption_max"]
    return lim.get("text_max")


def usage(p, spec):
    """{"used", "max", "approx", "fold", "tags"} for the notes beside the post"""
    top = text_limit(p, spec)
    return {"used": count(p["body"], spec["count"]), "max": top and top["value"], "approx": bool(top and top.get("approx")),
            "fold": fold(p, spec), "tags": len(hashtags(p["body"]))}


def check(project, p, notes=None):
    spec, out = project.spec(p), []
    lim, name = spec["limits"], project.table[p["platform"]]["name"]
    add = lambda level, msg: out.append((level, msg))

    def over(key, used, what):
        d = lim.get(key)
        if d and used > d["value"]:
            add("WARN" if d.get("approx") else "FAIL", f"{what}: {used} of {d['value']}" + (" (approximate limit)" if d.get("approx") else ""))
            return True
        return False
    body, tags, found = p["body"], hashtags(p["body"]), urls(p["body"])
    use = usage(p, spec)
    if use["max"] and use["used"] > use["max"]:
        add("WARN" if use["approx"] else "FAIL", f"text is too long: {use['used']} of {use['max']}" + (" (approximate limit)" if use["approx"] else ""))
    elif use["max"]:
        add("OK", f"text length {use['used']} of {use['max']}")
    else:
        add("INFO", f"text length {use['used']}; no published limit found for {name}")
    if "bytes_max" in lim:
        over("bytes_max", len(body.encode("utf-8")), "text is too long in bytes")
    if spec.get("title"):
        if not p["headline"]:
            add("FAIL", f'{name} needs a title: add "headline"')
        elif not over("title_max", count(p["headline"]), "title is too long"):
            add("OK", f"title length {count(p['headline'])}" + (f" of {lim['title_max']['value']}" if "title_max" in lim else ""))
    elif p["headline"] and "title_max" in lim:
        over("title_max", count(p["headline"]), "title is too long")
    elif p["headline"]:
        add("INFO", f'"headline" is not used on {name}')
    if spec.get("no_text") and body:
        add("INFO", "the text is not shown on a story: put the words on the picture")
    if not body and not p["pictures"] and not p["video"]:
        add("FAIL", "the post has no text, picture or video")
    over("hashtags_max", len(tags), "too many hashtags")
    over("links_max", len({body[a:b] for a, b in found}), "too many links")
    over("comment_max", count(p["comment"]), "first comment is too long")
    if spec.get("no_angle") and re.search(r"[<>]", p["headline"] + body):
        add("FAIL", f"{name} does not accept < or > in a title or description")
    if spec.get("no_phone") and PHONE.search(body):
        add("WARN", "looks like a phone number: Google may reject the post")
    # the fold
    if use["fold"] is not None and p["platform"] != "pinterest":
        first = first_sentence(body)
        if len(use["fold"]) < len(first):
            add("WARN", f'the first sentence is cut by "see more" after "{use["fold"][-30:].strip()}"')
        else:
            add("INFO", f'"see more" comes after "{use["fold"][-30:].strip()}"')
    # links
    if spec["link"] == "none":
        if found or urls(p["comment"]):
            add("WARN", f"a link in the text cannot be tapped on {name} {p['format']}: point to the profile link")
    elif p["link"]:
        placed = p["link"] in body or p["link"] in p["comment"]
        if spec["link"] == "text" and not placed and (p["pictures"] or p["video"]):
            add("WARN", 'the link is not in the text or the first comment: write {link} where it belongs')
        if spec["link"] == "button" and not p["button"]:
            add("INFO", 'no "button" text given: the mock-up shows "Learn more"')
    # pictures and video
    if spec.get("pictures") == "required" and not p["pictures"] or spec.get("media") == "required" and not p["pictures"] and not p["video"]:
        add("FAIL", f"{name} needs a picture" + (" or a video" if spec.get("media") else ""))
    if spec.get("video") == "required" and not p["video"]:
        add("FAIL", f"{name} {p['format']} needs a video")
    over("pictures_max", len(p["pictures"]), "too many pictures")
    if spec["layout"] == "google" and len(p["pictures"]) > 1:
        add("WARN", "the mock-up shows the first picture only")
    want = ratio(lim["picture_ratio"]["value"]) if "picture_ratio" in lim else None
    for i, x in enumerate(p["pictures"], 1):
        if not x["file"].is_file():
            add("FAIL", f"picture {i} is missing: {project.short(x['file'])}")
            continue
        try:
            w, h = size(x["file"])
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            add("FAIL", f"picture {i} cannot be read as PNG, JPEG, WebP or GIF: {project.short(x['file'])}")
            continue
        if want and abs(w / h / want - 1) > 0.03 and not (p["video"] and i == 1):
            add("WARN", f"picture {i} is {w}x{h}, not {lim['picture_ratio']['value']}: it will be cropped or get bars")
        lo, hi = lim.get("ratio_min"), lim.get("ratio_max")
        if lo and w / h < ratio(lo["value"]) - 0.01 or hi and w / h > ratio(hi["value"]) + 0.01:
            add("WARN", f"picture {i} is {w}x{h}: {name} takes {lo['value']} to {hi['value']} and crops the rest")
        if "picture_min_px" in lim and min(w, h) < lim["picture_min_px"]["value"]:
            add("FAIL", f"picture {i} is {w}x{h}: at least {lim['picture_min_px']['value']} px is needed")
        elif min(w, h) < 540:
            add("WARN", f"picture {i} is only {w}x{h}: it may look soft")
        if x["alt"]:
            over("alt_max", count(x["alt"]), f"alt text {i} is too long")
    if p["pictures"] and not spec.get("no_text") and (n := sum(not x["alt"] for x in p["pictures"])):
        add("WARN" if project.rules.get("require_alt", True) else "INFO", f"{n} of {len(p['pictures'])} pictures have no alt text")
    if p["video"]:
        if not p["video"].is_file():
            add("FAIL", f"the video is missing: {project.short(p['video'])}")
        elif p["video"].suffix.lower() not in VIDEO:
            add("FAIL", f"the video must be one of {', '.join(VIDEO)}")
        elif "video_seconds_max" in lim and (sec := seconds(p["video"])) and sec > lim["video_seconds_max"]["value"] + 0.5:
            over("video_seconds_max", round(sec), "the video is too long, in seconds")
    # the project's own rules
    everything = "\n".join([p["headline"], body, p["comment"], *(x["alt"] for x in p["pictures"])])
    if m := re.search(r"\{\?[^}]*\}?|\bTODO\b|\bTBD\b", everything):
        add("FAIL", f"a fact is missing: {m.group(0)}")
    if m := re.search(r"\{link\}", everything):
        add("FAIL", 'the text has {link} but the post has no "link"')
    low = everything.casefold()
    for w in project.rules.get("avoid", []):
        if re.search(r"(?<!\w)" + re.escape(str(w).casefold()) + r"(?!\w)", low) or not re.search(r"\w", str(w)) and str(w) in low:
            add("FAIL", f'word to avoid: "{w}"')
    for rx in project.rules.get("avoid_regex", []):
        if m := re.search(rx, everything):
            add("FAIL", f'pattern to avoid: "{m.group(0)}"')
    if (top := project.rules.get("max_first_sentence")) and len(first_sentence(body)) > top:
        add("WARN", f"the first sentence has {len(first_sentence(body))} characters (own rule: {top})")
    if p["status"] == "question" and not p["notes"]:
        add("WARN", 'the status is "question" but "notes" does not say what is asked')
    if p["status"] == "ready" and not p["date"]:
        add("INFO", "no date yet")
    # what the source notes found
    if notes:
        for r in notes["headline"] + notes["text"] + notes["comment"] + [r for x in notes["pictures"] for r in x.get("words", [])]:
            if r.get("numbers"):
                add("WARN", f"number not in the source: {', '.join(r['numbers'])} in \"{r['s'][:60]}\"")
        for x in notes["pictures"] + ([notes["video"]] if "video" in notes else []):
            for w in x["warn"]:
                add("WARN", f"{x['name']}: {w}")
            if x["origin"] == "ai" or x.get("mark") == "ai_edited":
                add("INFO", f"{x['name']} is AI-made or AI-edited: check whether {name} asks for a label")
    return sorted(out, key=lambda r: LEVELS.index(r[0]))


def worst(results):
    return next((level for level in ("FAIL", "WARN") if any(r[0] == level for r in results)), "OK")
