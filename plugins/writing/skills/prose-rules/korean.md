# Korean long tail

Korean-specific rules for prose, lists and labels. The structural patterns in `SKILL.md` come first; this file covers what is particular to Korean. Entries marked **[measured]** have a published human against AI ratio behind them. The rest are convention, and no hard rule rests on them.

<!-- slop-lint: off -->

## Register

- **Lists and slides: 개조식.** One idea per item, ending in a noun or a short verb stem: `p99 90ms로 개선`, `원인 확인 중`. A noun ending has no 종결어미 to repeat.
- **Prose: connected sentences.** Join clauses that belong together with connective endings (`~이고`, `~인데`, `~해서`). **[measured]** The tell is the absence of long sentences, not the presence of short ones: sentences of 100 or more characters appear 8.1 times per 1,000 in AI text and 91.3 in human text. All-short prose reads generated too.
- Do not raise formality while editing (`-했-` to `-하였-`). Generated tone is a matter of grammar and rhetoric, not formality.

## Endings follow what is described

The same ending on every sentence is the most visible Korean tell. Choose the ending from the kind of fact.

| What the sentence describes | Ending | Example |
|---|---|---|
| a structure or arrangement | ~하는 구조다, ~로 되어 있다 | 요청은 큐를 거쳐 워커로 가는 구조다 |
| a measurement or past result | ~였다, ~로 나타났다 | 평균 응답 시간은 120ms였다 |
| an option a person has | ~할 수 있다 | 운영자는 큐를 수동으로 비울 수 있다 |
| what a system does by itself | ~한다 | 워커는 실패한 작업을 세 번까지 다시 시도한다 |
| a tendency or cause | ~진다, ~기 쉽다 | 큐가 길어지면 지연도 커진다 |
| something the reader can check | ~를 확인할 수 있다 | 로그에서 재시도 횟수를 확인할 수 있다 |

Four sentences in a row with the same ending need a rewrite. **[measured]** `~할 수 있다` on every claim is a hedge habit: use it for a real option, not for a fact.

## Commas after connective endings

**[measured]** The strongest single surface signal in Korean (KatFish: human 4.10%, AI 19.83% of sentences). No comma right after `-고`, `-며`, `-지만`, `-면서`, `-아서/어서`, `-는데`, `-다가`, `-거나`: the ending already marks the pause.

- Instead of: `요청이 늘어나고, 응답이 느려진다`
- Write: `요청이 늘어나고 응답이 느려진다`

**[measured]** Keep commas in fewer than half of the sentences (human 26%, AI 61%).

## Staged contrast

**[measured]** `A가 아니라 B` appears 5.8 times per 1,000 sentences in AI text and 0.6 in human text (9.2 times), the strongest signal measured. Also `단순히 ~이 아닙니다`, `A인가, B인가`. State B directly, unless the reader really holds A.

- Instead of: `이 기능은 단순한 캐시가 아니라 일관성 계층입니다.`
- Write: `이 캐시는 키마다 쓰기 순서를 지켜서 읽는 쪽이 옛 값을 다시 보지 않는다.`

## Translationese (번역투)

| Instead of | Write |
|---|---|
| X에 대해 논의한다 | X를 논의한다 |
| X에 있어서 | X에서, X를 볼 때 |
| X를 기반으로 한 | X로 만든, X 위에 세운 |
| X함으로써 | X하면, X해서 |
| 경쟁력을 가지고 있다 | 경쟁력이 있다, 경쟁력이 강하다 |
| 판단되어진다 | 판단된다, 판단한다 |
| 관리자에 의해 승인된다 | 관리자가 승인한다 |
| 합의가 이루어졌다 | 합의했다 |
| 서울에 위치한다 | 서울에 있다 |
| 저의 경우에는 | 저는 |
| 많은 사용자들이 | 많은 사용자가 |
| 이러한 노력에도 불구하고 | 이러한 노력에도 |
| 장애로부터의 복구 | 장애에서 복구하기 |
| 읽고 있다 (for a habit or a fact) | 읽는다 |

Two items that are not tells, by measurement: `~를 통해` (natively written Korean uses it about twice as often as translated Korean; only three or more in a paragraph is a style problem) and `것이다` (AI 20.4 against human 43.0 per 1,000).

English pronouns carried over (`그는`, `그것은` in every sentence) are a tell only in translated text; native writers use `그는` more than models do.

## Words: match the reader's field

Use the word the readers' own field uses, in either direction.

- Plain speech where the field has a term: `서버가 숨이 차다` for `CPU 사용률이 95%다`; `디스크가 막혔다` for `디스크 I/O 대기가 길다`.
- Rare native words where the field uses the standard term: `되돌리기` where the team says `롤백`; `나눠 담기` where it says `샤딩`.
- Keep English terms in English when the field does (`Scheduler`, `Inference`, `Control plane`), and hold one spelling per term for the whole document. Standard Korean IT words stay Korean (서버, 클러스터, 컨테이너, 배포). Acronyms stay as they are.
- Transliterated concept phrases read as raw translation: `멘탈 모델` to `머릿속 그림`, `유즈 케이스` to `사용 사례`.
- Gloss an English term in parentheses once, at first use, not every time.

