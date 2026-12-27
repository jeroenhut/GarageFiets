"""Asset choices for both rendering backends. Reload the JSON on every world build."""

import json, re
from pathlib import Path
import numpy as np

PACK = Path(__file__).resolve().parents[1] / 'web3d/packs/europa'


class Catalog:
    """De modellen uit `catalog.json` van een pakket, en hoe vaak elk model gekozen is."""

    def __init__(self, pack=PACK):
        raw = json.loads((pack / 'catalog.json').read_bytes())
        if raw['version'] != 2:
            raise ValueError('catalog.json moet versie 2 zijn')
        self.radius = max(20.0, float(raw['avoidRepeatM']))
        self.houses = raw['houses']
        self.assets = raw['assets']
        for row in self.assets:
            ident = row['id']
            if not re.fullmatch('[A-Za-z0-9_-]+', ident) or not (pack / 'models' / (ident + '.glb')).is_file():
                raise ValueError(f'Controleer bestandsnaam {ident} in catalog.json')
        self.hits = {}

    def pick(self, placement, rng, tags, obs, avoid=()):
        """Kiest een model voor deze plek. Past het bij de kaart, dan telt het vier keer zo zwaar; wat vlakbij al staat
        (`avoid`) maakt bijna geen kans. None als niets past."""
        pool = self.houses if placement == 'footprint' else self.assets
        choices = []
        scores = []
        for a in pool:
            if a['placement'] != placement:
                continue
            rule = a.get('osm_match', {})
            match = any(tags.get(k) in wanted for k, wanted in rule.items())
            if placement == 'node' and not match:
                continue
            photo = sum(float(obs.get(k, 0)) >= v for k, v in a.get('mapillary_match', {}).items())
            scale = (4 if match else 1) * (1 + photo * obs.get('coverage', 0) * 2)
            weight = float(a['weight']) * scale * (0.065 if a['id'] in avoid else 1)
            if weight > 0:
                choices.append(a['id'])
                scores.append(weight)
        if not choices:
            return None
        ident = str(rng.choice(choices, p=np.array(scores) / sum(scores)))
        self.hits[ident] = self.hits.get(ident, 0) + 1
        return ident


def edition(st, variant, t):
    """Past een huisstijl aan op de gekozen uitvoering (galerij, atelier, ...). `basis` verandert niets."""
    st['edition'] = variant
    if variant != 'basis':
        st['model'] += '_' + variant
    if variant == 'galerij':
        st.update(balcony=False, panes=0, win_w=min(st['win_w'], 1.32), door_side=1)
        if not st['plain'] and not st['shop']:
            st['accent'] = 'galerij'
    if variant == 'atelier':
        st.update(
            win_w=min(1.84, st['spacing'] * 0.71), win_h=1.86, shutters=False, wood_top=False, panes=1, balcony=False
        )
        if not t.get('roof:angle'):
            st['pitch'] = max(17, st['pitch'] - 8)
        if not t.get('roof:shape'):
            st['hip'] = False
        if not st['plain'] and not st['shop']:
            st['accent'] = 'atelier'
    return st
