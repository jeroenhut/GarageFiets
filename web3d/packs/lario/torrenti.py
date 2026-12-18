"""One-off recovery of the heights of inland stream beds in the Lario 1 terrain."""

import cv2, json, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from .geometry import arrays, write_glb

D = Path('domaso/world')
w = json.loads((D / 'world.json').read_text())
if w['lario'].get('streams'):
    raise SystemExit('Stream beds already adjusted')
o = np.array([w['grid']['x0'], w['grid']['z0']])
cell = w['grid']['cell']
road = np.column_stack([w['route']['x'], w['route']['z']])


def grid(p):
    rc = (p[:, ::2] - o) / cell
    ids = np.where(np.max(np.abs(rc - np.rint(rc)), axis=1) < 0.0002)[0]
    x, z = np.rint(rc[ids]).astype('int32').T
    return ids, x, z


def tiles():
    for path in sorted((D / 'tiles').glob('*.glb')):
        for name, p, n, c, u, ix in arrays(path):
            if name == 'terrain':
                yield path, p, n, c
                break


H = np.full((750, 950), np.nan)
for path, p, n, c in tiles():
    ids, x, z = grid(p)
    H[z, x] = p[ids, 1]
low = np.abs(H - (195 - w['origin']['ele'])) < 0.002
_, comp, stats, _ = cv2.connectedComponentsWithStats(low.astype('uint8'))
lake = 1 + np.argmax(stats[1:, -1])
edge = low & (comp != lake)
land = np.isfinite(H) & (~low)
candidate = np.argwhere(edge)
ground = np.argwhere(land)
# Interpolate over disconnected ribbons with an inverse-distance weighted local plane.
v, i = cKDTree(ground).query(candidate, k=28)
near = ground[i]
p = np.concatenate((near - candidate[:, None, :], np.ones((*v.shape, 1))), axis=2)
y = H[near[:, :, 0], near[:, :, 1]]
q = 1 / (v**2 + 0.15)
m = np.einsum('ijk,ijl,ij->ikl', p, p, q)
b = np.einsum('ijk,ij,ij->ik', p, y, q)
planes = np.linalg.solve(m + np.eye(3) * 0.0001, b[..., None])[..., 0]
ht = np.clip(planes[:, 2], np.min(y, axis=1) - 0.2, np.max(y, axis=1) + 0.2) - 0.45
dist, ind = cKDTree(road).query(o + candidate[:, ::-1] * cell, k=10)
clear = dist - np.array(w['road']['width'])[ind // 10] / 2
rr = np.array(w['route']['y'])
cap = np.min(np.where(clear < 5.4, rr[ind] - 0.49, np.inf), axis=1)
ht = np.minimum(ht, cap)
ok = ht > -6
z, x = candidate[ok].T
H[z, x] = ht[ok]
patch = np.zeros_like(H, np.uint8)
patch[z, x] = 1
neighbors = cv2.dilate(patch, np.ones((3, 3), np.uint8))
normal = np.zeros((*H.shape, 3))
for dz, dx, k in [(0, 1, 0), (1, 0, 2)]:
    up, dn = np.roll(H, (-dz, -dx), (0, 1)), np.roll(H, (dz, dx), (0, 1))
    normal[:, :, k] = (np.where(np.isfinite(dn), dn, H) - np.where(np.isfinite(up), up, H)) / (2 * cell)
normal[:, :, 1] = 1
normal /= np.linalg.norm(normal, axis=2, keepdims=True)
for path, p, n, c in tiles():
    ids, x, z = grid(p)
    fix = patch[z, x] > 0
    ring = neighbors[z, x] > 0
    if not np.any(ring):
        continue
    pack = []
    for name, p0, n0, c0, u0, ix0 in arrays(path):
        c0 = c0[:, :3].copy()
        if name == 'terrain':
            p0 = p0.copy()
            n0 = n0.copy()
            p0[ids[fix], 1] = H[z[fix], x[fix]]
            n0[ids[ring]] = normal[z[ring], x[ring]]
            c0[ids[fix]] = [0.305, 0.387, 0.301]
        assert np.isfinite(p0).all() and np.isfinite(n0).all()
        pack.append(dict(name=name, pos=p0, nrm=n0, col=c0, uv=u0, idx=None if ix0 is None else ix0.ravel()))
    write_glb(path, pack)
w['lario']['streams'] = int(ok.sum())
(D / 'world.json').write_text(json.dumps(w, separators=(',', ':'), ensure_ascii=False))
print('Repaired', w['lario']['streams'], 'inland grid points, lake untouched', np.sum(comp == lake))
