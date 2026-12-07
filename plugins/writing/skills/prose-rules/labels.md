# Labels and other short forms

Diagram labels, box headers, axis labels, legend entries, table cells, captions and image alt text. A label is not a sentence, so most prose rules do not apply: fragments, dropped articles and dropped Korean particles are correct here. What survives compression is casing, punctuation and the choice of noun.

<!-- slop-lint: off -->

## Shape

- **Sentence case.** Capitalise the first word and proper nouns only. Title Case in a diagram is the most visible generated texture.
- **One to four words, under about 30 characters.** If a label needs more, the box is doing two jobs.
- **Nodes are things: noun phrases.** `Managing requests` to `Request queue`; `Handling failures` to `Retry path`.
- **Arrows are actions: plain present verbs.** `writes`, `evicts`, `fetches`, not `writing`.
- Beware the over-correction: `Request management` is as vague as `Managing requests`. Name the actual thing.
- One register per figure: if numbered steps are imperatives, all of them are.
- **Draw the real number of parts.** Three boxes for a two-stage system is the rule of three in box form; the vaguest label marks the padding.

## Punctuation

| Instead of | Write |
|---|---|
| `Scheduler`, em dash, `GPU aware` | a second line, a colon, or two boxes |
| `Writes to disk.` | `Writes to disk` |
| `Build & Deploy` | `Build and deploy` |
| `Ingest/Transform` | pick one, or two boxes |
| `Retry, backoff…` | name the items |
| `🚀 Fast path` | `Fast path` |
| `Cache (this is where hot objects live)` | `Cache (LRU)`: parentheses for a qualifier, not an aside |

At most one colon per figure. An en dash survives only in numeric and date ranges.

## Vague head nouns

`Layer`, `Engine`, `Platform`, `Service`, `Manager`, `Handler`, `Framework`, `Solution`, `Ecosystem`, `Module`, `Component`, `System`, `Core`, `Hub`, `Stack` fit any box in any diagram. The word is right when the box really is one (a `Scheduler` box that schedules). Three shapes are wrong:

1. A suffix on a noun that already names itself: `Cache Layer` to `Cache`.
2. The word alone: a box labelled `Platform` names nothing.
3. Repeating the figure title: `Storage Layer`, `Storage Engine`, `Storage Manager` under a title about storage.

## Korean labels

- Drop particles: `데이터를 수집` to `데이터 수집`.
- No sentence endings in a box: `자동으로 회수합니다` to `자동 회수`.
- `~적` is filler at label length: `구조적 개선` to `구조 개선`.
- Keep compounds closed: `데이터베이스`, not `데이터 베이스`.
- One script per term per figure: not `Scheduler` in one box and `스케줄러` in the next.
- No 가운뎃점 in a label: use a line break, a comma or two boxes.

## Other short forms

- **Table cells**: fragments, sentence case, no bold, no final period. A cell that needs a full sentence belongs in the text.
- **Alt text**: what the image shows, not that it is an image. `Retry path with exponential backoff`, not `A diagram illustrating the architecture`.
- **Captions**: say what to look at in the figure, in one or two sentences of prose.

<!-- slop-lint: on -->
