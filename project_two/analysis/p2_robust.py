"""Do the results hold when the gain, the damping, the governor or the battery changes?
Run:  python p2_robust.py <path to project_two/python> eigen|gain|output|damping|governor|battery|events
  eigen     check16_eigen.csv          modes of FB at a steady point on the limit, against the gain ks
  gain      check17_gain_time.csv      base case, limit held: angle ripple and load shedding against ks
            check18_gain_points.csv    FB with ks 0.2 and 0.3 at the 31 limited points, 60 s
  output    check19_output.csv         why the FB output is lower than before the trip (P0 1.0 pu, 59.004 Hz)
  damping   check20_damping.csv        30 points with load damping D 2, 1.5 and 1
  governor  check21_governor_cap.csv   governor output cut exactly at its limit, against the model (30 points, spec)
            check22_reserve.csv        governor reserve 1 to 3.3 GW at P0 1.0 pu, 60 s
  battery   check23_battery.csv        discharge limit 1.0 pu with the charge limit at 0.5 and 1.0 pu, 30 points, spec
  events    check24_events.csv         times of the first limit, power reversal, load shedding and full turn
            check25_over_limit.csv     base case FB: intervals with |i1| over 1.005 pu after the change to 1.0 pu
gfm_discrete.py and gfm_ext.py are only read. Runs take 20 s of model time where nothing else is given.
"""
import csv, os, sys, types
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import numpy as np
from scipy.optimize import root
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [sys.argv[1], HERE]
import gfm_model as gm

lock, settle = Lock(), gm.settle               # LSODA in SciPy must not run in two threads at once
def one_at_a_time(g):
    with lock:
        return settle(g)
gm.settle = one_at_a_time

def load(path, old="", new=""):
    """The model in a form that runs in threads, with one line changed if old is given."""
    src = open(path, encoding="utf-8").read()
    for a, b in (("@njit(fastmath=False)", "@njit(fastmath=False, nogil=True)"), (old, new)):
        if a:
            assert src.count(a) == 1
            src = src.replace(a, b)
    q = types.ModuleType("model"); q.__file__ = "model"
    exec(compile(src, "model", "exec"), q.__dict__)
    return q

def each(f, cases):
    first = f(cases[0])                        # compile once before the threads start
    with ThreadPoolExecutor(8) as e:
        return [first, *e.map(f, cases[1:])]

def save(name, rows):
    with open(name, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
    print(name, len(rows), "rows")

P, S = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), (0.02, 0.05, 0.10, 0.15, 0.20)
GRID = [(p, r) for p in P for r in S]
HELD = [(p, 0.02) for p in P] + [(p, 0.05) for p in (0.8, 0.9, 1.0)] + [(0.9, 0.10), (1.0, 0.10), (1.0, 0.15), (1.0, 0.20)]
SPEC = HELD + [(0.6, 0.05), (0.7, 0.05), (0.8, 0.10), (0.9, 0.15), (0.9, 0.20)]
LIMITED = [("held", *z) for z in sorted(HELD)] + [("spec", *z) for z in sorted(SPEC)]
ENGINE = sys.argv[1] + "/gfm_discrete.py"

def sim(q, limit, method, p0, r, t_end=20.0, every=1024, ks=0.2, cap=1.0, **k):
    return q.simulate(t_end, rec_every=every, nslow=1024, method=method, p0=p0, r=r, ks=ks, trip=3.3 / 80, cap=cap / 80,
                      imax=1.2, imax_cont=1.2 if limit == "held" else 1.0, **k)[0]

