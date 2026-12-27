"""Nagebootst trainingsgebied (geen internet nodig): twee heuvels, een dorp in het dal en negen wegen omhoog.

De wegen hebben de vorm waarin Overpass ze geeft, met knooppuntnummers. De hoogte komt uit een formule."""

import math

import numpy as np

LAT0, LON0 = 47.5, 8.9  # buiten Nederland, zodat het AHN niet nodig is
KY = 111320.0
KX = KY * math.cos(math.radians(LAT0))


def hoogte(x, y):
    """Meters, x = oost en y = noord van het midden."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    a = 95 * np.exp(-((x + 700) ** 2 / 620**2 + (y - 200) ** 2 / 700**2))
    b = 48 * np.exp(-((x - 1050) ** 2 / 380**2 + (y + 150) ** 2 / 420**2))
    return 60 + a + b + 1.2 * np.sin(x / 330) * np.cos(y / 410)


class NepDEM:
    bron = "formule"

    def sample(self, lat, lon):
        return hoogte((np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY).astype(np.float32)


def hoogte_klein(x, y):
    """Eén steil heuveltje van 34 m, zoals de VAM-berg."""
    r = np.hypot(np.asarray(x, float), np.asarray(y, float) * 1.15)
    return 12 + 34 * np.clip(1.25 - np.clip(r / 330, 0.25, 1.25), 0, 1)


class NepDEMKlein:
    bron = "formule"

    def sample(self, lat, lon):
        return hoogte_klein((np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY).astype(np.float32)


KLEIN = dict(
    id="klein",
    naam="Klein heuveltje",
    streek="Nergens",
    lat=LAT0,
    lon=LON0,
    straal=2.0,
    km=11,
    duur=(45, 130),
    tekst="Een heuveltje.",
    klimmen=[("Kort en steil", 330, 33)],
)


def wegen_klein():
    """Een rondweg om het heuveltje, vijf wegen omhoog en een lus het land in."""
    rond = [(520 * math.cos(t), 480 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 41)]
    rond[-1] = rond[0]
    els, nummer = [], {}
    lijst = [
        ("Rondweg", "tertiary", rond),
        ("Buitenweg", "tertiary", [rond[0], (1500, -200), (1700, 700), (700, 1100), rond[10]]),
    ]
    for i, naam in ((0, "Oostpad"), (8, "Noordpad"), (17, "Westpad"), (25, "Zuidpad"), (33, "Kasseipad")):
        lijst.append(
            (naam, "cycleway", [rond[i], tuple(np.array(rond[i]) * 0.55), tuple(np.array(rond[i]) * 0.2), (0.0, 0.0)])
        )
    for i, (naam, soort, pts) in enumerate(lijst):
        ids = [nummer.setdefault((round(x, 2), round(y, 2)), 1 + len(nummer)) for x, y in pts]
        g = [dict(lat=LAT0 + y / KY, lon=LON0 + x / KX) for x, y in pts]
        els.append(
            dict(
                type="way", id=i + 1, nodes=ids, tags={"highway": soort, "name": naam, "surface": "asphalt"}, geometry=g
            )
        )
    return els


GEBIED = dict(
    id="test",
    naam="Testheuvels",
    streek="Nergens",
    lat=LAT0,
    lon=LON0,
    straal=2.6,
    km=22,
    duur=(120, 330),
    tekst="Twee heuvels en een dorp.",
    klimmen=[("Grote heuvel", 1200, 85)],
)


def wegen(huizen=True):
    """Overpass-elementen: een ringweg, wegen over beide heuvels, een zandpad en een privéweg die niet mee mogen doen."""
    top_a, top_b = (-700, 200), (1050, -150)
    ring = [(1900 * math.cos(t) - 50, 1500 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 73)]
    ring[-1] = ring[0]

    def straal(top, i, bocht=0.0):
        """Weg van ringpunt i naar een top, met een flauwe bocht."""
        a, b = np.array(ring[i]), np.array(top)
        d = b - a
        dwars = np.array([-d[1], d[0]])
        t = np.linspace(0, 1, 15)[:, None]
        return [tuple(p) for p in a + d * t + dwars * bocht * np.sin(math.pi * t)]

    lijst = [
        ("Ringweg", "tertiary", ring, {}),
        ("Noordweg", "unclassified", straal(top_a, 22, 0.12), {}),
        ("Westweg", "unclassified", straal(top_a, 36, -0.10), {}),
        ("Zuidweg", "unclassified", straal(top_a, 50, 0.14), {}),
        ("Kasseiweg", "residential", straal(top_a, 29, 0.10), {"surface": "sett"}),
        ("Oostweg", "unclassified", straal(top_b, 2, 0.10), {}),
        ("Bergweg", "unclassified", straal(top_b, 64, -0.12), {}),
        ("Kerkweg", "residential", straal(top_b, 10, 0.10), {}),
        ("Zadelweg", "tertiary", [top_a, (-350, 260), (0, 180), (350, 60), (700, -40), top_b], {}),
        ("Zandpad", "track", straal(top_a, 43, 0.05), {"surface": "sand"}),
        ("Privélaan", "service", straal(top_b, 58, 0.05), {"access": "private"}),
    ]
    nummer: dict = {}
    els = []
    for i, (naam, soort, pts, extra) in enumerate(lijst):
        ids = [nummer.setdefault((round(x, 2), round(y, 2)), 1000 + len(nummer)) for x, y in pts]
        els.append(
            dict(
                type="way",
                id=i + 1,
                nodes=ids,
                tags={"highway": soort, "name": naam, "surface": "asphalt", **extra},
                geometry=[dict(lat=LAT0 + y / KY, lon=LON0 + x / KX) for x, y in pts],
            )
        )
    if huizen:
        rng = np.random.default_rng(4)
        for j in range(70):  # een dorp aan de ringweg
            i = 40 + int(rng.integers(0, 14))
            p, q = np.array(ring[i]), np.array(ring[i + 1])
            u = (q - p) / np.linalg.norm(q - p)
            n = np.array([-u[1], u[0]]) * (1 if j % 2 else -1)
            c = p + (q - p) * rng.random() + n * rng.uniform(16, 24)
            w, d = rng.uniform(4, 6), rng.uniform(4, 5.5)
            hoek = [c + u * a * w + n * b * d for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
            els.append(
                dict(
                    type="way",
                    id=500 + j,
                    tags={"building": "house"},
                    geometry=[dict(lat=LAT0 + y / KY, lon=LON0 + x / KX) for x, y in hoek],
                )
            )
    return els


ZWO = """<workout_file><name>{naam}</name><workout>
<Warmup Duration="720" PowerLow="0.45" PowerHigh="0.72"/>
<IntervalsT Repeat="{n}" OnDuration="{aan}" OffDuration="{uit}" OnPower="{p}" OffPower="0.5"/>
<Cooldown Duration="480" PowerLow="0.6" PowerHigh="0.4"/></workout></workout_file>"""


def zwo(naam="5 x 3 min", n=5, aan=180, uit=240, p=1.15):
    return ZWO.format(naam=naam, n=n, aan=aan, uit=uit, p=p)


GROOT = dict(id="groot", naam="Groot", streek="Nergens", lat=LAT0, lon=LON0, straal=10.0, km=85, duur=(90, 600))


def _heuvels():
    rng = np.random.default_rng(3)
    return [(*rng.uniform(-10000, 10000, 2), rng.uniform(45, 120), rng.uniform(600, 1500)) for _ in range(34)]


def hoogte_groot(x, y, heuvels=tuple(_heuvels())):
    return 40 + sum(h * np.exp(-((x - a) ** 2 + (y - b) ** 2) / 2 / s**2) for a, b, h, s in heuvels)


class NepDEMGroot:
    bron = "formule"

    def sample(self, lat, lon):
        return hoogte_groot((np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY).astype(np.float32)


def wegen_groot(stap=620):
    """Een rommelig raster van landwegen, 20 bij 20 km, waar een kwart van de verbindingen ontbreekt."""
    rng = np.random.default_rng(5)
    n = int(20000 / stap)
    P = {(i, j): np.array([i, j]) * stap - 10000 + rng.normal(0, 150, 2) for i in range(n + 1) for j in range(n + 1)}
    soorten, els = ("residential", "unclassified", "tertiary", "secondary"), []
    for (i, j), p in P.items():
        for b in ((i + 1, j), (i, j + 1)):
            if b not in P or rng.random() > 0.74:
                continue
            pts = [p + (P[b] - p) * f + rng.normal(0, 15, 2) * (0 < f < 1) for f in np.linspace(0, 1, 6)]
            ids = [i * 1000 + j, *(10**7 + 10 * len(els) + k for k in range(4)), b[0] * 1000 + b[1]]
            geo = [dict(lat=LAT0 + y / KY, lon=LON0 + x / KX) for x, y in pts]
            tags = dict(highway=soorten[int(rng.integers(4))], name=f"Weg {len(els)}")
            els.append(dict(type="way", id=len(els), nodes=ids, tags=tags, geometry=geo))
    return els
