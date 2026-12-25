"""Modellen voor de omgeving (13.1), eigen werk: bruggen, water, spoor, sport, camping, boerderij, monumenten.
Herbouwen: python -m web3d.packs.europa.omgeving [naam ...]   Hulpfuncties en maten: zie winkels.py."""

import math
import sys

import numpy as np

from web3d.packs.europa.winkels import (
    HOUT,
    IJZER,
    LICHTHOUT,
    ROOD,
    STAAL,
    WIT,
    ZWART,
    boog,
    buis,
    dier,
    main,
    ring,
    schuin,
    wielen,
)
from web3d.packs.lario.vorm import ball, box, cone, quad, tri

rng = np.random.default_rng(131)
RUIT = '24343d'
GRANIET = ('8d8a83', '7c7a74', '9a968c', '86827a')


def huid(c, ringen):
    """Doorlopende huid over dwarsdoorsneden [[(x, y, z), ...], ...] (evenveel punten per ring)."""
    for A, B in zip(ringen[:-1], ringen[1:]):
        n = len(A)
        for i in range(n - 1):
            quad(c, A[i], A[i + 1], B[i + 1], B[i])


def kei(m, r, c, plat=1.0, n=9):
    """Ruwe zwerfkei."""
    s = rng.uniform(0.82, 1.16, (6, n))
    p = lambda i, j: (
        m[0] + r[0] * math.cos(i * 2 * math.pi / n) * math.cos((j / 5 - 0.5) * math.pi) * s[j][i % n],
        m[1] + r[1] * math.sin((j / 5 - 0.5) * math.pi) * (plat if j > 2 else 1) * s[j][0 if j in (0, 5) else i % n],
        m[2] + r[2] * math.sin(i * 2 * math.pi / n) * math.cos((j / 5 - 0.5) * math.pi) * s[j][i % n],
    )
    for j in range(5):
        for i in range(n):
            quad(c, p(i, j), p(i, j + 1), p(i + 1, j + 1), p(i + 1, j))


# ------------------------------------------------------------------ brug en water
def brugleuning():
    """Stuk van 2,5 m langs x, y = 0 is het wegdek: betonnen rand met stalen leuning. De rand loopt onder het asfalt door
    en hangt 1,2 m omlaag, zodat je vanaf de zijkant een brugdek ziet en geen grond."""
    box('9d998f', 0, -0.62, 0.02, 2.52, 1.26, 0.4)
    box('b7b3a9', 0, 0.12, 0.02, 2.52, 0.26, 0.42)
    box('9d998f', 0, -0.08, -0.5, 2.52, 0.12, 0.9)
    box('a39f95', 0, 0.26, 0.02, 2.52, 0.05, 0.5)
    for x in (-1.2, 0, 1.2):
        box('3d5a4a', x, 0.85, 0, 0.07, 1.0, 0.07)
    for y in (0.62, 0.87, 1.12):
        buis('3d5a4a', (-1.26, y, 0), (1.26, y, 0), 0.022, 6)
    buis('4b6d5a', (-1.26, 1.36, 0), (1.26, 1.36, 0), 0.04, 8)


def romp(c, L, B, H, dek, n=10, spits=2.1, spiegel=0.55):
    """Bootromp, boeg naar +z, waterlijn op y = 0."""
    ringen = []
    for i in range(n + 1):
        t = i / n
        z = -L / 2 + L * t
        w = (
            B
            / 2
            * (spiegel + (1 - spiegel) * math.sin(min(1, t * 2.2) * math.pi / 2))
            * (1 - max(0, (t - 0.45) / 0.55) ** spits)
        )
        h = H * (1 + 0.32 * max(0, t - 0.5) ** 1.5 * 2)
        ringen.append(
            [
                (-w, h, z),
                (-w * 0.88, H * 0.3, z),
                (-w * 0.45, -0.18, z),
                (w * 0.45, -0.18, z),
                (w * 0.88, H * 0.3, z),
                (w, h, z),
            ]
        )
    huid(c, ringen)
    huid(c, [ringen[0][:3], ringen[0][:2:-1]])
    for A, B_ in zip(ringen[:-1], ringen[1:]):
        quad(
            dek,
            tuple(np.add(A[0], (0.02, -H * 0.28, 0))),
            tuple(np.add(A[5], (-0.02, -H * 0.28, 0))),
            tuple(np.add(B_[5], (-0.02, -H * 0.28, 0))),
            tuple(np.add(B_[0], (0.02, -H * 0.28, 0))),
        )
    for k in (0, 5):
        boog(LICHTHOUT, [r[k] for r in ringen], 0.035, 5)


def sloep():
    romp('27435c', 5.6, 2.1, 0.62, 'b98f5c')
    box('e9e2d2', 0, 0.62, -1.9, 1.5, 0.34, 0.6)
    for z in (-1.0, 0.7):
        box('e9e2d2', 0, 0.55, z, 1.7, 0.12, 0.46)
    box('d8d4c8', 0, 0.78, -0.1, 0.5, 0.62, 0.5)
    ring(ZWART, (0, 1.14, 0.2), 0.19, 0.018, 'z', 12, 4)
    for x in (-1.0, 1.0):
        for z in (-1.4, 0.6):
            buis('e8e6de', (x, 0.35, z), (x, 0.75, z), 0.09, 8)


def roeiboot():
    romp('8a3b2c', 3.6, 1.35, 0.46, 'a97c4c')
    for z in (-0.9, 0.35):
        box(LICHTHOUT, 0, 0.36, z, 1.2, 0.05, 0.26)
    for s in (-1, 1):
        buis(LICHTHOUT, (s * 0.2, 0.42, -0.4), (s * 1.6, 0.36, 0.5), 0.022, 5)
        box(LICHTHOUT, s * 1.72, 0.34, 0.58, 0.42, 0.02, 0.14)


def zeilboot():
    romp(WIT, 6.4, 2.2, 0.7, 'c49a63')
    box('f3f1ea', 0, 0.86, 0.5, 1.25, 0.46, 2.0)
    for s in (-1, 1):
        box(RUIT, s * 0.63, 0.92, 0.5, 0.02, 0.18, 1.3)
    buis(STAAL, (0, 0.6, 0.9), (0, 8.2, 0.9), 0.05, 8, 0.03)
    buis(STAAL, (0, 1.45, 0.85), (0, 1.4, -2.1), 0.04, 6)
    for a, b in (((0, 7.9, 0.82), (0, 1.55, -2.0)), ((0, 7.0, 1.0), (0, 0.9, 3.1))):
        mast = (0, 1.55, 0.82) if a[1] > 7.5 else (0, 1.2, 1.0)
        n = 6
        for i in range(n):  # bol zeil
            t, u = i / n, (i + 1) / n
            p = lambda t, k: tuple(
                np.array(a) * (1 - t)
                + (np.array(b) * k + np.array(mast) * (1 - k)) * t
                + np.array([0.34 * math.sin(math.pi * k) * math.sin(math.pi * min(1, t * 1.1)), 0, 0])
            )
            for k in range(4):
                quad('f7f5ee', p(t, k / 4), p(t, (k + 1) / 4), p(u, (k + 1) / 4), p(u, k / 4))
    for x in (-1.0, 1.0):
        buis(STAAL, (0, 8.1, 0.9), (x, 0.7, 0.7), 0.008, 3)


