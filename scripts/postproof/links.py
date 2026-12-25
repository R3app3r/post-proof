"""Link preview cards from the share tags of a page. The network is used only by the "links" command."""
import html
import io
import ipaddress
import re
import socket
import urllib.request
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

from PIL import Image

from .data import DataError

MAX = 8 * 1024 * 1024


class _Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.title, self._in = {}, "", False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("content"):
            self.meta.setdefault((a.get("property") or a.get("name") or "").lower(), a["content"].strip())
        self._in = tag == "title" and not self.title

    def handle_endtag(self, tag):
        self._in = False if tag == "title" else self._in

    def handle_data(self, data):
        if self._in:
            self.title += data.strip()


def share_tags(text):
    t = _Tags()
    t.feed(text)
    get = lambda k: t.meta.get("og:" + k) or t.meta.get("twitter:" + k) or ""
    return {"title": get("title") or t.title, "description": get("description") or t.meta.get("description", ""), "image": get("image")}


def card(project, url):
    """{"title", "description", "image": Path or None, "host"} for a page address; title is "" when nothing is known."""
    host = re.sub(r"^www\.", "", urlsplit(url).hostname or "")
    cards = project.raw.get("link_cards") or {}
    bare = url.partition("?")[0]
    d = cards.get(url) or cards.get(bare) or cards.get(bare.rstrip("/")) or cards.get(bare + "/")
    if d is None:
        return {"title": "", "description": "", "image": None, "host": host}
    if not isinstance(d, dict):
        raise DataError(f'"link_cards": the entry for {url} must be an object')
    out = {"title": d.get("title", ""), "description": d.get("description", ""), "image": None, "host": host}
    image = d.get("image")
    if d.get("html"):
        f = project.path(d["html"], "link_cards")
        if not f.is_file():
            raise DataError(f"link_cards: {d['html']} does not exist")
        tags = share_tags(f.read_text(encoding="utf-8-sig", errors="replace"))
        out["title"], out["description"] = out["title"] or tags["title"], out["description"] or tags["description"]
        if tags["image"] and not image:
            rel = unquote(urlsplit(tags["image"]).path).lstrip("/")
            for base in [f.parent, *f.parent.parents]:  # the picture is looked for beside the page, then further up
                if not any(base == a or a in base.parents for a in project.allow):
                    break
                try:
                    p = project.path(str((base / rel).resolve()), "link_cards")
                except DataError:
                    break
                if rel and p.is_file():
                    out["image"] = p
                    break
    if image:
        out["image"] = project.path(image, "link_cards")
    return out


# ---------------------------------------------------------------- fetching, only on request
def _public(url):
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("not a web address")
    for info in socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80)):
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ValueError("the address is not on the public internet")


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url):
    _public(url)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; link-preview)", "Accept-Language": "en"})
    with urllib.request.build_opener(_Redirect).open(req, timeout=20) as r:
        data = r.read(MAX + 1)
        if len(data) > MAX:
            raise ValueError("larger than 8 MB")
        return data, r.headers.get_content_charset() or "utf-8", r.geturl()


def fetch(url, folder):
    """Reads one page and its share picture. Returns the entry for "link_cards"."""
    data, charset, final = _get(url)
    tags = share_tags(data.decode(charset, "replace"))
    out = {"title": html.unescape(tags["title"]), "description": html.unescape(tags["description"])}
    if tags["image"]:
        raw = _get(urljoin(final, tags["image"]))[0]
        im = Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "WEBP", "GIF"]).convert("RGB")
        im.thumbnail((1200, 1200))
        folder.mkdir(parents=True, exist_ok=True)
        u = urlsplit(url)
        name = re.sub(r"[^\w-]+", "-", f"{u.hostname}{u.path}").strip("-").lower()[:80] + ".jpg"
        im.save(folder / name, quality=86)
        out["image"] = name
    return out
