"""Wat voor gebouw is het? School, groentewinkel, apotheek, brandweer... uit OpenStreetMap (13.0).

Een winkel staat in OSM meestal als los punt in een gewoon gebouw, en een school vaak als terrein met daarop gebouwen
zonder eigen naam. Hier worden die punten en terreinen aan het juiste gebouw gekoppeld. De bouwer (world.py) laat dan op
de begane grond ruimte vrij en schrijft per gevel één regel `pui` in de tegel; de speler (web3d/puien.js) tekent daar de
etalage, het opschrift en het uithangbord. Spullen op straat (fruitkisten, terras, glijbaan) zijn modellen uit
web3d/packs/europa/models, gemaakt door winkels.py.

Een nieuwe soort toevoegen: 1) hier in SOORTEN, 2) in puien.js bij SOORT, 3) eventueel spullen bij STOEP."""

import math

import numpy as np

# soort -> OSM-waarden, per sleutel
SOORTEN = {
    'shop': {
        'bakker': 'bakery pastry',
        'slager': 'butcher',
        'groente': 'greengrocer farm',
        'supermarkt': 'supermarket',
        'kaas': 'cheese deli dairy',
        'vis': 'seafood',
        'slijter': 'alcohol wine beverages',
        'drogist': 'chemist cosmetics perfumery medical_supply',
        'bloemen': 'florist garden_centre',
        'boeken': 'books stationery newsagent',
        'kleding': 'clothes fashion boutique fabric tailor second_hand charity department_store',
        'schoenen': 'shoes bag leather',
        'kapper': 'hairdresser beauty',
        'fiets': 'bicycle',
        'bouwmarkt': 'doityourself hardware paint trade tiles',
        'elektronica': 'electronics computer mobile_phone hifi appliance',
        'opticien': 'optician hearing_aids',
        'juwelier': 'jewelry watches',
        'speelgoed': 'toys games hobby',
        'meubels': 'furniture interior_decoration kitchen bed carpet curtain antiques',
        'kado': 'gift variety_store art craft photo houseware',
        'dier': 'pet pet_grooming',
        'garage': 'car car_repair tyres car_parts motorcycle',
        'chocolade': 'confectionery chocolate coffee tea',
        'winkel': 'convenience kiosk general wholesale outdoor sports music travel_agency laundry dry_cleaning yes',
    },
    'amenity': {
        'apotheek': 'pharmacy',
        'cafe': 'cafe bar pub biergarten nightclub internet_cafe hookah_lounge',
        'restaurant': 'restaurant food_court',
        'snackbar': 'fast_food',
        'ijssalon': 'ice_cream',
        'bank': 'bank bureau_de_change money_transfer payment_centre',
        'post': 'post_office',
        'dokter': 'doctors dentist clinic health_post',
        'dierenarts': 'veterinary',
        'ziekenhuis': 'hospital',
        'school': 'school college university music_school language_school dancing_school research_institute',
        'garage': 'car_rental vehicle_inspection car_wash',
        'kinderopvang': 'kindergarten childcare',
        'brandweer': 'fire_station',
        'politie': 'police',
        'gemeentehuis': 'townhall courthouse',
        'bibliotheek': 'library',
        'theater': 'theatre cinema arts_centre studio events_venue conference_centre',
        'dorpshuis': 'community_centre social_centre',
        'tankstation': 'fuel',
        'zorg': 'nursing_home social_facility',
    },
    'healthcare': {
        'dokter': 'doctor dentist clinic physiotherapist centre',
        'apotheek': 'pharmacy',
        'ziekenhuis': 'hospital',
    },
    'tourism': {'hotel': 'hotel guest_house hostel motel', 'museum': 'museum gallery'},
    'leisure': {'sporthal': 'sports_centre sports_hall fitness_centre swimming_pool dance bowling_alley'},
    'railway': {'station': 'station'},
    'craft': {
        'bakker': 'bakery',
        'chocolade': 'confectionery',
        'cafe': 'brewery',
        'slijter': 'winery distillery',
        'opticien': 'optician',
        'schoenen': 'shoemaker',
        'kleding': 'tailor dressmaker',
        'garage': 'agricultural_engines',
        'werkplaats': 'carpenter joiner blacksmith metal_construction',
    },
    'office': {
        'kantoor': 'company insurance lawyer estate_agent accountant architect government it tax_advisor '
        'administrative notary financial employment_agency association yes',
        'gemeentehuis': 'municipality',
    },
    'building': {
        'school': 'school college university',
        'kinderopvang': 'kindergarten',
        'ziekenhuis': 'hospital',
        'brandweer': 'fire_station',
        'gemeentehuis': 'townhall government civic public',
        'station': 'train_station',
        'hotel': 'hotel',
        'supermarkt': 'supermarket',
        'winkel': 'retail kiosk',
        'kantoor': 'office',
        'sporthal': 'sports_hall sports_centre',
        'museum': 'museum',
    },
}
BIJGEBOUW = ('garage', 'garages', 'shed', 'carport', 'roof')
TABEL = {(k, v): soort for k, d in SOORTEN.items() for soort, vs in d.items() for v in vs.split()}
# het belangrijkste kenmerk eerst: een hotel met restaurant is een hotel, een gebouw dat 'retail' heet pas als laatste
VOLGORDE = ('shop', 'tourism', 'amenity', 'healthcare', 'railway', 'leisure', 'craft', 'office', 'building')
# functies die het hele gebouw bepalen (vorm, ramen); de rest is een pui op de begane grond
HEEL = set(
    'school kinderopvang ziekenhuis brandweer politie gemeentehuis bibliotheek museum theater dorpshuis sporthal '
    'station kantoor zorg supermarkt bouwmarkt hotel garage'.split()
)
WINKELS = {s for s in TABEL.values()} - HEEL

