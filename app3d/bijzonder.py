"""Gebouwen die geen doos met een dak zijn (15.5): overkapping, tank, trafohuisje, stacaravan, woonboot, garageboxen,
blokhut, bunker, tribune, parkeergarage, huis in aanbouw, moskee, schoorsteen, hooiberg.

Een flink deel van de panden in OpenStreetMap heeft zo'n eigen vorm. Tot en met 15.4 werd het allemaal een huis of een schuur.
  soort(t, P, area)     -> naam van de vorm, of None: dan is het een gewoon gebouw (bouwstijl.py)
  maak(naam, out, ...)  tekent de vorm in de bouwdoos (buildings.Out)
Een nieuwe vorm: 1) waarde in SOORT, 2) een functie met dezelfde naam. MODEL: panden die een kant-en-klaar model krijgen."""

import math

import numpy as np

UP = np.array([0.0, 1.0, 0.0])
SOORT = {
    'overkapping': 'roof carport canopy car_port shelter',
    'tank': 'storage_tank silo tank digester gasometer slurry_tank water_tank',
    'trafo': 'transformer_tower transformer substation service',
    'stacaravan': 'static_caravan mobile_home caravan trailer container',
    'woonboot': 'houseboat boathouse_floating',
    'garagebox': 'garages',
    'blokhut': 'cabin hut allotment_house summer_house gazebo beach_hut tree_house',
    'bunker': 'bunker',
    'tribune': 'grandstand bleachers',
    'parkeergarage': 'parking garage_multistorey',
    'aanbouw': 'construction',
    'moskee': 'mosque',
    'schoorsteen': 'chimney',
    'hooiberg': 'hayloft hay_barn haystack',
}
TABEL = {v: s for s, vs in SOORT.items() for v in vs.split()}
MODEL = {
    ('building', 'windmill'): 'molen',
    ('man_made', 'windmill'): 'molen',
    ('building', 'water_tower'): 'watertoren',
    ('man_made', 'water_tower'): 'watertoren',
}
RAL = {  # lineaire kleuren
    'groen': (0.03, 0.10, 0.055),
    'wit': (0.80, 0.80, 0.76),
    'creme': (0.72, 0.66, 0.52),
    'grijs': (0.34, 0.35, 0.35),
    'donker': (0.05, 0.055, 0.06),
    'beton': (0.52, 0.51, 0.48),
    'zink': (0.42, 0.44, 0.45),
    'oranje': (0.75, 0.20, 0.03),
    'geel': (0.75, 0.48, 0.04),
}


def model(t):
    return next((m for (k, v), m in MODEL.items() if t.get(k) == v), None)


def rondheid(P, area):
    om = np.hypot(*(np.roll(P, -1, 0) - P).T).sum()
    return 4 * math.pi * area / max(om * om, 1e-6)


def soort(t, P, area, n100=99):
    """Welke bijzondere vorm hoort bij dit gebouw (tank, garagebox, parkeergarage, ...)? None is een gewoon gebouw.
    `n100` = aantal gebouwen binnen 100 meter: een rond pand in het open veld is een tank."""
    b = t.get('building', '')
    if t.get('amenity') == 'fuel' or t.get('covered') == 'canopy':
        return 'overkapping'
    if t.get('amenity') == 'parking' and t.get('parking') == 'multi-storey':
        return 'parkeergarage'
    if t.get('man_made') == 'chimney':
        return 'schoorsteen'
    if t.get('man_made') in ('storage_tank', 'silo', 'gasometer'):
        return 'tank'
    if t.get('amenity') == 'place_of_worship' and t.get('religion') == 'muslim' and area > 90:
        return 'moskee'
    if t.get('power') in ('substation', 'transformer') and area < 60:
        return 'trafo'
    s = TABEL.get(b)
    if s == 'aanbouw' and (t.get('gf_vorm') or t.get('start_date')):
        return None  # de kaart loopt achter: het gebouwregister kent het dak al, dus het staat er gewoon
    if s == 'trafo' and area > 45:
        return None
    if s == 'stacaravan' and area > 140 or s == 'blokhut' and area > 160 or s == 'garagebox' and area < 40:
        return None
    if s:
        return s
    # een (bijna) rond pand in het buitengebied is een mestsilo of tank
    if (
        b in ('yes', 'farm_auxiliary', 'industrial')
        and len(P) >= 9
        and 25 < area < 1500
        and n100 < 14
        and rondheid(P, area) > 0.955
    ):
        return 'tank'
    return None


