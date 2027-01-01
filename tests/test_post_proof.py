"""Tests for post-proof. Everything runs in temporary folders and offline; the pictures are made here."""
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import post_proof  # noqa: E402
from postproof import ai_marks, build, links, sources  # noqa: E402
from postproof.checks import check, first_sentence, usage  # noqa: E402
from postproof.data import DataError, Project, platforms, split_platform, utm  # noqa: E402
from postproof.textcount import count, hashtags, urls, visible  # noqa: E402

TABLE = platforms()
XMP = '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:Description Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/%s"/></x:xmpmeta>'


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = post_proof.main([str(a) for a in args])
    return code, out.getvalue() + err.getvalue()


def picture(path, size=(1080, 1350), colour="#7a8a55", **save):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", size, colour)
    d = ImageDraw.Draw(im)
    w, h = size
    d.ellipse((w * .1, h * .1, w * .5, h * .4), fill="#e8d9a0")
    d.rectangle((w * .55, h * .5, w * .9, h * .95), fill="#22303a")
    d.polygon([(w * .1, h * .9), (w * .3, h * .5), (w * .5, h * .9)], fill="#b5512f")
    im.save(path, **save)
    return im


def payload(page):
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', Path(page).read_text(encoding="utf-8"), re.S).group(1))


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve() / "Projet d'été 2027"  # a space, an accent and a quote in every path
        self.dir.mkdir()
        self.file = self.dir / "posts.json"

    def data(self, *posts, raw=None, **top):
        d = {"brand": {"name": "Example Bikes", "handle": "examplebikes"}, **top, "posts": list(posts)}
        self.file.write_bytes(raw(json.dumps(d, ensure_ascii=False, indent=1)) if raw else json.dumps(d, ensure_ascii=False).encode("utf-8"))
        return self.file

    def project(self, *posts, **top):
        return Project(self.data(*posts, **top))

    def results(self, post, **top):
        project = self.project({"id": "a", **post}, **top)
        notes = sources.collect(project)
        return check(project, project.posts[0], notes["posts"][project.posts[0]["id"]])

    def assertHas(self, results, level, part):
        self.assertTrue(any(lv == level and part in m for lv, m in results), f"no {level} with {part!r} in {results}")

    def assertNot(self, results, part):
        self.assertFalse(any(part in m for _, m in results), results)


class Counting(unittest.TestCase):
    def test_x_weights(self):
        self.assertEqual(count("a" * 280, "x"), 280)
        self.assertEqual(count("https://example.com/" + "long/" * 40, "x"), 23)
        self.assertEqual(count("日本", "x"), 4)
        self.assertEqual(count("👨‍👩‍👧‍👦", "x"), 2)

    def test_other_ways(self):
        self.assertEqual(count("👍", "utf16"), 2)
        self.assertEqual(count("👨‍👩‍👧‍👦e\u0301", "graphemes"), 2)
        self.assertEqual(count("see https://example.com/a/very/long/address/indeed", "mastodon"), 4 + 23)

    def test_hashtags_and_links(self):
        self.assertEqual(hashtags("#one two#not #été, (#three) #123 https://example.com/#frag"), ["#one", "#été", "#three"])
        text = "Look (https://example.com/a). Next"
        self.assertEqual([text[a:b] for a, b in urls(text)], ["https://example.com/a"])

    def test_fold(self):
        self.assertIsNone(visible("short", 125, None))
        cut = visible("word " * 60, 125, None)
        self.assertTrue(100 < len(cut) <= 125)
        self.assertTrue(("word " * 60).startswith(cut))
        self.assertEqual(visible("one\n\ntwo\n\nthree\n\nfour", 300, 3), "one\n\ntwo")
        emoji = "👨‍👩‍👧‍👦" * 200
        self.assertEqual(len(visible(emoji, 125, None)) % len("👨‍👩‍👧‍👦"), 0)  # never in the middle of one


