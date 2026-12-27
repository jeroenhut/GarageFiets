"""Europese bouwkit voor OSM-plattegronden en herbruikbare losse huizen."""

from collections import defaultdict
from functools import lru_cache
import hashlib, json, math
from pathlib import Path
import numpy as np
from . import buildings

STYLES = {
    'laagland': (
        'Lage Landen',
        'north',
        'klinker klinker turf geel handvorm kalkwit',
        'e5dec7 f1e5d7 743d30 345c43',
        'hollepan hollepan lei',
        46,
        'trap erker kroon',
        'wheat maize roots barley',
    ),
    'noordzee': (
        'Noordzeekust',
        'north',
        'klinker turf handvorm geel rabat',
        'f0ebdd deba75 934533 ecdfca',
        'hollepan lei',
        45,
        'erker kroon luifel',
        'barley wheat rape roots',
    ),
    'brits': (
        'Britse eilanden',
        'north',
        'turf klinker handvorm graniet zandsteen kalkwit',
        'eee7d8 d7d1bb e6dacc bfcad0',
        'lei lei hollepan',
        39,
        'erker portiek kroon',
        'meadow barley wheat rape',
    ),
    'atlantisch': (
        'Atlantisch westen',
        'central',
        'graniet graniet kalk kalkwit kalkwit zandsteen',
        'e8e4d7 e6dac4 f4eee3 d3c8b9',
        'lei lei zink',
        44,
        'luiken kroon portiek',
        'wheat maize barley meadow',
    ),
    'frans': (
        'Binnenland Frankrijk',
        'central',
        'kalk kalkwit pleister zandsteen kalkwit',
        'f6e8ca ebd5ac eedebe f4efe3',
        'romana lei hollepan',
        35,
        'luiken kroon luifel',
        'wheat sunflower rape maize',
    ),
    'midden': (
        'Midden-Europa',
        'central',
        'kalkwit crepi pleister handvorm zandsteen',
        'e9dfba f2ead7 e9c4a4 d8dcc9',
        'hollepan lei',
        42,
        'vakwerk portiek kroon',
        'wheat rape barley maize',
    ),
    'alpen': (
        'Alpen en hoogland',
        'alps',
        'lariks kalkwit kalkwit pleister graniet',
        'f9f3dc ebd7b5 dfb891 f2ebe1',
        'lei hollepan shingle',
        29,
        'chalet balkon vakwerk',
        'meadow barley maize meadow',
    ),
    'noords': (
        'Scandinavië',
        'nordic',
        'rabat delen delen rabat kalkwit',
        '973d2e d5a649 f0eadd 5c7681 385440 a24132',
        'zink hollepan shingle',
        37,
        'portiek daklijst veranda',
        'barley barley meadow rape',
    ),
    'baltisch': (
        'Baltische regio',
        'nordic',
        'delen rabat pleister klinker crepi',
        'afb291 f1ce80 a56847 eae6d0 7094a1',
        'zink hollepan lei',
        38,
        'daklijst portiek veranda',
        'barley wheat rape roots',
    ),
    'oost': (
        'Oost-Europa',
        'central',
        'crepi kalkwit klinker rabat pleister',
        'e9dcb2 e2b890 d8d5be e8eadc b0c5ba',
        'hollepan zink lei',
        36,
        'portiek luiken kroon',
        'wheat rape sunflower roots',
    ),
    'donau': (
        'Donau en Balkan',
        'central',
        'crepi pleister kalkwit handvorm kalk',
        'f1d0a6 efdaa8 e9e6d9 efc9b9',
        'romana hollepan',
        31,
        'luiken balkon veranda',
        'maize sunflower wheat barley',
    ),
    'iberisch': (
        'Iberisch schiereiland',
        'med',
        'kalkwit kalkwit pleister kalk zandsteen',
        'faf6eb f0e8d0 e5bc85 e4ac8a',
        'romana romana hollepan',
        22,
        'balkon luiken kroon',
        'barley wheat sunflower maize',
    ),
    'mediterraan': (
        'Middellandse Zee',
        'med',
        'pleister kalkwit pleister breuksteen kalk',
        'eab969 edd3af d28c69 f1ddc2 d6ad8c e9c583',
        'romana romana hollepan',
        24,
        'luiken balkon luifel',
        'wheat sunflower barley maize',
    ),
    'adriatisch': (
        'Adriatische en Egeïsche kust',
        'med',
        'kalk kalkwit kalkwit breuksteen crepi',
        'f6f1dc fdf8f0 ebd5ae e5be86',
        'romana romana hollepan',
        21,
        'balkon luiken veranda',
        'barley wheat sunflower maize',
    ),
}
TYPES = (
    'dorp',
    'smal',
    'herenhuis',
    'cottage',
    'tweeonderkap',
    'villa',
    'rijhuis',
    'hof',
    'winkel',
    'blok',
    'schuur',
    'loods',
)
SHAPES = (
    (9, 12, 2, 2.52, 1.08, 'portiek'),
    (6.7, 12, 3, 2.34, 1.12, 'daklijst'),
    (11, 14, 3, 2.48, 1.25, 'kroon'),
    (10, 8, 1, 2.6, 1.09, 'luifel'),
    (15, 10, 2, 2.72, 1.38, 'erker'),
    (14, 12, 2, 3.10, 1.53, 'balkon'),
    (6.2, 11, 2, 2.35, 1.18, 'kroon'),
    (16, 9, 2, 2.78, 1.18, 'veranda'),
    (13, 11, 3, 2.8, 1.2, 'winkel'),
    (22, 13, 4, 3.2, 1.63, 'blok'),
    (14, 23, 1, 3, 1, 'stal'),
    (22, 31, 2, 5, 1, 'hal'),
)
SPECIAL = {
    k: i
    for i, words in [
        (8, 'retail supermarket kiosk commercial'),
        (9, 'apartments office school hotel hospital'),
        (10, 'farm_auxiliary barn stable cowshed shed hut'),
        (11, 'garages garage industrial warehouse factory service carport greenhouse'),
    ]
    for k in words.split()
}
WALLS = {
    'brick': 'klinker',
    'bricks': 'handvorm',
    'concrete': 'crepi',
    'cement_block': 'crepi',
    'render': 'kalkwit',
    'plaster': 'kalkwit',
    'stone': 'breuksteen',
    'granite': 'graniet',
    'sandstone': 'zandsteen',
    'limestone': 'kalk',
    'wood': 'lariks',
    'timber': 'eiken',
    'wood_panels': 'rabat',
    'metal': 'zink',
    'steel': 'zink',
    'glass': 'glass',
    'tiles': 'pleister',
}
ROOF = {
    'roof_tiles': 'hollepan',
    'tiles': 'hollepan',
    'tile': 'hollepan',
    'clay': 'romana',
    'slate': 'lei',
    'stone': 'lei',
    'metal': 'zink',
    'zinc': 'zink',
    'sheet_metal': 'zink',
    'copper': 'zink',
    'shingle': 'shingle',
    'wood': 'shingle',
    'wood_shingles': 'shingle',
}
COUNTRIES = {
    c: k
    for k, cc in {
        'laagland': 'NLD BEL',
        'noordzee': 'DNK',
        'brits': 'GBR IRL IMN',
        'atlantisch': 'JEY GGY',
        'frans': 'FRA',
        'midden': 'DEU LUX CZE',
        'alpen': 'CHE AUT LIE AND',
        'noords': 'SWE NOR FIN ISL FRO',
        'baltisch': 'EST LVA LTU',
        'oost': 'POL UKR BLR RUS SVK MDA',
        'donau': 'HUN ROU SRB BGR MKD BIH KOS SVN',
        'iberisch': 'PRT ESP GIB',
        'mediterraan': 'ITA SMR MCO MLT',
        'adriatisch': 'GRC HRV ALB MNE CYP TUR CYN',
    }.items()
    for c in cc.split()
}