def steiger():
    for i in range(17):
        box(('8d7355', '7d654a', '96795a')[i % 3], 0, 0.42, -2.0 + i * 0.25, 1.5, 0.05, 0.22)
    for x in (-0.66, 0.66):
        box('6b543c', x, 0.34, 0, 0.09, 0.12, 4.2)
        for z in (-1.9, 0, 1.9):
            buis('5e4a35', (x * 1.12, -0.9, z), (x * 1.12, 0.95 if z > 0 else 0.55, z), 0.08, 8)


def vogel(c, kop, snavel, L, nek, zwart=None):
    """Drijvende watervogel, y = 0 is de waterlijn."""
    ball(c, 0, L * 0.13, 0, L * 0.2, L * 0.19, L * 0.42, 9)
    ball(c, 0, L * 0.2, -L * 0.36, L * 0.1, L * 0.08, L * 0.2, 6)
    for s in (-1, 1):
        ball(zwart or c, s * L * 0.15, L * 0.2, -L * 0.06, L * 0.06, L * 0.12, L * 0.3, 7)
    ps = [
        (0, L * 0.2, L * 0.33),
        (0, L * 0.3 + nek * 0.4, L * 0.44),
        (0, L * 0.3 + nek * 0.8, L * 0.38),
        (0, L * 0.32 + nek, L * 0.42),
    ]
    boog(c if nek > 0.2 else kop, ps, L * 0.055, 7)
    x, y, z = ps[-1]
    ball(kop, 0, y, z + L * 0.03, L * 0.065, L * 0.06, L * 0.09, 7)
    buis(snavel, (0, y - L * 0.01, z + L * 0.09), (0, y - L * 0.03, z + L * 0.2), L * 0.03, 5, L * 0.015)


def zwaan():
    vogel('f8f7f2', 'f8f7f2', 'd9702a', 1.25, 0.5)


def eend():
    vogel('8a7a63', '1f5a43', 'd8b23c', 0.52, 0.05, '6d5f4c')


def reiger():
    for s in (-1, 1):
        buis('6b6a4e', (s * 0.05, 0, 0), (s * 0.04, 0.62, -0.05), 0.013, 5)
    ball('9aa3a9', 0, 0.76, -0.08, 0.12, 0.13, 0.3, 9)
    ball('5b636a', 0, 0.74, -0.34, 0.06, 0.06, 0.16, 6)
    boog('dfe2e1', [(0, 0.82, 0.14), (0, 1.0, 0.27), (0, 1.14, 0.18), (0, 1.32, 0.26)], 0.032, 6)
    ball('eef0ee', 0, 1.35, 0.29, 0.04, 0.04, 0.07, 6)
    ball('22272b', 0, 1.375, 0.24, 0.042, 0.018, 0.1, 5)
    buis('d9a441', (0, 1.35, 0.34), (0, 1.33, 0.52), 0.016, 5, 0.004)


# ------------------------------------------------------------------ spoor
def spoor():
    """Vijf meter enkelspoor langs z: ballast, dwarsliggers, rails."""
    for s in (-1, 1):
        quad('7a736a', (s * 1.35, 0.17, -2.51), (s * 1.35, 0.17, 2.51), (s * 2.1, -0.12, 2.51), (s * 2.1, -0.12, -2.51))
    quad('857d73', (-1.35, 0.17, -2.51), (-1.35, 0.17, 2.51), (1.35, 0.17, 2.51), (1.35, 0.17, -2.51))
    for i in range(8):
        box('a8a298', 0, 0.2, -2.19 + i * 0.625, 2.5, 0.12, 0.24)
    for s in (-1, 1):
        box('6a5144', s * 0.7525, 0.29, 0, 0.13, 0.05, 5.02)
        box('b9bcbd', s * 0.7525, 0.37, 0, 0.065, 0.12, 5.02)


def overwegvloer():
    """Vijf meter spoor gelijk met het wegdek: betonplaten met de rails erin."""
    for i in range(3):
        z = -1.67 + i * 1.67
        for x, w in ((0, 1.36), (-1.2, 0.72), (1.2, 0.72)):
            box(('8f8b84', '86827b', '97938b')[i], x, -0.03, z, w, 0.08, 1.63)
    for s_ in (-1, 1):
        box('3a3633', s_ * 0.7525, -0.045, 0, 0.13, 0.08, 5.0)
        box('c3c7c8', s_ * 0.7525, -0.028, 0, 0.065, 0.075, 5.0)


def bovenleidingpaal():
    buis('7d868a', (-3.0, 0, 0), (-3.0, 7.4, 0), 0.11, 8, 0.09)
    buis('7d868a', (-3.0, 6.9, 0), (0.4, 6.7, 0), 0.05, 6)
    buis('7d868a', (-3.0, 5.9, 0), (0.3, 5.6, 0), 0.035, 6)
    for y in (5.6, 6.6):
        buis('4a3a30', (-2.7, y, 0), (-2.35, y, 0), 0.07, 8)


def overweg():
    """Andreaskruis, lichten en open slagboom; staat rechts van de weg, kijkt naar +z."""
    buis('e9e7e0', (0, 0, 0), (0, 3.0, 0), 0.055, 8)
    for s in (-1, 1):
        a = math.radians(33 * s)
        for k in range(5):
            t = -0.5 + (k + 0.5) / 5
            x, y = t * 1.3 * math.cos(a), t * 1.3 * math.sin(a)
            dx, dy = 0.13 * math.cos(a), 0.13 * math.sin(a)
            nx, ny = -0.075 * math.sin(a), 0.075 * math.cos(a)
            z = 0.07 + 0.012 * s
            quad(
                ROOD if k in (0, 4) else 'f6f4ee',
                (x - dx - nx, 2.72 + y - dy - ny, z),
                (x + dx - nx, 2.72 + y + dy - ny, z),
                (x + dx + nx, 2.72 + y + dy + ny, z),
                (x - dx + nx, 2.72 + y - dy + ny, z),
            )
    box(ZWART, 0, 2.05, 0.05, 0.72, 0.34, 0.06)
    for x in (-0.2, 0.2):
        buis('7e1b16', (x, 2.05, 0.07), (x, 2.05, 0.13), 0.1, 12)
    box('5b6468', 0.75, 0.55, 0, 0.42, 1.1, 0.42)
    for i in range(9):  # boom staat open
        buis(
            ROOD if i % 2 else 'f6f4ee',
            (0.75 - i * 0.03, 1.0 + i * 0.52, 0),
            (0.75 - (i + 1) * 0.03, 1.0 + (i + 1) * 0.52, 0),
            0.05,
            6,
        )


