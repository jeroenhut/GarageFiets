"""Beeld van een trainingsgebied: een maquette met de echte hoogtes, wegen en klimmen (15.4).

Voor de gebieden uit gebieden.json zitten de beelden al in web3d/gebieden/. Voor een eigen gebied, of een gebied dat bij het
maken van de app nog niet gemeten was, tekent de app het beeld zelf na het meten (trainen.py).

Werkwijze: hoogtes langs de wegen -> vloeiend hoogteraster in de kijkrichting -> bomen, huizen en akkers erop -> per
beeldkolom van voor naar achter de skyline volgen (zoals de oude vluchtsimulators). Alleen numpy, scipy en Pillow.
"""

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, zoom

BREED, HOOG = 1440, 540
KLIM, WEG = (255, 170, 48), (232, 226, 214)
# bos: aandeel van het land. waar: bos op de hoogte, op de helling of overal. heide/veen/rots: wat er boven op ligt.
AARD = {
    # golf: hoe heuvelachtig het land buiten de gemeten wegen is
    "stuwwal": {"bos": 0.46, "waar": "hoog", "naald": 0.45, "golf": 0.12},
    "heide": {"bos": 0.42, "waar": "hoog", "naald": 0.5, "golf": 0.12, "heide": 0.6},
    "limburg": {"bos": 0.13, "waar": "helling", "naald": 0.05, "golf": 0.34},
    "berg": {"bos": 0.45, "waar": "hoog", "naald": 0.55, "golf": 0.3},
    "harz": {"bos": 0.68, "waar": "hoog", "naald": 0.85, "golf": 0.45},
    "venen": {"bos": 0.42, "waar": "ruis", "naald": 0.85, "golf": 0.2, "veen": 0.62},
    "akker": {"bos": 0.16, "waar": "ruis", "naald": 0.15, "golf": 0.25},
    "grasberg": {"bos": 0.1, "waar": "laag", "naald": 0.1, "golf": 0.0},
    "alpen": {"bos": 0.5, "waar": "midden", "naald": 0.7, "golf": 0.35, "rots": 0.7},
}
STRAAT = ("straat", "straße", "strasse", "plein", "platz", "markt", "dorf", "rue ", "via ")


def _ruis(vorm, cel, rng):
    """Vloeiende ruis van -1 tot 1 met vlekken van 'cel' punten."""
    q = rng.standard_normal((int(vorm[0] / cel) + 4, int(vorm[1] / cel) + 4))
    q = zoom(q, cel, order=3, mode="nearest")[: vorm[0], : vorm[1]]
    return q / max(1e-6, np.abs(q).max())


def _hoogtes(P, h, vorm, stap, x0, y0):
    """Vloeiend vlak door losse punten: van grof naar fijn steeds het verschil bijwerken."""
    c = np.round((P[:, 0] - x0) / stap).astype(int)
    r = np.round((P[:, 1] - y0) / stap).astype(int)
    k = (c >= 0) & (c < vorm[1]) & (r >= 0) & (r < vorm[0])
    r, c, h = r[k], c[k], h[k]
    H = np.full(vorm, float(np.mean(h)))
    for s in (120, 60, 30, 15, 8, 4):
        som, tel = np.zeros(vorm), np.zeros(vorm)
        np.add.at(som, (r, c), h - H[r, c])
        np.add.at(tel, (r, c), 1.0)
        som, tel = gaussian_filter(som, s), gaussian_filter(tel, s)
        H += som / (tel + 0.02 * tel.max())
    leeg = np.ones(vorm, bool)
    leeg[r, c] = False
    return gaussian_filter(H, 2), distance_transform_edt(leeg)


def _recht(p, mx, my):
    """Kaarsrecht over ruim een halve kilometer: in 15.2 en 15.3 een meetfout, dus niet tekenen."""
    q = p * (mx, my)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    if d[-1] < 600:
        return False
    a = np.unwrap(np.arctan2(*np.diff(q, axis=0).T))
    s, lang = 0.0, 0.0
    for i in range(1, len(a)):
        s = s + d[i + 1] - d[i] if abs(a[i] - a[i - 1]) < 0.002 else 0.0
        lang = max(lang, s)
    return lang > 550


def _lijnen(net):
    klim = {i for k in net["klimmen"] for i in k["bogen"]}
    for i, e in enumerate(net["randen"]):
        p = np.asarray(e["p"], float)
        if len(p) > 1:
            yield p, e.get("naam") or "", i in klim, np.asarray(e["h"], float)


