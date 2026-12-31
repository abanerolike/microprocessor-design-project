"""Two more 60 s studies.
Run:  python p2_extra.py <path to project_two/python>
  check14_no_trip.csv       set point 1.0 pu, limit 1.2 -> 1.0 pu at 11 s, without and with the 3.3 GW trip (10 + 10 runs)
  check15_sat_recovery.csv  the 31 SAT runs that slip (13 held, 18 spec): does the angle settle again within 60 s?
Settled = the angle moves less than 0.001 deg over the last 5 s and the limiter is off there.
Settling time = last time the angle is 5 deg or more away from its final value.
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

def sim(limit, method, p0, r, trip):
    return q.simulate(60.0, rec_every=1024, nslow=1024, method=method, p0=p0, r=r, trip=trip / 80, ks=0.2, cap=1.0 / 80,
                      imax=1.2, imax_cont=1.2 if limit == "held" else 1.0)[0]

def no_trip(z):
    trip, method, r = z
    rec = sim("spec", method, 1.0, r, trip)
    return {"trip [GW]": trip, "method": method, "P0": 1.0, "r": r, "f min [Hz]": rec[:, 1].min(),
            "turns": int(np.ptp(rec[:, 6]) // (2 * np.pi)), "UFLS [GW]": rec[-1, 7], "f at 60 s [Hz]": rec[-1, 1]}

def recovery(z):
    limit, p0, r = z
    rec = sim(limit, "sat", p0, r, 3.3)
    t, a, shed = rec[:, 0], np.degrees(rec[:, 6]), rec[:, 7]
    end = t >= 55
    move, limited = np.ptp(a[end]), int((rec[end, 3] > rec[end, 4]).sum())
    ok = move < 1e-3 and limited == 0
    return {"limit": limit, "P0": p0, "r": r, "turns": int(np.ptp(a) // 360), "angle range 55-60 s [deg]": move,
            "limited samples 55-60 s": limited, "settled": ok, "settling time [s]": t[np.abs(a - a[-1]) >= 5][-1] if ok else "",
            "last load shedding [s]": t[1:][np.diff(shed) > 0][-1], "UFLS [GW]": shed[-1], "f at 60 s [Hz]": rec[-1, 1]}

HELD = [(p, 0.02) for p in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)] + [(p, 0.05) for p in (0.8, 0.9, 1.0)] + \
       [(0.9, 0.10), (1.0, 0.10), (1.0, 0.15), (1.0, 0.20)]
SPEC = HELD + [(0.6, 0.05), (0.7, 0.05), (0.8, 0.10), (0.9, 0.15), (0.9, 0.20)]
A = [(trip, m, r) for trip in (0.0, 3.3) for m in ("sat", "fb") for r in (0.02, 0.05, 0.10, 0.15, 0.20)]
C = [("held", *z) for z in sorted(HELD)] + [("spec", *z) for z in sorted(SPEC)]
first = no_trip(A[0])                          # compile once before the threads start
with ThreadPoolExecutor() as e:
    one, two = [first, *e.map(no_trip, A[1:])], list(e.map(recovery, C))
for name, rows in (("check14_no_trip.csv", one), ("check15_sat_recovery.csv", two)):
    with open(name, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
for trip in (0.0, 3.3):
    for m in ("sat", "fb"):
        a = [d for d in one if (d["trip [GW]"], d["method"]) == (trip, m)]
        print(f"trip {trip} GW, {m}: slips {sum(d['turns'] > 0 for d in a)}/5, load shed {sum(d['UFLS [GW]'] > 0 for d in a)}/5,"
              f" lowest {min(d['f min [Hz]'] for d in a):.3f} Hz")
for l in ("held", "spec"):
    a = [d for d in two if d["limit"] == l]
    print(f"SAT {l}: slips {sum(d['turns'] > 0 for d in a)}, settled again {sum(d['settled'] for d in a)}")