# ------------------------------------------------------------------ straat en dorp
def bushokje():
    for x in (-1.7, 1.7):
        for z in (-0.6, 0.55):
            box('4b555a', x, 1.2, z, 0.07, 2.4, 0.07)
    box('4b555a', 0, 2.44, 0, 3.9, 0.1, 1.6)
    box('8fa7ad', 0, 2.51, 0, 3.7, 0.04, 1.4)
    for y in (0.12, 2.2):
        box('4b555a', 0, y, -0.6, 3.4, 0.05, 0.05)
    for i in range(3):  # glas met stip
        box('bcd3d8', -1.13 + i * 1.13, 1.16, -0.6, 1.06, 2.0, 0.015)
    for x in (-1.7, 1.7):
        box('bcd3d8', x, 1.16, -0.03, 0.015, 2.0, 1.06)
    for i in range(3):
        box(LICHTHOUT, 0, 0.48, -0.42 + i * 0.13, 2.2, 0.04, 0.1)
    for x in (-0.9, 0.9):
        box('4b555a', x, 0.23, -0.3, 0.06, 0.46, 0.3)
    box('f3f1ea', 1.1, 1.45, -0.57, 0.6, 0.85, 0.03)
    box('2f6f9a', 1.1, 1.78, -0.55, 0.5, 0.12, 0.02)


def marktkraam():
    for x in (-1.9, 1.9):
        for z, h in ((-1.1, 2.3), (1.1, 2.6)):
            buis('9aa3a8', (x, 0, z), (x, h, z), 0.03, 6)
    n = 8
    for i in range(n):
        a, b = -2.0 + i * 0.5, -1.5 + i * 0.5
        c = ('c23a2c', 'f4efe2')[i % 2]
        quad(c, (a, 2.62, 1.45), (b, 2.62, 1.45), (b, 2.32, -1.3), (a, 2.32, -1.3))
        quad(c, (a, 2.34, 1.47), (b, 2.34, 1.47), (b, 2.62, 1.45), (a, 2.62, 1.45))
    box(HOUT, 0, 0.84, 0.55, 3.8, 0.05, 1.1)
    quad('2f6b4a', (-1.9, 0.1, 1.12), (1.9, 0.1, 1.12), (1.9, 0.82, 1.12), (-1.9, 0.82, 1.12))
    for k in range(6):
        x = -1.55 + k * 0.62
        box(LICHTHOUT, x, 0.93, 0.6, 0.54, 0.13, 0.8)
        c = ('c8301f', 'e58a1c', '7aa52c', 'e2c52f', '3f7a34', 'b5743c')[k]
        for _ in range(12):
            ball(
                c,
                x + rng.uniform(-0.2, 0.2),
                1.02 + rng.uniform(0, 0.03),
                0.6 + rng.uniform(-0.32, 0.32),
                0.055,
                0.05,
                0.055,
                5,
            )


def fontein():
    cone('b9b2a2', 0, 0, 0, 2.1, 2.0, 0.55, 20)
    cone('4f8aa0', 0, 0.5, 0, 1.8, 1.8, 0.06, 20)
    cone('a8a192', 0, 0.3, 0, 0.32, 0.2, 1.25, 12)
    cone('b9b2a2', 0, 1.5, 0, 0.25, 0.95, 0.2, 18)
    cone('4f8aa0', 0, 1.68, 0, 0.85, 0.85, 0.03, 18)
    cone('a8a192', 0, 1.6, 0, 0.13, 0.08, 0.6, 10)
    for i in range(12):
        a = i * math.pi / 6
        ps = [(math.cos(a) * r, y, math.sin(a) * r) for r, y in ((0.02, 2.25), (0.3, 2.45), (0.62, 2.25), (0.85, 1.72))]
        boog('dfeef3', ps, 0.012, 4)
        b = a + 0.26
        boog(
            'dfeef3',
            [(math.cos(b) * r, y, math.sin(b) * r) for r, y in ((0.92, 1.68), (1.15, 1.4), (1.3, 0.58))],
            0.01,
            4,
        )


def standbeeld():
    box('a39d90', 0, 0.12, 0, 1.7, 0.24, 1.7)
    box('b4ae9f', 0, 0.85, 0, 1.05, 1.25, 1.05)
    box('a39d90', 0, 1.52, 0, 1.2, 0.12, 1.2)
    box('c8a24a', 0, 0.95, 0.54, 0.6, 0.36, 0.02)
    b = '4d6b5c'
    for s in (-1, 1):
        buis(b, (s * 0.13, 1.58, 0), (s * 0.12, 2.42, 0), 0.1, 8, 0.13)
        ball(b, s * 0.13, 1.62, 0.07, 0.08, 0.06, 0.16, 6)
    ball(b, 0, 2.75, 0, 0.27, 0.46, 0.19, 10)
    for i in range(10):  # jas
        a0, a1 = i * 0.628, (i + 1) * 0.628
        quad(
            b,
            (math.cos(a0) * 0.33, 1.95, math.sin(a0) * 0.27),
            (math.cos(a1) * 0.33, 1.95, math.sin(a1) * 0.27),
            (math.cos(a1) * 0.24, 2.7, math.sin(a1) * 0.17),
            (math.cos(a0) * 0.24, 2.7, math.sin(a0) * 0.17),
        )
    ball(b, 0, 3.32, 0.02, 0.13, 0.17, 0.15, 9)
    boog(b, [(-0.27, 3.02, 0), (-0.42, 2.7, 0.08), (-0.3, 2.45, 0.24)], 0.07, 7)
    boog(b, [(0.27, 3.02, 0), (0.48, 3.0, 0.2), (0.6, 3.2, 0.5)], 0.065, 7)


def wegkruis():
    box('9a948a', 0, 0.2, 0, 0.7, 0.4, 0.5)
    box('6b4a31', 0, 1.7, 0, 0.16, 2.8, 0.14)
    box('6b4a31', 0, 2.35, 0, 1.25, 0.16, 0.14)
    for s in (-1, 1):
        schuin('54402e', (0, 3.18, s * 0.1), 1.5, 0.04, 0.34, s * 24)
        ball('c8455e', s * 0.18, 0.52, 0.12, 0.11, 0.1, 0.1, 6)
        ball('4f7a3c', s * 0.18, 0.44, 0.1, 0.15, 0.08, 0.13, 6)


