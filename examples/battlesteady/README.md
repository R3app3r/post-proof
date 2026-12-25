# Example: Battlesteady

15 entries that become 25 posts and show every platform, every format and every label. [Battlesteady](https://battlesteady.com) is a fan-made toolkit for tabletop miniature players. It is unofficial and not affiliated with, or endorsed by, Games Workshop.

```bash
python scripts/post_proof.py build examples/battlesteady/posts.json --client
```

Exit code 1 is expected: `too-long` fails on purpose.

## What is real and what is made up

- The posts are samples and were not published. `cup` has the status "posted" with a placeholder address, to show the status.
- `sources/brief.md` and `drafts/first-draft.txt` are invented. `site/` holds two small pages with sentences from the public website.
- The pictures and the clip are simple drawings made by a script. No photos, no stock files, no AI-made images.
- `pictures/formats-page.jpg`, `pictures/formats-phone.jpg` and `originals/formats-page.jpg` are screenshots of the public website, and `brand/icon.png` is its icon.

## Demo labels

| Post | Shows |
| --- | --- |
| `paint-night` | the AI label. Both pictures are drawn by a script: one carries an IPTC marker that was added for the demo, the other is labelled by hand |
| `cup`, `too-long` | the labels "client file" and "stock". Both pictures are drawings too |
| `table-talk` | "origin unknown", because `posts.json` has no entry for the picture, and a post that needs an answer |
| `organisers` | the comparison with an original file |
| `too-long` | a post that breaks a limit and an own rule, has no alt text, and has a number that is not in the brief |
| `formate` | a second language, with sentences linked to the brief by hand |

The code is under the MIT license. The Battlesteady name, icon and screenshots are here as example content only.
