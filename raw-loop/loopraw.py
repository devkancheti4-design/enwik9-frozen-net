"""Self loop on raw enwik9 text: greedy evidence selection for the C coder on 20 one-MB blocks spread over the file,
stop when a round saves < 0.1%; then code all 946 blocks with the chosen evidence and decode-check every block.
  python3 loopraw.py"""
import json, os, subprocess, time
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); BIN = os.path.join(HERE, "loopcm"); BL = os.path.join(HERE, "blocks.bin")
E9 = os.environ.get("E9", "enwik9"); OUTD = os.path.join(HERE, "results")
NB = os.path.getsize(BL) // 16; SAMPLE = [int(i * NB / 20) + 7 for i in range(20)]
POOL = list("123468swWxclma")


def run(job):
    mode, ctx, lo, hi, out = job
    r = subprocess.run([BIN, mode, ctx, E9, BL, str(lo), str(hi)] + ([out] if out else []), capture_output=True, text=True, check=True)
    a, b = r.stdout.split(); return int(a), int(b)


def main():
    os.makedirs(OUTD, exist_ok=True); log = dict(sample=SAMPLE, rounds=[])
    pool = Pool(11)
    def costs(ctxs):
        jobs = [("c", c, b, b + 1, None) for c in ctxs for b in SAMPLE]
        res = pool.map(run, jobs); n = len(SAMPLE)
        return [sum(x[0] for x in res[i * n:(i + 1) * n]) for i in range(len(ctxs))]
    cur_ctx = ""; t = time.time(); (cur,) = costs([cur_ctx]); raw = int(sum(np.fromfile(BL, "<u8").reshape(-1, 2)[SAMPLE, 1]))
    log["rounds"].append(dict(round=0, ctx="", bytes=cur, bpc=8 * cur / raw)); log["sample_bytes"] = raw
    print(f"sample {raw / 1e6:.1f} MB; round 0 (order 0 only): {cur / 1e6:.3f} MB  {8 * cur / raw:.3f} bpc  ({time.time() - t:.0f} s)", flush=True)
    for r in range(1, 20):
        cand = [c for c in POOL if c not in cur_ctx]
        if not cand: print("pool empty"); break
        t = time.time(); cs = costs([cur_ctx + c for c in cand]); i = int(np.argmin(cs)); save = (cur - cs[i]) / cur
        print(f"round {r}: best = {cand[i]} -> {cs[i] / 1e6:.3f} MB  {8 * cs[i] / raw:.3f} bpc  saves {100 * save:.2f}%  ({time.time() - t:.0f} s)", flush=True)
        if save < 0.001: print("converged", flush=True); break
        cur_ctx += cand[i]; cur = cs[i]
        log["rounds"].append(dict(round=r, step=cand[i], ctx=cur_ctx, bytes=cur, bpc=8 * cur / raw, save=save))
        json.dump(log, open(os.path.join(OUTD, "loopraw.json"), "w"), indent=1)
    log["final_ctx"] = cur_ctx
    # full 1 GB: encode in 11 ranges, then decode-check each
    cuts = [NB * i // 11 for i in range(12)]; parts = [os.path.join(OUTD, f"part{i:02d}.bin") for i in range(11)]
    t = time.time(); enc = pool.map(run, [("e", cur_ctx, cuts[i], cuts[i + 1], parts[i]) for i in range(11)]); te = time.time() - t
    total = sum(x[0] for x in enc)
    print(f"full enwik9 coded: {total / 1e6:.3f} MB  {8 * total / 1e9:.4f} bpc  ({te:.0f} s)", flush=True)
    t = time.time(); dec = pool.map(run, [("d", cur_ctx, cuts[i], cuts[i + 1], parts[i]) for i in range(11)]); td = time.time() - t
    bad = sum(x[1] for x in dec); ondisk = sum(os.path.getsize(p) for p in parts)
    print(f"decode check: {bad} bad blocks of {NB}  ({td:.0f} s); parts on disk {ondisk / 1e6:.3f} MB", flush=True)
    log["full"] = dict(MB=total / 1e6, ondisk_MB=ondisk / 1e6, bpc=8 * total / 1e9, blocks=NB, bad_blocks=bad, enc_s=te, dec_s=td,
                       per_block_decode_s=td * 11 / NB)
    json.dump(log, open(os.path.join(OUTD, "loopraw.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
