"""Water, bruggen, spoor en losse voorwerpen in het landschap (13.1). Gebouwen en winkels staan in functies.py.

De bouwer (world.py) roept dit in vier stappen aan:
  1. Omgeving(elements, xz)   verzamelen wat er in OpenStreetMap staat
  2. water(...)               waterpeil per plas of kanaal, terrein eronder verlagen
  3. teken_water(...)         watervlak per tegel (mesh 'water', materiaal in de speler)
  4. plaats(...)              modellen neerzetten; geeft ook de spoorlijnen voor de treinen (world.json: spoor)
De modellen komen uit web3d/packs/europa/omgeving.py."""

import math

import numpy as np
from scipy.spatial import cKDTree

from .bruggen import Bruggen, kruisingen

# (sleutel, waarde) -> model; punten en middens van terreinen
VOORWERP = {
    ('historic', 'memorial'): 'standbeeld',
    ('historic', 'monument'): 'standbeeld',
    ('historic', 'statue'): 'standbeeld',
    ('tourism', 'artwork'): 'standbeeld',
    ('historic', 'wayside_cross'): 'wegkruis',
    ('man_made', 'cross'): 'wegkruis',
    ('historic', 'wayside_shrine'): 'kapelletje',
    ('amenity', 'fountain'): 'fontein',
    ('man_made', 'water_well'): 'waterpomp',
    ('man_made', 'mast'): 'zendmast',
    ('man_made', 'communications_tower'): 'zendmast',
    ('amenity', 'hunting_stand'): 'hoogzit',
    ('man_made', 'beehive'): 'bijenkasten',
    ('landuse', 'apiary'): 'bijenkasten',
    ('man_made', 'silo'): 'silo',
    ('man_made', 'nesting_site'): 'ooievaarsnest',
    ('barrier', 'bollard'): 'paaltje',
    ('barrier', 'gate'): 'weidehek',
    ('barrier', 'lift_gate'): 'weidehek',
}
# ver zichtbaar: tot deze afstand van de route neerzetten (m)
VER = {'zendmast': 280, 'uitkijktoren': 280, 'silo': 200, 'hunebed': 120, 'ooievaarsnest': 120}
RUIMTE = {
    'zendmast': 1.5,
    'uitkijktoren': 3,
    'silo': 4,
    'hunebed': 4.5,
    'fontein': 2.2,
    'kapelletje': 1.3,
    'bushokje': 1.9,
}
# mogen vlak langs de weg staan (world.inst schuift grote voorwerpen anders 2,5 m weg)
KLEIN = {'paaltje', 'weidehek', 'wegwijzer', 'wegkruis', 'bushokje', 'waterpomp', 'standbeeld', 'overweg'}
DRIJFT = {'eu_' + m for m in ('sloep', 'roeiboot', 'zeilboot', 'steiger', 'zwaan', 'eend', 'brugleuning', 'reeds')}
QUERY = """ nwr({a})["historic"~"^(memorial|monument|statue|wayside_cross|wayside_shrine|archaeological_site|tomb)$"];
 node({a})["tourism"="artwork"];
 nwr({a})["tourism"~"^(camp_site|caravan_site)$"];
 nwr({a})["amenity"~"^(fountain|hunting_stand|marketplace|grave_yard)$"];
 nwr({a})["man_made"~"^(mast|tower|communications_tower|silo|beehive|water_well|nesting_site|cross|pier)$"];
 node({a})["barrier"~"^(bollard|gate|lift_gate)$"];
 node({a})["railway"="level_crossing"];
"""
TUIN = ('trampoline', 'tuinschuur', 'tuinschuur', 'zwembad', 'wasmolen', 'tuinset', 'tuinset')


def voorwerp(t: dict):
    """OSM-kenmerken -> model, of None. Plaquettes en struikelstenen zijn wel een 'memorial', maar geen beeld."""
    if t.get('memorial') in ('plaque', 'stolperstein', 'stone', 'bench', 'plate', 'blue_plaque'):
        return None
    if t.get('artwork_type') in ('mural', 'graffiti', 'mosaic', 'painting', 'azulejo', 'tilework'):
        return None
    if t.get('tourism') == 'information':
        return 'wegwijzer' if t.get('information') == 'guidepost' else None
    if t.get('man_made') == 'tower':
        soort = t.get('tower:type', '')
        return 'uitkijktoren' if soort == 'observation' else 'zendmast' if soort == 'communication' else None
    if t.get('historic') in ('archaeological_site', 'tomb'):
        steen = ' '.join(
            str(t.get(k, '')) for k in ('site_type', 'archaeological_site', 'megalith_type', 'tomb', 'name')
        )
        return (
            'hunebed' if any(w in steen.lower() for w in ('megalith', 'dolmen', 'hunebed', 'passage_grave')) else None
        )
    if (t.get('amenity') == 'shelter' and t.get('shelter_type') == 'public_transport') or (
        t.get('highway') == 'bus_stop' and t.get('shelter') == 'yes'
    ):
        return 'bushokje'
    return next((m for (k, v), m in VOORWERP.items() if t.get(k) == v), None)


