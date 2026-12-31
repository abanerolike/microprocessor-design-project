"""Runs the C model abc_si.c for the method comparison and writes
  check8_methods.csv           spec limit, generator trip: SAT, FB and simple versions of other methods, 10 us step
  check9_filter_direction.csv  filter on/off, charging with load loss, governor down limit, short 2.0 pu allowance, 8 us step
Build:  gcc -O3 -o abc_si abc_si.c -lm
Run:    python p2_methods.py ./abc_si
In check8 the power-difference rows (method 3) have one more 100 rad/s filter than FB. Use the 'match' rows of check9
to compare the two signals. The gain is 0 for SAT. "limit" cases: mode 0 held 1.2 pu, 1 spec, 2 spec with 2.0 pu for 140 ms.
"""
import csv, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

EXE = os.path.abspath(sys.argv[1])
OUT = ["method", "gain", "P0", "r", "mode", "f min [Hz]", "UFLS [GW]", "turns", "phase swing [deg]", "peak |i1| [pu]",
       "time over limit [s]", "first limit after event [s]", "first reversal of the pre-event sign [s]",
       "min grid power [GW]", "reversed energy [GW s]", "reversed time [s]", "extra energy [GW s]",
       "max droop speed deviation [pu]", "f max [Hz]", "extra filter", "lowest governor output [GW]"]
P, S = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), (0.02, 0.05, 0.1, 0.15, 0.2)

def run(meth, gain, p0, r, mode, h=8, lost=3.3, flt=0, down=1e9):
    a = [EXE, meth, gain, p0, r, mode, h, 0, lost, flt, down]
    return subprocess.run([str(x) for x in a], capture_output=True, text=True, check=True).stdout.strip().split(",")

def many(cases):
    with ThreadPoolExecutor() as e:
        return list(e.map(lambda c: run(**c), cases))

def case(meth, p0, r, mode, gain=None, **k):
    return dict(meth=meth, gain=(0.2 if meth else 0) if gain is None else gain, p0=p0, r=r, mode=mode, **k)

def save(name, head, rows):
    with open(name, "w", newline="") as f:
        csv.writer(f).writerows([head] + rows)
    print(name, len(rows), "runs")

# check8: all 30 points for SAT and FB, the 18 points where SAT reached the limit for the others
grid = [(p, r) for p in P for r in S]
sat, fb = (many([case(m, p, r, 1, h=10) for p, r in grid]) for m in (0, 1))
lim = [g for g, x in zip(grid, sat) if x[11] != "nan"]
rows = sat + fb
for m, g in ((2, 0), (3, 0.05), (3, 0.2), (4, 0.1)):
    rows += many([case(m, p, r, 1, gain=g, h=10, flt=int(m == 3)) for p, r in lim])
save("check8_methods.csv", OUT[:19], [x[:19] for x in rows])

# check9: seven rows are repeats of a case in another set
c = [("match", case(m, p, r, 1, flt=f)) for p, r in lim for m in (1, 3) for f in (0, 1)]
c += [("charge", case(m, -0.9, 0.1, mode, lost=-3.3, flt=f, down=d)) for mode in (0, 1) for d in (1e9, 1.0)
      for m, f in ((0, 0), (1, 0), (5, 0), (3, 0), (3, 1))]
c += [("lossmap", case(m, -p, r, 1, lost=-3.3)) for p in P for r in S for m in (0, 1, 5, 3)]
c += [("base_held", case(m, 0.9, 0.1, 0)) for m in (0, 1, 3)]
c += [(n, case(m, p, r, mode)) for p, r in ((0.9, 0.1), (0.8, 0.1), (1.0, 0.2)) for m in (0, 1)
      for n, mode in (("burst", 2), ("burst_ref", 1))]
c += [("gentrip_cross", case(m, p, r, 1)) for p in (-1.0, -0.5, 0.0, 0.3) for r in (0.02, 0.1) for m in (0, 1, 5, 3)]
rows = [[n] + [f"{float(v):.8g}" for v in x] + [f"{k.get('lost', 3.3):g}", "none" if k.get("down", 1e9) > 1e6 else f"{k['down']:g}"]
        for (n, k), x in zip(c, many([k for _, k in c]))]
save("check9_filter_direction.csv", ["case set"] + OUT + ["generation lost [GW], negative = load lost", "governor down limit [GW]"], rows)