## Idioms and metaphors carried over

Literal English idioms and motion verbs for things that do not move. Write the relation they stand for.

| Instead of | Write |
|---|---|
| 낮게 달린 과일부터 딴다 | 쉽게 고칠 수 있는 항목부터 고친다 |
| 모두가 같은 페이지에 있다 | 모두 같은 내용을 알고 있다 |
| 이 안건을 테이블 위에 올린다 | 이 안건을 논의한다 |
| 바늘을 움직인다 | 지표가 N에서 M으로 바뀐다 |
| 지연 시간이 폭발한다 | 지연 시간이 N ms에서 M ms로 늘어난다 |
| 트래픽이 절벽에서 떨어진다 (for a chart) | 몇 시에 얼마에서 얼마로 줄었는지 |

## Signature endings and pivots

- Wrap-up pivots: `결론적으로`, `요약하면`, `종합하면`, `정리하자면`. Delete and state the conclusion.
- Meaning restated: `~다는 뜻이다`, `~라는 점에 있다`. Assert the point instead.
- Closing formulas: `~할 때입니다`, `~로 나아가야 합니다`, `X에서 Y로`, `X를 넘어 Y로`. End on the last fact.
- Inflation: `매우 중요하다`, `시사하는 바가 크다`, `주목할 만하다`, `간과할 수 없다`, `지평을 연다`.
- Abstract subjects acting: `기술이 묻는다`, `시대가 요구한다`. Name who acts.
- Meta openers: `핵심은 ~에 있습니다`, `~에 대해 알아보겠습니다`, `크게 세 가지로 나눌 수 있습니다`. Say the content.

## Hedges

Assert what you checked. Hedge only where the uncertainty is real, and then say what is uncertain.

- Speculative endings on checked facts: `~할 것으로 보인다`, `~인 것으로 판단된다`, `~인 듯하다`.
- Stacked hedges: `~할 가능성이 있을 수 있다`. Keep one.
- Balance words used by reflex: `양쪽 모두`, `장점도 있지만`, `신중하게`, and `다만` after every claim.

## Nominalisation

- `~적 N` chains (`전략적 함의`, `구조적 변화`, `기술적 토대`): three or more in a document, rewrite with the noun or a verb. `근본적 관점에서 구조적 변화가 필연적이다` to `구조가 근본부터 바뀐다`.
- Noun stacks without particles: `AI 기술 발전 속도 가속화` to `AI 기술이 빠르게 발전한다`.
- Paired synonyms: `중요하고 핵심적인`, `새롭고 혁신적인`. Keep one or neither.

## Connectives

- Paragraph glue: `이를 통해`, `이를 바탕으로`, `이와 같이`, `이에 따라`. Restructure so the relation sits in the sentence.
- Quotas, not bans: `또한`, `더불어`, `나아가`, `한편`, `특히`, `즉` at most twice each in a document.
- `첫째, 둘째, 셋째` is natural Korean rhetoric. Dissolve it only when four or more land in one paragraph.

## Clichés

No Korean authority lists these as AI tells; they are corporate and application-essay clichés, and models reach for them.

- Hype: `혁신적인`, `획기적인`, `선도적인`, `차별화된`, `탁월한`, `원활한`, `압도적`, `폭발적`, `기하급수적`.
- Openers: `급변하는 현대 사회에서`, `AI 기술은 ~에서 매우 중요한 역할을 한다`.
- Chat residue: `좋은 질문이네요`, `도움이 되셨길 바랍니다`.

## Punctuation

- No 줄표 (em dash) in place of a comma, parentheses or a new sentence.
- 가운뎃점 (`·`) groups enumerated or paired items in prose (`수집·정제·학습`, `상·중·하`). Do not use it as a general separator in headings or labels, and keep it to one or two per document.
- 큰따옴표 for direct quotation and titles, 작은따옴표 for emphasis and concepts, straight in both cases.

<!-- slop-lint: on -->

## Leave alone when editing

Proper nouns, product and model names, numbers, dates, units, quotations, math and standard acronyms.

## Sources

Taxonomy, thresholds and the two rejected rules: epoko77-ai/im-not-ai (MIT). KatFish baselines: Park et al., ACL 2025. Translationese pairs: Hanbit+ "흔한 번역투 TOP 12" and 우리말 지킴이; `~를 통해` counts: 최희경 (2016). The National Institute of Korean Language publishes no official list of translationese and no list of AI tells, so most Korean pattern claims rest on typology. Only **[measured]** items have a human control corpus behind them.
