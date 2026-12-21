"""Open-ended self loop on raw enwik9: starts from round-1 choice; each round the pool is rebuilt from what was chosen
(chosen context + one primitive, new primitives, second APM, mixer selector). Runs until no candidate saves anything or
30 rounds. Resumable (state in results/loopraw/loopraw2.json). Then full 1 GB encode + decode check.
  python3 loopraw2.py"""
import json, os, subprocess, time
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); BIN = os.path.join(HERE, "loopcm2"); BL = os.path.join(HERE, "blocks.bin")
E9 = os.environ.get("E9", "enwik9"); OUTD = os.path.join(HERE, "results"); ST = os.path.join(OUTD, "loopraw2.json")
NB = os.path.getsize(BL) // 16; SAMPLE = [int(i * NB / 20) + 7 for i in range(20)]
TOK = [1, 2, 3, 4, 5, 6, 8, 11, 12, 13, 20, 21, 22, 23, 24, 25, 26, 27, 28]
START = "3,m,20,a,22+23+1,4"


def run(job):
    mode, ctx, lo, hi, out = job
    r = subprocess.run([BIN, mode, ctx, E9, BL, str(lo), str(hi)] + ([out] if out else []), capture_output=True, text=True, check=True)
    a, b = r.stdout.split(); return int(a), int(b)


def cands(spec):
    parts = spec.split(","); ctxs = [p for p in parts if p[0].isdigit()]; have = {tuple(sorted(map(int, p.split("+")))) for p in ctxs}
    out = []
    for sp in ["m", "a", "A"]:
        if sp not in parts: out.append(spec + "," + sp)
    cur_sel = [p for p in parts if p[0] == "S"]
    for k in ["S1", "S2", "S3"]:
        if k not in cur_sel: out.append(",".join([p for p in parts if p[0] != "S"] + [k]))
    new = set()
    for t in TOK:
        new.add((t,))
        for c in have:
            if t not in c and len(c) < 4: new.add(tuple(sorted(c + (t,))))
    for c in sorted(new - have): out.append(spec + "," + "+".join(map(str, c)))
    return out


def main():
    os.makedirs(OUTD, exist_ok=True)
    log = json.load(open(ST)) if os.path.exists(ST) else dict(sample=SAMPLE, rounds=[])
    pool = Pool(11); raw = int(sum(np.fromfile(BL, "<u8").reshape(-1, 2)[SAMPLE, 1]))
    def costs(specs):
        res = pool.map(run, [("c", c, b, b + 1, None) for c in specs for b in SAMPLE]); n = len(SAMPLE)
        return [sum(x[0] for x in res[i * n:(i + 1) * n]) for i in range(len(specs))]
    if not log["rounds"]:
        (c0,) = costs([START]); log["rounds"].append(dict(round=0, spec=START, bytes=c0, bpc=8 * c0 / raw))
        print(f"start {START}: {c0 / 1e6:.3f} MB  {8 * c0 / raw:.3f} bpc", flush=True); json.dump(log, open(ST, "w"), indent=1)
    while not log.get("stopped"):
        last = log["rounds"][-1]; spec, cur, r = last["spec"], last["bytes"], last["round"] + 1
        if r > 30: log["stopped"] = "30-round cap"; break
        cs_ = cands(spec); t = time.time(); cs = costs(cs_); i = int(np.argmin(cs)); save = (cur - cs[i]) / cur
        step = cs_[i][len(spec) + 1:] if cs_[i].startswith(spec + ",") else cs_[i]
        print(f"round {r}: {len(cs_)} candidates, best +{step} -> {cs[i] / 1e6:.3f} MB  {8 * cs[i] / raw:.3f} bpc  saves {100 * save:.3f}%  ({time.time() - t:.0f} s)", flush=True)
        if save <= 0: log["stopped"] = f"round {r}: no candidate saves"; print("stopped: no candidate saves", flush=True); break
        log["rounds"].append(dict(round=r, step=step, spec=cs_[i], bytes=cs[i], bpc=8 * cs[i] / raw, save=save, n_cand=len(cs_)))
        json.dump(log, open(ST, "w"), indent=1)
    json.dump(log, open(ST, "w"), indent=1)
    spec = log["rounds"][-1]["spec"]
    cuts = [NB * i // 11 for i in range(12)]; parts = [os.path.join(OUTD, f"part2_{i:02d}.bin") for i in range(11)]
    t = time.time(); enc = pool.map(run, [("e", spec, cuts[i], cuts[i + 1], parts[i]) for i in range(11)]); te = time.time() - t
    total = sum(x[0] for x in enc); print(f"full enwik9 coded: {total / 1e6:.3f} MB  {8 * total / 1e9:.4f} bpc  ({te:.0f} s)", flush=True)
    t = time.time(); dec = pool.map(run, [("d", spec, cuts[i], cuts[i + 1], parts[i]) for i in range(11)]); td = time.time() - t
    bad = sum(x[1] for x in dec); print(f"decode check: {bad} bad blocks of {NB}  ({td:.0f} s)", flush=True)
    log["full"] = dict(spec=spec, MB=total / 1e6, bpc=8 * total / 1e9, bad_blocks=bad, enc_s=te, dec_s=td, per_block_decode_s=td * 11 / NB)
    json.dump(log, open(ST, "w"), indent=1)


if __name__ == "__main__":
    main()
