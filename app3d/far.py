"""Verre omgeving: bergen en heuvels tot ±9 km rond de route, als één lichte mesh (zoals in Zwift aan de horizon).
Grof hoogtemodel (Terrarium zoom 11), kleur naar hoogte en steilte: weiden, bos, rots en sneeuw."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from .glb import write_glb

RADIUS = 14000.0  # m; tot en met 15.0 was dit 9 km
RING = 420.0  # m rond het gedetailleerde terrein met fijnere vakken
CEL = 25.0


TONE_VERSION = 1  # verhogen als tone_shadows verandert (tools/far_tone.py werkt bestaande werelden bij)


def tone_shadows(bgr: np.ndarray) -> np.ndarray:
    """Luchtbeeld geschikt maken voor een belicht 3D-terrein.

    Luchtfoto's van de bergen hebben ingebakken schaduw (vaak lage zon). Op een schaduwhelling komt daar in de
    speler de eigen belichting nog bij, en dan wordt een berg bijna zwart. Daarom: schaduwen ophalen
    (lokaal contrast met CLAHE + extra licht in het donkerste deel) en ze groener maken, zodat ze niet grijs worden.
    """
    import cv2

    L, A, B = cv2.split(cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB))
    Lc = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(6, 6)).apply(L)
    Lf = (0.5 * L.astype(np.float32) + 0.5 * Lc.astype(np.float32)) / 255
    t = np.clip((Lf - 0.04) / 0.42, 0, 1)
    m = 1 - t * t * (3 - 2 * t)  # 1 in diepe schaduw, 0 in licht
    Lf = Lf + (1 - Lf) * 0.30 * m
    a = (A.astype(np.float32) - 128) * (1 + 1.3 * m) - 7 * m
    b = (B.astype(np.float32) - 128) * (1 + 1.3 * m) + 8 * m
    lab = [np.clip(v, 0, 255).astype(np.uint8) for v in (Lf * 255, a + 128, b + 128)]
    return cv2.cvtColor(cv2.merge(lab), cv2.COLOR_LAB2BGR)


def retone_world(world) -> int:
    """Schaduwcorrectie toepassen op een al gebouwde wereld (originelen blijven als far_X_Y.orig.jpg)."""
    import json, shutil
    from pathlib import Path

    import cv2

    world = Path(world)
    wj = world / "world.json"
    W = json.loads(wj.read_text("utf-8"))
    names = W.get("far_ortho")
    if not isinstance(names, list) or not names:
        print(f"{world.name}: geen luchtbeeld op de bergen, niets te doen")
        return 0
    for n in names:
        jpg, orig = world / f"{n}.jpg", world / f"{n}.orig.jpg"
        if not orig.exists():
            shutil.copy2(jpg, orig)
        cv2.imwrite(str(jpg), tone_shadows(cv2.imread(str(orig))), [cv2.IMWRITE_JPEG_QUALITY, 85])
    W["far_tone"] = TONE_VERSION
    wj.write_text(json.dumps(W, separators=(",", ":")), "utf-8")
    print(f"{world.name}: {len(names)} luchtbeelden bijgewerkt (toon {TONE_VERSION})")
    return len(names)


def build_far(
    F,
    rx,
    rz,
    Y0: float,
    dem,
    path: Path,
    max_cells: int = 420,
    ortho=None,
    nt: int = 3,
    tex_px: int = 2048,
    inner: float = 300.0,
    rand=None,
    vloer=None,
    land=None,
    vlak=None,
):
    """vloer: (x0, z0, cel, hoogtes) van het gedetailleerde terrein, met de laagste hoogte uit de omgeving per punt (NaN erbuiten).
    Die tegels worden pas dichtbij geladen; tot dan ligt hier dit grove stuk, iets lager. Tot en met 15.3 zat daar een gat:
    vanaf een heuvel zag je dan een witte baan door het land.
    rand: (x, z, hoogte) van punten op de buitenrand van het gedetailleerde terrein. Daar sluit het verre land precies op aan.

    land: verteland.Landgebruik; dan komt bos (kleur en hoogte) daaruit in plaats van uit het satellietbeeld.
    vlak: lege lijst; daar komt een functie hoogte(x, z) in, om er bomen en huizen op te zetten.

    -> False (mislukt), True (gekleurd naar hoogte) of 'ortho' (met satellietbeeld far_ortho.jpg)."""
    xmin, xmax, zmin, zmax = rx.min() - RADIUS, rx.max() + RADIUS, rz.min() - RADIUS, rz.max() + RADIUS
    step = max(60.0, max(xmax - xmin, zmax - zmin) / max_cells)
    xs, zs = np.arange(xmin, xmax + step, step), np.arange(zmin, zmax + step, step)
    GX, GZ = np.meshgrid(xs, zs)
    lat, lon = F.latlon(GX.ravel(), GZ.ravel())
    Habs = dem.sample(np.asarray(lat), np.asarray(lon)).reshape(GX.shape).astype(float)
    if not np.isfinite(Habs).all() or np.ptp(Habs) < 1:
        return False
    lijn = cKDTree(np.stack([rx, rz], 1))
    d, _ = lijn.query(np.stack([GX.ravel(), GZ.ravel()], 1))
    d = d.reshape(GX.shape)
    keep = d < RADIUS + step

    # Het grove hoogtemodel ligt soms meters hoger of lager dan het gemeten terrein. Dat verschil nemen we aan de rand mee en
    # laten we in een paar honderd meter uitdoven: dan zit er geen richel of gracht om het gedetailleerde terrein.
    def grof(x, z):
        la, lo = F.latlon(np.asarray(x), np.asarray(z))
        return dem.sample(np.asarray(la), np.asarray(lo)).astype(float) - Y0

    if rand is not None and len(rand[0]):
        bx, bz, bh = (np.asarray(v, float) for v in rand)
        verschil = np.clip(bh - grof(bx, bz), -40, 40)
        boom = cKDTree(np.stack([bx, bz], 1))
    else:
        boom = None

    def aansluiting(x, z, af):
        """Correctie op het grove model, het sterkst vlak buiten het gedetailleerde terrein."""
        if boom is None:
            return np.zeros(np.shape(x))
        q = np.stack([np.ravel(x), np.ravel(z)], 1)
        dd, i = boom.query(q, k=min(4, len(verschil)))
        dd, i = dd.reshape(len(q), -1), i.reshape(len(q), -1)
        w = 1 / (dd + 4.0) ** 2
        c = (verschil[i] * w).sum(1) / w.sum(1)
        return (c * np.exp(-np.maximum(0, np.ravel(af) - inner) / 260.0)).reshape(np.shape(x))

    Habs = Habs + aansluiting(GX, GZ, d)
    H = Habs - Y0
    gz, gx = np.gradient(Habs, step)
    slope = np.hypot(gx, gz)
    nrm = np.stack([-gx, np.ones_like(gx), -gz], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    rng = np.random.default_rng(3)
    noise = rng.random(GX.shape) * 0.08
    meadow, forest = np.array([0.34, 0.47, 0.22]), np.array([0.18, 0.30, 0.15])
    rock, snow = np.array([0.48, 0.46, 0.43]), np.array([0.93, 0.95, 0.98])
    fmix = np.clip((slope - 0.15) / 0.25, 0, 1)[..., None] * (Habs < 1900)[..., None]
    col = meadow * (1 - fmix) + forest * fmix
    rmix = np.clip((slope - 0.55) / 0.3, 0, 1)[..., None] + np.clip((Habs - 2000) / 300, 0, 1)[..., None]
    col = col * (1 - np.clip(rmix, 0, 1)) + rock * np.clip(rmix, 0, 1)
    smix = (np.clip((Habs - 2500) / 250, 0, 1) * np.clip(1 - (slope - 0.9) / 0.4, 0, 1))[..., None]
    col = col * (1 - smix) + snow * smix
    klasse = land.op(GX, GZ) if land else np.zeros(GX.shape, np.uint8)
    for code, kl, deel in (
        (10, [0.17, 0.29, 0.13], 0.85),  # bos
        (30, [0.36, 0.52, 0.22], 0.8),  # weide
        (40, [0.47, 0.5, 0.25], 0.8),  # akker
        (50, [0.42, 0.47, 0.32], 0.8),  # dorp
        (80, [0.2, 0.34, 0.42], 1.0),  # water
    ):
        col = np.where((klasse == code)[..., None], col * (1 - deel) + np.array(kl) * deel, col)
    col = np.clip(col + noise[..., None] - 0.04, 0, 1)
    ny, nx = GX.shape
    rows = np.linspace(0, ny - 1, nt + 1).round().astype(int)
    cols = np.linspace(0, nx - 1, nt + 1).round().astype(int)
    # satellietbeelden eerst, zodat bos erop herkend kan worden
    texs = {}
    if ortho is not None:
        for ti in range(nt):
            for tj in range(nt):
                x0, x1, z0, z1 = xs[cols[tj]], xs[cols[tj + 1]], zs[rows[ti]], zs[rows[ti + 1]]
                try:
                    g = (np.arange(tex_px) + 0.5) / tex_px
                    X, Z = np.meshgrid(x0 + g * (x1 - x0), z0 + g * (z1 - z0))
                    la, lo = F.latlon(X, Z)
                    tex = ortho.render(np.asarray(la), np.asarray(lo), (x1 - x0) / tex_px)
                    if tex is not None:
                        texs[(ti, tj)] = (tex, x0, x1, z0, z1)
                except Exception as e:
                    print("Satellietbeeld verre omgeving mislukt:", e)
    # Bos in de verte reliëf geven: waar het satellietbeeld donkergroen is, ligt het oppervlak ~14 m hoger
    # (boomkruinen). Zo krijgen beboste heuvels een rand en schaduwkant in plaats van een plat plaatje.
    if texs:
        import cv2

        forest_f = np.zeros(GX.shape)
        for (ti, tj), (tex, x0, x1, z0, z1) in texs.items():
            b_, g_, r_ = [
                c.astype(np.float32)
                for c in cv2.split(cv2.GaussianBlur(tex, (0, 0), max(1.0, step / ((x1 - x0) / tex_px) / 3)))
            ]
            fm = ((g_ > r_ * 1.02) & (g_ > b_ * 1.05) & (g_ + r_ + b_ < 300)).astype(np.float32)
            fm = cv2.GaussianBlur(fm, (0, 0), max(1.0, step / ((x1 - x0) / tex_px) / 2))
            r0, r1, c0, c1 = rows[ti], rows[ti + 1], cols[tj], cols[tj + 1]
            ii, jj = np.mgrid[r0 : r1 + 1, c0 : c1 + 1]
            u = np.clip(((GX[ii, jj] - x0) / (x1 - x0) * tex_px).astype(int), 0, tex_px - 1)
            v = np.clip(((GZ[ii, jj] - z0) / (z1 - z0) * tex_px).astype(int), 0, tex_px - 1)
            forest_f[ii, jj] = fm[v, u]
    if texs or land:
        if land:
            forest_f = np.where(klasse > 0, (klasse == 10) * 1.0, forest_f if texs else 0.0)
        lift = np.clip((forest_f - 0.35) / 0.4, 0, 1) * 13.0 * np.clip((d - inner - 50) / 90, 0, 1)
        H = H + lift
        gz2, gx2 = np.gradient(H + Y0, step)
        nrm = np.stack([-gx2, np.ones_like(gx2), -gz2], -1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    # Vlak buiten het gedetailleerde terrein een ring met fijnere vakken; daaronder zakt het grove net weg.
    uit = inner + RING
    ring = _ring(xs, zs, H, col, lijn, inner, uit, grof, aansluiting, forest_f if texs or land else None, vloer)
    H = H - np.clip((uit - 1.2 * step - d) / (1.5 * step), 0, 1) * 25.0
    if vlak is not None:
        vlak.append(_oppervlak(xs, zs, H, ring))
    pos = np.stack([GX.ravel(), H.ravel(), GZ.ravel()], 1)
    nrm_f, col_f = nrm.reshape(-1, 3), col.reshape(-1, 3)
    # in nt x nt delen, elk met een eigen satellietbeeld: veel scherper dan één beeld voor 30 km
    parts, names = [], []
    for ti in range(nt):
        for tj in range(nt):
            r0, r1, c0, c1 = rows[ti], rows[ti + 1], cols[tj], cols[tj + 1]
            a, b = np.meshgrid(np.arange(r0, r1), np.arange(c0, c1), indexing="ij")
            a, b = a.ravel(), b.ravel()
            ok = keep[a, b] | keep[a + 1, b + 1]
            # cellen die helemaal binnen het gedetailleerde terrein liggen: weglaten
            dmax = np.maximum.reduce([d[a, b], d[a + 1, b], d[a, b + 1], d[a + 1, b + 1]])
            ok &= dmax > uit - 3 * step
            a, b = a[ok], b[ok]
            if not len(a):
                continue
            v00, v10, v01, v11 = a * nx + b, (a + 1) * nx + b, a * nx + b + 1, (a + 1) * nx + b + 1
            idx = np.concatenate([np.stack([v00, v10, v01], 1), np.stack([v01, v10, v11], 1)]).ravel()
            vids, remap = np.unique(idx, return_inverse=True)
            x0, x1, z0, z1 = xs[c0], xs[c1], zs[r0], zs[r1]
            P_ = pos[vids]
            uv = np.stack([(P_[:, 0] - x0) / (x1 - x0), (P_[:, 2] - z0) / (z1 - z0)], 1)
            name = f"far_{ti}_{tj}"
            if ring is not None:  # het stuk ring dat over dit satellietbeeld valt
                rp, rn, rc, ri, rm = ring
                hier = (rm[:, 0] >= x0) & (rm[:, 0] < x1) & (rm[:, 1] >= z0) & (rm[:, 1] < z1)
                if hier.any():
                    vr, rem = np.unique(ri[hier], return_inverse=True)
                    ruv = np.stack([(rp[vr, 0] - x0) / (x1 - x0), (rp[vr, 2] - z0) / (z1 - z0)], 1)
                    remap = np.concatenate([remap.ravel(), rem.ravel() + len(vids)])
                    P_, uv = np.concatenate([P_, rp[vr]]), np.concatenate([uv, np.clip(ruv, 0, 1)])
                    parts.append(
                        {
                            "name": name,
                            "pos": P_,
                            "nrm": np.concatenate([nrm_f[vids], rn[vr]]),
                            "col": np.concatenate([col_f[vids], rc[vr]]),
                            "idx": remap,
                            "uv": uv,
                        }
                    )
                    if (ti, tj) in texs:
                        _beeld(path, name, texs[(ti, tj)][0], names)
                    continue
            parts.append(
                {"name": name, "pos": P_, "nrm": nrm_f[vids], "col": col_f[vids], "idx": remap.ravel(), "uv": uv}
            )
            if (ti, tj) in texs:
                _beeld(path, name, texs[(ti, tj)][0], names)
    write_glb(path, parts)
    return names if names else True


def _oppervlak(xs, zs, H, ring):
    """hoogte(x, z) van het verre land zoals het getekend wordt: de fijne ring waar die ligt, daarbuiten het grove net."""
    from scipy.ndimage import map_coordinates

    stap = xs[1] - xs[0]
    fijn = None
    if ring is not None:
        P = ring[0]
        fijn = np.full((int((zs[-1] - zs[0]) / CEL) + 3, int((xs[-1] - xs[0]) / CEL) + 3), np.nan, np.float32)
        fijn[np.round((P[:, 2] - zs[0]) / CEL).astype(int), np.round((P[:, 0] - xs[0]) / CEL).astype(int)] = P[:, 1]

    def hoogte(x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        y = map_coordinates(H, [(z - zs[0]) / stap, (x - xs[0]) / stap], order=1, mode="nearest")
        if fijn is None:
            return y
        f = map_coordinates(fijn, [(z - zs[0]) / CEL, (x - xs[0]) / CEL], order=1, mode="constant", cval=np.nan)
        return np.where(np.isfinite(f), np.fmax(f, y), y)

    return hoogte


def _beeld(path, name, tex, names):
    import cv2

    cv2.imwrite(str(path.parent / f"{name}.jpg"), tone_shadows(tex), [cv2.IMWRITE_JPEG_QUALITY, 85])
    names.append(name)


def _ring(xs, zs, H, col, lijn, binnen, buiten, grof, aansluiting, bos, vloer=None):
    """Strook van binnen tot buiten (m van de route) in vakken van CEL m, en met 'vloer' ook alles daarbinnen. Aan de buitenkant duikt hij onder het grove net.
    -> (punten, normalen, kleuren, driehoeken, midden per driehoek)"""
    from scipy.ndimage import map_coordinates

    nx, nz = int((xs[-1] - xs[0]) / CEL) + 1, int((zs[-1] - zs[0]) / CEL) + 1
    # alleen vakken in de strook: zoeken per rij, anders wordt het rooster bij een lange route te groot
    I = []
    for j0 in range(0, nz, 200):
        j, i = np.mgrid[j0 : min(nz, j0 + 201), 0 : nx + 1]
        d = lijn.query(
            np.stack([xs[0] + i.ravel() * CEL, zs[0] + j.ravel() * CEL], 1), distance_upper_bound=buiten + 60
        )[0]
        d = d.reshape(j.shape)
        mn = np.minimum.reduce([d[:-1, :-1], d[1:, :-1], d[:-1, 1:], d[1:, 1:]])
        mx = np.maximum.reduce([d[:-1, :-1], d[1:, :-1], d[:-1, 1:], d[1:, 1:]])
        a, b = np.nonzero((mx > (binnen - 4 if vloer is None else -1)) & (mn < buiten))
        I.append(np.stack([a + j0, b], 1))
    q = np.unique(np.concatenate(I), axis=0)
    if not len(q):
        return None
    hoek = np.stack([q, q + [1, 0], q + [0, 1], q + [1, 1]], 1)  # (rij, kolom)
    V, inv = np.unique(hoek.reshape(-1, 2), axis=0, return_inverse=True)
    inv = inv.reshape(-1, 4)
    x, z = xs[0] + V[:, 1] * CEL, zs[0] + V[:, 0] * CEL
    d = lijn.query(np.stack([x, z], 1))[0]
    stap = xs[1] - xs[0]
    waar = [(z - zs[0]) / stap, (x - xs[0]) / stap]
    y = grof(x, z) + aansluiting(x, z, d)
    net = map_coordinates(H, waar, order=1, mode="nearest")
    if bos is not None:
        b = map_coordinates(bos, waar, order=1, mode="nearest")
        y = y + np.clip((b - 0.35) / 0.4, 0, 1) * 13.0 * np.clip((d - binnen - 50) / 90, 0, 1)
    t = np.clip((d - binnen - 0.45 * (buiten - binnen)) / (0.4 * (buiten - binnen)), 0, 1)
    y = y * (1 - t) + net * t
    y -= np.where(d < binnen, 1.5, 0.12) + np.clip((d - buiten + 1.4 * stap) / stap, 0, 1) * 6.0
    if vloer is not None:
        x0, z0, cel, laag = vloer
        r = np.clip(np.round((z - z0) / cel).astype(int), 0, laag.shape[0] - 1)
        c = np.clip(np.round((x - x0) / cel).astype(int), 0, laag.shape[1] - 1)
        v = laag[r, c]
        in_ = (d < binnen - 4) & np.isfinite(v)
        y = np.where(in_, v - 2.5, y)
    F_ = np.concatenate([inv[:, [0, 1, 2]], inv[:, [2, 1, 3]]])
    P = np.stack([x, y, z], 1)
    n = np.cross(P[F_[:, 1]] - P[F_[:, 0]], P[F_[:, 2]] - P[F_[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F_[:, k], n)
    N /= np.maximum(1e-9, np.linalg.norm(N, axis=1, keepdims=True))
    N[N[:, 1] < 0] *= -1
    c = np.stack([map_coordinates(col[..., k], waar, order=1, mode="nearest") for k in range(3)], 1)
    return P, N, c, F_, P[F_][:, :, [0, 2]].mean(1)
