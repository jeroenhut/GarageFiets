"""Auto's, bussen en vrachtwagens voor het verkeer (15.5), zelf getekend: geen bestaand merk of model.

    python -m tools.voertuigen.maak [uitmap]

Elke carrosserie is de doorsnede van drie aanzichten (zij, boven, voor) met afgeronde randen, in een rooster van 2 cm. De
normalen komen uit dat gladde rooster, dus ook met weinig driehoeken loopt het licht er mooi overheen. Ruiten, lampen,
naden en grille worden langs een lijn uit de vlakken gesneden (snit.Net), zodat elke rand scherp is zonder textuur.
Stelsel: x = naar voren, y = omhoog, z = opzij. In het bestand: vooruit = +z, zoals packs/leven.
"""

import ctypes
import json
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates

from ..mensen.snit import Net

KLEUR = {  # kleur (sRGB), ruwheid, metaal
    "lak": ((1, 1, 1), 0.27, 0.12), "glas": ((0.035, 0.045, 0.055), 0.06, 0.3), "zwart": ((0.03, 0.03, 0.035), 0.75, 0),
    "rubber": ((0.045, 0.045, 0.048), 0.85, 0), "kunststof": ((0.09, 0.095, 0.105), 0.7, 0), "naad": ((0.05, 0.05, 0.055), 0.6, 0),
    "koplamp": ((0.86, 0.9, 0.95), 0.08, 0.2), "achterlicht": ((0.62, 0.03, 0.03), 0.15, 0.1), "knipper": ((0.85, 0.4, 0.05), 0.2, 0),
    "plaat": ((0.93, 0.72, 0.1), 0.5, 0), "velg": ((0.62, 0.64, 0.67), 0.3, 0.6), "chroom": ((0.75, 0.77, 0.8), 0.2, 0.7),
    "wit": ((0.9, 0.9, 0.89), 0.5, 0), "streep": ((0.09, 0.32, 0.5), 0.4, 0), "bord": ((0.95, 0.55, 0.1), 0.6, 0),
}  # fmt: skip
SOORT = list(KLEUR)
NR = {k: i for i, k in enumerate(SOORT)}


def lijn(punten, n=14):
    """Gesloten vloeiende lijn door de punten; een punt met een derde waarde 0 is een scherpe hoek."""
    P = np.array([p[:2] for p in punten], float)
    k = np.array([p[2] if len(p) > 2 else 1.0 for p in punten])
    uit = []
    m = len(P)
    for i in range(m):
        a, b, c, d = P[i - 1], P[i], P[(i + 1) % m], P[(i + 2) % m]
        l = np.linalg.norm(c - b)
        r1 = (c - a) * k[i] * 0.5 * min(1, l / max(1e-6, np.linalg.norm(b - a)))
        r2 = (d - b) * k[(i + 1) % m] * 0.5 * min(1, l / max(1e-6, np.linalg.norm(d - c)))
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        uit.append(
            (2 * t**3 - 3 * t**2 + 1) * b + (t**3 - 2 * t**2 + t) * r1 + (-2 * t**3 + 3 * t**2) * c + (t**3 - t**2) * r2
        )
    return np.concatenate(uit)


def vlakafstand(poly, X, Y):
    """Afstand tot een gesloten lijn, binnen negatief, op een regelmatig rooster (X langs as 0, Y langs as 1)."""
    x, y = np.meshgrid(X, Y, indexing="ij")
    return veelhoek(poly)(x.ravel(), y.ravel()).reshape(x.shape)


def zmax(*q, k=0.04):
    return k * np.logaddexp.reduce(np.broadcast_arrays(*[v / k for v in q]))


def zmin(*q, k=0.03):
    return -k * np.logaddexp.reduce(np.broadcast_arrays(*[-v / k for v in q]))


def tussen(x, xs, ys):
    from scipy.interpolate import PchipInterpolator

    o = np.argsort(xs)
    return PchipInterpolator(np.array(xs)[o], np.array(ys)[o], extrapolate=False)(np.clip(x, min(xs), max(xs)))


