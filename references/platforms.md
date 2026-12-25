# Platforms

All limits are in `assets/platforms.json`, and nowhere else. List them with `python scripts/post_proof.py platforms`, or with their sources: `platforms NAME`.

## Change or add a limit

A value looks like this:

```json
"text_max": {"value": 500, "source": "https://...", "checked": "2026-12-25", "approx": true, "note": "why it is approximate"}
```

- `source` is the page where you read it, and `checked` the day.
- `approx` marks a value the platform does not publish itself. Going over it is a warning, not a failure.
- If you cannot find a value, leave the key out. The report then says that no published limit was found. Do not guess.

Keys: `text_max`, `text_max_video`, `caption_max` (text with a picture), `title_max`, `comment_max`, `fold_chars` and `fold_lines` (also with `_text_only`), `hashtags_max`, `links_max`, `bytes_max`, `pictures_max`, `picture_ratio`, `ratio_min`, `ratio_max`, `picture_min_px`, `alt_max`, `video_seconds_max`.

`count` says how characters are counted: `utf16` (most platforms), `x` (links count 23, emoji and many scripts count 2), `threads` (emoji count by bytes), `graphemes` (Bluesky), `mastodon` (links count 23).

## Add a platform

Add an entry to `assets/platforms.json` with one of the existing layouts (`facebook`, `instagram`, `linkedin`, `google`, `phone`, `micro`, `pin`, `youtube`, `ytpost`, `reddit`, `chat`). A new layout is one function in `assets/page.js`. The tests build every entry.

## What was left out

| Left out | Why |
| --- | --- |
| LinkedIn document posts, polls, events, articles | they are built in the platform from a file or a form, not from text and pictures |
| Adverts on any platform | other limits and layouts, and each ad manager has its own preview |
| Snapchat Spotlight | shares the 9:16 layout; use `snapchat` |
| WhatsApp messages and status | private messages; only channels are public posts |
| Discord, Twitch | live communities; an announcement there is a chat message with formatting |
| Tumblr, Medium, Quora, newsletters | long, formatted texts, not a post with a fixed look |
| Nextdoor | little public documentation of limits |
| LINE, WeChat, Weibo, VK, KakaoTalk | regional; the limits could not be checked against sources well enough |

## Known approximations

- The fold is counted in characters, or in lines of an average width. Real apps fold by pixels, so expect it to be off by some words.
- Stories, reels and shorts show the interface in a generic place. Keep words out of the top and bottom fifth of the picture.
- Fonts are the ones of your system, not those of the platforms.
- For WhatsApp channels, Facebook reels and stories, and YouTube community posts no published text limit was found.
