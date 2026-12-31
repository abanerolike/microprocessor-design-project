"""Does a steady operating point exist while the current reference is limited (SAT)?

Quasi-static check, grid voltage 1 pu. Steady state of the anti-windup PI with the circular limiter:
v = vref - R*i1 with R >= 0, so the limited converter acts as a voltage behind a resistance.
Pm(I) is the largest droop power reachable at |i1| = I. Droop asks for P = P0 + (1 - f/60)/dp,
so below fcrit = 60*(1 - dp*(Pm - P0)) SAT has no steady operating point.
This is an indicator, not a stability proof: a short and shallow dip below fcrit need not end in a slip.
Run:  python p2_equilibrium.py <path to project_two/python>     needs check3_map.csv and check3_map_spec.csv
Writes check11_equilibrium.csv: fcrit against the no-limit frequency path at the 30 map points, and
check12_boundary.csv: for each r, the P0 where the path first dips below fcrit and the P0 where SAT first slips.
"""
import sys
import numpy as np, pandas as pd
from scipy.optimize import brentq
sys.path.insert(0, sys.argv[1])
import gfm_model as m, gfm_discrete as gd

G = m.DEV | m.GRID
bc, dp, dq, kpv = G["bc"], G["dp"], G["dq"], G["kpv"]
Z = lambda w: G["r2"] + G["rg"] + 1j * w * (G["xl2"] + G["xg"])


def state(delta, R, w, vref):
    vg, A = np.exp(-1j * delta), 1 / Z(w) + 1j * w * bc
    v = (vref + R * vg / Z(w)) / (1 + R * A)
    i1 = A * v - vg / Z(w)
    return v, i1, v * np.conj(i1 - 1j * w * bc * v)


def point(delta, w, imax):
    """Droop power, series resistance R and excess of the reference at one relative angle."""
    vref, R = 1.0, 0.0
    for _ in range(300):
        h = lambda R: abs(state(delta, R, w, vref)[1]) - imax
        R = 0.0
        if h(0.0) > 0:
            hi = 1.0
            while h(hi) > 0:
                hi *= 2
            R = brentq(h, 0, hi)
        v, i1, s = state(delta, R, w, vref)
        new = 1 - dq * s.imag
        if abs(new - vref) < 1e-12:
            break
        vref = 0.5 * (vref + new)
    return s.real, R, kpv * R * abs(i1)


def pm(imax, w=1.0):
    """Power and angle where the unlimited reference reaches the limit; past it the power only falls."""
    def free(d):
        vref = 1.0
        for _ in range(400):
            v, i1, p = state(d, 0, w, vref)
            new = 1 - dq * p.imag
            if abs(new - vref) < 1e-14:
                break
            vref = 0.5 * (vref + new)
        return abs(i1) - imax, p.real
    d = brentq(lambda d: free(d)[0], 0.01, 1.1, xtol=1e-13)
    return free(d)[1], d


def fcrit(imax, p0):
    return brentq(lambda f: f - 60 * (1 - dp * (pm(imax, f / 60)[0] - p0)), 59, 61, xtol=1e-11)


def sim(p0, r, imax):
    return gd.simulate(20.0, rec_every=1024, nslow=1024, delay=0, cap=1 / 80, r=r, p0=p0,
                       trip=3.3 / 80, method="sat", imax=imax, imax_cont=imax)


def dip(p0, r):
    """Depth [mHz] and time [ms] of the no-limit path below fcrit."""
    rec = sim(p0, r, 99)[0]
    f, fc = rec[rec[:, 0] > 1, 1], fcrit(1.2, p0)
    return 1e3 * (fc - f.min()), 1.024 * (f < fc).sum()


def bisect(test, a, b):
    while b - a > 1e-5:
        c = (a + b) / 2
        a, b = (a, c) if test(c) else (c, b)
    return a, b


if __name__ == "__main__":
    for i in (1.2, 1.0):
        p, d = pm(i, 59.8 / 60)
        far = max(point(d + x, 59.8 / 60, i)[0] for x in np.linspace(1e-6, 2.7, 1500))
        print(f"limit {i}: Pm {p:.6f} pu at {np.degrees(d):.4f} deg, largest past it {far:.6f}")
    held, spec = pd.read_csv("check3_map.csv"), pd.read_csv("check3_map_spec.csv")
    rows = []
    for i, a in held.iterrows():
        fc = {q: fcrit(q, a.P0) for q in (1.2, 1.0)}
        rec, _ = sim(a.P0, a.r, 99)
        t, f = rec[:, 0], rec[:, 1]
        h = ((t > 1) & (f < fc[1.2])).sum() * 1.024e-3
        s = (((t > 1) & (t < 11) & (f < fc[1.2])) | ((t >= 11) & (f < fc[1.0]))).sum() * 1.024e-3
        rows.append([a.P0, a.r, f[t > 1].min(), fc[1.2], fc[1.0], h, s, a["turns SAT"], spec.loc[i, "turns SAT"]])
    o = pd.DataFrame(rows, columns=["P0", "r", "f min no limit [Hz]", "fcrit 1.2 pu [Hz]", "fcrit 1.0 pu [Hz]",
                                    "time below, held [s]", "time below, spec [s]", "turns SAT held", "turns SAT spec"])
    o.to_csv("check11_equilibrium.csv", index=False)
    for k in ("held", "spec"):
        a, b = o[f"time below, {k} [s]"] > 0, o[f"turns SAT {k}"] > 0
        print(k, "below and slips", (a & b).sum(), "| below only", (a & ~b).sum(), "| slips only", (~a & b).sum(), "| neither", (~a & ~b).sum())
    rows = []
    for r, lo, hi in ((0.05, 0.6, 0.8), (0.10, 0.8, 1.0), (0.15, 0.8, 1.0), (0.20, 0.8, 1.0)):
        a, first = bisect(lambda p: dip(p, r)[0] > 0, lo, hi)
        last, slip = bisect(lambda p: sim(p, r, 1.2)[1]["pole slips"] > 0, a, hi)
        rows.append([r, first, last, slip, *dip(last, r)])
    o = pd.DataFrame(rows, columns=["r", "P0 first dip", "P0 last without slip", "P0 first slip",
                                    "depth at last without slip [mHz]", "time at last without slip [ms]"])
    o.to_csv("check12_boundary.csv", index=False)
    print(o.round(5).to_string(index=False))
