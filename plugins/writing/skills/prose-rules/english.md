# English long tail

Word-level tells for English prose. The structural patterns in `SKILL.md` matter more than anything here; use these tables when reviewing, not as a list to write around. Tell lists date quickly, because each model generation is tuned against the last list, so treat a word as a prompt to look, not as proof.

Entries marked **[measured]** have a published frequency ratio against a human control corpus. The rest are convention.

<!-- slop-lint: off -->

## Vocabulary

Two or more of these in one paragraph usually means the paragraph has no specific content yet. Rewrite it from the facts.

| Instead of | Write |
|---|---|
| leverage, utilize, harness | use |
| streamline, optimize, supercharge | name the change: cut N steps, made it N times faster |
| delve into | look at, read |
| showcase, highlight, underscore, emphasize | show, or state the fact |
| empower, enable, facilitate, foster | let, or say who does what |
| unlock, unleash, transform, revolutionize | name the concrete effect |
| enhance, elevate, amplify, bolster | improve by N%, or the specific verb |
| ensure, guarantee | name the mechanism that makes it hold |
| robust, resilient | name the failure it survives |
| seamless, effortless, frictionless | no extra step, no config |
| comprehensive, holistic, multifaceted, nuanced | say what is covered |
| pivotal, crucial, vital, key, essential | delete, or give the number that makes it matter |
| cutting-edge, state-of-the-art, next-generation, groundbreaking, innovative, transformative | the version and date |
| landscape, realm, ecosystem, journey, tapestry, testament, synergy, paradigm, cornerstone | the actual thing |
| a plethora of, a myriad of, a diverse array of | the count |
| boasts, features, offers | has |

**[measured]** Kobak et al. (Science Advances, 2025; 15.1M PubMed abstracts, 2024 against a 2021 to 2022 baseline) found the largest excess for "delves" (about 28 times), "underscores" (about 14 times) and "showcasing" (about 11 times).

## Openers, closers and connectives

| Instead of | Write |
|---|---|
| Furthermore, Moreover, Additionally | And, Also, or nothing |
| It's worth noting that, It's important to note | state the note |
| In conclusion, To sum up | state the conclusion, or end earlier |
| In today's fast-paced world | delete |
| Let's dive in, Without further ado | delete |
| Great question, Certainly, You're absolutely right | delete |
| I hope this helps, Let me know if you have questions | delete |
| As of my last update | check the fact and give its date |

## Sentence shapes

| Instead of | Write |
|---|---|
| We're not just building a product, we're creating an experience | We built a product that cuts setup from 40 minutes to 3 |
| X rather than Y, as an antithesis | what X does |
| The result? More people switched. | Switching rose 15% last quarter. |
| Whether you're a beginner or an expert, this guide has something for you | name who it is for |
| It serves as, stands as, represents, functions as | is |
| Experts argue, studies show, industry reports suggest | the paper, company or person |
| ...highlighting its importance, ...ensuring scalability, ...reflecting broader trends | delete the tail; if it could end any sentence, it is filler |
| marks a pivotal moment for adoption | adoption reached 40% in the third quarter |
| Despite these challenges, the future remains bright | state the limitation and stop |

**[measured]** Use of "is" and "are" in academic writing dropped by over 10% in 2023, replaced by "serves as" and similar. Prefer `is` and `has`.

<!-- slop-lint: on -->

## Allowed

Over-editing removes these, and they read as human:

- plain constructions such as "there is a" and "it has a";
- plain verbs such as wrote, moved, used and ran;
- superlatives that are true ("was the first");
- real hedges on real uncertainty ("we did not test this");
- long sentences, when the content has that many parts.

## Sources

The taxonomy follows Wikipedia's essay "Signs of AI writing", which treats every item as probabilistic. The measured figures are from Kobak et al., Science Advances 2025 (arXiv:2406.07016). Em dash use in medRxiv preprints rose from 4.23% before 2023 to 20.30% in 2025 across 69,632 papers (arXiv:2606.29540). Some vendors now suppress dashes in tuning, so a missing dash proves nothing.
