"""Translate explicit map tags first. Regional defaults are resolved in the viewer."""

import json, re, math
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / 'web3d/packs/woodland'
TREES = json.loads((PACK / 'catalog.json').read_bytes())
KINDS = ('tree', 'conifer', *('eu_' + name for name in TREES if name != 'hazel'))
LABELS = {
    'oak': 'quercus oak eik eiche',
    'beech': 'fagus beech beuk buche',
    'birch': 'betula birch berk birke',
    'poplar': 'populus poplar populier pappel',
    'spruce': 'picea spruce fijnspar fichte',
    'pine': 'pinus pine den kiefer',
    'fir': 'abies fir zilverspar tanne',
    'plane': 'platanus plane plataan platane',
    'olive': 'olea olive olijf olivo',
    'apple': 'malus apple appel apfel',
    'cypress': 'cupressus cypress cipres cipresso',
    'hazel': 'corylus hazel hazelaar',
}


def resolve(tags, default_scale):
    """Boomsoort en grootte uit de tags van een boom. -> (model, schaal, of de hoogte echt bekend was)"""
    name = None
    for field in ('species', 'genus', 'species:en', 'genus:en', 'species:nl', 'species:de'):
        tokens = re.findall('[a-z]+', str(tags.get(field, '')).lower())
        name = next((k for k, v in LABELS.items() if any(word in v.split() for word in tokens)), None)
        if name:
            break
    kind = 'eu_' + name if name else 'conifer' if 'needle' in tags.get('leaf_type', '') else 'tree'
    val = re.fullmatch(r'\s*(\d+(?:[.,]\d+)?)\s*(m|ft)?\s*', str(tags.get('height', '')).lower())
    if val:
        height = float(val[1].replace(',', '.')) * (0.3048 if val[2] == 'ft' else 1)
        if 1 <= height <= 48:
            base = TREES[name]['height'] if name else (13 if kind == 'conifer' else 11)
            return kind, max(0.32, min(2.15, height / base)), True
    return kind, default_scale, False


class Spacing:
    """Reject duplicate vegetation from overlapping photos, including across tiles."""

    def __init__(self):
        self.cells = {}

    def accept(self, x, z, radius):
        """Mag hier nog een boom, of staat er al een te dichtbij? Onthoudt de plek als het mag. Vakken van 8 meter maken
        het zoeken snel."""
        a, b = math.floor(x / 8), math.floor(z / 8)
        for i in range(a - 1, a + 2):
            for j in range(b - 1, b + 2):
                for u, v, r in self.cells.get((i, j), ()):
                    if (u - x) ** 2 + (v - z) ** 2 < max(radius, r) ** 2:
                        return False
        self.cells.setdefault((a, b), []).append((x, z, radius))
        return True