# Vormgeving van het hele gebouw: raamritme en gevel. Alles wat hier niet staat blijft zoals het huis was.
_RUIM = dict(win_w=2.25, win_h=1.75, spacing=2.8, panes=2, shutters=False, balcony=False, wood_top=False, hip=False)
_DOOS = dict(win_w=1.8, win_h=0.9, spacing=4.2, panes=1, shutters=False, balcony=False, wood_top=False, hip=False)
_STATIG = dict(win_w=1.25, win_h=2.0, spacing=2.35, panes=2, shutters=False, balcony=False, wood_top=False)
STIJL = {
    **dict.fromkeys(('school', 'kinderopvang', 'ziekenhuis', 'politie', 'kantoor', 'zorg', 'bibliotheek'), _RUIM),
    **dict.fromkeys(('supermarkt', 'bouwmarkt', 'sporthal', 'brandweer', 'garage'), _DOOS),
    **dict.fromkeys(('gemeentehuis', 'station', 'museum', 'hotel', 'theater'), _STATIG),
}
# spullen voor de deur: (model, aantal bij 6 m gevel, afstand uit de gevel, benodigde ruimte)
STOEP = {
    'groente': (('fruitstal', 2, 1.0, 0.8), ('stoepbord', 1, 2.0, 0.4)),
    'bloemen': (('bloemenstal', 2, 0.95, 0.8), ('stoepbord', 1, 1.9, 0.4)),
    'bakker': (('stoepbord', 1, 1.4, 0.4), ('terras', 1, 1.7, 1.0)),
    'chocolade': (('stoepbord', 1, 1.4, 0.4),),
    'slager': (('stoepbord', 1, 1.4, 0.4),),
    'kaas': (('stoepbord', 1, 1.4, 0.4),),
    'vis': (('stoepbord', 1, 1.4, 0.4),),
    'supermarkt': (('winkelwagens', 1, 1.3, 1.2), ('fietsnietje', 2, 2.8, 0.6)),
    'cafe': (('terras_parasol', 2, 2.5, 1.4), ('stoepbord', 1, 1.2, 0.4)),
    'restaurant': (('terras_parasol', 2, 2.5, 1.4), ('pot', 2, 0.7, 0.4)),
    'ijssalon': (('terras_parasol', 1, 2.4, 1.4), ('ijshoorn', 1, 1.0, 0.5)),
    'snackbar': (('terras', 2, 1.8, 1.0),),
    'fiets': (('fietsuitstal', 1, 1.2, 1.2),),
    'kleding': (('kledingrek', 1, 1.1, 0.7),),
    'boeken': (('boekenbak', 2, 0.9, 0.6),),
    'kado': (('boekenbak', 1, 0.9, 0.6),),
    'hotel': (('pot', 2, 0.8, 0.4), ('vlaggenmast', 1, 4.0, 0.5)),
    'school': (('vlaggenmast', 1, 5.0, 0.5), ('fietsenrek', 2, 2.6, 1.0)),
    'kinderopvang': (('wipkip', 1, 4.0, 0.8), ('fietsnietje', 2, 2.0, 0.6)),
    'gemeentehuis': (('vlaggenmast', 2, 4.5, 0.5), ('fietsnietje', 2, 2.4, 0.6)),
    'politie': (('vlaggenmast', 1, 3.5, 0.5),),
    'brandweer': (('brandweerauto', 1, 4.4, 3.8), ('vlaggenmast', 1, 3.0, 0.5)),
    'ziekenhuis': (('ambulance', 1, 4.6, 2.8), ('fietsenrek', 2, 2.4, 1.0)),
    'bibliotheek': (('fietsenrek', 1, 2.4, 1.0), ('straatbank', 1, 1.2, 0.9)),
    'station': (('fietsenrek', 3, 3.0, 1.0), ('infobord', 1, 1.6, 0.5)),
    'sporthal': (('fietsenrek', 3, 2.6, 1.0),),
    'museum': (('infobord', 1, 2.0, 0.5), ('straatbank', 1, 1.2, 0.9)),
    'dokter': (('fietsnietje', 2, 1.6, 0.6),),
    'apotheek': (('fietsnietje', 1, 1.8, 0.6),),
    'post': (('fietsnietje', 1, 1.6, 0.6),),
    'dorpshuis': (('straatbank', 1, 1.2, 0.9), ('fietsnietje', 2, 2.4, 0.6)),
}
SPEEL = ('klimrek', 'glijbaan', 'schommel', 'wipkip', 'zandbak', 'glijbaan')
# losse voorwerpen uit OSM-punten
LOS = {
    ('amenity', 'recycling'): 'glascontainer',
    ('amenity', 'charging_station'): 'laadpaal',
    ('man_made', 'windmill'): 'molen',
    ('man_made', 'water_tower'): 'watertoren',
    ('tourism', 'information'): 'infobord',
    ('power', 'generator'): 'windturbine',
}
QUERY = """ nwr({a})["shop"];
 nwr({a})["amenity"~"^(%s|recycling|charging_station|shelter)$"];
 nwr({a})["healthcare"];
 nwr({a})["tourism"~"^(hotel|guest_house|hostel|motel|apartment|chalet|museum|gallery|information)$"];
 nwr({a})["leisure"~"^(sports_centre|sports_hall|fitness_centre|playground)$"];
 nwr({a})["railway"="station"];
 node({a})["craft"];
 node({a})["office"];
 nwr({a})["man_made"~"^(windmill|water_tower)$"];
 node({a})["generator:source"="wind"];
 way({a})["power"="line"];
 node({a})["rcn_ref"];
""" % '|'.join(v for vs in SOORTEN['amenity'].values() for v in vs.split())