class Vorm:
    """Het grondvlak met handige hulpjes: rechthoek, randen, vloeren."""

    def __init__(self, out, P, y, area, rect, rng):
        self.o, self.P, self.y, self.area, self.r = out, np.asarray(P, float), y, area, rng
        (cx, cz), (w, d), hoek = rect
        if w < d:
            w, d, hoek = d, w, hoek + 90
        a = math.radians(hoek)
        self.c = np.array([cx, 0.0, cz])
        self.t, self.n = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        self.L, self.B = float(w), float(d)

    def blok(self, mat, x, y, z, sx, sy, sz, k, back=True):
        """Blok in het stelsel van de rechthoek: x langs, z dwars, y vanaf de vloer (midden)."""
        self.o.box(
            mat,
            self.c + self.t * x + self.n * z + UP * (self.y + y),
            self.t,
            self.n,
            sx,
            sy,
            sz,
            np.asarray(k, float),
            back,
        )

    def vlak(self, mat, y, k, onder=False, P=None):
        """Een vlakke plaat op hoogte `y` boven de grond, in de vorm van het grondvlak. `onder` = naar beneden
        gericht."""
        import mapbox_earcut as earcut

        P = self.P if P is None else P
        tri = earcut.triangulate_float64(P.astype(np.float64), np.array([len(P)], np.uint32))
        a = np.array([[P[i][0], self.y + y, P[i][1]] for i in tri]).reshape(-1, 3, 3)
        if not len(a):
            return
        ny = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])[:, 1]
        om = (ny < 0) != onder
        a[om] = a[om][:, ::-1]
        a = a.reshape(-1, 3)
        self.o.tri(mat, list(a), [(v[0], v[2]) for v in a], np.asarray(k, float))

    def rand(self, P=None):
        """Loopt langs de randen van het grondvlak. -> (begin, eind, lengte, richting, normaal naar buiten) per rand"""
        P = self.P if P is None else P
        om = np.dot(P[:, 0], np.roll(P[:, 1], -1)) - np.dot(P[:, 1], np.roll(P[:, 0], -1)) > 0
        Q = P[::-1] if om else P
        for a, b in zip(Q, np.roll(Q, -1, 0)):
            L = float(np.hypot(*(b - a)))
            if L > 0.05:
                t = np.array([(b - a)[0], 0, (b - a)[1]]) / L
                yield a, b, L, t, np.array([-t[2], 0, t[0]])

    def band(self, mat, y0, y1, k, uit=0.0, P=None):
        """Wand rondom van hoogte y0 tot y1."""
        for a, b, L, t, n in self.rand(P):
            p, q = np.array([a[0], self.y, a[1]]) + n * uit, np.array([b[0], self.y, b[1]]) + n * uit
            self.o.quad(mat, p + UP * y0, q + UP * y0, q + UP * y1, p + UP * y1, np.asarray(k, float))

    def ring(self, straal, n=24):
        h = np.arange(n) * 2 * math.pi / n
        return self.c[[0, 2]] + np.stack([np.cos(h), np.sin(h)], 1) * straal

    def draai(self, mat, prof, k, n=20, m=None, fase=0.0):
        """Omwenteling om het midden: prof = [(straal, hoogte), ...] van onder naar boven."""
        m = self.c if m is None else m
        h = fase - np.arange(n + 1) * 2 * math.pi / n
        for (r0, y0), (r1, y1) in zip(prof[:-1], prof[1:]):
            for a, b in zip(h[:-1], h[1:]):
                p = lambda r, y, q: m + np.array([math.cos(q) * r, self.y + y, math.sin(q) * r])
                if r1 < 1e-6:
                    v = [p(r0, y0, a), p(r0, y0, b), p(0, y1, a)]
                    self.o.tri(mat, v, [(0, 0), (1, 0), (0.5, 1)], np.asarray(k, float))
                else:
                    self.o.quad(mat, p(r0, y0, a), p(r0, y0, b), p(r1, y1, b), p(r1, y1, a), np.asarray(k, float))

    def zadel(self, mat, y, hoog, k, over=0.25, kop=None):
        """Zadeldak over de rechthoek, nok langs. kop = (materiaal, kleur) van de topgevels."""
        lx, lz = self.L / 2 + over, self.B / 2 + over
        p = lambda x, h, z: self.c + self.t * x + self.n * z + UP * (self.y + h)
        zak = over * hoog / max(0.3, self.B / 2)
        for s in (1, -1):
            q = [
                p(-lx * s, y - zak, lz * s),
                p(lx * s, y - zak, lz * s),
                p(lx * s, y + hoog, 0),
                p(-lx * s, y + hoog, 0),
            ]
            d = float(np.hypot(lz, hoog + zak))
            self.o.quad(mat, *q, np.asarray(k, float), [(0, 0), (2 * lx, 0), (2 * lx, d), (0, d)])
        if kop:
            for s in (1, -1):
                v = [
                    p(self.L / 2 * s, y, self.B / 2 * -s),
                    p(self.L / 2 * s, y, self.B / 2 * s),
                    p(self.L / 2 * s, y + hoog, 0),
                ]
                n = np.cross(v[1] - v[0], v[2] - v[0])
                if n @ (self.t * s) < 0:
                    v = [v[1], v[0], v[2]]
                self.o.tri(kop[0], v, [(0, 0), (self.B, 0), (self.B / 2, hoog)], np.asarray(kop[1], float))


