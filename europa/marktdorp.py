"""Vierde voorbeeldrit (13.0): een verzonnen dorp waar elke soort gebouw minstens één keer voorkomt.
Handig om puien, borden en straatmeubilair te bekijken zonder internet: python -m europa.marktdorp [doelmap]"""

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app.route import R_EARTH, route_from_coords
from app.terrain import compute_shelter, compute_surface
from app3d import far, kaart, landcover
from app3d.world import build_world

NAAM, LAT, LON, LENGTE = 'Marktdorp', 52.42, 6.71, 1700
# (kenmerk, waarde, naam) langs de winkelstraat, om en om links en rechts
WINKELS = [
    ('shop', 'greengrocer', 'De Groene Hoek'),
    ('shop', 'bakery', 'Bakkerij Van Dalen'),
    ('amenity', 'pharmacy', 'Apotheek Marktdorp'),
    ('shop', 'butcher', 'Slagerij Bos'),
    ('shop', 'florist', 'Bloemen aan de Brink'),
    ('amenity', 'cafe', 'Café De Linde'),
    ('shop', 'bicycle', 'Tweewielers Smit'),
    ('shop', 'books', 'Boekhandel Letterlust'),
    ('amenity', 'ice_cream', ''),
    ('shop', 'cheese', 'Kaashuis'),
    ('shop', 'hairdresser', 'Kapsalon Knip'),
    ('shop', 'clothes', 'Mode Marleen'),
    ('amenity', 'restaurant', 'Eethuis De Brug'),
    ('shop', 'optician', 'Optiek Helder'),
    ('shop', 'seafood', 'Vishandel De Haven'),
    ('shop', 'toys', 'Speelgoedpaleis'),
    ('amenity', 'bank', ''),
    ('shop', 'wine', 'Wijnkelder'),
    ('shop', 'shoes', 'Schoenmode Van Wijk'),
    ('amenity', 'fast_food', 'Cafetaria Het Hoekje'),
    ('shop', 'jewelry', 'Juwelier Goud'),
    ('shop', 'pet', 'Dierenwereld'),
    ('shop', 'electronics', 'Beeld en Geluid'),
    ('shop', 'chemist', ''),
    ('shop', 'gift', 'Cadeau en Zo'),
    ('amenity', 'doctors', 'Huisartsenpraktijk'),
    ('shop', 'confectionery', 'Bonbon'),
    ('amenity', 'post_office', ''),
]


