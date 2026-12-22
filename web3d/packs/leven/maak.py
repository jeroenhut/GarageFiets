"""Mensen, fietsers, honden en voertuigen die bewegen (13.1), eigen werk. Herbouwen: python -m web3d.packs.leven.maak

Elk model bestaat uit delen. `lijf` staat op zijn plek (voorkant +z, voeten op y = 0); de andere delen hebben hun
draaipunt in de oorsprong. Waar ze horen staat in soorten.json (`plek`), en web3d/leven.js beweegt ze:
  loper: dij, scheen, arm   fietser: dij, scheen, crank, wiel   voertuig: alleen lijf"""

import json
import math
from pathlib import Path

import numpy as np

from app3d.glb import write_glb
from web3d.packs.europa import omgeving, winkels
from web3d.packs.europa.winkels import IJZER, STAAL, ZWART, boog, buis, ring, wielen, zacht
from web3d.packs.lario.geometry import material
from web3d.packs.lario.vorm import C, V, ball, box, quad, tri

D = Path(__file__).parent
RUIT = '1f2d36'
soorten = {}
delen = []


def deel(naam):
    p = np.array(V, float)
    delen.append(dict(name=naam, pos=p, col=np.array(C), nrm=zacht(p, 62), uv=p[:, [0, 1]], idx=np.arange(len(p))))
    V.clear()
    C.clear()