def overkapping(v, t):
    """Dak op palen, open eronder: carport, abri, tankstation, overdekte fietsenstalling."""
    tank = t.get('amenity') == 'fuel'
    h = 4.6 if tank else 2.45 if v.area < 60 else 3.6
    hout = not tank and v.area < 45 and v.r.random() < 0.6
    mat, k = ('eu_eiken', (0.62, 0.52, 0.42)) if hout else ('trim', RAL['wit'] if tank else RAL['zink'])
    dik = 0.7 if tank else 0.22
    v.vlak(mat, h, k, onder=True)
    v.vlak('eu_zink', h + dik, (0.5, 0.5, 0.5))
    v.band(
        'trim' if tank else mat,
        h,
        h + dik,
        np.array(RAL['oranje' if v.r.random() < 0.5 else 'groen']) * 2 if tank else k,
    )
    n = max(2, int(v.L / (6.5 if tank else 3.6)) + 1)
    d = max(0.0, v.B / 2 - (2.2 if tank else 0.15))
    for x in np.linspace(-v.L / 2 + (1.6 if tank else 0.15), v.L / 2 - (1.6 if tank else 0.15), n):
        for z in {d, -d}:
            v.blok(mat, x, h / 2 - 0.1, z, *([0.3] if tank else [0.13]), h + 0.2, 0.3 if tank else 0.13, k)
    if tank:  # pompeilanden
        for x in np.linspace(-v.L / 2 + 3.2, v.L / 2 - 3.2, max(1, n - 1)):
            v.blok('concrete', x, 0.12, 0, 3.4, 0.24, 1.1, RAL['beton'])
            for q in (-0.9, 0.9):
                v.blok('trim', x + q, 1.05, 0, 0.62, 1.65, 0.45, RAL['wit'])
                v.blok('trim', x + q, 1.45, 0, 0.5, 0.4, 0.5, RAL['donker'])


def tank(v, t):
    """Rond: mestsilo met een kegeldak, opslagtank, of een hoge voersilo."""
    r = math.sqrt(v.area / math.pi)
    hoog = float(str(t.get('height', 0)).split()[0] or 0) if str(t.get('height', '0'))[:1].isdigit() else 0
    if t.get('man_made') == 'silo' or t.get('building') == 'silo' or r < 2.6:
        h = hoog or max(7.0, r * 4.2)
        k = RAL['zink'] if v.r.random() < 0.6 else RAL['creme']
        v.draai('metal', [(r, -0.4), (r, h - r * 0.6), (r * 0.3, h), (0, h)], k)
        for y in np.arange(1.2, h - r * 0.6, 1.2):
            v.draai('metal', [(r + 0.03, y), (r + 0.03, y + 0.07)], np.array(k) * 0.7)
        return
    h = hoog or min(12.0, max(3.2, r * 0.42)) if t.get('man_made') else hoog or 3.4
    beton = v.r.random() < 0.6 and not t.get('man_made')
    k = RAL['beton'] if beton else RAL['wit']
    v.draai('concrete' if beton else 'metal', [(r, -0.4), (r, h)], k, 28)
    if beton:  # tentdak over de mestsilo
        v.draai(
            'metal',
            [(r + 0.05, h - 0.35), (r + 0.05, h), (0, h + r * 0.38)],
            RAL['groen' if v.r.random() < 0.6 else 'grijs'],
            28,
        )
    else:
        v.draai('metal', [(r, h), (r * 0.6, h + 0.25), (0, h + 0.4)], k, 28)
        v.draai('trim', [(r + 0.04, h - 0.1), (r + 0.04, h + 0.02)], RAL['zink'], 28)