def kapelletje():
    box('e9dfc8', 0, 1.1, 0, 1.7, 2.2, 1.5)
    box('8f897d', 0, 0.12, 0.1, 2.0, 0.24, 1.9)
    box('3a2c22', 0, 1.15, 0.76, 0.85, 1.6, 0.03)
    for i in range(5):
        box('6b5a45', -0.3 + i * 0.15, 1.1, 0.79, 0.025, 1.5, 0.02)
    ball('d9c79c', 0, 1.35, 0.79, 0.1, 0.3, 0.05, 7)
    for s in (-1, 1):
        schuin('9e4830', (s * 0, 2.55, s * 0.45), 2.1, 0.07, 1.25, s * 36)
        tri('e9dfc8', (s * 0.85, 2.2, -0.75), (s * 0.85, 2.2, 0.75), (s * 0.85, 2.78, 0))
    buis(IJZER, (0, 2.85, 0), (0, 3.45, 0), 0.02, 5)
    buis(IJZER, (-0.15, 3.25, 0), (0.15, 3.25, 0), 0.02, 5)


def hunebed():
    """Twee rijen draagstenen met dekstenen erop, zoals D27: 7 m lang."""
    k = 0
    for i in range(4):
        z = -2.7 + i * 1.8
        for s in (-1, 1):
            kei(
                (s * 1.15 + rng.uniform(-0.1, 0.1), 0.55, z + rng.uniform(-0.15, 0.15)),
                (0.5, 0.85, 0.75),
                GRANIET[k % 4],
            )
            k += 1
    for i in range(4):
        kei(
            (rng.uniform(-0.15, 0.15), 1.68 + rng.uniform(-0.08, 0.1), -2.65 + i * 1.77),
            (1.85, 0.5, 0.95),
            GRANIET[(k + i) % 4],
            0.85,
            11,
        )
    for z in (-3.7, 3.7):
        kei((0.1, 0.45, z), (0.8, 0.7, 0.42), GRANIET[k % 4])
    for _ in range(6):
        a = rng.uniform(0, 6.28)
        kei((math.cos(a) * 3.0, 0.1, math.sin(a) * 4.6), (0.35, 0.3, 0.4), GRANIET[int(rng.integers(4))])


def grafkruisen():
    """Het oude deel van de begraafplaats: stenen kruisen, een zuil en een smeedijzeren hekje, twee rijen van vier."""
    for j, z in enumerate((-1.6, 1.4)):
        for i in range(4):
            x = -2.7 + i * 1.8
            c = GRANIET[(i * 2 + j) % 4]
            soort = (i + 2 * j) % 4
            box(c, x, 0.15, z - 0.8, 0.8, 0.3, 0.45)
            if soort == 0:  # latijns kruis
                box(c, x, 0.85, z - 0.8, 0.17, 1.1, 0.13)
                box(c, x, 1.08, z - 0.8, 0.62, 0.17, 0.13)
            elif soort == 1:  # afgebroken zuil
                buis(c, (x, 0.3, z - 0.8), (x, 1.35, z - 0.8), 0.17, 10, 0.14)
                buis(c, (x, 0.3, z - 0.8), (x, 0.42, z - 0.8), 0.24, 10)
            elif soort == 2:  # spitse steen
                box(c, x, 0.75, z - 0.8, 0.62, 0.9, 0.14)
                cone(c, x, 1.2, z - 0.8, 0.42, 0.0, 0.34, 4)
            else:  # keltisch kruis
                box(c, x, 0.85, z - 0.8, 0.16, 1.1, 0.12)
                box(c, x, 1.12, z - 0.8, 0.56, 0.16, 0.12)
                ring(c, (x, 1.12, z - 0.8), 0.22, 0.04, 'z')
            box('6d6456', x, 0.05, z + 0.2, 0.8, 0.1, 1.5)
            if i % 2:
                for sx in (-0.45, 0.45):
                    for q in range(5):
                        buis(IJZER, (x + sx, 0, z - 0.5 + q * 0.36), (x + sx, 0.42, z - 0.5 + q * 0.36), 0.012, 4)
                    buis(IJZER, (x + sx, 0.34, z - 0.5), (x + sx, 0.34, z + 0.94), 0.012, 4)


def poort():
    """Toegangspoort: twee gemetselde zuilen met een smeedijzeren hek dat openstaat."""
    for s in (-1, 1):
        x = s * 1.75
        box('8a4a36', x, 1.05, 0, 0.55, 2.1, 0.55)
        box('cfcabd', x, 2.16, 0, 0.72, 0.14, 0.72)
        cone("cfcabd", x, 2.23, 0, 0.5, 0.0, 0.35, 4)
        for k in range(6):
            q = 0.18 + k * 0.24
            p = (x - s * (0.3 + q * 0.35), 0, 0.28 + q)
            buis(IJZER, (p[0], 0.12, p[2]), (p[0], 1.5 + 0.25 * math.sin(k / 5 * math.pi), p[2]), 0.016, 5)
        for y in (0.2, 1.35):
            buis(IJZER, (x - s * 0.3, y, 0.28), (x - s * 0.86, y, 1.72), 0.02, 5)


def grafstenen():
    """Twee rijen van vier graven."""
    for j, z in enumerate((-1.6, 1.4)):
        for i in range(4):
            x = -2.7 + i * 1.8
            c = GRANIET[(i + j) % 4] if (i + j) % 3 else '4a4d50'
            h = 0.75 + 0.2 * ((i * 3 + j) % 3)
            box(c, x, h / 2, z - 0.8, 0.75, h, 0.13)
            if i % 2:
                ball(c, x, h, z - 0.8, 0.375, 0.22, 0.065, 10)
            box('c9c5ba', x, h * 0.62, z - 0.73, 0.5, 0.28, 0.01)
            box('a9a496', x, 0.07, z + 0.1, 0.85, 0.14, 1.7)
            box('6d6456', x, 0.15, z + 0.1, 0.7, 0.02, 1.5)
            for k in range(5):
                ball(
                    ('c8455e', 'f0d36a', 'f4f1ea', '7a4fb0')[(k + i) % 4],
                    x - 0.2 + 0.1 * k,
                    0.24,
                    z + 0.1 + 0.25 * math.sin(k * 2),
                    0.07,
                    0.07,
                    0.07,
                    5,
                )