def rechthoek(u, v, u0, u1, v0, v1, r=0.02):
    """Afstand tot een afgeronde rechthoek, binnen negatief."""
    qx, qy = np.abs(u - (u0 + u1) / 2) - (u1 - u0) / 2 + r, np.abs(v - (v0 + v1) / 2) - (v1 - v0) / 2 + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def veelhoek(poly):
    """-> functie die de afstand tot een veelhoek geeft voor losse punten (binnen negatief)."""
    P = np.asarray(poly, float)
    Q = np.roll(P, -1, 0)

    def f(u, v):
        p = np.stack([u, v], 1)
        d = np.full(len(p), 9.0)
        binnen = np.zeros(len(p), bool)
        for a, b in zip(P, Q):
            e = b - a
            t = np.clip(((p - a) @ e) / (e @ e), 0, 1)
            d = np.minimum(d, np.linalg.norm(p - a - t[:, None] * e, axis=1))
            kruis = (a[1] > p[:, 1]) != (b[1] > p[:, 1])
            with np.errstate(divide="ignore", invalid="ignore"):
                binnen ^= kruis & (p[:, 0] < (b[0] - a[0]) * (p[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
        return np.where(binnen, -d, d)

    return f


H = 0.02


def rooster(L, B, Ho):
    x = np.arange(-L / 2 - 0.12, L / 2 + 0.12, H)
    y = np.arange(0.02, Ho + 0.12, H)
    z = np.arange(-H * 1.5, B / 2 + 0.26, H)
    return x, y, z


class Vorm:
    """Halve carrosserie (z >= 0) als afstandsveld."""

    def __init__(self, x, y, z, S):
        self.x, self.y, self.z, self.S = x, y, z, S
        self.G = np.stack(np.gradient(S, H), -1)

    def normaal(self, P):
        q = np.stack([(P[:, 0] - self.x[0]) / H, (P[:, 1] - self.y[0]) / H, (np.abs(P[:, 2]) - self.z[0]) / H])
        n = np.stack([map_coordinates(self.G[..., k], q, order=1, mode="nearest") for k in range(3)], 1)
        n[:, 2] *= np.where(P[:, 2] < 0, -1, 1)
        return n / np.maximum(1e-9, np.linalg.norm(n, axis=1, keepdims=True))

    def net(self):
        from skimage.measure import marching_cubes

        P, F, _, _ = marching_cubes(np.pad(self.S, 1, constant_values=1.0), 0, spacing=(H, H, H))
        P = P.astype(float) - H + [self.x[0], self.y[0], self.z[0]]
        F = F[(P[:, 2] > 1e-4)[F].any(1)]
        P[:, 2] = np.maximum(P[:, 2], 0)
        n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        if (n * self.normaal(P[F].mean(1))).sum() < 0:
            F = F[:, ::-1]
        net = Net([], p=P)
        net.F = [tuple(f) for f in F.tolist()]
        net.soort = np.zeros(len(F), int)
        return net


def dunner(P, T, S, N, aantal, fout=0.004):
    """Minder driehoeken; de grenzen tussen de soorten blijven op hun plek."""
    import meshoptimizer as mo
    from meshoptimizer.simplifier import lib

    een, terug = np.unique(np.c_[T.reshape(-1), np.repeat(S, 3)], axis=0, return_inverse=True)
    p, n = P[een[:, 0]].astype("f4").copy(), N[een[:, 0]].astype("f4").copy()
    ix = terug.reshape(-1).astype("u4")
    uit = np.zeros(len(ix), "u4")
    # rechtstreeks: de Python-laag geeft de maten niet als 64 bits door
    c, wijs = ctypes, lambda q, t: q.ctypes.data_as(ctypes.POINTER(t))
    f = lib.meshopt_simplifyWithAttributes
    f.restype = c.c_size_t
    f.argtypes = [c.c_void_p, c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t, c.c_size_t, c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t, c.c_void_p,
                  c.c_size_t, c.c_float, c.c_uint, c.c_void_p]  # fmt: skip
    gew = np.full(3, 0.35, "f4")
    k = f(wijs(uit, c.c_uint), wijs(ix, c.c_uint), len(ix), wijs(p, c.c_float), len(p), 12, wijs(n, c.c_float), 12, wijs(gew, c.c_float), 3, None,
          aantal * 3, fout, mo.SIMPLIFY_PRUNE, None)  # fmt: skip
    F = uit[:k].reshape(-1, 3).astype(int)
    g, terug = np.unique(F, return_inverse=True)
    F = terug.reshape(-1, 3)
    return p[g].astype(float), F, een[g, 1][F[:, 0]], n[g].astype(float)


def auto(m):
    """m: maten en lijnen van één personenauto of bestelbus -> (punten, driehoeken, soorten, normalen) van de hele auto."""
    L, B, Ho = m["L"], m["B"], m["H"]
    x, y, z = rooster(L, B, Ho)
    X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
    onder = vlakafstand(lijn(m["onder"]), x, y)[:, :, None]
    boven = vlakafstand(lijn(m["boven"]), x, y)[:, :, None]
    wx = tussen(x, *m["breed"])[:, None, None]  # halve breedte per lengte
    schouder = m["gordel"]
    # flank: het breedst onder de gordellijn, een vouw op 'vouw' en een lichte welving
    vouw = tussen(x, *m["vouw"])[:, None, None]
    flank = (
        wx
        - 0.055 * np.clip((Y - 0.6) / 0.45, -1, 1.3) ** 2
        + 0.009 * np.tanh((vouw - Y) / 0.012) * np.exp(-((x[:, None, None] / (L * 0.42)) ** 4))
    )
    r, rw = m["wiel"], m["wiel"] + 0.045
    for wielx in m["as"]:
        q = np.hypot(X - wielx, Y - r)
        flank = flank + m.get("kast", 0.012) * np.exp(-(((q - rw - 0.035) / 0.045) ** 2))
    lijf = zmax(onder, (Z - flank), k=0.026)
    kas = wx * m.get("kasb", 0.955) - m["toren"] * (Y - schouder) - 0.05 * np.clip((Y - schouder) / 0.4, 0, 1.5) ** 2
    cabine = zmax(boven, (Z - kas) * 0.95, k=0.03)
    S = zmin(lijf, cabine, k=0.012)
    # spiegel
    if "spiegel" in m:
        sx, sy = m["spiegel"]
        e = (np.sqrt(((X - sx) / 0.075) ** 2 + ((Y - sy) / 0.068) ** 2 + ((Z - B / 2 - 0.055) / 0.095) ** 2) - 1) * 0.07
        S = zmin(S, e, k=0.008)
    for wielx in m["as"]:
        q = np.hypot(X - wielx, np.minimum(Y - r, 9))
        S = zmax(S, -np.maximum(q - rw, (B / 2 - 0.30) - Z), k=0.006)
    V = Vorm(x, y, z, S)
    net = V.net()

    # --- snijden: (veld, soort, waar); de laatste wint
    sneden = []

    def snede(veld, soort, waar=lambda p, n: np.ones(len(p), bool), masker=None):
        q = net.v["p"]
        net.snij(veld(q), masker(q) if masker else np.ones(len(q), bool))
        sneden.append((veld, soort, waar))

    zij = lambda p, n: np.abs(n[:, 2]) > 0.55
    raam = lambda p, n: (np.abs(n[:, 2]) > 0.45) & (np.abs(p[:, 2]) < B / 2 - 0.02)
    voor = lambda p, n: n[:, 0] > 0.12
    achter = lambda p, n: n[:, 0] < -0.12
    ruit = m["ruit"]
    for poly in ruit["zij"]:
        f = veelhoek(lijn(poly, 5))
        snede(lambda q, f=f: f(q[:, 0], q[:, 1]) - 0.014, "naad", raam, lambda q: q[:, 1] > schouder - 0.08)
        snede(lambda q, f=f: f(q[:, 0], q[:, 1]), "glas", raam, lambda q: q[:, 1] > schouder - 0.08)
    for naam, kant in (("voor", voor), ("achter", achter)):
        if naam in ruit:
            y0, y1, b0, b1 = ruit[naam]
            hb = lambda q, y0=y0, y1=y1, b0=b0, b1=b1: b0 + (b1 - b0) * np.clip((q[:, 1] - y0) / (y1 - y0), -0.2, 1.2)
            fr = lambda q, hb=hb, y0=y0, y1=y1: (
                rechthoek(q[:, 2] / hb(q), (q[:, 1] - y0) / (y1 - y0) * 0.6, -1, 1, 0, 0.6, 0.09) * 0.7
            )
            waar_ = lambda p, n, kant=kant, y0=y0: kant(p, n) & (p[:, 1] > y0 - 0.03)
            tek = 1 if naam == "voor" else -1
            snede(
                fr,
                "glas",
                waar_,
                lambda q, y0=y0, tek=tek: (
                    (q[:, 1] > y0 - 0.12) & (q[:, 0] * tek > m.get("kasx", (-9, -9))[0 if tek > 0 else 1])
                ),
            )
    for soort, poly, kant in m["front"]:
        f = veelhoek(lijn(poly, 4))
        w = {"voor": voor, "achter": achter}[kant]
        tek = 1 if kant == "voor" else -1
        snede(
            lambda q, f=f, tek=tek: np.maximum(f(np.abs(q[:, 2]), q[:, 1]), L * 0.372 - q[:, 0] * tek),
            soort,
            lambda p, n, w=w, tek=tek: (n[:, 0] * tek > -0.35) & (np.abs(n[:, 1]) < 0.95),
            lambda q, tek=tek: q[:, 0] * tek > L * 0.3,
        )
    # onderkant en wielkasten
    snede(lambda q: q[:, 1] - m.get("rand", 0.27), "kunststof", lambda p, n: np.ones(len(p), bool))
    if m.get("stoer"):
        for wielx in m["as"]:
            snede(
                lambda q, wielx=wielx: np.hypot(q[:, 0] - wielx, q[:, 1] - r) - rw - 0.06,
                "kunststof",
                zij,
                lambda q, wielx=wielx: np.abs(q[:, 0] - wielx) < 0.6,
            )
    # naden van deuren en klep
    for xs, y0, y1 in m["naden"]:
        fx = lambda q, xs=xs: np.interp(q[:, 1], [y0_ for y0_, _ in xs], [x_ for _, x_ in xs])
        dicht = lambda q, fx=fx: (np.abs(q[:, 0] - fx(q)) < 0.05) & (np.abs(q[:, 2]) > 0.3)
        for d in (-0.0055, 0.0055):  # smaller dan het rooster: eerst beide kanten knippen
            net.snij(net.v["p"][:, 0] - fx(net.v["p"]) - d, dicht(net.v["p"]))
        sneden.append((lambda q, fx=fx, y0=y0, y1=y1: np.maximum(np.abs(q[:, 0] - fx(q)) - 0.0055, np.maximum(y0 - q[:, 1], q[:, 1] - y1)), "naad",
                       lambda p, n: (np.abs(n[:, 2]) > 0.4) & (np.abs(p[:, 2]) < B / 2 + 0.02)))  # fmt: skip
    for gx in m.get("greep", []):
        snede(
            lambda q, gx=gx: rechthoek(
                q[:, 0], q[:, 1], gx - 0.085, gx + 0.085, schouder - 0.115, schouder - 0.088, 0.012
            ),
            m.get("greepsoort", "naad"),
            zij,
        )
    for soort, veld, waar in m.get("extra", []):
        snede(veld, soort, waar)

    Pn = net.v["p"]
    c = net.midden("p")
    n = V.normaal(c)
    s = np.full(len(net.F), NR["lak"])
    for veld, soort, waar in sneden:
        fv = veld(c) < 0
        ok = fv & waar(c, n)
        if soort == "naad":
            ok &= s != NR["glas"]
        s[ok] = NR[soort]
    for wielx in m["as"]:
        s[(np.hypot(c[:, 0] - wielx, c[:, 1] - r) < rw + 0.012) & (np.abs(c[:, 2]) < B / 2 - 0.035)] = NR["zwart"]
    s[n[:, 1] < -0.75] = np.where(c[n[:, 1] < -0.75][:, 1] < 0.6, NR["zwart"], s[n[:, 1] < -0.75])
    net.soort = s
    T, S_ = net.driehoeken()
    return spiegel(*dunner(Pn, T, S_, V.normaal(Pn), m.get("driehoeken", 3400)))


def spiegel(P, T, S, N):
    n = len(P)
    Q = P * [1, 1, -1]
    return (
        np.concatenate([P, Q]),
        np.concatenate([T, T[:, ::-1] + n]),
        np.concatenate([S, S]),
        np.concatenate([N, N * [1, 1, -1]]),
    )


def wiel(r=0.32, b=0.2, spaken=5, velg=0.68, hoek=40):
    """Band en velg; as langs z, buitenkant op z = +b/2."""
    h = b / 2
    prof = [(0.0, h - 0.045, 0), (0.16, h - 0.045, 0), (0.24, h - 0.038, 0), (velg - 0.1, h - 0.024, 0), (velg - 0.03, h - 0.008, 0), (velg, h - 0.004, 0),
            (velg + 0.02, h - 0.012, 1), (0.84, h + 0.004, 1), (0.95, h - 0.006, 1), (1.0, h - 0.03, 1), (1.0, -h + 0.03, 1), (0.9, -h, 1), (0.5, -h + 0.03, 1), (0.0, -h + 0.03, 1)]  # fmt: skip
    P, F, S = [], [], []
    m = len(prof)
    for i in range(hoek):
        a = 2 * np.pi * i / hoek
        for q, z, _ in prof:
            P.append((np.cos(a) * q * r, np.sin(a) * q * r, z))
    for i in range(hoek):
        for j in range(m - 1):
            a, b_, c, d = i * m + j, ((i + 1) % hoek) * m + j, ((i + 1) % hoek) * m + j + 1, i * m + j + 1
            if j:
                F.append((a, b_, c, d))
            else:
                F.append((a, c, d))
            S.append(prof[j + 1][2])
    P = np.array(P)
    net = Net(F, p=P)
    net.soort = np.array(S)
    if spaken:
        rr = lambda q: np.hypot(q[:, 0], q[:, 1]) / r
        ang = lambda q: (np.arctan2(q[:, 1], q[:, 0]) * spaken / (2 * np.pi)) % 1

        def spaak(q):
            t = np.abs(ang(q) - 0.5) * 2 * np.pi / spaken * rr(q)  # afstand tot het hart van de spaak
            return np.abs(t - 0.035 - 0.05 * rr(q)) - 0.035

        velgvlak = lambda q: (q[:, 2] > h - 0.06) & (rr(q) < velg + 0.01)
        net.snij(spaak(net.v["p"]), velgvlak(net.v["p"]))
        net.snij(rr(net.v["p"]) - 0.2, velgvlak(net.v["p"]))
        net.snij(rr(net.v["p"]) - (velg - 0.06), velgvlak(net.v["p"]))
        c = net.midden("p")
        dicht = (rr(c) > 0.2) & (rr(c) < velg - 0.06) & (spaak(c) > 0)
        s = np.where(net.soort == 1, NR["rubber"], np.where(dicht, NR["zwart"], NR["velg"]))
    else:
        s = np.where(net.soort == 1, NR["rubber"], NR["velg"])
    net.soort = s
    T, S = net.driehoeken()
    P = net.v["p"]
    # normalen per vlakdeel: velg vlak naar buiten, band rond
    N = np.zeros_like(P)
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    if (n[:, 2] * (P[T].mean(1)[:, 2] > 0)).sum() < 0:
        T, n = T[:, ::-1], -n
    for k in range(3):
        np.add.at(N, T[:, k], n)
    return P, T, S, N / np.maximum(1e-9, np.linalg.norm(N, axis=1, keepdims=True))


# ------------------------------------------------------------------ de modellen
def personen(L, B, Ho, neus, achterkant, wb, r=0.315, gordel=0.93, motor=0.25, stoer=False, **k):
    """Lijnen van een personenauto uit een paar maten. neus = lengte van de motorkap, achterkant: 'hatch', 'wagon', 'sedan', 'mpv'."""
    f, a = L / 2, -L / 2
    v = f - k.get("overhang", 0.83)  # vooras
    c = f - neus  # voet van de voorruit
    g, o = gordel, 0.17 + (0.05 if stoer else 0)
    dak0 = c - k.get("voorruit", 0.82)
    onder = [(f - 0.16, o + 0.03, 0.4), (f - 0.03, o + 0.12), (f, 0.47), (f - 0.03, 0.62), (f - 0.13, g - 0.23), (f - 0.42, g - 0.115), (c + 0.02, g - 0.01),
             (0, g + 0.02), (a + 0.55, g + 0.045), (a + 0.12, g + 0.03, 0.6), (a + 0.03, g - 0.12), (a, 0.6), (a + 0.03, o + 0.2), (a + 0.16, o + 0.06, 0.4), (-0.4, o, 0.6), (0.4, o, 0.6)]  # fmt: skip
    D = Ho
    if achterkant == "hatch":
        achter = [(a + 0.95, D - 0.03), (a + 0.36, D - 0.10, 0.5), (a + 0.27, D - 0.15, 0.4), (a + 0.05, g + 0.0, 0.4)]
        rx, rb = (a + 0.62, a + 0.42), (g + 0.07, D - 0.17)
    elif achterkant == "wagon":
        achter = [(a + 0.95, D - 0.02), (a + 0.34, D - 0.07, 0.5), (a + 0.24, D - 0.12, 0.4), (a + 0.04, g + 0.0, 0.4)]
        rx, rb = (a + 0.60, a + 0.36), (g + 0.07, D - 0.14)
    elif achterkant == "mpv":
        achter = [(a + 0.8, D - 0.015), (a + 0.24, D - 0.06, 0.5), (a + 0.16, D - 0.11, 0.4), (a + 0.03, g + 0.0, 0.4)]
        rx, rb = (a + 0.55, a + 0.30), (g + 0.06, D - 0.14)
    else:
        achter = [(a + 1.55, D - 0.04), (a + 1.12, D - 0.15), (a + 0.52, g + 0.05, 0.5), (a + 0.4, g - 0.02, 0.5)]
        rx, rb = (a + 1.08, a + 0.98), (g + 0.09, D - 0.13)
    boven = [
        (c + 0.12, g - 0.05, 0.4),
        (c - 0.3, (g + D) / 2 + 0.03),
        (dak0, D - 0.055),
        (dak0 - 0.45, D),
        *achter,
        (0, g - 0.12, 0.3),
    ]
    # zijruiten: voordeur, achterdeur, en achter de C-stijl eventueel een derde
    d0, db, dd = D - 0.115, c - 1.18, rx[0]
    helling = 0.82 / 0.5
    A = lambda y: c - 0.10 - (y - g) * helling * 0.98
    zij = [
        [
            (A(g + 0.055), g + 0.05, 0),
            (A(d0) - 0.03, d0 - 0.005, 0.3),
            (db + 0.045, d0 + 0.004, 0),
            (db + 0.045, g + 0.06, 0),
        ]
    ]
    if achterkant in ("wagon", "mpv") or L > 4.2 and achterkant == "hatch":
        dc = db - 0.86
        zij.append(
            [
                (db - 0.045, g + 0.06, 0),
                (db - 0.045, d0 + 0.004, 0),
                (dc + 0.07, d0 - 0.005, 0),
                (dc - 0.02, g + 0.075, 0),
            ]
        )
        zij.append(
            [
                (dc - 0.09, g + 0.08, 0),
                (dc - 0.0, d0 - 0.008, 0),
                (rx[1] + 0.12, d0 - 0.03, 0.4),
                (rx[0] - 0.13, g + 0.095, 0),
            ]
        )
    else:
        zij.append(
            [
                (db - 0.045, g + 0.06, 0),
                (db - 0.045, d0 + 0.004, 0),
                (dd + 0.16, d0 - 0.04, 0.4),
                (dd - 0.0, g + 0.08, 0),
            ]
        )
    deur2 = db - 0.9
    ab = v - wb
    lamp = [
        (B / 2 - 0.36, g - 0.27, 0),
        (B / 2 - 0.05, g - 0.20, 0.2),
        (B / 2 + 0.05, g - 0.17, 0),
        (B / 2 + 0.05, g - 0.27, 0),
        (B / 2 - 0.12, g - 0.345, 0.3),
    ]
    acht = [
        (B / 2 - 0.34, g - 0.07, 0),
        (B / 2 + 0.05, g - 0.02, 0),
        (B / 2 + 0.05, g - 0.17, 0),
        (B / 2 - 0.1, g - 0.21, 0.3),
        (B / 2 - 0.33, g - 0.16, 0),
    ]
    gr = [(0, g - 0.28, 0), (B / 2 - 0.40, g - 0.285, 0), (B / 2 - 0.47, g - 0.35, 0), (0, g - 0.365, 0)]
    lucht = [(0, 0.40, 0), (B / 2 - 0.30, 0.40, 0), (B / 2 - 0.24, 0.30, 0), (0, 0.29, 0)]
    # het masker met |z| loopt door het midden: spiegel de veelhoek eroverheen
    door = lambda q: q[1:-1] and [(-q[1][0], q[1][1], 0), *q[1:-1], (-q[-2][0], q[-2][1], 0)]
    pl = lambda y0: [(-0.26, y0, 0), (0.26, y0, 0), (0.26, y0 + 0.11, 0), (-0.26, y0 + 0.11, 0)]
    return dict(
        L=L, B=B, H=Ho, onder=onder, boven=boven, gordel=g, toren=k.get("toren", 0.32), wiel=r, stoer=stoer, rand=0.36 if stoer else 0.245, kasx=(c - 1.1, 0),
        breed=([f + 0.05, f - 0.06, f - 0.28, f - 0.8, 0.2, a + 0.9, a + 0.25, a + 0.02, a - 0.05], [B / 2 - 0.36, B / 2 - 0.20, B / 2 - 0.075, B / 2 - 0.012, B / 2, B / 2 - 0.015, B / 2 - 0.085, B / 2 - 0.19, B / 2 - 0.3]),
        vouw=([a, f], [g - 0.09, g - 0.22]),
        **{"as": (v, ab)},
        ruit=dict(zij=zij, voor=(g + 0.045, D - 0.08, B / 2 - 0.155, B / 2 - 0.30), achter=(rb[0], rb[1], B / 2 - 0.19, B / 2 - 0.31)),
        front=[("kunststof", door(gr), "voor"), ("koplamp", lamp, "voor"), ("kunststof", door(lucht), "voor"), ("plaat", pl(0.46), "voor"),
               ("achterlicht", acht, "achter"), ("plaat", pl(0.60 if achterkant != "sedan" else 0.66), "achter"), ("kunststof", door([(0, 0.36, 0), (B / 2 - 0.2, 0.36, 0), (B / 2 - 0.26, 0.24, 0), (0, 0.24, 0)]), "achter")],
        naden=[([(0.2, c - 0.06), (g, c - 0.16)], 0.3, g + 0.01), ([(0.2, db), (g, db)], 0.3, g + 0.04), ([(0.2, deur2 + 0.34), (0.62, deur2 + 0.12), (g, deur2)], 0.3 if ab + r < deur2 else 0.72, g + 0.03)],
        greep=[db + 0.2, deur2 + 0.24], spiegel=(c - 0.30, g + 0.075),
    )  # fmt: skip


def bestel(L, B, Ho, wb, r=0.34, dicht=True, gordel=1.12):
    f, a, g = L / 2, -L / 2, gordel
    v = f - 0.92
    c = f - 0.78
    onder = [
        (f - 0.14, 0.24, 0.4),
        (f - 0.02, 0.36),
        (f, 0.55),
        (f - 0.03, 0.78),
        (f - 0.16, g - 0.12),
        (c, g + 0.02),
        (0, g + 0.02),
        (a + 0.05, g + 0.02, 0.4),
        (a, 0.7),
        (a + 0.03, 0.42),
        (a + 0.12, 0.28, 0.4),
        (0, 0.24, 0.5),
    ]
    boven = [
        (c + 0.16, g - 0.06, 0.4),
        (c - 0.32, (g + Ho) / 2 + 0.1),
        (c - 0.72, Ho - 0.07),
        (c - 1.2, Ho),
        (a + 0.5, Ho - 0.01),
        (a + 0.08, Ho - 0.05, 0.4),
        (a + 0.02, g - 0.1, 0.3),
    ]
    db = c - 1.32
    d0 = min(Ho - 0.24, g + 0.62)
    zij = [[(c - 0.14, g + 0.05, 0), (c - 0.60, d0, 0.3), (db + 0.06, d0, 0), (db + 0.06, g + 0.02, 0)]]
    if not dicht:
        zij += [
            [(db - 0.06, g + 0.02, 0), (db - 0.06, d0, 0), (db - 1.2, d0, 0), (db - 1.2, g + 0.02, 0)],
            [(db - 1.3, g + 0.02, 0), (db - 1.3, d0, 0), (a + 0.3, d0 - 0.01, 0), (a + 0.3, g + 0.02, 0)],
        ]
    pl = lambda y0: [(-0.26, y0, 0), (0.26, y0, 0), (0.26, y0 + 0.11, 0), (-0.26, y0 + 0.11, 0)]
    naad2 = [([(0.2, db - 1.15), (Ho, db - 1.15)], 0.32, Ho - 0.18)] if dicht else []
    return dict(
        L=L, B=B, H=Ho, onder=onder, boven=boven, gordel=g, toren=0.10, wiel=r, rand=0.36, kasb=0.985, kasx=(c - 1.0, 0), kast=0.01,
        breed=([f + 0.05, f - 0.06, f - 0.3, f - 0.8, 0, a + 0.3, a + 0.03, a - 0.05], [B / 2 - 0.34, B / 2 - 0.18, B / 2 - 0.05, B / 2 - 0.01, B / 2, B / 2, B / 2 - 0.05, B / 2 - 0.2]),
        vouw=([a, f], [g - 0.2, g - 0.3]),
        **{"as": (v, v - wb)},
        ruit=dict(zij=zij, voor=(g + 0.05, min(Ho - 0.12, g + 0.74), B / 2 - 0.12, B / 2 - 0.21), achter=(g + 0.12, min(Ho - 0.25, g + 0.62), B / 2 - 0.18, B / 2 - 0.24)),
        front=[("kunststof", [(-B / 2 + 0.45, g - 0.24, 0), (B / 2 - 0.45, g - 0.24, 0), (B / 2 - 0.5, g - 0.42, 0), (-B / 2 + 0.5, g - 0.42, 0)], "voor"),
               ("koplamp", [(B / 2 - 0.40, g - 0.24, 0), (B / 2 + 0.05, g - 0.12, 0), (B / 2 + 0.05, g - 0.40, 0), (B / 2 - 0.34, g - 0.42, 0)], "voor"),
               ("kunststof", [(-B / 2 + 0.2, 0.52, 0), (B / 2 - 0.2, 0.52, 0), (B / 2 - 0.2, 0.36, 0), (-B / 2 + 0.2, 0.36, 0)], "voor"), ("plaat", pl(0.56), "voor"),
               ("achterlicht", [(B / 2 - 0.13, g - 0.02, 0), (B / 2 + 0.05, g - 0.02, 0), (B / 2 + 0.05, g - 0.40, 0), (B / 2 - 0.13, g - 0.40, 0)], "achter"), ("plaat", pl(0.78), "achter")],
        naden=[([(0.2, c - 0.02), (g, c - 0.10)], 0.62, g), ([(0.2, db), (Ho, db)], 0.32, d0 + 0.06), *naad2],
        greep=[db + 0.2, db - 0.25], spiegel=(c - 0.2, g + 0.18),
    )  # fmt: skip


MODEL = {
    "stadsauto": personen(3.62, 1.65, 1.5, 0.86, "hatch", 2.42, r=0.29, gordel=0.95, overhang=0.7),
    "klein": personen(4.06, 1.76, 1.45, 1.06, "hatch", 2.56, r=0.31, gordel=0.93, overhang=0.8),
    "hatchback": personen(4.32, 1.80, 1.45, 1.18, "hatch", 2.65, r=0.32, gordel=0.92),
    "stationwagon": personen(4.68, 1.84, 1.46, 1.22, "wagon", 2.72, r=0.325, gordel=0.92),
    "sedan": personen(4.74, 1.85, 1.43, 1.26, "sedan", 2.82, r=0.33, gordel=0.92),
    "suv": personen(4.40, 1.86, 1.64, 1.12, "mpv", 2.66, r=0.355, gordel=1.05, stoer=True),
    "mpv": personen(4.42, 1.83, 1.64, 0.98, "mpv", 2.74, r=0.32, gordel=0.98, toren=0.26),
    "bestelbus": bestel(5.1, 1.96, 1.98, 3.1),
    "busje": bestel(5.6, 2.02, 2.5, 3.4, r=0.35),
}  # fmt: skip


def dozen(delen, stappen):
    """Afgeronde blokken als één afstandsveld. delen: (x0, x1, y0, y1, halve breedte, afronding)."""
    x0 = min(d[0] for d in delen)
    x1 = max(d[1] for d in delen)
    x = np.arange(x0 - 0.1, x1 + 0.1, H * 1.5)
    y = np.arange(0.02, max(d[3] for d in delen) + 0.1, H * 1.5)
    z = np.arange(-H * 2.25, max(d[4] for d in delen) + 0.4, H * 1.5)
    X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
    return x, y, z, X, Y, Z


def groot(soort):
    """Lijnbus en vrachtwagen: blokken met afgeronde hoeken."""
    global H
    h0, H = H, 0.024
    try:
        if soort == "lijnbus":
            L, B, Ho, r = 12.0, 2.55, 3.05, 0.48
            assen = (L / 2 - 2.7, L / 2 - 2.7 - 5.9)
            lijf = [(-L / 2, L / 2, 0.3, Ho, B / 2, 0.16)]
        else:
            L, B, Ho, r = 8.6, 2.5, 3.65, 0.48
            assen = (L / 2 - 1.35, L / 2 - 1.35 - 4.6)
            lijf = [
                (L / 2 - 2.15, L / 2, 0.45, 3.0, B / 2 - 0.06, 0.13),
                (-L / 2, L / 2 - 2.35, 1.05, Ho, B / 2, 0.03),
                (-L / 2 + 0.2, L / 2 - 0.4, 0.55, 1.1, B / 2 - 0.35, 0.03),
            ]
        x, y, z = rooster(L, B, Ho)
        X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
        S = np.full(X.shape, 9.0)
        for i, (x0, x1, y0, y1, hb, ro) in enumerate(lijf):
            # de voorkant loopt iets schuin en gebogen
            kr = 0.10 * (Z / hb) ** 2 + (0.09 * np.clip((Y - 1.4) / 1.5, 0, 1) if x1 > L / 2 - 0.01 else 0)
            kr = kr if x1 > L / 2 - 0.01 else 0
            d = zmax(x0 - X, X - (x1 - kr), y0 - Y, Y - y1, Z - hb, k=ro * 0.36)
            S = np.minimum(S, d)
        if soort == "lijnbus" or True:
            sx = L / 2 - 0.15
            S = np.minimum(
                S,
                (
                    np.sqrt(((X - sx - 0.1) / 0.08) ** 2 + ((Y - 2.15) / 0.22) ** 2 + ((Z - B / 2 - 0.14) / 0.10) ** 2)
                    - 1
                )
                * 0.08,
            )
        for ax in assen:
            S = np.maximum(S, -np.maximum(np.hypot(X - ax, Y - r) - r - 0.07, (B / 2 - 0.36) - Z))
        V = Vorm(x, y, z, S)
        net = V.net()
        sneden = []

        def snede(veld, soort_, waar):
            net.snij(veld(net.v["p"]), np.ones(net.n, bool))
            sneden.append((veld, soort_, waar))

        zij, voor, achter = (
            (lambda p, n: np.abs(n[:, 2]) > 0.6),
            (lambda p, n: n[:, 0] > 0.3),
            (lambda p, n: n[:, 0] < -0.3),
        )
        if soort == "lijnbus":
            snede(lambda q: rechthoek(q[:, 0], q[:, 1], -L / 2 + 0.25, L / 2 - 0.12, 1.12, 2.72, 0.08), "glas", zij)
            for k in range(1, 7):
                xk = -L / 2 + 0.25 + k * (L - 0.4) / 7
                snede(
                    lambda q, xk=xk: np.maximum(np.abs(q[:, 0] - xk) - 0.03, np.maximum(1.1 - q[:, 1], q[:, 1] - 2.74)),
                    "zwart",
                    zij,
                )
            snede(
                lambda q: rechthoek(q[:, 0], q[:, 1], L / 2 - 1.75, L / 2 - 0.55, 0.42, 2.62, 0.05),
                "glas",
                lambda p, n: zij(p, n),
            )
            snede(lambda q: rechthoek(q[:, 2], q[:, 1], -1.12, 1.12, 0.98, 2.5, 0.1), "glas", voor)
            snede(lambda q: rechthoek(q[:, 2], q[:, 1], -1.0, 1.0, 2.58, 2.86, 0.03), "zwart", voor)
            snede(lambda q: rechthoek(q[:, 2], q[:, 1], -0.8, 0.8, 2.64, 2.80, 0.02), "bord", voor)
            snede(lambda q: rechthoek(q[:, 2], q[:, 1], -1.0, 1.0, 1.5, 2.6, 0.08), "glas", achter)
            snede(lambda q: rechthoek(np.abs(q[:, 2]), q[:, 1], 0.72, 1.14, 0.62, 0.80, 0.05), "koplamp", voor)
            snede(lambda q: rechthoek(np.abs(q[:, 2]), q[:, 1], 1.0, 1.18, 0.9, 1.4, 0.03), "achterlicht", achter)
            snede(lambda q: q[:, 1] - 0.42, "kunststof", lambda p, n: np.ones(len(p), bool))
            snede(
                lambda q: np.maximum(0.86 - 0.05 * q[:, 0] - q[:, 1], q[:, 1] - 1.02 + 0.05 * q[:, 0]),
                "streep",
                lambda p, n: zij(p, n) & (p[:, 0] < 2) & (p[:, 1] < 1.1),
            )
        else:
            cab = L / 2 - 2.15
            snede(lambda q: q[:, 0] - (cab - 0.1), "wit", lambda p, n: p[:, 1] > 1.02)
            snede(
                lambda q: np.maximum(q[:, 0] - (cab - 0.1), np.maximum(1.05 - q[:, 1], q[:, 1] - 1.2)),
                "streep",
                lambda p, n: np.ones(len(p), bool),
            )
            snede(lambda q: rechthoek(q[:, 0], q[:, 1], cab + 0.75, L / 2 - 0.28, 1.72, 2.55, 0.08), "glas", zij)
            snede(lambda q: rechthoek(q[:, 2], q[:, 1], -1.08, 1.08, 1.68, 2.62, 0.1), "glas", voor)
            snede(lambda q: rechthoek(q[:, 2], q[:, 1], -0.75, 0.75, 0.95, 1.45, 0.05), "kunststof", voor)
            snede(lambda q: rechthoek(np.abs(q[:, 2]), q[:, 1], 0.72, 1.12, 0.66, 0.86, 0.04), "koplamp", voor)
            snede(lambda q: rechthoek(np.abs(q[:, 2]), q[:, 1], 0.85, 1.1, 0.85, 1.0, 0.02), "achterlicht", achter)
            snede(
                lambda q: np.maximum(np.abs(q[:, 0] - cab - 0.62) - 0.008, np.maximum(0.8 - q[:, 1], q[:, 1] - 2.6)),
                "naad",
                zij,
            )
            snede(lambda q: q[:, 1] - 0.62, "kunststof", lambda p, n: np.ones(len(p), bool))
            snede(
                lambda q: rechthoek(q[:, 0], q[:, 1], -L / 2 + 0.2, cab - 0.05, 0.5, 1.045, 0.01),
                "zwart",
                lambda p, n: np.ones(len(p), bool),
            )
        c = net.midden("p")
        n = V.normaal(c)
        s = np.full(len(net.F), NR["lak"])
        for veld, soort_, waar in sneden:
            s[(veld(c) < 0) & waar(c, n)] = NR[soort_]
        for ax in assen:
            s[(np.hypot(c[:, 0] - ax, c[:, 1] - r) < r + 0.09) & (np.abs(c[:, 2]) < B / 2 - 0.05)] = NR["zwart"]
        s[(n[:, 1] < -0.75) & (c[:, 1] < 1.2)] = NR["zwart"]
        net.soort = s
        T, S_ = net.driehoeken()
        uit = spiegel(*dunner(net.v["p"], T, S_, V.normaal(net.v["p"]), 3000))
        return uit, dict(L=L, B=B, H=Ho, wiel=r, **{"as": assen})
    finally:
        H = h0


def glb(pad, delen):
    """delen: {naam: (P, T, S, N)}; per soort eigen punten met kleur, ruwheid en metaal (uv)."""
    blok, zicht, acc, meshes, nodes = b"", [], [], [], []

    def zet(a, typ, comp, doel, norm=False, grens=False):
        nonlocal blok
        a = np.ascontiguousarray(a)
        blok += b"\0" * (-len(blok) % 4)
        v = {"buffer": 0, "byteOffset": len(blok), "byteLength": a.nbytes, "target": doel}
        if a.ndim == 2:
            v["byteStride"] = a.shape[1] * a.itemsize
        zicht.append(v)
        blok += a.tobytes()
        q = {"bufferView": len(zicht) - 1, "componentType": comp, "count": len(a), "type": typ}
        if norm:
            q["normalized"] = True
        if grens:
            q |= {"min": a.min(0).tolist(), "max": a.max(0).tolist()}
        acc.append(q)
        return len(acc) - 1

    lin = lambda c: np.where(np.array(c) <= 0.04045, np.array(c) / 12.92, ((np.array(c) + 0.055) / 1.055) ** 2.4)
    tab = np.array([[*lin(KLEUR[k][0]), KLEUR[k][1], KLEUR[k][2]] for k in SOORT])
    for naam, (P, T, S, N) in delen.items():
        sl = np.c_[T.reshape(-1), np.repeat(S, 3)]
        een, terug = np.unique(sl, axis=0, return_inverse=True)
        i, s = een[:, 0], een[:, 1]
        F = terug.reshape(-1, 3)
        p, n = P[i], N[i]
        # stelsel van het verkeer: vooruit = +z, rechts = -x
        q = np.stack([-p[:, 2], p[:, 1], p[:, 0]], 1)
        m = np.stack([-n[:, 2], n[:, 1], n[:, 0]], 1)
        # onder de auto donkerder (weerkaatsing van het wegdek ontbreekt)
        ao = np.clip(0.62 + 0.55 * p[:, 1], 0.62, 1)[:, None] if not naam.startswith("wiel") else 1
        kl = np.c_[np.sqrt(tab[s, :3] * ao), (s == NR["lak"]) * 1.0]
        attr = {
            "POSITION": zet(q.astype("<f4"), "VEC3", 5126, 34962, grens=True),
            "NORMAL": zet(np.c_[np.round(m * 32767), np.zeros(len(m))].astype("<i2"), "VEC3", 5122, 34962, True),
            "COLOR_0": zet(np.round(kl * 255).astype("u1"), "VEC4", 5121, 34962, True),
            "TEXCOORD_0": zet(np.round(tab[s, 3:5] * 65535).astype("<u2"), "VEC2", 5123, 34962, True),
        }
        meshes.append(
            {
                "name": naam,
                "primitives": [
                    {"attributes": attr, "indices": zet(F.reshape(-1).astype("<u2"), "SCALAR", 5123, 34963)}
                ],
            }
        )
        nodes.append({"name": naam, "mesh": len(meshes) - 1})
        print(f"{naam:22s} {len(F):6d} driehoeken {len(p):6d} punten")
    blok += b"\0" * (-len(blok) % 4)
    js = json.dumps({"asset": {"version": "2.0", "generator": "Garagefiets tools/voertuigen"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
                     "nodes": nodes, "meshes": meshes, "accessors": acc, "bufferViews": zicht, "buffers": [{"byteLength": len(blok)}]}, separators=(",", ":")).encode()  # fmt: skip
    js += b" " * (-len(js) % 4)
    Path(pad).write_bytes(
        struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blok))
        + struct.pack("<II", len(js), 0x4E4F534A)
        + js
        + struct.pack("<II", len(blok), 0x004E4942)
        + blok
    )


def maak(uitmap="web3d/packs/leven", alleen=None):
    delen, info = {}, {}
    for naam in [*MODEL, "lijnbus", "vrachtwagen"]:
        if alleen and naam not in alleen:
            continue
        if naam in MODEL:
            m = MODEL[naam]
            d = auto(m)
        else:
            d, m = groot(naam)
        delen[naam] = d
        delen[naam + "_ver"] = dunner(*d, 800, 0.05)
        z = m["B"] / 2 - 0.115 if naam in MODEL else m["B"] / 2 - 0.17
        info[naam] = {
            "soort": "voertuig",
            "L": m["L"],
            "B": m["B"],
            "H": m["H"],
            "r": m["wiel"],
            "wiel": [[s * z, m["wiel"], a] for a in m["as"] for s in (-1, 1)],
        }
    delen["wiel5"] = wiel(1.0, 0.62, 5)
    delen["wiel10"] = wiel(1.0, 0.62, 9)
    delen["wielzwaar"] = wiel(1.0, 0.6, 0, velg=0.58, hoek=28)
    glb(Path(uitmap) / "voertuigen.glb", delen)
    (Path(uitmap) / "voertuigen.json").write_text(json.dumps(info, indent=1).replace("\n   ", " ") + "\n")
    return delen, info


if __name__ == "__main__":
    maak(*sys.argv[1:2])
