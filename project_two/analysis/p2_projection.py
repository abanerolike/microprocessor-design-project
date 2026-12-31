"""Power-difference feedback against excess-current feedback in the repo's discrete model.
With a circular limiter  dP = |v| cos(phi) * (|i_raw| - Imax),  phi = angle between v and i_raw.
The model file is read and patched in memory, the repo is not changed.
Run:  python p2_projection.py <path to project_two/python>     writes check10_projection.csv
Limited time and the projection count every 1 us step after the trip with |i_raw| above the limit.
"""
import csv, sys, types
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
src = open(sys.argv[1] + "/gfm_discrete.py", encoding="utf-8").read()

def patch(old, new):
    global src
    assert src.count(old) == 1, old
    src = src.replace(old, new)

patch('"vi": 2}', '"vi": 2, "pd": 3}')
patch("@njit(fastmath=False)", "@njit(fastmath=False, nogil=True)")
patch("        wth = w - ks * max(mag - imax, 0.0) if meth == 1 else w\n", """        ex = max(mag - imax, 0.0)
        dpw = (vcf * np.conj(iraw - ilim)).real
        proj = (vcf * np.conj(iraw)).real / max(mag, 1e-9)
        wth = w - ks * (ex if meth == 1 else dpw if meth == 3 else 0.0)
        if t >= t_trip:
            fmax = max(fmax, 60 * (1 + x))
            if ex > 0:
                qn += 1; qs += proj; qlo = min(qlo, proj); qhi = max(qhi, proj)
                qe = max(qe, abs(dpw - proj * ex))
""")
patch("    for k in range(n):\n", "    fmax, qn, qs, qlo, qhi, qe = 60.0, 0, 0.0, 1e9, -1e9, 0.0\n    for k in range(n):\n")
patch("// (2 * np.pi), omax])", "// (2 * np.pi), omax, fmax, qn * TS, qs / max(qn, 1), qlo, qhi, qe])")
patch('"max over Imax(t) [pu]"]', '"max over Imax(t) [pu]", "f max [Hz]", "limited [s]", "proj mean", "proj min", "proj max", "identity error"]')
q = types.ModuleType("gfm_patched"); q.__file__ = "gfm_patched"
exec(compile(src, "gfm_patched", "exec"), q.__dict__)
lock, settle = Lock(), q.m.settle              # LSODA in SciPy must not run in two threads at once
def one_at_a_time(g):
    with lock:
        return settle(g)
q.m.settle = one_at_a_time

def go(z):
    m, p0, r, lost = z
    st = q.simulate(nslow=1024, rec_every=100000, method=m, p0=p0, r=r, trip=lost / 80, ks=0.2,
                    H=3.3, D=2.0, K=0.3, Tg=3.0, cap=1.0 / 80)[1]
    return dict(method=m, P0=p0, r=r) | {"generation lost [GW]": lost} | {k: float(v) for k, v in st.items()}

P, S = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), (0.02, 0.05, 0.10, 0.15, 0.20)
cases = [(m, p, r, 3.3) for p in P for r in S for m in ("fb", "pd")] + [("pd", -p, r, -3.3) for p in P for r in S]
go(cases[0])                                   # compile once before the threads start
with ThreadPoolExecutor() as e:
    rows = list(e.map(go, cases))
for d in rows:
    d["limiter acted"] = int(d["limited [s]"] > 0)
    if not d["limiter acted"]:              # no step above the limit, so the projection has no value
        d.update({k: "" for k in ("proj mean", "proj min", "proj max", "identity error")})
with open("check10_projection.csv", "w", newline="") as f:
    w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
print(len(rows), "runs,", sum(d["limiter acted"] for d in rows), "with the limiter acting")
