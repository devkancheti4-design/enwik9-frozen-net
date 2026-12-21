"""Self-compression loop on the page headers (page id, revision id, timestamp, contributor). See PREDICTIONS.md.
Fields per page, in order pid -> contributor -> timestamp -> revision id; each uses only earlier pages and the decoded map.
Numbers: symbol = sign + octave + top 2 mantissa bits (adaptive, in a context), remaining mantissa bits raw.
Each round adds the (field, evidence) pair that saves most bits; stops when the best saving is under 0.1%.
  python3 selfloop_headers.py"""
import bisect, calendar, json, lzma, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import re
H = re.compile(rb"  <page>\n    <title>([^\n<]*)</title>\n    <id>(\d+)</id>\n    <revision>\n      <id>(\d+)</id>\n      <timestamp>([^\n<]*)</timestamp>\n      <contributor>\n(.*?)      </contributor>\n", re.S)
from pages import load as load_pages
from map76 import Map76
from selfloop import load as load_rel, dir_bits, B, LOGB, OUT
from compression import zstd


def numsym(x):
    """signed int -> (symbol, raw bits)"""
    x = np.asarray(x, np.int64); s = np.sign(x); a = np.abs(x)
    b = np.floor(np.log2(np.maximum(a, 1))).astype(np.int64)
    top = np.where(b >= 2, (a >> np.maximum(b - 2, 0)) & 3, a & 3)
    sym = np.where(a == 0, 0, (b * 4 + top) * 2 + (s < 0) + 1)
    return sym, float(np.where(a == 0, 0, np.maximum(b - 2, 0)).sum())


def ts_sec(t): return calendar.timegm(time.strptime(t.decode(), "%Y-%m-%dT%H:%M:%SZ"))


