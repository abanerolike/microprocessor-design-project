"""Several GFM groups on one grid (analysis only). Each group is the 2b device model with its own
P0, grid impedance and share r; the groups meet only through the grid frequency (common 1.024 ms update)."""
import numpy as np
from numba import njit
import gfm_model as m
import gfm_discrete as q

TS, WB = q.TS, q.WB


@njit(fastmath=False)
def run_multi(C, RR, P, meth, n, pg0, tab, nslow, H, D, R, K, Tg, cap, trip, t_trip, ufls_on):
    G = C.shape[0]
    x, pm, shed = RR[0, 4].real, RR[0, 5].real, 0.0
    psum = np.zeros(G)
    armed = np.ones(tab.shape[0]); timers = np.zeros(tab.shape[0])
    fmin = 60.0
    dmin = np.zeros(G); dmax = np.zeros(G); tlim = np.zeros(G); i1max = np.zeros(G)
    for j in range(G):
        dmin[j] = (RR[j, 2] - RR[j, 3]).real; dmax[j] = dmin[j]
    thg = RR[0, 3].real
    for k in range(n):
        t = k * TS
        vg = np.exp(1j * thg)
        for j in range(G):
            (xl1, r1, bc, xl2, r2, kpi, kii, kpv, kiv, wc1, wc2, dp, dq, _H, _D, _R, _K, _Tg, _cap,
             xg, rg, r, p0, _trip, _tt, imax0, imax_cont, t_short, ks, kvi, ith, xr) = P[j]
            i1, vc, i2, i1f, vcf, i2f, uv, ui = C[j]
            pf, qf, th = RR[j, 0].real, RR[j, 1].real, RR[j, 2].real
            xl2t, r2t = xl2 + xg, r2 + rg
            a1, ac, a2 = TS * WB / xl1, TS * WB / bc, TS * WB / xl2t
            af1, af2 = 1 - np.exp(-wc1 * TS), 1 - np.exp(-wc2 * TS)
            rot = np.exp(-1j * th)
            w = 1 + dp * (p0 - pf)
            vref = (1 - dq * qf) + 0j
            ip = kpv * (vref - vcf)
            ff = 1j * w * bc * vcf + i2f
            iraw = ip + uv + ff
            imax = imax0 if t < t_trip + t_short else imax_cont
            mag = abs(iraw)
            ilim = iraw * min(1.0, imax / max(mag, 1e-9))
            wth = w - ks * max(mag - imax, 0.0) if meth == 1 else w
            v1 = (vcf + kpi * (ilim - i1f) + ui + 1j * w * xl1 * i1f) / rot
            pgrid = (vg * np.conj(i2)).real
            if t >= t_trip:
                d = th - thg
                dmin[j] = min(dmin[j], d); dmax[j] = max(dmax[j], d)
                i1max[j] = max(i1max[j], abs(i1))
                if mag > imax:
                    tlim[j] += TS
            i1n = i1 + a1 * (v1 - vc - r1 * i1 - 1j * xl1 * i1)
            vcn = vc + ac * (i1n - i2 - 1j * bc * vc)
            i2n = i2 + a2 * (vcn - vg - r2t * i2 - 1j * xl2t * i2)
            uv += TS * (kiv * (vref - vcf) + kiv / kpv * (ilim - iraw))
            ui += TS * kii * (ilim - i1f)
            th += TS * WB * (wth - 1)
            sp = vcf * np.conj(i2f)
            i1f += af1 * (i1 * rot - i1f)
            vcf += af1 * (vc * rot - vcf)
            i2f += af1 * (i2 * rot - i2f)
            pf += af2 * (sp.real - pf)
            qf += af2 * (sp.imag - qf)
            C[j, 0], C[j, 1], C[j, 2], C[j, 3], C[j, 4], C[j, 5], C[j, 6], C[j, 7] = i1n, vcn, i2n, i1f, vcf, i2f, uv, ui
            RR[j, 0], RR[j, 1], RR[j, 2] = pf, qf, th
            psum[j] += pgrid
        if t >= t_trip:
            fmin = min(fmin, 60 * (1 + x))
        thg += TS * WB * x
        if (k + 1) % nslow == 0:
            tr = trip if t >= t_trip else 0.0
            pg = 0.0
            for j in range(G):
                pg += P[j, 21] * (psum[j] / nslow - pg0[j])
                psum[j] = 0.0
            dx = (pm - tr - D * x + pg + shed) / (2 * H)
            dpm = (-K / R * x - pm) / Tg
            if pm >= cap and dpm > 0:
                dpm = 0.0
            x += nslow * TS * dx
            pm += nslow * TS * dpm
        if ufls_on and (k + 1) % 1024 == 0:
            fe = 60 * (1 + x)
            for i in range(tab.shape[0]):
                if armed[i] > 0:
                    timers[i] = timers[i] + 1024 * TS if fe < tab[i, 0] else 0.0
                    if timers[i] >= tab[i, 1] - 1e-9:
                        shed += tab[i, 2]; armed[i] = 0.0
    return fmin, shed * 80, (dmax - dmin) // (2 * np.pi), tlim, i1max


def simulate(groups, method="sat", t_end=20.0, **kw):
    """groups: list of dicts (p0, r, xg, rg ...) over the common settings kw."""
    C, RR, P, PG = [], [], [], []
    for gj in groups:
        g = m.GRID | kw | gj
        y, _ = m.settle(g)
        s = m.unpack(y)
        c = np.array([s[k] for k in m.C_NAMES]); rr = np.array([s[k] for k in m.R_NAMES])
        p0 = q.params(g | dict(t_trip=1e9, method="sat"))
        c, rr, _, _ = q.run(c, rr, p0, 0, 1_000_000, 0.0, False, False, 1_000_000, q.UFLS, 1, 0)
        C.append(c); RR.append(rr); P.append(q.params(g)); PG.append((np.exp(1j * rr[3]) * np.conj(c[2])).real)
    g = m.GRID | kw
    RR = np.array(RR); RR[:, 3] = RR[0, 3]          # one grid angle (all settle at 60 Hz from the same start)
    cap = np.inf if g["cap"] is None else g["cap"]
    return run_multi(np.array(C), RR.astype(np.complex128), np.array(P), q.METHOD[method], int(round(t_end / TS)),
                     np.array(PG), q.UFLS, 1024, g["H"], g["D"], g["R"], g["K"], g["Tg"], cap, g["trip"],
                     g["t_trip"], g["ufls"])
