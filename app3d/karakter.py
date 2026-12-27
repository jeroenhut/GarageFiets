"""Wat een gebied eigen maakt (15.14): muren, daken, luiken en vakwerk. De gegevens staan in web3d/karakter.json; planten,
dieren, wegdek, sneeuw en boomgrens uit datzelfde bestand gebruikt de speler (web3d/karakter.js).

Geldt voor elke route die door zo'n gebied loopt, niet alleen voor de trainingsgebieden zelf. Een tag op de kaart en een
dakkleur uit de luchtfoto gaan altijd voor."""

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import europa

BESTAND = Path(__file__).resolve().parents[1] / 'web3d' / 'karakter.json'
WOON = ('vrij', 'rij', 'flat', 'boerderij', 'winkel', 'horeca', 'hotel')
HOUT = ('lariks', 'eiken', 'delen', 'rabat', 'shingle')
VERF = ('kalkwit', 'pleister', 'crepi')
BAKSTEEN = ('klinker', 'handvorm', 'geel', 'turf')
MUURTAGS = ('building:material', 'building:facade:material', 'facade:material', 'building:colour', 'building:color')
MUURTAGS += ('colour', 'color')


@lru_cache(maxsize=1)
def data():
    return json.loads(BESTAND.read_text(encoding='utf-8'))


def bij(lat: float, lon: float) -> dict | None:
    """Het gebied waar deze plek in ligt; liggen er twee, dan dat waarvan het midden naar verhouding het dichtst bij is."""
    beste = None
    for g in data()['gebieden']:
        for a, b, km in ((g['lat'], g['lon'], g['km']), *g.get('ook', ())):  # ook: elders met hetzelfde karakter
            d = math.hypot((a - lat) * 111.3, (b - lon) * 111.3 * math.cos(math.radians(lat))) / km
            if d < 1 and (beste is None or d < beste[0]):
                beste = (d, g)
    return beste and beste[1]


def _trek(lijst, rng):
    w = np.array([q[-1] for q in lijst], float)
    return lijst[int(rng.choice(len(w), p=w / w.sum()))]


def vakwerk(g, t: dict, jaar: int, wat: str, oid) -> dict:
    """Oude huizen in een streek met vakwerk krijgen dat ook, tenzij de kaart iets anders zegt."""
    kans = ((g or {}).get('bouw') or {}).get('vakwerk', 0)
    if not kans or jaar > 1905 or wat not in ('woning', 'boerderij') or europa.tag(t, *MUURTAGS):
        return t
    if np.random.default_rng(europa.key('vakwerk', oid)).random() > kans * 1.6:
        return t
    return {**t, 'building:architecture': 'half-timbered'}


def stijl(g, st: dict, t: dict, plan, straat, oid, foto=None) -> dict:
    """Muur, dak en luiken van dit gebied over de stijl van de streek heen. straat: sleutel van het straatje, zodat buren bij
    elkaar passen. Nieuwbouw lijkt overal op elkaar en houdt vaker zijn gewone stijl."""
    b = (g or {}).get('bouw')
    # waar niemand met baksteen bouwt, staat ook geen bakstenen flat, garage of school
    vreemd = b and st['wall'][3:] in BAKSTEEN and not any(m[0] in BAKSTEEN for m in b['muur'])
    if not b or not (vreemd or plan.ontwerp.gebruik in WOON):
        return st
    rng = np.random.default_rng(europa.key('karakter', oid))
    kans = b['kans'] * (1.0 if plan.jaar < 1950 else 0.75 if plan.jaar < 1985 else 0.55)
    if rng.random() > kans and not vreemd:
        return st
    lin = lambda h: europa.rgb(h) ** 2.2
    if not europa.tag(t, *MUURTAGS) and st['accent'] != 'vakwerk':
        blok = np.random.default_rng(europa.key('karakter', *straat))
        keus = [_trek(b['muur'], blok) for _ in range(2)]
        soort, kleur, _ = keus[int(rng.random() < 0.35)]
        st['wall'] = 'eu_' + soort
        k = lin(kleur)
        if soort in VERF:
            st['tint'] = k * 1.12 * rng.uniform(0.95, 1.03)
        else:  # steen en hout hebben al een eigen kleur: alleen de zweem en een beetje de helderheid
            licht = float(np.clip((k.mean() / 0.42) ** 0.35, 0.72, 1.3))
            st['tint'] = licht * (k / k.mean()) ** (0.2 if soort in HOUT else 0.5)
    if not t.get('roof:material') and plan.dak != 'plat':
        soort, kleur, _ = _trek(
            b['dak'], np.random.default_rng(europa.key('karakterdak', *straat, int(rng.random() < 0.3)))
        )
        st['roof'] = 'eu_' + soort
        if not europa.tag(t, 'roof:colour', 'roof:color'):
            k = np.sqrt(lin(kleur)) * rng.uniform(0.93, 1.07)
            st['roofcol'] = k if foto is None else 0.45 * k + 0.55 * np.asarray(foto)
    if b['luik'] and st['accent'] not in ('vakwerk', 'glasband', 'kader', 'paneel') and plan.jaar < 1995:
        st['shutters'] = bool(rng.random() < b['luikkans'])
        st['shutter_col'] = lin(b['luik'][int(np.random.default_rng(europa.key('luik', oid)).integers(len(b['luik'])))])
    return st