def soort(tags: dict):
    """OSM-kenmerken -> soort (of None). `shop=vacant` en dergelijke tellen niet."""
    if tags.get('disused') == 'yes' or tags.get('abandoned') == 'yes':
        return None
    for k in VOLGORDE:
        v = str(tags.get(k, '')).split(';')[0].strip()
        if not v or v in ('no', 'vacant', 'disused'):
            continue
        s = TABEL.get((k, v))
        if s:
            return s
        if k == 'shop':
            return 'winkel'
    return None


def naam_van(tags: dict) -> str:
    """De echte naam. Heeft een winkel in de kaart alleen een merk of uitbater, dan staat die op het bord."""
    for k in ('name', 'brand', 'official_name'):
        if str(tags.get(k, '')).strip():
            return str(tags[k]).split(';')[0].strip()
    if any(k in tags for k in ('shop', 'office', 'craft', 'healthcare')) or tags.get('amenity') in (
        'bank',
        'post_office',
        'fuel',
    ):
        return str(tags.get('operator', '')).split(';')[0].strip()
    return ''


def plaatnaam(tags: dict, gebouw=False) -> str:
    """Naam voor een klein bord aan de gevel: een praktijk of kantoor aan huis, een vakantiehuis, of een huis, boerderij of
    villa met een eigen naam. Zulke gebouwen krijgen geen pui."""
    if tags.get('disused') == 'yes' or tags.get('abandoned') == 'yes' or 'power' in tags:
        return ''
    if gebouw:
        if tags.get('building') in (
            'garage',
            'garages',
            'shed',
            'roof',
            'carport',
            'service',
            'transformer_tower',
            'bunker',
        ):
            return ''
        naam = str(tags.get('name') or tags.get('addr:housename') or '')
    elif any(tags.get(k, 'no') not in ('no', 'vacant') for k in ('office', 'craft', 'healthcare', 'club')) or tags.get(
        'tourism'
    ) in ('apartment', 'chalet'):
        naam = naam_van(tags)
    else:
        naam = ''
    naam = naam.strip()
    return naam if 2 < len(naam) and sum(c.isalpha() for c in naam) > 2 else ''


