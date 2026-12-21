# enwik9 with a frozen language model: results

Results only. No code in this repository.

**Setup.** An untuned, frozen Qwen2.5-7B predicts each Wikipedia page of enwik9. Exact rules rebuild page structure
(headers, link targets, template names). Every page is coded on its own, so any single page can be opened without
decoding the rest. **The model's weights are not counted.** This is not a Hutter Prize or LTCB entry.

## Our numbers (all 1,000,000,000 bytes, 243,427 pages)

| Part | Size |
|---|---|
| Pages, coded | 69.44 MB (0.5555 bits per byte, 6.94%) |
| Maps (titles 1.40, link lists 3.96, page lengths 0.48; file on disk) | 5.84 MB |
| **Total, weights not counted** | **75.28 MB (7.53%)** |
| Memory-corrected (the model does ~3% better on text it likely saw) | ~7.2% for pages |
| Same model, no structure rules, same setup | ~7.5% |

Forecast for other model sizes (fitted scaling law, pages only): 0.5B 97.5 MB, 1.5B 81.8, 3B 75.8, 7B 69.4 (measured), 14B 61.8.

## Leaderboard A: frozen pretrained models, weights not counted

| Who | Model | Setup | enwik9 |
|---|---|---|---|
| **This work** | Qwen2.5-7B + exact rules | whole pages, per-page access | **6.94%** pages, 7.53% with maps |
| Test-Time Steering (EMNLP 2025) | Llama3-8B | chunked | 8.04% |
| DeepMind, *Language Modeling Is Compression* | Chinchilla 70B | 2,048-byte chunks | 8.3% |
| *Revisiting Data Compression with LMs* (2026) | Llama-3.2-1B | 2,048 tokens | 8.5% |
| DeepMind | Llama 2 7B | 2,048-byte chunks | 8.9% |
| SOTA2 leaderboard | "Llama3 8B" (source unclear) | | 9.0% |
| SOTA2 leaderboard | RWKV 7B | | 9.7% |
| DeepMind | Chinchilla 7B / 1B | 2,048-byte chunks | 10.2% / 11.3% |
| Revisiting | Qwen2-0.5B / SmolLM-360M | 2,048 tokens | 10.4% / 10.0% |
| ts_zip (Bellard) | RWKV 169M | | ~13.5% |

Part of the gap is setup (whole pages, longer context, newer model), not only the rules.

## Leaderboard B: everything counted (Large Text Compression Benchmark / Hutter Prize)

| Who | Kind | enwik9 total |
|---|---|---|
| eternal-sunshine 1.0 | context mixing | 87,959,096 B (unverified) |
| cmix-neif-brainfreeze | context mixing | archive 88,866,386 B; S = 92,377,889 B |
| ex-girlfriend 2.0 | context mixing | 88,983,124 B |
| cmix-neif-2.0 | context mixing | S = 93,388,956 B |
| Last awarded Hutter Prize record (fx2-cmix-transformer) | | 100,424,672 B |
| tufazip v2 | transformer, trained online | 105,388,353 B |
| nncp v3.2 | transformer, trained online | 107,261,318 B |
| cmix v21 | context mixing + LSTM | 108,244,767 B |
| This work, if the 7B weights (~15 GB) were counted | | not competitive |

## Scope of the question-answering claim
- **Claimed:** questions about the structure of enwik9 answered from the 5.85 MB map without the net: titles, links between
  pages, relations derived from links, page lengths. These were checked against enwik9 for every page.
- **Not claimed:** general question answering. Questions whose answer sits in page prose (years, places) need the page text,
  so the full stack (75.28 MB + net weights). They were tested on our own 499 sealed questions, on HotpotQA dev (18 of 7,405
  questions in scope) and on 2WikiMultiHopQA dev (0 of 12,576 in scope: only 62 of 3,180 names have an enwik9 page).
  enwik9 (first 1 GB of a 2006 dump) covers too few of the entities in public QA sets to test prose QA at scale.

## External benchmark and byte accounting
HotpotQA dev: 18 of 7,405 questions in scope; reasoner 73.3% precision (86.7% with gold aliases) vs RAG 58.3%. 2WikiMultiHopQA dev: 0 in scope. Exact bytes per stack. See `external-benchmark/`.

## Raw-text loop (no net)
The same loop run on the raw 1 GB text with a small context-mixing coder: 237.64 MB, decode-checked on all 946 blocks. See `raw-loop/`.

## Random access
We found no other entry that decodes one page without decoding the rest.

## Caveats
- Weights not counted; Qwen was very likely trained on Wikipedia (measured effect ~3% at 7B, ~6% at 14B).
- Correction (2026-12-21): the maps were re-measured from the file on disk, 5,837,038 bytes. Earlier versions of this README and our posts said ~7.3 MB, which was wrong.
- The 69.44 MB of pages is a measured code length; the stream has not been written to one file.
- Round trips verified byte-exact on sampled pages, not on the full file.

Sources: arxiv.org/abs/2309.10668 (DeepMind); arxiv.org/abs/2601.02875 (Revisiting); mattmahoney.net/dc/text.html (LTCB);
prize.hutter1.net; github.com/RileyLeff/cmix-neif-brainfreeze; github.com/marwoelk/cmix-neif-2.0; sota2.com; tufalabs.ai.
