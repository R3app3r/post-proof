# post-proof

See every planned social post the way it will look on its platform, with notes beside it that say where each sentence and picture came from.

![The example page: a Facebook post as it will look, and beside it the checks and the origin of every sentence](docs/page.jpg)

You keep the posts in one small JSON file. One command turns it into one HTML page that works offline, checks the limits of 15 platforms, and writes a folder per post that is ready to paste. It is a Claude skill, and the scripts work just as well without Claude.

## What people use it for

**Get a client's yes before anything goes out.** `--client` writes a second page with the mock-ups only. The notes, checks and statuses are not in that file, not even hidden. With `--single-file` it is one file that you can send.

![The client page with a LinkedIn and an Instagram post](docs/client.jpg)

**See where "see more" falls.** The text is cut where the platform is likely to cut it. If the first sentence does not survive, you get a warning.

**Write one text for many platforms.** List the platforms and override only what differs. Length, hashtags, pictures and shapes are checked for each one, and characters are counted the way that platform counts them.

**Know which sentences come from the client and which are new.** Each sentence is compared with the documents, web pages and earlier drafts you name. A reworded sentence is shown with its original, and a number that is not in the original is reported. Here the brief says 3 rounds and the post says 4:

![A post for X that fails: too long, a word to avoid, and a number that is not in the source](docs/checks.jpg)

**Spot AI-made pictures.** Files that carry the mark of an image generator are labelled, and you can label the others by hand. (Both pictures below were drawn by a script; the first carries a demo marker.)

![An Instagram post with two pictures labelled as AI pictures](docs/ai-pictures.jpg)

**Hand over folders that are ready to paste.** Each post gets a folder with the text, first comment, link, alt texts, pictures in order and the check report. The page also has copy buttons.

Vertical formats are there too, with the text where it will cover the picture:

![TikTok, Facebook story and YouTube short mock-ups](docs/tall.jpg)

## Quick start

You need Python 3.10 or newer. ffmpeg is optional: it makes cover pictures for videos and measures their length.

```bash
git clone https://github.com/R3app3r/post-proof
cd post-proof
pip install -r requirements.txt
python scripts/post_proof.py build examples/battlesteady/posts.json --client
```

Open `examples/battlesteady/proof/index.html`. The command ends with exit code 1, because one example post is too long on purpose.

Your own project:

```bash
python scripts/post_proof.py init my-posts --platforms facebook,instagram,linkedin
python scripts/post_proof.py build my-posts/posts.json
```

### As a Claude skill

```bash
git clone https://github.com/R3app3r/post-proof ~/.claude/skills/post-proof
pip install -r ~/.claude/skills/post-proof/requirements.txt
```

Or as a plugin: `/plugin marketplace add R3app3r/post-proof`, then `/plugin install post-proof@post-proof`. Then ask, for example, "show me how these posts will look". The scripts do the work. The model edits the JSON file and reads reports of a few lines, so a run costs few tokens.

## Commands

| Command | What it does |
| --- | --- |
| `init FOLDER` | a starter project that builds at once |
| `import FILE` | turns a CSV table, or a folder of text files with pictures, into a `posts.json` |
| `check posts.json` | limits and rules, one line per problem, writes nothing |
| `sources posts.json` | where the sentences and pictures come from, writes nothing |
| `build posts.json` | the page, the notes and the post folders |
| `verify posts.json` | checks that the output is complete and up to date |
| `links posts.json` | reads link preview cards from the web; the only command that goes online |
| `platforms [NAME]` | all limits, with their sources |

Exit codes: 0 fine, 1 a check failed, 2 wrong input. `--json` prints JSON.

## Working over SSH

Nothing needs a screen except looking at the page. `check posts.json --json` gives every problem as JSON. `build` writes to the `proof` folder next to `posts.json`; with `--single-file` the page is one file that is easy to copy. Run the `scp` line on your own computer:

```bash
python scripts/post_proof.py check my-posts/posts.json --json
python scripts/post_proof.py build my-posts/posts.json --single-file
scp me@server:my-posts/proof/index.html .
```

## The data file

