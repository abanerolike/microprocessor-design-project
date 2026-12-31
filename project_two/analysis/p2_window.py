"""Do the map results change when the run is longer? SAT and FB, both limits, 30 points, run to 60 s.
Run:  python p2_window.py <path to project_two/python>     writes check13_window.csv
Each value is given up to 20 s and up to 60 s of simulation time. The trip is at 1 s.
"""
import csv, sys, types
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
src = open(sys.argv[1] + "/gfm_discrete.py", encoding="utf-8").read()
assert src.count("@njit(fastmath=False)") == 1
q = types.ModuleType("gfm_nogil"); q.__file__ = "gfm_nogil"
exec(compile(src.replace("@njit(fastmath=False)", "@njit(fastmath=False, nogil=True)"), "gfm_nogil", "exec"), q.__dict__)
lock, settle = Lock(), q.m.settle              # LSODA in SciPy must not run in two threads at once
def one_at_a_time(g):
    with lock:
        return settle(g)
q.m.settle = one_at_a_time

def go(z):
    limit, m, p0, r = z
    rec, _ = q.simulate(60.0, rec_every=1024, nslow=1024, method=m, p0=p0, r=r, trip=3.3 / 80, ks=0.2, cap=1.0 / 80,
                        imax=1.2, imax_cont=1.2 if limit == "held" else 1.0)
    t, f, a, shed = rec[:, 0], rec[:, 1], rec[:, 6], rec[:, 7]
    d = dict(limit=limit, method=m, P0=p0, r=r)
    for T in (20, 60):
        n = np.searchsorted(t, T); i = f[:n].argmin()
        d |= {f"f min {T} s [Hz]": f[i], f"time of min {T} s [s]": t[i], f"f at {T} s [Hz]": f[n - 1],
              f"UFLS {T} s [GW]": shed[n - 1], f"turns {T} s": int(np.ptp(a[:n]) // (2 * np.pi))}
    for name, hit in (("first below 59.0 Hz [s]", f < 59.0), ("first UFLS [s]", shed > 0)):
        d[name] = t[hit][0] if hit.any() else ""
    return d

cases = [(l, m, p, r) for l in ("held", "spec") for m in ("sat", "fb")
         for p in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0) for r in (0.02, 0.05, 0.10, 0.15, 0.20)]
first = go(cases[0])                           # compile once before the threads start
with ThreadPoolExecutor() as e:
    rows = [first, *e.map(go, cases[1:])]
with open("check13_window.csv", "w", newline="") as f:
    w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
for l in ("held", "spec"):
    for m in ("sat", "fb"):
        a = [d for d in rows if (d["limit"], d["method"]) == (l, m)]
        print(l, m, *(f"| {T} s: load shed {sum(d[f'UFLS {T} s [GW]'] > 0 for d in a)}, slips {sum(d[f'turns {T} s'] > 0 for d in a)},"
                      f" below 59.2 Hz {sum(d[f'f min {T} s [Hz]'] < 59.2 for d in a)}" for T in (20, 60)))
