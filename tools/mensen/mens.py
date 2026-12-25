"""Een lichaam uit MakeHuman (CC0: vorm, spiermassa, leeftijd, skelet) in een gekozen houding zetten.

De app zelf gebruikt dit niet; het is het gereedschap waarmee de modellen in web3d/packs zijn gemaakt. Nodig:
    git clone --depth 1 https://github.com/makehumancommunity/makehuman   -> omgevingsvariabele MAKEHUMAN
"""

import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(os.environ.get("MAKEHUMAN", "/home/claude/makehumancommunity/makehuman")) / "makehuman/data"


@lru_cache
def basis():
    """-> punten (dm), vlakken van het lichaam (vierhoeken), uv per hoek, groepen met punten (gewrichten)."""
    V, T, F, FT, groep, nu = [], [], [], [], {}, None
    for r in open(DATA / "3dobjs/base.obj"):
        d = r.split()
        if not d:
            continue
        if d[0] == "v":
            V.append([float(x) for x in d[1:4]])
        elif d[0] == "vt":
            T.append([float(x) for x in d[1:3]])
        elif d[0] == "g":
            nu = d[1]
        elif d[0] == "f":
            q = [w.split("/") for w in d[1:]]
            i = [int(w[0]) - 1 for w in q]
            groep.setdefault(nu, set()).update(i)
            if nu == "body":
                F.append(i if len(i) == 4 else [*i, i[2]])
                FT.append(
                    [int(w[1]) - 1 for w in q] if len(i) == 4 else [int(w[1]) - 1 for w in q] + [int(q[2][1]) - 1]
                )
    return np.array(V), np.array(T), np.array(F), np.array(FT), {k: np.array(sorted(v)) for k, v in groep.items()}


@lru_cache
def doel(naam):
    uit = [r.split() for r in open(DATA / "targets" / (naam + ".target")) if r.strip() and r[0] != "#"]
    return np.array([int(r[0]) for r in uit], int), np.array([[float(x) for x in r[1:4]] for r in uit]).reshape(-1, 3)


def vorm(mix):
    """mix: {naam van een target: gewicht} -> punten in dm."""
    V = basis()[0].copy()
    for naam, w in mix.items():
        i, d = doel(naam)
        V[i] += d * w
    return V


def mens(man=1.0, leeftijd="young", spier=0.5, gewicht=0.5, extra=None):
    """spier en gewicht: 0 = min, 0,5 = gemiddeld, 1 = max."""
    mix = {}
    kant = lambda q: {"min": max(0, 1 - 2 * q), "average": 1 - abs(2 * q - 1), "max": max(0, 2 * q - 1)}
    for g, wg in (("male", man), ("female", 1 - man)):
        if wg <= 0:
            continue
        for ras in ("caucasian",):
            mix[f"macrodetails/{ras}-{g}-{leeftijd}"] = wg
        for s, ws in kant(spier).items():
            for w, ww in kant(gewicht).items():
                if ws * ww > 0:
                    mix[f"macrodetails/universal-{g}-{leeftijd}-{s}muscle-{w}weight"] = wg * ws * ww
    mix.update(extra or {})
    return vorm(mix)


@lru_cache
def skelet():
    s = json.loads((DATA / "rigs/default.mhskel").read_text())
    w = json.loads((DATA / "rigs/default_weights.mhw").read_text())["weights"]
    return s["bones"], s["joints"], w


class Lichaam:
    """Punten in meters, y omhoog, neus naar -z (zoals de fiets), links = -x."""

    def __init__(self, V):
        P = V * 0.1
        self.P = np.stack([-P[:, 0], P[:, 1], -P[:, 2]], 1)
        self.bot, gew, w = skelet()
        self.g = {k: self.P[v].mean(0) for k, v in gew.items()}
        self.kop = {b: self.g[q["head"]] for b, q in self.bot.items()}
        self.eind = {b: self.g[q["tail"]] for b, q in self.bot.items()}
        self.w = {b: (np.array([int(i) for i, _ in q]), np.array([x for _, x in q])) for b, q in w.items() if q}
        self.F = basis()[2]
        self.lichaam = basis()[4]["body"]

    def schaal(self, f):
        for d in (self.g, self.kop, self.eind):
            for k in d:
                d[k] = d[k] * f
        self.P = self.P * f

    def ouder(self, b):
        return self.bot[b]["parent"]


