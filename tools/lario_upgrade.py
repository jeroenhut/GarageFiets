"""One-time migration on a v1 source copy. Run python -m tools.lario_upgrade."""

import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from app3d.profiel import repair_lario, distances, report
from app3d.glb import write_glb, flat_normals
from web3d.packs.lario.geometry import arrays


def save(path, obj):
    tmp = path.with_suffix('.new')
    tmp.write_text(json.dumps(obj, separators=(',', ':'), allow_nan=False), 'utf-8')
    tmp.replace(path)


def migrate(folder):
    base = folder / 'world'
    w = json.loads((base / 'world.json').read_bytes())
    if w.get('profileV2'):
        return
    r = w['route']
    d = distances(w)
    y = np.array(r['y'])
    xz = np.column_stack([r['x'], r['z']])
    is_lake = 'lario' in w
    h = repair_lario(w) if is_lake else y
    if is_lake:
        diff = h - y
        visible = np.flatnonzero(~np.array(w['lario']['omit'][: len(h) - 1], bool))
        tree = cKDTree(xz[visible])

        def offset(pts):
            dist, ii = tree.query(pts, k=3)
            weight = 1 / (0.045 + dist**2)
            v = (diff[visible[ii]] * weight).sum(1) / weight.sum(1)
            t = np.clip((dist[:, 0] - 3.6) / 8.5, 0, 1)
            return v * (1 - t * t * (3 - 2 * t))

        for p in (base / 'tiles').glob('*.json'):
            j = json.loads(p.read_bytes())
            for key, rows in j.items():
                if key == 'lario' or not rows:
                    continue
                dx = offset(np.array([[a[0], a[2]] for a in rows]))
                for row, v in zip(rows, dx):
                    row[1] = round(float(row[1] + v), 4)
            save(p, j)
        save(Path('domaso/rijlijn.json'), np.column_stack([d.round(3), xz[:, 0], h, xz[:, 1]]).tolist())
    for path in list((base / 'tiles').glob('*.glb')) + ([base / 'Strada.glb'] if is_lake else []):
        meshes = []
        for name, p, n, c, u, ix in arrays(path):
            idx = ix.ravel().astype('int64') if ix is not None else None
            if is_lake and name in ('terrain', 'roads', 'Asfalto', 'Segnaletica'):
                p = p.copy()
                if name == 'Asfalto' and len(p) == len(visible) * 6:
                    # Each strip segment is two triangles. Match the endpoints using height and position.
                    ids = np.repeat(visible, 6)
                    a = p[:, 1] - 0.04 - y[ids]
                    b = p[:, 1] - 0.04 - y[ids + 1]
                    score = lambda k, e: np.square(p[:, ::2] - xz[k]).sum(1) + 300 * e**2
                    p[:, 1] = h[ids + (score(ids + 1, b) < score(ids, a)).astype(int)] + 0.04
                else:
                    p[:, 1] += offset(p[:, ::2])
                if name in ('Asfalto', 'Segnaletica') and ix is None:
                    n = flat_normals(p)
            if name in ('terrain', 'roads'):
                tri = (idx.copy() if ix is not None else np.arange(len(p))).reshape(-1, 3)
                a, b, e = p[tri].transpose(1, 0, 2)
                flip = np.cross(b - a, e - a)[:, 1] < 0
                tri[flip] = tri[flip][:, [0, 2, 1]]
                idx = tri.ravel()
            if idx is None and len(p) > 90:
                key = np.ascontiguousarray(np.column_stack([p, n, c] + ([u] if u is not None else [])), dtype='f4')
                _, keep, ind = np.unique(
                    key.view('V' + str(key.strides[0])).ravel(), return_index=True, return_inverse=True
                )
                if len(keep) < len(p) * 0.93:
                    p, n, c, idx = p[keep], n[keep], c[keep], ind.ravel()
                    if u is not None:
                        u = u[keep]
            meshes.append(dict(name=name, pos=p, nrm=n, col=c[:, :3], uv=u, idx=idx))
        write_glb(path, meshes)
    r['y'] = h.tolist()
    w['profileV2'] = report(d, h)
    w['version'] = 6
    if 'europa' in w:
        w['europa']['revision'] += 'v2'
    save(base / 'world.json', w)
    meta = folder / 'route/meta.json'
    j = json.loads(meta.read_bytes())
    j['climb'] = w['profileV2']['climb']
    save(meta, j)
    print(folder, w['profileV2'])


if __name__ == '__main__':
    for s in ['domaso', 'europa/veldzoom', 'europa/bergweide', 'europa/sierra']:
        migrate(Path(s))
