"""Self-compression loop: the reasoner compresses its own map's relations section, round after round, until it converges.
See PREDICTIONS.md (Self-compression loop). Pages coded in order k = 0..N-1; everything the reasoner uses for page k comes
from pages j < k (already decoded). Candidates for k: reverse (O < k and k in R[O]) and co-relations (k and O both in R[j],
j < k, |R[j]| <= cap). One adaptive bit per candidate in a context of chosen evidence; misses stored as exceptions.
Exact adaptive code lengths (KT / Dirichlet-1/2, closed form). Each round adds the evidence that saves most; stop < 0.1%.
  python3 selfloop.py"""
import json, os, sys, time
import numpy as np
from scipy.special import gammaln
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from map76 import Map76

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results/selfloop"); os.makedirs(OUT, exist_ok=True)
LN2 = np.log(2)
B = lambda x, edges: np.digitize(x, edges).astype(np.int64)
LOGB = [1, 2, 3, 5, 9, 17, 33, 65, 129, 257, 513, 1025, 4097, 16385, 65537]


def load():
    m = Map76(); raw = np.frombuffer(m.rel_raw, "<u4"); N = len(m.titles)
    rlen = np.zeros(N, np.int64); roff = np.zeros(N, np.int64); i = 0
    for k in range(N):
        n = int(raw[i]); roff[k] = i + 1; rlen[k] = n; i += 1 + n
    dst = np.delete(raw, roff - 1).astype(np.int64); src = np.repeat(np.arange(N), rlen)
    return N, raw, roff, rlen, src, dst


def kt_bits(n1, n0):
    n = n1 + n0
    return float(-(gammaln(n1 + .5) + gammaln(n0 + .5) - gammaln(n + 1) - np.log(np.pi)).sum() / LN2)


def dir_bits(sym, A, ctx=None):
    """adaptive Dirichlet(1/2) code length of symbols in [0, A), per context"""
    ctx = np.zeros_like(sym) if ctx is None else ctx
    c = np.bincount(ctx * A + sym, minlength=(ctx.max() + 1) * A).reshape(-1, A).astype(float); n = c.sum(1)
    return float(-(gammaln(A / 2) - gammaln(n + A / 2) + (gammaln(c + .5) - gammaln(.5)).sum(1)).sum() / LN2)


def count_bits(e, ctx=None):
    """exceptions count per page: symbol min(e, 64) adaptive, plus Elias-gamma for e - 64 when escaped"""
    s = np.minimum(e, 64); big = e[e >= 64] - 64 + 1
    return dir_bits(s, 65, ctx) + float((2 * np.floor(np.log2(big)) + 1).sum()) if len(big) else dir_bits(s, 65, ctx)