def trafo(v, t):
    """Trafohuisje: klein, met groene deuren en roosters. Een oud exemplaar is een bakstenen torentje."""
    L, B = max(2.0, min(v.L, 6)), max(1.8, min(v.B, 4.5))
    toren = t.get('building') == 'transformer_tower'
    h = 7.2 if toren else 2.5
    mat, k = ('eu_klinker', (1, 1, 1)) if toren or v.r.random() < 0.45 else ('concrete', RAL['creme'])
    v.blok(mat, 0, h / 2 - 0.2, 0, L, h + 0.4, B, k)
    if toren:
        v.L, v.B = L, B
        v.zadel('eu_hollepan', h, 1.3, (0.45, 0.22, 0.16), 0.3, (mat, k))
        for s in (-1, 1):
            v.blok('trim', 0, h - 1.0, s * (B / 2 + 0.02), 1.0, 0.5, 0.05, RAL['donker'])
    else:
        v.blok('concrete', 0, h + 0.06, 0, L + 0.3, 0.14, B + 0.3, RAL['grijs'])
    for s in (-1, 1):
        w = min(1.7, L * 0.7)
        v.blok('trim', 0, 1.05, s * (B / 2 + 0.02), w, 2.1, 0.05, RAL['groen'])
        for y in np.arange(0.35, 1.9, 0.17):
            v.blok('trim', w * 0.25, y, s * (B / 2 + 0.05), w * 0.36, 0.05, 0.03, np.array(RAL['groen']) * 0.5)
        v.blok('trim', -w * 0.25, 1.45, s * (B / 2 + 0.055), 0.24, 0.24, 0.02, RAL['geel'])


def _raam(v, x, y, z, b, h, lijst=(0.8, 0.8, 0.78)):
    s = math.copysign(1, z)
    v.blok('trim', x, y, z + s * 0.02, b + 0.14, h + 0.14, 0.05, lijst)
    v.blok('glass', x, y, z + s * 0.035, b, h, 0.05, (0.09, 0.12, 0.14))


def stacaravan(v, t):
    """Stacaravan of chalet: licht paneel, flauw dak, ramen rondom, treetje voor de deur."""
    L, B = max(5.5, min(v.L, 13)), max(2.6, min(v.B, 4.6))
    if t.get('building') == 'container':
        k = [RAL['groen'], (0.05, 0.12, 0.25), (0.35, 0.07, 0.04)][int(v.r.integers(3))]
        v.blok('metal', 0, 1.3, 0, min(L, 12.2), 2.6, 2.45, k)
        for x in np.arange(-L / 2 + 0.3, L / 2, 0.45):
            for s in (-1, 1):
                v.blok('metal', x, 1.3, s * 1.24, 0.2, 2.4, 0.05, np.array(k) * 0.75)
        return
    k = [RAL['creme'], RAL['wit'], (0.30, 0.36, 0.30), (0.42, 0.32, 0.22)][int(v.r.integers(4))]
    v.blok('trim', 0, 0.2, 0, L - 0.1, 0.75, B - 0.1, RAL['donker'])
    v.blok('eu_rabat', 0, 1.75, 0, L, 2.4, B, k)
    v.L, v.B = L, B
    v.zadel('eu_zink', 2.95, 0.55, (0.32, 0.31, 0.30), 0.18, ('eu_rabat', k))
    for s in (-1, 1):
        for x in np.linspace(-L / 2 + 1.1, L / 2 - 1.1, max(2, int(L / 2.6))):
            _raam(v, x, 1.95, s * B / 2, 1.05, 0.95)
    v.blok('trim', L * 0.12, 1.6, B / 2 + 0.03, 0.85, 1.95, 0.06, RAL['wit'])
    v.blok('eu_eiken', L * 0.12, 0.3, B / 2 + 0.5, 1.2, 0.18, 0.9, (0.5, 0.42, 0.34))


