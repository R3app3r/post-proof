# How the notes beside a post are made

## Text

Each sentence is compared with every sentence in `sources`.

| Label | When |
| --- | --- |
| Document, Website, Earlier draft: word for word | the same words in the same order; capitals and punctuation may differ |
| ... reworded | five words or more, at least 75% alike; the original is quoted. Or an entry in `text_sources` |
| New text | no match. It says that the sentence is not in the files you gave, not who wrote it |
| Not compared | no sources were given |

A word for word match wins over a reworded one; then documents win over the website, and the website over drafts.

`number not in the source` appears when a reworded sentence has a number its original does not have. This finds changed prices, dates and quantities. It does not find numbers written as words, or a wrong number inside a sentence that counts as new.

What it cannot see: translations and free rewording count as new until you add them to `text_sources`; sentences under three words are never matched; hashtags are left out.

## Pictures

The origin is what `pictures` in the data file says. Nothing is guessed: no entry means "Origin unknown". On top of that the script reads the file:

- **Marks of image generators**: IPTC `DigitalSourceType` (trainedAlgorithmicMedia and the composite kinds), C2PA content credentials that say the same, and the text blocks some generators write into PNG files, such as Stable Diffusion parameters or ComfyUI workflows. With such a mark the label is "AI picture" or "AI-edited", also when the data file says something else, and a warning tells you about the contradiction.
- **Content credentials without a statement about AI**: labelled as such, to open in a viewer. The signature is not verified here.
- **Camera and date**, and a warning when the file contains a place (GPS).
- **Changes**, when `original` is given: the script lines the two pictures up and reports crop, size, brightness, colours, contrast, and added parts such as a logo or text. These are estimates on a small copy. Add what you know to `changes`.

A missing mark proves nothing. Screenshots, messengers, most editors and most social networks remove metadata. If you know that a picture is AI-made, set `"origin": "ai"`; the note then says that it was labelled by hand.

## Outdated notes

`build` makes the notes again every time. With `--keep-notes` it reuses the last ones, which is faster with many large sources, and marks every post whose text or pictures changed since. `verify` reports the same.
