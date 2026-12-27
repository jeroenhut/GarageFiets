"""Aanvullingen op de kaart. bd_<id> is een model uit web3d/bouwdoos.
Met name bij borden heeft 'onbekend' de voorkeur boven een verzonnen verkeersregel.
"""

import json
import math
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import osm3d
from .europa import key

DIENST = {
    'drinking_water': 'dorpstap',
    'bicycle_repair_station': 'sleutel',
    'compressed_air': 'pomp',
    'parking_ticket_machine': 'parkermeter',
}
# Alleen een eenduidige herkenning. Behoud gewone bordjes met getal en het oorspronkelijke pad bij twijfel.
HERKEND = {
    'regulatory--stop': 'stop',
    'regulatory--yield': 'geef_voor',
    'regulatory--no-entry': 'inrit',
    'regulatory--bicycles-only': 'fiets',
    'warning--crossroads': 'kruising',
    'warning--curve-right': 'bocht',
    'warning--other-danger': 'letop',
    'information--dead-end': 'doodlopend',
    'information--parking': 'parkeren',
}


@lru_cache(maxsize=1)
def bordenlijst():
    return json.loads(Path(__file__).with_name('borden.json').read_text(encoding='utf-8'))


def borden(waarde, land=None):
    """De bordmodellen achter een traffic_sign-tag, bijvoorbeeld 'NL:C1, OB 52;G11'.

    land: landcode (NLD, DEU...) voor een code zonder voorvoegsel. Een puntkomma scheidt borden, een komma een onderbord. Een
    onbekende code levert niets op: liever geen bord dan een verkeerd bord."""
    lijst = bordenlijst()
    voor, uit = lijst['land'].get(land), []
    for groep in re.split(r';(?![^\[]*\])', re.sub(r'\s+', ' ', str(waarde))):
        groep = re.sub(r'\[[^\]]*\]', '', groep).strip()
        if groep.lower() in lijst['lookup']:
            uit.append(lijst['lookup'][groep.lower()])
            continue
        m = re.match(r'([A-Za-z]{2}):(.*)', groep)
        if m:
            voor, groep = m[1].upper(), m[2]
        delen = [d.replace(' ', '').upper() for d in groep.split(',')]
        for n in range(len(delen), 0, -1):
            soort = lijst['lookup'].get(f"{voor}:{','.join(delen[:n])}")
            if soort:
                uit.append(soort)
                break
    return uit


def bord(t, land=None):
    """Het bord van dit punt. land: een functie die de landcode geeft, alleen nodig als de tag geen voorvoegsel heeft."""
    code = str(t.get('traffic_sign', '')).strip()
    if not code and t.get('highway') in ('stop', 'give_way'):
        code = t['highway']
    if not code or code in ('none', 'no', 'yes'):
        return None
    gevonden = borden(code, land() if land and not re.match(r'[A-Za-z]{2}:', code) else None)
    return gevonden[0] if gevonden else None


def herken(waarde):
    k, _, nummer = str(waarde).rpartition('--')
    return HERKEND.get(k if nummer.startswith('g') and nummer[1:].isdigit() else str(waarde))


def voorziening(t):
    """Welk model past bij dit ding op straat (parkeermeter, wegkast, pomp, ...)? None als we er geen hebben."""
    if t.get('access') in ('private', 'no') or t.get('indoor') == 'yes':
        return
    if t.get('amenity') == 'vending_machine' and t.get('vending') == 'parking_tickets':
        return 'parkermeter'
    if t.get('man_made') == 'pumping_station' and 'building' not in t:
        return 'gemaal'
    if t.get('man_made') == 'street_cabinet':
        return 'stroom' if t.get('street_cabinet') == 'power' else 'wegkast'
    if (
        t.get('amenity') == 'bicycle_repair_station'
        and t.get('service:bicycle:tools') == 'no'
        and t.get('service:bicycle:pump') == 'yes'
    ):
        return 'pomp'
    return DIENST.get(t.get('amenity'))


# Ook de speler kent deze volgorde. Zonder code (0) blijft een materiaalkeuze per buurt mogelijk.
GRENZEN = (
    '',
    'schutting',
    'lamel',
    'rabat',
    'zweeds',
    'spijl',
    'weide',
    'latten',
    'draad',
    'metsel',
    'stapel',
    'korf',
    'pleister',
)


def grens(tags, oid):
    """Welk model schutting, hek of muur past bij deze tags? `oid` kiest vast tussen gelijke modellen."""
    if tags.get('barrier') == 'fence':
        soort = tags.get('fence_type')
        if soort in ('wood', 'wooden', 'privacy', 'solid'):
            return ('schutting', 'lamel', 'rabat', 'zweeds')[key('hout', oid) % 4]
        if soort in ('railing', 'metal', 'bars', 'metal_bars'):
            return 'spijl'
        if soort in ('split_rail', 'rail', 'rural'):
            return 'weide'
        if soort == 'picket':
            return 'latten'
        if soort in ('wire', 'chain_link', 'barbed_wire', 'electric'):
            return 'draad'
    if tags.get('barrier') == 'wall':
        return {
            'brick': 'metsel',
            'stone': 'stapel',
            'gabion': 'korf',
            'dry_stone': 'stapel',
            'concrete': 'pleister',
        }.get(tags.get('wall', tags.get('material')))