def woonboot(v, t):
    """Betonnen bak met een lage woning erop en een plat dak met een randje."""
    L, B = max(7.0, v.L), max(3.4, v.B)
    k = [(0.10, 0.16, 0.12), RAL['wit'], (0.42, 0.10, 0.06), (0.12, 0.15, 0.20), (0.36, 0.26, 0.17)][
        int(v.r.integers(5))
    ]
    v.blok('concrete', 0, -0.35, 0, L, 1.3, B, RAL['donker'])
    v.blok('eu_rabat', 0, 1.6, 0, L - 1.6, 2.7, B - 1.1, k)
    v.blok('trim', 0, 3.02, 0, L - 1.2, 0.18, B - 0.7, RAL['wit'])
    v.blok('eu_eiken', 0, 0.33, 0, L - 0.1, 0.06, B - 0.1, (0.46, 0.4, 0.33))
    for s in (-1, 1):
        for x in np.linspace(-L / 2 + 2.0, L / 2 - 2.0, max(2, int(L / 2.8))):
            _raam(v, x, 1.75, s * (B - 1.1) / 2, 1.5, 1.35)
        for x in np.linspace(-L / 2 + 0.2, L / 2 - 0.2, max(3, int(L / 2.0))):
            v.blok('metal', x, 0.75, s * (B / 2 - 0.08), 0.05, 0.85, 0.05, RAL['wit'])
        v.blok('metal', 0, 1.18, s * (B / 2 - 0.08), L - 0.2, 0.05, 0.05, RAL['wit'])
    for x in (-L / 4, L / 5):  # plantenbakken op het dak
        v.blok('eu_eiken', x, 3.28, B * 0.2, 1.2, 0.32, 0.4, (0.4, 0.3, 0.22))


def garagebox(v, t):
    """Rij garageboxen: plat dak, om de 2,8 m een kanteldeur."""
    h = 2.55
    v.band('eu_klinker', -0.5, h, (0.95, 0.92, 0.9))
    v.vlak('eu_zink', h + 0.02, (0.42, 0.42, 0.42))
    v.band('trim', h - 0.22, h + 0.12, RAL['zink'], 0.04)
    k = [RAL['wit'], RAL['groen'], (0.05, 0.10, 0.22), (0.30, 0.05, 0.04), RAL['grijs']][int(v.r.integers(5))]
    lang = max(L for _, _, L, _, _ in v.rand())
    for a, b, L, tt, n in v.rand():
        if L < max(5.0, 0.8 * lang):
            continue
        m = max(1, int(L / 2.8))
        for i in range(m):
            p = np.array([a[0], v.y, a[1]]) + tt * (L * (i + 0.5) / m)
            kl = k if v.r.random() < 0.8 else RAL['wit']
            v.o.box('trim', p + UP * 1.12 + n * 0.02, tt, n, 2.35, 2.1, 0.06, np.asarray(kl))
            for y in (0.55, 1.1, 1.65):
                v.o.box('trim', p + UP * y + n * 0.06, tt, n, 2.25, 0.03, 0.02, np.asarray(kl) * 0.6)


def blokhut(v, t):
    """Houten huisje met een veranda."""
    L, B = v.L, v.B
    h = 2.4
    k = [(0.50, 0.33, 0.20), (0.34, 0.22, 0.14), (0.16, 0.20, 0.15)][int(v.r.integers(3))]
    v.blok('eu_delen', 0, h / 2 - 0.2, 0, L, h + 0.4, B, k)
    v.zadel(
        'eu_shingle' if v.r.random() < 0.4 else 'eu_hollepan',
        h,
        min(2.2, B * 0.38),
        (0.30, 0.22, 0.18),
        0.45,
        ('eu_delen', k),
    )
    for s in (-1, 1):
        for x in np.linspace(-L * 0.3, L * 0.3, max(1, int(L / 3))):
            if s < 0 or abs(x) > 0.6:
                _raam(v, x, 1.45, s * B / 2, 0.8, 0.85, (0.62, 0.6, 0.55))
    v.blok('eu_rabat', 0, 1.0, B / 2 + 0.03, 0.9, 2.0, 0.06, RAL['groen'])


