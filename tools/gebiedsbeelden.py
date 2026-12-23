"""Maakt de beelden in web3d/gebieden/ (één per trainingsgebied) met app3d/gebiedsbeeld.py.

    python -m tools.gebiedsbeelden <map met gebied-<id>/net.json> [id ...]

Gebieden zonder meting krijgen een schets: bekende hoogtes van dorpen, dalen en toppen, met de klimmen er grof in. Zo'n beeld
laat de app na het meten vanzelf plaatsmaken voor een beeld met de echte hoogtes ("schets" in SCHETS -> trainen.py).
"""

import json
import sys
from pathlib import Path

import numpy as np

from app3d.gebiedsbeeld import maak

HIER = Path(__file__).resolve().parent.parent
# per gebied: punten (lat, lon, hoogte) en lijnen (klim ja/nee, puntnamen of losse punten)
SCHETS = {
    "veluwe-noord": {
        "p": {
            "hs": (52.215, 5.878, 92),
            "aa": (52.226, 5.842, 106),
            "ap": (52.214, 5.94, 30),
            "ud": (52.258, 5.785, 38),
            "wi": (52.252, 5.932, 34),
            "no": (52.279, 5.868, 48),
            "zw": (52.192, 5.79, 48),
            "to": (52.2, 5.9, 104),
            "mi": (52.24, 5.88, 88),
            "zo": (52.19, 5.94, 42),
            "x1": (52.243, 5.812, 62),
            "x2": (52.216, 5.91, 62),
        },
        "l": [
            (1, "ud x1 aa"),
            (0, "aa hs"),
            (1, "ap x2 hs"),
            (1, "wi mi"),
            (0, "mi aa"),
            (0, "hs to zo"),
            (0, "zw aa"),
            (0, "no mi"),
        ],
        "kijk": -60,
    },
    "geulle": {
        "p": {
            "bu": (50.897, 5.735, 48),
            "ge": (50.919, 5.748, 45),
            "el": (50.948, 5.768, 46),
            "st": (50.968, 5.762, 40),
            "ma": (50.92, 5.722, 41),
            "ub": (50.94, 5.742, 39),
            "pl": (50.916, 5.776, 111),
            "be": (50.941, 5.797, 96),
            "ul": (50.905, 5.784, 104),
            "me": (50.955, 5.79, 88),
            "sn": (50.923, 5.763, 98),
            "bk": (50.9, 5.76, 92),
            "hu": (50.934, 5.772, 98),
        },
        "l": [
            (0, "bu ge el st"),
            (1, "ge sn"),
            (0, "sn pl"),
            (1, "bu bk"),
            (0, "bk ul pl hu me be"),
            (1, "el me"),
            (1, "ge hu"),
            (0, "ub ge"),
        ],
        "kijk": 95,
    },
    "hoge-venen": {
        "p": {
            "eu": (50.628, 6.037, 270),
            "he": (50.585, 6.07, 430),
            "mr": (50.512, 6.075, 668),
            "bo": (50.502, 6.093, 694),
            "bm": (50.521, 6.058, 674),
            "ja": (50.559, 5.967, 380),
            "gi": (50.588, 5.97, 305),
            "xj": (50.541, 6.02, 540),
            "sb": (50.476, 6.12, 610),
            "tr": (50.55, 6.09, 590),
            "ro": (50.63, 6.12, 420),
            "w": (50.52, 5.93, 420),
        },
        "l": [(1, "eu he tr mr bo"), (1, "ja xj bm"), (0, "bm mr"), (0, "ja gi eu"), (0, "bo sb")],
        "kijk": 165,
    },
    "stavelot": {
        "p": {
            "sv": (50.395, 5.931, 300),
            "tp": (50.372, 5.873, 250),
            "co": (50.392, 5.882, 245),
            "wa": (50.355, 5.93, 485),
            "sk": (50.379, 5.922, 505),
            "hl": (50.412, 5.968, 505),
            "fr": (50.45, 5.95, 495),
            "ru": (50.42, 5.905, 330),
            "ro": (50.438, 5.89, 555),
            "lg": (50.41, 5.845, 320),
            "z": (50.35, 5.88, 440),
            "w": (50.38, 5.83, 470),
            "o": (50.38, 5.98, 460),
            "m": (50.405, 5.915, 420),
        },
        "l": [
            (0, "sv co tp"),
            (1, "sv sk"),
            (0, "sk wa"),
            (1, "tp wa"),
            (1, "sv hl"),
            (0, "hl fr"),
            (1, "ru ro"),
            (0, "ro fr"),
            (0, "co lg ru"),
            (0, "wa o sv"),
        ],
        "kijk": 20,
    },
    "lautenthal": {
        "p": {
            "la": (51.871, 10.286, 300),
            "hk": (51.857, 10.339, 560),
            "bb": (51.845, 10.335, 726),
            "wi": (51.829, 10.281, 385),
            "no": (51.9, 10.3, 262),
            "cl": (51.833, 10.355, 590),
            "w": (51.86, 10.25, 520),
            "nw": (51.89, 10.26, 480),
            "no2": (51.885, 10.345, 540),
            "x": (51.862, 10.312, 420),
            "zw": (51.83, 10.25, 560),
        },
        "l": [(0, "no la wi"), (1, "la x hk"), (0, "hk cl"), (0, "wi cl")],
        "kijk": 120,
    },
    "altenau": {
        "p": {
            "al": (51.803, 10.444, 455),
            "ok": (51.85, 10.462, 415),
            "sw": (51.798, 10.478, 545),
            "th": (51.801, 10.539, 806),
            "br": (51.785, 10.495, 925),
            "ka": (51.852, 10.505, 425),
            "x": (51.825, 10.522, 610),
            "sc": (51.834, 10.435, 480),
            "w": (51.81, 10.4, 600),
            "o": (51.83, 10.56, 760),
            "n": (51.86, 10.42, 620),
            "m": (51.825, 10.485, 640),
        },
        "l": [(0, "sc ok ka"), (0, "sc al"), (1, "al sw th"), (1, "ka x th")],
        "kijk": 140,
    },
    "brocken": {
        "p": {
            "sc": (51.766, 10.659, 610),
            "br": (51.799, 10.615, 1141),
            "wu": (51.757, 10.618, 971),
            "el": (51.746, 10.688, 505),
            "da": (51.771, 10.727, 542),
            "re": (51.8, 10.652, 930),
            "il": (51.836, 10.65, 420),
            "x1": (51.775, 10.672, 690),
            "x2": (51.79, 10.65, 850),
            "x3": (51.79, 10.628, 990),
            "ei": (51.767, 10.59, 770),
            "nw": (51.825, 10.58, 560),
            "ho": (51.783, 10.70, 640),
        },
        "l": [(1, "sc x1 x2 x3 br"), (0, "el sc"), (0, "sc da"), (0, "da el")],
        "kijk": -45,
    },
    "bad-sachsa": {
        "p": {
            "bs": (51.597, 10.552, 328),
            "ra": (51.619, 10.533, 659),
            "wa": (51.586, 10.616, 278),
            "wi": (51.633, 10.588, 372),
            "bl": (51.632, 10.47, 300),
            "st": (51.603, 10.52, 325),
            "z": (51.566, 10.55, 250),
            "sb": (51.645, 10.545, 710),
            "x": (51.609, 10.548, 470),
            "o": (51.62, 10.6, 520),
            "zw": (51.585, 10.49, 265),
        },
        "l": [(1, "bs x ra"), (0, "st bs wa wi"), (0, "zw st bl"), (0, "z bs")],
        "kijk": 5,
    },
    "comomeer": {
        "p": {
            "do": (46.153, 9.33, 206),
            "gr": (46.146, 9.303, 208),
            "dg": (46.125, 9.283, 206),
            "li": (46.172, 9.304, 655),
            "pe": (46.161, 9.293, 650),
            "ve": (46.16, 9.338, 420),
            "ge": (46.169, 9.368, 204),
            "n1": (46.215, 9.27, 2250),
            "n2": (46.18, 9.235, 1950),
            "n3": (46.215, 9.33, 1900),
            "n4": (46.14, 9.24, 1500),
            "m1": (46.135, 9.325, 120),
            "m2": (46.12, 9.32, 110),
            "m3": (46.148, 9.36, 130),
            "m4": (46.1, 9.3, 110),
            "k": (46.133, 9.372, 120),
            "x1": (46.158, 9.316, 430),
            "bu": (46.19, 9.28, 1200),
            "o": (46.09, 9.36, 110),
            "o2": (46.09, 9.25, 700),
        },
        "l": [(0, "dg gr do ge"), (1, "do x1 li"), (1, "gr pe li"), (1, "do ve")],
        "kijk": -28,
        "water": 199,
    },
}