```json
{
  "brand": {"name": "Example Bikes", "handle": "examplebikes", "avatar": "logo.png", "accent": "#2f3b45"},
  "sources": {"document": ["sources"]},
  "pictures": {"pictures/shop-*.jpg": {"origin": "own"}},
  "rules": {"utm": true, "avoid": ["best in town"]},
  "posts": [{
    "id": "one-day-repair",
    "platforms": ["facebook", "instagram", "x"],
    "date": "2027-01-11",
    "text": ["We repair bicycles in one day.", "What does yours need?"],
    "hashtags": ["bikerepair"],
    "pictures": [{"file": "pictures/shop-1.jpg", "alt": "A bicycle on a stand"}],
    "link": "https://example.com/repair",
    "comment": "Book a day: {link}",
    "overrides": {"instagram": {"comment": ""}, "x": {"text": "We repair bicycles in one day. {link}", "comment": ""}}
  }]
}
```

Everything else: [references/data-format.md](references/data-format.md). Post texts can be in any language, right to left ones too. The page itself is in English; its words are in `assets/ui.en.json`.

## Platforms

| Platform | Formats | Longest text | "See more" |
| --- | --- | --- | --- |
| Facebook | post, reel, story | ~63,206 | after ~200 |
| Instagram | post, reel, story | 2,200 | after ~125 |
| LinkedIn | post | 3,000 | after ~210 |
| Google Business Profile | post | ~1,500 | after ~250 |
| TikTok | post | 4,000 (2,200 with a video) | after ~100 |
| X | post | 280 | no fold shown |
| Threads | post | 500 | no fold shown |
| Bluesky | post | 300 | no fold shown |
| Mastodon | post | 500 | no fold shown |
| Pinterest | pin | 800 | no fold shown |
| YouTube | video, short, community | 5,000 | after ~100 |
| Reddit | post | ~40,000 | after ~150 |
| WhatsApp Channel | post | not published | no fold shown |
| Telegram | post | 4,096 (1,024 with a picture) | no fold shown |
| Snapchat | story | 250 | no fold shown |

`~` marks an approximate value: the platform does not publish it, so it comes from a secondary source or an estimate. Going over an approximate limit is a warning, not a failure. All values, each with its source and the date it was read, are in `assets/platforms.json`. What was left out, and why: [references/platforms.md](references/platforms.md).

## How the notes work

- **Text**: the same words as in a source, reworded (at least 75% alike, with the original quoted), or new. "New" means that the sentence is not in the files you gave. It does not say who wrote it.
- **Pictures**: the origin is what you enter: own, client, stock, website, drawn, AI or unknown. On top of that the script reads marks left by generators (IPTC source type, C2PA, prompt data in PNG files). If you name the original file, it also reports what was cropped, resized, brightened or added.

More: [references/source-notes.md](references/source-notes.md).

## What it cannot do

- The mock-ups are approximations. Platforms change their design, test variants, and fold text by screen width. Look at the real preview before an important post.
- Detection only finds files that carry a mark. Many apps remove it, so a picture without a mark can still be AI-made.
- Translations and free rewording count as new until you link them to their source by hand.
- The limits were read on 25 December 2026 and will age.
- It does not publish or schedule anything.
- It never shows likes, comments, followers or reviews, because they would be invented.

## The example

The example posts are for [Battlesteady](https://battlesteady.com), a fan-made toolkit for tabletop miniature players and my own hobby project. They are samples and were not published. The brief they are compared with is invented. Battlesteady is unofficial and not affiliated with Games Workshop. See [examples/battlesteady](examples/battlesteady/README.md).

## Tests

`python -m unittest discover -s tests` runs offline in a few seconds. CI covers Python 3.10 to 3.14 on Linux, and 3.10 and 3.13 on Windows. What the tool reads and writes is listed in [SECURITY.md](SECURITY.md), and changes are in [CHANGELOG.md](CHANGELOG.md).

## License

MIT, see [LICENSE](LICENSE). Author: Marton Rozsas.

Platform names are trademarks of their owners. They are used only to say which layout is imitated. No platform logos are included, and this project is not affiliated with or endorsed by any platform.