def bunker(v, t):
    v.band('concrete', -0.6, 2.2, (0.40, 0.40, 0.37))
    v.vlak('concrete', 2.2, (0.36, 0.37, 0.33))
    for s in (-1, 1):
        v.blok('trim', v.L * 0.15, 1.35, s * (v.B / 2 + 0.01), min(1.6, v.L * 0.4), 0.28, 0.06, (0.01, 0.01, 0.01))


def tribune(v, t):
    """Trapsgewijze zitplaatsen met een luifel."""
    n = max(3, min(14, int(v.B / 0.85)))
    d = v.B / n
    for i in range(n):
        h = 0.45 * (i + 1)
        v.blok('concrete', 0, h / 2, v.B / 2 - d * (i + 0.5), v.L, h, d, RAL['beton'])
        v.blok(
            'trim',
            0,
            h + 0.2,
            v.B / 2 - d * (i + 0.55),
            v.L - 1.2,
            0.36,
            0.3,
            (0.05, 0.13, 0.30) if i % 5 else RAL['wit'],
        )
    top = 0.45 * n + 3.2
    if v.L > 12:
        for x in np.linspace(-v.L / 2 + 0.5, v.L / 2 - 0.5, max(3, int(v.L / 6))):
            v.blok('metal', x, top / 2, -v.B / 2 + 0.2, 0.25, top, 0.25, RAL['zink'])
        v.blok('metal', 0, top + 0.1, -v.B * 0.08, v.L + 0.6, 0.25, v.B * 0.85, RAL['zink'])


def _vloeren(v, n, h, mat, k):
    for i in range(1, n + 1):
        v.vlak(mat, i * h, k, onder=False)
        v.vlak(mat, i * h - 0.3, np.asarray(k) * 0.6, onder=True)
        v.band(mat, i * h - 0.3, i * h, k)


def _kolommen(v, hoog, k, stap=7.0):
    """Zet kolommen onder een open gebouw, alleen waar ze binnen het grondvlak vallen."""
    from .functies import binnen

    for x in np.arange(-v.L / 2 + 0.7, v.L / 2, stap):
        for z in np.linspace(-v.B / 2 + 0.6, v.B / 2 - 0.6, max(2, int(v.B / stap) + 1)):
            p = v.c + v.t * x + v.n * z
            if binnen(v.P, (p[0], p[2])):
                v.blok('concrete', x, hoog / 2, z, 0.4, hoog, 0.4, k)


def _lagen(t, standaard):
    try:
        return max(1, min(12, int(float(t.get('building:levels', standaard)))))
    except ValueError:
        return standaard


def parkeergarage(v, t):
    n, h = _lagen(t, 4), 2.9
    _vloeren(v, n, h, 'concrete', RAL['beton'])
    for i in range(1, n + 1):
        v.band('concrete', i * h, i * h + 1.05, np.array(RAL['beton']) * 1.15, 0.06)
    v.band('eu_klinker', -0.5, 0.9, (0.9, 0.9, 0.9))
    _kolommen(v, n * h, np.array(RAL['beton']) * 0.8)


def aanbouw(v, t):
    """In aanbouw: betonnen vloeren op kolommen, een steiger rondom en bouwhekken."""
    n, h = _lagen(t, 2 if v.area < 200 else 3), 3.0
    _vloeren(v, n, h, 'concrete', RAL['beton'])
    _kolommen(v, n * h + 0.9, np.array(RAL['beton']) * 0.9, 5.0)
    for a, b, L, tt, u in v.rand():
        if L < 3:
            continue
        p0 = np.array([a[0], v.y, a[1]]) + u * 1.1
        for x in np.linspace(0, L, max(2, int(L / 2.4) + 1)):
            v.o.box(
                'metal',
                p0 + tt * x + UP * (n * h / 2 + 0.5),
                tt,
                u,
                0.06,
                n * h + 1.0,
                0.06,
                np.asarray(RAL['zink']),
                True,
            )
        for i in range(1, n + 1):
            v.o.box(
                'eu_eiken',
                p0 + tt * L / 2 + UP * (i * h - 0.9) - u * 0.4,
                tt,
                u,
                L,
                0.06,
                0.75,
                np.array([0.62, 0.5, 0.36]),
                True,
            )
            v.o.box('metal', p0 + tt * L / 2 + UP * (i * h + 0.1), tt, u, L, 0.05, 0.05, np.asarray(RAL['zink']), True)