def key(*xs):
    return int.from_bytes(hashlib.blake2b('|'.join(map(str, xs)).encode(), digest_size=8).digest(), 'little')


@lru_cache(None)
def borders():
    """Landsgrenzen, één keer ingelezen en klaargezet om snel te kunnen vragen of een punt erin ligt."""
    from shapely.geometry import shape
    from shapely.prepared import prep

    return [
        (cc, g.bounds, prep(g))
        for cc, obj in json.loads(Path(__file__).with_name('europe.json').read_text()).items()
        if cc in COUNTRIES
        for g in [shape(obj)]
    ]


def land(lat, lon):
    """Landcode (NLD, DEU...) van een plek, of None."""
    from shapely.geometry import Point

    p = Point(lon, lat)
    return next((cc for cc, (l, b, r, t), g in borders() if l <= lon <= r and b <= lat <= t and g.covers(p)), None)


def region(lat, lon, elev):
    """In welke bouwstreek ligt dit punt? Land gaat voor; binnen Frankrijk en andere grote landen telt ook de ligging en
    hoogte."""
    cc = land(lat, lon)
    if cc == 'FRA':
        if lat < 44.4 and lon > 2.6 and elev < 690:
            return 'mediterraan'
        if lon < 0.2 and lat > 46 or lat > 48.5 and lon < 1.6:
            return 'atlantisch'
        if lon > 6.8 and lat > 47.7:
            return 'midden'
        if lat > 49.8 and lon > 1.8:
            return 'laagland'
    if cc == 'DEU' and lat > 52:
        return 'noordzee'
    if cc == 'BEL' and lat < 50.5:
        return 'frans'
    if cc == 'ESP' and lat > 42.7 and lon < -1.8:
        return 'atlantisch'
    if cc == 'AUT' and elev < 520 and lon > 14.7:
        return 'donau'
    if cc == 'HRV' and lat > 45 and lon > 15:
        return 'donau'
    if cc == 'ITA' and lat >= 46.3 and elev > 460:
        return 'alpen'
    if elev > 720 and ((43.7 < lat < 48.8 and 5 < lon < 16.8) or (42.2 < lat < 43.5 and -2.4 < lon < 3.4)):
        return 'alpen'
    return COUNTRIES.get(
        cc,
        {'north': 'noordzee', 'alps': 'alpen', 'med': 'mediterraan', 'nordic': 'noords'}.get(
            buildings.region(lat, lon, elev), 'midden'
        ),
    )


