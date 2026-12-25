# Import examples

Two plain inputs that become a `posts.json`. The shop is invented.

```bash
python scripts/post_proof.py import examples/import/calendar.csv --to examples/import/calendar.json
python scripts/post_proof.py import examples/import/texts --to examples/import/texts/posts.json
```

Then set `brand` in the new file and run `build` on it.