class Limits(Case):
    def test_length_exact_and_approximate(self):
        self.assertHas(self.results({"platform": "x", "text": "a" * 281}), "FAIL", "281 of 280")
        self.assertHas(self.results({"platform": "x", "text": "a" * 280}), "OK", "280 of 280")
        self.assertHas(self.results({"platform": "reddit", "headline": "T", "text": "a" * 40001}), "WARN", "approximate")

    def test_telegram_caption(self):
        picture(self.dir / "a.png")
        long = "word " * 300
        self.assertHas(self.results({"platform": "telegram", "text": long}), "OK", "of 4096")
        self.assertHas(self.results({"platform": "telegram", "text": long, "pictures": ["a.png"]}), "FAIL", "of 1024")

    def test_needs(self):
        self.assertHas(self.results({"platform": "instagram", "text": "Hi."}), "FAIL", "needs a picture")
        self.assertHas(self.results({"platform": "tiktok", "text": "Hi."}), "FAIL", "needs a picture or a video")
        self.assertHas(self.results({"platform": "youtube/short", "headline": "T", "text": "Hi."}), "FAIL", "needs a video")
        self.assertHas(self.results({"platform": "reddit", "text": "Hi."}), "FAIL", "needs a title")
        self.assertHas(self.results({"platform": "x"}), "FAIL", "no text")

    def test_pictures(self):
        picture(self.dir / "wide.png", (2000, 500))
        picture(self.dir / "broken.png")
        (self.dir / "broken.png").write_bytes(b"not a picture")
        r = self.results({"platform": "instagram", "text": "Hi.", "pictures": ["wide.png", "gone.png", {"file": "broken.png", "alt": "x"}]})
        self.assertHas(r, "WARN", "picture 1 is 2000x500")
        self.assertHas(r, "FAIL", "picture 2 is missing")
        self.assertHas(r, "FAIL", "picture 3 cannot be read")
        self.assertHas(r, "WARN", "2 of 3 pictures have no alt text")

    def test_first_sentence_behind_the_fold(self):
        picture(self.dir / "a.png")
        long = "This first sentence goes on " + "and on " * 30 + "until it ends. Then more."
        self.assertHas(self.results({"platform": "instagram", "text": long, "pictures": ["a.png"]}), "WARN", "first sentence is cut")
        self.assertEqual(first_sentence("Prices from 3.50 a day. Next."), "Prices from 3.50 a day.")

    def test_own_rules(self):
        r = self.results({"platform": "facebook", "text": "Best in town! {?price} TODAY"}, rules={"avoid": ["best in town"], "avoid_regex": ["TODAY"]})
        for part in ('word to avoid: "best in town"', "a fact is missing", 'pattern to avoid: "TODAY"'):
            self.assertHas(r, "FAIL", part)
        self.assertNot(self.results({"platform": "facebook", "text": "A bestseller."}, rules={"avoid": ["best"]}), "word to avoid")

    def test_link_advice(self):
        self.assertHas(self.results({"platform": "instagram", "text": "Go to https://example.com now."}), "WARN", "cannot be tapped")
        picture(self.dir / "a.png")
        self.assertHas(self.results({"platform": "facebook", "text": "Hi.", "link": "https://example.com", "pictures": ["a.png"]}), "WARN", "the link is not in the text")

    def test_platform_file(self):
        for key, v in TABLE.items():
            for fmt, f in v["formats"].items():
                for name, d in f["limits"].items():
                    where = f"{key}/{fmt} {name}"
                    self.assertRegex(d["source"], r"^https://", where)
                    self.assertRegex(d["checked"], r"^\d{4}-\d\d-\d\d$", where)


