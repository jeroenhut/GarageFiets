"""Vangrails, keermuren en brugleuningen als doorlopende lijn (15.4).

Eerst waren dit losse stukken van 2,5 tot 4 meter, elk met één richting en één hoogte. In een bocht of op een helling
versprongen ze. Nu wordt een doorsnede langs een lijn getrokken: de lijn volgt de wegrand en de helling, met palen op vaste
afstand en een begin en eind dat de grond in loopt."""

from __future__ import annotations

import numpy as np

from . import vloeiend

STAAL = np.array([0.62, 0.64, 0.66])
STEEN = np.array([0.74, 0.70, 0.62])
# doorsnedes: (naar buiten, hoogte)
W_PROFIEL = [(0.0, 0.44), (-0.08, 0.485), (-0.08, 0.535), (-0.015, 0.595), (-0.08, 0.655), (-0.08, 0.705), (0.0, 0.75)]


def stukken(masker, minst, gat):
    """Aaneengesloten stukken waar masker aan staat: gaten korter dan 'gat' dicht, stukken korter dan 'minst' weg."""
    m = np.asarray(masker, bool).copy()

    def runs(v, w):
        d = np.flatnonzero(np.diff(np.r_[False, v == w, False].astype(int)))
        return list(zip(d[::2], d[1::2]))

    for a, b in runs(m, False):
        if a > 0 and b < len(m) and b - a <= gat:
            m[a:b] = True
    return [(a, b) for a, b in runs(m, True) if b - a >= minst]


