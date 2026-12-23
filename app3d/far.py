"""Verre omgeving: bergen en heuvels tot ±9 km rond de route, als één lichte mesh (zoals in Zwift aan de horizon).
Grof hoogtemodel (Terrarium zoom 11), kleur naar hoogte en steilte: weiden, bos, rots en sneeuw."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from .glb import write_glb

RADIUS = 14000.0  # m; tot en met 15.0 was dit 9 km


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
):
    """-> False (mislukt), True (gekleurd naar hoogte) of 'ortho' (met satellietbeeld far_ortho.jpg)."""
    xmin, xmax, zmin, zmax = rx.min() - RADIUS, rx.max() + RADIUS, rz.min() - RADIUS, rz.max() + RADIUS
    step = max(60.0, max(xmax - xmin, zmax - zmin) / max_cells)
    xs, zs = np.arange(xmin, xmax + step, step), np.arange(zmin, zmax + step, step)
    GX, GZ = np.meshgrid(xs, zs)
    lat, lon = F.latlon(GX.ravel(), GZ.ravel())
    Habs = dem.sample(np.asarray(lat), np.asarray(lon)).reshape(GX.shape).astype(float)
    if not np.isfinite(Habs).all() or np.ptp(Habs) < 1:
        return False
    d, _ = cKDTree(np.stack([rx, rz], 1)).query(np.stack([GX.ravel(), GZ.ravel()], 1))
    d = d.reshape(GX.shape)
    keep = d < RADIUS + step
    # onder het gedetailleerde terrein langs de route wegzakken (dat ligt er dan overheen)
    # binnen het gedetailleerde terrein (inner m rond de route) mag de grove verre mesh NOOIT boven komen: op steile hellingen
    # snijdt een driehoek van 60-120 m anders dwars door de weg (egaal groen vlak over het asfalt)
    H = (
        Habs
        - Y0
        - np.clip((inner + 2 * step - d) / step, 0, 3) * 25.0
        - np.clip((inner + 3 * step - d) / (3 * step), 0, 1) * 6
    )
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
        lift = np.clip((forest_f - 0.35) / 0.4, 0, 1) * 14.0 * np.clip((d - inner - 400) / 600, 0, 1)
        H = H + lift
        gz2, gx2 = np.gradient(H + Y0, step)
        nrm = np.stack([-gx2, np.ones_like(gx2), -gz2], -1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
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
            ok &= dmax > inner - 20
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
            parts.append(
                {"name": name, "pos": P_, "nrm": nrm_f[vids], "col": col_f[vids], "idx": remap.ravel(), "uv": uv}
            )
            if (ti, tj) in texs:
                import cv2

                cv2.imwrite(
                    str(path.parent / f"{name}.jpg"), tone_shadows(texs[(ti, tj)][0]), [cv2.IMWRITE_JPEG_QUALITY, 85]
                )
                names.append(name)
    write_glb(path, parts)
    return names if names else True
