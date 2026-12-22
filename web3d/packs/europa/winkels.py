"""Modellen bij gebouwen en in het landschap (13.0), volledig eigen werk. Herbouwen: python -m web3d.packs.europa.winkels [naam ...]

Maten in meters, voorkant naar +z, y omhoog, onderkant op 0. Elke functie heet zoals het model."""

import json
import math
import sys
from pathlib import Path

import numpy as np

from app3d.glb import flat_normals, write_glb
from web3d.packs.lario.geometry import material
from web3d.packs.lario.vorm import C, V, ball, box, cone, quad, tri

D = Path(__file__).parent / 'models'
STAAL, IJZER, HOUT, LICHTHOUT, WIT, ZWART, ROOD, GROEN = (
    '9aa3a8', '2b3236', '8a5a35', 'c08a56', 'f4f1ea', '17191b', 'b3271f', '2f6b36',
)  # fmt: skip
rng = np.random.default_rng(13)


def buis(c, p, q, r, n=8, r2=None):
    """Ronde staaf van p naar q."""
    p, q = np.array(p, float), np.array(q, float)
    d = (q - p) / max(np.linalg.norm(q - p), 1e-9)
    a = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(d, a)
    ring = lambda o, s: [
        o + (a * math.cos(i * 2 * math.pi / n) + b * math.sin(i * 2 * math.pi / n)) * s for i in range(n)
    ]
    A, B = ring(p, r), ring(q, r if r2 is None else r2)
    for i in range(n):
        j = (i + 1) % n
        quad(c, tuple(A[i]), tuple(A[j]), tuple(B[j]), tuple(B[i]))
        tri(c, tuple(p), tuple(A[j]), tuple(A[i]))
        tri(c, tuple(q), tuple(B[i]), tuple(B[j]))


def boog(c, ps, r, n=6):
    for p, q in zip(ps[:-1], ps[1:]):
        buis(c, p, q, r, n)


def ring(c, m, straal, r, as_='x', n=18, k=6):
    """Hoepel (wiel, band) rond punt m; as_ = draaias."""
    ps = []
    for i in range(n + 1):
        a = i * 2 * math.pi / n
        u, v = math.cos(a) * straal, math.sin(a) * straal
        ps.append((m[0], m[1] + u, m[2] + v) if as_ == 'x' else (m[0] + v, m[1] + u, m[2]))
    boog(c, ps, r, k)


