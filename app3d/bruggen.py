"""Bruggen over kanalen, vaarten en grachten (15.5).

Tot en met 15.4 kreeg water alleen een brug als de weg in OpenStreetmap bridge=yes had, en dan nog legde de eigen weg van de
route er een dam in. Nu is elke kruising van een weg met water een brug, tenzij het water daar door een duiker loopt.

  kruisingen(lijn, water)   stukken van een weg boven water: [(s0, s1), ...] in m langs de lijn
  Bruggen                   de bruggen van zijwegen: hoogte van het dek (zijwegen.py) en wat eronder zit (world.py)"""

import numpy as np
from scipy.spatial import cKDTree

LANGST = 80.0  # m; langer is geen brug maar een weg die langs of door het water getekend is
RAND = 2.4  # m naast de rijbaan die nog op de brug hoort (stoep, berm)


def kruisingen(P, water, langst=LANGST):
    """Waar loopt lijn P over water? -> [(van, tot)] in meters langs de lijn. Langer dan `langst` is geen brug maar een
    weg langs het water of een fout in de kaart."""
    from shapely.geometry import LineString

    if len(P) < 2:
        return []
    L = LineString(P)
    if L.length < 3 or not L.intersects(water):
        return []
    uit = []
    snede = L.intersection(water)
    for g in getattr(snede, "geoms", [snede]):
        if g.geom_type != "LineString" or not 2.0 < g.length < langst:
            continue
        from shapely import Point

        a, b = sorted(L.project(Point(q)) for q in (g.coords[0], g.coords[-1]))
        if uit and a - uit[-1][1] < 6:  # een eilandje of paal in het water
            uit[-1] = (uit[-1][0], b)
        else:
            uit.append((a, b))
    return [(max(0.0, a - 1.6), min(L.length, b + 1.6)) for a, b in sorted(uit) if b - a < langst]


class Bruggen:
    """Alle bruggen in de wereld: hoe hoog het dek ligt, en de landhoofden, pijlers en leuningen eronder en ernaast."""

    def __init__(self):
        self.lijst = []  # dict(P = dek om de halve meter, w, s, L, y0, y1)
        self.boom = None

    def erbij(self, P, w, s0, s1):
        """Voegt een brug toe van s0 tot s1 langs lijn P. Een brug die er al ligt, wordt overgeslagen: de kaart kent hem
        soms als weg én als fietspad."""
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        q = np.linspace(s0, s1, max(3, int((s1 - s0) / 0.5) + 1))
        D = np.stack([np.interp(q, s, P[:, k]) for k in (0, 1)], 1)
        if self.lijst and min(np.hypot(*(b["P"].mean(0) - D.mean(0))) for b in self.lijst) < 3:
            return
        self.lijst.append(dict(P=D, w=float(w), s=q - s0, L=float(s1 - s0)))
        self.boom = None

    def vast(self, hoogte):
        """hoogte(P): de grond. Het dek ligt tussen de hoogten van beide oevers, met een lichte bolling."""
        for b in self.lijst:
            d = b["P"][-1] - b["P"][0]
            d /= max(1e-6, np.hypot(*d))
            b["y0"], b["y1"] = (
                float(np.max(hoogte(np.array([p, p + v])))) for p, v in ((b["P"][0], -d * 2.5), (b["P"][-1], d * 2.5))
            )
        if self.lijst:
            self.boom = cKDTree(np.concatenate([b["P"] for b in self.lijst]))
            self.nr = np.concatenate([np.full(len(b["P"]), i) for i, b in enumerate(self.lijst)])
            self.t = np.concatenate([b["s"] / b["L"] for b in self.lijst])

    def dek(self, P, y, lift=0.0):
        """Hoogte y van punten P op het dek zetten als ze op een brug liggen."""
        if self.boom is None:
            return y
        P = np.atleast_2d(P)
        d, i = self.boom.query(P)
        half = np.array([b["w"] / 2 + RAND for b in self.lijst])[self.nr[i]]
        y0, y1 = (np.array([b[k] for b in self.lijst])[self.nr[i]] for k in ("y0", "y1"))
        bol = np.array([min(0.35, 0.012 * b["L"]) for b in self.lijst])[self.nr[i]]
        t = self.t[i]
        op = (d < half) & (t > 0) & (t < 1)
        return np.where(op, y0 + (y1 - y0) * t + bol * 4 * t * (1 - t) + lift, y)

    def bouw(self, lijnen, doos, peil, kleur):
        """Leuningen, landhoofden en pijlers. doos(mat, midden, langs, dwars, l, h, b, kleur) tekent een blok."""
        for b in self.lijst:
            P, L = b["P"], b["L"]
            d = np.gradient(P, axis=0)
            d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
            n = np.stack([-d[:, 1], d[:, 0]], 1)
            y = self.dek(P, np.full(len(P), b["y0"]))
            y[0], y[-1] = b["y0"], b["y1"]
            stap = max(1, int(round(1.0 / max(0.1, L / (len(P) - 1)))))
            k = np.unique(np.r_[np.arange(0, len(P), stap), len(P) - 1])
            for s in (-1, 1):
                Q = P[k] + n[k] * s * (b["w"] / 2 + 0.15)
                if b["w"] >= 1.2:
                    lijnen.leuning(np.stack([Q[:, 0], y[k] + 0.1, Q[:, 1]], 1), n[k] * s, kleur)
            onder = peil(P[len(P) // 2])
            onder = min(b["y0"], b["y1"]) - 2.0 if onder is None else onder - 0.8
            grijs = np.array([0.46, 0.45, 0.42])
            hoofd = [(0, 1), (len(P) - 1, -1)]
            pijlers = [(int(len(P) * (i + 1) / (m + 1)), 0) for m in [int(L // 14)] for i in range(m)]
            for i, kant in hoofd + pijlers:
                t3, n3 = np.array([d[i, 0], 0, d[i, 1]]), np.array([n[i, 0], 0, n[i, 1]])
                h = y[i] - 0.1 - onder
                if h < 0.3:
                    continue
                m3 = np.array([P[i, 0], onder + h / 2, P[i, 1]]) + t3 * kant * 0.2
                doos("concrete", m3, t3, n3, 1.4 if kant else 0.6, h, b["w"] + (0.5 if kant else -0.2), grijs)
            # liggers onder het dek
            t3, n3 = (
                np.array([d[len(d) // 2, 0], 0, d[len(d) // 2, 1]]),
                np.array([n[len(n) // 2, 0], 0, n[len(n) // 2, 1]]),
            )
            m = P[len(P) // 2]
            doos(
                "concrete",
                np.array([m[0], (b["y0"] + b["y1"]) / 2 - 0.3, m[1]]),
                t3,
                n3,
                L - 1.0,
                0.5,
                b["w"],
                grijs * 0.8,
            )