def uitkijktoren():
    h = 13.0
    for sx in (-1, 1):
        for sz in (-1, 1):
            buis('7b5b3c', (sx * 2.0, 0, sz * 2.0), (sx * 1.3, h, sz * 1.3), 0.14, 6)
    for k in range(5):
        y = h * (k + 1) / 5
        r = 2.0 - 0.7 * y / h
        for s in (-1, 1):
            buis('6b4e33', (-r, y, s * r), (r, y, s * r), 0.09, 5)
            buis('6b4e33', (s * r, y, -r), (s * r, y, r), 0.09, 5)
            r0 = 2.0 - 0.7 * (y - h / 5) / h
            buis('6b4e33', (-r0, y - h / 5, s * r0), (r, y, s * r), 0.05, 4)
            buis('6b4e33', (s * r0, y - h / 5, -r0), (s * r, y, r), 0.05, 4)
        for i in range(9):  # trap
            t = i / 9
            s = -1 if k % 2 else 1
            box(
                '9a7a52',
                s * (-r + 0.3 + (2 * r - 0.6) * t),
                y - h / 5 + h / 5 * t,
                (0.5 if k % 2 else -0.5),
                0.3,
                0.06,
                0.85,
            )
        if k < 4:
            box('9a7a52', 0, y, 0, 2 * r - 0.2, 0.08, 2 * r - 0.2) if k % 2 else None
    box('9a7a52', 0, h, 0, 4.2, 0.14, 4.2)
    for s in (-1, 1):
        for y in (0.5, 1.05):
            buis('7b5b3c', (-2.05, h + y, s * 2.05), (2.05, h + y, s * 2.05), 0.05, 5)
            buis('7b5b3c', (s * 2.05, h + y, -2.05), (s * 2.05, h + y, 2.05), 0.05, 5)
        for x in (-2.05, 2.05):
            buis('7b5b3c', (x, h, s * 2.05), (x, h + 2.4, s * 2.05), 0.08, 6)
    cone('5a4632', 0, h + 2.4, 0, 3.3, 0.1, 1.5, 4)


def zendmast():
    buis('b9bdbf', (0, 0, 0), (0, 32, 0), 0.42, 12, 0.2)
    for y in (27.5, 30.5):
        for i in range(3):
            a = i * 2.094
            box('e6e8e8', math.cos(a) * 0.62, y, math.sin(a) * 0.62, 0.3, 2.0, 0.3)
            buis('8f9699', (0, y, 0), (math.cos(a) * 0.55, y, math.sin(a) * 0.55), 0.04, 5)
    for y in (22, 24.4):
        buis('e6e8e8', (0.25, y, 0.1), (0.62, y, 0.25), 0.55, 14)
    box('8f9699', 1.6, 1.1, 0.4, 1.3, 2.2, 1.0)


def hoogzit():
    """Jachthut op palen, zoals langs elk Duits bos."""
    for sx in (-1, 1):
        for sz in (-1, 1):
            buis('6b5138', (sx * 0.95, 0, sz * 0.9), (sx * 0.6, 3.1, sz * 0.6), 0.075, 6)
    box('7d5f40', 0, 3.1, 0, 1.6, 0.08, 1.6)
    for s in (-1, 1):
        box('86684a', s * 0.76, 3.6, 0, 0.05, 0.95, 1.5)
        box('86684a', 0, 3.6, s * 0.76, 1.5, 0.95, 0.05)
        for x in (-0.72, 0.72):
            box('6b5138', x, 4.2, s * 0.72, 0.07, 0.75, 0.07)
    schuin('4d5a48', (0, 4.72, 0), 2.0, 0.06, 2.1, 9)
    for s in (-0.25, 0.25):
        buis('6b5138', (s, 0, 1.9), (s, 3.15, 0.8), 0.04, 5)
    for i in range(9):
        t = (i + 0.5) / 9
        buis('6b5138', (-0.25, 3.15 * t, 1.9 - 1.1 * t), (0.25, 3.15 * t, 1.9 - 1.1 * t), 0.03, 5)


def wegwijzer():
    """Fietswegwijzer met rood-witte armen."""
    buis('e4e4de', (0, 0, 0), (0, 2.75, 0), 0.045, 8)
    for i, (h, s) in enumerate(((2.55, 1), (2.32, -1), (2.09, 1))):
        a = 0.35 * i - 0.3
        c, d = math.cos(a) * s, math.sin(a)
        p = lambda r, y, o: (c * r - d * o, h + y, d * r + c * o)
        for o in (0.022, -0.022):
            quad('f7f5ef', p(0.05, -0.09, o), p(0.95, -0.09, o), p(0.95, 0.09, o), p(0.05, 0.09, o))
            tri('c23a2c', p(0.95, -0.09, o), p(1.08, 0, o), p(0.95, 0.09, o))
            for k, w in enumerate((0.28, 0.5)):
                quad(
                    'c23a2c',
                    p(0.32, 0.035 - k * 0.075, o * 1.15),
                    p(0.32 + w, 0.035 - k * 0.075, o * 1.15),
                    p(0.32 + w, 0.055 - k * 0.075, o * 1.15),
                    p(0.32, 0.055 - k * 0.075, o * 1.15),
                )


def paaltje():
    cone('b3271f', 0, 0, 0, 0.075, 0.07, 0.62, 10)
    cone('f6f4ee', 0, 0.62, 0, 0.072, 0.07, 0.16, 10)
    cone('b3271f', 0, 0.78, 0, 0.07, 0.03, 0.09, 10)


def weidehek():
    for x in (-1.75, 1.75):
        buis('6b543c', (x, 0, 0), (x, 1.35, 0), 0.09, 8)
    for y in (0.3, 0.52, 0.74, 0.96, 1.18):
        buis('a9b0b3', (-1.65, y, 0), (1.65, y, 0), 0.022, 6)
    for x in (-1.65, 0, 1.65):
        buis('a9b0b3', (x, 0.28, 0), (x, 1.2, 0), 0.022, 6)
    buis('a9b0b3', (-1.65, 0.3, 0), (1.65, 1.18, 0), 0.016, 5)


def waterpomp():
    box('8f897d', 0, 0.08, 0.15, 1.0, 0.16, 1.2)
    cone('2b4a3c', 0, 0.16, 0, 0.12, 0.1, 1.15, 10)
    ball('2b4a3c', 0, 1.36, 0, 0.13, 0.11, 0.13, 10)
    boog('2b4a3c', [(0, 0.95, 0.08), (0, 0.97, 0.32), (0, 0.85, 0.36)], 0.035, 7)
    boog('2b4a3c', [(0, 1.32, -0.05), (0, 1.45, -0.32), (0, 0.85, -0.5)], 0.022, 6)


def bijenkasten():
    for i, c in enumerate(('d9b23c', '6f9ab0', 'e8e2d2', '8fae6a')):
        x = -1.35 + i * 0.9
        for s in (-0.17, 0.17):
            box('6b543c', x + s, 0.12, 0, 0.06, 0.24, 0.4)
        for k in range(2 + i % 2):
            box(c, x, 0.37 + k * 0.26, 0, 0.5, 0.245, 0.46)
        box('5b6468', x, 0.27 + (2 + i % 2) * 0.26, 0, 0.56, 0.06, 0.52)
        box('3a2c22', x, 0.28, 0.232, 0.28, 0.025, 0.01)


