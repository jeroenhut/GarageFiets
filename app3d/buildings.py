"""Huizen met echte details: ramen met kozijn, glas en vensterbank, luiken, deuren, balkons, plint, dakoverstek,
dakpannen en schoorstenen. Stijl volgt de streek (Italiaanse meren/Middellandse Zee, Alpen, Midden-Europa,
Noord-Europa) en de kleur uit eigen straatbeelden of de luchtfoto.

Uitvoer per materiaal (de speler geeft elk materiaal een echte PBR-textuur): lijsten van driehoeken met uv in meters
en een kleur per hoekpunt (tint).
"""

from __future__ import annotations

import math

import numpy as np

from . import bouwstijl

MATS = (
    "plaster",
    "brick",
    "stone",
    "wood",
    "trim",
    "glass",
    "shutter",
    "door",
    "roof_tile",
    "roof_slate",
    "metal",
    "concrete",
)
GEEN_SCHERM = ("modern", "galerijflat", "appartementen", "portiekflat", "blok", "kantoor", "boerderij", "oud")
SHUTTERS = {
    "med": [
        (0.20, 0.36, 0.22),
        (0.42, 0.28, 0.16),
        (0.36, 0.42, 0.46),
        (0.55, 0.52, 0.45),
        (0.30, 0.20, 0.14),
        (0.62, 0.60, 0.55),
        (0.15, 0.28, 0.20),
    ],
    "alps": [(0.20, 0.38, 0.24), (0.58, 0.18, 0.14), (0.40, 0.26, 0.15)],
    "central": [(0.30, 0.30, 0.30), (0.95, 0.95, 0.93)],
    "north": [(0.95, 0.95, 0.93)],
    "nordic": [(0.95, 0.95, 0.93)],
}
PLASTER = {
    "med": [
        (0.88, 0.72, 0.50),
        (0.85, 0.62, 0.45),
        (0.90, 0.82, 0.66),
        (0.80, 0.52, 0.36),
        (0.90, 0.86, 0.76),
        (0.90, 0.74, 0.38),
        (0.76, 0.42, 0.30),
        (0.88, 0.68, 0.56),
        (0.82, 0.78, 0.62),
        (0.68, 0.58, 0.46),
        (0.84, 0.70, 0.52),
        (0.82, 0.66, 0.40),
        (0.78, 0.66, 0.50),
    ],  # oker, perzik, zand - zoals aan het Comomeer
    "alps": [(0.96, 0.95, 0.92), (0.93, 0.90, 0.84), (0.90, 0.86, 0.76)],
    "central": [(0.92, 0.90, 0.86), (0.85, 0.82, 0.76), (0.80, 0.78, 0.74)],
    "north": [(0.90, 0.89, 0.86), (0.95, 0.94, 0.90)],
    # Scandinavië: geschilderd hout (falunrood, oker, wit, grijsblauw)
    "nordic": [(0.55, 0.16, 0.12), (0.55, 0.16, 0.12), (0.90, 0.74, 0.36), (0.94, 0.93, 0.90), (0.55, 0.62, 0.66)],
}


def region(lat: float, lon: float, ele: float = 0.0) -> str:
    """Bouwstijl van de streek. Hoog in de bergen (Alpen, Pyreneeën, Dolomieten) altijd de Alpenstijl."""
    mountains = (44.0 <= lat <= 48.2 and 5.0 <= lon <= 16.8) or (42.3 <= lat <= 43.4 and -2.0 <= lon <= 3.2)
    if mountains and ele > 800:
        return "alps"
    if 44.0 <= lat <= 46.4 and 5.5 <= lon <= 7.5:  # Franse Alpen (Alpe d'Huez, Galibier, Annecy)
        return "alps"
    if 46.3 <= lat <= 47.2 and 10.2 <= lon <= 13.0:  # Dolomieten, Stelvio, Zuid-Tirol
        return "alps"
    if lat < 46.6 and -10 < lon < 30 and (lat < 44.5 or 6.3 < lon < 14.5):
        return "med"  # Italiaanse meren, Middellandse Zee
    if 45.5 <= lat <= 48.2 and 5.5 <= lon <= 16.8:
        return "alps"
    if lat > 57.0 or (lat > 55.3 and lon > 12.5):
        return "nordic"  # Zweden, Noorwegen, Finland
    if lat > 50.5:
        return "north"  # NL, Noord-Duitsland, Denemarken, VK: baksteen
    return "central"