def schuin(c, m, w, h, d, kantel):
    """Blok dat om de x-as gekanteld is (graden)."""
    a = math.radians(kantel)
    f = lambda x, y, z: (m[0] + x, m[1] + y * math.cos(a) - z * math.sin(a), m[2] + y * math.sin(a) + z * math.cos(a))
    p = [f(i * w / 2, j * h / 2, k * d / 2) for j in (-1, 1) for i, k in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
    for i in range(4):
        j = (i + 1) % 4
        quad(c, p[i], p[j], p[j + 4], p[i + 4])
    quad(c, *p[4:])
    quad(c, *p[:4][::-1])


# ------------------------------------------------------------------ winkelstraat
def kist(x, y, z, w, d, c):
    for s in (-1, 1):
        box(c, x, y + 0.07, z + s * d / 2, w, 0.15, 0.02)
        box(c, x + s * w / 2, y + 0.07, z, 0.02, 0.15, d)
    box(c, x, y + 0.01, z, w, 0.02, d)


def fruitstal():
    kleuren = [
        ('c8301f', 0.045),
        ('e58a1c', 0.05),
        ('7aa52c', 0.045),
        ('d9c12f', 0.05),
        ('6d2f5a', 0.032),
        ('3f7a34', 0.07),
    ]
    for rij, (y, z) in enumerate(((0.42, 0.34), (0.68, -0.06), (0.94, -0.46))):
        box(HOUT, 0, y - 0.05, z, 1.62, 0.04, 0.44)
        for k in range(3):
            x = -0.53 + k * 0.53
            kist(x, y, z, 0.49, 0.38, LICHTHOUT)
            c, r = kleuren[(rij * 3 + k * 2) % 6]
            for i in range(4):
                for j in range(3):
                    ball(
                        c,
                        x - 0.17 + i * 0.113 + rng.uniform(-0.01, 0.01),
                        y + 0.12 + rng.uniform(0, 0.03),
                        z - 0.12 + j * 0.12,
                        r,
                        r,
                        r,
                        6,
                    )
    for x in (-0.78, 0.78):
        for z in (0.5, -0.64):
            box(HOUT, x, 0.45 if z < 0 else 0.2, z, 0.06, 0.9 if z < 0 else 0.4, 0.06)
    for k in range(3):  # prijskaartjes
        box(WIT, -0.53 + k * 0.53, 0.62, 0.56, 0.14, 0.09, 0.01)


def bloemenstal():
    for rij, (y, z) in enumerate(((0.05, 0.42), (0.38, 0.0), (0.72, -0.42))):
        box(HOUT, 0, y, z, 1.7, 0.05, 0.42)
        if y > 0.1:
            for x in (-0.8, 0.8):
                box(HOUT, x, y / 2, z, 0.05, y, 0.05)
        for k in range(5):
            x = -0.66 + k * 0.33
            cone(('6d7d80', '3f4b4e', '8f9a9b')[(k + rij) % 3], x, y + 0.02, z, 0.09, 0.13, 0.28, 10)
            c = ('d4334a', 'f2c62f', 'f3eef2', 'e07fae', '7a4fb0', 'ee7a2c')[(k * 2 + rij) % 6]
            for i in range(9):
                a, r = i * 2.4, 0.045 * math.sqrt(i)
                px, pz, h = x + math.cos(a) * r, z + math.sin(a) * r, 0.5 + rng.uniform(-0.05, 0.06)
                buis('3f7032', (x, y + 0.26, z), (px, y + h, pz), 0.006, 3)
                ball(c, px, y + h, pz, 0.045, 0.035, 0.045, 5)


def stoepbord():
    for s in (-1, 1):
        schuin(HOUT, (0, 0.5, s * 0.17), 0.62, 1.02, 0.035, -s * 12)
        schuin('22302b', (0, 0.53, s * 0.187), 0.5, 0.8, 0.036, -s * 12)
    for i, (w, y) in enumerate(((0.3, 0.8), (0.38, 0.66), (0.24, 0.54), (0.34, 0.42), (0.28, 0.3))):
        schuin(
            ('e8e4d8', 'f0d36a', 'e8e4d8', 'e79aa0', 'e8e4d8')[i],
            (0.02 * (-1) ** i, y, 0.187 - (y - 0.53) * 0.21 + 0.004),
            w,
            0.035,
            0.036,
            -12,
        )


def tafel(x, z, r=0.34, c='d8cbb2'):
    cone(c, x, 0.72, z, r, r, 0.03, 16)
    buis(IJZER, (x, 0, z), (x, 0.72, z), 0.028)
    cone(IJZER, x, 0, z, 0.22, 0.05, 0.05, 12)
    cone(WIT, x + 0.1, 0.75, z + 0.05, 0.03, 0.04, 0.07, 8)
    cone('b3542e', x - 0.12, 0.75, z - 0.06, 0.025, 0.03, 0.1, 8)


def stoel(x, z, hoek, c='b98d5a'):
    s, k = math.sin(hoek), math.cos(hoek)
    f = lambda a, y, b: (x + a * k + b * s, y, z - a * s + b * k)
    for a in (-0.19, 0.19):
        buis(IJZER, f(a, 0, 0.19), f(a, 0.45, 0.17), 0.014, 5)
        buis(IJZER, f(a, 0, -0.21), f(a, 0.86, -0.24), 0.014, 5)
    for i in range(4):
        b = -0.15 + i * 0.105
        quad(
            c, f(-0.21, 0.46, b - 0.045), f(-0.21, 0.46, b + 0.045), f(0.21, 0.46, b + 0.045), f(0.21, 0.46, b - 0.045)
        )
    for y in (0.62, 0.73, 0.83):
        quad(
            c,
            f(-0.2, y - 0.035, -0.225),
            f(0.2, y - 0.035, -0.225),
            f(0.2, y + 0.035, -0.235),
            f(-0.2, y + 0.035, -0.235),
        )


def terras():
    for x in (-0.95, 0.95):
        tafel(x, 0)
        stoel(x - 0.62, 0.05, math.pi / 2)
        stoel(x + 0.62, -0.05, -math.pi / 2)


def terras_parasol(doek='c4452f', rand='f1e7d2'):
    tafel(0, 0, 0.45)
    for a in (0.4, 1.97, 3.54, 5.11):
        stoel(-math.sin(a) * 0.8, -math.cos(a) * 0.8, a)
    buis('e8e2d4', (0, 0, 0), (0, 2.62, 0), 0.025)
    cone(IJZER, 0, 0, 0, 0.28, 0.24, 0.09, 14)
    n, R = 8, 1.55
    top = (0, 2.66, 0)
    for i in range(n):
        a, b = i * 2 * math.pi / n, (i + 1) * 2 * math.pi / n
        p, q = (math.cos(a) * R, 2.2, math.sin(a) * R), (math.cos(b) * R, 2.2, math.sin(b) * R)
        c = doek if i % 2 else rand
        tri(c, top, q, p)
        quad(c, p, q, (q[0], 2.06, q[2]), (p[0], 2.06, p[2]))
        buis('b9b2a2', (0, 2.62, 0), p, 0.009, 4)


def winkelwagens():
    for i in range(5):
        z = 0.75 - i * 0.3
        for x in (-0.24, 0.24):
            buis(STAAL, (x, 0.12, z + 0.32), (x, 0.38, z - 0.3), 0.012, 5)
            buis(STAAL, (x, 0.38, z - 0.3), (x, 0.98, z - 0.42), 0.012, 5)
            for zz in (0.34, -0.3):
                ring(ZWART, (x, 0.06, z + zz), 0.05, 0.016, 'x', 8, 4)
            for y in (0.5, 0.6, 0.7, 0.82):
                buis(STAAL, (x, y, z - 0.36), (x * 0.86, y - 0.04, z + 0.42), 0.006, 4)
        for k in range(6):
            t = k / 5
            for x in (-0.24, 0.24):
                xx = x * (1 - 0.14 * t)
                buis(
                    STAAL,
                    (xx, 0.46 - 0.04 * t, z - 0.36 + 0.78 * t),
                    (xx, 0.84 - 0.04 * t, z - 0.36 + 0.78 * t),
                    0.006,
                    4,
                )
        for k in range(5):
            buis(STAAL, (-0.2 + k * 0.1, 0.42, z + 0.42), (-0.2 + k * 0.1, 0.8, z + 0.42), 0.006, 4)
        box('c23b2b', 0, 1.0, z - 0.43, 0.54, 0.05, 0.05)
    for x in (-0.42, 0.42):
        boog('5b6468', [(x, 0, -1.3), (x, 0.7, -1.3), (x, 0.7, 1.2), (x, 0, 1.2)], 0.025)


def fiets(x, z, c, hoek=0.0, zacht=5):
    s, k = math.sin(hoek), math.cos(hoek)
    f = lambda a, y, b=0.0: (x + a * k + b * s, y, z - a * s + b * k)
    for a in (-0.53, 0.53):
        n = 16
        ps = [
            f(a + math.cos(i * 2 * math.pi / n) * 0.33, 0.34 + math.sin(i * 2 * math.pi / n) * 0.33)
            for i in range(n + 1)
        ]
        boog(ZWART, ps, 0.017, 4)
        for i in range(0, n, 2):
            buis(STAAL, f(a, 0.34), ps[i], 0.003, 3)
    F = dict(as_=f(-0.53, 0.34), trap=f(-0.08, 0.3), zadel=f(-0.22, 0.82), balhoofd=f(0.36, 0.85), voor=f(0.53, 0.34))
    for p, q in (('as_', 'trap'), ('trap', 'balhoofd'), ('trap', 'zadel'), ('as_', 'zadel'), ('balhoofd', 'voor')):
        buis(c, F[p], F[q], 0.017, zacht)
    buis(c, f(-0.2, 0.74), f(0.35, 0.8), 0.015, zacht)
    buis(STAAL, F['zadel'], f(-0.24, 0.95), 0.012, 5)
    ball(ZWART, *f(-0.26, 0.97), 0.13, 0.035, 0.08, 6)
    buis(STAAL, F['balhoofd'], f(0.33, 1.02), 0.013, 5)
    boog(IJZER, [f(0.2, 1.06, -0.28), f(0.36, 1.03, 0), f(0.2, 1.06, 0.28)], 0.012, 5)
    box(IJZER, *f(-0.53, 0.72), 0.3, 0.02, 0.12)


def fietsuitstal():
    box('4c565a', 0, 0.03, 0, 2.5, 0.05, 0.8)
    for i, c in enumerate(('1f6f8b', 'c0392b', '2d2f33', '3f8f5a')):
        fiets(-0.9 + i * 0.6, 0.02, c, math.pi / 2 - 0.25)
        boog(
            STAAL,
            [
                (-0.98 + i * 0.6, 0.05, -0.25),
                (-0.98 + i * 0.6, 0.42, -0.25),
                (-0.86 + i * 0.6, 0.42, -0.25),
                (-0.86 + i * 0.6, 0.05, -0.25),
            ],
            0.012,
            5,
        )


def kledingrek():
    for x in (-0.7, 0.7):
        buis(STAAL, (x, 0.06, 0), (x, 1.5, 0), 0.016)
        buis(STAAL, (x, 0.06, -0.25), (x, 0.06, 0.25), 0.016)
        for z in (-0.25, 0.25):
            ball(ZWART, x, 0.035, z, 0.035, 0.035, 0.035, 6)
    buis(STAAL, (-0.7, 1.5, 0), (0.7, 1.5, 0), 0.016)
    for i in range(12):
        x = -0.6 + i * 0.109
        c = ('2f4a6d', 'c9a227', '8c2f39', 'd9d4c7', '49705b', 'c77b58')[i % 6]
        l = 0.72 + 0.2 * (i % 3 == 0)
        tri(STAAL, (x, 1.48, 0), (x, 1.4, 0.2), (x, 1.4, -0.2))
        quad(c, (x - 0.02, 1.4, -0.22), (x - 0.02, 1.4, 0.22), (x - 0.03, 1.4 - l, 0.25), (x - 0.03, 1.4 - l, -0.25))
        quad(c, (x + 0.02, 1.4, 0.22), (x + 0.02, 1.4, -0.22), (x + 0.03, 1.4 - l, -0.25), (x + 0.03, 1.4 - l, 0.25))
        quad(c, (x - 0.02, 1.4, 0.22), (x + 0.02, 1.4, 0.22), (x + 0.03, 1.4 - l, 0.25), (x - 0.03, 1.4 - l, 0.25))


def boekenbak():
    box(HOUT, 0, 0.72, 0, 1.1, 0.04, 0.6)
    for x in (-0.55, 0.55):
        box(HOUT, x, 0.8, 0, 0.03, 0.24, 0.6)
        for z in (-0.26, 0.26):
            box(HOUT, x * 0.94, 0.35, z, 0.05, 0.7, 0.05)
    for z in (-0.3, 0.3):
        box(HOUT, 0, 0.8, z, 1.1, 0.24, 0.03)
    for rij in (-0.14, 0.14):
        x = -0.5
        while x < 0.48:
            w = rng.uniform(0.025, 0.055)
            c = ('8d2b2b', '2c4a7c', 'd8c9a3', '3e6b4f', 'c9862f', '4b3a5e', 'e9e4d7')[int(rng.integers(7))]
            box(c, x + w / 2, 0.85 + rng.uniform(0, 0.03), rij, w * 0.92, 0.22, 0.17)
            x += w


def ijshoorn():
    cone('5d5d5d', 0, 0, 0, 0.26, 0.24, 0.07, 14)
    cone('d79a4a', 0, 0.12, 0, 0.03, 0.25, 0.82, 14)
    for i in range(5):
        a = i * 1.257
        buis(
            'b87c32',
            (math.cos(a) * 0.05, 0.15, math.sin(a) * 0.05),
            (math.cos(a + 0.9) * 0.24, 0.92, math.sin(a + 0.9) * 0.24),
            0.008,
            3,
        )
    cone('c98a3c', 0, 0.9, 0, 0.27, 0.28, 0.07, 16)
    ball('f6e3c4', -0.1, 1.1, 0.05, 0.2, 0.19, 0.2, 10)
    ball('e58aa4', 0.12, 1.12, 0.02, 0.19, 0.18, 0.19, 10)
    ball('6b3f26', 0, 1.31, -0.02, 0.19, 0.18, 0.19, 10)
    ball('c8202f', 0, 1.5, -0.02, 0.05, 0.05, 0.05, 7)


def infobord():
    for x in (-0.62, 0.62):
        box('5a4330', x, 1.0, 0, 0.1, 2.0, 0.1)
    box('5a4330', 0, 1.4, 0, 1.24, 0.95, 0.07)
    box('eee8d6', 0, 1.4, 0.04, 1.12, 0.84, 0.015)
    box('a9c78b', -0.18, 1.43, 0.052, 0.66, 0.62, 0.008)
    boog('4f86b5', [(-0.48, 1.58, 0.06), (-0.3, 1.45, 0.06), (-0.2, 1.48, 0.06), (0.1, 1.25, 0.06)], 0.012, 4)
    boog('c33c2a', [(-0.45, 1.2, 0.06), (-0.25, 1.32, 0.06), (0.05, 1.6, 0.06)], 0.009, 4)
    for i in range(7):
        box('6c6a63', 0.37, 1.7 - i * 0.09, 0.052, 0.26 - 0.06 * (i % 3), 0.025, 0.006)
    for s in (-1, 1):
        schuin('6b4a31', (0, 2.08, s * 0.16), 1.6, 0.03, 0.42, s * 28)


def vlaggenmast():
    cone('b9bcbd', 0, 0, 0, 0.12, 0.1, 0.12, 12)
    buis('f2f3f2', (0, 0.1, 0), (0, 6.8, 0), 0.045, 10, 0.025)
    ball('d9b33a', 0, 6.85, 0, 0.07, 0.07, 0.07, 8)
    golf = lambda u: 0.13 * math.sin(u * 5.2) * u
    n = 12
    for k, c in enumerate(('ad1d2d', 'f7f6f2', '1e4785')):
        y1, y0 = 6.65 - k * 0.42, 6.65 - (k + 1) * 0.42
        for i in range(n):
            a, b = i / n, (i + 1) / n
            p = lambda u, y: (0.05 + u * 1.85, y - 0.28 * u * u, golf(u))
            quad(c, p(a, y0), p(b, y0), p(b, y1), p(a, y1))


# ------------------------------------------------------------------ school en speeltuin
def schoolhek():
    c = '2e5b3a'
    for y in (0.16, 1.06):
        box(c, 0, y, 0, 2.5, 0.045, 0.035)
    for i in range(17):
        box(c, -1.2 + i * 0.15, 0.62, 0, 0.022, 1.05, 0.022)
    box(c, -1.25, 0.6, 0, 0.07, 1.25, 0.07)


def klimrek():
    r = ROOD
    for z in (-0.9, 0.9):
        for x in (-1.3, 1.3):
            buis(r, (x, 0, z), (x * 0.72, 2.1, z * 0.8), 0.04)
    for z in (-0.72, 0.72):
        buis('f0b429', (-0.94, 2.1, z), (0.94, 2.1, z), 0.04)
    for i in range(7):
        x = -0.84 + i * 0.28
        buis('f0b429', (x, 2.1, -0.72), (x, 2.1, 0.72), 0.022, 6)
    for s in (-1, 1):
        for y in (0.42, 0.84, 1.26, 1.68):
            t = y / 2.1
            x = s * (1.3 - 0.36 * t)
            z = 0.9 - 0.18 * t
            buis('2d6fa8', (x, y, -z), (x, y, z), 0.022, 6)


def glijbaan():
    for x in (-0.3, 0.3):
        buis('2d6fa8', (x, 0, -1.6), (x, 2.4, -1.15), 0.035)
        buis('2d6fa8', (x, 0, -0.6), (x, 1.55, -0.6), 0.035)
    for i in range(6):
        y = 0.25 + i * 0.24
        buis(STAAL, (-0.3, y, -1.6 + y * 0.1875), (0.3, y, -1.6 + y * 0.1875), 0.02, 6)
    box('c99b56', 0, 1.55, -0.87, 0.66, 0.05, 0.62)
    n = 10
    pt = lambda t: (1.57 - 1.42 * t - 0.12 * math.sin(math.pi * t) + 0.25 * max(0, t - 0.8), -0.56 + 2.7 * t)
    for i in range(n):
        (y0, z0), (y1, z1) = pt(i / n), pt((i + 1) / n)
        quad('e23b2e', (-0.27, y0, z0), (-0.27, y1, z1), (0.27, y1, z1), (0.27, y0, z0))
        for x in (-0.27, 0.27):
            quad('e23b2e', (x, y0, z0), (x, y1, z1), (x, y1 + 0.17, z1), (x, y0 + 0.17, z0))
            quad('e23b2e', (x, y0 + 0.17, z0), (x, y1 + 0.17, z1), (x, y1, z1), (x, y0, z0))
    buis('2d6fa8', (0, 0, 1.9), (0, 0.24, 1.9), 0.04)


def schommel():
    for x in (-1.75, 1.75):
        for z in (-0.95, 0.95):
            buis('6b4a2f', (x, 0, z), (x * 0.94, 2.35, 0), 0.055)
    buis('6b4a2f', (-1.75, 2.35, 0), (1.75, 2.35, 0), 0.06)
    for m, z in ((-0.75, 0.16), (0.75, -0.1)):
        for s in (-0.23, 0.23):
            buis(STAAL, (m + s, 2.32, 0), (m + s, 0.5, z), 0.008, 4)
        box(ZWART, m, 0.49, z, 0.5, 0.04, 0.2)


def wipkip():
    buis(IJZER, (0, 0, 0), (0, 0.42, 0), 0.075, 10)
    for i in range(5):
        ring(STAAL, (0, 0.06 + i * 0.075, 0), 0.085, 0.013, 'y', 10, 4) if False else cone(
            STAAL, 0, 0.04 + i * 0.075, 0, 0.1, 0.1, 0.022, 12
        )
    ball('f0b429', 0, 0.68, 0, 0.19, 0.27, 0.42, 12)
    ball('f0b429', 0, 1.02, 0.34, 0.13, 0.15, 0.15, 10)
    cone('e2571e', 0, 0.98, 0.45, 0.045, 0.0, 0.01, 6)
    buis('e2571e', (0, 1.01, 0.46), (0, 0.98, 0.6), 0.045, 6, 0.005)
    for i in range(3):
        ball('c4281e', 0, 1.18 - i * 0.02, 0.4 - i * 0.07, 0.022, 0.07, 0.045, 6)
    for s in (-1, 1):
        ball(ZWART, s * 0.1, 1.06, 0.43, 0.022, 0.022, 0.022, 5)
        ball('e39a1b', s * 0.18, 0.7, -0.04, 0.05, 0.15, 0.25, 8)
    buis(IJZER, (-0.24, 0.93, 0.22), (0.24, 0.93, 0.22), 0.016)
    buis(IJZER, (-0.26, 0.5, 0.1), (0.26, 0.5, 0.1), 0.018)
    for i in range(3):
        ball('e39a1b', 0, 0.82 + i * 0.06, -0.42 - i * 0.03, 0.03, 0.13, 0.07, 6)


def zandbak():
    for s in (-1, 1):
        box(HOUT, 0, 0.13, s * 1.2, 2.6, 0.26, 0.16)
        box(HOUT, s * 1.22, 0.13, 0, 0.16, 0.26, 2.4)
    quad('dcc48c', (-1.15, 0.15, -1.13), (-1.15, 0.15, 1.13), (1.15, 0.15, 1.13), (1.15, 0.15, -1.13))
    for x, z, r in ((-0.4, 0.3, 0.3), (0.5, -0.3, 0.22), (0.1, 0.6, 0.16)):
        cone('dcc48c', x, 0.13, z, r, r * 0.25, r * 0.7, 12)
    cone('d7382c', 0.55, 0.15, 0.5, 0.07, 0.1, 0.17, 10)
    buis('2d6fa8', (-0.7, 0.17, -0.5), (-0.4, 0.2, -0.62), 0.014, 5)


# ------------------------------------------------------------------ voertuigen
def wielen(xs, zs, r, b=0.22):
    for z in zs:
        for s in (-1, 1):
            x = s * xs
            buis(ZWART, (x - b / 2, r, z), (x + b / 2, r, z), r, 16)
            buis('a9afb2', (x - b / 2 - 0.01, r, z), (x + b / 2 + 0.01, r, z), r * 0.52, 10)


def bus(c, L, B, H, y0, cabine, streep, blauw=True):
    """Busvormige wagen, neus naar +z."""
    p = [
        (-L / 2, y0),
        (L / 2, y0),
        (L / 2, y0 + 0.62 * cabine),
        (L / 2 - 0.28, y0 + cabine),
        (L / 2 - 1.0, y0 + H),
        (-L / 2, y0 + H),
    ]
    for s in (-1, 1):
        for i in range(1, len(p) - 1):
            t = [(s * B / 2, y, z) for z, y in (p[0], p[i], p[i + 1])]
            tri(c, *(t if s < 0 else t[::-1]))
    for i in range(len(p)):
        (z0, a), (z1, b) = p[i], p[(i + 1) % len(p)]
        quad(c if i != 3 else '1d2a33', (-B / 2, a, z0), (B / 2, a, z0), (B / 2, b, z1), (-B / 2, b, z1))
    for s in (-1, 1):
        x = s * (B / 2 + 0.006)
        quad(
            '1d2a33',
            *[
                (x, y, z)
                for z, y in (
                    (L / 2 - 1.75, y0 + cabine),
                    (L / 2 - 0.45, y0 + cabine),
                    (L / 2 - 1.05, y0 + H - 0.22),
                    (L / 2 - 1.75, y0 + H - 0.22),
                )
            ],
        )
        for y, h, k in streep:
            box(k, x, y, -0.1, 0.012, h, L - 0.5)
    for s in (-1, 1):
        box('f7f3d8', s * (B / 2 - 0.25), y0 + 0.48, L / 2 + 0.01, 0.3, 0.16, 0.03)
        box('b1201a', s * (B / 2 - 0.16), y0 + 0.75, -L / 2 - 0.01, 0.16, 0.3, 0.03)
    box(ZWART, 0, y0 + 0.13, L / 2 + 0.03, B, 0.24, 0.12)
    box(ZWART, 0, y0 + 0.1, -L / 2 - 0.03, B, 0.2, 0.1)
    if blauw:
        for s in (-1, 1):
            box('2b6fe0', s * (B / 2 - 0.3), y0 + H + 0.09, L / 2 - 1.35, 0.44, 0.17, 0.24)


def brandweerauto():
    bus('c3211a', 7.2, 2.4, 2.35, 0.62, 1.25, ((1.35, 0.13, 'f4f1ea'), (1.2, 0.05, 'f0cf35')))
    for s in (-1, 1):
        for i in range(3):  # rolluiken
            z = -2.75 + i * 1.32
            box('b6bcc0', s * 1.215, 1.75, z, 0.02, 1.5, 1.2)
            for k in range(9):
                box('8e979c', s * 1.228, 1.08 + k * 0.165, z, 0.012, 0.018, 1.2)
    wielen(1.02, (2.2, -1.9), 0.52, 0.32)
    for x in (-0.28, 0.28):  # ladder op het dak
        buis('d6dadc', (x, 3.12, -3.4), (x, 3.12, 1.6), 0.035, 6)
    for i in range(16):
        buis('d6dadc', (-0.28, 3.12, -3.3 + i * 0.32), (0.28, 3.12, -3.3 + i * 0.32), 0.02, 5)


def ambulance():
    bus('f1c21b', 5.9, 2.05, 2.05, 0.42, 1.0, ((1.18, 0.16, 'c8301f'), (1.42, 0.1, '1f56b8')))
    wielen(0.88, (1.95, -1.75), 0.36, 0.24)
    for s in (-1, 1):
        for i in range(3):
            a = i * math.pi / 3
            k, m = math.cos(a) * 0.3, math.sin(a) * 0.3
            buis('1f56b8', (s * 1.035, 1.85 - k, -1.2 - m), (s * 1.035, 1.85 + k, -1.2 + m), 0.045, 4)


def tankluifel():
    for x in (-3.6, 3.6):
        box('d9dcdd', x, 2.3, 0, 0.34, 4.6, 0.34)
    box('f2f3f2', 0, 4.85, 0, 11.4, 0.55, 6.4)
    for s in (-1, 1):
        box('1f7a4a', 0, 4.85, s * 3.22, 11.44, 0.22, 0.06)
        box('1f7a4a', s * 5.72, 4.85, 0, 0.06, 0.22, 6.5)
    for x in (-2.6, 0, 2.6):
        box('fffbe6', x, 4.565, 0, 0.9, 0.03, 0.9)
    box('b9bdbd', 0, 0.09, 0, 8.6, 0.18, 1.3)
    for x in (-2.1, 0, 2.1):
        box('f2f3f2', x, 1.05, 0, 0.95, 1.75, 0.55)
        box('1f7a4a', x, 2.02, 0, 0.98, 0.24, 0.58)
        for s in (-1, 1):
            box('18242b', x, 1.52, s * 0.285, 0.62, 0.32, 0.02)
            for k, c in enumerate(('2f9e57', 'e0b62a', '26282b')):
                g = x - 0.28 + k * 0.28
                box(c, g, 0.98, s * 0.31, 0.12, 0.26, 0.09)
                boog(
                    ZWART,
                    [
                        (g, 0.88, s * 0.34),
                        (g + 0.05, 0.45, s * 0.48),
                        (g + 0.16, 0.42, s * 0.42),
                        (g + 0.2, 0.75, s * 0.3),
                    ],
                    0.014,
                    5,
                )


def laadpaal():
    box('e9ecec', 0, 0.68, 0, 0.32, 1.36, 0.2)
    box('2f8f56', 0, 1.24, 0.102, 0.26, 0.16, 0.01)
    box('16242a', 0, 1.03, 0.104, 0.2, 0.14, 0.01)
    for s in (-1, 1):
        cone(ZWART, s * 0.17, 0.78, 0.02, 0.05, 0.05, 0.05, 10)
    boog(ZWART, [(0.18, 0.8, 0.04), (0.3, 0.42, 0.14), (0.24, 0.1, 0.35), (0.6, 0.05, 0.6)], 0.018, 6)
    for x in (-0.34, 0.34):
        buis('d9b428', (x, 0, 0.3), (x, 0.55, 0.3), 0.04)


def glascontainer():
    for i, c in enumerate(('2f7a3e', 'e8e6df', '6b4327')):
        x = -1.45 + i * 1.45
        cone('3b4a41', x, 0, 0, 0.6, 0.62, 0.12, 14)
        cone('3e6f4a', x, 0.12, 0, 0.62, 0.62, 1.15, 14)
        ball('3e6f4a', x, 1.27, 0, 0.62, 0.38, 0.62, 14)
        box(c, x, 0.82, 0.6, 0.5, 0.3, 0.06)
        for s in (-1, 1):
            buis(ZWART, (x + s * 0.27, 1.3, 0.42), (x + s * 0.27, 1.34, 0.56), 0.1, 10)
        ring(STAAL, (x, 1.72, 0), 0.09, 0.018, 'z', 10, 5)


# ------------------------------------------------------------------ landschap
def stenen(r0, r1, h, y0, n, k, kleuren):
    """Ronde of achtkante romp in lagen."""
    for j in range(k):
        a, b = j / k, (j + 1) / k
        cone(kleuren[j % len(kleuren)], 0, y0 + a * h, 0, r0 + (r1 - r0) * a, r0 + (r1 - r0) * b, h / k + 0.002, n)


def molen():
    """Achtkante stellingmolen: stenen onderbouw, stelling, rieten romp, kap en wieken met zeil."""
    stenen(4.6, 4.1, 6.2, 0, 8, 6, ('8b4a35', '93503a'))
    for i in range(8):
        a = (i + 0.5) * math.pi / 4
        x, z = math.cos(a) * 4.2, math.sin(a) * 4.2
        if i % 2 == 0:
            box(
                'f3efe4',
                x * 0.99,
                3.4,
                z * 0.99,
                0.9 if abs(z) > abs(x) else 0.25,
                1.3,
                0.25 if abs(z) > abs(x) else 0.9,
            )
    box('24503a', 0, 1.25, 4.18, 1.7, 2.5, 0.3)
    cone('7b5b3c', 0, 6.1, 0, 6.3, 6.3, 0.16, 16)
    for i in range(24):
        a = i * math.pi / 12
        x, z = math.cos(a), math.sin(a)
        buis('f3efe4', (x * 6.1, 6.2, z * 6.1), (x * 6.1, 7.2, z * 6.1), 0.045, 5)
        b = a + math.pi / 12
        buis('f3efe4', (x * 6.1, 7.2, z * 6.1), (math.cos(b) * 6.1, 7.2, math.sin(b) * 6.1), 0.05, 5)
        if i % 3 == 0:
            buis('5c4630', (x * 6.0, 6.1, z * 6.0), (x * 4.25, 4.0, z * 4.25), 0.09, 5)
    stenen(3.95, 2.25, 9.2, 6.2, 8, 9, ('74634a', '7c6b50', '6f5e46'))
    cone('4d3f30', 0, 15.4, 0, 2.5, 2.55, 0.5, 12)
    ball('5b4a36', 0, 15.9, -0.2, 2.5, 2.1, 2.9, 12)
    box('24503a', 0, 16.4, 2.45, 1.7, 1.5, 0.3)
    box('f0c23b', 0, 17.2, 2.5, 1.9, 0.12, 0.34)
    buis('3b3f42', (0, 16.5, 2.3), (0, 16.6, 3.7), 0.28, 10)
    for i in range(4):  # wieken
        a = math.radians(24 + i * 90)
        d, w = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        p = lambda r, s, z=3.6: (d[0] * r + w[0] * s, 16.55 + d[1] * r + w[1] * s, z)
        buis('5c4630', p(0, 0), p(11.6, 0), 0.17, 6, 0.09)
        for r in np.arange(2.2, 11.6, 0.62):
            buis('d9cfb8', p(r, -0.25), p(r, 1.75), 0.022, 4)
        for s in (0.6, 1.2, 1.75):
            buis('d9cfb8', p(2.2, s), p(11.4, s), 0.02, 4)
        quad('b4523a', p(2.3, 0.12, 3.68), p(8.2, 0.12, 3.68), p(8.2, 1.7, 3.62), p(2.3, 1.7, 3.62))
        quad('b4523a', p(2.3, 1.7, 3.61), p(8.2, 1.7, 3.61), p(8.2, 0.12, 3.67), p(2.3, 0.12, 3.67))
        ball('b4523a' if i % 2 else 'f3efe4', *p(11.6, 0), 0.13, 0.13, 0.13, 6)
    for x in (-2.3, 2.3):  # staart
        buis('5c4630', (x * 0.4, 16.2, -2.6), (x, 7.0, -6.6), 0.11, 6)
    buis('5c4630', (-2.6, 7.4, -6.5), (2.6, 7.4, -6.5), 0.1, 6)


def windturbine():
    cone('c9ccce', 0, 0, 0, 3.0, 2.8, 0.4, 20)
    for i in range(8):
        a, b = i / 8, (i + 1) / 8
        cone('f0f2f2', 0, 0.3 + a * 78, 0, 2.1 - 0.95 * a, 2.1 - 0.95 * b, 78 / 8 + 0.01, 20)
    box('eceeee', 0, 79.4, -1.3, 3.1, 3.1, 8.2)
    ball('eceeee', 0, 79.4, 3.4, 1.55, 1.55, 1.9, 14)
    for i in range(3):
        a = math.radians(17 + i * 120)
        d, w = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        prof = [(1.0, 0.7, 0.7), (4, 1.5, 0.55), (10, 1.75, 0.35), (22, 1.1, 0.2), (34, 0.62, 0.1), (41, 0.16, 0.04)]
        for (r0, b0, t0), (r1, b1, t1) in zip(prof[:-1], prof[1:]):
            p = lambda r, s, z: (d[0] * r + w[0] * s, 79.4 + d[1] * r + w[1] * s, 3.4 + z)
            A = [p(r0, -b0 * 0.35, 0), p(r0, 0, t0), p(r0, b0, 0), p(r0, 0, -t0)]
            B = [p(r1, -b1 * 0.35, 0), p(r1, 0, t1), p(r1, b1, 0), p(r1, 0, -t1)]
            for k in range(4):
                m = (k + 1) % 4
                quad('f3f5f5' if r1 < 41 else 'c8372c', A[k], B[k], B[m], A[m])


def watertoren():
    stenen(4.3, 3.7, 1.6, 0, 12, 2, ('8b4a35', '8b4a35'))
    stenen(3.6, 3.2, 21, 1.6, 12, 14, ('a35c40', '9a563b', 'a8623f'))
    for y in (7, 12.5, 18):
        for i in range(12):
            a = (i + 0.5) * math.pi / 6
            r = 3.6 - 0.4 * (y - 1.6) / 21
            if i % 3 == 0:
                box('2b3a42', math.cos(a) * r * 0.965, y, math.sin(a) * r * 0.965, 0.55, 1.7, 0.55)
    cone('d9cdb2', 0, 22.4, 0, 3.4, 4.9, 1.6, 12)
    stenen(4.9, 4.9, 6.2, 24, 12, 4, ('a35c40', '9a563b'))
    cone('d9cdb2', 0, 30.1, 0, 5.1, 5.1, 0.45, 12)
    cone('47515a', 0, 30.5, 0, 5.2, 0.7, 4.4, 12)
    cone('47515a', 0, 34.9, 0, 0.8, 0.8, 1.1, 8)
    cone('47515a', 0, 36, 0, 1.0, 0, 1.0, 8)
    box('24503a', 0, 1.35, 4.05, 1.5, 2.6, 0.5)


def hoogspanningsmast():
    """Vakwerkmast; de lijn loopt langs x, de armen staan dwars (z)."""
    c = '8e979b'
    breed = lambda y: 2.9 - 2.35 * min(1, y / 27) if y < 27 else 0.55
    lagen = [0, 5, 9.5, 13.5, 17, 20, 23, 25.5, 28, 31, 34, 37]
    hoeken = lambda y: [(sx * breed(y), y, sz * breed(y)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, b in zip(lagen[:-1], lagen[1:]):
        P, Q = hoeken(a), hoeken(b)
        for i in range(4):
            j = (i + 1) % 4
            buis(c, P[i], Q[i], 0.085, 4)
            buis(c, P[i], Q[j], 0.045, 3)
            buis(c, P[j], Q[i], 0.045, 3)
            buis(c, Q[i], Q[j], 0.045, 3)
    for y, arm in ((24.5, 8.6), (30.5, 6.6)):
        for s in (-1, 1):
            punt = (0, y + 0.5, s * arm)
            for sx in (-1, 1):
                buis(c, (sx * 0.5, y, s * 0.5), punt, 0.065, 4)
                buis(c, (sx * 0.5, y + 1.9, s * 0.5), punt, 0.055, 4)
            for t in (0.33, 0.66):
                m = lambda yy: (0, yy + (punt[1] - yy) * t, s * (0.5 + (arm - 0.5) * t))
                buis(c, m(y), m(y + 1.9), 0.04, 3)
            for z in (arm, arm * 0.55):
                for k in range(6):
                    cone('5d3a2b', 0, y + 0.3 - 0.27 * k - (0 if z == arm else -0.05), s * z, 0.13, 0.05, 0.12, 8)
    buis(c, (0, 37, 0), (0, 39.5, 0), 0.06, 4)


def dier(romp, poot, kop, L, H, dik, nek, vlek=None, uier=False, wol=False):
    """Viervoeter, neus naar +z. H = schofthoogte."""
    y = H - dik * 0.55
    ball(romp, 0, y, 0, dik * 0.5, dik * 0.56, L * 0.36, 12)
    ball(romp, 0, y + dik * 0.03, L * 0.24, dik * 0.44, dik * 0.55, L * 0.2, 10)
    ball(romp, 0, y + dik * 0.04, -L * 0.25, dik * 0.47, dik * 0.54, L * 0.19, 10)
    for x in (-1, 1):
        for z in (0.27, -0.29):
            kn = (x * dik * 0.3, H * 0.3, L * z + 0.01)
            buis(poot, (x * dik * 0.28, y - dik * 0.2, L * z), kn, dik * 0.12, 7, dik * 0.065)
            buis(poot, kn, (x * dik * 0.3, 0.05, L * z), dik * 0.06, 6, dik * 0.05)
            cone(ZWART, x * dik * 0.3, 0, L * z, dik * 0.075, dik * 0.06, 0.07, 7)
    kx, ky = L * 0.37, y + dik * 0.2
    hy, hz = nek
    buis(romp, (0, ky, kx), (0, hy, hz), dik * 0.27, 9, dik * 0.15)
    r = dik * (0.17 if not wol else 0.2)
    ball(kop, 0, hy, hz + r * 0.6, r, r * 1.05, r * 1.7, 9)
    ball('caa79a' if not wol else kop, 0, hy - r * 0.35, hz + r * 2.0, r * 0.72, r * 0.62, r * 0.7, 8)
    for x in (-1, 1):
        ball(kop, x * r * 1.35, hy + r * 0.45, hz - r * 0.1, r * 0.7, r * 0.2, r * 0.32, 6)
        ball(ZWART, x * r * 0.86, hy + r * 0.25, hz + r * 0.9, r * 0.14, r * 0.14, r * 0.14, 5)
    if vlek:
        for i in range(11):
            a, z, b = rng.uniform(0.15, 2.9), rng.uniform(-0.36, 0.34) * L, rng.uniform(0.1, 0.2)
            s = math.sqrt(max(0.05, 1 - (z / (L * 0.42)) ** 2))
            ball(
                vlek,
                math.cos(a) * dik * 0.44 * s,
                y + math.sin(a) * dik * 0.5 * s,
                z,
                dik * b,
                dik * b * 0.9,
                L * b * 0.62,
                7,
            )
    if uier:
        ball('d9a79b', 0, y - dik * 0.52, -L * 0.22, dik * 0.2, dik * 0.16, dik * 0.22, 7)
    buis(romp, (0, y + dik * 0.36, -L * 0.42), (0.02, y - dik * 0.45, -L * 0.47), dik * 0.035, 5, dik * 0.02)


def koe():
    dier('ece8df', 'e3dfd5', '23201e', 2.1, 1.42, 0.78, (0.62, 1.24), '23201e', True)


def koe_bruin():
    dier('7c4a2b', '70422a', 'f0ebe0', 2.1, 1.4, 0.78, (1.36, 1.12), 'f0ebe0', True)


def schaap():
    dier('ded6c4', '2e2925', '2e2925', 1.15, 0.72, 0.52, (0.42, 0.62), None, False, True)
    for i in range(46):
        a, z = rng.uniform(-0.4, 3.5), rng.uniform(-0.42, 0.4)
        s = math.sqrt(1 - (z / 0.47) ** 2)
        ball(
            'e4ddcc' if i % 3 else 'd3cab6',
            math.cos(a) * 0.25 * s,
            0.45 + math.sin(a) * 0.27 * s,
            z,
            0.09,
            0.085,
            0.09,
            5,
        )


def paard():
    dier('6b3f24', '5b3520', '6b3f24', 2.25, 1.6, 0.7, (1.86, 1.3))
    buis('6b3f24', (0, 1.36, 0.66), (0, 1.84, 1.22), 0.25, 10, 0.13)  # zware hals
    ball('6b3f24', 0, 1.78, 1.42, 0.115, 0.13, 0.3, 10)
    ball('4a2a18', 0, 1.7, 1.66, 0.08, 0.08, 0.1, 8)
    ball('e9e2d4', 0, 1.88, 1.52, 0.03, 0.02, 0.14, 6)
    for i in range(11):
        t = i / 10
        ball('1d1613', 0, 1.5 + 0.46 * t, 0.56 + 0.62 * t, 0.045, 0.11, 0.09, 6)
    for i in range(6):
        ball('1d1613', 0, 1.36 - i * 0.16, -0.98 - 0.03 * i, 0.06, 0.13, 0.07, 6)


def balen():
    """Drie ronde strobalen."""
    for x, z, h in ((-1.0, 0, 0.1), (0.75, 0.3, -0.2), (0.1, 2.0, 0.8)):
        a = np.array([math.cos(h), 0, math.sin(h)]) * 0.62
        buis('cda95a', (x - a[0], 0.68, z - a[2]), (x + a[0], 0.68, z + a[2]), 0.68, 20)
        for k in (0.2, 0.36, 0.5):
            for s in (-1, 1):
                p = np.array([x, 0.68, z]) + a * s * 1.004
                n = 14
                w = np.array([-math.sin(h), 0, math.cos(h)])
                boog(
                    'a98540',
                    [
                        tuple(
                            p
                            + (w * math.cos(i * 2 * math.pi / n) + np.array([0, 1, 0]) * math.sin(i * 2 * math.pi / n))
                            * k
                        )
                        for i in range(n + 1)
                    ],
                    0.012,
                    3,
                )


def zacht(p, hoek=48.0):
    """Normalen die rond lopen over flauwe randen en scherp blijven bij hoeken: bollen en staven ogen rond."""
    f = flat_normals(p)
    grens = math.cos(math.radians(hoek))
    _, groep = np.unique(np.round(p, 4), axis=0, return_inverse=True)
    groep = groep.ravel()
    volg = np.argsort(groep, kind='stable')
    uit = f.copy()
    for idx in np.split(volg, np.flatnonzero(np.diff(groep[volg])) + 1):
        if len(idx) > 1:
            n = f[idx]
            som = ((n @ n.T) > grens).astype(float) @ n
            uit[idx] = som / np.maximum(np.linalg.norm(som, axis=1, keepdims=True), 1e-9)
    return uit


# mag de bouwer willekeurig in een tuin zetten: model -> (plek, gewicht)
TUIN = {'tuinset': ('garden', 0.5)}
MODELLEN = {
    'fruitstal': 'Kisten met groente en fruit', 'bloemenstal': 'Emmers met bloemen', 'stoepbord': 'Krijtbord op de stoep',
    'terras': 'Terras met twee tafels', 'terras_parasol': 'Terras met parasol', 'winkelwagens': 'Rij winkelwagens',
    'fietsuitstal': 'Fietsen voor de winkel', 'kledingrek': 'Kledingrek', 'boekenbak': 'Bak met boeken',
    'ijshoorn': 'Grote ijshoorn', 'infobord': 'Informatiebord', 'vlaggenmast': 'Vlaggenmast', 'schoolhek': 'Hek om schoolplein',
    'klimrek': 'Klimrek', 'glijbaan': 'Glijbaan', 'schommel': 'Schommel', 'wipkip': 'Wipkip', 'zandbak': 'Zandbak',
    'brandweerauto': 'Brandweerauto', 'ambulance': 'Ambulance', 'tankluifel': 'Tankstation met luifel', 'laadpaal': 'Laadpaal',
    'glascontainer': 'Glasbakken', 'molen': 'Stellingmolen', 'windturbine': 'Windturbine', 'watertoren': 'Watertoren',
    'hoogspanningsmast': 'Hoogspanningsmast', 'koe': 'Zwartbonte koe', 'koe_bruin': 'Bruine koe', 'schaap': 'Schaap',
    'paard': 'Paard', 'balen': 'Strobalen',
}  # fmt: skip


def main(namen=None, modellen=None, waar=None):
    """modellen/waar: ook te gebruiken door omgeving.py, met eigen lijst en eigen functies."""
    modellen, waar = modellen or MODELLEN, waar or globals()
    index = json.loads((D / 'index.json').read_bytes())
    cat = json.loads((D.parent / 'catalog.json').read_bytes())
    bekend = {a['id'] for a in cat['assets']}
    for k, label in modellen.items():
        if namen and k not in namen:
            continue
        waar[k]()
        p, c = np.array(V, float), np.array(C)
        V.clear()
        C.clear()
        if waar is globals():  # omgeving.py: y = 0 is het wegdek of de waterlijn, daar mag een deel onder zitten
            p[:, 1] -= min(0, p[:, 1].min())
        path = D / (k + '.glb')
        write_glb(path, [dict(name=k, pos=p, col=c, nrm=zacht(p), uv=p[:, [0, 1]], idx=np.arange(len(p)))])
        material(path)
        index[k] = dict(m=np.ptp(p, axis=0).round(2).tolist(), triangles=len(p) // 3, label=label, doubleSided=True)
        if k not in bekend:
            # 'functie': wordt geplaatst door app3d/functies.py, niet willekeurig gekozen
            plek, gewicht = TUIN.get(k, ('functie', 1))
            cat['assets'].append(dict(id=k, label=label, placement=plek, weight=gewicht, doubleSided=True))
        print(f'{k:18} {len(p) // 3:6} driehoeken  {index[k]["m"]}')
    (D / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1), 'utf-8')
    regel = lambda rijen: ',\n'.join('  ' + json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rijen)
    (D.parent / 'catalog.json').write_text(
        f'{{\n "version":{cat["version"]},\n "avoidRepeatM":{cat["avoidRepeatM"]},\n "houses":[\n{regel(cat["houses"])}\n ],\n'
        f' "assets":[\n{regel(cat["assets"])}\n ]\n}}\n',
        'utf-8',
    )


if __name__ == '__main__':
    main(sys.argv[1:])
