"""Platen voor het wegdek (15.5): python -m tools.asfalt   -> web3d/packs/weg

asfalt.jpg     2 x 2 m, steentjes van 6-11 mm in bitumen, gemiddeld 0,37 (dat is 0,113 in lineair licht)
asfalt-ruw.jpg, asfalt-relief.jpg  ruwheid en normaalplaat daarbij
wegleven.jpg   16 x 16 m. R = vlekken en gepolijste plekken, G = scheuren, B = waar scheuren voorkomen
Alle platen lopen naadloos door.
"""

from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

UIT = Path(__file__).resolve().parents[1] / "web3d/packs/weg"
R = np.random.default_rng(12)


def ruis(n, golf, zaad=0):
    """Naadloze zachte ruis, gemiddeld 0 en spreiding 1; golf in beeldpunten."""
    a = gaussian_filter(np.random.default_rng(zaad).normal(size=(n, n)), golf, mode="wrap")
    return (a - a.mean()) / a.std()


def rond(P, n):
    """Punten met hun kopieën over de rand."""
    return np.concatenate([P + [a * n, b * n] for a in (-1, 0, 1) for b in (-1, 0, 1)])


def steentjes(n=1024, maat=2.0):
    mm = n / (maat * 1000)
    # twee korrels: 8-11 mm en kleiner spul ertussen
    grid = np.arange(0, n, 8.6 * mm)
    g = np.stack(np.meshgrid(grid, grid), -1).reshape(-1, 2) + R.uniform(-0.45, 0.45, (len(grid) ** 2, 2)) * 8.6 * mm
    g %= n
    y, x = np.mgrid[0:n, 0:n] + 0.5
    q = np.stack([x.ravel(), y.ravel()], 1)
    d, i = cKDTree(rond(g, n)).query(q, k=2)
    i = i[:, 0] % len(g)
    straal = R.uniform(0.62, 1.0, len(g))[i] * 5.6 * mm
    rand = (d[:, 1] - d[:, 0]) / mm  # mm tot de naad met de buur
    bol = np.clip(1 - (d[:, 0] / straal) ** 2, 0, 1) * np.clip(rand / 1.6, 0, 1)
    diep = R.uniform(0.35, 1.0, len(g))[i]  # sommige steentjes liggen lager in de bitumen
    H = (np.sqrt(bol) * diep).reshape(n, n)
    kl = R.normal(0, 1, len(g))[i].reshape(n, n)
    bloot = np.clip((H - 0.28) / 0.35, 0, 1)  # bovenkant van de steen is schoongereden
    A = 0.40 + bloot * (0.16 + 0.055 * kl) + 0.02 * ruis(n, 0.8, 1) + 0.018 * ruis(n, 40, 2)
    licht = (R.random(len(g)) < 0.035)[i].reshape(n, n)  # hier en daar een licht steentje
    A += licht * bloot * 0.16
    H = gaussian_filter(H, 0.7, mode="wrap") + 0.05 * ruis(n, 1.2, 3) + 0.05 * ruis(n, 14, 4)
    ruw = 0.93 - 0.20 * bloot + 0.03 * ruis(n, 2, 5)
    A = (A - A.mean()) * 0.85 + 0.37
    # reliëf: steentjes steken 1 mm uit
    hm = H * 1.0  # mm
    px = 1 / mm
    gx = (np.roll(hm, -1, 1) - np.roll(hm, 1, 1)) / (2 * px)
    gy = (np.roll(hm, -1, 0) - np.roll(hm, 1, 0)) / (2 * px)
    N = np.stack([-gx, gy, np.ones_like(gx)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    return A, ruw, N


def scheuren(n=2048, maat=16.0):
    """Lijnen getekend op een vier keer verfijnde lijn, naadloos: elke streek ook over de rand heen."""
    m = n / maat
    C = np.zeros((n, n), np.float32)
    ruw = (
        np.stack([ruis(n, 9, 21), ruis(n, 9, 22)], -1) * 0.012 * m
        + np.stack([ruis(n, 60, 23), ruis(n, 60, 24)], -1) * 0.10 * m
    )

    def lijn(P, dik):
        P = np.asarray(P)
        s = np.linspace(0, len(P) - 1, len(P) * 30)
        q = np.stack([np.interp(s, np.arange(len(P)), P[:, k]) for k in (0, 1)], 1)
        q = q + ruw[(q[:, 1].astype(int)) % n, (q[:, 0].astype(int)) % n]
        for a in (-n, 0, n):
            for b in (-n, 0, n):
                cv2.polylines(C, [np.round((q + [a, b]) * 16).astype(np.int32)], False, 1.0, dik, cv2.LINE_AA, 4)

    # dwarsscheuren en een lange in de lengte (as 1 = rijrichting)
    for _ in range(5):
        x0, y0, L = R.uniform(0, n), R.uniform(0, n), R.uniform(1.2, 3.4) * m
        lijn([(x0 + t * L, y0 + R.normal(0, 0.05 * m)) for t in np.linspace(0, 1, 8)], 1)
    x0 = R.uniform(0, n)
    lijn([(x0 + 0.12 * m * np.sin(t * 2 * np.pi * 2), t * n) for t in np.linspace(0, 1, 40)], 1)
    # craquelé: randen van cellen van een centimeter of vijftien, op een paar plekken
    p = R.uniform(0, n, (int((maat / 0.17) ** 2), 2))
    y, x = np.mgrid[0:n, 0:n] + 0.5
    q = np.stack([x.ravel(), y.ravel()], 1) + ruw.reshape(-1, 2) * 1.6
    d, _ = cKDTree(rond(p, n)).query(q % n, k=2)
    net = np.clip(1 - (d[:, 1] - d[:, 0]) / 1.3, 0, 1).reshape(n, n)
    plek = np.clip((ruis(n, 95, 31) - 1.75) * 2.5, 0, 1)
    C = np.maximum(C, net * plek * 0.85)
    return np.clip(gaussian_filter(C, 0.6, mode="wrap") * 1.35, 0, 1)


def schrijf(naam, a, q=90):
    a = np.uint8(np.clip(a, 0, 1) * 255 + 0.5)
    cv2.imwrite(
        str(UIT / naam),
        a[..., ::-1] if a.ndim == 3 else a,
        [cv2.IMWRITE_JPEG_QUALITY, q, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444],
    )


def maak():
    UIT.mkdir(parents=True, exist_ok=True)
    A, ruw, N = steentjes()
    schrijf("asfalt.jpg", A, 88)
    schrijf("asfalt-ruw.jpg", cv2.resize(ruw, (512, 512), interpolation=cv2.INTER_AREA), 86)
    schrijf("asfalt-relief.jpg", N * 0.5 + 0.5, 88)
    n = 2048
    C = scheuren(n)
    k = 0.5 + 0.11 * ruis(n, 150, 41) + 0.07 * ruis(n, 45, 42) + 0.035 * ruis(n, 12, 43)
    druppel = np.zeros((n, n), np.float32)  # olie en teer: kleine donkere vlekken
    for _ in range(70):
        c = R.uniform(0, n, 2)
        s = R.uniform(2, 9) * (3 if R.random() < 0.1 else 1)
        for a in (-n, 0, n):
            for b in (-n, 0, n):
                cv2.ellipse(
                    druppel,
                    (int(c[0] + a), int(c[1] + b)),
                    (int(s), int(s * R.uniform(0.8, 1.6))),
                    R.uniform(0, 180),
                    0,
                    360,
                    float(R.uniform(0.3, 1)),
                    -1,
                    cv2.LINE_AA,
                )
    k -= 0.16 * gaussian_filter(druppel, 1.8, mode="wrap")
    waar = np.clip(0.5 + 0.4 * ruis(n, 210, 44), 0, 1)
    schrijf("wegleven.jpg", np.stack([k, C, waar], -1), 84)


if __name__ == "__main__":
    maak()
