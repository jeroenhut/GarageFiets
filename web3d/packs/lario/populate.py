"""Rebuild the V2 details on the supplied 36 Lario tiles. All distances in metres."""

import cv2, json, math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from .geometry import arrays
from app3d.catalogus import Catalog

root = Path('domaso/world')
w = json.loads((root / 'world.json').read_text())
r = w['route']
line = np.column_stack([r['x'], r['z']])
road = cKDTree(line)
rng = np.random.default_rng(413)
props = ['Balcone', 'Davanzale', 'Glicine', 'Portale', 'TendaVerde', 'TendaRossa', 'Platano', 'Oleandro']
catalog = Catalog(Path(__file__).parent)
alternatives = {a['placement'] for a in catalog.assets if a['id'] != a['placement']}
choice_rng = np.random.default_rng(5917)
observations = root / 'observations.json'
evidence = json.loads(observations.read_bytes()) if observations.exists() else []
generated = set(props) | {a['id'] for a in catalog.assets} | set(w['lario'].get('generated', []))
tiles = {}


def rt(x):
    return json.dumps(x, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


for t in w['tiles']:
    name = t['id']
    inst = json.loads((root / 'tiles' / (name + '.json')).read_text())
    for k in generated:
        inst['lario'].pop(k, None)
    if 'Cipresso' in inst['lario']:
        inst['lario']['CipressoLario'] = inst['lario'].pop('Cipresso')
    tiles[name] = inst

# Ground ambient occlusion field covering the edges of all 36 tiles.
# Two scales of blur preserve contact around walls and a broad shade under foliage.
size = (3584, 4608)


def pt(x, z):
    return round((x + 4000) * 1.024), round((z + 2500) * 1.024)


occ = np.zeros(size, np.uint8)
built = np.zeros_like(occ)
trees = np.zeros_like(occ)


def disk(x, z, r, v):
    cv2.circle(occ, pt(x, z), round(r * 1.024), v, -1)


def add(name, p, y, angle, scale=1, tile=None):
    if tile is None:
        tile = f'{math.floor(p[0] / 500)}_{math.floor(p[1] / 500)}'
    if tile not in tiles:
        return
    if name in alternatives:
        d = road.query(p)[1] * r['step']
        local = min(evidence, key=lambda s: abs(s['d'] - d), default=None)
        if not local or abs(local['d'] - d) > 35:
            local = {}
        name = catalog.pick(name, choice_rng, local.get('tags', {}), local.get('photo', {})) or name
    row = [round(float(a), 4) for a in [p[0], y, p[1], angle, scale]]
    tiles[tile]['lario'].setdefault(name, []).append(row)


# Block the drip line of pre-existing buildings and assign street furniture to real
# window quads, taking facade winding and the offset of the glass into account.
for name, inst in tiles.items():
    f = root / 'tiles' / (name + '.glb')
    if not f.exists():
        continue
    for kind, p, n, c, u, ix in arrays(f):
        if ix is not None and kind in ('b_roof_tile', 'b_roof_slate', 'b_concrete', 'b_door', 'b_glass'):
            p = p[ix.ravel()]
            n = n[ix.ravel()]
        if kind in ('b_roof_tile', 'b_roof_slate', 'b_concrete'):
            tri = p.reshape(-1, 3, 3)[:, :, ::2]
            for t in ((tri + [4000, 2500]) * 1.024).round().astype('int32'):
                if abs(cv2.contourArea(t)) > 3:
                    cv2.fillConvexPoly(built, t, 255)
        if kind not in ('b_door', 'b_glass'):
            continue
        q = p[: len(p) // 6 * 6].reshape(-1, 6, 3)
        mid = (q[:, 0] + q[:, 2]) * 0.5
        dist, ii = road.query(mid[:, ::2])
        for j in np.nonzero(dist < 28)[0]:
            i = ii[j]
            a, b, c0 = q[j, :3]
            h = c0[1] - b[1]
            width = np.linalg.norm(a - b)
            if not (0.81 < h < 2.6 and 0.71 < width < 2.77):
                continue
            center = mid[j, ::2].astype(float)
            normal = n[6 * j, ::2].astype(float)
            d = dist[j]
            roadY = r['y'][i]
            if normal @ (line[i] - center) < 0.18 * d:
                continue
            clear = d - w['road']['width'][i // 10] / 2
            if clear < 0.68:
                continue
            y = float(a[1])
            dy = y - roadY
            angle = math.atan2(*normal)
            if dy + h < 0.32 or dy > 10.9:
                continue
            coast = (i < 700 or i > 7970) and roadY < 16
            village = 4000 < i < 5300 or 1200 < i < 1580 or 8800 < i < 10000
            key = math.floor(float(center @ normal) * 2)
            dense = coast or village
            # One awning colour for each street front.
            canopy = 'TendaRossa' if key % 3 else 'TendaVerde'
            if kind == 'b_door':
                if dy >= -0.65 and dy < 2.25:
                    add('Portale', center, y, angle, 0.96, name)
                    if dense and clear > 1.52 and key % 3 == 2:
                        add(canopy, center, y + 2.99, angle, 0.967, name)
                continue
            if dense and clear > 1.54 and dy < 1.38 and dy + h > -0.35 and key % 5 != 0:
                add(canopy, center, max(y + h + 0.34, roadY + 2.84), angle, 0.94, name)
            if dy < 0.0:
                continue
            if (not dense and rng.random() < 0.54) or rng.random() < 0.17:
                continue
            a = rng.random()
            if dy > 2.91 and a < 0.29 and clear > 1.96 and d < 20 and width < 1.37:
                add('Balcone', center, y - 0.82, angle, 0.95, name)
            elif dy > 0.42 and d < 24 and width < 1.9:
                add(
                    'Glicine' if (d < 14 and a > 0.866) else 'Davanzale',
                    center,
                    y - 0.099,
                    angle,
                    min(1.09, width * 0.898),
                    name,
                )

# Do not grow an avenue through benches, signs, piers or existing planters.
props2 = np.array(
    [
        [x, z]
        for ins in tiles.values()
        for k, rows in ins['lario'].items()
        if k in ['Lanterna', 'Fioriera', 'Panchina', 'Terrazza', 'Gerani', 'Pergola', 'CipressoLario']
        for x, y, z, t, s in rows
    ]
)
seats = cKDTree(props2)
placed = []


def avenue(start, end, step, side, offset, scale, tree=True):
    for pos in range(start, end, step):
        for shift in (0, -2, 2, 4, -4):
            i = (pos + shift) // 2
            if w['lario']['omit'][i]:
                continue
            dr = line[i + 1] - line[i - 1]
            dr /= np.linalg.norm(dr)
            radial = side * np.array([dr[1], -dr[0]])
            x, z = p = line[i] + radial * (w['road']['width'][i // 10] * 0.5 + offset)
            if (
                seats.query(p)[0] < (1.67 if tree else 1.21)
                or road.query(p)[0] < w['road']['width'][i // 10] / 2 + offset - 0.25
            ):
                continue
            if placed and min(np.linalg.norm(p - q) for q in placed[-60:]) < (6 if tree else 1.5):
                continue
            xx, zz = pt(x, z)
            if built[zz - 1 : zz + 2, xx - 1 : xx + 2].max():
                continue
            y = r['y'][i] + (0.15 if w['road']['urban'][i // 10] else -0.082)
            add('Platano' if tree else 'Oleandro', p, y, rng.uniform(0, 6.28), scale * rng.uniform(0.91, 1.08))
            placed.append(p)
            break


avenue(184, 502, 13, 1, 1.03, 1.03)
avenue(539, 866, 19, 1, 1.04, 0.95)
avenue(202, 486, 38, -1, 1.16, 0.84)
avenue(794, 1077, 26, -1, 1.46, 0.86)
avenue(190, 942, 9, -1, 1.49, 0.97, False)
avenue(119, 497, 11, 1, 1.24, 0.82, False)
avenue(8124, 8424, 33, 1, 1.87, 0.796)
avenue(9510, 9850, 39, -1, 1.84, 0.85)
avenue(9512, 9850, 19, 1, 1.04, 0.96, False)
avenue(8050, 8320, 17, -1, 1.23, 0.99, False)
avenue(14178, 14488, 46, -1, 1.79, 1.02)
avenue(14317, 14444, 9, -1, 1.62, 0.94, False)
avenue(18278, 18554, 26, 1, 1.73, 0.86)
avenue(18856, 19142, 29, -1, 1.58, 0.85)

counts = {k: len(rows) for k, rows in w['lario']['global'].items()}
for name, inst in tiles.items():
    for k, rows in inst['lario'].items():
        counts[k] = counts.get(k, 0) + len(rows)
        if k in [
            'CipressoLario',
            'Platano',
            'Oleandro',
            'Gerani',
            'Terrazza',
            'CasaOcra',
            'CasaRosa',
            'Fioriera',
            'Pergola',
            'Lanterna',
            'Panchina',
        ]:
            for x, y, z, t, s in rows:
                rad = {
                    'Platano': 4.2,
                    'CipressoLario': 1.68,
                    'Terrazza': 1.92,
                    'CasaOcra': 4,
                    'CasaRosa': 4,
                    'Pergola': 1.92,
                    'Panchina': 0.91,
                }.get(k, 0.64)
                disk(x, z, rad * s, 156)
                if k in ['CipressoLario', 'Platano']:
                    cv2.circle(trees, pt(x, z), round(rad * s * 1.23), 206, -1)
    for k in ('tree', 'conifer', 'bush'):
        for x, y, z, s, t in inst.get(k, []):
            rad = 1.42 if k == 'bush' else (3.03 if k == 'tree' else 2.26)
            cv2.circle(trees, pt(x, z), max(1, round(rad * s)), 181, -1)
    for x, y, z, L, t, *_ in inst.get('wall', []):
        a, b = L * math.cos(t) * 0.5, L * math.sin(t) * 0.5
        cv2.line(occ, pt(x - a, z + b), pt(x + a, z - b), 220, 1)
    (root / 'tiles' / (name + '.json')).write_text(rt(inst))


def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s).astype('float32')


shade = (
    blur(built, 1.34) * 0.656
    + blur(built, 4.7) * 0.4
    + blur(trees, 1.56) * 0.58
    + blur(trees, 6) * 0.27
    + blur(occ, 0.745) * 0.65
)
ao = (255 - np.clip(shade, 0, 180)).astype('uint8')
cv2.imwrite(str(root / 'Ombra.png'), ao, [cv2.IMWRITE_PNG_COMPRESSION, 8])
w['lario'].update(counts=counts, edition=2, generated=sorted(set(props) | {a['id'] for a in catalog.assets}))
(root / 'world.json').write_text(rt(w))
print(counts, sum(counts.values()))