class Omgeving:
    """Alles uit de kaart dat geen weg of gewoon huis is: water, spoor, begraafplaatsen, sportvelden, campings,
    monumenten en dieren. Eerst verzamelen, daarna plaatsen waar ruimte is."""

    def __init__(self, elements, xz):
        self.punten, self.sport, self.graven, self.camping, self.markt = [], [], [], [], []
        self.spoor, self.overwegen, self.steigers, self.bos, self.nat = [], [], [], [], []
        self.zonnevelden = []
        self.erven = []  # boerenerven
        self.peilen = []  # [(veelhoek, waterpeil)], gevuld door water()
        self.kades = []  # nummers in peilen: water met een rechte kademuur
        self.bruggen = Bruggen()  # van zijwegen
        self.routebruggen = []  # [(d0, d1)] stukken route boven water
        gezien = set()
        for el in elements:
            t = el.get('tags') or {}
            sleutel = (el.get('type'), el.get('id'))
            if not t or sleutel in gezien:
                continue
            gezien.add(sleutel)
            if el.get('type') == 'node':
                p = np.array([float(v) for v in xz(el['lat'], el['lon'])])
                if t.get('railway') == 'level_crossing':
                    self.overwegen.append(p)
                m = voorwerp(t)
                if m:
                    self.punten.append((m, p, el.get('id', 0)))
                continue
            vormen = (
                [el['geometry']]
                if el.get('type') == 'way' and 'geometry' in el
                else [m['geometry'] for m in el.get('members', []) if m.get('role') == 'outer' and 'geometry' in m]
            )
            for g in vormen:
                x, z = xz(np.array([q['lat'] for q in g]), np.array([q['lon'] for q in g]))
                P = np.stack([x, z], 1).astype(float)
                self._vlak(P, t, el.get('id', 0))

    def _vlak(self, P, t, oid):
        """Sorteert een lijn of vlak uit de kaart in de goede lijst (spoor, water, sport, ...). `oid` = OSM-nummer, voor
        vaste keuzes."""
        dicht = len(P) > 3 and np.allclose(P[0], P[-1], atol=0.5)
        if t.get('railway') == 'rail':
            if t.get('tunnel') in (None, 'no') and t.get('bridge') in (None, 'no'):
                self.spoor.append((P, t))
        elif t.get('waterway') in ('river', 'canal') and not dicht:
            if t.get('tunnel') not in (None, 'no'):
                return  # een duiker: de weg ligt gewoon op de grond
            try:
                breed = float(str(t.get('width', '')).split()[0].replace(',', '.'))
            except (ValueError, IndexError):
                breed = 9.0
            self.nat.append((P, min(60.0, max(4.0, breed)), t.get('waterway')))
        elif not dicht:
            if t.get('man_made') == 'pier':
                self.steigers.append(P)
        elif (
            t.get('natural') == 'water'
            or t.get('landuse') in ('reservoir', 'basin')
            or t.get('waterway') == 'riverbank'
        ):
            if t.get('intermittent') != 'yes' and t.get('basin') not in ('detention', 'infiltration'):
                self.nat.append((P, None, t.get('water', '')))
        elif t.get('power') == 'plant' and t.get('plant:source') == 'solar' and 'building' not in t:
            self.zonnevelden.append(P)
        elif t.get('leisure') == 'pitch':
            self.sport.append((P, t, oid))
        elif t.get('landuse') == 'cemetery' or t.get('amenity') == 'grave_yard':
            self.graven.append((P, oid))
        elif t.get('landuse') == 'farmyard':
            self.erven.append(P)
        elif t.get('tourism') in ('camp_site', 'caravan_site'):
            self.camping.append((P, oid))
        elif t.get('amenity') == 'marketplace':
            self.markt.append((P, oid))
        elif t.get('landuse') == 'forest' or t.get('natural') == 'wood':
            self.bos.append((P, oid))
        elif 'building' not in t:
            m = voorwerp(t)
            if m:
                self.punten.append((m, P.mean(0), oid))

    def peil(self, p, rand=8.0):
        """Waterpeil op of vlak bij dit punt, of None als er geen water is."""
        from shapely import Point

        q = Point(*p)
        return next((float(h) for v, h in self.peilen if v.distance(q) < rand), None)

    # ---------------------------------------------------------------- water
    def water(self, H, C, xs, zs, route, half, brug, zijwegen=(), huizen=(), breedten=()):
        """Eén peil per plas, vijver of gracht. Alleen water dat (bijna) vlak ligt: een bergrivier houdt de oude weergave.
        Geeft de rastercellen in het water terug.

        Buiten de stad loopt de grond af tot in het water (Grond.y in grond.py doet de oever precies). In de stad, waar huizen en
        straten tot aan het water komen, blijft de grond op hoogte en komt er een kademuur (kade()).
        route: (N x 2), half: halve wegbreedte per punt, brug: per punt of de route daar op een brug ligt."""
        from shapely import contains_xy
        from shapely.geometry import LineString, Polygon
        from shapely.ops import unary_union

        nat = np.zeros(H.shape, bool)
        self.oever = np.zeros(H.shape, bool)
        delen, stads, stil = [], [], []
        for P, breed, naam in self.nat:
            v = LineString(P).buffer(breed / 2, cap_style='flat') if breed else Polygon(P).buffer(0)
            if not v.is_empty:
                delen.append(v)
                if naam not in ('river', 'stream', 'rapids', 'ditch', 'drain', 'fish_pass'):
                    stil.append(v)
                if naam in ('canal', 'harbour', 'basin', 'dock', 'moat', 'lock'):
                    stads.append(v)
        if not delen:
            return nat
        lijn = LineString(route)
        geheel = unary_union(delen).intersection(lijn.buffer(285))
        # Elke weg die het water kruist, krijgt een brug (bruggen.py). Eerst de route zelf, dan de zijwegen.
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(np.asarray(route, float), axis=0).T))]
        for a, b in kruisingen(np.asarray(route, float), geheel):
            i, j = np.searchsorted(d, [a, b])
            brug[max(0, i - 1) : j + 1] = True
            self.routebruggen.append((float(d[max(0, i - 1)]), float(d[min(len(d) - 1, j)])))
        bij_route = cKDTree(np.asarray(route, float))
        over = set()
        for nr, p in enumerate(zijwegen):
            for a, b in kruisingen(np.asarray(p, float), geheel):
                over.add(nr)
                s = np.r_[0, np.cumsum(np.hypot(*np.diff(np.asarray(p, float), axis=0).T))]
                q = np.linspace(a, b, 7)
                if (
                    float(
                        np.median(
                            bij_route.query(np.stack([np.interp(q, s, np.asarray(p, float)[:, k]) for k in (0, 1)], 1))[
                                0
                            ]
                        )
                    )
                    > 3.0
                ):
                    self.bruggen.erbij(np.asarray(p, float), breedten[nr] if breedten else 3.0, a, b)
        # de weg zelf blijft droog, behalve op een brug: daar loopt het water eronderdoor
        droog, i = [], 0
        while i < len(route):
            j = i
            while j + 1 < len(route) and brug[j + 1] == brug[i]:
                j += 1
            if not brug[i] and j > i:
                droog.append(LineString(route[i : j + 1]).buffer(float(half[i : j + 1].max()) + 2.2, cap_style='flat'))
            i = j + 1
        # wegen die niet kruisen maar wel in het water steken (een kade, een getekende oprit): daar blijft het droog
        dicht = [LineString(p).buffer(4.0) for nr, p in enumerate(zijwegen) if len(p) > 1 and nr not in over]
        droog += [v for v in dicht if v.intersects(geheel)]
        if droog:
            geheel = geheel.difference(unary_union(droog))
        stads = unary_union(stads) if stads else None
        stil = unary_union(stil) if stil else None
        cel = float(xs[1] - xs[0])
        muren = cKDTree(np.concatenate([_om_de(p, 4.0) for p in huizen])) if len(huizen) else None
        straten = [_om_de(p, 4.0, open_=True) for p in zijwegen if len(p) > 1]
        straten = cKDTree(np.concatenate(straten)) if straten else None
        for v in getattr(geheel, 'geoms', [geheel]):
            if v.geom_type != 'Polygon' or v.area < 45:
                continue
            x0, z0, x1, z1 = v.bounds
            c0, c1 = np.searchsorted(xs, [x0, x1])
            r0, r1 = np.searchsorted(zs, [z0, z1])
            sl = (slice(max(0, r0 - 3), r1 + 3), slice(max(0, c0 - 3), c1 + 3))
            gx, gz = np.meshgrid(xs[sl[1]], zs[sl[0]])
            # iets ruimer dan de vorm zelf: een smalle sloot valt anders tussen de rasterpunten door
            nat_ = contains_xy(v.buffer(1.2), gx, gz)
            if not nat_.any():
                continue
            hoogte = H[sl][nat_]
            # stilstaand water is altijd waterpas, ook als de gemeten grond eromheen schuin loopt; een rivier mag zakken
            is_stil = stil is not None and v.intersection(stil).area > 0.6 * v.area
            spreiding = (
                float(np.percentile(hoogte, 75) - np.percentile(hoogte, 10)) if is_stil else float(np.ptp(hoogte))
            )
            if spreiding > (max(4.5, 0.03 * v.length) if is_stil else max(1.6, 0.012 * v.length)):
                continue
            # hoe hoog ligt de oever, en is het water zelf ook gemeten?
            oever = _om_de(np.asarray(v.buffer(5.0).exterior.coords), 5.0)
            i_, j_ = (
                np.round((oever[:, 1] - zs[0]) / cel).astype(int),
                np.round((oever[:, 0] - xs[0]) / cel).astype(int),
            )
            goed = (i_ >= 0) & (i_ < H.shape[0]) & (j_ >= 0) & (j_ < H.shape[1])
            kant = H[i_[goed], j_[goed]] if goed.any() else hoogte
            grond = float(np.percentile(kant, 25))
            # kade: langs een flink deel van de rand staan huizen of loopt een straat
            rand = _om_de(np.asarray(v.exterior.coords), 4.0)
            huis = muren.query(rand)[0] < 16 if muren is not None else np.zeros(len(rand), bool)
            straat = straten.query(rand)[0] < 9 if straten is not None else np.zeros(len(rand), bool)
            bebouwd = float(huis.mean())
            stad = bebouwd + 0.4 * float((straat & ~huis).mean())
            grens = 0.18 if stads is not None and v.intersects(stads) else 0.42
            is_kade = v.length > 40 and bebouwd > 0.12 and stad > grens
            gemeten = float(np.percentile(hoogte, 30))
            if gemeten < grond - 0.5:
                peil = gemeten - 0.05
            else:
                peil = min(grond, float(np.percentile(hoogte, 15)) + 0.4) - (1.15 if is_kade else 0.55)
            if is_kade:
                peil = min(peil, grond - 0.7)
                self.kades.append(len(self.peilen))
            else:
                v = _zacht(v)
                H[sl][nat_] = np.minimum(H[sl][nat_], peil - 0.6)
            C[sl][nat_] = (0.33, 0.29, 0.21)  # modder; niet groen, dan groeit er ook geen gras uit het water
            nat[sl] |= nat_
            rand_ = contains_xy(v.buffer(11), gx, gz) & ~nat_
            self.oever[sl] |= rand_
            # Ligt het land naast een vaart lager dan het water, dan hoort er een dijk (anders zweeft het water)
            laag = rand_ & (H[sl] < peil + 0.3)
            if laag.any():
                r_, k_ = np.nonzero(laag)
                vrij = bij_route.query(np.stack([gx[laag], gz[laag]], 1))[0] > 9  # de weg houdt zijn eigen hoogte
                H[sl][r_[vrij], k_[vrij]] = peil + 0.3
            self.peilen.append((v, peil))
        return nat

    def natuurlijk(self):
        """Water met een gewone oever: [(veelhoek, peil)]"""
        return [p for i, p in enumerate(self.peilen) if i not in self.kades]

    def kade(self):
        """Water met een kademuur: [(veelhoek, peil)]"""
        return [self.peilen[i] for i in self.kades]

    def kademuren(self, tekenaar, h_at, lift):
        """De muur van het water tot de straat. tekenaar: reling.Tekenaar."""
        meters = 0.0
        for v, peil in self.kade():
            for ring in (v.exterior, *v.interiors):
                P = _om_de(np.asarray(ring.coords), 2.0)
                P = np.concatenate([P, P[:1]])
                boven = h_at(P[:, 0], P[:, 1]) + lift - peil
                d = np.gradient(P, axis=0)
                d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
                L = np.stack([P[:, 0], np.full(len(P), peil), P[:, 1]], 1)
                n = np.stack([-d[:, 1], d[:, 0]], 1)
                nul = np.zeros(len(P))
                tekenaar.trek(
                    'eu_turf',
                    L,
                    n,
                    np.stack([np.stack([nul, nul - 0.7], 1), np.stack([nul, boven], 1)], 1),
                    np.full(3, 0.85),
                )
                meters += ring.length
        return meters

    def in_water(self, kind, x, z):
        """Welke voorwerpen van deze soort staan in het water en horen daar niet?"""
        from shapely import contains_xy

        uit = np.zeros(len(x), bool)
        if kind not in DRIJFT:
            for v, _ in self.peilen:
                uit |= contains_xy(v.buffer(-0.2), x, z)
        return uit

    def teken_water(self, T, tegel):
        """Watervlakken in driehoeken, per tegel geknipt. Iets ruimer dan de oever: het terrein snijdt de waterlijn af."""
        import mapbox_earcut as earcut
        from shapely.geometry import box

        for i, (v, peil) in enumerate(self.peilen):
            ruim = v.buffer(0.05 if i in self.kades else 1.0, join_style='mitre').simplify(0.1)
            x0, z0, x1, z1 = ruim.bounds
            for a in range(math.floor(x0 / tegel), math.floor(x1 / tegel) + 1):
                for b in range(math.floor(z0 / tegel), math.floor(z1 / tegel) + 1):
                    stuk = ruim.intersection(box(a * tegel, b * tegel, (a + 1) * tegel, (b + 1) * tegel))
                    for g in getattr(stuk, 'geoms', [stuk]):
                        if g.geom_type != 'Polygon' or g.area < 1:
                            continue
                        ringen = [np.array(g.exterior.coords)[:-1]] + [np.array(r.coords)[:-1] for r in g.interiors]
                        pts = np.concatenate(ringen)
                        idx = earcut.triangulate_float64(pts, np.cumsum([len(r) for r in ringen]).astype(np.uint32))
                        if len(idx):
                            q = pts[idx]
                            T((a + 0.5) * tegel, (b + 0.5) * tegel)['water'].append(
                                (np.stack([q[:, 0], np.full(len(q), peil), q[:, 1]], 1), np.array([0.2, 0.38, 0.45]))
                            )

    # ---------------------------------------------------------------- voorwerpen
    def plaats(self, inst, vrij, h_at, T, tree_r, footprints, gebouwen, weg, strook):
        """Zet alles neer. weg: (rx, rz, ry, breedte, koers in graden); strook: SideRoads._strip voor lijnen op het veld.
        Geeft (aantal, spoorlijnen) terug."""
        from shapely.geometry import Point, Polygon

        from .europa import key
        from .functies import _afstand, binnen

        rx, rz, ry, breed, koers = weg
        teller = [0]
        from scipy.spatial import cKDTree

        huizen = cKDTree(np.array([p.mean(0) for p in footprints])) if len(footprints) else None

        def in_huis(p, marge):
            return huizen is not None and any(
                binnen(footprints[i], p) or _afstand(footprints[i], p) < marge for i in huizen.query_ball_point(p, 45)
            )

        def nat(p, marge=0.5):
            q = Point(*p)
            return any(v.distance(q) < marge for v, _ in self.peilen)

        def direct(model, x, y, z, hoek, helling=(0.0, 0.0), schaal=1.0):
            """Zonder de regels van world.inst (die houdt alles van de weg en uit het water)."""
            T(x, z)['inst'].setdefault('eu_' + model, []).append(
                [round(float(v), 3) for v in (x, y, z, schaal, hoek, *(helling if any(helling) else ()))]
            )
            teller[0] += 1

        def zet(model, p, ruimte, hoek, maat=1.0):
            if in_huis(p, ruimte) or not vrij(p[0], p[1], ruimte) or nat(p, ruimte):
                return False
            eigen = model.startswith("bd_")
            if eigen:  # staat rechtop en volgt met zijn voet een lichte helling
                rand = p + ruimte * np.array([[1, 0], [-1, 0], [0, 1], [0, -1]])
                hs = h_at(*rand.T)
                gx, gz = (hs[0] - hs[1]) / (2 * ruimte), (hs[2] - hs[3]) / (2 * ruimte)
                bol = max(abs(hs[0] + hs[1] - hs[2] - hs[3]) / 2, abs(hs.mean() - float(h_at(*p[:, None])[0])))
                ruim = 2 if model == 'bd_zonneveld' else 1  # panelen staan op palen
                if math.hypot(gx, gz) > 0.1 * ruim or bol > 0.12 * ruim or any(nat(q) for q in rand):
                    return False
            helling = ()
            if eigen and math.hypot(gx, gz) > 0.015:
                c, sn = math.cos(hoek), math.sin(hoek)
                helling = (float(gx * c - gz * sn), float(gx * sn + gz * c))
            if inst(model if eigen else 'eu_' + model, float(p[0]), float(p[1]), maat, float(hoek), *helling):
                teller[0] += 1
                return True
            return False

        def naar_weg(p):
            d, i = tree_r.query(p)
            return float(d), int(i), math.atan2(rx[i] - p[0], rz[i] - p[1])

        # --- losse voorwerpen
        for m, p, oid in self.punten:
            d, i, hoek = naar_weg(p)
            if d > VER.get(m, 70):
                continue
            r = RUIMTE.get(m, 0.4)
            if m in KLEIN and d < breed[i] / 2 + r + 0.5:
                # punt op of vlak langs de weg: naar de kant schuiven waar het hoort
                h = math.radians(float(koers[i]))
                rechts = np.array([math.cos(h), math.sin(h)])
                kant = 1.0 if (p - [rx[i], rz[i]]) @ rechts >= 0 else -1.0
                if m in ('paaltje', 'weidehek'):
                    continue  # een paaltje of hek op de route zelf: je fietst erlangs, niet ertegenaan
                p = np.array([rx[i], rz[i]]) + rechts * kant * (breed[i] / 2 + r + 0.6)
            zet(m, p, r * 0.8, hoek + (math.pi / 2 if m == 'weidehek' else 0))

        lijnen = self._spoor(direct, h_at, tree_r, weg)
        self._water(direct, zet, tree_r, naar_weg, Point)

        # --- sportvelden: lijnen en doelen
        wit = np.array([0.93, 0.93, 0.9])
        for P, t, oid in self.sport:
            if naar_weg(P.mean(0))[0] > 170:
                continue
            import cv2

            (cx, cz), (a, b), g = cv2.minAreaRect(P.astype(np.float32))
            u = np.array([math.cos(math.radians(g)), math.sin(math.radians(g))])
            if a < b:
                a, b, u = b, a, np.array([-u[1], u[0]])
            w, m = np.array([-u[1], u[0]]), np.array([cx, cz])
            soort = str(t.get('sport', '')).split(';')[0]
            if not soort:
                soort = 'soccer' if a > 60 else ''

            def streep(p, q):
                n = max(2, int(np.linalg.norm(q - p) / 3) + 1)
                r = p + (q - p) * np.linspace(0, 1, n)[:, None]
                s = (q - p) / max(1e-6, np.linalg.norm(q - p))
                o = np.array([-s[1], s[0]]) * 0.06
                L, R = r + o, r - o
                strook('marks', L, R, h_at(L[:, 0], L[:, 1]) + 0.05, h_at(R[:, 0], R[:, 1]) + 0.05, wit, wit)

            def kader(m, L, B):
                h = [m + u * i * L / 2 + w * j * B / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                for i in range(4):
                    streep(h[i], h[(i + 1) % 4])

            richting = lambda v: math.atan2(v[0], v[1])
            if soort in ('soccer', 'football', 'field_hockey', 'hockey', 'korfball') and a > 30:
                L, B = a - 4, b - 4
                kader(m, L, B)
                streep(m - w * B / 2, m + w * B / 2)
                for s in (-1, 1):
                    zet('voetbaldoel', m + u * s * (L / 2 + 0.1), 0.5, richting(-u * s))
                    kader(m + u * s * (L / 2 - 8), 16, min(40, B * 0.6))
            elif soort == 'tennis' and a > 18:
                # meerdere banen naast elkaar: een baan is 18 × 36 m
                naast, ln = (max(1, round(a / 18)), u) if b > 28 else (max(1, round(b / 18)), w)
                dwars = w if ln is u else u
                breedte = (a if ln is u else b) / naast
                for k in range(min(naast, 8)):
                    c = m + ln * ((k + 0.5) * breedte - (a if ln is u else b) / 2)
                    zet('tennisnet', c, 0.4, richting(dwars))
                    for s in (-1, 1):
                        streep(c - dwars * 11.9 + ln * s * 5.48, c + dwars * 11.9 + ln * s * 5.48)
                        streep(c + dwars * s * 11.9 - ln * 5.48, c + dwars * s * 11.9 + ln * 5.48)
                        streep(c + dwars * s * 6.4 - ln * 4.1, c + dwars * s * 6.4 + ln * 4.1)
            elif soort in ('basketball', 'streetball', 'multi') and a > 8:
                kader(m, a - 1.5, b - 1.5)
                for s in (-1, 1):
                    zet('basket', m + u * s * (a / 2 - 1), 0.4, richting(-u * s))

        # --- begraafplaats, camping, markt: vakken in een raster langs de langste zijde
        def raster(P, stap, dwars, marge, ver, maximaal):
            r = np.diff(np.vstack([P, P[:1]]), axis=0)
            u = r[np.argmax(np.hypot(*r.T))]
            u = u / max(1e-6, np.linalg.norm(u))
            w = np.array([-u[1], u[0]])
            m = P.mean(0)
            a, b = (P - m) @ u, (P - m) @ w
            uit = []
            for i in np.arange(a.min() + stap / 2, a.max(), stap):
                for j in np.arange(b.min() + dwars / 2, b.max(), dwars):
                    q = m + u * i + w * j
                    if binnen(P, q) and _afstand(P, q) > marge and tree_r.query(q)[0] < ver:
                        uit.append((tree_r.query(q)[0], q))
            uit.sort(key=lambda k: k[0])
            return [q for _, q in uit[:maximaal]], math.atan2(-u[1], u[0])

        for P, oid in self.graven:
            rng = np.random.default_rng(key('graf', oid))
            vakken, hoek = raster(P, 9.5, 8.5, 4.2, 130, 60)
            for k, q in enumerate(vakken):
                # vakken met liggende stenen, een ouder deel met kruisen, en om de vijf vakken een zuil van taxus
                if k % 6 == 4:
                    for s in (-2.4, 2.4):
                        zet('cypress', q + np.array([math.cos(hoek), -math.sin(hoek)]) * s, 1.6, rng.uniform(0, 6.28))
                else:
                    zet('grafkruisen' if (k // 4) % 3 == 1 else 'grafstenen', q, 3.8, hoek)
            self._haag(P, zet, tree_r, naar_weg)
        for P in self.zonnevelden:
            vakken, hoek = raster(P, 5.15, 3.8, 2.7, 125, 70)
            model = 'bd_zonneveld'
            for q in vakken:
                zet(model, q, 2.55, hoek if math.cos(hoek) >= 0 else hoek + math.pi)
        for P, oid in self.camping:
            rng = np.random.default_rng(key('camping', oid))
            vakken, hoek = raster(P, 11, 11, 4.5, 150, 36)
            for nr, q in enumerate(vakken):
                if rng.random() < 0.72:
                    m = str(rng.choice(['tent', 'caravan', 'camper'], p=[0.4, 0.38, 0.22]))
                    stijl = key("campingplek", oid, nr) % 7
                    if m == "caravan" and stijl < 5:
                        m = ("bd_luifel", "bd_seizoensplek", "bd_weekend", "bd_toer", "bd_tandemas")[stijl]
                    groot = m.startswith("bd_")
                    punt = q + rng.uniform(-1.2, 1.2, 2) * (0.15 if groot else 1)
                    azimut = hoek + rng.choice([0, math.pi / 2]) + rng.normal(0, 0.2)
                    if not zet(m, punt, 4.2 if groot else 2.6, azimut) and groot:
                        zet('caravan', punt, 2.6, azimut)
        for P, oid in self.markt:
            vakken, hoek = raster(P, 5.2, 7.5, 2.2, 80, 14)
            for k, q in enumerate(vakken):
                # Zelfde vakken en vrije looppaden. Op een helling behoudt de oorspronkelijke kraam voorrang.
                azimut = hoek + (math.pi if k % 2 else 0)
                soort = (
                    'marktkraam',
                    'bd_kaasstal',
                    'bd_bakkerskraam',
                    'marktkraam',
                    'bd_plantenkraam',
                    'bd_groentekraam',
                )[(key('kraam', oid) + k) % 6]
                if soort == 'marktkraam' or not zet(soort, q, 2.1, azimut):
                    zet('marktkraam', q, 2.0, azimut)

        # --- boerderij en achtertuin
        erven = [Polygon(P).buffer(0) for P in self.erven if len(P) > 3]
        op_erf = lambda p: any(e.contains(Point(*p)) for e in erven)
        for P, t, oid in gebouwen:
            P = np.asarray(P, float)
            P = P[:-1] if len(P) > 3 and np.allclose(P[0], P[-1]) else P
            if len(P) < 3:
                continue
            m = P.mean(0)
            d, i, hoek = naar_weg(m)
            b = t.get('building')
            if d > 110:
                continue
            rng = np.random.default_rng(key('erf', oid))
            straal = float(np.sqrt(((P - m) ** 2).sum(1)).max())
            weg_ = np.array([math.sin(hoek), math.cos(hoek)])
            zij = np.array([weg_[1], -weg_[0]])
            opp = Polygon(P).area
            # op een boerenerf is een groot gebouw zonder nadere soort een schuur
            schuur = opp > 110 and b in ('yes', 'shed', 'industrial', 'warehouse', 'garage') and op_erf(m)
            if schuur or b in ('farm', 'barn', 'farm_auxiliary', 'cowshed', 'stable'):
                if rng.random() < 0.7:
                    for s in rng.permutation([-1, 1]):
                        model = 'trekker'
                        if opp > 180 and key('werktuig', oid) % 3 == 0:
                            model = ('bd_voorlader', 'bd_weidemaaier', 'bd_wentelploeg')[key('machine', oid) % 3]
                        r = 4.75 if model.startswith("bd_") else 2.75
                        if zet(model, m + zij * s * (straal + r + 1) + weg_ * 2, r, hoek + rng.normal(0, 0.9)):
                            if opp > 250 and key('opslag', oid) % 2 == 0:
                                keuze = (
                                    'wagen_hooi',
                                    'wagen_kipper',
                                    'wagen_tank',
                                    'wagen_mais',
                                    'mestplaat',
                                    'kuil',
                                    'fruitkisten',
                                )
                                model = "bd_" + keuze[key('achter', oid) % len(keuze)]
                                zet(model, m - zij * s * (straal + 5.4), 4.4, hoek)
                            break
                if opp > 260 and rng.random() < 0.35:
                    zet('silo', m - weg_ * (straal + 5), 4.0, hoek)
            elif b in ('house', 'detached', 'residential', 'semidetached_house', 'yes') and 45 < opp < 230 and d < 75:
                if rng.random() < 0.5:
                    achter = m - weg_ * (straal + rng.uniform(2.6, 5)) + zij * rng.uniform(-3, 3)
                    model = TUIN[int(rng.integers(len(TUIN)))]
                    if key('tuin', oid) % 3 == 0:
                        inrichting = (
                            'prieel',
                            'waslijn',
                            'tuinhuis',
                            'berging',
                            'gezinstafel',
                            'luwte',
                            'containerberging',
                            'regenton',
                            'haardhout',
                            'tomatenbed',
                            'druivenrek',
                            'moestuin',
                            'bloemborder',
                            'plukbed',
                            'lounge',
                            'tuinkas',
                            'peer',
                            'pruim',
                            'sierkers',
                        )
                        model = 'bd_' + inrichting[key('inrichting', oid) % len(inrichting)]
                    zet(model, achter, 2.5 if model.startswith("bd_") else 1.7, hoek + math.pi + rng.normal(0, 0.3))

        # --- reeën aan de bosrand
        for P, oid in self.bos:
            rng = np.random.default_rng(key('ree', oid))
            if rng.random() > 0.3:
                continue
            for a, b in zip(P[:-1], P[1:]):
                q = (a + b) / 2
                if 18 < tree_r.query(q)[0] < 75 and np.linalg.norm(b - a) > 12:
                    for _ in range(int(rng.integers(1, 4))):
                        zet('ree', q + rng.uniform(-4, 4, 2), 0.8, rng.uniform(0, 6.28))
                    break
        return teller[0], lijnen

    def _haag(self, P, zet, tree_r, naar_weg, ver=85.0):
        """Een haag rond het terrein, met een poort waar het terrein het dichtst bij de route ligt."""
        P = np.vstack([P, P[:1]]) if not np.allclose(P[0], P[-1]) else P
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        q = np.linspace(0, s[-1], max(4, int(s[-1] / 2.0)) + 1)
        R = np.stack([np.interp(q, s, P[:, k]) for k in (0, 1)], 1)
        m = (R[:-1] + R[1:]) / 2
        af = tree_r.query(m)[0]
        poort = int(af.argmin())
        for k, (p, r) in enumerate(zip(m, np.diff(R, axis=0))):
            if af[k] > ver:
                continue
            hoek = -math.atan2(r[1], r[0])
            if k == poort:
                zet('poort', p, 0.6, hoek)
            elif abs(k - poort) > 1 and abs(k - poort) < len(m) - 1:
                zet('haag', p, 0.4, hoek)

    def _spoor(self, direct, h_at, tree_r, weg):
        """Ballast en rails in stukken van 5 m, overwegen op de route, en de doorgaande lijnen voor de treinen."""
        from scipy.ndimage import gaussian_filter1d

        rx, rz, ry, breed, koers = weg
        lijnen, gehad = [], []
        for P, t in _ketens(self.spoor):
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            n = int(s[-1] // 5)
            if n < 2:
                continue
            q = np.linspace(0, s[-1], n + 1)
            Q = np.stack([np.interp(q, s, P[:, k]) for k in (0, 1)], 1)
            d, i = tree_r.query(Q)
            goed = d < 285
            if goed.sum() < 3:
                continue
            y = gaussian_filter1d(h_at(Q[:, 0], Q[:, 1]).astype(float), 3, mode='nearest') + 0.16
            # op een overweg liggen de rails gelijk met het wegdek; de hoogte loopt daar in 30 m naartoe
            kruis = []
            for k in range(1, len(Q) - 1):
                if d[k] < 6 and d[k] == d[max(0, k - 4) : k + 5].min():
                    kruis.append(k)
            for k in kruis:
                f = np.exp(-(((np.arange(len(y)) - k) / 5.0) ** 2))
                y += (ry[i[k]] - 0.36 - y[k]) * f
            draad = t.get('electrified') not in (None, 'no')
            for k in range(len(Q) - 1):
                if not (goed[k] and goed[k + 1]):
                    continue
                m, r = (Q[k] + Q[k + 1]) / 2, Q[k + 1] - Q[k]
                L = max(1e-6, float(np.linalg.norm(r)))
                hel = (y[k + 1] - y[k]) / L
                hoek = math.atan2(r[0], r[1])
                e, j = tree_r.query(m)
                kantel = (-hel * r[0] / L, -hel * r[1] / L)
                if e < breed[j] / 2 + 2.4:
                    direct('overwegvloer', m[0], float(ry[j]) + 0.045, m[1], hoek)
                else:
                    direct('spoor', m[0], (y[k] + y[k + 1]) / 2, m[1], hoek, kantel)
                    if draad and k % 10 == 5:
                        direct('bovenleidingpaal', m[0], (y[k] + y[k + 1]) / 2, m[1], hoek)
            over = []
            for k in kruis:
                j = int(i[k])
                at = j * 2.0
                over.append(round(at, 1))
                if any(abs(at - g) < 12 for g in gehad):
                    continue  # dubbelspoor: één stel slagbomen
                gehad.append(at)
                if not any(np.hypot(*(Q[k] - o)) < 25 for o in self.overwegen):
                    continue
                for richting in (1, -1):
                    jj = int(np.clip(j - richting * 3, 0, len(rx) - 1))
                    h = math.radians(float(koers[jj]))
                    zij = np.array([math.cos(h), math.sin(h)]) * richting * (breed[jj] / 2 + 0.75)
                    direct(
                        'overweg',
                        rx[jj] + zij[0],
                        float(ry[jj]),
                        rz[jj] + zij[1],
                        -h + (0 if richting > 0 else math.pi),
                    )
            if t.get('service') is None and t.get('usage') != 'industrial':
                # langste aaneengesloten stuk binnen de wereld
                k0, best = None, (0, 0)
                for k in range(len(Q) + 1):
                    if k < len(Q) and goed[k]:
                        k0 = k if k0 is None else k0
                    elif k0 is not None:
                        best = max(best, (k - k0, k0))
                        k0 = None
                n_, k0 = best
                if n_ > 20:
                    sel = slice(k0, k0 + n_, 2)
                    punten = np.round(np.stack([Q[sel, 0], y[sel], Q[sel, 1]], 1), 2).tolist()
                    lijnen.append({'p': punten, 'over': over})
        return lijnen[:6]

    def _water(self, direct, zet, tree_r, naar_weg, Point):
        """Boten en watervogels op het water, met wat ruimte ertussen. Op een sloot geen boot."""
        from .europa import key

        for v, peil in self.peilen:
            rng = np.random.default_rng(key('water', round(v.centroid.x), round(v.centroid.y)))
            rand = v.exterior
            boten, vogels, gezet = min(5, int(v.area / 700)), min(3, 1 + int(v.area / 1500)), []
            smal = v.buffer(-3.2).is_empty  # sloot of smalle beek: geen boot
            for _ in range(90):
                a = rng.uniform(0, rand.length)
                p, q = (np.array(rand.interpolate(k).coords[0]) for k in (a, a + 1.0))
                u = (q - p) / max(1e-6, np.linalg.norm(q - p))
                for n in ((-u[1], u[0]), (u[1], -u[0])):
                    if v.contains(Point(*(p + np.array(n) * 1.2))):
                        break
                else:
                    continue
                n = np.array(n)
                if tree_r.query(p)[0] > 130 or any(np.hypot(*(p - g)) < 9 for g in gezet):
                    continue
                langs = math.atan2(u[0], u[1]) + (math.pi if rng.random() < 0.5 else 0)
                if boten and not smal and rng.random() < 0.6:
                    c = p + n * 2.6
                    if tree_r.query(c)[0] < 9 or not v.buffer(-1.6).contains(Point(*c)):
                        continue
                    if v.area > 9000 and rng.random() < 0.35:
                        c = p + n * rng.uniform(14, 40)
                        if not v.buffer(-6).contains(Point(*c)):
                            continue
                        direct('zeilboot', c[0], peil, c[1], rng.uniform(0, 6.28))
                    else:
                        direct(str(rng.choice(['sloep', 'roeiboot'])), c[0], peil, c[1], langs)
                        if rng.random() < 0.45:
                            direct('steiger', *(p + n * 0.9)[[0]], peil, *(p + n * 0.9)[[1]], math.atan2(n[0], n[1]))
                    boten -= 1
                    gezet.append(c)
                elif vogels:
                    c = p + n * rng.uniform(1.0, 2.2)
                    if not v.contains(Point(*c)):
                        continue
                    soort = 'zwaan' if v.area > 300 and rng.random() < 0.4 else 'eend'
                    for k in range(2 if soort == 'zwaan' else int(rng.integers(2, 5))):
                        e = c + rng.uniform(-1.6, 1.6, 2)
                        if v.contains(Point(*e)):
                            direct(soort, e[0], peil, e[1], rng.uniform(0, 6.28))
                    if rng.random() < 0.5:
                        zet('reiger', p - n * 2.6, 0.3, math.atan2(n[0], n[1]))
                    vogels -= 1
                    gezet.append(c)


def _om_de(P, stap, open_=False):
    """Punten om de zoveel meter langs een lijn of rand."""
    P = np.asarray(P, float)[:, :2]
    if not open_ and not np.allclose(P[0], P[-1]):
        P = np.concatenate([P, P[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = np.linspace(0, s[-1], max(2, int(np.ceil(s[-1] / stap))) + 1)
    if not open_:
        q = q[:-1]
    return np.stack([np.interp(q, s, P[:, k]) for k in (0, 1)], 1)


def _zacht(v):
    """Een oever is geen veelhoek: hoeken rond, zonder dat het water veel groter of kleiner wordt."""
    for m in (3.0, 1.2):
        w = v.buffer(-m, quad_segs=4).buffer(2 * m, quad_segs=4).buffer(-m, quad_segs=4)
        if w.geom_type == 'Polygon' and not w.is_empty and w.area > 0.88 * v.area:
            return w.simplify(0.05)
    return v


def _ketens(wegen):
    """Losse OSM-stukken spoor aan elkaar rijgen waar ze op elkaar aansluiten."""
    over = [(np.asarray(P, float), t) for P, t in wegen if len(P) > 1]
    uit = []
    while over:
        P, t = over.pop()
        verder = True
        while verder:
            verder = False
            for k, (Q, t2) in enumerate(over):
                if t2.get('service') != t.get('service'):
                    continue
                for a, b in ((P, Q), (P, Q[::-1]), (P[::-1], Q), (P[::-1], Q[::-1])):
                    if np.hypot(*(a[-1] - b[0])) < 0.6:
                        r, s = a[-1] - a[-2], b[1] - b[0]
                        if r @ s > 0.7 * np.linalg.norm(r) * np.linalg.norm(s):  # geen scherpe hoek bij een wissel
                            P = np.vstack([a, b[1:]])
                            over.pop(k)
                            verder = True
                            break
                if verder:
                    break
        uit.append((P, t))
    return uit


def kassen(P, inst, h_at):
    """Kas van glas in delen van 3,2 × 4 m binnen de plattegrond, in plaats van een stenen hal."""
    import cv2

    (cx, cz), (a, b), g = cv2.minAreaRect(P.astype(np.float32))
    u = np.array([math.cos(math.radians(g)), math.sin(math.radians(g))])
    w = np.array([-u[1], u[0]])
    na, nb = max(1, round(a / 3.2)), max(1, round(b / 4))
    if na * nb > 420:
        return 0
    y = float(h_at(P[:, 0], P[:, 1]).max())
    n = 0
    for i in range(na):
        for j in range(nb):
            q = np.array([cx, cz]) + u * (i - (na - 1) / 2) * 3.2 + w * (j - (nb - 1) / 2) * 4
            inst('kas', q[0], y, q[1], math.atan2(w[0], w[1]))
            n += 1
    return n
