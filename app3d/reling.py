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
    def brugdek(self, L, buiten, half):
        """Onderzijde van het rijdek, met twee langsdragers. De eigen weg vormt het asfalt."""
        half = np.broadcast_to(half, len(L))

        def balk(midden, breed, y0, y1, kleur):
            a = midden - breed / 2
            b = midden + breed / 2
            profiel = np.array([np.stack([a, a, b, b], 1), np.broadcast_to([y0, y1, y1, y0], (len(L), 4))]).transpose(
                1, 2, 0
            )
            self.trek('concrete', L, buiten, profiel, kleur, True)

        balk(half * 0, half * 2, -0.37, -0.068, np.array([0.59, 0.578, 0.533]))
        for s in (-1, 1):
            balk(s * half * 0.72, 0.31, -0.79, -0.365, np.array([0.47, 0.456, 0.415]))

    def brug(self, L, buiten, kleur, soort="staal"):
        """Dezelfde stijl aan weerskanten. Een vakwerk of boog vraagt een expliciet kaartkenmerk."""
        hout = np.array([0.49, 0.329, 0.205])

        def balk(mat, x, y, breed, hoog, c):
            y = np.broadcast_to(y, len(L))
            pr = np.tile(
                [[-breed / 2, -hoog / 2], [-breed / 2, hoog / 2], [breed / 2, hoog / 2], [breed / 2, -hoog / 2]],
                (len(L), 1, 1),
            )
            pr[..., 0] += x
            pr[..., 1] += y[:, None]
            self.trek(mat, L, buiten, pr, c, True)

        if soort in ("steen", "beton"):
            gemetseld = soort == "steen"
            mat = "stone" if gemetseld else "concrete"
            balk(mat, 0.164, 0.242, 0.314, 1.42, STEEN * 0.87 if gemetseld else np.full(3, 0.67))
            balk("concrete", 0.162, 1.01, 0.378, 0.126, np.full(3, 0.75))
            if gemetseld:
                self.palen(mat, L, buiten, 4, 0.192, -0.45, 1.167, STEEN, naar=0.165)
            else:
                self.palen("metal", L, buiten, 2.4, 0.035, 1.067, 1.235, kleur, naar=0.114)
                balk("metal", 0.114, 1.232, 0.105, 0.069, kleur)
            return
        if soort == "hout":
            balk("concrete", 0.119, -0.181, 0.27, 0.603, np.full(3, 0.66))
            self.palen("trim", L, buiten, 1.62, 0.075, 0.094, 1.201, hout * 0.85, naar=0.128)
            for y in (0.378, 0.771, 1.132):
                balk("trim", 0.017, y, 0.075, 0.144, hout)
            balk("trim", 0.116, 1.226, 0.236, 0.065, hout * 1.13)
            return
        self.leuning(L, buiten, kleur)
        if soort not in ('boog', 'vakwerk'):
            return
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L[:, [0, 2]], axis=0), axis=1))]
        if s[-1] < 7:
            return
        overspanningen = max(1, round(s[-1] / 66))
        hoogte = np.clip(s[-1] / overspanningen * 0.148, 1.51, 6.6)
        staal = np.array([0.22, 0.354, 0.386]) if soort == 'boog' else np.array([0.43, 0.22, 0.151])
        balk("metal", 0.306, 0.011, 0.217, 0.34, staal)
        if soort == "boog":
            y = 0.19 + hoogte * abs(np.sin(np.pi * s / s[-1] * overspanningen))
            balk("metal", 0.306, y, 0.229, 0.264, staal)
            self.palen("metal", L, buiten, 2.32, 0.031, 0.13, y, STAAL, naar=0.306)
        else:
            balk("metal", 0.306, hoogte, 0.206, 0.191, staal)
            # Laat de diagonalen de boven- en onderligger precies op een routepunt raken.
            n = min(len(L) - 1, max(2, round(s[-1] / 3.4)))
            r = np.rint(np.linspace(0, len(L) - 1, n + 1)).astype(int)
            y = np.interp(s, s[r], np.where(np.arange(n + 1) % 2, hoogte, 0.088))
            balk("metal", 0.299, y, 0.139, 0.166, staal * 0.96)
            self.palen("metal", L, buiten, s[-1] / n, 0.045, 0.099, hoogte, staal, naar=0.306)

    def vangrail(self, L, buiten, soort="staal"):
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
        if soort == "dubbel":
            pr[..., 1] -= 0.338
            self.trek("metal", L, buiten, pr, STAAL * 0.96)
        elif soort in ("hout", "motor"):
            hout = soort == "hout"
            y = 0.597 if hout else 0.268
            x = -0.121 if hout else -0.041
            dik = 0.041 if hout else 0.012
            pr = np.tile(
                [(x - dik, y - 0.152), (x - dik, y + 0.152), (x + dik, y + 0.152), (x + dik, y - 0.152)], (len(L), 1, 1)
            )
            pr[..., 0] += (0.35 * (1 - u))[:, None]
            pr[..., 1] += zak[:, None]
            self.trek(
                "trim" if hout else "metal",
                L,
                buiten,
                pr,
                np.array([0.52, 0.343, 0.193]) if hout else STAAL * 0.91,
                True,
            )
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


def railtype(tags):
    """Welk soort vangrail staat hier volgens de kaart?"""
    if tags.get("motorcycle:protection") == "yes" or tags.get("guard_rail") == "motorcycle":
        return "motor"
    if tags.get("material") in ("wood", "timber"):
        return "hout"
    if tags.get("guard_rail") == "double":
        return "dubbel"
    return "staal"


def brugtype(wegen, midden):
    """Wat voor brug ligt er bij `midden` (boog, vakwerk), of van welk materiaal is hij? Kijkt naar de dichtstbijzijnde brug op de kaart."""
    from shapely.geometry import LineString, Point

    q = Point(midden)
    tags = None
    beste = 7.0
    for p, t in wegen:
        if t.get('bridge', 'no') in ('no', 'false', '0') or len(p) < 2:
            continue
        d = LineString(p).distance(q)
        if d < beste:
            beste, tags = d, t
    t = tags or {}
    vorm = t.get('bridge:structure')
    if vorm in ('through_arch', 'tied_arch', 'bowstring'):
        return 'boog'
    if vorm == 'truss':
        return 'vakwerk'
    return {
        'wood': 'hout',
        'timber': 'hout',
        'stone': 'steen',
        'brick': 'steen',
        'masonry': 'steen',
        'concrete': 'beton',
    }.get(t.get('bridge:material', t.get('material')), 'staal')
