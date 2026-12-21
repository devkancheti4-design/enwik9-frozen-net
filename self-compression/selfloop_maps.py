"""Self-compression loop on the map's page-length section (same loop as selfloop.py). The relations section is decoded first,
so every page's relation counts are known when its length is coded. Symbol = octave + top 2 mantissa bits (adaptive, in a
context of chosen evidence); the remaining mantissa bits are stored raw. Each round adds the evidence that saves most; stop < 0.1%.
  python3 selfloop_maps.py"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map76 import Map76
from selfloop import load, dir_bits, B, LOGB, OUT
from compression import zstd


def main():
    N, raw, roff, rlen, src, dst = load(); p = Map76().plen.astype(np.int64)
    indeg = np.bincount(dst, minlength=N)
    zs = len(zstd.compress(p.astype("<u4").tobytes(), level=22))
    b = np.floor(np.log2(np.maximum(p, 1))).astype(np.int64)
    top = np.where(b >= 2, (p >> np.maximum(b - 2, 0)) & 3, p & 3)
    sym = b * 4 + top; raw_bits = float(np.maximum(b - 2, 0).sum()); A = int(sym.max()) + 1
    prev = np.concatenate([[0], b[:-1]])
    pool = {"outdeg": (B(rlen, [0] + LOGB), len(LOGB) + 2), "indeg": (B(indeg, [0] + LOGB), len(LOGB) + 2),
            "prev": (prev, int(b.max()) + 1), "prev2": (np.concatenate([[0, 0], b[:-2]]), int(b.max()) + 1)}
    def cost(fs):
        ctx = np.zeros(N, np.int64)
        for f in fs: v, r = pool[f]; ctx = ctx * r + v
        _, ctx = np.unique(ctx, return_inverse=True)
        return (dir_bits(sym, A, ctx) + raw_bits) / 8
    feats = []; cur = cost(feats); log = dict(zstd22=zs, rounds=[dict(round=0, feats=[], MB=cur / 1e6)])
    print(f"page lengths: zstd-22 {zs / 1e6:.3f} MB   round 0 (no evidence) {cur / 1e6:.3f} MB", flush=True)
    for r in range(1, 10):
        best = min(((f, cost(feats + [f])) for f in pool if f not in feats), key=lambda x: x[1], default=None)
        if best is None: print("pool empty"); break
        save = (cur - best[1]) / cur
        print(f"round {r}: best = {best[0]:7s} -> {best[1] / 1e6:.3f} MB  saves {100 * save:.2f}%", flush=True)
        if save < 0.001: print("converged"); break
        feats.append(best[0]); cur = best[1]; log["rounds"].append(dict(round=r, step=best[0], MB=cur / 1e6, save=save))
    log["final"] = dict(feats=feats, MB=cur / 1e6); print("final", log["final"])
    json.dump(log, open(os.path.join(OUT, "selfloop_plen.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
