# External benchmark (HotpotQA) and exact byte accounting (2026-12-21)

## HotpotQA dev (7,405 questions, distractor file)
The scope rule and the predictions were committed before the data was downloaded. The reasoner ran once, with no change
(its stored programs reproduce their earlier sealed scores exactly).

**Scope** (a question is in scope only if all three hold):
- It is a year comparison: born first/later, older/younger, died first/later, lived longer, film first, founded first.
- It has the form "... X or Y?".
- Both X and Y have a page in enwik9 (exact title, then case-insensitive, then one redirect hop).

| Step | Questions |
|---|---|
| All dev | 7,405 |
| Year-comparison pattern | 312 |
| "X or Y?" form | 227 |
| Both pages in enwik9 | **18** (352 of 454 names are not in the 2006 dump) |

| On the same 18 | Right / wrong / don't know | Precision | Coverage |
|---|---|---|---|
| Reasoner (map + page text) | 11 / 4 / 3 | 73.3% | 83.3% |
| Reasoner, gold aliases counted | 13 / 2 / 3 | 86.7% | 83.3% |
| RAG: BM25 over enwik9 prose + Qwen2.5-7B-Instruct 4-bit | 7 / 5 / 6 | 58.3% | 66.7% |
| RAG, gold aliases counted | 8 / 4 / 6 | 66.7% | 66.7% |

- **Aliases:** two "wrong" picks named the right person, but the gold uses a longer name ("William Turner Walton", "Béla Viktor János Bartók").
- **Real errors:** two years misread from prose (Williams College read as 1962, Nabokov's birth as 1977).
- **Sample size:** with N = 18 this is a weak result. Most of HotpotQA is outside what enwik9 (2006, about 1/4 of Wikipedia) contains.

RAG latency: median 1.27 s, p95 2.86 s per question on an Apple-silicon laptop.

Per-question rows are in `results/reasoner.json` and `results/rag.json`.

## 2WikiMultiHopQA dev (12,576 questions)
Same harness and rules, with one more filter fixed before download: dataset type "comparison" only.

| Step | Questions |
|---|---|
| Comparison type | 3,040 |
| Year-comparison pattern | 1,764 |
| "X or Y?" form | 1,590 |
| Both pages in enwik9 | **0** (only 62 of 3,180 names have an enwik9 page) |

Nothing was in scope, so nothing was answered. 2Wiki is built from obscure Wikidata entities that the 2006 dump lacks.
Our prediction (at least 200 in scope) missed. See the scope note in the top README.

## Byte accounting (`results/accounting.json`)

| Stack | Answers | Bytes |
|---|---|---|
| A. Reasoner + map, no net at query time | titles, links, relations, page lengths | **5.85 MB**: map 5,837,038 B on disk + programs 292 B + code ≤ 15.4 KB (xz) |
| B. Full stack, pages decoded by the net | everything above + prose (years, headers, HotpotQA) | **75.28 MB** + Qwen2.5-7B weights (15.23 GB bf16, not counted) |
| C. RAG baseline | same questions | 1,336 MB index + 4,296 MB 4-bit reader weights = 5.63 GB |
| D. No net (`../raw-loop`) | everything, block decode | 237.64 MB text + 5.84 MB map = 243.48 MB, written and decode-checked |

Honest notes:
- Stack B's 69.43 MB of pages is a measured code length, not yet one written file.
- Every prose answer so far, HotpotQA included, read page text from a byte-identical stand-in for the decoder, not from a live net decode.
- Correction: the map is 5.84 MB on disk. Earlier write-ups said ~7.3 MB.
