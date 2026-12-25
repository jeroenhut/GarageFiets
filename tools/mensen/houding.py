"""Zithouding op de racefiets: van een staand lichaam (mens.py) naar de stand waarin renner.js het in de app beweegt.

Maten in meters in het stelsel van de fiets (web3d/rider.js): achterwiel op de grond bij 0, vooruit = -z, links = -x.
Beide benen staan in dezelfde middenstand (pedaal naar voren). De app buigt van daaruit hooguit 45 graden bij.
"""

import numpy as np
from scipy.optimize import least_squares

from .mens import assen, rot

# heup, enkel (pedaal vooruit), schouder en hand; voor de rechterkant, links is gespiegeld
MAAT = {
    "man": {
        "heup": (0.096, 1.052, -0.216),
        "enkel": (0.111, 0.404, -0.462),
        "schouder": (0.186, 1.352, -0.612),
        "hand": (0.2, 0.956, -0.883),
        "hoofd": (0.0, 1.462, -0.768),
        "elleboog": (0.42, -0.62, 0.62),
    },
    "vrouw": {
        "heup": (0.096, 1.048, -0.224),
        "enkel": (0.112, 0.398, -0.468),
        "schouder": (0.166, 1.318, -0.6),
        "hand": (0.2, 0.956, -0.883),
        "hoofd": (0.0, 1.425, -0.752),
        "elleboog": (0.4, -0.62, 0.62),
    },
}


def knik(A, C, a, b, pool):
    """Middelste gewricht van een twee-staafs keten."""
    AC = np.subtract(C, A)
    d = min(np.linalg.norm(AC), a + b - 1e-3)
    u = AC / np.linalg.norm(AC)
    x = (a * a - b * b + d * d) / (2 * d)
    p = np.array(pool, float)
    p -= u * (p @ u)
    return A + u * x + p / np.linalg.norm(p) * np.sqrt(max(0, a * a - x * x))