class Reading(Case):
    def test_bom_and_crlf(self):
        text = "First line.\r\nSecond line."
        for raw in (lambda s: b"\xef\xbb\xbf" + s.replace("\n", "\r\n").encode("utf-8"), lambda s: s.encode("utf-8")):
            self.data({"id": "a", "platform": "x", "text": text}, raw=raw)
            self.assertEqual(Project(self.file).posts[0]["body"], "First line.\nSecond line.")

    def test_wrong_input_is_exit_2(self):
        good = {"id": "a", "platform": "x", "text": "Hi."}
        for change, part in (({"platform": "myspace"}, "unknown platform"), ({"platform": "x/story"}, "no format"), ({"date": "31.01.2027"}, "2027-01-31"), ({"status": "maybe"}, "status"),
                             ({"id": "../up"}, "post id"), ({"id": "con"}, "post id"), ({"link": "javascript:alert(1)"}, "http"), ({"lang": "<b>"}, "lang")):
            with self.subTest(change):
                code, out = run("check", self.data({**good, **change}))
                self.assertEqual(code, 2, out)
                self.assertIn(part, out)
        self.file.write_text("{oops", encoding="utf-8")
        self.assertEqual(run("check", self.file)[0], 2)
        self.file.write_bytes('{"brand": "é"}'.encode("latin-1"))
        self.assertIn("UTF-8", run("check", self.file)[1])
        self.assertEqual(run("check", self.dir / "nothing.json")[0], 2)

    def test_paths_stay_inside(self):
        picture(self.dir.parent / "secret.png")
        post = {"id": "a", "platform": "facebook", "text": "Hi."}
        for path in ("../secret.png", str(self.dir.parent / "secret.png"), "..\\secret.png"):
            code, out = run("check", self.data({**post, "pictures": [path]}))
            self.assertEqual(code, 2)
            self.assertIn("outside", out)
            self.assertEqual(run("check", self.file, "--allow", self.dir.parent)[0], 0)
        self.assertEqual(run("check", self.data(post, sources={"document": ["../"]}))[0], 2)
        self.assertEqual(run("build", self.data(post, out=".."))[0], 2)

    def test_platform_names(self):
        self.assertEqual(split_platform("Google Business", TABLE)[0] if "google-business" in TABLE else "", "google-business")
        self.assertEqual(split_platform("shorts", TABLE), ("youtube", "short"))
        self.assertEqual(split_platform("IG", TABLE), ("instagram", "post"))

    def test_overrides_and_links(self):
        p = self.project({"id": "a", "platforms": ["facebook", "instagram", "instagram/story"], "text": "Long. {link}", "link": "https://example.com/p?x=1#top",
                          "overrides": {"instagram": {"text": "Short."}, "instagram/story": {"text": "Story."}}}, rules={"utm": True})
        self.assertEqual([x["id"] for x in p.posts], ["a-facebook", "a-instagram", "a-instagram-story"])
        self.assertEqual([x["body"].split(".")[0] for x in p.posts], ["Long", "Short", "Story"])
        self.assertIn("https://example.com/p?x=1&utm_source=facebook&utm_medium=social&utm_campaign=a#top", p.posts[0]["body"])
        self.assertEqual(utm("https://example.com/?utm_source=z", "x", "c"), "https://example.com/?utm_source=z")