def klaar(naam, soort, **gegevens):
    write_glb(D / (naam + '.glb'), delen)
    material(D / (naam + '.glb'))
    soorten[naam] = dict(soort=soort, driehoeken=sum(len(d['pos']) // 3 for d in delen), **gegevens)
    delen.clear()


def ringband(c, lagen, n=12):
    """Gesloten vorm uit ellipsen: [(y, z, halve breedte, halve diepte), ...] van onder naar boven."""
    p = lambda k, i: (
        lagen[k][2] * math.cos(i * 2 * math.pi / n),
        lagen[k][0],
        lagen[k][1] + lagen[k][3] * math.sin(i * 2 * math.pi / n),
    )
    for k in range(len(lagen) - 1):
        for i in range(n):
            quad(c if isinstance(c, str) else c[k], p(k, i), p(k + 1, i), p(k + 1, i + 1), p(k, i + 1))
    for k, om in ((0, 1), (len(lagen) - 1, -1)):
        m = (0, lagen[k][0], lagen[k][1])
        for i in range(n):
            tri(c if isinstance(c, str) else c[min(k, len(c) - 1)], m, *(p(k, i), p(k, i + 1))[::om])


def hoofd(y, z, huid, haar, lang=False, pet=None, helm=None, grijs=False):
    buis(huid, (0, y - 0.21, z - 0.02), (0, y - 0.07, z), 0.052, 9)
    ball(huid, 0, y, z, 0.082, 0.115, 0.1, 12)
    ball(huid, 0, y - 0.05, z + 0.035, 0.058, 0.065, 0.065, 9)
    ball(huid, 0, y - 0.005, z + 0.105, 0.013, 0.022, 0.018, 5)
    for s in (-1, 1):
        ball(huid, s * 0.083, y - 0.005, z, 0.014, 0.028, 0.018, 5)
        ball('20201e', s * 0.032, y + 0.018, z + 0.09, 0.009, 0.007, 0.008, 5)
    if helm:
        ball(helm, 0, y + 0.055, z - 0.01, 0.105, 0.09, 0.14, 12)
        for s in (-0.05, 0, 0.05):
            buis('22272b', (s, y + 0.128 - abs(s) * 0.5, z + 0.06), (s, y + 0.125 - abs(s) * 0.5, z - 0.09), 0.012, 4)
        return
    ball(haar, 0, y + 0.045, z - 0.018, 0.092, 0.088, 0.104, 12)
    if lang:
        ball(haar, 0, y - 0.05, z - 0.07, 0.085, 0.15, 0.055, 10)
    if pet:
        ball(pet, 0, y + 0.062, z - 0.008, 0.096, 0.078, 0.108, 12)
        box(pet, 0, y + 0.05, z + 0.13, 0.13, 0.014, 0.09)


def mens(
    naam,
    jas,
    broek,
    haar,
    huid='e0b594',
    schoen='2b2623',
    lengte=1.0,
    rok=False,
    lang=False,
    pet=None,
    rugzak=None,
    tas=None,
    vaart=1.35,
    sjaal=None,
):
    ringband(
        jas,
        [
            (0.86, 0, 0.155, 0.11),
            (0.98, 0, 0.165, 0.118),
            (1.12, 0, 0.15, 0.108),
            (1.3, 0.0, 0.185, 0.122),
            (1.42, 0, 0.18, 0.105),
            (1.485, -0.005, 0.07, 0.06),
        ],
    )
    if rok:
        ringband(rok, [(0.5, 0, 0.235, 0.2), (0.7, 0, 0.2, 0.16), (0.93, 0, 0.158, 0.115)])
    if sjaal:
        ringband(sjaal, [(1.44, 0, 0.095, 0.085), (1.51, 0, 0.085, 0.078)])
        box(sjaal, 0.05, 1.33, 0.12, 0.07, 0.24, 0.02)
    hoofd(1.63, 0.01, huid, haar, lang, pet)
    if rugzak:
        ringband(rugzak, [(1.02, -0.19, 0.14, 0.085), (1.2, -0.2, 0.15, 0.1), (1.42, -0.17, 0.11, 0.06)], 10)
        for s in (-1, 1):
            boog(rugzak, [(s * 0.1, 1.44, -0.08), (s * 0.115, 1.4, 0.115), (s * 0.13, 1.12, 0.09)], 0.018, 5)
    deel('lijf')
    been = huid if rok else broek
    ringband(been, [(-0.45, 0, 0.056, 0.06), (-0.2, 0.005, 0.072, 0.078), (0.02, 0, 0.082, 0.092)], 9)
    deel('dij')
    ringband(been, [(-0.38, 0, 0.042, 0.045), (-0.16, -0.012, 0.055, 0.062), (0.02, 0, 0.056, 0.06)], 9)
    ball(schoen, 0, -0.415, 0.045, 0.047, 0.04, 0.125, 8)
    box(schoen, 0, -0.445, 0.04, 0.085, 0.03, 0.24)
    deel('scheen')
    boog(jas, [(0, 0.01, 0), (0.012, -0.27, -0.015), (0.005, -0.5, 0.07)], 0.046, 8)
    ball(jas, 0.012, -0.012, 0, 0.062, 0.062, 0.064, 9)
    ball(huid, 0.004, -0.545, 0.085, 0.032, 0.05, 0.035, 7)
    if tas:
        box(tas, 0.02, -0.78, 0.08, 0.08, 0.3, 0.26)
        boog(tas, [(0.02, -0.63, 0.0), (0.01, -0.55, 0.085), (0.02, -0.63, 0.17)], 0.008, 4)
    deel('arm')
    klaar(
        naam,
        'loper',
        schaal=lengte,
        v=vaart,
        dij=0.45,
        plek=dict(dij=[[-0.085, 0.9, 0], [0.085, 0.9, 0]], arm=[[-0.205, 1.4, 0], [0.205, 1.4, 0]]),
    )


def hond(naam, kleur, donker, maat=1.0):
    ball(kleur, 0, 0.42, 0, 0.105, 0.125, 0.27, 11)
    ball(kleur, 0, 0.44, 0.17, 0.1, 0.13, 0.14, 9)
    buis(kleur, (0, 0.48, 0.22), (0, 0.63, 0.34), 0.07, 8, 0.055)
    ball(kleur, 0, 0.66, 0.38, 0.067, 0.065, 0.085, 9)
    ball(donker, 0, 0.63, 0.47, 0.036, 0.034, 0.065, 7)
    for s in (-1, 1):
        ball(donker, s * 0.062, 0.68, 0.345, 0.02, 0.06, 0.035, 6)
    boog(kleur, [(0, 0.48, -0.25), (0, 0.56, -0.36), (0, 0.68, -0.4)], 0.022, 5)
    deel('lijf')
    buis(kleur, (0, 0.02, 0), (0, -0.34, 0), 0.034, 7, 0.022)
    ball(donker, 0, -0.35, 0.015, 0.028, 0.02, 0.042, 6)
    deel('poot')
    klaar(
        naam,
        'hond',
        schaal=maat,
        v=1.35,
        plek=dict(poot=[[-0.06, 0.37, 0.18], [0.06, 0.37, 0.18], [-0.06, 0.37, -0.19], [0.06, 0.37, -0.19]]),
    )


def wiel(r=0.34, band=0.021):
    ring(ZWART, (0, 0, 0), r - band, band, 'x', 26, 6)
    ring(STAAL, (0, 0, 0), r - 0.05, 0.01, 'x', 26, 4)
    buis(STAAL, (-0.045, 0, 0), (0.045, 0, 0), 0.022, 7)
    for i in range(14):
        a = i * math.pi / 7
        buis(STAAL, (0.02 * (-1) ** i, 0, 0), (0, math.cos(a) * (r - 0.05), math.sin(a) * (r - 0.05)), 0.0018, 3)
    deel('wiel')


def fietser(
    naam,
    frame,
    jas,
    broek,
    haar,
    huid='e0b594',
    race=False,
    rok=False,
    lang=False,
    helm=None,
    krat=None,
    tassen=None,
    vaart=4.7,
    lengte=1.0,
    bak=False,
):
    """Frame, romp en armen vormen het lijf; benen, crank en wielen bewegen."""
    voor, achter, r = 0.56 + (0.62 if bak else 0), -0.5, 0.34
    zadel, stuur = (0, 0.93, -0.24), (0, 1.02 if not race else 0.94, 0.33 if not race else 0.42)
    trap, kop = (0, 0.29, -0.02), (0, 0.8, 0.37)
    for p, q, d in (
        (trap, (0, 0.82, -0.21), 0.019),
        ((0, 0.78, -0.2), (0, 0.79, 0.34), 0.018) if race else ((0, 0.42, -0.06), (0, 0.6, 0.38), 0.022),
        (trap, (0, 0.6, 0.42), 0.02),
        ((0, 0.52, 0.42), kop, 0.02),
        (kop, stuur, 0.014),
        ((0, 0.82, -0.21), zadel, 0.014),
    ):
        buis(frame if d > 0.015 else STAAL, p, q, d, 7)
    for s in (-0.05, 0.05):
        buis(frame, (s, 0.3, -0.04), (s, r, achter), 0.011, 5)
        buis(frame, (s * 0.6, 0.72, -0.2), (s, r, achter), 0.01, 5)
        buis(frame, (s, 0.55, 0.43 + (0.55 if bak else 0)), (s, r, voor), 0.012, 5)
    ball(ZWART, 0, zadel[1], zadel[2] - 0.02, 0.075 if race else 0.11, 0.03, 0.14, 8)
    if not race:
        for z in (voor, achter):  # spatborden, drager, lamp
            boog(
                ZWART, [(0, r + math.sin(a) * 0.37, z + math.cos(a) * 0.37) for a in np.linspace(0.5, 2.9, 8)], 0.014, 4
            )
        box(IJZER, 0, 0.74, achter - 0.06, 0.14, 0.02, 0.36)
        ball('f7f3d8', 0, 0.83, 0.46, 0.035, 0.035, 0.03, 7)
        boog(
            IJZER,
            [
                (-0.27, stuur[1] + 0.02, 0.16),
                (-0.1, stuur[1] + 0.04, 0.33),
                (0.1, stuur[1] + 0.04, 0.33),
                (0.27, stuur[1] + 0.02, 0.16),
            ],
            0.012,
            6,
        )
    else:
        for s in (-1, 1):
            boog(
                ZWART,
                [
                    (0, stuur[1], stuur[2]),
                    (s * 0.2, stuur[1], stuur[2]),
                    (s * 0.21, stuur[1] - 0.01, stuur[2] + 0.1),
                    (s * 0.21, stuur[1] - 0.12, stuur[2] + 0.06),
                ],
                0.014,
                5,
            )
    if krat:
        for s in (-1, 1):
            box(krat, s * 0.19, 0.94, 0.56, 0.015, 0.22, 0.28)
            box(krat, 0, 0.94, 0.56 + s * 0.14, 0.38, 0.22, 0.015)
        box(krat, 0, 0.84, 0.56, 0.38, 0.015, 0.28)
    if tassen:
        for s in (-1, 1):
            box(tassen, s * 0.14, 0.58, achter - 0.05, 0.11, 0.3, 0.34)
    if bak:
        for s in (-1, 1):
            quad('9a7a52', (s * 0.31, 0.8, 0.28), (s * 0.31, 0.8, 1.0), (s * 0.24, 0.24, 0.92), (s * 0.24, 0.24, 0.36))
            ball('e0b594', s * 0.12, 0.92, 0.62, 0.075, 0.095, 0.085, 9)
            ball(('d9b25a', '4a2f1f')[s > 0], s * 0.12, 0.96, 0.6, 0.082, 0.075, 0.09, 9)
            ball(('d4553f', '3f7fa3')[s > 0], s * 0.12, 0.72, 0.6, 0.1, 0.14, 0.09, 8)
        quad('86684a', (-0.31, 0.8, 1.0), (0.31, 0.8, 1.0), (0.24, 0.24, 0.92), (-0.24, 0.24, 0.92))
        quad('86684a', (-0.31, 0.8, 0.28), (0.31, 0.8, 0.28), (0.24, 0.24, 0.36), (-0.24, 0.24, 0.36))
        quad('6b543c', (-0.24, 0.24, 0.36), (0.24, 0.24, 0.36), (0.24, 0.24, 0.92), (-0.24, 0.24, 0.92))
    # romp tussen heup en schouder, armen naar het stuur
    heup = np.array([0, 0.99, -0.23])
    sch = np.array([0, 1.5, -0.1]) if not race else np.array([0, 1.33, 0.17])
    as_ = sch - heup
    n = 11
    lagen = [(0, 0.155, 0.12), (0.25, 0.15, 0.115), (0.55, 0.165, 0.118), (0.85, 0.185, 0.105), (1.0, 0.12, 0.07)]
    u = np.array([0, -as_[2], as_[1]]) / np.linalg.norm(as_)
    pt = lambda k, i: tuple(
        heup
        + as_ * lagen[k][0]
        + np.array([lagen[k][1] * math.cos(i * 2 * math.pi / n), 0, 0])
        + u * lagen[k][2] * math.sin(i * 2 * math.pi / n)
    )
    for k in range(len(lagen) - 1):
        for i in range(n):
            quad(jas, pt(k, i), pt(k + 1, i), pt(k + 1, i + 1), pt(k, i + 1))
    ball(rok or broek, 0, 0.99, -0.22, 0.165, 0.1, 0.15, 10)
    for s in (-1, 1):
        a = sch + [s * 0.18, -0.05, 0]
        h = np.array([s * (0.25 if not race else 0.205), stuur[1] + 0.04, (0.18 if not race else stuur[2] + 0.06)])
        m = (a + h) / 2 + [s * 0.05, -0.05 if not race else -0.02, -0.03]
        ball(jas, *a, 0.062, 0.06, 0.06, 7)
        buis(jas, a, m, 0.048, 8, 0.04)
        buis(jas if not race else huid, m, h, 0.038, 8, 0.028)
        ball(huid, *h, 0.034, 0.03, 0.045, 7)
    k = sch + (as_ / np.linalg.norm(as_) * 0.13 if not race else np.array([0, 0.13, 0.1]))
    hoofd(k[1] + 0.06, k[2] + 0.02, huid, haar, lang, None, helm)
    deel('lijf')
    been = huid if (rok or race) else broek
    kleur = [broek if race else been] * 1 + [broek if race or not rok else rok]
    ringband(kleur, [(-0.45, 0, 0.055, 0.06), (-0.2, 0.004, 0.072, 0.078), (0.03, 0, 0.088, 0.098)], 9)
    deel('dij')
    ringband(been, [(-0.4, 0, 0.038, 0.042), (-0.16, -0.012, 0.053, 0.06), (0.02, 0, 0.055, 0.06)], 9)
    ball('f2f0ea' if race else '2b2623', 0, -0.44, 0.045, 0.045, 0.04, 0.125, 8)
    deel('scheen')
    for s in (-1, 1):
        buis(STAAL, (s * 0.07, 0, 0), (s * 0.085, -s * 0.17, 0), 0.012, 5)
        box(ZWART, s * 0.13, -s * 0.17, 0, 0.09, 0.02, 0.07)
    ring(STAAL, (0.055, 0, 0), 0.085, 0.006, 'x', 16, 4)
    deel('crank')
    wiel(r, 0.021 if not race else 0.014)
    klaar(
        naam,
        'fietser',
        schaal=lengte,
        v=vaart,
        dij=0.45,
        scheen=0.45,
        heup=[0.085, 0.985, -0.22],
        trap=[0.1, *trap[1:]],
        crank=0.17,
        r=r,
        plek=dict(wiel=[[0, r, voor], [0, r, achter]], crank=[list(trap)]),
    )


# ------------------------------------------------------------------ voertuigen (langs z, neus naar +z)
def profielwagen(c, punten, B, ramen=(), dak=None):
    """Romp uit een zijprofiel [(z, y), ...] (met de klok mee vanaf linksonder), met ramen als vlakken op de zijkant."""
    m = (sum(p[0] for p in punten) / len(punten), sum(p[1] for p in punten) / len(punten))
    n = len(punten)
    for i in range(n):
        (z0, y0), (z1, y1) = punten[i], punten[(i + 1) % n]
        quad(c, (-B / 2, y0, z0), (B / 2, y0, z0), (B / 2, y1, z1), (-B / 2, y1, z1))
        for s in (-1, 1):
            tri(c, (s * B / 2, m[1], m[0]), (s * B / 2, y0, z0), (s * B / 2, y1, z1))
    for vlak in ramen:
        for s in (-1, 1):
            q = [(s * (B / 2 + 0.008), y, z) for z, y in vlak]
            quad(RUIT, *q)


def lampen(B, y, voor, achter, h=0.16):
    for s in (-1, 1):
        box('f7f3d8', s * (B / 2 - 0.22), y, voor, 0.3, h, 0.03)
        box('b1201a', s * (B / 2 - 0.13), y + 0.12, achter, 0.14, h * 1.6, 0.03)


def bestelbus():
    B = 1.95
    profielwagen(
        'ffffff',
        [(-2.75, 0.42), (-2.75, 2.3), (-2.6, 2.42), (0.95, 2.42), (1.85, 1.5), (2.6, 1.22), (2.75, 0.95), (2.75, 0.42)],
        B,
        [[(0.35, 1.45), (1.6, 1.45), (0.95, 2.15), (0.35, 2.15)]],
    )
    quad(RUIT, (-0.86, 1.53, 1.84), (0.86, 1.53, 1.84), (0.8, 2.38, 1.01), (-0.8, 2.38, 1.01))
    box(ZWART, 0, 0.5, 2.77, B, 0.24, 0.08)
    box(ZWART, 0, 0.5, -2.77, B, 0.2, 0.08)
    lampen(B, 0.95, 2.74, -2.77)
    for s in (-1, 1):
        box(ZWART, s * 1.1, 1.55, 1.35, 0.2, 0.26, 0.1)
        box('d5d7d5', s * (B / 2 + 0.006), 1.35, -1.1, 0.012, 0.03, 2.8)
    wielen(0.82, (1.75, -1.6), 0.36, 0.24)
    deel('lijf')
    klaar('bestelbus', 'voertuig', L=5.6, B=B, v=13)


def vrachtwagen():
    B = 2.5
    profielwagen(
        'ffffff',
        [(2.1, 0.6), (2.1, 3.0), (2.3, 3.1), (3.9, 2.95), (4.15, 1.6), (4.15, 0.6)],
        B,
        [[(2.75, 1.75), (3.95, 1.75), (3.8, 2.65), (2.75, 2.65)]],
    )
    quad(RUIT, (-1.1, 1.72, 4.16), (1.1, 1.72, 4.16), (1.08, 2.85, 3.96), (-1.08, 2.85, 3.96))
    box('eef0ee', 0, 2.25, -1.15, 2.55, 2.55, 6.0)
    for s in (-1, 1):
        box('c9ccca', s * 1.28, 1.02, -1.15, 0.02, 0.07, 6.0)
        box(ZWART, s * 1.42, 2.3, 3.85, 0.22, 0.5, 0.12)
    box('3a3f42', 0, 0.78, -0.6, 0.9, 0.24, 7.2)
    box(ZWART, 0, 0.62, 4.18, B, 0.34, 0.08)
    lampen(B, 0.98, 4.17, -4.17, 0.2)
    wielen(1.02, (3.1, -2.4, -3.3), 0.5, 0.32)
    deel('lijf')
    klaar('vrachtwagen', 'voertuig', L=8.4, B=B, v=12)


def lijnbus():
    B, L = 2.5, 11.6
    profielwagen(
        'ffffff',
        [(-L / 2, 0.38), (-L / 2, 2.9), (-L / 2 + 0.25, 3.05), (L / 2 - 0.4, 3.05), (L / 2, 2.6), (L / 2, 0.38)],
        B,
    )
    for s in (-1, 1):
        for i in range(8):
            box(RUIT, s * (B / 2 + 0.004), 1.95, -5.0 + i * 1.32, 0.02, 1.1, 1.18)
        box('2f8f56', s * (B / 2 + 0.006), 0.95, 0, 0.012, 0.42, L - 0.3)
        box('8ec07a', s * (B / 2 + 0.008), 1.22, 0, 0.012, 0.08, L - 0.3)
    for z in (4.6, 0.2):  # deuren rechts (kijkrichting +z: rechts is -x)
        box(RUIT, -B / 2 - 0.01, 1.45, z, 0.03, 2.1, 1.2)
    box(RUIT, 0, 1.85, L / 2 + 0.005, 2.3, 1.45, 0.03)
    box(RUIT, 0, 2.1, -L / 2 - 0.005, 2.1, 0.9, 0.03)
    box('e8a21c', 0, 2.72, L / 2 + 0.012, 1.7, 0.24, 0.03)
    box(ZWART, 0, 0.45, L / 2 + 0.03, B, 0.24, 0.08)
    lampen(B, 0.8, L / 2 + 0.02, -L / 2 - 0.02, 0.2)
    wielen(1.0, (3.1, -2.9), 0.48, 0.3)
    deel('lijf')
    klaar('lijnbus', 'voertuig', L=L, B=B, v=11)


def trekker_kar():
    omgeving.trekker()
    B = 2.2
    for s in (-1, 1):
        box('a33a24', s * B / 2, 1.6, -5.6, 0.07, 0.95, 4.6)
        box('8a2f1c', 0, 1.6, -5.6 + s * 2.3, B, 0.95, 0.07)
    box('5b4632', 0, 1.12, -5.6, B, 0.09, 4.6)
    for i in range(15):
        ball(
            ('cda95a', 'bf9a4b')[i % 2],
            (i % 3 - 1) * 0.65,
            1.95 + 0.1 * (i % 2),
            -7.4 + (i // 3) * 0.92,
            0.45,
            0.32,
            0.55,
            7,
        )
    buis(IJZER, (0, 0.75, -1.9), (0, 0.95, -3.4), 0.06, 6)
    wielen(0.95, (-5.1, -6.2), 0.42, 0.3)
    deel('lijf')
    p = delen[-1]['pos']
    p[:, 2] += 2.6
    klaar('trekker_kar', 'voertuig', L=10.4, B=2.3, v=7.5)


def trein(naam, kop):
    B, L = 2.8, 20.0
    y0, y1 = 0.85, 3.95
    prof = [(-L / 2, y0), (-L / 2, y1), (L / 2, y1), (L / 2, y0)]
    if kop:
        prof = [
            (-L / 2, y0),
            (-L / 2, y1),
            (L / 2 - 2.6, y1),
            (L / 2 - 1.2, y1 - 0.5),
            (L / 2 - 0.1, 2.0),
            (L / 2, 1.3),
            (L / 2, y0),
        ]
    profielwagen('f0c62c', prof, B)
    for s in (-1, 1):
        box('24487e', s * (B / 2 + 0.006), 1.25, -0.4 if kop else 0, 0.012, 0.5, L - (2.4 if kop else 0.2))
        for i in range(8 if kop else 10):
            box(RUIT, s * (B / 2 + 0.006), 2.75, -L / 2 + 1.5 + i * 1.9, 0.014, 0.85, 1.5)
        for z in (-6.2, 3.6):
            box('24487e', s * (B / 2 + 0.01), 2.1, z, 0.016, 2.2, 1.3)
    if kop:
        quad(
            RUIT,
            (-1.15, 2.1, L / 2 - 0.14),
            (1.15, 2.1, L / 2 - 0.14),
            (1.1, 3.38, L / 2 - 1.16),
            (-1.1, 3.38, L / 2 - 1.16),
        )
        for s in (-1, 1):
            box('fdf8df', s * 0.95, 1.5, L / 2 + 0.01, 0.34, 0.18, 0.03)
        boog(IJZER, [(0, y1, -4), (0, y1 + 0.75, -5), (0, y1 + 1.45, -4.1)], 0.035, 5)
        box(IJZER, 0, y1 + 1.48, -4.1, 1.5, 0.04, 0.08)
    box('4b5358', 0, y1 + 0.05, -1.5, 2.2, 0.2, L * 0.6)
    for z in (-6.6, 6.6):
        box('33393c', 0, 0.62, z, 2.1, 0.42, 3.2)
        for dz in (-1.1, 1.1):
            for s in (-1, 1):
                buis('5b6468', (s * 0.68, 0.47, z + dz), (s * 0.82, 0.47, z + dz), 0.46, 16)
    deel('lijf')
    klaar(naam, 'trein', L=L + 0.5, v=26)


# ------------------------------------------------------------------ gasten op het terras (vaste modellen, voor de bouwer)
def gast(x, z, hoek, jas, broek, haar, huid='e0b594', **k):
    """Zittende figuur op een stoel van winkels.stoel; kijkt naar +z gedraaid over `hoek`."""
    n = len(V)
    ringband(
        jas,
        [
            (0.47, -0.04, 0.16, 0.12),
            (0.62, -0.05, 0.15, 0.11),
            (0.82, -0.04, 0.18, 0.12),
            (0.96, -0.02, 0.175, 0.1),
            (1.02, -0.02, 0.07, 0.06),
        ],
    )
    hoofd(1.17, 0.0, huid, haar, **k)
    for s in (-1, 1):
        buis(broek, (s * 0.09, 0.53, 0.0), (s * 0.1, 0.52, 0.4), 0.085, 9, 0.065)
        buis(broek, (s * 0.1, 0.52, 0.4), (s * 0.1, 0.1, 0.36), 0.062, 9, 0.045)
        ball('2b2623', s * 0.1, 0.05, 0.42, 0.045, 0.045, 0.12, 7)
        boog(jas, [(s * 0.2, 0.94, -0.02), (s * 0.25, 0.72, 0.08), (s * 0.13, 0.74, 0.34)], 0.044, 7)
        ball(huid, s * 0.12, 0.745, 0.37, 0.034, 0.03, 0.045, 6)
    a, b = math.sin(hoek), math.cos(hoek)
    for i in range(n, len(V)):
        p = V[i]
        V[i] = (x + p[0] * b + p[2] * a, p[1], z - p[0] * a + p[2] * b)


def terras_bezet():
    winkels.terras()
    gast(-0.95 - 0.62, 0.05, math.pi / 2, 'b23a34', '2d3340', '7a4a26', lang=True)
    gast(-0.95 + 0.62, -0.05, -math.pi / 2, '2f4a6d', '3a3f47', '4a3423')
    gast(0.95 + 0.62, -0.05, -math.pi / 2, 'e9e4da', '5a5348', 'dcdad4')


def terras_parasol_bezet():
    winkels.terras_parasol()
    for a, k in (
        (0.4, ('d9a62f', '3d5a78', 'c79a4a', 'e0b594')),
        (1.97, ('4f6b45', 'a89878', '3a2a1c', 'd9a884')),
        (3.54, ('8a5a7a', '2d3340', '2d2019', '8a5c40')),
    ):
        gast(-math.sin(a) * 0.8, -math.cos(a) * 0.8, a, *k, lang=a != 1.97)


GASTEN = {'terras_bezet': 'Terras met gasten', 'terras_parasol_bezet': 'Terras met parasol en gasten'}


def main():
    winkels.main(None, GASTEN, globals())
    mens('man_blauw', '2f4a6d', '3a3f47', '4a3423', schoen='5a4030')
    mens('vrouw_rood', 'b23a34', '2d3340', '7a4a26', lang=True, lengte=0.95, tas='d8c9a3')
    mens('man_groen', '4f6b45', 'a89878', '8c8a86', huid='d9a884', pet='5d5a4a', vaart=1.2)
    mens('vrouw_geel', 'd9a62f', '3d5a78', 'c79a4a', lang=True, lengte=0.94, sjaal='7a3a4a')
    mens('vrouw_rok', 'e9e4da', '3a3f47', '2d2019', huid='8a5c40', rok='4a6a8a', lengte=0.94)
    mens('man_donker', '2b2e33', '4a5568', '15110e', huid='6f4a33', lengte=1.03, rugzak='b9543a')
    mens('oudere', '8a8f94', '5a5348', 'dcdad4', lengte=0.93, vaart=0.9, tas='7a4a3a')
    mens('kind', 'e2703a', '2f5f8a', 'b98a4a', lengte=0.68, vaart=1.25, rugzak='3f8f5a')
    mens('jogger', 'd43f6a', '22262c', '5a3a22', huid='d9a884', lang=True, schoen='f2f0ea', lengte=0.96, vaart=2.9)
    mens('wandelaar', '3f7f8a', '7a6a4e', '6b5138', rugzak='c2412d', pet='8a5a3a', schoen='6b4a2e', vaart=1.45)
    hond('hond_bruin', '9a6236', '4a2d1a')
    hond('hond_zwart', '2a2826', '161413', 1.12)
    hond('hond_wit', 'efe9dc', 'b98a5a', 0.72)
    fietser('fiets_vrouw', '2d4f7a', '7fa08a', '2d3340', 'a8743c', lang=True, krat='22272b', lengte=0.96)
    fietser('fiets_man', '1f2326', '5a4a3a', '3a4452', '3a2a1c', huid='d9a884', tassen='4a5a48')
    fietser('fiets_oudere', '6a2f35', 'c9c2b0', '5a5f66', 'e2e0da', vaart=4.1, tassen='7a4a3a')
    fietser('bakfiets', 'e2a62c', '3f6f8a', '2d3340', '5a3a22', lang=True, bak=True, vaart=4.0)
    fietser('racer_wit', 'c23a2c', 'f0efe9', '1d2024', '3a2a1c', race=True, helm='f4f3ee', vaart=8.6)
    fietser('racer_oranje', '22272b', 'e8762c', '1d2024', '3a2a1c', huid='c48f6c', race=True, helm='22272b', vaart=9.2)
    bestelbus()
    vrachtwagen()
    lijnbus()
    trekker_kar()
    trein('trein_kop', True)
    trein('trein_rijtuig', False)
    (D / 'soorten.json').write_text(json.dumps(soorten, ensure_ascii=False, indent=1) + '\n', 'utf-8')
    for k, v in soorten.items():
        print(f'{k:15} {v["soort"]:9} {v["driehoeken"]:6}')


if __name__ == '__main__':
    main()
