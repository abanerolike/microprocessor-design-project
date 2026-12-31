"""P2 extra checks, part 2. Needs gfm_ext.py and gfm_multi.py in this folder; the repo model is only read.
Run:  python p2_more.py <path to project_two/python> cut|ess|multi|boundary|pwmsens
  cut       SAT cut off the grid at 6 times after the limit is first reached (all kept), spec map points
  ess       battery + DC link (BMS limits, DC over/under-voltage trip): all 30 points, then limits varied apart
  multi     2 or 4 GFM groups with different P0 / grid strength
  boundary  map boundary points again in the integer model and the integer PWM model (about 15 min)
  pwmsens   PWM boundary point: carrier phase at the trip and dead time (about 8 min)
Needs check3_map_spec.csv from p2_checks.py (mapspec) in this folder.
"""
import sys, os
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import gfm_ext as e

B = dict(H=3.3, D=2.0, K=0.3, Tg=3.0, trip=3.3/80, cap=1.0/80, r=0.10, p0=0.9)
def spec_points():
    s = pd.read_csv("check3_map_spec.csv")
    return s[(s["limit time SAT [s]"] > 0) | (s["limit time FB [s]"] > 0)]

def cut():
    """All six cut times are kept (6 candidates only: this is not an optimal cut time)."""
    rows = []
    for _, p in spec_points().iterrows():
        kw = B | dict(p0=p.P0, r=p.r)
        t0 = e.simulate(nslow=1024, method="sat", **kw)[1]["first limit [s]"]      # 1 us resolution
        for dt in (0.0, 0.3, 0.6, 1.0, 1.5, 2.5):
            st = e.simulate(nslow=1024, method="sat", t_dis=t0 + dt, **kw)[1]
            rows.append([p.P0, p.r, t0, dt, st["f min [Hz]"], st["UFLS shed [GW]"], p["f min SAT"], p["UFLS SAT"],
                         p["f min FB"], p["UFLS FB"]])
            print(rows[-1], flush=True)
    d = pd.DataFrame(rows, columns=["P0", "r", "t limit [s]", "cut after limit [s]", "SAT-cut f min", "SAT-cut UFLS",
                                    "SAT f min", "SAT UFLS", "FB f min", "FB UFLS"])
    d.to_csv("check1_cut_spec.csv", index=False)
    best = d.groupby(["P0", "r"]).agg({"SAT-cut f min": "max", "FB f min": "first"})
    print("FB above every tested SAT cut at every point:", bool((best["FB f min"] > best["SAT-cut f min"]).all()),
          "| smallest margin [Hz]:", round((best["FB f min"] - best["SAT-cut f min"]).min(), 4))

def ess():
    """Battery + DC link on all 30 map points (two BMS settings), then charge / discharge limits varied apart."""
    K = ["f min [Hz]", "UFLS shed [GW]", "trip time [s]", "trip cause", "phase swing on grid [deg]", "pole slips",
         "first limit [s]", "vdc min", "vdc max"]
    dc = lambda ch, dis: [1, 0.01, 0.03, 1.05, ch, dis, 1.15, 0.85, 1.2]   # on Hdc Rb Vb Ich Idis Vov Vuv kmod
    rows = []
    def go(tag, p0, r, ch, dis):
        for m in ("sat", "fb"):
            st = e.simulate(nslow=1024, method=m, ks=0.2, dc=dc(ch, dis), **(B | dict(p0=p0, r=r)))[1]
            rows.append([tag, p0, r, ch, dis, m] + [st[k] for k in K]); print(rows[-1], flush=True)
    for p0 in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        for r in (0.02, 0.05, 0.10, 0.15, 0.20):
            for ch, dis in ((0.5, 1.25), (1.0, 1.0)):
                go("grid30", p0, r, ch, dis)
    for p0, r in ((0.9, 0.10), (1.0, 0.20), (0.9, 0.02)):
        for dis in (1.0, 1.1, 1.2, 1.25, 1.5):
            for ch in (0.25, 0.5, 1.0, 9.0):
                go("sweep", p0, r, ch, dis)
    d = pd.DataFrame(rows, columns=["set", "P0", "r", "charge lim", "discharge lim", "method"] + K)
    d.loc[d["trip time [s]"] > 100, "trip time [s]"] = None
    d.loc[d["first limit [s]"] > 100, "first limit [s]"] = None
    d.to_csv("check5_ess.csv", index=False)

