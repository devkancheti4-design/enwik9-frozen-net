# Self-compression loop and RAG comparison (2026-12-21)

The setup is not a Hutter Prize or LTCB entry, because the net's weights are not counted. enwik9 is held as 75.28 MB:

- 69.44 MB of pages, predicted by a frozen Qwen2.5-7B with exact rules.
- A 5.84 MB map of titles, page relations and page lengths (headers are inside the 69.44 MB, as exact rules).

(Corrected 2026-12-21: earlier versions said a 7.3 MB map and 76.7 MB in total.)

A small reasoner answers structural questions (titles, links, relations, page lengths) from the map without decoding pages. Questions about page prose need the page text.

## 1. The reasoner compresses its own map (self-compression loop)

Pages are coded in order, and page k may use only pages before it plus parts of the map already decoded. Each round, the
loop adds the one piece of evidence that saves the most bits, and it stops when the best saving is under 0.1%.
Sizes are exact adaptive code lengths (KT / Dirichlet-1/2, closed form). No arithmetic coder has been written yet; one would add bytes, not KB.

| Section | Baseline | Round 0 | Final | Rounds | Exactness check |
|---|---|---|---|---|---|
| Relations (2,088,197) | zstd-22 3.956 MB | 3.115 MB | **2.755 MB** | 9, converged | Sequential decoder, first 20,000 pages from prefix data only: 0 mismatches |
| Page lengths | zstd-22 0.476 MB | 0.382 MB | **0.348 MB** | 2, converged | – |
| Headers (242,413) | xz -9e 3.044 MB (exact rules 2.40 MB) | 1.807 MB | **1.711 MB** | 6, converged | All headers rebuild byte-exact (with XML escaping of titles) |

Effect on the whole file: **75.28 MB → 73.26 MB** (relations −1.20, page lengths −0.13, headers −0.69).
Round-by-round logs are in `results/selfloop_log.txt` and `results/headers_log.txt`.

## 2. Reasoner vs a standard RAG on 499 sealed questions

The questions cover five kinds the reasoner was never built for (album, book, law, video-game and music years), with the truth taken from held-out categories.
The RAG is BM25 (sqlite FTS5) over all enwik9 article prose, cleaned the same way, with Qwen2.5-7B-Instruct (4-bit) reading the top 4 passages.
These answers come from page prose, so the reasoner reads page text here: in this test from a byte-identical stand-in for the decoder, not from a live decode. See the scope note in the top README.

| | Right/wrong/don't know | Precision | Coverage | Data held |
|---|---|---|---|---|
| Reasoner | 393/39/67 | 91.0% | 86.6% | 75 MB |
| RAG | 365/31/103 | 92.2% | 79.4% | 1,336 MB |

Per-question RAG answers are in `results/rag_answers.jsonl`; per-kind reasoner results are in `results/reasoner_z.json`.

## Predictions (committed before each run) and outcomes

**Self-compression loop**
- **SL1 (relations land at 2.8-3.6 MB): MISS on the good side.** The result was 2.755 MB.
- **SL2 (rounds and savings): MISS.** I predicted at most 6 rounds with savings falling every round; it took 9 rounds, and one round saved more than the round before.
- **SL3 (decode exact): PASS.**

**Headers**
- **H1 (1.6-2.4 MB): PASS.**
- **H2 (at least 40% below xz): PASS** at 43.8%.
- **H3 (at most 8 rounds, exact rebuild): PASS.** The first check flagged 436 titles: the map stores them without XML escaping. With escaping applied, there were 0 mismatches.

**RAG comparison**
- **R1 (reasoner precision within 5 points): PASS** at 1.2 points.
- **R2 (RAG data at least 15x): PASS** at 17.6x.
- **R3 (RAG answers more questions): MISS.** The reasoner gets 28 more right.

The page-length loop was exploratory: no prediction was written first.

## How this relates to AIXI (my reading; corrections welcome)

AIXI predicts by weighing all programs by their length and acts to maximise reward.

The setup here has both halves, for one file:
- **Prediction:** the 75 MB model of enwik9.
- **A goal-directed action loop:** the reasoner edits its own coding to be smaller while staying exact (reward = bits saved), and it converges.

It is not AIXI:
- The weights are not counted, so it is not the shortest description.
- The search is greedy over a small pool of evidence, not over all programs.
- It covers a single environment, enwik9.

At most, it is a computable, AIXI-style step for enwik9.

## Reproducing

```bash
MAP=enwik9.map76 python3 selfloop.py           # relations loop
MAP=enwik9.map76 python3 selfloop_maps.py      # page-length loop
MAP=enwik9.map76 E9=enwik9 python3 selfloop_headers.py
```

The scripts need enwik9, numpy and scipy, plus Python 3.14 (for `compression.zstd`). The map file (5.8 MB) is available on request.
The reasoner's code is not public; its results are given per kind.