def elementen():
    noord = math.degrees(1 / R_EARTH)
    oost = noord / math.cos(math.radians(LAT))
    kromme = lambda s: 26 * math.sin(s / 210) + 9 * math.sin(s / 83)
    rng = np.random.default_rng(1307)

    def xy(s, q):  # s meter langs de weg, q meter naar rechts
        t = math.atan((kromme(s + 1) - kromme(s - 1)) / 2)
        return kromme(s) + q * math.cos(t), s - q * math.sin(t)

    def ll(p):
        return dict(lat=LAT + noord * p[1], lon=LON + oost * p[0])

    els = []

    def weg(tags, ps, soort='way'):
        els.append(dict(type=soort, id=7100000 + len(els), tags=tags, geometry=[ll(p) for p in ps]))

    def punt(tags, s, q):
        els.append(dict(type='node', id=7500000 + len(els), tags=tags, **ll(xy(s, q))))

    def vlak(tags, a, b, l, r):
        ps = [xy(j, l) for j in np.linspace(a, b, 12)] + [xy(j, r) for j in np.linspace(b, a, 12)]
        weg(tags, ps + ps[:1])

    def huis(s, q, breed, diep, tags):
        x, y = xy(s, q)
        t = math.atan((kromme(s + 1) - kromme(s - 1)) / 2)
        ps = [
            (
                x + u * breed / 2 * math.sin(t) + v * diep / 2 * math.cos(t),
                y + u * breed / 2 * math.cos(t) - v * diep / 2 * math.sin(t),
            )
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]
        weg(tags, ps + ps[:1])

    weg(
        dict(highway='tertiary', width='6.2', surface='asphalt', name='Dorpsstraat'),
        [xy(s, 0) for s in range(-50, 760, 7)],
    )
    # buiten het dorp: rode fietsstroken
    weg(
        dict(highway='tertiary', width='6.2', surface='asphalt', cycleway='lane'),
        [xy(s, 0) for s in range(753, 1207, 7)],
    )
    weg(
        dict(highway='tertiary', width='6.2', surface='asphalt', cycleway='lane', bridge='yes', layer='1'),
        [xy(s, 0) for s in np.linspace(1203, 1229, 6)],
    )
    weg(
        dict(highway='tertiary', width='6.2', surface='asphalt', cycleway='lane'),
        [xy(s, 0) for s in range(1229, LENGTE + 70, 7)],
    )
    # --- winkelstraat: 60 tot 330 m
    for n, (k, v, naam) in enumerate(WINKELS):
        kant = 1 if n % 2 else -1
        s = 70 + (n // 2) * 18.4
        b = 8.2 + rng.uniform(-0.8, 0.8)
        huis(
            s,
            kant * 13.6,
            b,
            11 + rng.uniform(-1, 1),
            dict(building='yes', **{'building:levels': str(1 + n % 3 % 2 + (n % 5 == 0))}),
        )
        tags = {k: v}
        if naam:
            tags['name'] = naam
        punt(tags, s + 0.6, kant * 9.2)
        huis(s + 9.0, kant * 14.2, 7.4, 10.5, dict(building='house' if n % 3 else 'apartments'))
    # --- openbare gebouwen
    huis(372, -19, 26, 14, dict(building='yes', amenity='townhall', name='Gemeentehuis', **{'building:levels': '2'}))
    huis(375, 21, 27, 18, dict(building='yes', shop='supermarket', name='Super Marktdorp', **{'building:levels': '1'}))
    vlak(dict(amenity='school', name='Basisschool De Kiezel'), 425, 500, -8, -70)
    huis(452, -34, 38, 15, dict(building='yes'))
    vlak(dict(leisure='playground'), 440, 478, 9, 38)
    huis(530, 19, 25, 13, dict(building='yes', amenity='fire_station', name=''))
    huis(538, -20, 22, 13, dict(building='yes', amenity='library', name='Bibliotheek'))
    huis(
        590, -26, 34, 20, dict(building='yes', amenity='hospital', name='Streekziekenhuis', **{'building:levels': '3'})
    )
    huis(585, 18, 17, 12, dict(building='yes', amenity='police'))
    huis(
        640, 19, 17, 11, dict(building='hotel', name='Hotel De Posthoorn', tourism='hotel', **{'building:levels': '3'})
    )
    huis(650, -27, 30, 22, dict(building='yes', leisure='sports_centre', name='Sporthal De Slag'))
    punt(dict(amenity='fuel', name='Tankstation Oost'), 705, 14)
    huis(706, 25, 14, 8, dict(building='retail', shop='kiosk', **{'building:levels': '1'}))
    huis(705, -20, 20, 13, dict(building='yes', shop='car_repair', name='Garage Jansen'))
    punt(dict(amenity='charging_station'), 690, 6.2)
    punt(dict(amenity='recycling'), 672, 6.8)
    punt(dict(tourism='information', information='board'), 407, 6.6)
    punt(dict(rcn_ref='27'), 740, 5)
    for s, q in ((405, -6.4), (520, 6.4)):
        punt(dict(highway='bus_stop'), s, q)
    huis(230, -46, 14, 25, dict(building='church'))
    for s in range(62, 760, 26):
        for kant in (-1, 1):
            if rng.random() < 0.55 and (s > 340 or rng.random() < 0.4):
                punt(
                    dict(natural='tree', genus=str(rng.choice(['Tilia', 'Quercus', 'Platanus', 'Fagus']))),
                    s + 9,
                    kant * 7.4,
                )
            if (s // 26 + (kant > 0)) % 2:
                punt(dict(highway='street_lamp'), s, kant * 4.9)
    for kant in (-1, 1):
        vlak(dict(landuse='residential'), 40, 770, kant * 5, kant * 75)
        # --- buitengebied: laan, weiden met vee, akkers, bos
        for n, (a, b) in enumerate([(790, 985), (985, 1190), (1190, 1420), (1420, 1760)]):
            soort = [
                dict(landuse='meadow'),
                dict(landuse='farmland', crop='wheat'),
                dict(landuse='meadow'),
                dict(landuse='forest', leaf_type='broadleaved'),
            ][(n + (kant > 0) * (n < 3)) % 4 if n < 3 else 3]
            vlak(soort, a, b, kant * 6, kant * 150)
        weg(dict(natural='tree_row', genus='Quercus'), [xy(s, kant * 7.6) for s in range(800, 1180, 20)])
    huis(1010, 34, 21, 14, dict(building='farm'))
    huis(1040, 46, 26, 16, dict(building='barn'))
    punt(dict(man_made='windmill', name='De Hoop'), 1110, -46)
    punt({'power': 'generator', 'generator:source': 'wind'}, 1290, 175)
    weg(dict(power='line'), [xy(1240, -270), xy(1265, -95), xy(1300, 85), xy(1330, 265)])
    # --- 13.1: water met brug, spoor, sport, camping, begraafplaats, markt, kas en monumenten
    weg(dict(natural='water', water='canal'), [(-300, 1209), (300, 1204), (300, 1222), (-300, 1227), (-300, 1209)])
    vlak(dict(natural='water', water='pond'), 1290, 1345, -14, -46)
    weg(
        dict(railway='rail', electrified='contact_line', usage='main'),
        [(-290, 1408), (-120, 1404), (0, 1401), (130, 1398), (290, 1390)],
    )
    x_ = min(np.arange(1380, 1425, 0.5), key=lambda s: abs(xy(s, 0)[1] - 1401))
    punt(dict(railway='level_crossing'), float(x_), 0)
    vlak(dict(leisure='pitch', sport='soccer'), 800, 868, 12, 60)
    vlak(dict(leisure='pitch', sport='tennis'), 880, 916, 12, 48)
    vlak(dict(tourism='camp_site', name='Camping De Meent'), 1235, 1290, 12, 62)
    vlak(dict(landuse='cemetery'), 205, 262, -56, -92)
    vlak(dict(amenity='marketplace'), 391, 411, 8, 25)
    huis(960, 34, 34, 22, dict(building='greenhouse'))
    for s, q, t in (
        (396, 9, dict(historic='memorial', memorial='statue')),
        (404, -11, dict(amenity='fountain')),
        (398, -8, dict(man_made='water_well')),
        (1175, 15, dict(historic='archaeological_site', site_type='megalith', name='Hunebed D99')),
        (930, -13, dict(tourism='information', information='guidepost')),
        (1360, 20, dict(amenity='hunting_stand')),
        (1375, -12, dict(historic='wayside_cross')),
        (1500, 26, dict(man_made='beehive')),
        (1350, -60, {'man_made': 'tower', 'tower:type': 'observation'}),
        (1560, 90, dict(man_made='mast')),
        (1150, -24, dict(man_made='nesting_site')),
        (760, 8, dict(historic='wayside_shrine')),
        (522, 6.4, dict(highway='bus_stop', shelter='yes')),
    ):
        punt(t, s, q)
    weg(dict(highway='residential', width='5'), [xy(345, 0), xy(347, 40), xy(352, 90)])
    weg(dict(highway='residential', width='5'), [xy(415, 0), xy(413, -45), xy(404, -100)])
    punt(dict(place='village', name=NAAM), 200, -16)
    punt(dict(highway='crossing'), 414, 0)
    return els, xy, ll


class Vlak:
    """Hoogte van het verzonnen land: bijna vlak, zoals het hoort."""

    def sample(self, la, lo):
        x = (np.asarray(lo) - LON) * math.radians(1) * R_EARTH * math.cos(math.radians(LAT))
        y = (np.asarray(la) - LAT) * math.radians(1) * R_EARTH
        return 9 + 1.1 * np.sin(y / 190) + 0.5 * np.sin(x / 75 + y / 130)


def nagemeten(els):
    """Dezelfde huizen met echte dakvormen en bouwjaren, zoals een landelijke dienst ze levert (gebouwdata.py). Zo laat
    de proefrit zien wat echte gebouwgegevens doen, zonder internet."""
    from app3d import gebouwdata as gd
    from tests import nephuizen as nep

    rng, uit = np.random.default_rng(4), []
    vormen = ['zadel', 'schild', 'dakkapel', 'L', 'zadel', 'opbouw', 'lessenaar', 'dakkapel']
    for n, e in enumerate(e for e in els if 'building' in e.get('tags', {}) and 'geometry' in e):
        g = np.array([[q['lon'], q['lat']] for q in e['geometry']])[:-1]
        if len(g) != 4 or e['tags']['building'] in ('church', 'greenhouse', 'barn'):
            continue
        lon, lat = g.mean(0)
        p = (g - [lon, lat]) * [gd.M * math.cos(math.radians(lat)), gd.M]
        a, b = p[1] - p[0], p[2] - p[1]
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        if la < lb:
            a, la, lb = b, lb, la
        vorm = 'opbouw' if la * lb > 260 else vormen[n % 8] if la * lb > 45 else 'plat'
        goot = float(rng.uniform(2.9, 3.3)) * (1 if n % 3 else 2)
        nok = goot + lb / 2 * math.tan(math.radians(rng.uniform(38, 50)))
        nok = goot + {'opbouw': 3.1, 'lessenaar': 2.5}.get(vorm, nok - goot)
        if vorm == 'schild' and la - lb < 1:
            vorm = 'zadel'
        dak, _ = nep.huis(vorm, la, lb, goot, nok, hoek=math.atan2(a[1], a[0]))
        jaar = int(rng.choice([1890, 1932, 1965, 1988, 2012]))
        uit.append(nep.gebouw(dak, lon, lat, f'huis{n}', 'proefrit', jaar=jaar))
    return [g for g in uit if g]


def bouw(uit: Path):
    els, xy, ll = elementen()
    dem = Vlak()
    coords = []
    for s in np.arange(0, LENGTE + 1, 5):
        d = ll(xy(s, 0))
        coords.append([d['lon'], d['lat'], float(dem.sample(d['lat'], d['lon']))])
    rt = route_from_coords(coords, NAAM + ' · Europa')
    route = uit / 'route'
    route.mkdir(parents=True, exist_ok=True)
    (route / 'route.gpx').write_text(rt.to_gpx(), 'utf-8')
    luw = compute_shelter(rt, els)
    luw['surface'] = compute_surface(rt, els)
    (route / 'shelter.json').write_text(json.dumps(luw), 'utf-8')
    meta = dict(
        name=NAAM,
        length=float(rt.length),
        climb=int(np.maximum(0, np.diff(rt.ele)).sum()),
        region='Lage Landen',
        description='Winkelstraat, school, molen en koeien: alle nieuwe gebouwen op een rij',
        fictional=True,
    )
    (route / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False), 'utf-8')
    with patch.object(landcover, 'sample', return_value=None), patch.object(far, 'RADIUS', 4600.0):
        st = build_world(
            rt,
            uit / 'world',
            dem=dem,
            elements=els,
            side_samples=[],
            far_dem=dem,
            use_library=False,
            gebouwen=nagemeten(els),
        )
    wp = uit / 'world/world.json'
    w = json.loads(wp.read_text('utf-8'))
    w['europa']['demo'] = True
    w['stats']['mapillary'] = False
    w['stats']['europa']['demo'] = True
    wp.write_text(json.dumps(w, separators=(',', ':')), 'utf-8')
    return st


if __name__ == '__main__':
    doel = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / 'marktdorp'
    st = bouw(doel)
    kaart.build_map2d(doel / 'world')
    if shutil.which('node'):
        subprocess.run(['node', str(Path(__file__).parents[1] / 'tools/compress.mjs'), str(doel / 'world')], check=True)
    print(NAAM, st['buildings'], st['functies'], st['check'])