def multi():
    import gfm_multi as gm
    C = dict(H=3.3, D=2.0, K=0.3, Tg=3.0, trip=3.3/80, cap=1.0/80)
    G = lambda p0, r, x=0.2: dict(p0=p0, r=r, xg=x, rg=x / 10)
    cases = {"single P0 0.9": [G(0.9, 0.10)], "A: P0 0.8 / 1.0": [G(0.8, 0.05), G(1.0, 0.05)],
             "B: SCR 10 / 2.5": [G(0.9, 0.05, 0.1), G(0.9, 0.05, 0.4)],
             "C: 4 groups": [G(0.8, 0.025, 0.1), G(0.85, 0.025, 0.2), G(0.95, 0.025, 0.2), G(1.0, 0.025, 0.4)],
             "single P0 0.8": [G(0.8, 0.10)], "D: P0 0.6 / 1.0": [G(0.6, 0.05), G(1.0, 0.05)]}
    rows = []
    for cond, base in (("spec", C), ("held", C | dict(imax_cont=1.2))):
        for n, gs in cases.items():
            for m in ("sat", "fb"):
                f, shed, turns, tlim, _ = gm.simulate(gs, method=m, ks=0.2, **base)
                rows.append([cond, n, m, round(f, 3), round(shed, 1), " / ".join(str(int(t)) for t in turns)])
                print(rows[-1], flush=True)
    pd.DataFrame(rows, columns=["cond", "case", "method", "f min", "UFLS", "turns per group"]).to_csv("check6_multi.csv", index=False)

def boundary():
    import gfm_fixed as fx
    C = dict(H=3.3, D=2.0, K=0.3, Tg=3.0, trip=3.3/80, cap=1.0/80)
    P = {"spec": [(0.5, .05), (0.6, .05), (0.7, .10), (0.8, .10), (0.8, .15), (0.9, .15), (0.8, .20), (0.9, .20)],
         "held": [(0.7, .05), (0.8, .05), (0.8, .10), (0.9, .10), (0.9, .15), (1.0, .15)]}
    rows = []
    for cond, pts in P.items():
        for p0, r in pts:
            kw = C | dict(p0=p0, r=r) | (dict(imax_cont=1.2) if cond == "held" else {})
            for pv, name in ((0, "int avg"), (1, "PWM 2.4"), (2, "PWM 4.0")):
                for m in ("sat", "fb"):
                    _, st = fx.simulate(pv=pv, method=m, ks=0.2, **kw)
                    rows.append([cond, p0, r, name, m, st["f min [Hz]"], st["UFLS shed [GW]"], st["pole slips"], st["saturations"]])
                    print(rows[-1], flush=True)
    pd.DataFrame(rows, columns=["cond", "P0", "r", "model", "method", "f min", "UFLS", "turns", "saturations"]).to_csv("check4_boundary.csv", index=False)

def pwmsens():
    """Boundary point P0 0.8, r 15 %, limit 1.0 pu after 10 s: carrier phase at the trip and dead time.
    The grid model sees the trip at its next 1.024 ms update, so the trip is moved by whole updates. The 4 kHz
    carrier repeats every 250 us, so each update moves its phase at the trip by 24 us.
    Dead time is a module constant of gfm_fixed, so each setting runs in its own process."""
    import subprocess
    if len(sys.argv) < 4:
        for nd in (100, 0):
            subprocess.run([sys.executable, __file__, sys.argv[1], "pwmsens", str(nd)], check=True)
        d = pd.concat([pd.read_csv(f"check7_pwm_nd{nd}.csv") for nd in (100, 0)])
        d.to_csv("check7_pwm_sens.csv", index=False); print(d.to_string(index=False)); return
    import gfm_fixed as fx
    nd = int(sys.argv[3]); fx.ND = nd
    C = dict(H=3.3, D=2.0, K=0.3, Tg=3.0, trip=3.3/80, cap=1.0/80, p0=0.8, r=0.15)
    rows = []
    for pv, name in ((1, "PWM 2.4"), (2, "PWM 4.0")):
        for n in (0, 2, 4, 6, 8, 10):
            tt = 1.0 + n * 1.024e-3
            for m in ("sat", "fb"):
                _, st = fx.simulate(pv=pv, method=m, ks=0.2, t_trip=tt, **C)
                rows.append([nd, name, n * 24 % 250, m, st["f min [Hz]"], st["UFLS shed [GW]"], st["pole slips"]]); print(rows[-1], flush=True)
    pd.DataFrame(rows, columns=["dead ticks", "model", "carrier phase shift [us]", "method", "f min", "UFLS", "turns"]).to_csv(f"check7_pwm_nd{nd}.csv", index=False)

{"cut": cut, "ess": ess, "multi": multi, "boundary": boundary, "pwmsens": pwmsens}[sys.argv[2]]()