class Tekenaar:
    """Zet doorsnedes langs een lijn in de tegels. T(x, z) geeft de tegel (zie world.py)."""

    def __init__(self, T):
        self.T = T
        self.meters = 0.0

    def _zet(self, mat, P, uv, kleur):
        """P: (N x 3 x 3) driehoeken; elke driehoek van twee kanten zichtbaar."""
        P = np.concatenate([P, P[:, ::-1]])
        uv = np.concatenate([uv, uv[:, ::-1]])
        m = P.mean(1)
        # per stuk van ±40 m in één tegel, anders worden het duizenden kleine lijstjes
        sleutel = np.floor(m[:, [0, 2]] / 500.0).astype(int)
        for k in np.unique(sleutel, axis=0):
            s = (sleutel == k).all(1)
            lijst = self.T((k[0] + 0.5) * 500.0, (k[1] + 0.5) * 500.0)["b"].setdefault(mat, ([], [], []))
            lijst[0].append(P[s].reshape(-1, 3))
            lijst[1].append(uv[s].reshape(-1, 2))
            lijst[2].append(np.tile(kleur, (int(s.sum()) * 3, 1)))

    def trek(self, mat, L, buiten, profiel, kleur, dicht=False):
        """L: (N x 3) punten van de lijn, buiten: (N x 2) naar buiten; profiel: [(naar buiten, hoogte)] of (N x M x 2)."""
        L = np.asarray(L, float)
        pr = np.asarray(profiel, float)
        if pr.ndim == 2:
            pr = np.broadcast_to(pr, (len(L), *pr.shape))
        if dicht:
            pr = np.concatenate([pr, pr[:, :1]], 1)
        R = np.zeros((*pr.shape[:2], 3))
        R[..., 0] = L[:, None, 0] + buiten[:, None, 0] * pr[..., 0]
        R[..., 1] = L[:, None, 1] + pr[..., 1]
        R[..., 2] = L[:, None, 2] + buiten[:, None, 1] * pr[..., 0]
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]
        v = np.r_[0, np.cumsum(np.hypot(*np.diff(pr[0], axis=0).T))]
        a, b, c, d = R[:-1, :-1], R[1:, :-1], R[1:, 1:], R[:-1, 1:]
        U = lambda i, j: np.stack(np.broadcast_arrays(s[i][:, None], v[j][None, :]), -1)
        n, m = np.arange(len(s) - 1), np.arange(len(v) - 1)
        ua, ub, uc, ud = U(n, m), U(n + 1, m), U(n + 1, m + 1), U(n, m + 1)
        P = np.stack([a, b, c, a, c, d], 2).reshape(-1, 3, 3)
        uv = np.stack([ua, ub, uc, ua, uc, ud], 2).reshape(-1, 3, 2)
        self._zet(mat, P, uv, kleur)

    def palen(self, mat, L, buiten, om, half, laag, hoog, kleur, naar=0.0):
        """Vierkante palen langs de lijn, om de zoveel meter."""
        L = np.asarray(L, float)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]
        n = max(1, int(round(s[-1] / om)))
        q = np.linspace(0, s[-1], n + 1)
        C = np.stack([np.interp(q, s, L[:, k]) for k in range(3)], 1)
        B = np.stack([np.interp(q, s, buiten[:, k]) for k in range(2)], 1)
        B /= np.maximum(1e-6, np.linalg.norm(B, axis=1, keepdims=True))
        h = np.interp(q, s, np.broadcast_to(hoog, len(L)))
        n3, t3 = np.stack([B[:, 0], 0 * q, B[:, 1]], 1), np.stack([-B[:, 1], 0 * q, B[:, 0]], 1)
        C = C + n3 * naar
        k = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * half
        voet = C[:, None] + n3[:, None] * k[None, :, :1] + t3[:, None] * k[None, :, 1:]
        A, Z = voet + [0, laag, 0], voet + np.stack([0 * h, h, 0 * h], 1)[:, None]
        P = []
        for i in range(4):
            j = (i + 1) % 4
            P += [np.stack([A[:, i], A[:, j], Z[:, j]], 1), np.stack([A[:, i], Z[:, j], Z[:, i]], 1)]
        P += [np.stack([Z[:, 0], Z[:, 1], Z[:, 2]], 1), np.stack([Z[:, 0], Z[:, 2], Z[:, 3]], 1)]
        P = np.concatenate(P)
        self._zet(mat, P, P[..., :2], kleur)

    # ---------------------------------------------------------------- soorten
    def vangrail(self, L, buiten):
        """W-profiel op palen om de 4 m; de laatste 6 m loopt aan beide kanten de grond in."""
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]
        af = np.minimum(s, s[-1] - s)
        u = np.clip(af / 6.0, 0, 1)
        zak = -0.72 * (1 - u * u * (3 - 2 * u))
        pr = np.tile(np.array(W_PROFIEL), (len(L), 1, 1))
        pr[..., 1] += zak[:, None]
        pr[..., 0] += (0.35 * (1 - u))[:, None]  # het eind buigt iets van de weg af
        self.trek("metal", L, buiten, pr, STAAL)
        self.palen("metal", L, buiten, 4.0, 0.045, -0.4, np.maximum(-0.1, 0.70 + zak), STAAL * 0.9, naar=0.07)
        self.meters += float(s[-1])

    def muur(self, L, buiten, hoog, kleur=STEEN):
        """Keermuur; hoog: hoogte per punt. Aan de uiteinden loopt hij af."""
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]
        u = np.clip(np.minimum(s, s[-1] - s) / 5.0, 0, 1)
        h = np.asarray(hoog) * (0.25 + 0.75 * u)
        nul, dik = np.zeros(len(h)), np.full(len(h), 0.42)
        pr = np.stack(
            [
                np.stack([nul, nul - 0.5], 1),
                np.stack([nul, h], 1),
                np.stack([dik, h], 1),
                np.stack([dik, nul - 0.5], 1),
            ],
            1,
        )
        self.trek("stone", L, buiten, pr, kleur)
        # deksteen
        pr = np.stack(
            [
                np.stack(q, 1)
                for q in ((nul - 0.05, h), (nul - 0.05, h + 0.09), (dik + 0.05, h + 0.09), (dik + 0.05, h))
            ],
            1,
        )
        self.trek("stone", L, buiten, pr, kleur * 1.08, dicht=True)

    def leuning(self, L, buiten, kleur):
        """Brugleuning: regels en palen, met een betonnen rand langs het dek."""
        self.trek(
            "concrete",
            L,
            buiten,
            [(-0.02, 0.12), (0.26, 0.12), (0.26, -0.5), (-0.02, -0.5)],
            np.full(3, 0.70),
            dicht=True,
        )
        for y, b, d in ((1.05, 0.05, 0.045), (0.74, 0.022, 0.022), (0.46, 0.022, 0.022), (0.2, 0.022, 0.022)):
            self.trek(
                "metal",
                L,
                buiten,
                [(0.12 - b, y - d), (0.12 - b, y + d), (0.12 + b, y + d), (0.12 + b, y - d)],
                kleur,
                dicht=True,
            )
        self.palen("metal", L, buiten, 2.0, 0.035, 0.1, 1.03, kleur, naar=0.12)


def langs_route(weg, a, b, kant, afstand, hoogte):
    """Lijn naast de route van routepunt a tot b (kant 1 of -1), op 'afstand' m van de wegrand."""
    i = np.arange(a, b)
    n = np.stack([-weg.tng[i, 1], weg.tng[i, 0]], 1) * kant
    P = weg.P[i] + n * (weg.rw[i, None] / 2 + afstand)
    return np.stack([P[:, 0], hoogte(P, i), P[:, 1]], 1), n


def los(P, stap=2.0):
    """Een lijn van de kaart: vloeiend, met per punt de richting naar rechts."""
    P = vloeiend.lijn(np.asarray(P, float), stap, straal=4.0)
    d = np.gradient(P, axis=0)
    d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
    return P, np.stack([-d[:, 1], d[:, 0]], 1)