def maak(net, gebied, uit, aard=None, kijk=None):
    """net: net.json van het gebied. gebied: regel uit gebieden.json. uit: pad van de jpg."""
    soort = AARD[aard or gebied.get("aard") or "stuwwal"]
    rng = np.random.default_rng(sum(map(ord, gebied["id"])))
    R = gebied["straal"] * 1000.0
    lat0, lon0 = gebied["lat"], gebied["lon"]
    mx, my = 111320 * math.cos(math.radians(lat0)), 110574.0
    wegen = [(np.stack([(p[:, 0] - lon0) * mx, (p[:, 1] - lat0) * my], 1), n, k, h) for p, n, k, h in _lijnen(net)]
    P, Z = [], []
    for p, _, _, h in wegen:
        q = np.linspace(0, len(p) - 1, len(h))
        P.append(np.stack([np.interp(q, np.arange(len(p)), p[:, a]) for a in (0, 1)], 1))
        Z.append(h)
    if net.get("punten"):  # schets: bekende hoogtes zonder weg
        q = np.array(net["punten"], float)
        for _ in range(12):
            P.append(np.stack([(q[:, 0] - lon0) * mx, (q[:, 1] - lat0) * my], 1))
            Z.append(q[:, 2])
    P, Z = np.concatenate(P), np.concatenate(Z)
    R = min(R, 1.15 * float(np.percentile(np.hypot(*(P - np.median(P, 0)).T), 96)) + 300) / gebied.get("zoom", 1.25)
    mid = (P.max(0) + P.min(0)) / 2
    if gebied.get("kijkpunt"):
        a, b = gebied["kijkpunt"]
        mid = np.array([(b - lon0) * mx, (a - lat0) * my])
    # kijkrichting: vanaf de lage kant naar de hoge kant
    if kijk is None:
        kijk = gebied.get("kijk")
    if kijk is None:
        A = np.column_stack([P - mid, np.ones(len(P))])
        g = np.linalg.lstsq(A, Z, rcond=None)[0][:2]
        kijk = math.degrees(math.atan2(g[0], g[1]))
    a = math.radians(kijk)
    vooruit, rechts = np.array([math.sin(a), math.cos(a)]), np.array([math.cos(a), -math.sin(a)])

    def draai(p):
        return np.stack([(p - mid) @ rechts, (p - mid) @ vooruit], -1) / R

    # raster in de kijkrichting, eenheid = R
    stap, x0, y0, vorm = 0.0024, -2.3, -1.25, (1750, 1917)
    grof = 4
    vg = (vorm[0] // grof + 2, vorm[1] // grof + 2)
    H, ver = _hoogtes(draai(P), Z, vg, stap * grof, x0, y0)
    laag, hoog = np.percentile(Z, 2), np.percentile(Z, 99.5)
    verschil = max(12.0, hoog - laag)
    buiten = np.clip((ver * stap * grof - 0.12) / 0.5, 0, 1)
    H += buiten * verschil * soort["golf"] * (_ruis(vg, 62, rng) + 0.4 * _ruis(vg, 25, rng))
    if net.get("schets"):
        H += verschil * (0.07 * _ruis(vg, 34, rng) + 0.03 * _ruis(vg, 13, rng))
    if "rots" in soort:  # scherpe graten
        graat = 1 - np.abs(_ruis(vg, 46, rng)) * 2.4
        H += verschil * 0.2 * np.clip((H - laag) / verschil - 0.35, 0, 1) * (graat + 0.4 * _ruis(vg, 12, rng))
    water = gebied.get("waterpeil")
    nat = H < water + 1 if water else np.zeros(vg, bool)
    if water:
        H = np.maximum(H, water)
    n = np.clip((H - laag) / verschil, -0.2, 1.3)  # 0 = dal, 1 = top
    schaal = min(9.0, max(1.15, 0.2 * R / verschil)) / R
    H = (H - laag) * schaal

    def fijn(q, orde=1):
        return zoom(q, grof, order=orde)[: vorm[0], : vorm[1]]

    gy, gx = np.gradient(H, stap * grof)
    helling = np.hypot(gx, gy)
    vlek = 0.6 * _ruis(vg, 40, rng) + 0.4 * _ruis(vg, 14, rng)
    kans = {
        "hoog": n * 1.25 + 0.55 * vlek,
        "laag": -n * 2.5 + vlek,
        "helling": helling / max(1e-6, np.percentile(helling, 90)) + 0.4 * vlek,
        "midden": -np.abs(n - 0.42) * 1.5 + 0.5 * vlek,
        "ruis": vlek - np.clip(n - 0.55, 0, 1) * 2.2,
    }[soort["waar"]]
    r_, c_ = np.mgrid[: vg[0], : vg[1]] * stap * grof
    binnen = (np.abs(r_ + y0 - 0.1) < 1.1) & (np.abs(c_ + x0) < 1.2)
    bos = (kans > np.quantile(kans[binnen], 1 - soort["bos"])) & ~nat
    top = np.zeros(vg, bool)
    for wat in ("heide", "veen", "rots"):
        if wat in soort:
            top = n + 0.22 * vlek > soort[wat]
            bos &= ~(top & (vlek < (0.05 if wat == "heide" else 0.3)))
    # akkers en weilanden: percelen in stroken
    c, s = math.cos(0.5 - a), math.sin(0.5 - a)
    r_, c_ = np.mgrid[: vorm[0], : vorm[1]].astype(np.float32)
    krom = 9 * fijn(_ruis(vg, 60, rng))
    u, v = (c_ * c + r_ * s + krom) / 40, (r_ * c - c_ * s + krom) / 66
    v += 0.5 * (np.floor(u) % 2)
    vak = (np.floor(u).astype(int) * 7919 + np.floor(v).astype(int) * 104729) % 997
    rand = (np.minimum(u % 1, 1 - u % 1) < 0.03) | (np.minimum(v % 1, 1 - v % 1) < 0.02)
    gras = np.array(
        [
            (116, 142, 62),
            (131, 153, 68),
            (104, 133, 60),
            (145, 159, 76),
            (189, 171, 84),
            (205, 184, 98),
            (150, 137, 84),
            (124, 149, 72),
        ],
        np.float32,
    )
    if soort["waar"] == "midden":
        gras = gras[:4]
    K = gras[(vak % (len(gras) if soort["waar"] != "laag" else 6))]
    K = np.where(rand[..., None], K * 0.86, K)
    K *= (1 + 0.05 * fijn(_ruis(vg, 8, rng)))[..., None]
    if soort["waar"] == "laag":  # begraasde afvalberg
        K = np.where((fijn(n) > 0.14)[..., None], np.float32((128, 152, 70)), K)
    if "heide" in soort:
        K = np.where(
            fijn(top.astype(float))[..., None] > 0.5, np.float32((150, 116, 112)) + 16 * krom[..., None] / 9, K
        )
    if "veen" in soort:
        K = np.where(fijn(top.astype(float))[..., None] > 0.5, np.float32((176, 158, 96)) + 14 * krom[..., None] / 9, K)
    if "rots" in soort:
        m = np.clip(fijn((n - soort["rots"]) * 5 + vlek), 0, 1)[..., None]
        K = K * (1 - m) + np.float32((158, 150, 138)) * m
    K += 9 * gaussian_filter(rng.standard_normal(vorm), 1.4)[..., None] * (3 if top.any() else 1.5)
    K = np.where(fijn(bos.astype(float))[..., None] > 0.5, np.float32((62, 84, 42)), K)
    if water:
        K = np.where(fijn(nat.astype(float))[..., None] > 0.5, np.float32((74, 124, 150)), K)

    # wegen en klimmen
    beeld = Image.new("L", (vorm[1], vorm[0]))
    oranje = Image.new("L", (vorm[1], vorm[0]))
    huizen = []
    for p, naam, klim, _ in wegen:
        if net.get("info", {}).get("regels") == 2 and _recht(p, 1, 1):
            continue
        q = (draai(p) - (x0, y0)) / stap
        ImageDraw.Draw(oranje if klim else beeld).line(
            [tuple(w) for w in q], fill=255, width=5 if klim else 3, joint="curve"
        )
        if any(w in naam.lower() for w in STRAAT):
            huizen.append(q)
    vrij = np.asarray(beeld, np.float32) + np.asarray(oranje, np.float32)
    H = fijn(H, 1).astype(np.float32)
    H = gaussian_filter(H, 2)
    ruw = H.copy()
    dicht = gaussian_filter((vrij > 0).astype(np.float32), 2.2) > 0.05

    # huizen langs de straten: rood dak, lichte voorgevel
    bebouwd = np.zeros(vorm, bool)
    for q in huizen:
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        for t in np.arange(6, d[-1], 13):
            i = min(len(q) - 2, np.searchsorted(d, t) - 1)
            e = q[i + 1] - q[i]
            e = e / max(1e-6, np.hypot(*e))
            for kant in (-1, 1):
                if rng.random() < 0.3:
                    continue
                m = q[i] + e * (t - d[i]) + kant * np.array([-e[1], e[0]]) * (9 + 5 * rng.random())
                b, l = rng.integers(3, 5), rng.integers(3, 6)
                x, y = int(m[0]), int(m[1])
                if not (8 < x < vorm[1] - 8 and 8 < y < vorm[0] - 8) or dicht[y - l : y + l, x - b : x + b].any():
                    continue
                if bebouwd[y - l : y + l, x - b : x + b].any():
                    continue
                vloer, w = ruw[y, x], 0.0085 + 0.003 * rng.random()
                nok = np.abs(np.arange(-b, b)) / b
                H[y - l : y + l, x - b : x + b] = vloer + w + 0.007 * (1 - nok)
                rood = np.float32([(178, 84, 58), (152, 74, 58), (120, 104, 98), (190, 104, 68)][rng.integers(4)])
                K[y - l : y + l, x - b : x + b] = rood
                K[y - l, x - b : x + b] = (236, 224, 202)
                bebouwd[y - l - 3 : y + l + 3, x - b - 3 : x + b + 3] = True

    # bomen: elk een bol of een kegel op het raster
    af = 5
    ry, rx = np.mgrid[0 : vorm[0] : af, 0 : vorm[1] : af]
    ry = (ry + rng.integers(-3, 4, ry.shape)).ravel()
    rx = (rx + rng.integers(-3, 4, rx.shape)).ravel()
    ok = (ry > 6) & (rx > 6) & (ry < vorm[0] - 7) & (rx < vorm[1] - 7)
    ry, rx = ry[ok], rx[ok]
    los = rng.random(len(ry)) < 0.012  # losse bomen in het veld
    ok = (
        (bos[ry // grof, rx // grof] | (los & ~nat[ry // grof, rx // grof] & ~top[ry // grof, rx // grof]))
        & ~dicht[ry, rx]
        & ~bebouwd[ry, rx]
    )
    ry, rx = ry[ok], rx[ok]
    naald = rng.random(len(ry)) < soort["naald"]
    maat = 0.8 + 0.45 * rng.random(len(ry))
    dy, dx = (w.ravel() for w in np.mgrid[-4:5, -4:5])
    af2 = np.hypot(dy, dx)[None] / (np.where(naald, 2.7, 3.5) * maat)[:, None]
    bult = (
        np.where(naald[:, None], 0.0215 * (1 - af2), 0.0045 + 0.0120 * np.sqrt(np.clip(1 - af2**2, 0, 1)))
        * maat[:, None]
    )
    wh = np.where(af2 < 1, ruw[ry, rx][:, None] + bult, -9)
    idx = ((ry[:, None] + dy) * vorm[1] + rx[:, None] + dx).ravel()
    oud = H.ravel().copy()
    np.maximum.at(H.ravel(), idx, wh.ravel().astype(np.float32))
    tint = np.where(naald[:, None], np.float32((38, 64, 42)), np.float32((76, 100, 42))) * (
        0.85 + 0.35 * rng.random((len(ry), 1))
    )
    tint = tint + np.float32((26, 10, -4)) * (rng.random((len(ry), 1)) < 0.2)
    win = wh.ravel() >= H.ravel()[idx] - 1e-6
    KK = K.reshape(-1, 3)
    KK[idx[win]] = np.repeat(tint, len(dx), 0)[win]
    del oud

    # wegen bovenop, naar de horizon toe steeds flauwer
    dof = np.clip((vorm[0] * 0.8 - np.arange(vorm[0], dtype=np.float32)) / 300, 0, 1)[:, None, None]
    for im, kleur in ((beeld, WEG), (oranje, KLIM)):
        m = np.asarray(im, np.float32)[..., None] / 255 * dof
        K = K * (1 - m) + np.float32(kleur) * m

    # licht: lage zon van links, schaduw via de hoogste lijn vanaf links
    zon = np.array([-0.80, -0.30, 0.52])
    zon /= np.linalg.norm(zon)
    gy, gx = np.gradient(H, stap)
    N = np.stack([-gx, -gy, np.ones_like(gx)], -1) / np.sqrt(gx**2 + gy**2 + 1)[..., None]
    val = np.clip(N @ zon, 0, 1)
    helt = 0.40 * stap  # zo snel daalt een zonnestraal per rasterpunt
    lijn = H + np.arange(vorm[1], dtype=np.float32) * helt
    schaduw = np.clip((np.maximum.accumulate(lijn, 1) - lijn) / 0.005, 0, 1)
    licht = val * (1 - 0.93 * gaussian_filter(schaduw, 0.8))
    hemel = 0.55 + 0.45 * N[..., 2]
    K = K / 255
    K = K**1.9 * (
        licht[..., None] * np.float32((1.62, 1.36, 1.02)) * 1.25 + hemel[..., None] * np.float32((0.34, 0.41, 0.52))
    )
    gloed = np.asarray(oranje, np.float32)[..., None] / 255 * dof
    K = K * (1 - 0.6 * gloed) + np.float32((1.0, 0.42, 0.06)) * 0.6 * gloed

    # camera
    S = 2
    W, Hb = BREED * S, HOOG * S
    f = W * 1.02
    oog = np.array([0.0, -2.3, 0.47 + 0.8 * float(H[: vorm[0] // 3].mean())])
    kim = Hb * 0.1  # hoogte van de horizon in beeld
    za, zb = 1.05, 45.0  # voorbij het raster spiegelt het land zich; daar ligt alles al in de nevel
    t = np.linspace(0, 1, 2000)
    diep = 1 / ((1 - t) / za + t / zb)
    kol = (np.arange(W) + 0.5 - W / 2) / f
    gc = (diep[:, None] * kol[None] - x0) / stap
    gr = np.broadcast_to(((diep + oog[1] - y0) / stap)[:, None], gc.shape)

    def spiegel(q, n):
        q = np.mod(q, 2 * n - 2)
        return np.where(q > n - 1, 2 * n - 2 - q, q)

    ver = np.clip((gr / vorm[0] - 0.8) / 0.2, 0, 1)  # achter het gebied vlakker, en zonder wegen
    gr, gc = spiegel(gr, vorm[0]), spiegel(gc, vorm[1])
    hh = map_coordinates(H, [gr, gc], order=1, mode="nearest") * (1 - 0.6 * ver)
    # camera iets omlaag gekanteld: benaderd door de horizon hoog in beeld te leggen
    ys = kim + f * (oog[2] - hh) / diep[:, None] * 0.93
    zicht = np.minimum.accumulate(ys, 0)  # hoogste beeldpunt tot nu toe
    rijen = np.arange(Hb) + 0.5
    stapnr = np.empty((Hb, W), int)
    for k in range(W):
        stapnr[:, k] = np.searchsorted(-zicht[:, k], -rijen)
    land = stapnr < len(diep)
    st = np.minimum(stapnr, len(diep) - 1)
    kk = np.arange(W)[None]
    waar = [gr[st, kk], gc[st, kk]]
    B = np.stack([map_coordinates(K[..., q], waar, order=1, mode="nearest") for q in range(3)], -1)
    d = diep[st]
    nevel = (1 - np.exp(-np.clip(d - 2.1, 0, None) * 0.19))[..., None]
    zonkant = np.clip(1 - np.arange(W) / W, 0, 1)[None, :, None] ** 1.5
    mist = np.float32((0.66, 0.75, 0.82)) * (1 - zonkant) + np.float32((1.02, 0.84, 0.62)) * zonkant
    B = B * (1 - nevel) + mist * nevel
    # lucht
    h_ = np.clip(1 - (rijen / (kim * 1.02)), 0, 1)[:, None, None]
    lucht = mist * (1 - h_**0.75) + np.float32((0.30, 0.47, 0.70)) * h_**0.75
    wolk = np.zeros((Hb, W))
    for cy, cx, w in ((90, 900, 1.0), (40, 330, 0.55), (18, 120, 0.3)):
        q = rng.standard_normal((Hb // cy + 4, W // cx + 4))
        wolk += w * zoom(q, (cy, cx), order=3, mode="nearest")[:Hb, :W]
    lucht = lucht + (np.clip(wolk * 0.3 - 0.06, 0, 0.42) * np.clip(h_[..., 0] * 2.6, 0, 1) ** 1.5)[
        ..., None
    ] * np.float32((1.0, 0.93, 0.84))
    B = np.where(land[..., None], B, lucht)
    B = np.clip(B, 0, None)
    B = (B * (1 + B / 4)) / (1 + B * 0.55)  # zachte schouder in het licht
    B = np.clip(B, 0, 1) ** (1 / 2.0)
    grijs = B.mean(-1, keepdims=True)
    B = np.clip(grijs + (B - grijs) * 1.12, 0, 1)
    im = Image.fromarray((B * 255).astype(np.uint8)).resize((BREED, HOOG), Image.LANCZOS)
    Path(uit).parent.mkdir(parents=True, exist_ok=True)
    im.save(uit, quality=84, optimize=True, progressive=True)


if __name__ == "__main__":
    import sys

    net, gid, uit = sys.argv[1:4]
    alle = json.loads((Path(__file__).parent / "gebieden.json").read_text("utf8"))
    maak(json.loads(Path(net).read_text("utf8")), next(g for g in alle if g["id"] == gid), uit)
