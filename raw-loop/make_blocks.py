"""Cut enwik9 into blocks of whole pages, each >= 1 MiB (the coder restarts at every block). Writes blocks.bin
(u64 offset, u64 length per block).   E9=/path/to/enwik9 python3 make_blocks.py"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "self-compression"))
from pages import load

m, starts, ends, _ = load(); bl = []; s = 0; l = 0
for a, b in zip(starts, ends):
    l += b - a
    if l >= 1 << 20: bl.append((s, l)); s += l; l = 0
if l: bl.append((s, l))
np.array(bl, dtype="<u8").tofile("blocks.bin"); print(len(bl), "blocks,", sum(x[1] for x in bl), "bytes")
