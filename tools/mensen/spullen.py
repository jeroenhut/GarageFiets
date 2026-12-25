"""Helm, bril, riempjes en paardenstaart, in het stelsel van het hoofd in rust (mens.py: y omhoog, neus naar -z)."""

import numpy as np
from scipy.spatial import cKDTree

HART = np.array([0, 0.862, -0.055])


def _onder(z):
    """Onderrand van de helm: hoog boven de ogen, laag in de nek."""
    t = np.clip((z + 0.19) / 0.27, 0, 1)
    return 0.875 - 0.014 * np.sin(np.pi * np.clip(t * 1.25, 0, 1)) - 0.05 * t**2.6


GLEUF = [  # zijhoek, langshoek van-tot (graden, 0 = boven, vooruit is plus), halve breedte (rad)
    (0.165, 70, 12, 0.088), (0.475, 66, 4, 0.104), (0.835, 54, -2, 0.100), (1.16, 38, -12, 0.066),
    (0.175, -2, -68, 0.092), (0.50, -12, -72, 0.100), (0.86, -20, -64, 0.086),
]  # fmt: skip


AERO = [(0.0, 62, 40, 0.055), (0.42, 58, 34, 0.075), (0.30, -30, -62, 0.05)]


def helm(maat=1.0, aero=False):
    """-> [(punten, driehoeken, normalen, 'helm' of 'helmbinnen')]: de schil met gleuven en daaronder het donkere schuim."""
    from scipy.ndimage import map_coordinates
    from skimage.measure import marching_cubes
    import fast_simplification

    h = 0.0017
    x = np.arange(-0.11, 0.1101, h)
    y = np.arange(0.78, 0.985, h)
    z = np.arange(-0.215, 0.115, h)
    X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
    dz = Z - HART[2]
    achter = np.clip(dz / 0.15, 0, 1)
    a = 0.0935 * (1 - 0.17 * achter**2)
    b = 0.101 * (1 - 0.10 * achter**2)
    c = np.where(dz < 0, 0.143, 0.152)
    qx, qy, qz = X / a, (Y - HART[1]) / b, dz / c
    r = np.sqrt(qx**2 + qy**2 + qz**2) + 1e-9
    u = np.arcsin(np.clip(qx / r, -1, 1))
    v = np.degrees(np.arctan2(-qz, np.maximum(qy, -0.4)))
    # lichte rug langs het midden en een richel boven de zijgleuven
    rel = (
        0
        if aero
        else 0.012 * np.exp(-((u / 0.05) ** 2))
        + 0.014 * np.exp(-(((np.abs(u) - 0.62) / 0.05) ** 2)) * np.cos(np.radians(v)) ** 2
    )
    schaal, k = 0.098, 0.0022
    gl = np.full_like(r, 1.0)
    for uu, v0, v1, w in AERO if aero else GLEUF:
        mid, half = (v0 + v1) / 2, abs(v0 - v1) / 2
        t = np.clip((v - mid) / half, -1.4, 1.4)
        breed = w * np.sqrt(np.clip(1 - np.abs(t) ** 3.2, 0, 1)) * (1 - 0.22 * t * np.sign(mid if mid else 1))
        scheef = uu * (1 - 0.16 * t * np.sign(uu)) + 0.03 * (1 - t**2)
        d = (np.abs(np.abs(u) - scheef) - breed) * 0.085
        gl = np.minimum(gl, np.maximum(d, (np.abs(t) - 1) * half * 0.0016))
    of = lambda *q: k * np.logaddexp.reduce([w / k for w in q])  # zacht maximum
    schil = of((r - 1 - rel) * schaal, -(r - 0.865) * schaal, -gl, _onder(Z) - Y)
    schuim = of((r - 0.885) * schaal, -(r - 0.80) * schaal, _onder(Z) + 0.004 - Y)
    uit = []
    for s, n, naam in ((schil, 3000 if aero else 6400, "helm"), (schuim, 900, "helmbinnen")):
        P, F, _, _ = marching_cubes(s, 0, spacing=(h, h, h))
        G = np.stack(np.gradient(s, h), -1)
        P, F = fast_simplification.simplify(P.astype("f4"), F.astype("i4"), target_count=n)
        P = P.astype(float)
        N = np.stack([map_coordinates(G[..., q], (P / h).T, order=1, mode="nearest") for q in range(3)], 1)
        N /= np.maximum(1e-9, np.linalg.norm(N, axis=1, keepdims=True))
        P += [x[0], y[0], z[0]]
        uit.append((HART + (P - HART) * maat, F.astype(int), N, naam))
    return uit


def _dubbel(P, F, dik=0.0008):
    from .mens import normalen

    N = normalen(P, F)
    return np.concatenate([P, P - N * dik]), np.concatenate([F, F[:, ::-1] + len(P)])


def _rooster(f, n, k):
    q = np.array([[f(i / n, j / k) for j in range(k + 1)] for i in range(n + 1)]).reshape(-1, 3)
    F = []
    for i in range(n):
        for j in range(k):
            a = i * (k + 1) + j
            F += [(a, a + 1, a + k + 1), (a + 1, a + k + 2, a + k + 1)]
    return q, np.array(F)