def taal(lat: float, lon: float) -> str:
    """Taal voor een opschrift als OSM geen naam geeft. Grof, per streek; bij twijfel alleen het pictogram."""
    if 50.7 < lat < 53.7 and 3.2 < lon < (6.2 if lat < 51.9 else 7.05):
        return 'nl'
    if 50.7 < lat < 51.5 and 2.5 < lon < 5.9:
        return 'nl'
    if (
        45.7 < lat < 47.1
        and 8.4 < lon < 10.5
        or 36 < lat < 46.5
        and 6.6 < lon < 18.6
        and not (lon > 13.7 and lat > 42.5)
    ):
        return 'it'
    if 46.4 < lat < 55.1 and 5.9 < lon < 17.2 and not (lon > 12.2 and 48.6 < lat < 51):
        return 'de'
    if 42.3 < lat < 51.1 and -4.9 < lon < 8.2:
        return 'fr'
    if 36 < lat < 43.8 and -9.6 < lon < 3.4:
        return 'es' if lon > -7 else ''
    if 49.8 < lat < 59 and -8 < lon < 1.9:
        return 'en'
    return ''


def fietsstrook(tags: dict, mee: bool) -> int:
    """Fietsstrook op de rijbaan: 1 rechts, 2 links, 3 beide kanten, gezien in de rijrichting van de route.
    mee = de weg is in OSM in dezelfde richting getekend als je fietst."""
    strook = {'lane', 'shared_lane', 'opposite_lane'}
    if {tags.get('cycleway'), tags.get('cycleway:both')} & strook:
        return 3
    r, li = tags.get('cycleway:right') in strook, tags.get('cycleway:left') in strook
    if not mee:
        r, li = li, r
    return int(r) + 2 * int(li)


def binnen(poly, p) -> bool:
    """Ligt punt p in de veelhoek? Telt hoe vaak een lijn vanaf p de rand kruist."""
    x, y = p
    a, b = poly, np.roll(poly, -1, 0)
    c = (a[:, 1] > y) != (b[:, 1] > y)
    if not c.any():
        return False
    a, b = a[c], b[c]
    return bool(np.count_nonzero(x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]) % 2)


def _afstand(poly, p) -> float:
    a, b = poly, np.roll(poly, -1, 0)
    d = b - a
    t = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    return float(np.sqrt((((a + d * t[:, None]) - p) ** 2).sum(1)).min())


