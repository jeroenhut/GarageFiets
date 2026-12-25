"""Zet een streekgegevensbestand (JSON van ChatGPT, dec 2026) om naar wat de app inleest.

python -m tools.streekdata pad/naar/GarageFiets-streekgegevens.json

Maakt app3d/streken.json (bouwjaren, daken, muren), app3d/borden.json en web3d/streken.js (begroeiing).
Bronnen en de keuzes erachter: docs/STREKEN.md."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAAND = {'lente': (3, 4, 5), 'zomer': (6, 7, 8), 'herfst': (9, 10, 11), 'winter': (12, 1, 2)}


def main(bron):
    d = json.loads(Path(bron).read_text(encoding='utf-8'))
    strek = d['streken']
    zonder_nul = lambda x: {k: v for k, v in x.items() if v}
    bouw = dict(
        perioden=list(d['meta']['perioden_inclusief'].values()),
        streken={
            z: dict(
                jaar={w: list(p.values()) for w, p in s['bouwperiode_pct'].items()},
                dak={g: [zonder_nul(p) for p in t.values()] for g, t in s['daken_pct'].items()},
                muur=[
                    [[m, k.lstrip('#'), v] for m, q in p.items() for k, v in q.items()] for p in s['muren_pct'].values()
                ],
            )
            for z, s in strek.items()
        },
    )
    b = d['borden']
    borden = dict(land=b['land_naar_prefix'], lookup=b['lookup'])
    schrijf = lambda pad, x: (ROOT / pad).write_text(
        json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8'
    )
    schrijf('app3d/streken.json', bouw)
    schrijf('app3d/borden.json', borden)
    js = {}
    for z, s in strek.items():
        js[s['naam']] = dict(
            gras={k: v.lstrip('#') for k, v in s['gras_srgb'].items()},
            **{
                laag: [
                    [p['naam'], p['aandeel_pct'], p.get('modern') or p['silhouet'], p['habitat'], *p['hoogte_m']]
                    + [p['blad_srgb'].lstrip('#'), p['bloei_srgb'].lstrip('#'), p['bloeimaanden']]
                    for p in s['begroeiing']
                    if p['laag'] == laag
                ]
                for laag in ('berm', 'struik', 'boom')
            },
        )
    kop = (
        '// Begroeiing per streek. Gemaakt door tools/streekdata.py; niet met de hand wijzigen. Bronnen: docs/STREKEN.md.\n'
        '// Sleutel: de naam in world.json (europa.styles). Per plant: naam, aandeel %, vorm, groeiplaats, hoogte van en tot (m),\n'
        '// blad, bloei, bloeimaanden.\n'
    )
    regels = [f'  {json.dumps(n, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)},' for n, v in js.items()]
    (ROOT / 'web3d/streken.js').write_text(
        kop + 'export const STREKEN = {\n' + '\n'.join(regels) + '\n};\n', encoding='utf-8'
    )


if __name__ == '__main__':
    main(sys.argv[1])