# ------------------------------------------------------------------ sport en vrije tijd
def voetbaldoel():
    w, h, d = 3.66, 2.44, 1.7
    for s in (-1, 1):
        buis('f7f6f1', (s * w, 0, 0), (s * w, h, 0), 0.06, 8)
        buis('cfd3d2', (s * w, h, 0), (s * w, h * 0.92, -0.8), 0.025, 5)
        buis('cfd3d2', (s * w, h * 0.92, -0.8), (s * w, 0, -d), 0.025, 5)
    buis('f7f6f1', (-w, h, 0), (w, h, 0), 0.06, 8)
    buis('cfd3d2', (-w, 0, -d), (w, 0, -d), 0.025, 5)
    for i in range(25):  # net
        x = -w + i * w / 12
        boog('e9ebe8', [(x, h, 0), (x, h * 0.92, -0.8), (x, 0, -d)], 0.006, 3)
    for k in range(9):
        y = k * 0.28
        z = -d + (d - 0.8) * y / (h * 0.92)
        buis('e9ebe8', (-w, y, z), (w, y, z), 0.006, 3)


def tennisnet():
    for s in (-1, 1):
        buis('3d5a4a', (s * 5.5, 0, 0), (s * 5.5, 1.1, 0), 0.05, 8)
    for i in range(45):
        x = -5.5 + i * 0.25
        buis('2b3236', (x, 0.05, 0), (x, 1.0, 0), 0.006, 3)
    for y in (0.2, 0.4, 0.6, 0.8):
        buis('2b3236', (-5.5, y, 0), (5.5, y, 0), 0.006, 3)
    box('f4f2ea', 0, 1.02, 0, 11, 0.07, 0.03)


def basket():
    boog('5b6468', [(0, 0, -1.1), (0, 2.9, -1.1), (0, 3.3, -0.1)], 0.07, 8)
    box('f4f2ea', 0, 3.45, 0, 1.8, 1.05, 0.04)
    for x, y, w, h in ((0, 3.2, 0.6, 0.04), (0, 3.6, 0.6, 0.04), (-0.3, 3.4, 0.04, 0.44), (0.3, 3.4, 0.04, 0.44)):
        box('c23a2c', x, y, 0.025, w, h, 0.01)
    n = 14
    for i in range(n):
        a, b = i * 2 * math.pi / n, (i + 1) * 2 * math.pi / n
        p = lambda a, r, y: (math.cos(a) * r, y, 0.32 + math.sin(a) * r)
        buis('d8591f', p(a, 0.23, 3.05), p(b, 0.23, 3.05), 0.014, 5)
        buis('f4f2ea', p(a, 0.23, 3.05), p(b, 0.13, 2.65), 0.005, 3)


def tent():
    for s in (-1, 1):
        quad('d8752b', (s * 1.3, 0, -1.7), (s * 1.3, 0, 1.5), (0, 1.5, 1.1), (0, 1.5, -1.4))
        tri('e9a23c', (0, 0, 1.5), (s * 1.3, 0, 1.5), (0, 1.5, 1.1))
        tri('c9661f', (-1.3, 0, -1.7), (1.3, 0, -1.7), (0, 1.5, -1.4))
        for z in (-1.7, 1.5):
            buis('e9e7e0', (s * 1.3, 0.35, z), (s * 1.9, 0, z * 1.15), 0.008, 3)
    tri('3a2c22', (-0.35, 0, 1.52), (0.35, 0, 1.52), (0, 1.15, 1.22))


def bakwagen(c, L, B, H, y0, strepen=()):
    """Afgeronde bak langs z (caravan, camper)."""
    r = 0.32
    prof = []
    for zc, yc, a0 in (
        (L / 2 - r, y0 + H - r, 0),
        (-L / 2 + r, y0 + H - r, 90),
        (-L / 2 + r, y0 + r, 180),
        (L / 2 - r, y0 + r, 270),
    ):
        for k in range(4):
            a = math.radians(a0 + k * 30)
            prof.append((yc + math.sin(a) * r, zc + math.cos(a) * r))
    for i in range(len(prof)):
        (a, b), (e, f) = prof[i], prof[(i + 1) % len(prof)]
        quad(c, (-B / 2, a, b), (B / 2, a, b), (B / 2, e, f), (-B / 2, e, f))
        for s in (-1, 1):
            tri(c, (s * B / 2, y0 + H / 2, 0), (s * B / 2, a, b), (s * B / 2, e, f))
    for y, h, k in strepen:
        for s in (-1, 1):
            box(k, s * (B / 2 + 0.004), y, 0, 0.012, h, L - 0.45)


def caravan():
    bakwagen('f4f2ea', 4.6, 2.1, 1.95, 0.5, ((0.95, 0.12, '3f7fa3'),))
    for s in (-1, 1):
        for z in (-1.2, 0.9):
            box(RUIT, s * 1.058, 1.72, z, 0.02, 0.5, 0.9)
    box('dcdad0', 1.062, 1.35, -0.15, 0.02, 1.55, 0.62)
    box(RUIT, 0, 1.75, 2.29, 1.5, 0.55, 0.04)
    wielen(0.92, (-0.2,), 0.32, 0.2)
    for s in (-1, 1):
        buis(IJZER, (s * 0.6, 0.5, 2.1), (0, 0.48, 3.3), 0.04, 6)
    buis(IJZER, (0, 0, 3.1), (0, 0.6, 3.1), 0.03, 6)


def camper():
    bakwagen('f4f2ea', 4.3, 2.15, 2.1, 0.55, ((1.0, 0.14, 'b8732e'), (1.18, 0.05, '4a4d50')))
    box('f4f2ea', 0, 1.0, 2.55, 2.0, 0.9, 1.3)
    box(RUIT, 0, 1.75, 2.45, 1.85, 0.75, 0.9)
    box('f4f2ea', 0, 2.35, 2.35, 2.1, 0.55, 1.2)
    box(ZWART, 0, 0.68, 3.22, 2.0, 0.3, 0.08)
    for s in (-1, 1):
        box('f7f3d8', s * 0.75, 1.0, 3.21, 0.3, 0.18, 0.03)
        box(RUIT, s * 1.085, 1.95, -0.9, 0.02, 0.5, 1.0)
    wielen(0.92, (2.35, -1.2), 0.35, 0.22)
    schuin('d8a24a', (1.75, 2.35, -0.3), 1.35, 0.03, 2.4, 0)