def armatuur(zone, weg, kom, straat, positie):
    """Welke lantaarnpaal staat hier? Hangt af van het soort weg, de bebouwde kom en de streek; één straat krijgt één
    model."""
    opties = ('dijklicht', 'havenlicht') if not kom else ('wijklicht', 'kegel', 'tuindorp')
    if weg in ('primary', 'secondary', 'trunk'):
        opties = ('dubbellamp', 'wijklicht')
    elif weg in ('footway', 'pedestrian', 'cycleway', 'path'):
        opties = ('parklicht', 'kegel', 'gracht')
    elif kom and zone in ('frans', 'mediterraan', 'atlantisch', 'iberisch'):
        opties = ('parklicht', 'gracht', 'wijklicht')
    return opties[key('licht', zone, straat or positie // 500) % len(opties)]


def boom(t):
    """Snoeivormen en soorten waarvoor het bospakket geen model heeft."""
    naam = " ".join(
        str(t.get(k, "")).lower()
        for k in ("genus", "species", "species:nl", "species:en", "taxon", "denotation", "pruning")
    )
    woorden = set(naam.split())
    knot = (
        bool(woorden & {"pollard", "pollarded", "knotboom", "knotwilg", "knotpopulier"}) or t.get("pollarded") == "yes"
    )
    if knot and woorden & {"populus", "poplar", "populier", "knotpopulier"}:
        return "knotpopulier"
    if knot and woorden & {"wilg", "willow", "salix", "knotwilg"}:
        return "knotwilg"
    if 'leilinde' in woorden or ("tilia" in woorden and woorden & {"pleached", "espalier"}):
        return "leilinde"
    for soort, woordenlijst in (
        ('treurwilg', ('treurwilg', 'salix babylonica', 'salix sepulcralis', 'weeping willow')),
        ('kastanje', ('aesculus', 'castanea', 'kastanje', 'paardenkastanje')),
        ('els', ('els', 'alnus', 'alder')),
        ('walnoot', ('juglans', 'walnoot', 'walnut')),
        ('sierkers', ('prunus serrulata', 'sierkers')),
        ('peer', ('pyrus', 'perenboom', 'peer')),
        ('pruim', ('prunus domestica', 'pruim', 'pruimenboom')),
    ):
        if any(' ' + k + ' ' in ' ' + naam + ' ' for k in woordenlijst):
            return soort


def _langs(P, stap, begin):
    """Punten om de zoveel meter langs een lijn, met de richting."""
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    for s in np.arange(begin, d[-1], stap):
        i = min(len(P) - 2, max(0, int(np.searchsorted(d, s, 'right')) - 1))
        r = (P[i + 1] - P[i]) / max(1e-6, d[i + 1] - d[i])
        yield s, i, P[i] + r * (s - d[i]), r


KOMSTRAAT = ('residential', 'living_street', 'unclassified', 'tertiary', 'secondary', 'primary')


def lantaarnplekken(wegen, route, breed, verlicht, kom, huizen, gemeten, naam):
    """Lantaarns waar de kaart er geen heeft: langs een weg met lit=yes en in de bebouwde kom, tenzij er lit=no staat.

    -> [(x, z, wegsoort, straat)]. Rond gemeten lantaarns blijft het zoals de kaart zegt."""
    from scipy.spatial import cKDTree

    boom = cKDTree(route)
    staat = [tuple(p) for p in gemeten]
    vast = cKDTree(staat) if staat else None
    dorp = cKDTree(huizen) if len(huizen) else None
    uit, raster = [], {}

    def zet(p, soort, straat, tussen):
        if vast is not None and vast.query(p)[0] < 45:
            return
        c = (int(p[0] // 20), int(p[1] // 20))
        if any(
            math.hypot(a - p[0], b - p[1]) < tussen
            for u in (-1, 0, 1)
            for v in (-1, 0, 1)
            for a, b in raster.get((c[0] + u, c[1] + v), ())
        ):
            return
        raster.setdefault(c, []).append(tuple(p))
        uit.append((float(p[0]), float(p[1]), soort, straat))

    for s, i, p, r in _langs(route, 36.0, 9.0):
        if verlicht[i] == 'yes' or kom[i] and verlicht[i] != 'no':
            kant = 1 if key('lichtkant', naam[i]) % 2 else -1
            zet(p + np.array([-r[1], r[0]]) * kant * (breed[i] / 2 + 1.25), None, naam[i], 19)
    for P, t in wegen:
        soort = t.get('highway', '')
        if t.get('lit') == 'no' or t.get('tunnel') not in (None, 'no') or len(P) < 2:
            continue
        zeker = t.get('lit') == 'yes' and soort not in ('steps', 'service', 'track')
        if not zeker and soort not in KOMSTRAAT:
            continue
        P = np.asarray(P, float)
        if boom.query(P)[0].min() > 130:
            continue
        half = osm3d.road_style(t)[0] / 2
        kant = 1 if key('lichtkant', t.get('name', '') or round(P[0][0])) % 2 else -1
        for _, _, p, r in _langs(P, 38.0, 14.0):
            d, i = boom.query(p)
            if d > 58 or d < breed[i] / 2 + 5:
                continue
            if not zeker and (dorp is None or len(dorp.query_ball_point(p, 60)) < 5):
                continue
            zet(p + np.array([-r[1], r[0]]) * kant * (half + 0.95), soort, t.get('name', ''), 19)
    return uit
