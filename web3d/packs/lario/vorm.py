"""Rebuild independent Y-up game props. Run with Garagefiets root in PYTHONPATH."""

from pathlib import Path
import numpy as np
from app3d.glb import write_glb, flat_normals
from math import cos, sin, pi
from functools import lru_cache

D = Path(__file__).parent / 'models'
D.mkdir(exist_ok=True)
rng = np.random.default_rng(42)
V = []
C = []
manifest = {}


@lru_cache(None)
def rgb(c):
    return (np.array(list(bytes.fromhex(c))) / 255.0) ** 2.2


def tri(c, *pts):
    V.extend(pts)
    C.extend([rgb(c)] * 3)


def quad(c, a, b, d, e):
    tri(c, a, b, d)
    tri(c, d, e, a)


def box(c, x, y, z, w, h, d):
    p = [
        (x + i * w / 2, y + j * h / 2, z + k * d / 2) for j in [-1, 1] for i, k in [(-1, -1), (-1, 1), (1, 1), (1, -1)]
    ]
    for i in range(4):
        j = (i + 1) % 4
        quad(c, p[i], p[j], p[j + 4], p[i + 4])
    quad(c, *p[4:])
    quad(c, *p[:4][::-1])


def cone(c, x, y, z, r, s, h, n=10):
    def pos(i, r, y):
        return (x + cos(i * 2 * pi / n) * r, y, z + sin(i * 2 * pi / n) * r)

    for i in range(n):
        a, b, d, e = pos(i, r, y), pos(i + 1, r, y), pos(i + 1, s, y + h), pos(i, s, y + h)
        tri(c, a, e, b)
        if s:
            tri(c, b, e, d)
            tri(c, e, (x, y + h, z), d)
        tri(c, a, b, (x, y, z))


def ball(c, x, y, z, w, h, d, n=7):
    def p(i, j):
        a = i * 2 * pi / n
        b = (j / 5 - 0.5) * pi
        return (x + w * cos(a) * cos(b), y + h * sin(b), z + d * sin(a) * cos(b))

    for j in range(5):
        for i in range(n):
            if j:
                tri(c, p(i, j), p(i, j + 1), p(i + 1, j))
            if j < 4:
                tri(c, p(i + 1, j), p(i, j + 1), p(i + 1, j + 1))


def save(name):
    p = np.array(V)
    N = flat_normals(p)
    uv = p[:, [0, 2]].copy()
    a = np.abs(N[:, 1]) < 0.65
    uv[a, 1] = -p[a, 1]
    b = a & (np.abs(N[:, 0]) > 0.65)
    uv[b, 0] = p[b, 2]
    write_glb(D / (name + '.glb'), [dict(name=name, pos=p, col=np.array(C), uv=uv, nrm=N)])
    manifest[name] = dict(m=np.ptp(p, axis=0).round(2).tolist(), triangles=len(p) // 3)
    V.clear()
    C.clear()


iron = '25333b'
cream = 'fff1cf'
brass = 'bc8745'
wood = '964729'
stone = 'b9ac92'
white = 'fffcf0'
glass = '294557'
navy = '194363'
green = '175645'
red = 'b33b29'