def moskee(v, t):
    """Moskee: witte zaal met een koepel en minaret."""
    h = 6.0
    v.band('eu_kalkwit', -0.6, h, (0.92, 0.9, 0.84))
    v.vlak('eu_zink', h, (0.5, 0.5, 0.5))
    v.band('trim', h - 0.3, h + 0.35, RAL['wit'], 0.1)
    r = max(2.2, min(v.B, v.L) * 0.32)
    v.draai('eu_kalkwit', [(r, h), (r, h + 1.0)], (0.92, 0.9, 0.84), 20)
    v.draai(
        'metal',
        [(r * math.cos(q), h + 1.0 + r * 0.95 * math.sin(q)) for q in np.linspace(0, math.pi / 2, 9)],
        (0.08, 0.20, 0.17),
        20,
    )
    v.draai('metal', [(0.06, h + 1.0 + r * 0.95), (0.06, h + 1.9 + r)], RAL['geel'], 6)
    for a, b, L, tt, n in v.rand():
        for x in np.arange(1.8, L - 1.2, 2.9):
            p = np.array([a[0], v.y, a[1]]) + tt * x + n * 0.03
            v.o.box('trim', p + UP * 3.0, tt, n, 1.1, 3.2, 0.05, np.asarray(RAL['wit']))
            v.o.box('glass', p + UP * 3.0 + n * 0.02, tt, n, 0.85, 2.95, 0.05, np.array([0.08, 0.13, 0.15]))
    m = v.c + v.t * (v.L / 2 - 1.3) + v.n * (v.B / 2 - 1.3)
    if v.area > 200:  # minaret
        v.draai(
            'eu_kalkwit',
            [(1.0, -0.4), (0.9, 15), (1.35, 15.4), (1.35, 16.3), (0.75, 16.3), (0.72, 19)],
            (0.92, 0.9, 0.84),
            12,
            m,
        )
        v.draai('metal', [(0.95, 19), (0.0, 22.5)], (0.08, 0.20, 0.17), 12, m)


def schoorsteen(v, t):
    """Fabrieksschoorsteen, taps naar boven. Hoogte uit de kaart, anders naar de dikte geschat."""
    r = max(0.9, math.sqrt(v.area / math.pi))
    h = float(str(t.get('height', '')).split()[0]) if str(t.get('height', ''))[:1].isdigit() else 24 + 6 * r
    v.draai(
        'eu_klinker',
        [(r, -0.5), (r * 0.62, h * 0.96), (r * 0.72, h * 0.965), (r * 0.72, h), (r * 0.45, h)],
        (0.95, 0.85, 0.8),
        18,
    )


def hooiberg(v, t):
    """Vier palen met een rieten kap, half vol hooi."""
    r = max(1.8, min(v.L, v.B) / 2)
    v.L = v.B = 2 * r
    for x in (-r, r):
        for z in (-r, r):
            v.blok('eu_eiken', x, 3.0, z, 0.24, 6.4, 0.24, (0.4, 0.33, 0.26))
    v.blok('eu_shingle', 0, 1.4, 0, 2 * r - 0.6, 3.0, 2 * r - 0.6, (0.62, 0.50, 0.26))
    v.draai(
        'eu_shingle',
        [(r * 1.75, 4.2), (r * 0.9, 5.9), (0, 7.2)],
        (0.42, 0.35, 0.25),
        4,
        fase=math.pi / 4 + math.atan2(v.t[2], v.t[0]),
    )


VORMEN = {
    f.__name__: f
    for f in (
        overkapping,
        tank,
        trafo,
        stacaravan,
        woonboot,
        garagebox,
        blokhut,
        bunker,
        tribune,
        parkeergarage,
        aanbouw,
        moskee,
        schoorsteen,
        hooiberg,
    )
}


def maak(naam, out, t, P, y, area, rect, rng):
    VORMEN[naam](Vorm(out, P, y, area, rect, rng), t)