class Pairs:
    def __init__(s, N, src, dst, rlen, roff, raw, cap):
        t0 = time.time(); keys, degs = [], []
        for d in range(2, cap + 1):
            js = np.nonzero(rlen == d)[0]
            if not len(js): continue
            for c0 in range(0, len(js), max(1, 4_000_000 // (d * d))):
                jj = js[c0:c0 + max(1, 4_000_000 // (d * d))]
                M = raw[roff[jj][:, None] + np.arange(d)].astype(np.int64)
                a = np.repeat(M, d, axis=1).ravel(); b = np.tile(M, (1, d)).ravel(); j = np.repeat(jj, d * d)
                ok = (a != b) & (a > j); keys.append(a[ok] * N + b[ok]); degs.append(np.full(ok.sum(), d, np.int32))
        key = np.concatenate(keys); deg = np.concatenate(degs); del keys, degs
        o = np.argsort(key, kind="stable"); key = key[o]; deg = deg[o]; del o
        st = np.concatenate([[0], np.flatnonzero(np.diff(key)) + 1])
        cokey = key[st]; co = np.diff(np.concatenate([st, [len(key)]])); mindeg = np.minimum.reduceat(deg, st); del key, deg
        rk = np.unique(dst[src < dst] * N + src[src < dst])                       # pair (k=dst, O=src), O < k, k in R[O]
        s.key = np.union1d(cokey, rk); s.K = s.key // N; s.O = s.key % N
        i = np.searchsorted(cokey, s.key); i = np.minimum(i, len(cokey) - 1); hit = cokey[i] == s.key
        s.co = np.where(hit, co[i], 0); s.mindeg = np.where(hit, mindeg[i], cap + 1)
        s.rev = np.isin(s.key, rk, assume_unique=True).astype(np.int64)
        E = src * N + dst                                                          # sorted (lists sorted, src ascending)
        s.y = np.isin(s.key, E, assume_unique=True).astype(np.int64)
        k2 = np.sort(dst * N + src); inst = np.searchsorted(k2, np.arange(N) * N)
        s.indegO = np.searchsorted(k2, s.O * N + s.K) - inst[s.O]
        s.inK_page = np.searchsorted(k2, np.arange(N) * N + np.arange(N)) - inst
        s.outO = np.where(s.O < s.K, rlen[s.O], -1)
        s.ncand = np.bincount(s.K, minlength=N); s.hits = np.bincount(s.K, weights=s.y, minlength=N).astype(np.int64)
        s.cap = cap; s.sec = time.time() - t0

    def feat(s, f):
        if f == "rev": return s.rev, 2
        if f == "co": return B(s.co, [1, 2, 3, 5, 9, 17]), 7
        if f == "mindeg": return B(s.mindeg, LOGB), len(LOGB) + 1
        if f == "indegO": return B(s.indegO, LOGB), len(LOGB) + 1
        if f == "inK": return B(s.inK_page[s.K], LOGB), len(LOGB) + 1
        if f == "dist": return B(np.abs(s.O - s.K), [2 ** i for i in range(19)]), 20
        if f == "outO": return B(s.outO, [0] + LOGB), len(LOGB) + 2
        raise KeyError(f)


POOL = ["rev", "co", "mindeg", "indegO", "inK", "dist", "outO", "cntctx"]


def total(P, feats, N, rlen):
    ctx = np.zeros(len(P.key), np.int64)
    for f in feats:
        if f == "cntctx": continue
        v, r = P.feat(f); ctx = ctx * r + v
    _, ctx = np.unique(ctx, return_inverse=True)
    n1 = np.bincount(ctx, weights=P.y).astype(float); n = np.bincount(ctx).astype(float)
    mem = kt_bits(n1, n - n1)
    e = rlen - P.hits; C = P.ncand
    ids = float((gammaln(N - C + 1) - gammaln(e + 1) - gammaln(N - C - e + 1)).sum() / LN2)
    cnt = count_bits(e, B(C, LOGB) if "cntctx" in feats else None)
    return dict(bytes=(mem + ids + cnt) / 8, member=mem / 8, ids=ids / 8, counts=cnt / 8)


def decode_check(P, N, raw, roff, rlen, feats, upto=20000):
    """sequential decoder: rebuild the first `upto` pages from prefix data only; candidates and contexts must match the encoder"""
    R, incount, inn = {}, np.zeros(N, np.int64), {}
    st = np.searchsorted(P.K, np.arange(upto + 1)); cap = P.cap; bad = 0
    want = {f: P.feat(f)[0] for f in feats if f != "cntctx"}
    for k in range(upto):
        ins = inn.get(k, [])
        cand = set(ins)                                                         # reverse: j < k with k in R[j]
        co, md = {}, {}
        for j in ins:
            if 2 <= len(R[j]) <= cap:
                for o in R[j]:
                    if o != k: co[o] = co.get(o, 0) + 1; md[o] = min(md.get(o, cap + 1), len(R[j]))
        cand |= set(co)
        a, b = st[k], st[k + 1]; enc = P.O[a:b]
        if sorted(cand) != enc.tolist(): bad += 1; continue
        # contexts recomputed from prefix only
        for f, v in want.items():
            if f == "co": got = B(np.array([co.get(o, 0) for o in enc]), [1, 2, 3, 5, 9, 17])
            elif f == "mindeg": got = B(np.array([md.get(o, cap + 1) for o in enc]), LOGB)
            elif f == "rev": got = np.array([int(o in ins) for o in enc])
            elif f == "indegO": got = B(incount[enc], LOGB)
            elif f == "inK": got = B(np.full(len(enc), incount[k]), LOGB)
            elif f == "dist": got = B(np.abs(enc - k), [2 ** i for i in range(19)])
            elif f == "outO": got = B(np.array([len(R[o]) if o < k else -1 for o in enc]), [0] + LOGB)
            if not np.array_equal(got, v[a:b]): bad += 1; break
        truth = raw[roff[k]:roff[k] + rlen[k]].astype(np.int64)
        members = enc[P.y[a:b] == 1]; exc = np.setdiff1d(truth, enc)                # bits + exceptions from the stream
        rebuilt = np.union1d(members, exc)
        if not np.array_equal(rebuilt, truth): bad += 1
        R[k] = rebuilt.tolist()
        for t in R[k]: incount[t] += 1; inn.setdefault(t, []).append(k)
    return bad


def main():
    t0 = time.time(); N, raw, roff, rlen, src, dst = load()
    from compression import zstd
    m = Map76(); zs = len(zstd.compress(m.rel_raw, level=22))
    base_ids = float((gammaln(N + 1) - gammaln(rlen + 1) - gammaln(N - rlen + 1)).sum() / LN2)
    base = (base_ids + count_bits(rlen)) / 8
    log = dict(zstd22=zs, no_reasoner=base, rounds=[]); print(f"zstd-22 {zs / 1e6:.3f} MB   no reasoner (enumerative) {base / 1e6:.3f} MB", flush=True)
    caps = [50, 100, 200]; ci = 0; P = Pairs(N, src, dst, rlen, roff, raw, caps[ci]); feats = []
    cur = total(P, feats, N, rlen)["bytes"]
    print(f"round 0: cap {P.cap}, no evidence -> {cur / 1e6:.3f} MB  ({len(P.key):,} candidates, recall {P.y.sum() / len(dst):.1%}, {P.sec:.0f}s)", flush=True)
    log["rounds"].append(dict(round=0, cap=P.cap, feats=[], MB=cur / 1e6, cand=len(P.key), recall=P.y.sum() / len(dst)))
    for r in range(1, 12):
        best = None
        for f in POOL:
            if f in feats: continue
            b = total(P, feats + [f], N, rlen)["bytes"]
            if best is None or b < best[1]: best = (f, b, None)
        if ci + 1 < len(caps):
            Q = Pairs(N, src, dst, rlen, roff, raw, caps[ci + 1]); b = total(Q, feats, N, rlen)["bytes"]
            if b < best[1]: best = (f"cap {caps[ci + 1]}", b, Q)
            else: del Q
        save = (cur - best[1]) / cur
        print(f"round {r}: best = {best[0]:10s} -> {best[1] / 1e6:.3f} MB  saves {100 * save:.2f}%", flush=True)
        if save < 0.001: print("converged"); log["converged_round"] = r; break
        if best[2] is not None: P = best[2]; ci += 1
        else: feats.append(best[0])
        cur = best[1]
        log["rounds"].append(dict(round=r, step=best[0], cap=P.cap, feats=list(feats), MB=cur / 1e6, save=save))
    fin = total(P, feats, N, rlen); log["final"] = dict(cap=P.cap, feats=feats, **{k: v / 1e6 for k, v in fin.items()})
    print("final", json.dumps(log["final"]), flush=True)
    bad = decode_check(P, N, raw, roff, rlen, feats); log["decode_check"] = dict(pages=20000, mismatches=bad)
    print(f"decode check, first 20,000 pages from prefix only: {bad} mismatches   ({time.time() - t0:.0f}s)")
    json.dump(log, open(os.path.join(OUT, "selfloop.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
