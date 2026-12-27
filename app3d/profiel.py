"""One authoritative 3-D road profile shared by the road, trainer, physics and HUD."""

import json
import numpy as np
from scipy.sparse import diags, coo_matrix, eye
from scipy.sparse.linalg import factorized
from scipy.spatial import cKDTree


def distances(w):
    r = w['route']
    d = np.arange(len(r['y']), dtype=float) * r['step']
    d[-1] = w['length']
    return d


def crossings(xz, omit):
    """Project each return sample onto the actual visible carriageway, including bends."""
    drawn = np.flatnonzero(~np.asarray(omit[: len(xz) - 1], bool))
    rows = np.flatnonzero(omit[: len(xz) - 1])
    if not len(rows) or not len(drawn):
        return None
    v = xz[drawn + 1] - xz[drawn]
    tree = cKDTree(xz[drawn] + 0.5 * v)
    choices = tree.query(xz[rows], k=min(5, len(v)))[1].reshape(len(rows), -1)
    starts = drawn[choices]
    q = xz[rows, None, :] - xz[starts]
    b = v[choices]
    t = np.clip((q * b).sum(2) / np.maximum(0.00001, (b * b).sum(2)), 0, 1)
    gap = np.linalg.norm(q - t[:, :, None] * b, axis=2)
    j = gap.argmin(1)
    m = np.arange(len(j))
    ok = gap[m, j] < 2.5
    i = starts[m, j][ok]
    t = t[m, j][ok]
    rows = rows[ok]
    mat = coo_matrix(
        (
            np.column_stack([np.ones(len(i)), t - 1, -t]).ravel(),
            (np.repeat(np.arange(len(i)), 3), np.column_stack([rows, i, i + 1]).ravel()),
        ),
        shape=(len(i), len(xz)),
    )
    return mat.tocsr()


def repair_lario(w):
    """Curvature regularisation + shared road constraints + slope-limited least squares.
    The grade constraint is specific to the authored Domaso ride, never applied globally.
    """
    r = w['route']
    a = np.asarray(r['y'])
    n = len(a)
    d = distances(w)
    link = crossings(np.column_stack([r['x'], r['z']]), w['lario']['omit'])
    D = diags([-1.0, 1.0], [0, 1], shape=(n - 1, n), format='csr')
    L = diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n))
    H = eye(n) + 1500 * (L.T @ L) + 1500 * (link.T @ link)
    rho = 95.0
    solve = factorized((H + rho * (D.T @ D)).tocsc())
    limit = 0.1995 * np.diff(d)
    v = D @ a
    u = np.zeros_like(v)
    for it in range(1600):
        h = solve(a + rho * (D.T @ (v - u)))
        dh = D @ h
        old = v
        v = np.clip(dh + u, -limit, limit)
        u += dh - v
        if max(abs(dh - v).max(), abs(v - old).max()) < 0.00002:
            break
    h = h.round(4)
    print('max shared gap', abs(link @ h).max(), 'max correction', abs(a - h).max(), 'iterations', it)
    assert abs(np.diff(h) / np.diff(d)).max() <= 0.20 and abs(link @ h).max() < 0.09
    return h


def report(d, h):
    """Steilste stukken en hoogtemeters van een profiel. Een fout bij een ongeldige hoogte, want die zou de trainer in
    de war brengen."""
    grade = np.diff(h) / np.maximum(0.001, np.diff(d))
    if not np.isfinite(grade).all():
        raise ValueError('Ongeldige weghoogte')
    return dict(
        up=round(float(max(grade)), 5),
        down=round(float(min(grade)), 5),
        climb=round(float(np.maximum(0, np.diff(h)).sum())),
        steep=int((np.abs(grade) > 0.22001).sum()),
    )


def for_ride(route, world):
    """Use only the 3D server's selected world. Leave the GPX/video path untouched."""
    if not world.is_file():
        return route
    w = json.loads(world.read_bytes())
    if abs(route.length - w['length']) > max(5, 0.01 * route.length) or not w.get('profileV2'):
        return route
    d = distances(w)
    h = np.array(w['route']['y'], float) + w['origin']['ele']
    if np.any(np.diff(d) <= 0) or not np.isfinite(h).all():
        return route
    route.lat = np.interp(d, route.dist, route.lat)
    route.lon = np.interp(d, route.dist, route.lon)
    route.heading = np.degrees(np.interp(d, route.dist, np.unwrap(np.radians(route.heading)))) % 360
    route.dist = d
    route.ele = h
    route.grade = np.gradient(h, d)
    route.is_world = True
    return route