# ------------------------------------------------------------------ boerderij
def trekker(kleur='2f7a35', velg='e2c02c'):
    box(kleur, 0, 1.15, 0.95, 0.72, 0.62, 1.75)
    box(ZWART, 0, 1.12, 1.84, 0.62, 0.5, 0.05)
    for s in (-1, 1):
        box('f7f3d8', s * 0.24, 1.3, 1.86, 0.14, 0.12, 0.03)
    box('3a3f42', 0, 0.8, 0.1, 0.55, 0.42, 3.0)
    box(kleur, 0, 2.62, -0.75, 1.45, 0.1, 1.5)
    for sx in (-1, 1):
        for z, zt in ((0.0, -0.1), (-1.45, -1.4)):
            buis(ZWART, (sx * 0.62, 1.2, z), (sx * 0.62, 2.6, zt), 0.04, 6)
        quad(
            '8fb3bd',
            (sx * 0.63, 1.35, -1.4),
            (sx * 0.63, 1.35, -0.05),
            (sx * 0.63, 2.55, -0.12),
            (sx * 0.63, 2.55, -1.36),
        )
        for k in range(6):  # spatbord
            a, b = math.radians(20 + k * 25), math.radians(45 + k * 25)
            p = lambda a, x: (sx * x, 0.85 + math.sin(a) * 0.98, -0.95 + math.cos(a) * 0.98)
            quad(kleur, p(a, 0.62), p(a, 1.12), p(b, 1.12), p(b, 0.62))
    quad('8fb3bd', (-0.6, 1.5, -0.02), (0.6, 1.5, -0.02), (0.6, 2.55, -0.1), (-0.6, 2.55, -0.1))
    box('2b2f31', 0, 1.35, -1.05, 0.5, 0.12, 0.5)
    box('2b2f31', 0, 1.7, -1.3, 0.5, 0.6, 0.1)
    buis(IJZER, (0.42, 1.4, 1.1), (0.42, 2.45, 1.1), 0.04, 7)
    for s in (-1, 1):
        for z, r, b, x in ((-0.95, 0.85, 0.46, 0.88), (1.35, 0.52, 0.32, 0.8)):
            buis(ZWART, (s * (x - b / 2), r, z), (s * (x + b / 2), r, z), r, 20)
            buis(velg, (s * (x - b / 2 - 0.01), r, z), (s * (x + b / 2 + 0.01), r, z), r * 0.55, 12)
            for i in range(18):  # noppen
                a = i * math.pi / 9
                box(ZWART, s * x, r + math.sin(a) * r, z + math.cos(a) * r, b, 0.09, 0.09)


def silo():
    for x, h, r in ((-2.1, 11, 1.7), (2.1, 9, 1.7)):
        for k in range(int(h)):
            cone('b9c0c2' if k % 2 else 'adb5b8', x, 0.2 + k, 0, r, r, 1.0, 18)
        cone('9aa3a6', x, 0.2 + int(h), 0, r + 0.05, 0.25, 1.1, 18)
        for s in (-0.22, 0.22):
            buis(STAAL, (x + s, 0.3, r + 0.1), (x + s, h, r + 0.1), 0.025, 5)
        for k in range(int(h / 0.4)):
            buis(STAAL, (x - 0.22, 0.5 + k * 0.4, r + 0.1), (x + 0.22, 0.5 + k * 0.4, r + 0.1), 0.015, 4)
    buis('9aa3a6', (-2.1, 11.9, 0), (2.1, 10.1, 0), 0.16, 8)


def kas():
    """Kasdeel van 3,2 × 4 m; de bouwer legt ze tegen elkaar binnen de plattegrond."""
    for x in (-1.6, 1.6):
        for z in (-2.0, 2.0):
            box('dfe5e5', x, 1.75, z, 0.07, 3.5, 0.07)
        box('dfe5e5', x, 3.5, 0, 0.09, 0.09, 4.0)
    buis('dfe5e5', (0, 4.25, -2.0), (0, 4.25, 2.0), 0.04, 5)
    for i in range(5):
        z = -2.0 + i
        for s in (-1, 1):
            buis('dfe5e5', (s * 1.6, 3.52, z), (0, 4.25, z), 0.018, 4)
    for s in (-1, 1):
        quad('a9cdd0', (s * 1.58, 3.5, -2.0), (s * 1.58, 3.5, 2.0), (0, 4.22, 2.0), (0, 4.22, -2.0))
        quad('b9d8d8', (s * 1.59, 0.45, -2.0), (s * 1.59, 0.45, 2.0), (s * 1.59, 3.48, 2.0), (s * 1.59, 3.48, -2.0))
        quad('b9d8d8', (-1.6, 0.45, s * 1.99), (1.6, 0.45, s * 1.99), (1.6, 3.48, s * 1.99), (-1.6, 3.48, s * 1.99))
        tri('b9d8d8', (-1.6, 3.48, s * 1.99), (1.6, 3.48, s * 1.99), (0, 4.2, s * 1.99))
        box('b7b3a9', s * 1.6, 0.22, 0, 0.12, 0.44, 4.0)
        box('b7b3a9', 0, 0.22, s * 2.0, 3.2, 0.44, 0.12)
        for x in (-0.8, 0, 0.8):
            box('dfe5e5', x, 1.95, s * 2.0, 0.035, 3.05, 0.035)
        for z in (-1, 0, 1):
            box('dfe5e5', s * 1.6, 1.95, z, 0.035, 3.05, 0.035)


def ooievaarsnest():
    buis('8a7a63', (0, 0, 0), (0, 8.2, 0), 0.13, 8, 0.1)
    cone('5e4a35', 0, 8.1, 0, 0.75, 0.75, 0.1, 14)
    for i in range(46):
        a, r = i * 2.4, 0.45 + 0.3 * rng.random()
        x, z, y = math.cos(a) * r, math.sin(a) * r, 8.25 + rng.uniform(0, 0.4)
        buis(
            ('6b5138', '7d654a')[i % 2],
            (x, y, z),
            (x + rng.uniform(-0.6, 0.6), y + rng.uniform(-0.1, 0.12), z + rng.uniform(-0.6, 0.6)),
            0.02,
            3,
        )
    for s in (-1, 1):
        buis('c8452f', (0.1 + s * 0.05, 8.6, 0), (0.1 + s * 0.04, 9.25, 0), 0.016, 5)
    ball('f7f6f0', 0.1, 9.42, 0, 0.15, 0.17, 0.32, 9)
    ball('22272b', 0.1, 9.4, -0.3, 0.09, 0.08, 0.22, 6)
    boog('f7f6f0', [(0.1, 9.5, 0.22), (0.1, 9.78, 0.36), (0.1, 9.98, 0.32)], 0.045, 6)
    ball('f7f6f0', 0.1, 10.02, 0.36, 0.06, 0.055, 0.08, 7)
    buis('c8452f', (0.1, 10.02, 0.42), (0.1, 9.94, 0.75), 0.022, 5, 0.006)


def ree():
    dier('9a6a3f', '8a5d36', '8f6239', 1.15, 0.72, 0.34, (1.12, 0.62))
    for s in (-1, 1):
        boog('5a4330', [(s * 0.05, 1.17, 0.6), (s * 0.09, 1.3, 0.56), (s * 0.08, 1.42, 0.6)], 0.012, 4)
    ball('f1ece0', 0, 0.55, -0.44, 0.08, 0.09, 0.05, 6)


