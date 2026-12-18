"""One-off V1 to V2 migration of near-road window sets. Only run on unmodified V1 data."""

from .geometry import arrays, write_glb
from pathlib import Path
from scipy.spatial import cKDTree
import json, numpy as np

root = Path('domaso/world')
w = json.loads((root / 'world.json').read_text())
if w['lario'].get('soglie'):
    raise SystemExit('Soglie already applied')
r = w['route']
line = np.column_stack([r['x'], r['z']])
road = cKDTree(line)
stats = {'raised': 0, 'hidden': 0, 'entrances': 0}
for f in sorted((root / 'tiles').glob('*.glb')):
    ms = []
    sets = {}
    extras = {}
    for name, p, n, c, u, ix in arrays(f):
        p = p.copy()
        mesh = dict(name=name, pos=p, nrm=n, col=c[:, :3], uv=u, idx=None if ix is None else ix.ravel())
        ms.append(mesh)
        if name in ['b_glass', 'b_shutter', 'b_trim', 'b_stone', 'b_door']:
            q = p[: len(p) // 6 * 6].reshape(-1, 6, 3)
            centers = (q[:, 0] + q[:, 2]) * 0.5
            sets[name] = dict(q=q, centers=centers, idx=cKDTree(centers), mesh=mesh, drop=set(), done=set())
    dirty = False
    for name in ['b_glass', 'b_door']:
        if name not in sets:
            continue
        row = sets[name]
        q = row['q']
        cen = row['centers']
        dist, ii = road.query(cen[:, ::2])
        for j in np.nonzero(dist < 15)[0]:
            i = ii[j]
            a, b, c = q[j, :3]
            h = float(c[1] - b[1])
            bottom = float(a[1])
            width = np.linalg.norm(a - b)
            if not (0.82 < h < 2.6 and 0.69 < width < 2.77):
                continue
            center = cen[j]
            normal = row['mesh']['nrm'][j * 6, ::2]
            side = (b - a)[::2] / width
            if normal @ (line[i] - center[::2]) < 0.17 * dist[j]:
                continue
            street = r['y'][i] + (0.16 if w['road']['urban'][i // 10] else 0.02)
            floor = bottom - street
            door = name == 'b_door' or width > 1.92
            target = 0.012 if door else 0.58
            if floor >= target - 0.035 or floor + h < -0.29:
                continue
            if dist[j] > 10.5 and floor < -0.9:
                continue
            # Keep headers below the next balcony, move the whole frame and its shutter pair.
            lift = target - floor
            topmove = min(lift, 0.37 if not door else 0.49)
            hide = h + topmove - lift < (0.793 if not door else 1.53)
            if hide:
                stats['hidden'] += 1
            elif door:
                stats['entrances'] += 1
            else:
                stats['raised'] += 1
            dirty = True

            def change(rec, k):
                rec['done'].add(k)
                if hide:
                    rec['drop'].add(k)
                    return
                coord = rec['q'][k, :, 1]
                coord += lift + (topmove - lift) * np.clip((coord - bottom) / h, 0, 1)

            for detail in ['b_trim'] if door else ['b_trim', 'b_stone', 'b_shutter']:
                if detail not in sets:
                    continue
                rec = sets[detail]
                for k in rec['idx'].query_ball_point(center, width + 1.29):
                    if k in rec['done']:
                        continue
                    pt = rec['centers'][k]
                    diff = pt[::2] - center[::2]
                    if abs(normal @ diff) > 0.19 or abs(pt[1] - center[1]) > h * 0.5 + 0.193:
                        continue
                    half = width * (1.025 if detail == 'b_shutter' else 0.5)
                    if abs(side @ diff) > half + 0.17:
                        continue
                    if detail == 'b_stone' and (
                        np.ptp(rec['q'][k, :, 1]) > 0.10 or abs(pt[1] - (bottom - 0.12)) > 0.049
                    ):
                        continue
                    change(rec, k)
            change(row, j)
    if dirty:
        for record in sets.values():
            if not record['drop']:
                continue
            m = record['mesh']
            keep = np.ones(len(m['pos']), bool)
            for k in record['drop']:
                keep[k * 6 : k * 6 + 6] = False
            for field in ('pos', 'col', 'nrm', 'uv'):
                if m[field] is not None:
                    m[field] = m[field][keep]
        write_glb(f, ms)
w['lario']['soglie'] = stats
(root / 'world.json').write_text(json.dumps(w, separators=(',', ':'), ensure_ascii=False))
print(stats)
