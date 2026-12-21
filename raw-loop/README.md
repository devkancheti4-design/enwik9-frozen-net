# Raw-text self loop on enwik9 (no net)

The same greedy loop as `../self-compression`, run on the raw 1 GB text itself instead of on the maps.

## Coder
- Bitwise context mixing in C (`loopcm.c`, `loopcm2.c`), exact arithmetic coding.
- The model restarts every block of whole pages, each at least 1 MiB (946 blocks). Any page decodes from its own block.
- Each round, the loop tries every candidate piece of evidence on 20 one-MB blocks spread over the file and keeps the one that saves most.
- Round 1 pool (`loopraw.py`): order 1-8 bytes, sparse, word, word pair, XML tag, column/byte above, line in page, match model, APM.
- Open-ended pool (`loopraw2.py`): the loop composes new contexts (a chosen context + one primitive), a second APM and mixer selectors.

## Results

| Round | Evidence added | Sample bpc | Saved |
|---|---|---|---|
| 0 | order 0 only | 5.033 | – |
| 1 | order 3 | 2.540 | 49.53% |
| 2 | match model | 2.224 | 12.46% |
| 3 | word | 2.078 | 6.53% |
| 4 | APM (order 1) | 1.997 | 3.90% |
| 5 | XML tag | 1.960 | 1.89% |
| 6 | order 4 | 1.953 | 0.33% |
| 7 | word pair | – | −0.07%: stop at the 0.1% rule |

**Full enwik9 with the round-6 model:**
- **Size:** 237638821 bytes (the sum the coder prints), 1.901 bpc.
- **Decode check:** all 946 blocks bit-exact.
- **Speed:** encode 66 s and decode 98 s, using 11 cores of an Apple-silicon laptop.

**Open-ended rounds (stopped by hand after round 2):**
- Round 1 added a mixer selector (last-byte class × match length): 1.910 bpc, −2.18%.
- Round 2 added a second APM on order 2: 1.894 bpc, −0.87%.
- These are not measured on the full file. Projection: about 230 MB at round 2, and about 229 MB if the loop ran to the end (savings fall ×0.4 per round).

**Whole file:** 237.64 MB of text + 4.51 MB of maps ≈ 242.15 MB, against 283.48 MB for the per-page zstd file (−14.6%).

The coded output is at full entropy: zstd -22 and xz -9e both make it larger, and order-0 entropy is 7.99998 bits/byte.

## Speed and size, honestly
Ours runs at about 66 ns/byte to encode and 98 to decode in wall time on 11 cores; one core alone would be roughly 730 and 1080 ns/byte.
It is neither the fastest nor the smallest at its speed. LTCB figures, measured on different machines:

| Program | enwik9 | Comp / decomp ns/B |
|---|---|---|
| bsc 3.25 | 163,884,462 | 23 / 8 |
| 7zip PPMd o10 | 178,965,454 | 503 / 546 |
| xz 9e | 197,331,816 | 5876 / 20 |
| zstd -22 | 215,674,670 | 701 / 2.2 |
| This loop, round 6 | ~237,640,000 | 66 / 98 (11 cores) |

What it adds is not speed or size but this: the model is chosen by the loop itself, and one page opens without decoding anything outside its 1 MiB block.

## Reproduce
```
cc -O3 -march=native -o loopcm loopcm.c && cc -O3 -march=native -o loopcm2 loopcm2.c
E9=/path/to/enwik9 python3 make_blocks.py
E9=/path/to/enwik9 python3 loopraw.py      # rounds + full 1 GB encode + decode check
E9=/path/to/enwik9 python3 loopraw2.py     # open-ended rounds (resumable)
```
`results/` holds the round logs and JSON.