def rgb(v):
    """Kleur uit een OSM-tag (naam of hexcode) als drie getallen. None als hij niet te lezen is."""
    v = str(v).lower().split(';')[0].strip().lstrip('#')
    v = dict(
        red='a83b2a',
        orange='bc5a31',
        brown='815338',
        grey='838381',
        gray='838381',
        darkgrey='474649',
        black='2a2a29',
        white='f0eee3',
        cream='efe0b3',
        yellow='eabe5c',
        green='43684b',
        blue='44698e',
        pink='daa9a4',
        beige='d8bf98',
        terracotta='b5482c',
    ).get(v, v)
    if len(v) == 3:
        v = ''.join(c * 2 for c in v)
    if len(v) == 6:
        try:
            a = np.array(list(bytes.fromhex(v))) / 255.0
            if len(a) == 3:
                return a
        except ValueError:
            pass


def pick(rng, s):
    return str(rng.choice(s.split()))


def tag(t, *ks):
    return next((str(t[k]).split(';')[0].strip().lower() for k in ks if t.get(k)), '')


def style(zone, i, t, rng, obs=None, ortho=None, flavour=0):
    """De complete stijl van een huis: vormtype `i` met de materialen, kleuren en daken van streek `zone`. Tags van de
    kaart gaan altijd voor. `flavour` kiest het detail."""
    _, reg, mats, pal, roofs, angle, details, _ = STYLES[zone]
    _, _, _, spacing, ww, detail = SHAPES[i]
    accent = details.split()[flavour % 3] if i < 8 and flavour < 3 else detail
    if i == 6 and accent == 'veranda':
        accent = 'daklijst'
    wall = pick(rng, mats)
    if i == 10:
        wall = pick(rng, 'eiken lariks klinker')
    if i == 11:
        wall = pick(rng, 'crepi zink')
    if tag(t, 'building:architecture', 'building:material') in ('half-timbered', 'timber_framing', 'fachwerk'):
        accent = 'vakwerk'
    manual = WALLS.get(tag(t, 'building:material', 'building:facade:material', 'facade:material'))
    if manual:
        wall = manual
    elif obs and i < 10 and obs.get('brick', 0) > 0.49 and obs.get('trust', 0) > 0.42 and reg in ('central', 'north'):
        wall = pick(rng, 'klinker handvorm turf')
    custom = rgb(tag(t, 'building:colour', 'building:color', 'colour', 'color'))
    if custom is not None and not manual and i < 10:
        wall = 'rabat' if reg == 'nordic' else 'kalkwit'
    painted = wall in ('rabat', 'delen', 'kalkwit', 'pleister', 'crepi')
    if painted:
        tint = rgb(pick(rng, pal if wall in ('delen', 'rabat') or reg != 'nordic' else 'f5ecd9 e7e3cb cec2a4')) / 0.91
        if wall in ('kalkwit', 'pleister', 'crepi') and zone == 'laagland':
            tint = rgb('f2e8d6')
    else:
        tint = np.ones(3) * rng.uniform(0.78, 1.08)
    if obs and obs.get('color') is not None:
        w = obs['trust'] * (0.52 if painted else 0.23)
        tint = (1 - w) * tint + w * np.clip(np.array(obs['color']) * 1.23, 0.26, 1.1)
    if custom is not None:
        tint = custom / (0.91 if painted else 0.77)
    tint = np.clip((tint * rng.uniform(0.94, 1.04)) ** 2.2, 0.02, 1)
    roof = ROOF.get(tag(t, 'roof:material'), pick(rng, roofs))
    roofcol = rgb(
        pick(
            rng,
            '9e4830 b35835 994033 8a3d26 583832'
            if roof in ('hollepan', 'romana')
            else '52555a 44444a 656164 525762 695e57',
        )
    )
    if ortho is not None:
        roofcol = 0.45 * roofcol + 0.55 * ortho
    elif obs and obs.get('roof_warm', 0) > 0.32 and roof in ('hollepan', 'romana'):
        roofcol = 0.48 * roofcol + 0.52 * rgb('ad4c30')
    rc = rgb(tag(t, 'roof:colour', 'roof:color'))
    if rc is not None:
        roofcol = rc
    try:
        pitch = float(t['roof:angle'])
    except (ValueError, TypeError, KeyError):
        pitch = angle + rng.uniform(-5, 5)
    shape = t.get('roof:shape')
    hip = (
        shape in ('hipped', 'half-hipped', 'pyramidal', 'hip')
        if shape
        else (i in (5, 7) or (reg == 'med' and rng.random() < 0.54))
    )
    sh = (
        rgb(
            pick(
                rng,
                '1f4a3a 475a50 394856 622e29 2e5354 63342b 2d413e'
                if reg != 'med'
                else '2b523d 466443 3b5853 614134 1a4836 2e5860',
            )
        )
        ** 2.2
    )
    return dict(
        zone=zone,
        type=i,
        model=zone + '_' + TYPES[i],
        accent=accent,
        wall=('eu_' + wall if wall != 'glass' else wall),
        tint=tint,
        shutters=(accent == 'luiken' or (reg in ('alps', 'med') and rng.random() < 0.7)) and i < 10,
        shutter_col=sh,
        roof='eu_' + roof,
        roofcol=roofcol,
        wood_top=(accent == 'chalet' or reg == 'alps' and i < 8 and rng.random() < 0.45),
        balcony=accent in ('balkon', 'chalet', 'blok') or (reg == 'med' and i in (2, 5, 8)),
        hip=hip,
        pitch=float(np.clip(pitch, 9, 58)),
        spacing=spacing * rng.uniform(0.94, 1.04),
        win_w=ww * rng.uniform(0.92, 1.08),
        win_h=rng.uniform(1.22, 1.72),
        shutter_open=rng.random() < 0.88,
        shop=i == 8,
        plain=i >= 10,
        panes=flavour % 3,
        door_side=flavour % 3,
        trim=rgb(pick(rng, 'eaddbe e8e4d9 f6f0dc fffff3')) ** 2.2,
    )


