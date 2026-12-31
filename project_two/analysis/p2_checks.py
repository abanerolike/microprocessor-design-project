"""P2 extra checks (2, 3, 4). Uses the repo's discrete model without changing it.
Run:  python p2_checks.py <path to project_two/python> phases|map|mapspec|spec
"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, sys.argv[1])
import gfm_discrete as q
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

B = dict(H=3.3, D=2.0, K=0.3, Tg=3.0, trip=3.3/80, cap=1.0/80, r=0.10, p0=0.9)
HELD = B | dict(imax_cont=1.2)
REC = 64                                  # one record row every 64 us
def run(meth="sat", **kw):
    rec, st = q.simulate(nslow=1024, rec_every=REC, method=meth, ks=0.2, **kw)
    return np.asarray(rec), st            # cols: t, f, |i1|, |iraw|, imax, dP_GW, dtheta, shed_GW

def phases():                              # check 2
    rows, R = [], {}
    for name, kw, m in [("no limit", HELD | dict(imax=10.0, imax_cont=10.0), "sat"), ("FB", HELD, "fb"),
                        ("GFM share 0 (r=0)", HELD | dict(r=0.0), "sat"), ("SAT", HELD, "sat")]:
        R[name], st = run(m, **kw); rows.append([name, st["f min [Hz]"], st["UFLS shed [GW]"]])
    print(pd.DataFrame(rows, columns=["case", "f min [Hz]", "UFLS [GW]"]).to_string(index=False))
    s, f = R["SAT"], R["FB"]; t = s[:, 0] - 1.0
    t_lim = t[np.argmax(s[:, 3] > s[:, 4])]; t_div = t[np.argmax(abs(s[:, 1] - f[:, 1]) > 1e-3)]
    print(f"limit first reached {t_lim:.3f} s after trip, SAT/FB differ by >1 mHz from {t_div:.3f} s")
    fig, ax = plt.subplots(2, 1, sharex=True, figsize=(7, 5))
    for n, a in R.items():
        ax[0].plot(a[:, 0], a[:, 1], label=n); ax[1].plot(a[:, 0], a[:, 2], label=n)
    for x in (1.0, 1.0 + t_lim, 1.0 + t_div):
        for a in ax: a.axvline(x, color="gray", ls=":")
    ax[0].set_ylabel("f [Hz]"); ax[1].set_ylabel("|i1| [pu]"); ax[1].set_xlabel("t [s]"); ax[0].legend(fontsize=8)
    fig.savefig("check2_phases.png", dpi=150, bbox_inches="tight"); print("saved check2_phases.png")

def map_(base=None):                      # check 3 (base=B: limit drops to 1.0 pu 10 s after the trip)
    base = base or HELD
    rows = []
    for p0 in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        for r in (0.02, 0.05, 0.10, 0.15, 0.20):
            o = {m: run(m, **(base | dict(p0=p0, r=r))) for m in ("sat", "fb")}
            lim = {m: (o[m][0][:, 3] > o[m][0][:, 4]).sum() * REC * 1e-6 for m in o}
            rows.append([p0, r, lim["sat"], lim["fb"], o["sat"][1]["f min [Hz]"], o["fb"][1]["f min [Hz]"],
                         o["sat"][1]["UFLS shed [GW]"], o["fb"][1]["UFLS shed [GW]"], o["sat"][1]["pole slips"], o["fb"][1]["pole slips"]])
            print(rows[-1])
    d = pd.DataFrame(rows, columns=["P0", "r", "limit time SAT [s]", "limit time FB [s]", "f min SAT", "f min FB",
                                    "UFLS SAT", "UFLS FB", "turns SAT", "turns FB"])
    d["df min FB-SAT [Hz]"] = d["f min FB"] - d["f min SAT"]
    out = "check3_map.csv" if base is HELD else "check3_map_spec.csv"
    d.to_csv(out, index=False); print("saved", out)

def spec():                                # check 4 (limit 1.2 -> 1.0 pu 10 s after the trip)
    for m in ("sat", "fb"):
        a, st = run(m, **B); t = a[:, 0]; post = t >= 11.0
        over = (a[post, 2] > a[post, 4] * 1.005).sum() * REC * 1e-6
        print(f"{m}: max |i1| before {a[~post, 2].max():.4f} / after {a[post, 2].max():.4f} pu, "
              f"time over 1.0 pu +0.5 % after switch {over*1e3:.1f} ms, f min after switch {a[post, 1].min():.4f} Hz, "
              f"overall f min {st['f min [Hz]']:.4f} Hz")

{"phases": phases, "map": map_, "mapspec": lambda: map_(B), "spec": spec}[sys.argv[2]]()