def buis(pad, straal, n=7, taps=None):
    """Ronde buis langs een lijn van punten; taps: straal per punt."""
    pad = np.asarray(pad, float)
    t = np.gradient(pad, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    r = np.full(len(pad), straal) if taps is None else np.asarray(taps)
    op = np.array([0.0, 1, 0.2])
    P = []
    for p, d, q in zip(pad, t, r):
        a = np.cross(d, op)
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        for k in range(n):
            w = 2 * np.pi * k / n
            P.append(p + q * (a * np.cos(w) + b * np.sin(w)))
    F = []
    for i in range(len(pad) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            F += [(a, b, a + n), (b, b + n, a + n)]
    for i, om in ((0, 1), (len(pad) - 1, -1)):
        for k in range(1, n - 1):
            f = (i * n, i * n + k, i * n + k + 1)
            F.append(f[::-1] if om > 0 else f)
    return np.array(P), np.array(F)


def bocht(punten, n):
    """Vloeiende lijn door punten."""
    from scipy.interpolate import CubicSpline

    p = np.asarray(punten, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return CubicSpline(s, p)(np.linspace(0, s[-1], n))


def bril():
    """-> [(punten, driehoeken, 'lens' of 'montuur')]"""

    def glas(u, v):
        t = 2 * u - 1
        a, w = 1.27 * t, abs(t)
        boven = 0.8455 - 0.005 * w * w - 0.0025 * np.exp(-((t / 0.2) ** 2))
        onder = 0.801 + 0.017 * w**3 + 0.0155 * np.exp(-((t / 0.17) ** 2))
        x, z = 0.0785 * np.sin(a), -0.062 - 0.124 * np.cos(a)
        return np.array([x, boven + (onder - boven) * v, z + 0.004 * v])

    P, F = _rooster(glas, 40, 6)
    uit = [(*_dubbel(P, F), "lens")]
    rand = np.array([glas(u, 0.0) + [0, 0.0006, -0.0004] for u in np.linspace(0, 1, 27)])
    uit.append((*buis(rand, 0.0021, 6), "montuur"))
    neus = np.array([glas(u, 1.0) for u in np.linspace(0.38, 0.62, 13)])
    uit.append((*buis(neus, 0.0014, 5), "montuur"))
    for s in (-1, 1):
        p = bocht(
            [
                glas(0.5 + 0.5 * s, 0.12),
                [0.0805 * s, 0.842, -0.075],
                [0.0805 * s, 0.838, -0.04],
                [0.077 * s, 0.823, -0.018],
            ],
            12,
        )
        uit.append((*buis(p, 0.0019, 6), "montuur"))
    return uit


def riempjes(hoofd, N):
    """Lintjes van de helm langs het oor naar de kin, 1,5 mm boven de huid."""
    boom = cKDTree(hoofd)
    uit = []
    for s in (-1, 1):
        knoop = [0.079 * s, 0.776, -0.068]
        for pad in (
            [[0.079 * s, 0.866, -0.118], [0.081 * s, 0.82, -0.093], knoop],
            [[0.088 * s, 0.862, -0.028], [0.0905 * s, 0.82, -0.04], knoop],
            [knoop, [0.062 * s, 0.742, -0.095], [0.035 * s, 0.722, -0.118], [0.0, 0.716, -0.122]],
        ):
            p = bocht(pad, 14)
            d, i = boom.query(p, k=4)
            q, n = hoofd[i].mean(1), N[i].mean(1)
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            te_diep = np.maximum(0, 0.0022 - ((p - q) * n).sum(1))
            p = p + n * te_diep[:, None]
            t = np.gradient(p, axis=0)
            t /= np.linalg.norm(t, axis=1, keepdims=True)
            zij = np.cross(n, t)
            zij /= np.linalg.norm(zij, axis=1, keepdims=True)
            R = np.stack([p - zij * 0.0055, p + zij * 0.0055], 1).reshape(-1, 3)
            F = np.array(
                [f for k in range(13) for f in ((2 * k, 2 * k + 1, 2 * k + 2), (2 * k + 1, 2 * k + 3, 2 * k + 2))]
            )
            uit.append(_dubbel(R + np.repeat(n, 2, 0) * 0.0004, F, 0.0008))
    return uit


def staart():
    """Paardenstaart: een bundel lokken die onder de helm uit komt."""
    rng = np.random.default_rng(4)
    uit = []
    for k in range(16):
        a = 2 * np.pi * k / 16
        r = 0.004 + 0.011 * (k % 3) / 2
        ox, oy = r * np.cos(a), r * np.sin(a)
        w = rng.normal(0, 0.004, (3, 3))
        p = bocht([[ox * 0.6, 0.815 + oy * 0.6, 0.048], [ox * 1.2 + w[0, 0], 0.815 + oy, 0.082], [ox * 1.7 + w[1, 0], 0.785 + oy * 1.3 + w[1, 1], 0.122],
                   [ox * 1.4 + w[2, 0], 0.735 + oy + w[2, 1], 0.142], [ox * 0.6, 0.68 + oy * 0.4 + w[0, 1], 0.146]], 16)  # fmt: skip
        t = np.linspace(0, 1, 16)
        uit.append(buis(p, 0, 6, 0.0085 * np.sqrt(np.clip(1.02 - t**2.4, 0, 1)) * (0.75 + 0.5 * np.sin(np.pi * t))))
    P = np.concatenate([p for p, _ in uit])
    F = np.concatenate([f + i * len(uit[0][0]) for i, (_, f) in enumerate(uit)])
    return P, F