class Sources(Case):
    BRIEF = "# Brief\n\nWe repair bicycles in one day. Bring your bike before nine and take it home the same evening. A full service costs 45 euros in winter.\n"

    def rows(self, text, **top):
        (self.dir / "sources").mkdir(exist_ok=True)
        (self.dir / "sources/brief.md").write_bytes(self.BRIEF.replace("\n", "\r\n").encode("utf-8"))
        project = self.project({"id": "a", "platform": "facebook", "text": text}, **{"sources": {"document": "sources"}, **top})
        return sources.collect(project)["posts"]["a"]["text"], project

    def test_same_reworded_new(self):
        rows, _ = self.rows("We repair bicycles in ONE day!\n\nBring your bike before nine and you take it home the same evening.\n\nDragons like none of this at all.")
        self.assertEqual([(r["k"], r.get("how")) for r in rows], [("document", "same"), ("document", "reworded"), ("new", None)])
        self.assertEqual(rows[1]["orig"], "Bring your bike before nine and take it home the same evening.")
        self.assertEqual(rows[0]["src"], "sources/brief.md")

    def test_changed_number_is_reported(self):
        rows, project = self.rows("A full service costs 49 euros in winter.")
        self.assertEqual(rows[0]["numbers"], ["49"])
        self.assertHas(check(project, project.posts[0], sources.collect(project)["posts"]["a"]), "WARN", "number not in the source: 49")

    def test_checked_by_hand_and_unchecked(self):
        rows, _ = self.rows("Wir reparieren an einem Tag.", text_sources=[{"contains": "reparieren", "source": "brief", "original": "We repair bicycles in one day."}])
        self.assertEqual((rows[0]["k"], rows[0]["how"]), ("document", "reworded"))
        rows, _ = self.rows("Anything.", sources={})
        self.assertEqual(rows[0]["k"], "unchecked")

    def test_docx_and_html(self):
        with zipfile.ZipFile(self.dir / "a.docx", "w") as z:
            z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Tom &amp; Ann open</w:t></w:r><w:r><w:t> the shop.</w:t></w:r></w:p></w:body></w:document>")
        self.assertIn("Tom & Ann open the shop.", sources.read_text(self.dir / "a.docx"))
        (self.dir / "a.html").write_text("<style>x{}</style><p>One <b>bold</b> word.</p><script>no()</script>", encoding="utf-8")
        self.assertEqual(sources.read_text(self.dir / "a.html").split(), ["One", "bold", "word."])

    def test_sentences(self):
        self.assertEqual(sources.sentences("Go to https://example.com/a.b now. It costs 3.50, i.e. little. Ok?"), ["Go to https://example.com/a.b now.", "It costs 3.50, i.e. little.", "Ok?"])
        self.assertEqual(len(sources.sentences("これは一つ。これは二つ。")), 2)

    def test_stale_notes(self):
        self.rows("We repair bicycles in one day.")
        self.assertEqual(run("build", self.file)[0], 0)
        self.data({"id": "a", "platform": "facebook", "text": "Something else now."}, sources={"document": "sources"})
        self.assertIn("older", run("verify", self.file)[1])
        code, out = run("build", self.file, "--keep-notes")
        self.assertIn("older than the post: a", out)
        self.assertTrue(payload(self.dir / "proof/index.html")["posts"][0]["stale"])
        run("build", self.file)
        self.assertFalse(payload(self.dir / "proof/index.html")["posts"][0]["stale"])
        self.assertEqual(run("verify", self.file)[0], 0)


class AiMarks(Case):
    def verdict(self, name="a.png", **save):
        picture(self.dir / name, (640, 640), **save)
        return ai_marks.scan(self.dir / name)["verdict"]

    def png(self, **texts):
        info = PngInfo()
        for k, v in texts.items():
            info.add_text(k, v)
        return self.verdict(pnginfo=info)

    def test_marks(self):
        self.assertEqual(self.png(parameters="a castle\nNegative prompt: fog\nSteps: 20, Sampler: Euler a, CFG scale: 7"), "ai")
        self.assertEqual(self.png(prompt='{"3": {"class_type": "KSampler"}}'), "ai")
        self.assertEqual(self.png(Software="Midjourney"), "ai")
        self.assertEqual(self.verdict("b.jpg", xmp=(XMP % "trainedAlgorithmicMedia").encode()), "ai")
        self.assertEqual(self.verdict("c.jpg", xmp=(XMP % "compositeWithTrainedAlgorithmicMedia").encode()), "ai_edited")

    def test_no_marks(self):
        self.assertEqual(self.verdict(), "none")
        self.assertEqual(self.png(Software="Camera 5.1", parameters="none of note"), "none")
        self.assertEqual(self.verdict("d.jpg", xmp=(XMP % "digitalCapture").encode()), "none")

    def test_credentials_alone_are_not_ai(self):
        self.verdict()
        with open(self.dir / "a.png", "ab") as f:
            f.write(b"jumb\0\0\0\x1ec2pa")
        self.assertEqual(ai_marks.scan(self.dir / "a.png")["verdict"], "credentials")

    def test_label_and_contradiction(self):
        info = PngInfo()
        info.add_text("parameters", "x\nSteps: 20, Sampler: Euler")
        picture(self.dir / "p/marked.png", pnginfo=info)
        picture(self.dir / "p/hand.png")
        picture(self.dir / "p/none.png")
        project = self.project({"id": "a", "platform": "facebook", "text": "Hi.", "pictures": ["p/marked.png", "p/hand.png", "p/none.png"]},
                               pictures={"p/marked.png": {"origin": "own"}, "p/h*.png": {"origin": "ai"}})
        n = sources.collect(project)["posts"]["a"]["pictures"]
        self.assertEqual([x["origin"] for x in n], ["ai", "ai", "unknown"])
        self.assertIn("the data file says", n[0]["warn"][0])
        self.assertEqual(n[1]["why"], [])


