---
name: post-proof
description: Preview planned social media posts before publishing. One JSON file of posts becomes one offline HTML page of realistic mock-ups for Facebook, Instagram, LinkedIn, Google Business Profile, TikTok, X, Threads, Bluesky, Mastodon, Pinterest, YouTube, Reddit, WhatsApp, Telegram and Snapchat, with the "see more" fold, platform limits checked, and notes beside each post that say which sentences come from the client's documents, which are new, and which pictures are AI-made. Also writes paste-ready post folders and a clean page for client approval. Use when the user wants to preview, mock up, proof, check or hand over social posts, a content calendar or a campaign, asks how a post will look or where the text gets cut, or wants to know where post texts and pictures came from. Not for publishing or scheduling, not for editing photos, not for paid ad accounts.
license: MIT
metadata:
  author: Marton Rozsas
  version: "1.0.1"
---

# post-proof

The scripts do the work: counting, folding, comparing with the sources, scanning pictures, building the page.
You edit one small file, `posts.json`, and read short reports. Never write the HTML, never copy texts into the page,
never read the built page or `notes.json` to find problems: the reports name them.

## Run

`S` is this folder. Python 3.10+ and Pillow (`pip install -r S/requirements.txt`); ffmpeg is optional (video covers, video length).

| Step | Command |
| --- | --- |
| Start | `python S/scripts/post_proof.py init FOLDER --platforms facebook,instagram,x` |
| Or import | `python S/scripts/post_proof.py import posts.csv` (or a folder of text files with pictures) |
| Check while writing | `python S/scripts/post_proof.py check posts.json` |
| Build everything | `python S/scripts/post_proof.py build posts.json` |
| Page for the client | add `--client` (a second page without any notes) and `--single-file` (one file to send) |
| Check the result | `python S/scripts/post_proof.py verify posts.json` |

Also: `sources` (origin counts only), `links` (reads link preview cards from the web), `platforms [NAME]` (limits with their sources).
Exit codes: 0 fine, 1 a FAIL was found (the files are still written), 2 wrong input. One line per problem.

## Write posts.json

```json
{"brand": {"name": "Example Bikes", "handle": "examplebikes", "avatar": "logo.png", "accent": "#2f3b45"},
 "sources": {"document": ["sources"], "website": ["site"], "draft": ["drafts"]},
 "pictures": {"pictures/shop-*.jpg": {"origin": "own"}},
 "rules": {"utm": true, "avoid": ["best in town"]},
 "posts": [{"id": "one-day-repair", "platforms": ["facebook", "instagram", "x"], "lang": "en", "date": "2027-01-11",
   "status": "ready", "text": ["First paragraph.", "Second paragraph."], "hashtags": ["bikerepair"],
   "pictures": [{"file": "pictures/shop-1.jpg", "alt": "A bicycle on a stand"}],
   "link": "https://example.com/repair", "comment": "Book: {link}",
   "overrides": {"x": {"comment": "", "text": "One short sentence. {link}"}}}]}
```

All keys: [references/data-format.md](references/data-format.md). Read it only when you need a key that is not above.

## Work

1. Put the user's documents, saved web pages and earlier drafts in folders and name them under `sources`. Without them every sentence is "not compared".
2. Write the posts once and list the platforms; use `overrides` only where a platform needs a different text.
3. Run `check`, fix every FAIL, and fix or explain every WARN. `number not in the source` is the one to take most seriously: compare with the document before changing anything.
4. Set the `origin` of the pictures you know. Leave the others out: "Origin unknown" is the honest answer. Never label a picture as own or client because it looks like it.
5. A sentence the script calls new, but which is a translation or a free rewording of a document: add it to `text_sources` with the original sentence, after reading both.
6. Anything only the user can answer: `"status": "question"` and the question in `notes`.
7. Run `build` and give the user the full path of `index.html`.
   - With a browser: open the page once at desktop width and look at each platform first.
   - Without one (SSH, a server): do not try to open it. Run `check posts.json --json`, work from its `problems`, and say
     that nobody has looked at the page yet. Build with `--single-file`, so the page is one file, and give the user the
     copy command to run on their own computer: `scp USER@HOST:/full/path/index.html .`

## Rules

- Do not invent facts, prices, reviews, numbers of likes or followers. The mock-ups show none on purpose.
- A file without an AI mark is not proof that a person made it. Say "no mark found", never "not AI".
- The mock-ups are approximations. Limits marked `~` or "approximate" are not published by the platform: say so if it matters.
- `links` is the only command that goes online. Run it when the user wants real link previews; otherwise fill in `link_cards`.
- This skill does not publish. Hand over the folders in `posts/`; the user posts them.
- To add or correct a limit, edit `assets/platforms.json` with a source and a date: [references/platforms.md](references/platforms.md).
- How the origin notes are made and what they cannot see: [references/source-notes.md](references/source-notes.md).