class Out:
    """Verzamelt driehoeken per materiaal."""

    def __init__(self):
        self.d = {m: ([], [], []) for m in MATS}
        self.rook = []  # monding van elke schoorsteen (15.0); de speler laat er een deel van roken

    def tri(self, mat, pts, uvs, col):
        P, U, C = self.d.setdefault(mat, ([], [], []))
        P.extend(pts)
        U.extend(uvs)
        C.extend([col] * len(pts))

    def quad(self, mat, p0, p1, p2, p3, col, uv=None):
        """p0 linksonder, p1 rechtsonder, p2 rechtsboven, p3 linksboven (van buiten gezien)."""
        if uv is None:
            w, h = np.linalg.norm(p1 - p0), np.linalg.norm(p3 - p0)
            uv = [(0, 0), (w, 0), (w, h), (0, h)]
        if mat == "glass" and abs(p3[1] - p0[1]) > 0.3:
            # de speler tekent achter elke ruit een kamer (ruit() in gpu.js) en moet weten hoe groot de ruit is.
            # Blauw boven 0,7 = 'hier staat een maat'; glas heeft zelf geen puntkleur nodig.
            col = np.array([min(1, np.linalg.norm(p1 - p0) / 8), min(1, np.linalg.norm(p3 - p0) / 8), 0.85])
        self.tri(mat, [p0, p1, p2, p0, p2, p3], [uv[0], uv[1], uv[2], uv[0], uv[2], uv[3]], col)

    def box(self, mat, c, t, n, sx, sy, sz, col, back=False):
        """Blok met middelpunt c; t = richting langs de muur, n = naar buiten, omhoog = y. Achterkant alleen op verzoek."""
        # Per wereld gaat het om honderdduizenden blokjes; met losse getallen is dat ruim drie keer zo snel als met numpy.
        ax, ay, az = (float(v) * sx / 2 for v in t)
        nx, ny, nz = (float(v) * sz / 2 for v in n)
        cx, cy, cz = (float(v) for v in c)
        hy = sy / 2
        A, B = math.sqrt(ax * ax + ay * ay + az * az) * 2, math.sqrt(nx * nx + ny * ny + nz * nz) * 2

        def P(a, b, d):
            return cx + a * ax + d * nx, cy + a * ay + b * hy + d * ny, cz + a * az + d * nz

        p = {(a, b, d): P(a, b, d) for a in (-1, 1) for b in (-1, 1) for d in (-1, 1)}
        vlakken = [
            ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1), A, sy),  # voor
            ((-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1), A, B),  # boven
            ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1), A, B),  # onder
            ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1), B, sy),  # links
            ((1, -1, 1), (1, -1, -1), (1, 1, -1), (1, 1, 1), B, sy),  # rechts
        ]
        if back:
            vlakken.append(((1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1), A, sy))
        for k0, k1, k2, k3, w, h in vlakken:
            p0, p1, p2, p3 = p[k0], p[k1], p[k2], p[k3]
            if mat == "glass" and abs(p3[1] - p0[1]) > 0.3:
                self.quad(mat, *(np.array(q) for q in (p0, p1, p2, p3)), col)
                continue
            self.tri(mat, (p0, p1, p2, p0, p2, p3), ((0, 0), (w, 0), (w, h), (0, 0), (w, h), (0, h)), col)


def style_for(reg: str, tags: dict, fac: np.ndarray, rng) -> dict:
    """Kleur, muur, dak en indeling van een eenvoudig gebouw. Eerst de tags van de kaart, dan de kleur van de luchtfoto
    of het straatbeeld (`fac`), en anders wat in de streek gewoon is."""
    b = tags.get("building", "yes")
    mat_tag = (tags.get("building:material") or tags.get("building:facade:material") or "").lower()
    r, g, bl = fac
    brickish = r > g * 1.18 and g > bl * 1.02 and (r - bl) > 0.18 and r < 0.75
    if "brick" in mat_tag or (brickish and reg in ("north", "central")):
        wall = "brick"
    elif "stone" in mat_tag:
        wall = "stone"
    elif "wood" in mat_tag:
        wall = "wood"
    else:
        wall = {
            "north": "brick" if rng.random() < 0.7 else "plaster",
            "central": "brick" if rng.random() < 0.35 else "plaster",
            "alps": "plaster",
            "med": "stone" if rng.random() < 0.12 else "plaster",
            "nordic": "wood" if rng.random() < 0.8 else "plaster",
        }[reg]
    if b in ("industrial", "warehouse", "garage", "garages", "shed", "service"):
        wall = "concrete"
    pl = np.array(PLASTER[reg][rng.integers(len(PLASTER[reg]))])
    # kleur: vooral uit het palet van de streek (de gemeten kleur uit foto/luchtfoto is vaak grauw), plus wat spreiding
    tint = (
        np.clip(0.75 * pl + 0.25 * fac * 1.15 + rng.normal(0, 0.03, 3), 0.25, 0.98)
        if wall == "plaster" or reg == "nordic"
        else np.clip(np.array([0.95, 0.93, 0.9]) + rng.normal(0, 0.04, 3), 0.6, 1.0)
    )
    shut = reg in ("med", "alps") or (reg == "central" and rng.random() < 0.3)
    return {
        "wall": wall,
        "tint": tint,
        "shutters": shut and wall != "concrete",
        "shutter_col": np.array(SHUTTERS[reg][rng.integers(len(SHUTTERS[reg]))]),
        "roof": "roof_slate" if reg == "alps" and rng.random() < 0.55 else "roof_tile",
        "wood_top": reg == "alps" and rng.random() < 0.4,
        "balcony": reg in ("med", "alps") and rng.random() < 0.6,
        "hip": rng.random() < {"med": 0.6, "alps": 0.15, "central": 0.3, "north": 0.15, "nordic": 0.05}.get(reg, 0.2),
        "spacing": float(rng.uniform(2.5, 3.7)),
        "win_w": float(rng.uniform(0.8, 1.3)),
        "win_h": float(rng.uniform(1.15, 1.7)),
        "shutter_open": rng.random() < 0.7,
        "shop": b in ("retail", "commercial") or bool(tags.get("shop") or tags.get("amenity")) or rng.random() < 0.15,
        "plain": b
        in ("industrial", "warehouse", "garage", "garages", "shed", "barn", "farm_auxiliary", "greenhouse", "service"),
    }


