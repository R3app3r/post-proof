# post-proof

Shows your planned social posts the way they will look, before you publish them.

- **See each post on 15 platforms:** Facebook, Instagram, LinkedIn, TikTok, X and more, with the place where "see more" is likely to cut the text.
- **Catch mistakes in time:** too long, a missing picture description, or a number that differs from your source document.
- **Get a clear yes from a client:** one page with only the posts. Your own notes are not in it, not even hidden.

![The example page: a Facebook post as it will look, and beside it the checks and the origin of every sentence](docs/page.jpg)

## Try it

You need Python 3.10 or newer.

```bash
git clone https://github.com/R3app3r/post-proof
cd post-proof
pip install -r requirements.txt
python scripts/post_proof.py build examples/battlesteady/posts.json --client
```

Open `examples/battlesteady/proof/index.html`. The command reports two failures, because one example post is wrong on purpose.

Your own posts:

```bash
python scripts/post_proof.py init my-posts --platforms facebook,instagram,linkedin
python scripts/post_proof.py build my-posts/posts.json
```

As a Claude skill, clone it to `~/.claude/skills/post-proof`, install the same requirements and ask: "Show me how these posts will look." It is also a plugin: `/plugin marketplace add R3app3r/post-proof`, then `/plugin install post-proof@post-proof`.

## What you get

- **A page with every post as a mock-up.** It works offline.
- **A page for the client** with `--client`. Add `--single-file` and it is one file you can send.

  ![The client page with a LinkedIn and an Instagram post](docs/client.jpg)
- **Notes on every sentence and picture:** from your documents, from the website, from an earlier draft, or new. Here the source says 3 rounds and the post says 4:

  ![A post for X that fails: too long, a word to avoid, and a number that is not in the source](docs/checks.jpg)
- **A label on AI-made pictures**, when the file carries the mark of a generator or you say so.
- **A folder per post, ready to paste:** text, first comment, link, picture descriptions and the pictures in order.

## The posts file

You write a post once and list the platforms. Change it for one platform only where you need to:

```json
{
  "brand": {"name": "Example Bikes", "handle": "examplebikes"},
  "posts": [{
    "id": "one-day-repair",
    "platforms": ["facebook", "instagram", "x"],
    "date": "2027-01-11",
    "text": ["We repair bicycles in one day.", "What does yours need?"],
    "pictures": [{"file": "pictures/shop-1.jpg", "alt": "A bicycle on a stand"}],
    "overrides": {"x": {"text": "We repair bicycles in one day."}}
  }]
}
```

All keys: [references/data-format.md](references/data-format.md).

## Commands

| Command | What it does |
| --- | --- |
| `init FOLDER` | makes a small project to start from |
| `import FILE` | reads posts from a CSV table or a folder of texts |
| `check posts.json` | lists the problems, writes nothing |
| `sources posts.json` | says where sentences and pictures come from, writes nothing |
| `build posts.json` | makes the pages and the folders |
| `verify posts.json` | checks that the result is complete and up to date |
| `links posts.json` | reads link previews; the only command that goes online |
| `platforms [NAME]` | shows every limit, with its source |

Exit codes: 0 fine, 1 a check failed, 2 wrong input.

## Platforms

Facebook, Instagram, LinkedIn, Google Business Profile, TikTok, X, Threads, Bluesky, Mastodon, Pinterest, YouTube, Reddit, WhatsApp Channel, Telegram and Snapchat, with reels, stories and shorts where they exist. The limits and how to add one: [references/platforms.md](references/platforms.md).

## Good to know

- The mock-ups are close, not exact. Check the real preview before an important post.
- The limits were read on 25 December 2026. Some are estimates, because the platform does not publish them; going over those is only a warning.
- An AI-made picture without a mark is not recognised. More on the notes: [references/source-notes.md](references/source-notes.md).
- It does not publish or schedule posts, and it never shows invented likes or comments.

## Working over SSH

Use `check posts.json --json` to read the problems without a screen. To see the page, build it as one file and copy it to your own computer:

```bash
python scripts/post_proof.py build my-posts/posts.json --single-file
scp me@server:post-proof/my-posts/proof/index.html .   # run this on your own computer
```

The example posts are for [Battlesteady](https://battlesteady.com), my own hobby project. They were not published, and the brief is invented. It is unofficial and not affiliated with Games Workshop.

What the tool reads and writes: [SECURITY.md](SECURITY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

MIT, see [LICENSE](LICENSE). Author: Marton Rozsas.

Platform names are trademarks of their owners. This project is not affiliated with or endorsed by any of them.
