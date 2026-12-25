# posts.json

One UTF-8 JSON file. Paths are relative to the file and must stay inside its folder (or a folder given with `--allow`). Unknown keys are reported; keys that start with `_` are ignored and can hold remarks.

## Top level

| Key | What it is |
| --- | --- |
| `brand` | `name` (required), `handle`, `avatar` (picture), `avatar_square` (for square avatars; default: `avatar`), `accent` (`#rrggbb`, the colour of the bar), `site`, `platforms` (`{"x": {"name": "...", "handle": "...", "avatar": "..."}}` where an account differs) |
| `out` | output folder, default `proof` |
| `sources` | `{"document": [...], "website": [...], "draft": [...]}`: files or folders to compare the texts with. Reads txt, md, docx, html, json, csv, and pdf when `pdftotext` is installed |
| `text_sources` | sentences a person has traced: `[{"contains": "part of the sentence", "source": "brief.md", "original": "the sentence there", "kind": "document"}]` |
| `pictures` | origin of pictures by path or pattern: `{"photos/2026-*.jpg": {"origin": "own"}}`, see below |
| `link_cards` | link previews by address: `{"https://example.com/": {"title", "description", "image"}}` or `{"html": "saved-page.html"}` to read the share tags of a local page. `links` fills this in from the web |
| `rules` | your own checks, see below |
| `posts` | the list of posts (required) |

## A post

| Key | What it is |
| --- | --- |
| `id` | required; letters, digits, `-`, `_`. Used in folder names |
| `platform` or `platforms` | `"x"`, `"instagram/reel"`, or a list. Without a format the first one is used (`post`, `pin`, `video`, `story` on Snapchat). `post_proof.py platforms` lists all |
| `title` | working title, shown above the mock-up, never part of the post |
| `topic` | groups posts in the topic filter and names the campaign in the link; default: the id |
| `headline` | the public title: Pinterest, YouTube, Reddit, TikTok photo posts |
| `text` | a string, or a list of paragraphs. `{link}` becomes the address |
| `hashtags` | a list, with or without `#`; added as the last paragraph and counted |
| `pictures` | `["a.jpg", {"file": "b.jpg", "alt": "what it shows"}]`. With a video, the first picture is the cover |
| `video` | mp4, mov, m4v or webm |
| `link`, `comment`, `button` | the address; the first comment; the label of a button or story sticker |
| `community` | for Reddit, `"r/name"` |
| `lang` | language code, default `en`. Any language works, right to left ones too |
| `date` | `2027-01-31` |
| `status` | `ready`, `question` or `posted` |
| `notes` | remarks, or the open questions when the status is `question` |
| `posted_url` | address of the live post |
| `overrides` | `{"x": {"text": "..."}, "instagram/story": {"pictures": [...]}}`: replaces keys for one platform or format |

One entry with several platforms becomes several posts, named `id-platform` or `id-platform-format`.

## Pictures

`origin` is one of `own`, `client`, `stock`, `website`, `drawn`, `ai`, `unknown` (the default). Also: `credit`, `original` (path of the untouched file, for the comparison), `changes` (a list of what you did), `words` (the words on the picture, traced like the text). An exact path wins over a pattern; among patterns the first match counts.

## Rules

| Key | What it does |
| --- | --- |
| `avoid` | whole words or phrases that must not appear, case ignored |
| `avoid_regex` | the same as regular expressions |
| `utm` | `true` adds `utm_source`, `utm_medium=social` and `utm_campaign` to links that have none |
| `max_first_sentence` | longest first sentence, in characters |
| `require_alt` | `false` turns the missing alt text warning into information |

A text with `{?anything}`, `TODO` or `TBD` always fails: use `{?price}` for a fact you still need.

## Import

`import posts.csv` reads a table with a `platform` column and any of the post keys; common names such as caption, image, network and url are understood. Separate several values with `;` (alt texts and notes with `|`). `import FOLDER` reads `2027-01-31_instagram_name.txt` with `name` pictures beside it (`..._name.jpg`, `..._name-2.jpg`), or one sub-folder per post. A text file may start with `key: value` lines and a line `---`. See `examples/import`.

## Output

| File | What it is |
| --- | --- |
| `index.html` | the page with notes; needs `page-files/` beside it unless built with `--single-file` |
| `client.html` | with `--client`: the mock-ups only. The notes, checks and status are not in the file at all; the working titles are |
| `posts/<date>_<id>/` | `text.txt`, `title.txt`, `first-comment.txt`, `link.txt`, `button.txt`, `alt-text.txt`, `picture-1.jpg`..., `video.mp4`, `check.txt` (only what the post has) |
| `overview.csv` | one line per post |
| `notes.json` | the origin notes; `--keep-notes` reuses them |

`build` empties only a folder it made itself, and only of the files it wrote. Pictures on the page are smaller copies without metadata; the ones in the post folders are your files, byte for byte.