def zit(L, soort):
    """-> {bot: (R, kop, nieuwe kop)} voor mens.zet, en de gewrichten in de nieuwe stand."""
    m = MAAT[soort]
    kop, eind = L.kop, L.eind
    M, g = {}, {}
    vast = lambda b, R, plek: M.__setitem__(b, (R, kop[b], np.asarray(plek, float)))
    waar = lambda b, p: M[b][0] @ (p - M[b][1]) + M[b][2]

    # --- romp: bekken kantelt naar voren, de rug buigt geleidelijk verder
    keten = ["spine05", "spine04", "spine03", "spine02", "spine01"]
    heup0 = (kop["upperleg01.L"] + kop["upperleg01.R"]) / 2
    heup1 = np.array([0, m["heup"][1], m["heup"][2]])
    schouder0 = (kop["upperarm01.L"] + kop["upperarm01.R"]) / 2
    doel = np.array([0, m["schouder"][1], m["schouder"][2]])
    knieval = np.array([0.0, 0.16, 0.36, 0.64, 1.0])  # hoeveel van de buiging er in elk wervelstuk zit

    def rug(p):
        begin, buig, rek = p
        Rs = [rot([1, 0, 0], -(begin + buig * k)) for k in (-0.12, *knieval)]
        S = lambda R: R @ np.diag([1, rek, 1.0])
        uit = {"root": (S(Rs[0]), heup0, heup1)}
        plek, R, a = heup1, S(Rs[0]), heup0
        for b, Rb in zip(keten, Rs[1:]):
            plek = R @ (kop[b] - a) + plek
            R, a = S(Rb), kop[b]
            uit[b] = (R, a, plek)
        return uit

    def fout(p):
        u = rug(p)
        R, a, t = u["spine01"]
        return [*(10 * (R @ (schouder0 - a) + t - doel)[1:]), 0.04 * (p[1] - 0.62), 0.6 * (p[2] - 1.02)]

    p = least_squares(fout, [0.55, 0.62, 1.0]).x
    M.update(rug(p))
    for k in "LR":
        vast(f"pelvis.{k}", M["root"][0], waar("root", kop[f"pelvis.{k}"]))
    borst = M["spine01"][0]

    # --- nek en hoofd: het hoofd kijkt vooruit
    nek = ["neck01", "neck02", "neck03"]
    a0 = waar("spine01", kop["neck01"])
    hoofd = np.array(m["hoofd"], float)
    L0 = kop["head"] - kop["neck01"]
    Rn = assen(hoofd - a0, np.array([1.0, 0, 0])) @ assen(L0, np.array([1.0, 0, 0])).T
    rek = np.linalg.norm(hoofd - a0) / np.linalg.norm(L0)
    u = L0 / np.linalg.norm(L0)
    Rn = Rn @ (np.eye(3) + (rek - 1) * np.outer(u, u))
    for b in nek:
        vast(b, Rn, Rn @ (kop[b] - kop["neck01"]) + a0)
    vast("head", rot([1, 0, 0], np.radians(3)), hoofd)

    for k, s in (("L", -1), ("R", 1)):
        spiegel = np.array([s, 1, 1.0])
        # --- schouder: sleutelbeen en schouderblad draaien naar voren
        sch = np.array(m["schouder"]) * spiegel
        c0 = waar("spine01", kop[f"clavicle.{k}"])
        van, naar = borst @ (kop[f"upperarm01.{k}"] - kop[f"clavicle.{k}"]), sch - c0
        as_ = np.cross(van, naar)
        h = np.arctan2(np.linalg.norm(as_), van @ naar)
        for b, deel in ((f"clavicle.{k}", 0.55), (f"shoulder01.{k}", 1.0)):
            R = rot(as_, h * deel) @ borst
            ou = "spine01" if b.startswith("cl") else f"clavicle.{k}"
            vast(b, R, waar(ou, kop[b]))
        # --- arm
        hand = np.array(m["hand"]) * spiegel
        s0, e0, w0 = kop[f"upperarm01.{k}"], kop[f"lowerarm01.{k}"], kop[f"wrist.{k}"]
        a_, b_ = np.linalg.norm(e0 - s0) * 1.07, np.linalg.norm(w0 - e0)
        pols = hand + np.array([0.003 * s, 0.013, 0.001])
        ell = knik(sch, pols, a_, b_, np.array(m["elleboog"]) * spiegel)
        n0, n1 = np.cross(e0 - s0, w0 - e0), np.cross(ell - sch, pols - ell)
        for bs, p0, p1, d0, d1 in (
            ((f"upperarm01.{k}", f"upperarm02.{k}"), s0, sch, e0 - s0, ell - sch),
            ((f"lowerarm01.{k}", f"lowerarm02.{k}", f"wrist.{k}"), e0, ell, w0 - e0, pols - ell),
        ):
            R = assen(d1, n1) @ assen(d0, n0).T
            u = d0 / np.linalg.norm(d0)
            R = R @ (np.eye(3) + (np.linalg.norm(d1) / np.linalg.norm(d0) - 1) * np.outer(u, u))
            for b in bs:
                vast(b, R, R @ (kop[b] - p0) + p1)
        g[f"arm.{k}"] = (sch, ell, pols)
        # --- been
        he = np.array(m["heup"]) * spiegel
        en = np.array(m["enkel"]) * spiegel
        h0, k0, v0 = kop[f"upperleg01.{k}"], kop[f"lowerleg01.{k}"], kop[f"foot.{k}"]
        a_, b_ = np.linalg.norm(k0 - h0), np.linalg.norm(v0 - k0)
        kn = knik(he, en, a_, b_, (0.034 * s, 0.23, -1))
        n0 = np.array([1.0, 0, 0])
        n1 = np.cross(en - kn, kn - he)
        n1 = n1 * np.sign(n1[0])
        for bs, p0, p1, d0, d1 in (
            ((f"upperleg01.{k}", f"upperleg02.{k}"), h0, he, k0 - h0, kn - he),
            ((f"lowerleg01.{k}", f"lowerleg02.{k}"), k0, kn, v0 - k0, en - kn),
        ):
            R = assen(d1, n1) @ assen(d0, n0).T
            for b in bs:
                vast(b, R, R @ (kop[b] - p0) + p1)
        # voet: de schoen helt licht omlaag; de tenen wijzen vooruit
        t0 = eind[f"foot.{k}"] - v0
        t0 = np.array([0, t0[1], t0[2]])
        t1 = np.array([0, -0.62, -0.78])
        R = assen(t1, np.array([1.0, 0, 0])) @ assen(t0, np.array([1.0, 0, 0])).T
        vast(f"foot.{k}", R, en)
        g[f"been.{k}"] = (he, kn, en)
    g["hoofd"], g["nek"] = hoofd, a0
    return M, g