class Changes(Case):
    def test_compare(self):
        im = picture(self.dir / "o.png", (1600, 1200))
        self.assertEqual(sources.compare(self.dir / "o.png", self.dir / "o.png"), ["not cropped"])
        im.crop((300, 200, 1300, 1000)).save(self.dir / "crop.png")
        self.assertRegex(sources.compare(self.dir / "o.png", self.dir / "crop.png")[0], r"cropped: about (3\d|4\d|5\d)%")
        im.point(lambda v: min(255, v + 40)).resize((800, 600)).save(self.dir / "light.png")
        notes = sources.compare(self.dir / "o.png", self.dir / "light.png")
        self.assertIn("brightened", notes)
        self.assertIn("resized from 1600x1200 to 800x600", notes)
        ImageDraw.Draw(im).rectangle((1000, 60, 1560, 300), fill="#ffffff")
        im.save(self.dir / "logo.png")
        self.assertTrue(any(x.startswith("part of the picture differs") for x in sources.compare(self.dir / "o.png", self.dir / "logo.png")))
        Image.effect_noise((1600, 1200), 90).convert("RGB").save(self.dir / "other.png")
        self.assertIn("could not be lined up", sources.compare(self.dir / "o.png", self.dir / "other.png")[0])


class Page(Case):
    EVIL = '</script><script>alert("1")</script><img src=x onerror=\'alert(2)\'> & "quotes" \u2028'

    def one_of_each(self):
        picture(self.dir / "pictures/a b é.png")
        (self.dir / "clip.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + b"\0" * 64)
        posts = []
        for key, v in TABLE.items():
            for fmt, spec in v["formats"].items():
                p = {"id": f"{key}-{fmt}", "platform": key, "format": fmt, "headline": "A title", "text": "Hello there.\n\nשלום עולם مرحبا", "lang": "he",
                     "link": "https://example.com/", "comment": "First {link}", "date": "2027-01-31"}
                p.update({"video": "clip.mp4"} if spec.get("video") else {"pictures": [{"file": "pictures/a b é.png", "alt": "x"}]})
                posts.append(p)
        return posts

    def test_every_platform_builds(self):
        posts = self.one_of_each()
        code, out = run("build", self.data(*posts))
        self.assertEqual(code, 0, out)
        d = payload(self.dir / "proof/index.html")
        self.assertEqual(len(d["posts"]), sum(len(v["formats"]) for v in TABLE.values()))
        js = (ROOT / "assets/page.js").read_text(encoding="utf-8")
        for p in d["posts"]:
            self.assertRegex(js, rf"(?m)^ {p['layout']}(:|,|\b)|^ phone, micro, chat", p["id"])
        self.assertEqual(run("verify", self.file)[0], 0)

    def test_escaping(self):
        picture(self.dir / "a.png")
        post = {"id": "a", "platform": "facebook", "title": self.EVIL, "headline": self.EVIL, "text": self.EVIL, "comment": self.EVIL, "notes": [self.EVIL], "pictures": [{"file": "a.png", "alt": self.EVIL}]}
        self.data(post, brand={"name": self.EVIL, "handle": self.EVIL})
        self.assertIn(run("build", self.file, "--client")[0], (0, 1))
        for name in ("index.html", "client.html"):
            html = (self.dir / "proof" / name).read_text(encoding="utf-8")
            self.assertEqual(html.count("<script"), 2, name)
            self.assertEqual(html.count("</script"), 2, name)
            self.assertNotIn("<img src=x", html)
            self.assertIn("alert", payload(self.dir / "proof" / name)["posts"][0]["body"])
            self.assertNotRegex(html, r'(?:src|href)="https?://')
            self.assertIn("default-src 'none'", html)

    def test_script_escapes_what_it_inserts(self):
        js = (ROOT / "assets/page.js").read_text(encoding="utf-8")
        for m in re.finditer(r"\$\{(p|c|x|r|w|u|l)\.(\w+)\}", js):
            self.fail(f"inserted without e(): {m.group(0)}")
        self.assertNotRegex(js, r"\beval\(|new Function|fetch\(|XMLHttpRequest|localStorage")

    def test_client_page_has_no_notes(self):
        self.data({"id": "a", "platform": "x", "text": "Hi.", "notes": ["SECRET-NOTE"], "status": "question"})
        run("build", self.file, "--client")
        html = (self.dir / "proof/client.html").read_text(encoding="utf-8")
        self.assertNotIn("SECRET-NOTE", html)
        self.assertIn("SECRET-NOTE", (self.dir / "proof/index.html").read_text(encoding="utf-8"))
        d = payload(self.dir / "proof/client.html")
        self.assertFalse(d["withNotes"])
        self.assertFalse({"log", "notes", "checks"} & set(d["posts"][0]))
        self.assertEqual(d["posts"][0]["status"], "")

    def test_folders_and_single_file(self):
        picture(self.dir / "a.jpg")
        self.data({"id": "a", "platform": "facebook", "date": "2027-01-31", "text": "Hi.", "hashtags": "one", "link": "https://example.com", "comment": "See {link}",
                   "pictures": [{"file": "a.jpg", "alt": "A thing"}]})
        self.assertEqual(run("build", self.file)[0], 0)
        d = self.dir / "proof/posts/2027-01-31_a"
        self.assertEqual({f.name for f in d.iterdir()}, {"text.txt", "first-comment.txt", "link.txt", "alt-text.txt", "picture-1.jpg", "check.txt"})
        self.assertEqual((d / "text.txt").read_bytes(), b"Hi.\n\n#one\n")
        self.assertEqual((d / "picture-1.jpg").read_bytes(), (self.dir / "a.jpg").read_bytes())
        self.assertEqual(run("build", self.file, "--single-file", "--no-folders")[0], 0)
        self.assertFalse((self.dir / "proof/posts").exists() or (self.dir / "proof/page-files").exists())
        self.assertTrue(all(v.startswith("data:image/") for v in payload(self.dir / "proof/index.html")["files"].values()))
        self.assertEqual(run("verify", self.file)[0], 0)

    def test_metadata_is_not_on_the_page(self):
        ex = Image.Exif()
        ex[272] = "SECRETCAM"
        ex.get_ifd(0x8825)[1] = "N"
        picture(self.dir / "private name.jpg", exif=ex)
        code, out = run("build", self.data({"id": "a", "platform": "facebook", "text": "Hi.", "pictures": [{"file": "private name.jpg", "alt": "x"}]}), "--client")
        self.assertIn("GPS", out)
        for f in (self.dir / "proof/page-files").iterdir():
            self.assertNotIn(b"SECRETCAM", f.read_bytes())
        self.assertNotIn("private name", (self.dir / "proof/client.html").read_text(encoding="utf-8"))

    def test_output_folder_is_safe(self):
        (self.dir / "proof").mkdir()
        (self.dir / "proof/mine.txt").write_text("keep")
        self.data({"id": "a", "platform": "x", "text": "Hi."})
        self.assertEqual(run("build", self.file)[0], 2)
        (self.dir / "proof/mine.txt").unlink()
        self.assertEqual(run("build", self.file)[0], 0)
        (self.dir / "proof/mine.txt").write_text("keep")
        self.assertEqual(run("build", self.file)[0], 0)
        self.assertEqual((self.dir / "proof/mine.txt").read_text(), "keep")

    def test_missing_picture_and_exit_codes(self):
        self.data({"id": "a", "platform": "facebook", "text": "Hi.", "pictures": ["gone.png"]})
        code, out = run("build", self.file)
        self.assertEqual(code, 1)
        self.assertIn("FAIL a: picture 1 is missing", out)
        self.assertEqual(payload(self.dir / "proof/index.html")["posts"][0]["pics"], [None])
        code, out = run("check", self.file, "--json")
        self.assertEqual(json.loads(out)["exit"], 1)
        picture(self.dir / "gone.png")
        self.assertEqual(run("check", self.file)[0], 0)
        self.assertEqual(run("check", self.file, "--strict")[0], 1)

    def test_verify_finds_damage(self):
        self.data({"id": "a", "platform": "x", "text": "Hi."})
        run("build", self.file)
        (self.dir / "proof/posts/a/text.txt").write_text("changed")
        self.assertIn("not the text in the data", run("verify", self.file)[1])
        (self.dir / "proof/posts/a/text.txt").unlink()
        code, out = run("verify", self.file)
        self.assertEqual(code, 1)
        self.assertIn("missing file", out)

    def test_interface_language(self):
        self.assertEqual(build.ui_strings("de")["mock"]["like"] == build.ui_strings("en")["mock"]["like"], False)
        self.assertEqual(build.ui_strings("xx"), build.ui_strings("en"))
        used = set(re.findall(r"\bT\.(\w+)", (ROOT / "assets/page.js").read_text(encoding="utf-8")))
        self.assertFalse(used - set(build.ui_strings("en")["page"]))
        mock_keys = set(re.findall(r"\bm\(p\)\.(\w+)|\bM\.(\w+)", (ROOT / "assets/page.js").read_text(encoding="utf-8")))
        self.assertFalse({a or b for a, b in mock_keys} - set(build.ui_strings("en")["mock"]))


class Cards(Case):
    HTML = '<title>Plain</title><meta property="og:title" content="Tom &amp; Ann"><meta name="description" content="Words"><meta property="og:image" content="https://example.com/img/share.png">'

    def test_local_page(self):
        (self.dir / "site").mkdir()
        (self.dir / "site/p.html").write_text(self.HTML, encoding="utf-8")
        picture(self.dir / "site/img/share.png", (1200, 630))
        project = self.project({"id": "a", "platform": "facebook", "text": "Hi.", "link": "https://example.com/p"}, link_cards={"https://example.com/p": {"html": "site/p.html"}})
        c = links.card(project, "https://example.com/p")
        self.assertEqual((c["title"], c["description"], c["host"], c["image"].name), ("Tom & Ann", "Words", "example.com", "share.png"))

    def test_only_links_goes_online(self):
        self.data({"id": "a", "platform": "facebook", "text": "Hi. {link}", "link": "https://example.com/p"})
        with mock.patch("socket.getaddrinfo", side_effect=AssertionError("network used")), mock.patch.object(links, "_get", side_effect=AssertionError("network used")):
            self.assertEqual(run("build", self.file)[0], 0)

    def test_private_addresses_are_refused(self):
        for url in ("http://127.0.0.1/", "http://localhost/", "http://10.0.0.1/", "file:///etc/passwd", "http://[::1]/"):
            with self.assertRaises(ValueError):
                links._public(url)

    def test_links_command(self):
        self.data({"id": "a", "platform": "facebook", "text": "Hi. {link}", "link": "https://example.com/p"})
        buf = io.BytesIO()
        Image.new("RGB", (1200, 630), "red").save(buf, "PNG")
        answers = {"https://example.com/p": (self.HTML.encode(), "utf-8", "https://example.com/p"), "https://example.com/img/share.png": (buf.getvalue(), "utf-8", "")}
        with mock.patch.object(links, "_get", side_effect=lambda u: answers[u]):
            self.assertEqual(run("links", self.file)[0], 0)
        self.assertEqual(json.loads(self.file.read_text(encoding="utf-8"))["link_cards"]["https://example.com/p"]["title"], "Tom & Ann")
        self.assertEqual(run("build", self.file)[0], 0)
        self.assertEqual(payload(self.dir / "proof/index.html")["cards"]["https://example.com/p"]["title"], "Tom & Ann")


class Inputs(Case):
    def test_init(self):
        code, out = run("init", self.dir / "new", "--platforms", "facebook,shorts,x")
        self.assertEqual(code, 0, out)
        self.assertEqual(run("init", self.dir / "new")[0], 2)

    def test_init_default_builds_clean(self):
        run("init", self.dir / "new")
        self.assertEqual(run("build", self.dir / "new/posts.json", "--strict", "--client")[0], 0)
        self.assertEqual(run("verify", self.dir / "new/posts.json")[0], 0)

    def test_csv(self):
        f = self.dir / "plan.csv"
        for raw in (b"\xef\xbb\xbf" + "Network;Caption;Image;Date\r\nfacebook,x;Grüße!;a.png;2027-01-31\r\n".encode("utf-8"),
                    'network,caption,image,date\n"facebook,x",Grüße!,a.png,2027-01-31\n'.encode("utf-8")):
            f.write_bytes(raw)
            code, out = run("import", f, "--force")
            self.assertEqual(code, 0, out)
            p = json.loads((self.dir / "plan.json").read_text(encoding="utf-8"))["posts"][0]
            self.assertEqual((p["platforms"], p["text"], p["pictures"][0]["file"], p["date"]), (["facebook", "x"], "Grüße!", "a.png", "2027-01-31"))
        self.assertEqual(run("import", f)[0], 2)  # never replaces without --force

    def test_folder(self):
        d = self.dir / "texts"
        picture(d / "2027-01-31_instagram_new-lamp.png")
        picture(d / "2027-01-31_instagram_new-lamp-2.png")
        (d / "2027-01-31_instagram_new-lamp.txt").write_bytes("alt: One|Two\r\n---\r\nHello.\r\n".encode())
        (d / "readme.txt").write_text("nothing")
        code, out = run("import", d)
        self.assertEqual(code, 0, out)
        self.assertIn("skipped readme.txt", out)
        p = json.loads((d / "posts.json").read_text(encoding="utf-8"))["posts"][0]
        self.assertEqual((p["platform"], p["date"], p["text"]), ("instagram", "2027-01-31", "Hello."))
        self.assertEqual([x["alt"] for x in p["pictures"]], ["One", "Two"])

    def test_platforms_command(self):
        code, out = run("platforms")
        self.assertEqual(code, 0)
        self.assertTrue(all(k in out for k in TABLE))
        self.assertIn("https://", run("platforms", "x")[1])


class Repository(unittest.TestCase):
    EXAMPLE = ROOT / "examples/battlesteady/posts.json"

    def test_example_shows_everything(self):
        project = Project(self.EXAMPLE)
        self.assertEqual({(p["platform"], p["format"]) for p in project.posts}, {(k, f) for k, v in TABLE.items() for f in v["formats"]})
        notes = sources.collect(project)
        rows = [r for n in notes["posts"].values() for r in n["text"]]
        self.assertTrue({"document", "website", "draft", "new"} <= {r["k"] for r in rows})
        self.assertEqual({r.get("how") for r in rows}, {"same", "reworded", None})
        self.assertEqual({x["origin"] for n in notes["posts"].values() for x in n["pictures"]}, {"own", "client", "stock", "website", "drawn", "ai", "unknown"})
        failing = {p["id"] for p in project.posts if any(r[0] == "FAIL" for r in check(project, p, notes["posts"][p["id"]]))}
        self.assertEqual(failing, {"too-long"})
        self.assertEqual({p["status"] for p in project.posts}, {"ready", "question", "posted"})

    def test_committed_pictures_have_no_metadata(self):
        for f in [*(ROOT / "examples").rglob("*"), *(ROOT / "docs").iterdir()]:
            if f.suffix in (".png", ".jpg") and "proof" not in f.parts and f.name != "demo-ai-marker.png":
                with Image.open(f) as im:
                    self.assertFalse(len(im.getexif()), f.name)
                    self.assertFalse(set(im.info) - {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi", "progressive", "progression"}, f.name)

    def test_large_picture_is_a_named_dialog_and_motion_can_be_off(self):
        html, js = ((ROOT / "assets" / f).read_text(encoding="utf-8") for f in ("page.html", "page.js"))
        self.assertIn('<dialog id="box">', html)
        for part in ("box.showModal()", 'box.setAttribute("aria-label", T.large', "bx[bi].alt", "prefers-reduced-motion", 'calm.matches ? "auto"'):
            self.assertIn(part, js)

    def test_docs_name_every_platform_and_command(self):
        readme, ref = (ROOT / "README.md").read_text(encoding="utf-8"), (ROOT / "references/platforms.md").read_text(encoding="utf-8")
        for v in TABLE.values():
            self.assertIn(v["name"], readme)
        for cmd in ("init", "import", "check", "sources", "links", "build", "verify", "platforms"):
            self.assertIn(f"`{cmd}", readme)
        self.assertIn("left out", ref.lower())


if __name__ == "__main__":
    unittest.main()
