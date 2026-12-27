"""Straatbeelden analyseren (eigen foto's in bibliotheek/straatbeelden, zie bronnen.photos):
wat zie je links en rechts van de weg, welke kleur hebben gevels en wegdek, en welk soort object is een kaartobject.

Beeldanalyse per zijkant (snel, geen extra model nodig):
- groen: pixels met bladkleur; boven in het beeld = bomen, onder = heg/berm
- bebouwd: niet-groen, niet-lucht, met structuur -> gevelkleur = mediaan van die pixels
- wegkleur: stukje wegdek recht voor de camera (rood = fietspad, bruin = klinkers)
"""

from __future__ import annotations


import math

import cv2
import numpy as np


def equirect_to_perspective(img, yaw_deg, hfov_deg, out_w, out_h, pitch_deg=0.0):
    """Snij een perspectiefbeeld uit een equirectangulaire pano. yaw t.o.v. het pano-midden."""
    H, W = img.shape[:2]
    f = (out_w / 2) / math.tan(math.radians(hfov_deg) / 2)
    xs = np.arange(out_w) - out_w / 2 + 0.5
    ys = np.arange(out_h) - out_h / 2 + 0.5
    x, y = np.meshgrid(xs, ys)
    z = np.full_like(x, f)
    # pitch (om x-as), dan yaw (om y-as)
    p = math.radians(pitch_deg)
    y2 = y * math.cos(p) - z * math.sin(p)
    z2 = y * math.sin(p) + z * math.cos(p)
    yw = math.radians(yaw_deg)
    x3 = x * math.cos(yw) + z2 * math.sin(yw)
    z3 = -x * math.sin(yw) + z2 * math.cos(yw)
    lon = np.arctan2(x3, z3)  # -pi..pi, 0 = midden pano
    lat = np.arctan2(y2, np.sqrt(x3**2 + z3**2))
    mapx = ((lon / (2 * math.pi)) + 0.5) * W
    mapy = ((lat / math.pi) + 0.5) * H
    return cv2.remap(
        img, mapx.astype(np.float32), mapy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP
    )


def _masks(img):
    """Verdeelt een straatbeeld in groen, lucht en bebouwing, op kleur en textuur. -> drie maskers"""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    veg = (h >= 22) & (h <= 95) & (s >= 45) & (v >= 30)
    sky = ((h >= 90) & (h <= 135) & (s >= 25) & (v >= 120)) | ((s < 30) & (v > 205))
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    tex = np.abs(cv2.Laplacian(g, cv2.CV_32F)) > 8
    built = ~veg & ~sky & tex & (v > 35)
    return veg, sky, built


def side_stats(view: np.ndarray, lab: np.ndarray | None = None) -> dict:
    """Analyse van één zijbeeld (kijkrichting links of rechts van de weg).
    lab: optioneel labelbeeld (kanalen groen/lucht/gebouw) uit een eigen segmentatie."""
    H = view.shape[0]
    if lab is not None:
        veg, sky, built = lab[..., 0] > 127, lab[..., 1] > 127, lab[..., 2] > 127
    else:
        veg, sky, built = _masks(view)
    top, mid, low = (
        slice(int(H * 0.05), int(H * 0.45)),
        slice(int(H * 0.25), int(H * 0.7)),
        slice(int(H * 0.5), int(H * 0.8)),
    )
    out = {
        "veg_high": float(veg[top].mean()),
        "veg_low": float(veg[low].mean()),
        "built": float(built[mid].mean()),
        "sky": float(sky[top].mean()),
    }
    px = view[mid][built[mid]]
    out["color"] = (np.median(px, axis=0)[::-1] / 255).round(3).tolist() if len(px) > 200 else None
    out["quality"] = float(np.clip(np.std(view.astype(np.float32)) / 43, 0.22, 1))
    if len(px) > 200:
        b, g, r = px.astype('f').T
        out["brick"] = float(((r > g * 1.22) & (g > b * 0.98) & (r > 74) & (r < 219) & (r - b > 33)).mean())
    roof = view[top][built[top]]
    if len(roof) > 160:
        b, g, r = roof.astype('f').T
        out["roof_warm"] = float(((r > g * 1.35) & (r - b > 42) & (r > 82)).mean())
    b, g, r = np.moveaxis(view[low].astype('f'), -1, 0)
    out["dry"] = float(((r > g * 0.96) & (g > b * 1.35) & (r > 109) & ~built[low]).mean())
    return out


def road_color(view_fwd: np.ndarray):
    H, W = view_fwd.shape[:2]
    patch = view_fwd[int(H * 0.82) : int(H * 0.95), int(W * 0.42) : int(W * 0.58)]
    if patch.size == 0:
        return None
    c = np.median(patch.reshape(-1, 3), axis=0)[::-1] / 255
    return c.round(3).tolist()


def _views(img, is_pano, yaw_rel, interp=None):
    """Haalt uit een straatbeeld wat links, rechts en vooruit te zien is. Een panorama wordt gedraaid naar de
    rijrichting; een gewone foto wordt in drieën gedeeld."""
    if is_pano or img.shape[1] >= 1.9 * img.shape[0]:
        return (
            equirect_to_perspective(img, yaw_rel - 90, 90, 320, 240),
            equirect_to_perspective(img, yaw_rel + 90, 90, 320, 240),
            equirect_to_perspective(img, yaw_rel, 80, 320, 240, pitch_deg=12),
        )
    small = cv2.resize(
        img, (480, int(480 * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA if interp is None else interp
    )
    W = small.shape[1]
    return small[:, : W // 3], small[:, 2 * W // 3 :], small


def analyze_image(img: np.ndarray, is_pano: bool, yaw_rel: float, labels: np.ndarray | None = None) -> dict:
    """yaw_rel: rijrichting t.o.v. het midden van het beeld (graden).
    labels: labelbeeld met dezelfde verhouding als img (zie label_image); zonder: kleurregels."""
    left, right, fwd = _views(img, is_pano, yaw_rel)
    if labels is not None:
        if labels.shape[:2] != img.shape[:2]:
            labels = cv2.resize(labels, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        ll, lr, _ = _views(labels, is_pano, yaw_rel, cv2.INTER_NEAREST)
        return {"left": side_stats(left, ll), "right": side_stats(right, lr), "road": road_color(fwd), "src": "labels"}
    return {"left": side_stats(left), "right": side_stats(right), "road": road_color(fwd), "src": "kleur"}


# ------------------------------------------------------------------ objecten uit kaartlagen
# Objectklassen in de Mapillary/Vistas-naamgeving (gebruikt door veel open straatbeeld-datasets),
# vertaald naar Garagefiets-objectsoorten. Gebruikt door app3d.bronnen voor lokale vectortegels.

FEATURE_MAP = [
    ("object--street-light", "lamp"),
    ("object--support--utility-pole", "pole"),
    ("object--bench", "bench"),
    ("object--fire-hydrant", "hydrant"),
    ("object--trash-can", "bin"),
    ("object--bike-rack", "rack"),
    ("object--mailbox", "mailbox"),
    ("object--traffic-light", "trafficlight"),
    ("object--sign--advertisement", None),
    ("regulatory--", "sign_reg"),
    ("warning--", "sign_warn"),
    ("information--", "sign_info"),
    ("complementary--", "sign_info"),
]


def feature_kind(value: str):
    for prefix, kind in FEATURE_MAP:
        if value.startswith(prefix):
            return kind
    return None