# ------------------------------------------------------------------ tuin
def trampoline():
    n = 18
    for i in range(n):
        a, b = i * 2 * math.pi / n, (i + 1) * 2 * math.pi / n
        p = lambda a, r, y: (math.cos(a) * r, y, math.sin(a) * r)
        tri(ZWART, (0, 0.78, 0), p(b, 1.3, 0.8), p(a, 1.3, 0.8))
        quad('2f8f56', p(a, 1.3, 0.82), p(b, 1.3, 0.82), p(b, 1.55, 0.8), p(a, 1.55, 0.8))
        quad('2f8f56', p(a, 1.55, 0.7), p(b, 1.55, 0.7), p(b, 1.55, 0.8), p(a, 1.55, 0.8))
        buis('2b3236', p(a, 1.5, 2.4), p(b, 1.5, 2.4), 0.012, 3)
        if i % 3 == 0:
            buis(STAAL, p(a, 1.55, 0), p(a, 1.52, 2.45), 0.022, 5)
        for y in (1.1, 1.5, 1.95):
            buis('2b3236', p(a, 1.5, y), p(b, 1.5, y), 0.004, 3)


def tuinschuur():
    box('8a6a48', 0, 1.05, 0, 2.4, 2.1, 2.0)
    for i in range(13):
        box('75583b', 0, 0.12 + i * 0.165, 1.005, 2.42, 0.02, 0.02)
    box('5f7a68', -0.4, 0.95, 1.02, 0.85, 1.85, 0.05)
    box(RUIT, 0.65, 1.3, 1.02, 0.6, 0.55, 0.04)
    for s in (-1, 1):
        box(WIT, 0.65 + s * 0.32, 1.3, 1.04, 0.05, 0.62, 0.04)
        schuin('3f4447', (0, 2.42, s * 0.55), 2.7, 0.06, 1.35, s * 27)
        tri('8a6a48', (s * 1.2, 2.1, -1.0), (s * 1.2, 2.1, 1.0), (s * 1.2, 2.7, 0))


def zwembad():
    cone('3f7fa3', 0, 0, 0, 1.75, 1.8, 0.72, 20)
    cone('dfe8ea', 0, 0.66, 0, 1.86, 1.86, 0.09, 20)
    cone('5fb4d0', 0, 0.68, 0, 1.68, 1.68, 0.085, 20)
    for s in (-0.22, 0.22):
        boog(STAAL, [(s, 0, 2.15), (s, 1.15, 1.85), (s, 0.3, 1.45)], 0.02, 5)
    ring('e2543a', (0.4, 0.82, -0.3), 0.32, 0.09, 'z', 14, 6)


def wasmolen():
    buis(STAAL, (0, 0, 0), (0, 2.0, 0), 0.028, 8)
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        buis(STAAL, (0, 1.35, 0), (math.cos(a) * 1.35, 1.95, math.sin(a) * 1.35), 0.014, 5)
    for r in (0.6, 0.95, 1.3):
        ps = [
            (math.cos(k * math.pi / 2 + 0.4) * r, 1.35 + 0.6 * r / 1.35, math.sin(k * math.pi / 2 + 0.4) * r)
            for k in range(5)
        ]
        boog('e9ebe8', ps, 0.004, 3)
        for k in range(4):
            p, q = np.array(ps[k]), np.array(ps[k + 1])
            for i in range(2):
                a, b = p + (q - p) * (0.12 + i * 0.42), p + (q - p) * (0.44 + i * 0.42)
                h = rng.uniform(0.45, 0.8)
                quad(
                    ('f6f4ee', '6f9ab0', 'd98a6a', '49705b', 'e2c52f')[int(rng.integers(5))],
                    tuple(a - [0, h, 0]),
                    tuple(b - [0, h, 0]),
                    tuple(b),
                    tuple(a),
                )


def tuinset():
    box(LICHTHOUT, 0, 0.73, 0, 1.6, 0.05, 0.85)
    for x in (-0.7, 0.7):
        for z in (-0.34, 0.34):
            box(LICHTHOUT, x, 0.36, z, 0.07, 0.72, 0.07)
    for s in (-1, 1):
        for x in (-0.42, 0.42):
            box('6f7d72', x, 0.45, s * 0.78, 0.48, 0.06, 0.46)
            box('6f7d72', x, 0.75, s * 0.99, 0.48, 0.55, 0.05)
            for a in (-0.2, 0.2):
                for b in (0.6, 0.97):
                    box('4b555a', x + a, 0.22, s * b, 0.035, 0.44, 0.035)
    cone('b9673f', 0.1, 0.76, 0, 0.08, 0.11, 0.14, 10)
    ball('57934a', 0.1, 0.98, 0, 0.14, 0.13, 0.14, 7)


MODELLEN = {
    'brugleuning': 'Brugleuning', 'sloep': 'Sloep', 'roeiboot': 'Roeiboot', 'zeilboot': 'Zeilboot', 'steiger': 'Steiger',
    'zwaan': 'Zwaan', 'eend': 'Eend', 'reiger': 'Reiger', 'spoor': 'Stuk spoor', 'bovenleidingpaal': 'Paal met bovenleiding',
    'overweg': 'Spoorwegovergang',
    'overwegvloer': 'Vloer van een overweg', 'bushokje': 'Bushokje', 'marktkraam': 'Marktkraam', 'fontein': 'Fontein',
    'standbeeld': 'Standbeeld', 'wegkruis': 'Wegkruis', 'kapelletje': 'Kapelletje', 'hunebed': 'Hunebed',
    'grafkruisen': 'Graven (oud deel)',
    'poort': 'Poort',
    'grafstenen': 'Graven', 'uitkijktoren': 'Uitkijktoren', 'zendmast': 'Zendmast', 'hoogzit': 'Jachthut op palen',
    'wegwijzer': 'Fietswegwijzer', 'paaltje': 'Paaltje', 'weidehek': 'Weidehek', 'waterpomp': 'Dorpspomp',
    'bijenkasten': 'Bijenkasten', 'voetbaldoel': 'Voetbaldoel', 'tennisnet': 'Tennisnet', 'basket': 'Basketbalpaal',
    'tent': 'Tent', 'caravan': 'Caravan', 'camper': 'Camper', 'trekker': 'Trekker', 'silo': 'Silo', 'kas': 'Kasdeel',
    'ooievaarsnest': 'Ooievaarsnest', 'ree': 'Ree', 'trampoline': 'Trampoline', 'tuinschuur': 'Tuinschuur',
    'zwembad': 'Opzetzwembad', 'wasmolen': 'Droogmolen met was', 'tuinset': 'Tuintafel met stoelen',
}  # fmt: skip

if __name__ == '__main__':
    main(sys.argv[1:], MODELLEN, globals())
