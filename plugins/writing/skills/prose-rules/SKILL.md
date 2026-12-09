---
name: prose-rules
description: House writing rules for prose, lists and labels in English and Korean, built to keep out the habits of generated text. Use when writing or reviewing documents, articles, slides, READMEs or messages, or when briefing another model that will write them. SKILL.md stands alone for a writer; the English, Korean and label files are optional depth for reviewers.
---

# Prose rules

These rules are for anyone writing text that people will read, whether a person, an agent or a writer model that was given content to express. The file stands alone: a writer can be handed this file and nothing else. Reviewers who want more depth can read `english.md`, `korean.md` and `labels.md` next to it. The `slop-check` skill runs the linter and a fresh-eyes review against these rules.

Generated text reads as generated mostly because of its structure, not its words. A writer who does not know what the text is for fills the gap with form: announcements, lists of three, framing devices and contrasts. Each pattern below is a symptom of that gap, so start with the content and treat the patterns as a check afterwards.

## 1. Know the content before writing

Answer these before the first sentence. If one has no answer, ask for it or say what is missing, and do not paper over the gap with fluent form.

- What fact or claim does this text state? Name the one main claim.
- Who reads it, what do they already know, and what must they learn from it?
- What does the reader care about, and what changes for them? Tell each benefit or consequence from the reader's side. A gain that lands on someone else, such as the team that installs or runs the thing, is not the reader's gain unless it reaches them.
- What is the shape of the genre? A technical document opens with the point or result and then gives evidence. An essay or blog post may move from shared context to the point. A reference page is ordered by how readers look things up.
- What is in scope? Leave out what the reader does not need, without announcing that it is left out. That holds for the subject's own internals too. A requirement the builders work to (`debug mode must be off for a release`) concerns the reader only when it changes what they do or get, and then say that change. A non-goal or exclusion goes in only when the reader would otherwise assume it is covered.

Then draft from an outline: the conclusion first, then the claims with their evidence, then the links between them.

## 2. Honesty

- Write only what a source states or what you verified. A summary of a talk covers what the talk said, not what a textbook would add.
- Invent no numbers, dates, benchmarks, quotations, links or citations. Name the source of every figure.
- Name the authority or drop the claim. `Experts agree` and `studies show` with no study are not sources.
- Mark real uncertainty plainly and say what is uncertain. State checked facts without hedges.
- Keep honest negatives: tradeoffs, limits and things that did not work. Uniform positivity reads as generated.
- Claim only what the evidence supports, at the strength it supports.

## 3. Register by surface

| Surface | Form |
|---|---|
| Prose (docs, articles, READMEs, messages) | full declarative sentences, one paragraph per line in the source file |
| List item on a slide or in a summary | a fragment with one idea; Korean lists may end in a noun (개조식) |
| Label, box, axis, table cell, alt text | a noun phrase of one to four words in sentence case, no final period (see `labels.md`) |

Verbless fragments are right in lists and labels and wrong in prose. Do not apply prose rules to a label or label rules to prose.

## 4. Structural patterns

Each pattern has a one-line test. A pattern is a defect when the test fails, not when the form appears: three items are fine when there are three, and a contrast is fine when it corrects a belief the reader really holds.

**Empty opener.** A sentence that announces what comes next instead of saying it (`The key point is...`, `Let's look at...`, `핵심은 ~에 있습니다`). Test: delete it; if no fact is lost, it was empty.

- Before: `There are three things to know about the cache. First, it is fast.`
- After: `The cache answers 95% of reads in under 2 ms.`

**Reflexive three.** Lists, adjectives or clauses grouped in threes by habit. Test: why exactly three? Count the real items and write that many.

- Before: `The change improves speed, reliability and scalability.`
- After: `The change cuts p99 latency from 800 ms to 120 ms.` (It did nothing measurable for the other two.)

The same goes for bullets, cards and table rows. Three limits, three benefits or three risks made up to fill a slot read as padding to anyone who knows the subject. When the content you were given has two real items, write two, and say so when a brief asks for more than the facts support.

**Counted framing.** A frame of layers, axes, pillars or stages that the content does not need. Test: would the reader miss the count? Name the things instead of counting them.

- Before: `We evaluate the design along three axes.`
- After: `We measured cost per request, recovery time and lines changed.`

**Staged contrast.** `Not X but Y`, `not just X, it's Y`, `X rather than Y`, `A가 아니라 B`. Test: did the reader believe X before this sentence? If not, state Y alone.

- Before: `This is not just a cache, it is a consistency layer.`
- After: `The cache also orders writes per key, so readers never see an older value after a newer one.`

**Drifting point of view.** Each sentence of a paragraph has a different subject (the dashboard, then the operator, then the alert, then the fix). Test: list each sentence's subject; if they change without reason, rebuild the paragraph around one actor.

- Before: `The dashboard shows queue depth. Alerts go to the channel. A restart clears it.`
- After: `The operator watches queue depth on the dashboard, gets an alert in the channel when it passes 10,000, and restarts the worker.`

**Abstraction as actor.** A tool, rule or idea performs a person's act (`the policy decides`, `the benchmark argues`, `the answer starts with`). Test: can this subject really do this verb? If not, name the actor, or say what happened.

- Before: `The retention policy deletes your data after 30 days.`
- After: `Under the retention policy, the nightly job deletes data older than 30 days.`

**Unrequested proof.** Evidence attached to a claim nobody doubted, often bringing in new names. Test: would the reader doubt the claim, and does the proof add an object the text never needed? Cut it if no and yes.

- Before: `The parser is reliable: it also runs in two other teams' pipelines and passed an external fuzzing run last year.`
- After: `The parser is reliable.` (Or give the failure rate, if reliability is in question.)