from .catalogus import Catalog, edition


class Kit:
    """Geeft elk gebouw langs de route een stijl die bij de streek past, en onthoudt wat er al staat zodat buren niet te
    veel op elkaar lijken."""

    def __init__(self, rt, samples):
        self.zones = [region(la, lo, h) for la, lo, h in zip(rt.lat[::100], rt.lon[::100], rt.ele[::100])]
        self.used = defaultdict(list)
        self.catalog = Catalog()
        self.samples = sorted(samples or [], key=lambda s: s['d'])
        self.sd = np.array([s['d'] for s in self.samples])
        self.audit = []

    def zone(self, index):
        return self.zones[min(len(self.zones) - 1, max(0, int(index) // 100))]

    def observe(self, d, side, radius=45):
        """Gemiddelde van de straatbeelden rond deze plek, aan deze kant van de weg. Dichtbij en betrouwbaar telt
        zwaarder. Leeg zonder beelden."""
        if not len(self.sd):
            return {}
        group = []
        seen = set()
        l, r = self.sd.searchsorted([d - radius, d + radius])
        for s in self.samples[l:r]:
            ident = s.get('image', s['d'])
            if ident in seen:
                continue
            seen.add(ident)
            v = s.get(side, {})
            w = (
                max(0.01, 1 - abs(s['d'] - d) / radius) ** 0.65
                * s.get('alignment', 1)
                * (0.98 if s.get('src') == 'labels' else 0.63)
                * v.get('quality', 1)
            )
            if w > 0.04:
                group.append((v, w))
        if not group:
            return {}
        obs = {}
        for k in ('veg_high', 'veg_low', 'built', 'dry', 'sky', 'brick', 'roof_warm', 'color'):
            pairs = [
                (v[k], w)
                for v, w in group
                if v.get(k) is not None and (k not in ('brick', 'color', 'roof_warm') or v.get('built', 0) > 0.085)
            ]
            if pairs:
                a, b = zip(*pairs)
                obs[k] = np.average(a, weights=b, axis=0).tolist()
        obs['trust'] = min(1, sum(w for v, w in group if v.get('built', 0) > 0.085))
        obs['coverage'] = min(1, sum(w for v, w in group))
        return obs

    def choose(self, zone, t, oid, cen, area, width, d, side, dr, ortho=None):
        """Kiest vorm en stijl voor één gebouw. Van de vormen die bij het gebruik passen, wint die het minst op de buren
        lijkt. De keuze hangt vast aan het OSM-nummer, zodat een huis bij opnieuw bouwen niet verandert."""
        b = t.get('building', 'yes')
        rng = np.random.default_rng(key('huis', oid if oid else tuple(np.round(cen, 1)), zone))
        if t.get('shop') and t.get('shop') not in ('no', 'vacant'):
            pool = (8,)
        elif b in SPECIAL:
            pool = (SPECIAL[b],)
        elif b in ('terrace', 'terraced_house'):
            pool = (6, 4)
        elif b in ('semidetached_house', 'semi'):
            pool = (4,)
        elif b in ('farm', 'farmhouse'):
            pool = (7, 3)
        elif area < 24:
            pool = (10,)
        elif area > 480:
            pool = (9, 11) if b == 'yes' else (9,)
        elif width < 7:
            pool = (1, 6, 0)
        elif area > 170:
            pool = (4, 5, 7, 2, 0)
        else:
            pool = (0, 1, 2, 3, 4, 5, 6, 7)
        cell = tuple(np.floor(np.array(cen) / self.catalog.radius).astype(int))
        nearby = []
        seen = []
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                for x, z, i, n, mat, ed in self.used[(cell[0] + u, cell[1] + v)]:
                    a = math.hypot(x - cen[0], z - cen[1])
                    if a < self.catalog.radius:
                        nearby.append((i, n, mat, 1 - a / self.catalog.radius))
                        seen.append((i, ed))

        def loss(pair):
            i, n = pair
            return (
                sum(w * (2 * (i == j) + 0.4 * (n == f) + 20 * (i == j and n == f)) for j, f, _, w in nearby)
                + rng.random() * 0.55
            )

        i, n = min([(i, n) for i in pool for n in range(4)], key=loss)
        obs = self.observe(d, side) if dr < 66 else {}
        if obs.get('trust', 0) < 0.18:
            obs = {}
        st = style(zone, i, t, rng, obs, ortho, n)
        if not tag(
            t,
            'building:material',
            'building:facade:material',
            'facade:material',
            'building:colour',
            'building:color',
            'colour',
            'color',
        ):
            for _ in range(3):
                if not any(w > 0.78 and mat == st['wall'] for _, _, mat, w in nearby):
                    break
                st = style(zone, i, t, rng, obs, ortho, n)
        v = self.catalog.pick('footprint', rng, t, obs, [v for j, v in seen if j == i]) or 'basis'
        edition(st, v, t)
        self.used[cell].append((*cen, i, n, st['wall'], v))
        self.audit.append(
            dict(
                osm=int(oid),
                edition=v,
                heightSource=t.get('gf_source', 'OSM' if t.get('height') or t.get('building:levels') else 'model'),
                m=round(d),
                side=side,
                model=st['model'],
                detail=st['accent'],
                wall=st['wall'],
                roof=st['roof'],
                photo=round(obs.get('trust', 0), 2),
                ortho=ortho is not None,
                tag=bool(
                    t.keys() & {'building:material', 'roof:shape', 'building:colour', 'roof:material', 'roof:colour'}
                ),
            )
        )
        return st

    def report(self):
        """Verantwoording van alle keuzes, voor `keuzes.json`: wat is er gekozen en waarop was dat gebaseerd?"""
        return dict(
            version=2,
            catalog=self.catalog.hits,
            styles=[STYLES[z][0] for z in dict.fromkeys(self.zones)],
            # waar welke streek begint, als deel van de route: [[0, 'Lage Landen'], [0.4, ...]]
            traject=[
                [round(i / len(self.zones), 4), STYLES[z][0]]
                for i, z in enumerate(self.zones)
                if not i or z != self.zones[i - 1]
            ],
            models=len(set(a['model'] for a in self.audit)),
            variants=len(set((a['model'], a['detail'], a['wall'], a['roof']) for a in self.audit)),
            photoMatches=sum(a['photo'] > 0 for a in self.audit),
            orthoMatches=sum(a['ortho'] for a in self.audit),
        )
