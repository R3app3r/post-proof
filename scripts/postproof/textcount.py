"""Counting text the way each platform counts it, and finding links, hashtags and the visible part."""
import re
import unicodedata

URL = re.compile(r"https?://[^\s<>\"“”]+", re.I)
# X links bare domains too; this short list covers the common endings, not every one there is.
BARE = re.compile(r"(?<![\w@./-])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:com|org|net|io|co|dev|app|info|biz|shop|store|eu|uk|de|fr|es|it|nl|"
                  r"us|ca|au|ch|at|be|se|no|dk|pl|cz|pt|ie|jp|in|br|me|tv|ai)(?:/[^\s<>\"“”]*)?(?![\w-])", re.I)
TRAIL = ".,;:!?)]}'\"…"
MENTION = re.compile(r"(?<![\w/])@(\w+)@[\w.-]+\w")
X_LIGHT = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))  # weight 1 in the published twitter-text v3 config


def urls(text, bare=False):
    """[(start, end)] of the links in a text, without the punctuation that follows them."""
    out = []
    for rx in (URL, BARE) if bare else (URL,):
        for m in rx.finditer(text):
            s = m.group(0).rstrip(TRAIL)
            if s.endswith("/") is False and "(" in s and m.group(0)[len(s):len(s) + 1] == ")":
                s += ")"
            if not any(a <= m.start() < b for a, b in out):
                out.append((m.start(), m.start() + len(s)))
    return sorted(out)


def _word(ch):
    return ch == "_" or unicodedata.category(ch)[0] in "LNM"


def hashtags(text):
    """Hashtags in any script, with their combining marks. A tag of digits only is not a tag."""
    spans, out, i = urls(text), [], 0
    while (i := text.find("#", i)) >= 0:
        j = i + 1
        while j < len(text) and _word(text[j]):
            j += 1
        before = text[i - 1] if i else " "
        inside = any(a <= i < b for a, b in spans)
        if j > i + 1 and not text[i + 1:j].isdigit() and not _word(before) and before not in "&#/" and not inside:
            out.append(text[i:j])
        i = max(j, i + 1)
    return out


def _emoji(cp):
    return 0x1F000 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF or 0x2B00 <= cp <= 0x2BFF or 0x2300 <= cp <= 0x23FF \
        or cp in (0x20E3, 0xFE0F, 0x3030, 0x303D, 0x3297, 0x3299)


def clusters(text):
    """Visible characters: base letter plus marks, joined emoji, flags, keycaps. Close to Unicode's own rules."""
    out, join, flags = [], False, 0
    for ch in text:
        cp = ord(ch)
        flag = 0x1F1E6 <= cp <= 0x1F1FF
        extends = unicodedata.category(ch) in ("Mn", "Me", "Mc") or cp in (0x200D, 0x200C) or 0x1F3FB <= cp <= 0x1F3FF \
            or 0xE0020 <= cp <= 0xE007F or 0x1160 <= cp <= 0x11FF or (ch == "\n" and out and out[-1] == "\r")
        if out and (extends or join or (flag and flags % 2 == 1)):
            out[-1] += ch
        else:
            out.append(ch)
        flags = flags + 1 if flag else 0
        join = cp == 0x200D and len(out[-1]) > 1 and any(_emoji(ord(c)) for c in out[-1])
    return out


def _x(text):
    text, total, at = unicodedata.normalize("NFC", text), 0, 0
    for a, b in urls(text, bare=True) + [(len(text), len(text))]:
        for c in clusters(text[at:a]):
            if any(_emoji(ord(ch)) or 0x1F1E6 <= ord(ch) <= 0x1F1FF for ch in c):
                total += 2
            else:
                total += sum(1 if any(lo <= ord(ch) <= hi for lo, hi in X_LIGHT) else 2 for ch in c)
        total += 23 if b > a else 0
        at = b
    return total


def _mastodon(text):
    text, total, at = MENTION.sub(r"@\1", text), 0, 0
    for a, b in urls(text):
        total += len(clusters(text[at:a])) + 23
        at = b
    return total + len(clusters(text[at:]))


def _threads(text):
    return sum(len(c.encode("utf-8")) if any(_emoji(ord(ch)) or 0x1F1E6 <= ord(ch) <= 0x1F1FF for ch in c) else len(c)
               for c in clusters(text))


COUNT = {"utf16": lambda t: len(t.encode("utf-16-le")) // 2, "graphemes": lambda t: len(clusters(t)),
         "x": _x, "mastodon": _mastodon, "threads": _threads}


def count(text, how="utf16"):
    return COUNT[how](text)


def visible(text, chars=None, lines=None):
    """The part shown before "see more", or None when everything shows. Cuts at a word end where one is near.

    Platforms fold by the space the text takes on the screen. Here a line holds chars / lines characters and a blank
    line counts as one, so this is an estimate.
    """
    parts = clusters(text)
    limit = len(parts)
    if chars and limit > chars:
        limit = chars
    if lines and chars:
        width, used, col = chars / lines, 1, 0
        for i, c in enumerate(parts[:limit]):
            if c in ("\n", "\r\n"):
                used, col = used + 1, 0
            else:
                col += 1
                if col > width:
                    used, col = used + 1, 1
            if used > lines:
                limit = i
                break
    if limit >= len(parts) or not "".join(parts[limit:]).strip():
        return None
    cut = "".join(parts[:limit])
    if not parts[limit].isspace():
        space = max(cut.rfind(" "), cut.rfind("\n"))
        if space > len(cut) - 25 and space > 0:
            cut = cut[:space]
    return cut.rstrip()