def rot(as_, hoek):
    a = np.asarray(as_, float)
    a = a / np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(hoek) * K + (1 - np.cos(hoek)) * K @ K


def assen(richting, vlak):
    """Rechthoekig stelsel: eerste as langs het bot, derde as loodrecht op het vlak waarin het gewricht buigt."""
    x = richting / np.linalg.norm(richting)
    z = vlak - x * (vlak @ x)
    z = z / np.linalg.norm(z)
    return np.stack([x, np.cross(z, x), z], 1)


def zet(L, M):
    """M: {bot: (R, kop, nieuwe kop)}. Botten zonder eigen stand volgen hun ouder. -> nieuwe punten en de gewichten."""
    vol = {}

    def van(b):
        if b is None:
            return np.eye(3), np.zeros(3), np.zeros(3)
        if b not in vol:
            vol[b] = M[b] if b in M else van(L.ouder(b))
        return vol[b]

    n = len(L.P)
    uit, som = np.zeros((n, 3)), np.zeros(n)
    for b, (i, w) in L.w.items():
        R, a, t = van(b)
        uit[i] += w[:, None] * ((L.P[i] - a) @ R.T + t)
        som[i] += w
    ok = som > 1e-6
    uit[ok] /= som[ok, None]
    uit[~ok] = L.P[~ok]
    return uit


def buren(F, n):
    from scipy.sparse import coo_matrix, diags

    e = np.concatenate([F[:, [i, (i + 1) % F.shape[1]]] for i in range(F.shape[1])])
    e = e[e[:, 0] != e[:, 1]]
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    A.data[:] = 1
    return diags(1 / np.maximum(1, np.asarray(A.sum(1)).ravel())) @ A


def normalen(P, F):
    """Per punt, uit drie- of vierhoeken."""
    N = np.zeros_like(P)
    f = (
        np.cross(P[F[:, 2]] - P[F[:, 0]], P[F[:, -1]] - P[F[:, 1]])
        if F.shape[1] == 4
        else np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    )
    for k in range(F.shape[1]):
        np.add.at(N, F[:, k], f)
    return N / np.maximum(1e-12, np.linalg.norm(N, axis=1, keepdims=True))


def _stelsel(P, F, A):
    """Plaatselijke assen per punt: normaal, en een richting naar het zwaartepunt van twee vaste buren."""
    N = normalen(P, F)
    T = P[A] - P
    T -= N * (T * N).sum(1, keepdims=True)
    T /= np.maximum(1e-12, np.linalg.norm(T, axis=1, keepdims=True))
    return np.stack([T, np.cross(N, T), N], 2)


def glad(P0, P1, F, keer=14):
    """'Delta mush': de gebogen huid gladstrijken en daarna het reliëf uit de rusthouding terugzetten. Zo knijpt een
    gebogen knie of heup niet samen."""
    n = len(P0)
    B = buren(F, n)
    een = np.asarray(B.argmax(1)).ravel()  # een vaste buur per punt
    S0, S1 = P0.copy(), P1.copy()
    for _ in range(keer):
        S0, S1 = 0.5 * S0 + 0.5 * (B @ S0), 0.5 * S1 + 0.5 * (B @ S1)
    A0, A1 = _stelsel(S0, F, een), _stelsel(S1, F, een)
    d = np.einsum("nji,nj->ni", A0, P0 - S0)
    return S1 + np.einsum("nij,nj->ni", A1, d)