class Functies:
    """Verzamelt de punten en terreinen en geeft per gebouw de lijst functies [(soort, naam, punt|None), ...]."""

    def __init__(self, elements, xz):
        self.punten, self.terreinen, self.los, self.speel, self.lijnen, self.knopen = [], [], [], [], [], []
        self.naamplaten = []
        gezien = set()
        for el in elements:
            t = el.get('tags') or {}
            if not t or (el.get('type'), el.get('id')) in gezien:
                continue
            gezien.add((el.get('type'), el.get('id')))
            if el.get('type') == 'node':
                p = np.array([float(v) for v in xz(el['lat'], el['lon'])])
                if t.get('rcn_ref'):
                    self.knopen.append((p, str(t['rcn_ref'])[:3]))
                model = next((m for (k, v), m in LOS.items() if t.get(k) == v), None)
                if model == 'windturbine' and t.get('generator:source') != 'wind':
                    model = None
                if model:
                    self.los.append((model, p, t, el.get('id', 0)))
                    continue
                s = soort({k: v for k, v in t.items() if k != 'building'})
                if s:
                    self.punten.append((s, naam_van(t), p))
                elif plaatnaam(t):
                    self.naamplaten.append((plaatnaam(t), p, True))
                elif t.get('leisure') == 'playground':
                    self.speel.append((p, None, el.get('id', 0)))
                continue
            vormen = (
                [el['geometry']]
                if el.get('type') == 'way' and 'geometry' in el
                else [m['geometry'] for m in el.get('members', []) if m.get('role') == 'outer' and 'geometry' in m]
            )
            for g in vormen:
                x, z = xz(np.array([q['lat'] for q in g]), np.array([q['lon'] for q in g]))
                P = np.stack([x, z], 1)
                if t.get('power') == 'line':
                    self.lijnen.append(P)
                    continue
                if len(P) >= 4 and 'building' in t and not soort(t) and plaatnaam(t, True):
                    self.naamplaten.append((plaatnaam(t, True), P[:-1].mean(0), False))
                if len(P) < 4 or 'building' in t:
                    continue
                if t.get('leisure') == 'playground':
                    self.speel.append((P.mean(0), P, el.get('id', 0)))
                elif t.get('man_made') in ('windmill', 'water_tower'):
                    self.los.append((LOS['man_made', t['man_made']], P.mean(0), t, el.get('id', 0)))
                else:
                    s = soort(t)
                    if s:
                        self.terreinen.append((s, naam_van(t), P, el.get('id', 0)))

    def koppel(self, gebouwen):
        """gebouwen: [(punten, tags, id), ...] -> {index: [(soort, naam, punt), ...]}. Vult ook self.platen: {index: [(naam,
        punt of None, van een bedrijf), ...]}"""
        from scipy.spatial import cKDTree

        uit, self.platen = {}, {}
        vormen = [np.asarray(b[0], float) for b in gebouwen]
        vormen = [v[:-1] if len(v) > 3 and np.allclose(v[0], v[-1]) else v for v in vormen]
        for i, (_, t, _) in enumerate(gebouwen):
            s = soort(t)
            if s and len(vormen[i]) > 2:
                uit[i] = [(s, naam_van(t), None)]
            elif plaatnaam(t, True):
                self.platen[i] = [(plaatnaam(t, True), None, False)]
        goed = [i for i, v in enumerate(vormen) if len(v) > 2]
        if not goed:
            return uit
        boom = cKDTree(np.array([vormen[i].mean(0) for i in goed]))

        def bij(p):
            kand = [goed[k] for k in boom.query_ball_point(p, 60)]
            raak = next((i for i in kand if binnen(vormen[i], p)), None)
            if raak is None:  # punt voor de gevel gezet, of op de stoep
                d = [(_afstand(vormen[i], p), i) for i in kand if gebouwen[i][1].get('building') not in BIJGEBOUW]
                if d and min(d)[0] < 11:
                    raak = min(d)[1]
            return raak

        for naam, p, zaak in self.naamplaten:
            raak = bij(p)
            # de naam van een heel gebouw kan al op het gebouw zelf staan, of op de pui
            al = [*self.platen.get(raak, ()), *((f[1],) for f in uit.get(raak, ()))]
            if raak is not None and not any(q[0] == naam for q in al):
                self.platen.setdefault(raak, []).append((naam, p if zaak else None, zaak))
        for s, naam, p in self.punten:
            raak = bij(p)
            if raak is None:
                continue
            lijst = uit.setdefault(raak, [])
            # het gebouw heet 'retail' en het punt zegt wélke winkel: het punt wint
            uit[raak] = [f for f in lijst if f[2] is not None or f[0] in HEEL and f[0] != s] + [(s, naam, p)]
        for s, naam, P, _ in self.terreinen:
            m = P.mean(0)
            straal = float(np.sqrt(((P - m) ** 2).sum(1)).max()) + 1
            leden = []
            for k in boom.query_ball_point(m, straal):
                i = goed[k]
                b = gebouwen[i][1].get('building')
                if b in ('garage', 'garages', 'shed', 'carport', 'roof', 'church', 'chapel', 'house', 'greenhouse'):
                    continue
                if binnen(P, vormen[i].mean(0)):
                    v = vormen[i]
                    opp = 0.5 * abs(np.dot(v[:, 0], np.roll(v[:, 1], 1)) - np.dot(v[:, 1], np.roll(v[:, 0], 1)))
                    leden.append((opp, i))
            # de naam staat op het grootste gebouw; de andere krijgen wel dezelfde stijl
            for n, (opp, i) in enumerate(sorted(leden, reverse=True)):
                if opp > 45 and i not in uit:
                    uit[i] = [(s, naam if n == 0 else '', None)]
        return uit