def schets(g):
    q = SCHETS[g["id"]]
    rng = np.random.default_rng(5)
    randen, klimmen = [], []

    def lijn(namen, wiebel):
        A = np.array([q["p"][n] for n in namen.split()], float)
        t = np.arange(len(A))
        u = np.linspace(0, len(A) - 1, 60 * (len(A) - 1) + 1)
        P = np.stack([np.interp(u, t, A[:, k]) for k in range(3)], 1)
        # een weg slingert: een paar golven dwars op de lijn, nul bij de knopen
        d = A[-1, :2] - A[0, :2]
        dwars = np.array([d[1] * 0.62, -d[0] / 0.62]) / max(1e-9, np.hypot(*d))
        w = (
            np.sin(u * np.pi) * 0.4 * np.sin(u * 2.3 + rng.random() * 6)
            + np.sin(u * np.pi * (5 if wiebel else 3)) * 0.45
        )
        P[:, :2] += dwars * (w * (0.0042 if wiebel else 0.003))[:, None]
        return P

    for klim, namen in q["l"]:
        P = lijn(namen, klim)
        if klim:
            klimmen.append({"bogen": [len(randen)]})
        randen.append({"p": P[:, [1, 0]].tolist(), "h": P[:, 2].tolist(), "naam": ""})
    # losse punten: wel hoogte, geen weg
    los = [q["p"][n] for n in q["p"]]
    return {"randen": randen, "klimmen": klimmen, "schets": True, "punten": [[b, a, h] for a, b, h in los]}, q


def main(bron, ids):
    alle = json.loads((HIER / "app3d/gebieden.json").read_text("utf8"))
    for g in alle:
        if ids and g["id"] not in ids:
            continue
        pad = Path(bron) / f"gebied-{g['id']}" / "net.json"
        if pad.exists():
            net, q = json.loads(pad.read_text("utf8")), {}
        else:
            net, q = schets(g)
        maak(net, {**g, "waterpeil": q.get("water")}, HIER / "web3d/gebieden" / f"{g['id']}.jpg", kijk=q.get("kijk"))
        print(g["id"], "schets" if q else net.get("bron", ""), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