def result(rec):
    return {"f min [Hz]": rec[:, 1].min(), "UFLS [GW]": rec[-1, 7], "turns": int(np.ptp(rec[:, 6]) // (2 * np.pi))}

# ---- steady points of FB on the limit, at a fixed grid frequency 60(1 + x)
def rates(v, g, x):
    """19 real states in a frame that turns with the grid: 8 complex states, pf, qf and the angle to the grid."""
    y = np.r_[v, 0.0, x, 0.0]
    d = gm.rhs(2.0, y, g, 0.0, 0.0, False)
    turn = -1j * gm.WB * x * (y[:6:2] + 1j * y[1:6:2])
    d[:6:2] += turn.real
    d[1:6:2] += turn.imag
    d[18] -= gm.WB * x
    return d[:19]

def solve(g, x, v):
    v = root(rates, v, args=(g, x), method="hybr", tol=1e-12).x
    c = gm.control(gm.unpack(np.r_[v, 0.0, x, 0.0]), g, 2.0)
    over = abs(c["i_raw"]) - g["imax"]
    return v, over, np.abs(rates(v, g, x)).max() < 1e-7 and over > 0 and abs(v[18]) < 1

def steady(p0, f, imax, ks):
    """Follow the steady point from 60 Hz down to f. It starts at the limit before the trip: P0 1.0 pu needs 1.007 pu."""
    g = gm.GRID | dict(p0=p0, imax=imax, method="fb", ks=ks)
    y, _ = gm.settle(g | dict(imax=1.2))
    v = np.r_[y[:18], y[18] - y[19]]
    for ff in np.linspace(60, f, 400)[1:]:
        v, over, ok = solve(g, ff / 60 - 1, v)
    return v, over, ok

def eigen():
    rows = []
    for f, imax, wc2 in ((59.8, 1.2, 100.0), (59.4, 1.0, 100.0), (59.8, 1.2, 20.0), (59.8, 1.2, 1000.0)):
        gm.DEV["wc2"], x, found = wc2, f / 60 - 1, {}
        for k0 in (0.2, 0.3, 0.5, 0.21, 0.19, 0.45, 0.1):          # the solver does not find the point from every ks
            v0, _, ok = steady(0.9, f, imax, k0)
            if ok:
                break
        assert ok
        for path in (np.arange(k0, 1.0001, 0.01), np.arange(k0, 0.0299, -0.01)):
            v = v0
            for ks in path:
                g = gm.GRID | dict(p0=0.9, imax=imax, method="fb", ks=ks)
                u, over, ok = solve(g, x, v)
                if not ok:
                    continue
                v = u
                J = np.array([(rates(v + e, g, x) - rates(v - e, g, x)) / 2e-6 for e in 1e-6 * np.eye(19)]).T
                w = np.linalg.eigvals(J)
                w = max(w[w.imag > 1], key=lambda z: z.real)
                found[round(ks, 2)] = {"f [Hz]": f, "limit [pu]": imax, "power filter [rad/s]": wc2, "ks": round(ks, 2),
                                       "real part [1/s]": w.real, "mode [Hz]": w.imag / 2 / np.pi,
                                       "damping ratio": -w.real / abs(w), "excess current [pu]": over}
        a = [found[k] for k in sorted(found)]
        re = [d["real part [1/s]"] for d in a]
        cross = [round(float(a[i]["ks"] - re[i] * (a[i + 1]["ks"] - a[i]["ks"]) / (re[i + 1] - re[i])), 3)
                 for i in range(len(a) - 1) if re[i] * re[i + 1] < 0]
        print(f"{f} Hz, limit {imax} pu, power filter {wc2:g} rad/s: sign of the real part changes at ks", cross)
        rows += a
    gm.DEV["wc2"] = 100.0
    save("check16_eigen.csv", rows)

def gain():
    q = load(ENGINE)
    def ripple(ks):
        rec = sim(q, "held", "fb", 0.9, 0.1, every=8, ks=ks)
        t, a, last = rec[:, 0], np.degrees(rec[:, 6]), rec[rec[:, 3] > rec[:, 4], 0][-1]
        d = {"ks": ks}
        for lo, hi in ((2.0, 2.5), (2.5, 3.0), (3.0, 3.5)):
            d[f"angle range {lo}-{hi} s [deg]"] = np.ptp(a[(t >= lo) & (t < hi)])
        return d | {"limit last reached [s]": last, "angle range in the next 0.5 s [deg]": np.ptp(a[(t >= last) & (t < last + 0.5)]),
                    "UFLS [GW]": rec[-1, 7]}
    save("check17_gain_time.csv", each(ripple, [0.05, 0.1, 0.2, 0.3, 0.5, 0.55, 0.7, 1.0]))
    def point(z):
        ks, limit, p0, r = z
        rec = sim(q, limit, "fb", p0, r, 60.0, ks=ks)
        shed = rec[:, 7] > 0
        return {"ks": ks, "limit": limit, "P0": p0, "r": r} | result(rec) | {"first UFLS [s]": rec[shed, 0][0] if shed.any() else ""}
    rows = each(point, [(ks, *z) for ks in (0.2, 0.3) for z in LIMITED])
    n = len(LIMITED)
    for l in ("held", "spec"):
        d = [1e3 * (b["f min [Hz]"] - a["f min [Hz]"]) for a, b in zip(rows[:n], rows[n:]) if a["limit"] == l]
        print(f"{l}: lowest frequency with ks 0.3 minus 0.2: {min(d):.2f} to {max(d):.2f} mHz")
    print("slips:", sum(d["turns"] > 0 for d in rows), "| load shed:", [(d["ks"], d["limit"], d["P0"], d["r"]) for d in rows if d["UFLS [GW]"] > 0])
    save("check18_gain_points.csv", rows)

def output():
    rows = []
    for name, f, imax, ks in (("before the trip", 60.0, 1.2, 0.2), ("FB at 60 s", 59.004, 1.0, 0.2), ("FB at 60 s", 59.004, 1.0, 0.3)):
        v, over, ok = steady(1.0, f, imax, ks)
        assert ok or f == 60
        s = gm.unpack(np.r_[v, 0.0, f / 60 - 1, 0.0])
        rows.append({"point": name, "f [Hz]": f, "limit [pu]": imax, "ks": ks, "excess current [pu]": max(over, 0.0),
                     "capacitor voltage [pu]": abs(s["vc"]), "power at the capacitor [pu]": (s["vc"] * np.conj(s["i1"])).real,
                     "power to the grid [pu]": s["i2"].real})
        print(name, "ks", ks, *(f"| {k} {rows[-1][k]:.4f}" for k in list(rows[-1])[4:]))
    save("check19_output.csv", rows)

def damping():
    q = load(ENGINE)
    def go(z):
        D, limit, method, p0, r = z
        return {"D": D, "limit": limit, "method": method, "P0": p0, "r": r} | result(sim(q, limit, method, p0, r, D=D))
    rows = each(go, [(D, l, m, *z) for D in (2.0, 1.5, 1.0) for l in ("held", "spec") for m in ("sat", "fb") for z in GRID])
    for D in (2.0, 1.5, 1.0):
        for l in ("held", "spec"):
            print(f"D {D} {l}:", *(f"{m} load shed {sum(d['UFLS [GW]'] > 0 for d in a)}, slips {sum(d['turns'] > 0 for d in a)};"
                  for m in ("sat", "fb") for a in [[d for d in rows if (d["D"], d["limit"], d["method"]) == (D, l, m)]]))
    save("check20_damping.csv", rows)

def governor():
    line = "                pm += nslow * TS * dpm\n"
    q, cut = load(ENGINE), load(ENGINE, line, line + "                pm = min(pm, cap)\n")
    def both(z):
        method, p0, r = z
        a, b = (result(sim(k, "spec", method, p0, r)) for k in (q, cut))
        return {"method": method, "P0": p0, "r": r} | a | {k + ", cut": x for k, x in b.items()} | \
               {"difference [mHz]": 1e3 * (b["f min [Hz]"] - a["f min [Hz]"])}
    rows = each(both, [(m, *z) for m in ("sat", "fb") for z in GRID])
    for m in ("sat", "fb"):
        print(m, "largest difference", round(max(abs(d["difference [mHz]"]) for d in rows if d["method"] == m), 3), "mHz")
    print("same load shedding and turns:", all(d[k] == d[k + ", cut"] for d in rows for k in ("UFLS [GW]", "turns")))
    save("check21_governor_cap.csv", rows)
    def reserve(z):
        cap, method, r = z
        return {"reserve [GW]": cap, "method": method, "P0": 1.0, "r": r} | result(sim(q, "spec", method, 1.0, r, 60.0, cap=cap))
    rows = each(reserve, [(c, m, r) for c in (1.0, 1.5, 2.0, 2.5, 3.3) for m in ("sat", "fb") for r in S])
    for c in (1.0, 1.5, 2.0, 2.5, 3.3):
        for m in ("sat", "fb"):
            a = [d for d in rows if (d["reserve [GW]"], d["method"]) == (c, m)]
            print(f"reserve {c} GW, {m}: load shed {sum(d['UFLS [GW]'] > 0 for d in a)}/5, lowest {min(d['f min [Hz]'] for d in a):.3f} Hz")
    save("check22_reserve.csv", rows)

def battery():
    q = load(HERE + "/gfm_ext.py")
    K = ["f min [Hz]", "UFLS shed [GW]", "trip time [s]", "trip cause", "first limit [s]"]
    def go(z):
        charge, method, p0, r = z                                  # dc: on, Hdc, Rb, Vb, charge, discharge, over, under, modulation
        st = q.simulate(nslow=1024, method=method, ks=0.2, p0=p0, r=r, trip=3.3 / 80, cap=1.0 / 80,
                        dc=[1, 0.01, 0.03, 1.05, charge, 1.0, 1.15, 0.85, 1.2])[1]
        return {"charge limit": charge, "discharge limit": 1.0, "method": method, "P0": p0, "r": r} | \
               {k: "" if "[s]" in k and st[k] > 100 else st[k] for k in K}
    rows = each(go, [(c, m, *z) for c in (0.5, 1.0) for m in ("sat", "fb") for z in GRID])
    for c in (0.5, 1.0):
        for m in ("sat", "fb"):
            a = [d for d in rows if (d["charge limit"], d["method"]) == (c, m)]
            off = [d for d in a if d["trip cause"]]
            print(f"charge limit {c} pu, {m}: under-voltage trips {sum(d['trip cause'] == -1 for d in off)} of {len(off)}, load shed",
                  f"{sum(d['UFLS shed [GW]'] > 0 for d in a)}, limit reached before the trip {sum(d['first limit [s]'] != '' for d in off)},",
                  f"trip at {min(d['trip time [s]'] for d in off):.3f} to {max(d['trip time [s]'] for d in off):.3f} s")
    save("check23_battery.csv", rows)

def events():
    q = load(ENGINE)
    pg = {p: gm.settle(gm.GRID | dict(p0=p))[1] for p in P}        # grid power before the trip, inverter pu
    def go(z):
        method, limit, p0, r = z
        rec = sim(q, limit, method, p0, r, every=16)
        t, a, grid = rec[:, 0], np.degrees(rec[:, 6]), pg[p0] + rec[:, 5] / 80 / r
        swing = np.maximum.accumulate(a) - np.minimum.accumulate(a)
        at = lambda hit: t[hit.argmax()] if hit.any() else ""
        return {"method": method, "limit": limit, "P0": p0, "r": r, "first limit [s]": at(rec[:, 3] > rec[:, 4]),
                "grid power below 0 [s]": at(grid < 0), "swing then [deg]": swing[(grid < 0).argmax()] if (grid < 0).any() else "",
                "swing 180 deg [s]": at(swing >= 180), "below 59 Hz [s]": at(rec[:, 1] < 59), "first UFLS [s]": at(rec[:, 7] > 0),
                "swing 360 deg [s]": at(swing >= 360), "lowest grid power [pu]": grid.min(), "largest output drop [GW]": -rec[:, 5].min()}
    rows = each(go, [("sat", *z) for z in LIMITED] + [("fb", "spec", *z) for z in GRID])
    a = [d for d in rows if d["method"] == "sat"]
    for k in ("first UFLS [s]", "swing 360 deg [s]"):
        print("sat: power reversal before", k, "by at least", round(min(d[k] - d["grid power below 0 [s]"] for d in a), 3), "s")
    print("sat: swing at the reversal", *(round(f(d["swing then [deg]"] for d in a), 1) for f in (min, max)), "deg, largest drop",
          round(max(d["largest output drop [GW]"] for d in a), 3), "GW")
    print("fb: lowest grid power", round(min(d["lowest grid power [pu]"] for d in rows if d["method"] == "fb"), 3), "pu")
    save("check24_events.csv", rows)
    rec = sim(q, "spec", "fb", 0.9, 0.1, 12.0, every=1)
    rec = rec[rec[:, 0] >= 11 - 5e-7]
    e = np.flatnonzero(np.diff(np.r_[0, rec[:, 2] > 1.005, 0]))
    rows = [{"from [ms after 11 s]": 1e-3 * i, "to [ms after 11 s]": 1e-3 * j, "length [ms]": 1e-3 * (j - i)} for i, j in zip(e[::2], e[1::2])]
    print("over 1.005 pu:", len(rows), "intervals,", round(sum(d["length [ms]"] for d in rows), 3), "ms in all")
    save("check25_over_limit.csv", rows)

{"eigen": eigen, "gain": gain, "output": output, "damping": damping, "governor": governor, "battery": battery, "events": events}[sys.argv[2]]()