def ramen_ver(o: Out, a, b, base, top, outward, st, burcht=False):
    """Ramen voor een gevel die je alleen van ver ziet: een lijst en een ruit, vier driehoeken per raam. Zonder dit is een
    groot gebouw op een heuvel een blinde muur (15.12.1). Geeft het aantal ramen."""
    L, H = float(np.linalg.norm(b - a)), top - base
    if L < 2.4 or H < 2.5 or st["plain"] and not burcht:
        return 0
    t, n, up = np.array([b[0] - a[0], 0, b[1] - a[1]]) / L, np.array([outward[0], 0, outward[1]]), np.array([0, 1.0, 0])
    lagen = max(1, min(12, round((H - 0.3) / (3.7 if burcht else 3.0))))
    fh = (H - 0.3) / lagen
    m = max(1, min(30, int((L - 0.6) // (3.6 if burcht else max(2.5, st.get("spacing", 3.0))))))
    w, h = min(1.25, L / m * 0.45), min(fh * 0.56, 2.0 if burcht else 1.5)
    trim = np.asarray(st.get("trim", (0.9, 0.9, 0.87)), float)
    for f in range(lagen):
        y = base + 0.3 + f * fh + (fh - h) * 0.55
        for k in range(m):
            c = np.array([a[0], 0, a[1]]) + t * L * (k + 0.5) / m
            # ruim voor de muur: op 200 m ziet de diepte van het beeld een paar centimeter verschil niet meer
            for mat, extra, uit, kleur in (
                ("trim", 0.13, 0.07, trim),
                ("glass", 0.0, 0.14, np.array([0.1, 0.12, 0.14])),
            ):
                p, q = c - t * (w / 2 + extra) + n * uit, c + t * (w / 2 + extra) + n * uit
                y0, y1 = up * (y - extra), up * (y + h + extra)
                o.quad(mat, p + y0, q + y0, q + y1, p + y1, kleur)
    return lagen * m


def facade(o: Out, a, b, base, top, outward, st, rng, *, detailed: bool, street: bool, door: bool, puien=()):
    """Eén gevel van a naar b (x,z). outward = 2D-normaal naar buiten. puien = [(s0, s1), ...]: stukken begane grond
    (meters vanaf a) waar de speler een pui tekent (functies.py, puien.js); daar komen geen ramen, deur of luifel."""
    a3, b3 = np.array([a[0], 0, a[1]]), np.array([b[0], 0, b[1]])
    L = float(np.linalg.norm(b3 - a3))
    if L < 0.2:
        return
    t = (b3 - a3) / L
    n = np.array([outward[0], 0, outward[1]])
    up = np.array([0, 1.0, 0])
    H = top - base
    wall_mat = st["wall"]
    floors = max(1, int(round((H - 0.3) / 3.0)))
    fh = (H - 0.3) / floors
    # wand (met houten bovenverdieping in de Alpen)
    split = base + 0.3 + fh * (floors - 1) if st["wood_top"] and floors >= 2 else top

    def wall(y0, y1, mat, col):
        o.quad(mat, a3 + up * y0, b3 + up * y0, b3 + up * y1, a3 + up * y1, col, [(0, y0), (L, y0), (L, y1), (0, y1)])

    wall(base, split, wall_mat, st["tint"])
    if split < top:
        wall(split, top, "eu_lariks" if "zone" in st else "wood", np.array([0.85, 0.78, 0.68]))
    # plint
    if (wall_mat in ("plaster", "brick") or "zone" in st and detailed) and H > 2.5 and not st.get("bouw"):
        o.box("stone", (a3 + b3) / 2 + up * (base + 0.38) + n * 0.03, t, n, L, 0.56, 0.06, np.array([0.72, 0.69, 0.64]))
        if street and "zone" in st and st["accent"] not in ("kroon", "blok", "luiken", "trap", "vakwerk"):
            # hoekstenen: om en om lang en kort (de andere stijlen hebben ze al in architecture)
            hoek = np.random.default_rng(abs(int(1000 * (a[0] + 3 * a[1]))))
            if hoek.random() < 0.42:
                kleur = np.array([0.74, 0.70, 0.62]) * hoek.uniform(0.8, 1.05)
                for u in (0.0, 1.0):
                    for k in range(min(26, int((H - 0.75) / 0.4))):
                        w = 0.52 if k % 2 else 0.34
                        x = a3 + t * (w / 2 - 0.03 if u == 0 else L - w / 2 + 0.03)
                        o.box("stone", x + up * (base + 0.87 + k * 0.4) + n * 0.035, t, n, w, 0.37, 0.07, kleur)
    # ramen per verdieping
    spacing = st.get("spacing", 3.1)
    m = max(1, int((L - 0.8) // spacing))
    first = (L - (m - 1) * spacing) / 2
    if (
        detailed
        and st.get("bouw")
        and L > 2.2
        and not (puien and st["bouw"] not in ("galerijflat", "appartementen", "portiekflat", "blok"))
    ):
        waar = first + [0, m // 2, m - 1][st["door_side"]] * spacing if door else None
        bouwstijl.versier(o, a3, t, n, base, top, L, st, street, door, fh, floors, waar)
        if st.get("strook"):
            bouwstijl.strook(o, a3, t, n, base, top, L, st, fh, floors, puien)
            return
    elif detailed and "zone" in st and L > 2.9 and not puien and not st.get("bouw"):
        architecture(o, a3, t, n, base, top, L, st, street, door, fh, floors)
        if door:
            frontage(o, a3, t, n, base, top, L, st, fh, floors)
    if not detailed or L < 2.2 or st["plain"]:
        return
    door_k = m // 2 if door else -1
    glass, trim = np.array([0.10, 0.12, 0.14]), np.array([0.94, 0.94, 0.92])
    if "zone" in st:
        trim = st["trim"]
        if door:
            door_k = [0, m // 2, m - 1][st["door_side"]]
        if (
            door
            and not puien
            and L > 3
            and H > 2.7
            and st["accent"] in ("portiek", "veranda", "chalet", "luifel", "daklijst")
        ):
            x = a3 + t * (first + door_k * spacing)
            depth = 1.16 if st["accent"] in ("veranda", "chalet") else 0.68
            span = min(3.6 if depth > 1 else 1.75, spacing * 1.1)
            o.box("eu_eiken", x + up * (base + 2.78) + n * depth * 0.5, t, n, span, 0.14, depth, trim)
            o.box("trim", x + up * (base + 2.74) + n * depth, t, n, span + 0.08, 0.16, 0.09, trim)
            if depth > 1:
                for side in (-1, 1):
                    o.box(
                        "trim",
                        x + up * (base + 1.47) + t * side * (span * 0.5 - 0.13) + n * 0.99,
                        t,
                        n,
                        0.12,
                        2.52,
                        0.12,
                        trim,
                    )
    for f in range(floors):
        y0 = base + 0.3 + f * fh
        for k in range(m):
            cx = first + k * spacing
            c = a3 + t * cx
            if f == 0 and any(s0 - 0.75 < cx < s1 + 0.75 for s0, s1 in puien):
                continue
            if f == 0 and k == door_k:
                w, h, y = 1.05, 2.15, y0
                o.quad(
                    "door",
                    c - t * w / 2 + up * y + n * 0.03,
                    c + t * w / 2 + up * y + n * 0.03,
                    c + t * w / 2 + up * (y + h) + n * 0.03,
                    c - t * w / 2 + up * (y + h) + n * 0.03,
                    np.array([0.45, 0.30, 0.20]) if rng.random() < 0.6 else st["shutter_col"],
                )
                o.box("trim", c + up * (y + h + 0.06) + n * 0.05, t, n, w + 0.24, 0.12, 0.1, trim)
                if "zone" in st:
                    o.box("glass", c + up * (y + 1.58) + n * 0.055, t, n, 0.73, 0.60, 0.024, glass)
                    o.box("metal", c + up * (y + 1.08) + t * 0.39 + n * 0.086, t, n, 0.13, 0.035, 0.086, trim)
                    o.box("stone", c + up * (y - 0.07) + n * 0.26, t, n, 1.42, 0.16, 0.52, trim)
                    for side in (-1, 1):
                        o.box("trim", c + up * (y + 1.08) + t * side * 0.57 + n * 0.04, t, n, 0.1, 2.17, 0.09, trim)
                continue
            if f == 0 and street and st.get("shop") and floors >= 2 and not puien:  # winkelpui op de begane grond
                w, h, y = min(spacing - 0.4, 2.6), min(2.4, fh - 0.5), y0
                o.quad(
                    "glass",
                    c - t * w / 2 + up * y + n * 0.025,
                    c + t * w / 2 + up * y + n * 0.025,
                    c + t * w / 2 + up * (y + h) + n * 0.025,
                    c - t * w / 2 + up * (y + h) + n * 0.025,
                    glass,
                )
                o.box("trim", c + up * (y + h + 0.1) + n * 0.06, t, n, w + 0.2, 0.2, 0.12, st["shutter_col"])
                continue
            w = st.get("win_w", 1.1) * (1 if f else 1.08)
            h = min(st.get("win_h", 1.5), fh - 1.1) if f else min(st.get("win_h", 1.45), fh - 1.2)
            y = y0 + (fh - h) * (0.55 if f else 0.6)
            eigen = bouwstijl.ramen(st, f == 0)
            if eigen:
                w = min(eigen[0], spacing - 0.55, L - 0.7)
                h = min(eigen[1], fh - eigen[2] - 0.3)
                y = y0 + eigen[2]
            if h < 0.6:
                continue
            p = lambda dx, dy, dz=0.025: c + t * dx + up * (y + dy) + n * dz
            o.quad("glass", p(-w / 2, 0), p(w / 2, 0), p(w / 2, h), p(-w / 2, h), glass)
            # Slank kozijn dat voor de muur uitsteekt, met de ruit erin terug: dan valt er een schaduwrand op het glas.
            # Daarbinnen het raamhout, dunner en verder naar achteren.
            for yy in (y - 0.03, y + h + 0.03):
                o.box("trim", c + up * yy + n * 0.05, t, n, w + 0.13, 0.065, 0.1, trim)
            for s in (-1, 1):
                o.box("trim", c + t * s * (w / 2 + 0.03) + up * (y + h / 2) + n * 0.05, t, n, 0.065, h, 0.1, trim)
            if w > 0.75:
                o.box("trim", c + up * (y + h / 2) + n * 0.04, t, n, 0.07, h, 0.035, trim)
            # vensterbank en een latei erboven
            o.box("stone", c + up * (y - 0.15) + n * 0.11, t, n, w + 0.38, 0.1, 0.24, np.array([0.76, 0.73, 0.68]))
            if street and st.get("latei", True) and wall_mat not in ("eu_rabat", "eu_delen", "eu_lariks", "wood"):
                o.box(
                    "stone", c + up * (y + h + 0.2) + n * 0.03, t, n, w + 0.4, 0.17, 0.07, np.array([0.72, 0.66, 0.58])
                )
            # luiken, half open tegen de muur
            if st["shutters"]:
                if st.get("shutter_open", True) and rng.random() < 0.85:  # open tegen de muur
                    for s in (-1, 1):
                        cc = c + t * s * (w / 2 + 0.08 + w / 4) + up * (y + h / 2) + n * 0.03
                        o.box("shutter", cc, t, n, w / 2, h + 0.08, 0.03, st["shutter_col"])
                else:  # dicht voor het raam
                    o.box("shutter", c + up * (y + h / 2) + n * 0.06, t, n, w, h, 0.03, st["shutter_col"])
            if "zone" in st and (street or door):
                if st["panes"] != 1:
                    o.box("trim", p(0, h * (0.5 if st["panes"] else 0.73), 0.038), t, n, w, 0.05, 0.034, trim)
                scherm = st.get("scherm")
                if scherm is None:  # één op de zeven huizen heeft zonneschermen
                    scherm = st["scherm"] = (
                        rng.random() < 0.15 and not st["shutters"] and st.get("bouw") not in GEEN_SCHERM
                    )
                if scherm and f == 0:
                    baan = max(4, int(w / 0.24))
                    for i in range(baan):
                        x0, x1 = -w / 2 - 0.1 + (w + 0.2) * i / baan, -w / 2 - 0.1 + (w + 0.2) * (i + 1) / baan
                        doek = trim if i % 2 else st["shutter_col"]
                        o.quad(
                            "trim",
                            p(x0, h - 0.3, 0.86),
                            p(x1, h - 0.3, 0.86),
                            p(x1, h + 0.14, 0.13),
                            p(x0, h + 0.14, 0.13),
                            doek,
                        )
                        o.box("trim", p((x0 + x1) / 2, h - 0.37, 0.86), t, n, x1 - x0, 0.14, 0.025, doek, True)
                if rng.random() < (
                    0.05 if st.get("bouw") else 0.6 if st["accent"] in ("luiken", "balkon", "chalet") else 0.24
                ):
                    o.box("eu_eiken", p(0, -0.045, 0.22), t, n, w * 0.8, 0.19, 0.3, trim)
                    o.box("trim", p(0, 0.075, 0.22), t, n, w * 0.83, 0.14, 0.29, np.array([0.055, 0.15, 0.035]))
                    bloem = [(0.66, 0.026, 0.045), (0.72, 0.09, 0.22), (0.80, 0.55, 0.50), (0.75, 0.32, 0.02)][
                        int(rng.integers(4))
                    ]
                    for ii in (-0.34, -0.12, 0.1, 0.32):
                        hoog = rng.uniform(0.1, 0.2)
                        o.box("trim", p(ii * w, 0.12 + hoog / 2, 0.3), t, n, 0.17, hoog, 0.2, np.array(bloem))
            # balkon (straatkant, bovenverdiepingen, om het andere raam)
            if st["balcony"] and street and f >= 1 and k % 2 == 1 and floors >= 2:
                bw = w + 0.8
                o.box("concrete", c + up * y0 + n * 0.45, t, n, bw, 0.14, 0.9, np.array([0.82, 0.8, 0.78]))
                rail = np.array([0.15, 0.15, 0.16])
                for s in (-1, 1):
                    o.box("metal", c + t * s * bw / 2 + up * (y0 + 0.55) + n * 0.45, t, n, 0.03, 1.0, 0.9, rail)
                o.box("metal", c + up * (y0 + 1.03) + n * 0.88, t, n, bw, 0.05, 0.05, rail)
                for q in np.linspace(-bw / 2 + 0.1, bw / 2 - 0.1, max(3, int(bw / 0.14))):
                    o.box("metal", c + t * q + up * (y0 + 0.55) + n * 0.88, t, n, 0.02, 0.95, 0.02, rail)


def gable_roof(o: Out, box, top: float, pitch_deg: float, mat: str, col, wall_mat: str, tint, rng, hip: bool = False):
    """box: 4 hoeken (x,z) van de minimale rechthoek, box[0]->box[1] = korte zijde.
    hip=True: schilddak (vier dakvlakken, veel in Italië en Frankrijk) in plaats van zadeldak met topgevels."""
    e0 = float(np.linalg.norm(box[1] - box[0]))
    rh = e0 / 2 * math.tan(math.radians(pitch_deg))
    ov = 0.45
    c2 = box.mean(0)
    ax = box[2] - box[1]
    ax /= np.linalg.norm(ax)  # langs de nok
    sx = box[1] - box[0]
    sx /= np.linalg.norm(sx)  # dwars
    half_l = float(np.linalg.norm(box[2] - box[1])) / 2 + ov
    half_s = e0 / 2 + ov
    drop = ov * math.tan(math.radians(pitch_deg))

    def P(s, a_, y):
        p = c2 + sx * s + ax * a_
        return np.array([p[0], y, p[1]])

    slope = math.hypot(half_s, rh + drop)
    rl = max(0.0, half_l - half_s) if hip else half_l  # nok korter bij een schilddak
    for side in (-1, 1):
        e0p, e1p = P(side * half_s, -half_l, top - drop), P(side * half_s, half_l, top - drop)
        r0, r1 = P(0, -rl, top + rh), P(0, rl, top + rh)
        quad = (e0p, e1p, r1, r0) if side < 0 else (e1p, e0p, r0, r1)
        uvq = [(0, 0), (2 * half_l, 0), (half_l + rl, slope), (half_l - rl, slope)]
        o.quad(mat, *quad, col, uvq)
        # onderkant overstek
        if not mat.startswith("eu_"):
            o.quad("wood", *(reversed(quad)), np.array([0.6, 0.5, 0.4]))
    for end in (-1, 1):
        if hip:  # dakvlak aan de korte kant
            a0, a1 = P(-half_s, end * half_l, top - drop), P(half_s, end * half_l, top - drop)
            r = P(0, end * rl, top + rh)
            pts = [a1, a0, r] if end > 0 else [a0, a1, r]
            o.tri(mat, pts, [(0, 0), (2 * half_s, 0), (half_s, slope)], col)
            if not mat.startswith("eu_"):
                o.tri(
                    "wood", list(reversed(pts)), [(half_s, slope), (2 * half_s, 0), (0, 0)], np.array([0.6, 0.5, 0.4])
                )
            continue
        # topgevel (wandmateriaal)
        al = end * (half_l - ov)
        p0, p1, p2 = P(-e0 / 2, al, top), P(e0 / 2, al, top), P(0, al, top + rh)
        pts = [p0, p1, p2] if end > 0 else [p1, p0, p2]
        o.tri(wall_mat, pts, [(0, top), (e0, top), (e0 / 2, top + rh)], tint)
    # schoorsteen
    if rng.random() < 0.55:
        q = rng.uniform(-0.6, 0.6) * (half_l - ov)
        c = P(rng.uniform(-0.3, 0.3) * e0 / 2, q, top + rh * 0.7)
        t3 = np.array([ax[0], 0, ax[1]])
        n3 = np.array([sx[0], 0, sx[1]])
        o.box(wall_mat, c + np.array([0, 0.5, 0]), t3, n3, 0.6, rh * 0.6 + 1.0, 0.6, tint)
        o.box("concrete", c + np.array([0, rh * 0.3 + 1.05, 0]), t3, n3, 0.75, 0.08, 0.75, np.array([0.5, 0.5, 0.5]))
        o.rook.append([round(float(c[0]), 2), round(float(c[1] + rh * 0.3 + 1.1), 2), round(float(c[2]), 2)])


def church(o: Out, P, base: float, rect, rng, reg: str, plaster_col, roof_col, campanile: bool = True):
    """Kerk: hoog schip met zadeldak, smalle hoge (rondboog)ramen, roosvenster in de voorgevel en een klokkentoren
    (campanile) met galmgaten, kroonlijst en tentdak. Werkt op de minimale rechthoek van de plattegrond."""
    (cx, cz), (w0, h0), ang = rect
    a = math.radians(ang)
    u = np.array([math.cos(a), math.sin(a)])
    v = np.array([-math.sin(a), math.cos(a)])
    Lr, Wr = w0, h0
    if Wr > Lr:
        u, v, Lr, Wr = v, -u, Wr, Lr
    c = np.array([cx, cz])
    up = np.array([0.0, 1.0, 0.0])
    H = float(np.clip(Wr * 0.85, 7.0, 15.0))
    top = base + H
    stone = plaster_col
    U3, V3 = np.array([u[0], 0, u[1]]), np.array([v[0], 0, v[1]])
    corners = [
        c + u * Lr / 2 + v * Wr / 2,
        c - u * Lr / 2 + v * Wr / 2,
        c - u * Lr / 2 - v * Wr / 2,
        c + u * Lr / 2 - v * Wr / 2,
    ]
    # muren
    for k in range(4):
        p, q = corners[k], corners[(k + 1) % 4]
        L = float(np.linalg.norm(q - p))
        t = (q - p) / max(L, 1e-6)
        n = np.array([t[1], -t[0]])
        if np.dot(n, (p + q) / 2 - c) < 0:
            p, q, t, n = q, p, -t, -n
        p0, p1 = np.array([p[0], base, p[1]]), np.array([q[0], base, q[1]])
        o.quad("plaster", p0, p1, p1 + up * H, p0 + up * H, stone)
        t3, n3 = np.array([t[0], 0, t[1]]), np.array([n[0], 0, n[1]])
        # sokkel en kroonlijst
        o.box("stone", (p0 + p1) / 2 + up * 0.5 + n3 * 0.06, t3, n3, L + 0.2, 1.0, 0.25, np.array([0.62, 0.58, 0.52]))
        o.box(
            "plaster",
            (p0 + p1) / 2 + up * (H - 0.15) + n3 * 0.1,
            t3,
            n3,
            L + 0.3,
            0.35,
            0.35,
            np.clip(stone * 1.08, 0, 1),
        )
        long_side = L > Wr * 1.2
        if long_side:  # hoge smalle ramen langs het schip
            nwin = max(2, int(L / 4.5))
            for i in range(nwin):
                f = (i + 0.5) / nwin
                m = p0 + (p1 - p0) * f + n3 * 0.03
                o.box("glass", m + up * (H * 0.55), t3, n3, 0.9, H * 0.42, 0.06, np.array([0.12, 0.14, 0.17]))
                o.box(
                    "trim", m + up * (H * 0.55 + H * 0.21 + 0.12), t3, n3, 1.1, 0.24, 0.1, np.array([0.86, 0.84, 0.8])
                )
        else:  # voorgevel: portaal + roosvenster
            m = (p0 + p1) / 2 + n3 * 0.04
            o.box("door", m + up * 1.6, t3, n3, 1.8, 3.2, 0.1, np.array([0.33, 0.22, 0.15]))
            o.box("trim", m + up * 3.35, t3, n3, 2.4, 0.3, 0.2, np.array([0.86, 0.84, 0.8]))
            o.box("glass", m + up * (H * 0.68), t3, n3, 1.6, 1.6, 0.06, np.array([0.18, 0.16, 0.22]))
            o.box("trim", m + up * (H * 0.68), t3, n3, 2.0, 2.0, 0.03, np.array([0.86, 0.84, 0.8]))
    # zadeldak langs de lange as
    box = np.array([corners[0], corners[3], corners[2], corners[1]], float)  # box[0]->box[1] = korte zijde
    gable_roof(o, box, top, 24, "roof_tile", roof_col, "plaster", stone, rng, hip=False)
    if not campanile:
        return
    # campanile naast een hoek van de achtergevel
    s = float(np.clip(Wr * 0.42, 3.4, 6.0))
    Ht = float(np.clip(H * 2.3, 18.0, 36.0))
    tc = c - u * (Lr / 2 - s / 2) + v * (Wr / 2 + s / 2 - 0.2)
    T3 = np.array([tc[0], base, tc[1]])
    tcol = np.clip(stone * np.array([0.98, 0.96, 0.92]), 0, 1)
    for k, (t3, n3) in enumerate([(U3, V3), (V3, -U3), (-U3, -V3), (-V3, U3)]):
        f0 = T3 - t3 * s / 2 + n3 * s / 2
        f1 = T3 + t3 * s / 2 + n3 * s / 2
        o.quad("plaster", f0, f1, f1 + up * Ht, f0 + up * Ht, tcol)
        mid = T3 + n3 * (s / 2 + 0.02)
        # lisenen op de hoeken, galmgaten bovenin, klok-wijzerplaat
        o.box(
            "stone",
            T3 - t3 * (s / 2 - 0.18) + n3 * (s / 2 + 0.05) + up * Ht / 2,
            t3,
            n3,
            0.36,
            Ht,
            0.1,
            np.array([0.7, 0.66, 0.6]),
        )
        for j in (-1, 1):
            o.box(
                "glass",
                mid + t3 * j * s * 0.2 + up * (Ht - 2.6),
                t3,
                n3,
                s * 0.24,
                2.2,
                0.04,
                np.array([0.06, 0.06, 0.07]),
            )
        o.box("trim", mid + up * (Ht - 1.25), t3, n3, s + 0.2, 0.3, 0.25, np.array([0.86, 0.84, 0.8]))
        o.box("trim", mid + up * (Ht - 4.0), t3, n3, s + 0.2, 0.25, 0.2, np.array([0.86, 0.84, 0.8]))
        o.box("trim", mid + up * (Ht - 6.4), t3, n3, 1.3, 1.3, 0.05, np.array([0.92, 0.9, 0.86]))
    # tentdak (piramide) + kruis
    apex = T3 + up * (Ht + s * 0.9)
    cs = [T3 + (U3 * sx + V3 * sz) * (s / 2 + 0.25) + up * Ht for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for k in range(4):
        p, q = cs[k], cs[(k + 1) % 4]
        o.tri(
            "roof_tile",
            [p, q, apex] if np.dot(np.cross(q - p, apex - p), up) > 0 else [q, p, apex],
            [(0, 0), (s, 0), (s / 2, s)],
            roof_col,
        )
    o.box("metal", apex + up * 0.9, U3, V3, 0.08, 1.8, 0.08, np.array([0.3, 0.3, 0.32]))
    o.box("metal", apex + up * 1.2, U3, V3, 0.8, 0.08, 0.08, np.array([0.3, 0.3, 0.32]))


def architecture(o, a, t, n, base, top, L, st, street, door, fh, floors):
    """Versieringen op één gevel die bij het accent van de stijl horen, zoals hoekblokken, vakwerk of een erker. a =
    linkeronderhoek, t = langs de gevel, n = naar buiten."""
    up = np.array([0.0, 1.0, 0.0])

    def p(x, y, d=0.06):
        return a + t * x + up * y + n * d

    def box(mat, x, y, d, w, h, b, col):
        o.box(mat, p(x, y, d), t, n, w, h, b, col)

    accent = st['accent']
    trim = st['trim']
    dark = np.array([0.09, 0.062, 0.047])
    if st['plain']:
        if not door:
            return
        w = min(L * 0.68, 4.2)
        h = min(top - base - 0.48, 3.8)
        y = base + 0.23
        box('eu_rabat', L * 0.5, y + h / 2, 0.055, w, h, 0.12, st['shutter_col'])
        for u in (-0.5, 0, 0.5):
            box('trim', L * 0.5 + w * u, y + h / 2, 0.14, 0.095, h, 0.08, trim)
        box('trim', L * 0.5, y + h, 0.1, w + 0.3, 0.15, 0.18, trim)
        for u in (-0.25, 0.25):
            box('glass', L * 0.5 + w * u, y + h * 0.76, 0.13, w * 0.35, h * 0.18, 0.06, dark)
        return
    if not (street or door):
        return
    box('trim', L / 2, top - 0.14, 0.065, L, 0.19, 0.15, trim * 0.8)
    box('metal', 0.105, (base + top) / 2, 0.086, 0.084, top - base, 0.086, np.array([0.14, 0.135, 0.125]))
    if accent in ('kroon', 'blok', 'luiken', 'trap'):
        for f in range(1, floors):
            box('trim', L * 0.5, base + 0.28 + f * fh, 0.055, L, 0.11, 0.13, trim * 0.9)
        for u in (0.24, L - 0.24):
            for k in range(min(25, int((top - base - 0.26) / 0.42))):
                box('trim', u, base + 0.45 + k * 0.42, 0.023, 0.34 if k % 2 else 0.48, 0.396, 0.064, trim * 0.81)
    if accent == 'vakwerk':
        for f in range(floors):
            y = base + 0.3 + f * fh
            box('eu_eiken', L / 2, y + 0.04, 0.07, L, 0.14, 0.11, trim)
            for x, dx in [(0.2, 1), (L - 0.2, -1)]:
                box('eu_eiken', x, y + fh * 0.5, 0.07, 0.155, fh, 0.14, trim)
                if f > 0 and L > 5:
                    o.quad(
                        'trim',
                        p(x, y + 0.06, 0.117),
                        p(x + dx * 0.17, y + 0.06, 0.117),
                        p(x + dx * 1.18, y + fh - 0.14, 0.117),
                        p(x + dx * 1.01, y + fh - 0.14, 0.117),
                        dark,
                    )
    if accent == 'erker' and L >= 7:
        spacing = st['spacing']
        m = max(1, int((L - 0.8) // spacing))
        if m >= 2:
            x = (L - (m - 1) * spacing) * 0.5 + (m - 1) * spacing * (st['door_side'] == 0)
            for h, y, c in [(0.97, base + 0.67, st['tint']), (0.20, base + 2.53, trim)]:
                box(st['wall'] if h > 0.5 else 'trim', x, y, 0.39, 2.13, h, 0.76, c)
            box('glass', x, base + 1.79, 0.4, 2.0, 1.30, 0.755, dark)
            for u in [-1, -0.38, 0.38, 1]:
                box('trim', x + u, base + 1.79, 0.8, 0.075, 1.34, 0.075, trim)
            box('trim', x, base + 1.12, 0.46, 2.16, 0.11, 0.81, trim)
    if st['shop'] and floors >= 2:
        for i in range(max(4, int(L / 0.48))):
            w = L / max(4, int(L / 0.48))
            x = i * w
            c = trim if i % 2 else st['shutter_col']
            o.quad(
                'trim',
                p(x, base + 2.56, 1.07),
                p(x + w, base + 2.56, 1.07),
                p(x + w, base + 3.06, 0.08),
                p(x, base + 3.06, 0.08),
                c,
            )
            box('trim', x + w * 0.5, base + 2.48, 1.068, w, 0.16, 0.026, c)


def roof_detail(o, box, top, st):
    """Details op een dak, zoals een trapgevel of een dakkapel. Alleen op daken met een normale maat."""
    u = box[1] - box[0]
    v = box[2] - box[1]
    w = np.linalg.norm(u)
    l = np.linalg.norm(v)
    if min(w, l) < 3.3 or w > 21 or st['plain']:
        return
    u = u / w
    v = v / l
    U = np.array([u[0], 0, u[1]])
    V = np.array([v[0], 0, v[1]])
    Y = np.array([0, 1.0, 0])
    c = np.array([box[:, 0].mean(), top, box[:, 1].mean()])
    slope = math.tan(math.radians(st['pitch']))
    h = w * 0.5 * slope
    trim = st['trim']
    glass = np.array([0.06, 0.1, 0.132])
    for s in (-1, 1):
        o.box(
            'trim',
            c + s * U * (w * 0.5 + 0.45) - Y * (0.45 * slope + 0.02),
            V,
            U * s,
            l + 0.93,
            0.145,
            0.135,
            trim,
            True,
        )
        if st['hip']:
            continue
        a = c + V * s * l * 0.5
        if st['accent'] == 'trap' and h > 1.3 and w < 13:
            for k in range(6):
                b = w * (1 - (k / 6)) + 0.25
                o.box(
                    st['wall'],
                    a + V * s * 0.34 + Y * ((k + 0.5) * h / 6),
                    U,
                    V * s,
                    b,
                    h / 6 + 0.08,
                    0.33,
                    st['tint'],
                    True,
                )
                o.box(
                    'trim', a + V * s * 0.34 + Y * ((k + 1) * h / 6 + 0.04), U, V * s, b + 0.14, 0.12, 0.43, trim, True
                )
            a += V * s * 0.52
        if h > 1.8:
            o.box('trim', a + Y * (h * 0.39) + V * s * 0.035, U, V * s, 1.23, 1.16, 0.095, trim, True)
            o.box('glass', a + Y * (h * 0.39) + V * s * 0.088, U, V * s, 1.066, 0.99, 0.028, glass, True)
            o.box('trim', a + Y * (h * 0.39) + V * s * 0.118, U, V * s, 0.062, 1, 0.04, trim, True)
        if st['accent'] in ('erker', 'kroon', 'portiek', 'daklijst') and h > 2.4 and l > 6.5:
            x = c + U * s * w * 0.32 + Y * (h * 0.36 + 0.55) + V * (l * 0.11)
            o.box('eu_delen', x - U * s * 0.63, V, U * s, 2.09, 1.29, 1.32, trim, True)
            o.box('glass', x + U * s * 0.039, V, U * s, 1.83, 1.03, 0.05, glass, True)
            o.box('trim', x + U * s * 0.08, V, U * s, 0.074, 1.18, 0.06, trim, True)
            o.box('eu_zink', x - U * s * 0.6 + Y * 0.69, V, U * s, 2.26, 0.14, 1.68, trim, True)


def frontage(o, a, t, n, base, top, L, st, fh, floors):
    """Regional gallery, colonnade, workshop screens and vertical glass stairwell."""
    variant = st.get('edition', 'basis')
    if variant == 'basis' or L < 3.6 or top - base < 2.8:
        return
    up = np.array([0.0, 1.0, 0.0])
    trim = st['trim']
    dark = np.array([0.055, 0.067, 0.078])

    def box(mat, x, y, d, w, h, b, col):
        o.box(mat, a + t * x + up * y + n * d, t, n, w, h, b, col, True)

    if variant == 'galerij':
        wood = st['zone'] in ('alpen', 'noords', 'oost', 'baltisch', 'midden')
        mat = 'eu_lariks' if wood else 'eu_kalkwit'
        for f in range(min(7, floors)):
            y = base + 0.26 + f * fh
            extent = min(L - 0.48, 16.0)
            half = extent / 2
            box(mat, L * 0.5, y + fh - 0.10, 0.76, extent, 0.15, 1.52, trim)
            box('metal', L * 0.5, y + fh - 0.12, 1.53, extent + 0.08, 0.11, 0.08, dark)
            for x in np.linspace(-half + 0.12, half - 0.12, max(2, int(extent / 4) + 1)):
                box(mat, L * 0.5 + x, y + fh * 0.5 - 0.08, 1.34, 0.14, fh, 0.14, trim)
            if f:
                for h in (0.28, 0.9):
                    box('metal', L * 0.5, y + h, 1.42, extent, 0.06, 0.055, dark)
                for x in np.linspace(-half + 0.06, half - 0.06, int(extent / 0.245)):
                    box(mat, L * 0.5 + x, y + 0.54, 1.42, 0.09 if wood else 0.04, 0.72, 0.05, trim if wood else dark)
        if floors == 1 and st['plain']:
            box('eu_rabat', L * 0.5, top - 0.62, 0.21, L * 0.84, 0.65, 0.16, st['shutter_col'])
    if variant == 'atelier':
        tall = top - base - 0.36
        x = min(L - 0.91, max(1.02, L * 0.24))
        if not st['plain'] and L > 5:
            box('metal', x, base + 0.24 + tall * 0.5, 0.17, 1.59, tall, 0.34, dark)
            box('glass', x, base + 0.24 + tall * 0.5, 0.35, 1.38, tall - 0.22, 0.055, dark)
            for i in range(floors * 2):
                box('metal', x, base + 0.35 + i * tall / (2 * floors), 0.4, 1.44, 0.065, 0.09, trim)
        for k in range(min(9, int(L / 0.94))):
            box('eu_eiken', L - 0.17 - k * 0.17, base + 0.2 + tall * 0.5, 0.21, 0.089, tall, 0.35, trim)
        for f in range(floors):
            box('eu_zink', L * 0.5, base + 0.22 + fh * (f + 1), 0.36, L + 0.09, 0.15, 0.78, trim)
        if st['plain']:
            for x in (0.12, L - 0.12):
                box('metal', x, base + 0.22 + tall * 0.5, 0.3, 0.22, tall, 0.63, dark)
