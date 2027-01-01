"""More charging cases and a step size check with the C model abc_si.c (see p2_methods.py for the columns of check26).
Build:  gcc -O3 -o abc_si abc_si.c -lm
Run:    python p2_charge.py ./abc_si
  check26_charging.csv  "held": 3.3 GW load loss with the limit held at 1.2 pu, 30 points
                        "down 1 GW": the same loss with the limit change and the governor able to go down by 1 GW only, 30 points
                        "limit only": no load loss, the limit goes to 1.0 pu at 11 s, P0 -1.0 pu
  check27_step.csv      3.3 GW generator trip (spec) with steps of 10 and 8 us, 30 points
"""
import csv, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

EXE = os.path.abspath(sys.argv[1])
OUT = ["method", "gain", "P0", "r", "mode", "f min [Hz]", "UFLS [GW]", "turns", "phase swing [deg]", "peak |i1| [pu]",
       "time over limit [s]", "first limit after event [s]", "first reversal of the pre-event sign [s]",
       "min grid power [GW]", "reversed energy [GW s]", "reversed time [s]", "extra energy [GW s]",
       "max droop speed deviation [pu]", "f max [Hz]", "extra filter", "lowest governor output [GW]"]
P, S = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), (0.02, 0.05, 0.1, 0.15, 0.2)
NAME = {0: "SAT", 1: "FB", 5: "FB with sign of power", 3: "power difference"}

def run(c):
    meth, p0, r, mode, h, lost, down = c
    a = [EXE, meth, 0.2 if meth else 0, p0, r, mode, h, 0, lost, 0, down]
    return subprocess.run([str(x) for x in a], capture_output=True, text=True, check=True).stdout.strip().split(",")

def many(cases):
    with ThreadPoolExecutor() as e:
        return list(e.map(run, cases))

def save(name, head, rows):
    with open(name, "w", newline="") as f:
        csv.writer(f).writerows([head] + rows)
    print(name, len(rows), "runs")

c = [("held", (m, -p, r, 0, 8, -3.3, 1e9)) for m in NAME for p in P for r in S]
c += [("down 1 GW", (m, -p, r, 1, 8, -3.3, 1.0)) for m in NAME for p in P for r in S]
c += [("limit only", (m, -1.0, r, 1, 8, 0.0, 1e9)) for m in NAME for r in S]
rows = [[n] + x for (n, _), x in zip(c, many([k for _, k in c]))]
for n in ("held", "down 1 GW", "limit only"):
    for m in NAME:
        a = [x for x in rows if x[0] == n and x[1] == str(m)]
        print(f"{n}, {NAME[m]}: limit reached {sum(x[12] != 'nan' for x in a)}, slips {sum(int(x[8]) > 0 for x in a)} of {len(a)},"
              f" highest {max(float(x[19]) for x in a):.2f} Hz")
save("check26_charging.csv", ["case set"] + OUT, rows)

c = [(m, p, r, 1, h, 3.3, 1e9) for m in (0, 1) for p in P for r in S for h in (10, 8)]
x = many(c)
a, b = x[::2], x[1::2]
print("10 against 8 us: largest difference of the lowest frequency", round(max(abs(float(i[5]) - float(j[5])) for i, j in zip(a, b)) * 1e3, 4),
      "mHz, same load shedding and turns:", all(i[6:8] == j[6:8] for i, j in zip(a, b)))
save("check27_step.csv", ["step [us]"] + OUT[:19], [[k[4]] + i[:19] for k, i in zip(c, x)])
