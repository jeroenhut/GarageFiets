"""Een route die twee keer over dezelfde weg gaat, of zichzelf kruist.

dubbel(x, z)         welke punten liggen op een eerder gereden stuk weg? Die worden niet nog eens getekend
gelijk(x, z, y, om)  één hoogte per plek: het tweede stuk krijgt de hoogte van het eerste, kruisingen komen gelijk te
                     liggen, en de weg ernaartoe loopt vloeiend mee
"""

from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix, diags, identity
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

LOS = 20  # punten (40 m): dichterbij in de rit is het gewoon dezelfde weg


def _paren(x, z, straal):
    """Alle paren (i, j) met j een ander, eerder stuk van de route, binnen `straal` meter."""
    P = np.column_stack([x, z])
    p = cKDTree(P).query_pairs(straal, output_type="ndarray")
    if not len(p):
        return np.zeros(0, int), np.zeros(0, int)
    j, i = p.min(1), p.max(1)
    ver = i - j > LOS
    # vlak voor en na een keerpunt liggen punten ook dicht bij elkaar: die horen er juist wel bij
    d = np.gradient(P, axis=0)
    d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
    terug = (d[i] * d[j]).sum(1) < -0.8
    ok = ver | (terug & (i - j > 2))
    return i[ok], j[ok]


def dubbel(x, z, tol: float = 0.6, minimaal: int = 6) -> np.ndarray:
    """Masker: dit punt ligt op een eerder stuk van dezelfde weg (zelfde lijn, zelfde of omgekeerde richting)."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    n = len(x)
    om = np.zeros(n, bool)
    i, j = _paren(x, z, 1.6)
    if not len(i):
        return om
    P = np.column_stack([x, z])
    d = np.gradient(P, axis=0)
    d /= np.maximum(1e-6, np.linalg.norm(d, axis=1, keepdims=True))
    v = P[i] - P[j]
    dwars = np.abs(v[:, 0] * d[j, 1] - v[:, 1] * d[j, 0])
    langs = np.abs((d[i] * d[j]).sum(1))
    om[i[(dwars < tol) & (langs > 0.96)]] = True
    # losse gaatjes dichten, korte vlekjes (een kruising) en de uiteinden weglaten
    for a, b in _reeksen(~om):
        if b - a <= 3 and a > 0 and b < n:
            om[a:b] = True
    for a, b in _reeksen(om):
        if b - a < minimaal:
            om[a:b] = False
        else:
            om[a] = om[b - 1] = False
    return om


def _reeksen(m):
    r = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]))
    return list(zip(r[::2], r[1::2]))


def gelijk(x, z, y, om, stap: float = 2.0) -> np.ndarray:
    """Hoogtes zo verschuiven dat elke plek op de weg één hoogte heeft (kleinste kwadraten, zo weinig mogelijk ombuigen)."""
    x, z, y = (np.asarray(q, float) for q in (x, z, y))
    n = len(y)
    i, j = _paren(x, z, 2.6)
    if not len(i) or n < 10:
        return y
    # per punt i het dichtstbijzijnde punt van elk ander stuk, en dan de plek op dat lijnstuk
    volg = np.lexsort((np.hypot(x[i] - x[j], z[i] - z[j]), i))
    i, j = i[volg], j[volg]
    houd, vorige, gezien = [], -1, []
    for k in range(len(i)):
        if i[k] != vorige:
            vorige, gezien = i[k], []
        if all(abs(j[k] - g) > LOS for g in gezien):
            gezien.append(j[k])
            houd.append(k)
    i, j = i[houd], np.clip(j[houd], 1, n - 2)
    P = np.column_stack([x, z])
    beste, af, t = j.copy(), np.full(len(i), np.inf), np.zeros(len(i))
    for a in (j - 1, j):  # het lijnstuk voor en na punt j
        v = P[a + 1] - P[a]
        s = np.clip(((P[i] - P[a]) * v).sum(1) / np.maximum(1e-9, (v * v).sum(1)), 0, 1)
        q = np.linalg.norm(P[i] - P[a] - s[:, None] * v, axis=1)
        beter = q < af
        beste, af, t = np.where(beter, a, beste), np.where(beter, q, af), np.where(beter, s, t)
    ok = (af < 2.4) & (np.abs(beste - i) > 1)
    i, a, t = i[ok], beste[ok], t[ok]
    if not len(i):
        return y
    m = len(i)
    K = coo_matrix(
        (np.r_[np.ones(m), t - 1, -t], (np.tile(np.arange(m), 3), np.r_[i, a, a + 1])),
        shape=(m, n),
    ).tocsr()
    D = diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n)).tocsr()
    # niet y zelf gladstrijken maar de verschuiving: het profiel houdt zijn eigen vorm
    A = identity(n) * 0.02 + 300.0 * (D.T @ D) + 60.0 * (K.T @ K)
    e = spsolve(A.tocsc(), -60.0 * (K.T @ (K @ y)))
    return y + e
