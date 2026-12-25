"""Schattingen per streek voor wat de kaart niet weet: bouwjaar, dakvorm, muur en kleur (docs/STREKEN.md).

Alleen een laatste terugval. Een bekend jaar, een jaar van de buren, een gemeten dak, een tag of een foto gaat voor."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

WONING = ('vrij', 'rij', 'flat')


@lru_cache(maxsize=1)
def data():
    return json.loads(Path(__file__).with_name('streken.json').read_text(encoding='utf-8'))


def periode(jaar):
    return next((i for i, (_, b) in enumerate(data()['perioden']) if jaar <= b), len(data()['perioden']) - 1)


def _trek(gewicht, rng):
    w = np.asarray(gewicht, float)
    return int(rng.choice(len(w), p=w / w.sum()))


def jaar(zone, n100, kern, rng):
    """Bouwjaar van een woning zonder jaartal, of None als de streek onbekend is.

    Dichte bebouwing is niet vanzelf oud: 'kern' zegt of er een kerk vlakbij staat. Een dorp zonder kerk in de buurt ligt
    tussen een oude kern en een woonwijk in."""
    s = data()['streken'].get(zone)
    if not s:
        return None
    t = {k: np.asarray(v, float) for k, v in s['jaar'].items()}
    if n100 < 12:
        w = t['B']
    elif kern:
        w = t['D'] if n100 < 90 else (t['D'] + t['S']) / 2
    elif n100 < 45:
        w = (t['D'] + t['W']) / 2
    else:
        w = t['W'] if n100 < 90 else (t['W'] + t['S']) / 2
    i = _trek(w, rng)
    van, tot = data()['perioden'][i]
    if i == 0:  # 'voor 1919' is meestal negentiende eeuw of iets later
        van, tot = ((1860, 1918), (1780, 1859), (1620, 1779))[_trek((72, 22, 6), rng)]
    return int(rng.integers(van, tot + 1))


def dak(zone, soort, jaar_, rng, opties=None):
    """Dakvorm voor een woning; met opties alleen daaruit. None als er niets past."""
    s = data()['streken'].get(zone)
    if not s or soort not in WONING:
        return None
    w = s['dak']['flat' if soort == 'flat' else 'vrij_rij'][periode(jaar_)]
    w = {k: v for k, v in w.items() if opties is None or k in opties}
    return list(w)[_trek(list(w.values()), rng)] if w else None


def muur(zone, jaar_, straat, pand):
    """-> (materiaal, kleur). Een straatje gebruikt een paar combinaties, dus buren passen bij elkaar.

    straat en pand zijn sleutels (getallen); hetzelfde pand krijgt altijd dezelfde muur."""
    s = data()['streken'].get(zone)
    if not s:
        return None
    paren = s['muur'][periode(jaar_)]
    w = np.array([p[2] for p in paren], float)
    r = np.random.default_rng(straat)
    keus = [paren[i] for i in r.choice(len(paren), size=min(4, len(paren)), replace=False, p=w / w.sum())]
    m, k, _ = keus[_trek((40, 28, 20, 12)[: len(keus)], np.random.default_rng(pand))]
    return m, k