def gevel(randen, functies, rand_route):
    """Verdeelt de functies over de gevels. randen: [(a, b, lengte, normaal, zichtbaar, afstand), ...]
    -> [(randnummer, soort, naam, s0, s1), ...] met s in meters vanaf a."""
    if not randen or rand_route < 0:
        return []
    per = {}
    past = lambda k: max(1, int(randen[k][2] // 3.2))  # zoveel puien passen er naast elkaar
    # met een echte naam eerst: past niet alles, dan vervalt een winkel zonder naam
    for s, naam, p in sorted(functies, key=lambda f: not f[1])[:24]:
        k = rand_route
        if p is not None:
            # het punt ligt vaak bij de deur: neem die gevel als je hem vanaf de route kunt zien
            def d(i):
                a, b, L, *_ = randen[i]
                q = np.clip(np.dot(p - a, b - a) / (L * L), 0, 1)
                return float(np.linalg.norm(a + (b - a) * q - p))

            zicht = [i for i, r in enumerate(randen) if r[4] and r[2] >= 3]
            if zicht and min(map(d, zicht)) < 12:
                vrij = [i for i in zicht if len(per.get(i, ())) < past(i)]
                k = min(vrij or zicht, key=d)
        per.setdefault(k, []).append((s, naam, p))
    uit = []
    for k, fs in per.items():
        a, b, L, *_ = randen[k]
        if L < 2.6:
            continue
        fs = fs[: past(k)]
        fs.sort(key=lambda f: 0 if f[2] is None else float(np.dot(f[2] - a, b - a)))
        deel = (L - 0.3) / len(fs)
        for n, (s, naam, _) in enumerate(fs):
            m = 0.15 + deel * (n + 0.5)
            half = min(deel - 0.25, 26.0 if s in HEEL else 13.0) / 2
            uit.append((k, s, naam, m - half, m + half))
    return uit


def platen(randen, namen, rand_route, bezet=()):
    """Kleine naamborden aan de gevel -> [(randnummer, naam, s, van een bedrijf), ...]; bezet: gevels met een pui."""
    uit, per = [], {}
    for naam, p, zaak in namen[:4]:
        k = rand_route
        zicht = [i for i, r in enumerate(randen) if r[4] and r[2] >= 1.6 and i not in bezet]
        if not zicht:
            return uit
        if p is not None:
            langs = lambda i: np.clip(np.dot(p - randen[i][0], randen[i][1] - randen[i][0]) / randen[i][2] ** 2, 0, 1)
            k = min(zicht, key=lambda i: np.linalg.norm(randen[i][0] + (randen[i][1] - randen[i][0]) * langs(i) - p))
        elif k not in zicht:
            k = max(zicht, key=lambda i: randen[i][2])
        per.setdefault(k, []).append((naam, zaak))
    for k, rij in per.items():
        L = randen[k][2]
        rij = rij[: max(1, int(L // 2.6))]
        uit += [(k, naam, L * (n + 0.5) / len(rij), zaak) for n, (naam, zaak) in enumerate(rij)]
    return uit


def stoep(s: str, breed: float, rng):
    """Spullen voor de pui -> [(model, langs de gevel vanaf het midden, afstand uit de gevel, ruimte), ...]"""
    uit, bezet = [], []
    for model, n, uitstek, ruimte in STOEP.get(s, ()):
        n = max(1, round(n * min(2.0, breed / 6)))
        for i in range(n):
            for _ in range(8):
                # niet voor de deur (die zit in het midden, zie puien.js)
                x = rng.uniform(0.9 + ruimte, max(1.0 + ruimte, breed / 2 - ruimte * 0.5)) * rng.choice([-1, 1])
                if all(math.hypot(x - q[0], uitstek - q[1]) > ruimte + q[2] for q in bezet):
                    bezet.append((x, uitstek, ruimte))
                    vol = model.startswith('terras') and rng.random() < 0.65  # aan de meeste tafels zit iemand
                    uit.append(
                        (model + '_bezet' if vol else model, float(x), uitstek + float(rng.uniform(0, 0.15)), ruimte)
                    )
                    break
    return uit


# voorwerpen die dicht langs de weg mogen staan (world.inst schuift grote dingen anders de gevel in)
KLEIN = {m for vs in STOEP.values() for m, *_ in vs} - {'brandweerauto', 'ambulance'}
KLEIN |= {
    'terras_bezet',
    'terras_parasol_bezet',
    'schoolhek',
    'laadpaal',
    'glascontainer',
    'infobord',
    'knoop',
    'boom_bak',
}
MASTEN = 280.0  # m: zo ver van de route worden hoogspanningsmasten nog neergezet


def terrein(werk, inst, vrij, h_at, T, tree_r, footprints, weiden, weg) -> int:
    """Alles wat bij een terrein hoort en niet bij een gevel. Geeft het aantal geplaatste voorwerpen."""
    from scipy.spatial import cKDTree

    from .europa import key

    rx, rz, _, heading = weg
    middens = np.array([p.mean(0) for p in footprints]) if len(footprints) else np.zeros((0, 2))
    huizen = cKDTree(middens) if len(middens) else None
    n = 0

    def in_huis(p, marge):
        if huizen is None:
            return False
        for i in huizen.query_ball_point(p, 45):
            if binnen(footprints[i], p) or _afstand(footprints[i], p) < marge:
                return True
        return False

    def naar_weg(p):
        d, i = tree_r.query(p)
        return float(d), int(i), math.atan2(rx[i] - p[0], rz[i] - p[1])

    def zet(model, p, ruimte, hoek):
        nonlocal n
        if in_huis(p, ruimte) or not vrij(p[0], p[1], ruimte):
            return False
        if inst('eu_' + model, float(p[0]), float(p[1]), 1.0, float(hoek)):
            n += 1
            return True
        return False

    def toestellen(P, midden, rng, aantal, straal=11.0):
        """Speeltoestellen verspreid binnen terrein P (of een cirkel), dicht bij de kant van de route."""
        gezet = []
        lo, hi = (P.min(0), P.max(0)) if P is not None else (midden - straal, midden + straal)
        proef = sorted((rng.uniform(lo, hi) for _ in range(140)), key=lambda p: tree_r.query(p)[0] + rng.uniform(0, 25))
        for p in proef:
            if len(gezet) >= aantal:
                break
            if P is not None and (not binnen(P, p) or _afstand(P, p) < 2.6):
                continue
            if any(np.hypot(*(p - q)) < 6.5 for q in gezet):
                continue
            if zet(SPEEL[len(gezet) % len(SPEEL)], p, 2.6, rng.uniform(0, 6.28)):
                gezet.append(p)

    for p, P, oid in werk.speel:
        if naar_weg(p)[0] < 130:
            toestellen(P, p, np.random.default_rng(key('speel', oid)), 5)
    for s, _, P, oid in werk.terreinen:
        d, i, hoek = naar_weg(P.mean(0))
        near = float(tree_r.query(P)[0].min())
        if s in ('school', 'kinderopvang') and near < 90:
            toestellen(P, P.mean(0), np.random.default_rng(key('plein', oid)), 4 if s == 'school' else 3)
            # hek rondom, in stukken van 2,5 m; het stuk het dichtst bij de route is de ingang
            hoekpunten = np.vstack([P, P[:1]]) if not np.allclose(P[0], P[-1]) else P
            s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(hoekpunten, axis=0).T))]
            q_ = np.linspace(0, s_[-1], max(4, int(s_[-1] // 2.5)) + 1)
            R = np.stack([np.interp(q_, s_, hoekpunten[:, k]) for k in (0, 1)], 1)
            m_ = (R[:-1] + R[1:]) / 2
            af = tree_r.query(m_)[0]
            for k, (q, r) in enumerate(zip(m_, np.diff(R, axis=0))):
                if af[k] < 75 and k != int(af.argmin()):
                    zet('schoolhek', q, 0.15, -math.atan2(r[1], r[0]))
        elif s == 'tankstation' and d < 90:
            zet('tankluifel', P.mean(0), 4.5, hoek)
    for s, _, p in werk.punten:
        if s == 'tankstation' and naar_weg(p)[0] < 60 and not in_huis(p, 2.0):
            zet('tankluifel', p, 4.5, naar_weg(p)[2])

    # vee in de wei
    for P, (t, oid) in weiden:
        rng = np.random.default_rng(key('vee', oid))
        if len(P) < 4 or rng.random() > 0.6 or t.get('meadow') in ('transitional', 'perpetual'):
            continue
        d = tree_r.query(P)[0]
        if d.min() > 60 or np.ptp(P, 0).max() < 35:
            continue
        dier = rng.choice(['koe', 'koe_bruin', 'schaap', 'paard'], p=[0.42, 0.13, 0.33, 0.12])
        proef = [p for p in rng.uniform(P.min(0), P.max(0), (160, 2)) if binnen(P, p) and 14 < tree_r.query(p)[0] < 95]
        if not proef:
            continue
        hart, gezet = proef[0], []
        for p in sorted(proef, key=lambda p: float(np.hypot(*(p - hart))) + rng.uniform(0, 22)):
            if len(gezet) >= (3 if dier == 'paard' else rng.integers(5, 11)):
                break
            if _afstand(P, p) > 3 and all(np.hypot(*(p - q)) > 3.2 for q in gezet):
                if zet(dier, p, 2.0, rng.normal(0.6, 0.8)):
                    gezet.append(p)

    for model, p, t, oid in werk.los:
        d, i, hoek = naar_weg(p)
        groot = model in ('molen', 'watertoren', 'windturbine')
        if d < (280 if groot else 60) and not (groot and d < 9):
            if inst('eu_' + model, float(p[0]), float(p[1]), 1.0, hoek):
                n += 1

    # hoogspanning: masten op de knikpunten, geleiders ertussen. Een mast mag nooit wegvallen, want dan hangen de draden in
    # de lucht (tot 15.4 gebeurde dat bij water en vlak langs de weg): te dicht bij de route schuift hij opzij, draden mee.
    for P in werk.lijnen:
        P = np.asarray(P, float).copy()
        d, i = tree_r.query(P)
        for k in np.flatnonzero(d < weg[2][i] / 2 + 5.5):
            r = np.array([rx[i[k]], rz[i[k]]])
            v = (
                P[k] - r
                if d[k] > 0.5
                else np.array([math.cos(math.radians(heading[i[k]])), math.sin(math.radians(heading[i[k]]))])
            )
            P[k] = r + v / np.hypot(*v) * (weg[2][i[k]] / 2 + 5.5)
        dicht = d < MASTEN
        doen = dicht | np.r_[False, dicht[:-1]] | np.r_[dicht[1:], False]
        doen &= d < MASTEN * 1.6
        for k in np.flatnonzero(doen):
            r = P[min(len(P) - 1, k + 1)] - P[max(0, k - 1)]
            T(*P[k])['inst'].setdefault('eu_hoogspanningsmast', []).append(
                [
                    round(float(P[k, 0]), 2),
                    round(float(h_at(*P[k])), 2),
                    round(float(P[k, 1]), 2),
                    1.0,
                    round(-math.atan2(r[1], r[0]), 3),
                ]
            )
            n += 1
        for a, b, da, db in zip(P[:-1], P[1:], doen[:-1], doen[1:]):
            if da and db and np.hypot(*(b - a)) < 700:
                y0, y1 = float(h_at(*a)), float(h_at(*b))
                T(*((a + b) / 2))['inst'].setdefault('kabel', []).append(
                    [round(float(v), 2) for v in (a[0], y0, a[1], b[0], y1, b[1])]
                )

    # fietsknooppunten: het groen-witte bordje met het nummer
    for p, nr in werk.knopen:
        d, i, _ = naar_weg(p)
        if d > 25:
            continue
        hd = math.radians(float(heading[i]))
        rechts = np.array([math.cos(hd), math.sin(hd)])
        q = np.array([rx[i], rz[i]]) + rechts * (weg[2][i] / 2 + 1.3)
        y = float(h_at(*q))
        T(*q)['inst'].setdefault('knoop', []).append(
            [round(float(q[0]), 2), round(y, 2), round(float(q[1]), 2), round(-hd, 3), nr]
        )
        n += 1
    return n