def main():
    t0 = time.time(); m, st, en, _ = load_pages(); mp = Map76()
    N, raw, roff, rlen, src, dst = load_rel(); indeg = np.bincount(dst, minlength=N)
    K, P, R, T, C = [], [], [], [], []
    for k in range(1, len(st)):
        h = H.match(m, st[k], st[k] + 2000)
        if h: K.append(k); P.append(int(h.group(2))); R.append(int(h.group(3))); T.append(h.group(4)); C.append(h.group(5))
    n = len(K); K = np.array(K)
    # exactness of the field form: rebuild each header from fields + map title
    bad = 0
    for i in range(n):
        k = K[i]; tt = mp.titles[k].encode() if mp.titles[k].encode() == H.match(m, st[k], st[k] + 2000).group(1) else None
        hdr = (b"  <page>\n    <title>" + (tt or b"?") + b"</title>\n    <id>" + str(P[i]).encode() + b"</id>\n    <revision>\n      <id>" +
               str(R[i]).encode() + b"</id>\n      <timestamp>" + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts_sec(T[i]))).encode() +
               b"</timestamp>\n      <contributor>\n" + C[i] + b"      </contributor>\n")
        if m[st[k]:st[k] + len(hdr)] != hdr: bad += 1
    print(f"{n} headers; rebuild from fields + map title: {bad} mismatches", flush=True)
    col = b"\n".join(b"\n".join((str(P[i]).encode(), str(R[i]).encode(), T[i], C[i])) for i in range(n))
    zs = len(zstd.compress(col, level=22)); xz = len(lzma.compress(col, preset=9 | lzma.PRESET_EXTREME))
    print(f"columns {len(col) / 1e6:.2f} MB raw; zstd-22 {zs / 1e6:.3f} MB; xz -9e {xz / 1e6:.3f} MB", flush=True)

    # --- prefix-only derived streams ---
    Ps = np.array(P, np.int64); dP = np.diff(np.concatenate([[0], Ps]))
    Ts = np.array([ts_sec(t) for t in T], np.int64); age = Ts.max() - Ts      # dump time is coded once (8 bytes)
    Rs = np.array(R, np.int64)
    # contributor: recency rank (Fenwick over last-use positions), 0 = new
    fw = np.zeros(n + 2, np.int64)
    def add(i, v):
        i += 1
        while i <= n + 1: fw[i] += v; i += i & -i
    def pre(i):
        i += 1; s = 0
        while i > 0: s += fw[i]; i -= i & -i
        return s
    last = {}; rank = np.zeros(n, np.int64); clast_age = np.full(n, -1, np.int64); newb = []
    cl_t = {}
    for i, c in enumerate(C):
        if c in last:
            j = last[c]; rank[i] = pre(i - 1) - pre(j) + 1; add(j, -1)
            clast_age[i] = Ts.max() - cl_t[c]
        else: newb.append(c)
        last[c] = i; add(i, 1); cl_t[c] = Ts[i]
    # revision id: residual from the revision of the nearest earlier-seen timestamp
    seenT, seenR = [], []; resid = np.zeros(n, np.int64); dtn = np.zeros(n, np.int64)
    for i in range(n):
        if seenT:
            j = bisect.bisect_left(seenT, Ts[i]); best = min([x for x in (j - 1, j) if 0 <= x < len(seenT)], key=lambda x: abs(seenT[x] - Ts[i]))
            resid[i] = Rs[i] - seenR[best]; dtn[i] = abs(seenT[best] - Ts[i])
        else: resid[i] = Rs[i]
        j = bisect.bisect_left(seenT, Ts[i]); seenT.insert(j, Ts[i]); seenR.insert(j, Rs[i])
    print(f"streams built ({time.time() - t0:.0f}s)", flush=True)
    # new contributor blocks: adaptive order-2 character model
    bs = b"".join(newb); arr = np.frombuffer(bs, np.uint8).astype(np.int64)
    c2 = np.concatenate([[0, 0], arr[:-2]]) * 256 + np.concatenate([[0], arr[:-1]])
    _, c2 = np.unique(c2, return_inverse=True); newc_bits = dir_bits(arr, 256, c2)

    fields = {"pid": numsym(dP), "contrib": numsym(rank), "age": numsym(age), "rev": numsym(resid)}
    lb = lambda x: B(x, [0] + LOGB)
    ev = {"plen": lb(mp.plen[K]), "indeg": lb(indeg[K]), "outdeg": lb(rlen[K]),
          "prev_pid": np.concatenate([[0], fields["pid"][0][:-1]]) // 8,
          "prev_rank": lb(np.concatenate([[0], rank[:-1]])), "prev_age": B(np.concatenate([[0], age[:-1]]), [2 ** i for i in range(0, 30, 2)]),
          "c_last_age": B(clast_age, [0] + [2 ** i for i in range(0, 30, 2)]), "dt_near": B(dtn, [2 ** i for i in range(0, 30, 2)]),
          "own_age": B(age, [2 ** i for i in range(0, 30, 2)]), "is_new": (rank == 0).astype(np.int64)}
    allowed = {"pid": ["prev_pid", "plen", "indeg", "outdeg"],
               "contrib": ["prev_rank", "plen", "indeg", "outdeg"],
               "age": ["prev_age", "c_last_age", "is_new", "plen", "indeg", "outdeg"],
               "rev": ["dt_near", "own_age", "is_new", "c_last_age"]}
    def fcost(f, fs):
        ctx = np.zeros(n, np.int64)
        for e in fs: v = ev[e]; ctx = ctx * (int(v.max()) + 1) + v
        _, ctx = np.unique(ctx, return_inverse=True); sym, rb = fields[f]
        return dir_bits(sym, int(sym.max()) + 1, ctx) + rb
    chosen = {f: [] for f in fields}; fc = {f: fcost(f, []) for f in fields}
    tot = lambda: (sum(fc.values()) + newc_bits + 64) / 8
    cur = tot(); log = dict(headers=n, rebuild_mismatches=bad, zstd22=zs, xz=xz, exact_rules_MB=2.40, rounds=[])
    print(f"round 0 (no evidence): {cur / 1e6:.3f} MB  " + "  ".join(f"{f} {v / 8e6:.3f}" for f, v in fc.items()) +
          f"  new names {newc_bits / 8e6:.3f}", flush=True)
    log["rounds"].append(dict(round=0, MB=cur / 1e6, fields={f: v / 8e6 for f, v in fc.items()}, new_names=newc_bits / 8e6))
    for r in range(1, 20):
        best = None
        for f in fields:
            for e in allowed[f]:
                if e in chosen[f]: continue
                c = fcost(f, chosen[f] + [e]); gain = fc[f] - c
                if best is None or gain > best[2]: best = (f, e, gain, c)
        if best is None: print("pool empty"); break
        save = best[2] / 8 / cur
        print(f"round {r}: best = {best[0]} | {best[1]:11s} -> {(cur - best[2] / 8) / 1e6:.3f} MB  saves {100 * save:.2f}%", flush=True)
        if save < 0.001: print("converged"); log["converged_round"] = r; break
        chosen[best[0]].append(best[1]); fc[best[0]] = best[3]; cur = tot()
        log["rounds"].append(dict(round=r, step=f"{best[0]}|{best[1]}", MB=cur / 1e6, save=save))
    log["final"] = dict(MB=cur / 1e6, chosen=chosen, fields={f: v / 8e6 for f, v in fc.items()}, new_names=newc_bits / 8e6)
    print("final", json.dumps(log["final"]), f"({time.time() - t0:.0f}s)")
    json.dump(log, open(os.path.join(OUT, "selfloop_headers.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