**Repeated point.** The same point made again in a later section, slide or figure, most often a selling point or something the design avoids. Each mention looks fine alone; together they tell the reader the writer has little else to say. Test: delete the later mention; if the reader loses nothing, it was padding. Make the point once, where it matters most, and let later parts build on it.

- Before: `Overview: The service keeps no local state.` and later `Scaling: With no local state, the service scales out.` and `Recovery: No local state to restore.`
- After: `Overview: The service keeps no local state, so a new replica serves traffic as soon as it starts and a failed one needs no recovery.`

**Prose shaped like a picture.** Text that describes the shape of a chart or borrows a metaphor from it (`peaks`, `valleys`, `slides into`). Test: does the sentence make sense to someone who has not seen the figure? Give the numbers.

- Before: `After the morning peak, traffic slides into a long valley.`
- After: `Traffic reaches 3,000 requests per minute at 09:00 and falls below 500 by 13:00.`

**Leaked instructions.** Remarks that only make sense to someone who read the writer's brief: scope notes, sources not consulted, rules the writer was given. Test: would the reader know about this constraint without the brief? If not, delete the remark.

- Before: `Pricing is outside the scope of this document, and external sources were not compared in this pass.`
- After: (nothing; leave pricing out)

**Over-compression.** Bridging steps cut out, terms used before they are defined, numbers given before the reader knows what they compare. Test: could a reader who arrives at this section follow its first sentence? Open with where the reader is and what this part shows, define each term at first use, and keep repetition that helps a reader (a summary table, a restated definition). A command, flag or code name is a term too: say what it does where the reader first meets it. When the reader will not type it, describe the act in words and leave the command out (`the client checks the server's identity before sending data`, not a bare `tool verify`).

**Wrong vocabulary level.** Plain words where the field has an exact term (`the GPU is resting` for `idle`), formal words where the field uses plain ones, or an idiom carried over from another language. Test: is this the word the readers' own field uses? Making text easy is done with order and sentence structure, not by swapping terms.

**Wrong strength.** Modifiers or endings stronger or weaker than the fact (`endlessly`, `exponentially`, a hedge on a checked fact). Test: does the evidence support exactly this strength? Give the bound or the condition instead of a metaphor.

**Uniform rhythm.** Sentences of the same length, or the same ending, run after run. Test: read it aloud. Let length follow content, and let endings follow what is described (a measurement, a structure, an option, a system's behaviour).

**Question or chatty heading.** `Why does the queue stall?`, `What the logs show`. Test: does the heading name the content? Write `Causes of queue stalls`, `Log analysis`, or a heading that states the finding.

**Summary or rallying close.** A last paragraph that restates the text, or calls the reader to act (`In conclusion`, `Now is the time`). Test: does the last paragraph add something? End on the last substantive point.

**Glue connectives.** Sentences opened by `Moreover`, `Additionally`, `또한`, `이를 통해` to sound connected. Test: delete the connective; if the relation is still clear, leave it deleted. If it is not clear, write the actual relation (because, so, until, unless).

## 5. Revising

Fix the content, not the pattern. Chasing one pattern with a new instruction tends to produce the next one: joined sentences become a uniform two-clause rhythm, split sentences lose their causes, and so on. When a paragraph has two or more hits, rewrite it from its facts and its reader instead of patching it.

Revise in this order: is there one clear main claim; does each sentence serve it; does each pair of adjacent sentences connect with the right relation; then read the whole text once more. Stop when a round finds nothing new.

## 6. Always

- No em dash, en dash or ASCII `--` as punctuation, in any language. Use a period, comma, colon or parentheses. An en dash may join a numeric range; `--` may appear in code and command flags; a dash inside someone else's quoted text stays.
- Straight quotes. No emoji or decorative symbols (arrows, check marks, bullets as characters). Write `->` in plain text when an arrow is needed.
- Headings and labels in sentence case: capitalise the first word and proper nouns only. A house style may set Title Case for a few named places, such as a deck's cover and section dividers; follow it there and nowhere else.
- One term per concept. Do not cycle synonyms for variety.
- No bold label followed by a colon as a list item shape (`**Speed**: fast`). Lead with the content. Bold at most two spans in a block.
- One paragraph per line in Markdown and text files: never hard wrap prose.
- No assistant voice in the output: no greeting, no offer of more help, no `as an AI`, no knowledge cutoff remark.
- No vague attribution, no hype vocabulary (`seamless`, `robust`, `leverage`, `혁신적`, `획기적`). Name what the thing does and give the number.

## 7. Korean in brief

`korean.md` has the full list. The ones that matter most:

- No comma right after a connective ending: write `늘어나고 느려진다`, not `늘어나고, 느려진다`. This is the strongest measured surface signal in Korean generated text.
- Avoid translationese: `X를 논의한다` over `X에 대해 논의한다`, `X에서` over `X에 있어서`, an active subject over `~에 의해`, `~됐다` over `~되어졌다`.
- Vary endings by what is described: a structure (`~하는 구조다`), a measurement (`~였다`, `~로 나타났다`), a person's option (`~할 수 있다`), a system's behaviour (`~한다`). The same ending four times in a row reads generated.
- Keep English technical terms in English when the field does, and hold one spelling per term.
- Delete wrap-up pivots (`결론적으로`, `요약하면`) and state the conclusion.

## 8. English in brief

`english.md` has the vocabulary tables. Prefer `use` to `leverage` or `utilize`, `is` and `has` to `serves as` and `boasts`, and a named fact to `crucial`, `pivotal` or `comprehensive`. Drop participial tails that could end any sentence (`, highlighting its importance`). Plain constructions, plain verbs, true superlatives and real hedges are fine; over-editing them out is its own tell.
