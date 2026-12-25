"""Platen voor de fietser: uitvouwen, soort stof per beeldpunt, plooien en naden als reliëf, en schaduw in de hoeken.

Alles volgt uit de plek op het lichaam in rust (R), dus een streep loopt door over een naad in het plaatje.
"""

import cv2
import numpy as np

LETTER = "/usr/share/fonts/opentype/inter/Inter-ExtraBoldItalic.otf"


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def uitvouwen(P, F, S, plat, rond, los):
    """-> uv per hoek (driehoeken x 3 x 2) en de schaduw in hoeken per hoek.
    plat: driehoeken met één effen kleur, die delen per soort een vlakje bovenin de plaat. rond: de helm, van bovenaf afgerold.
    los: telt niet mee voor de schaduw (de tweede helm zit op dezelfde plek)."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    m = bpy.data.meshes.new("m")
    m.from_pydata(P.tolist(), [], F[~los].tolist())
    m.update()
    o = bpy.data.objects.new("m", m)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    if len(m.polygons) != (~los).sum():
        raise ValueError("dubbele driehoeken in het model")
    schaduw = hoekschaduw(o)
    schaduw[np.unique(F[los])] = 0.95
    import xatlas

    lijf = ~plat & ~rond
    uv = np.zeros((len(F), 3, 2))

    def eigen(Q, G):  # net met alleen de gebruikte punten
        n, terug = np.unique(G, return_inverse=True)
        return Q[n], terug.reshape(-1, 3)

    # het lijf: lange, rustige stukken; op ware grootte (m) zodat de helm er in dezelfde maat bij kan
    p, f = eigen(P, F[lijf])
    a = xatlas.Atlas()
    a.add_mesh(p.astype("f4"), f.astype("u4"))
    c = xatlas.ChartOptions()
    c.max_cost, c.normal_deviation_weight, c.max_iterations = 9.0, 1.1, 4
    c.roundness_weight, c.straightness_weight = 0.02, 4.0
    k = xatlas.PackOptions()
    k.texels_per_unit, k.padding = 1000.0, 3
    a.generate(c, k)
    vm, idx, q = a[0]
    q = q * [a.width, a.height] / 1000.0
    delen = [(lijf, q, idx)]
    h = P[F[rond]]
    d = h - np.array([0, h[..., 1].min() + 0.005, (h[..., 2].min() + h[..., 2].max()) / 2])
    straal = np.arccos(np.clip(d[..., 1] / np.linalg.norm(d, axis=-1), -1, 1)) * 0.13
    hoek = np.arctan2(d[..., 0], d[..., 2])
    n, een, terug = np.unique(F[rond], return_index=True, return_inverse=True)
    delen.append(
        (rond, np.stack([straal * np.sin(hoek), straal * np.cos(hoek)], -1).reshape(-1, 2)[een], terug.reshape(-1, 3))
    )
    b = xatlas.Atlas()
    for _, q, f in delen:
        b.add_uv_mesh((q * 1000).astype("f4"), f.astype("u4"))
    k = xatlas.PackOptions()
    k.padding, k.resolution, k.blockAlign = 5, 2048, True
    c = xatlas.ChartOptions()
    c.use_input_mesh_uvs = True
    b.generate(c, k)
    maat = max(b.width, b.height)
    print("eilanden", b.chart_count, "vulling", round(b.utilization, 2), "plaat", b.width, b.height)
    for i, (m_, _, f) in enumerate(delen):
        vm, idx, q = b[i]
        uv[m_] = (q * [b.width, b.height] / maat * 0.968)[idx]
    n = 32
    uv[plat] = np.stack([(S[plat] + 0.5) / n, np.full(plat.sum(), 1 - 0.5 / n)], -1)[:, None]
    return uv, schaduw


def hoekschaduw(o, stappen=96):
    """Schaduw in plooien en hoeken (Cycles), per hoek van elke driehoek."""
    import bpy

    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = stappen
    w = s.world = bpy.data.worlds.new("w")
    w.light_settings.distance = 0.24
    o.data.materials.append(bpy.data.materials.new("m"))
    o.data.shade_smooth()
    k = o.data.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
    o.data.color_attributes.active_color = k
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    a = np.zeros(len(o.data.vertices) * 4, "f4")
    o.data.color_attributes["ao"].data.foreach_get("color", a)
    o.data.color_attributes.remove(o.data.color_attributes["ao"])
    return a.reshape(-1, 4)[:, 0]


def raster(uv, S):
    """-> per beeldpunt de driehoek (-1 = leeg) en de gewichten van de hoeken. v = 0 onderaan, rij 0 bovenaan."""
    T = np.full((S, S), -1, np.int32)
    p = np.stack([uv[..., 0] * S - 0.5, (1 - uv[..., 1]) * S - 0.5], -1)
    q = np.round(p * 256).astype(np.int32)
    for i in range(len(q)):
        cv2.fillConvexPoly(T, q[i], int(i), lineType=8, shift=8)
    y, x = np.nonzero(T >= 0)
    t = T[y, x]
    a, b, c = p[t, 0], p[t, 1], p[t, 2]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    w1 = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / d
    w2 = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / d
    w = np.clip(np.stack([1 - w1 - w2, w1, w2], 1), 0, 1)
    return T, y, x, t, w / w.sum(1, keepdims=True)


def ruis(P, golf, zaad):
    """Zachte ruis in de ruimte, -1..1; golf = lengte in m per as."""
    from scipy.ndimage import map_coordinates

    r = np.random.default_rng(zaad).uniform(-1, 1, (33, 33, 33)).astype("f4")
    q = (P / np.asarray(golf, float)).T % 32
    return map_coordinates(r, q, order=1, mode="wrap")


def tekst(woord, u, v, hoog, spatie=0.0):
    """Masker 0..1 van een woord, met het midden op (0, 0); u naar rechts, v omhoog, in m."""
    from PIL import Image, ImageDraw, ImageFont

    f = ImageFont.truetype(LETTER, 160)
    extra = int(spatie * 160)
    b = sum(int(f.getlength(c)) + extra for c in woord) - extra
    im = Image.new("L", (b + 60, 200), 0)
    d = ImageDraw.Draw(im)
    x = 30
    for c in woord:
        d.text((x, 150), c, 255, font=f, anchor="ls")
        x += int(f.getlength(c)) + extra
    a = np.asarray(im, "f4") / 255
    k = 116 / hoog  # hoofdletter = 116 beeldpunten
    from scipy.ndimage import map_coordinates

    return map_coordinates(a, [92 - v * k, u * k + a.shape[1] / 2], order=1)


def reliëf(H, T, uv, P, F, S, sterk=1.0):
    """Hoogte (m) per beeldpunt -> normaalplaat (x = u, y = v)."""
    opp = lambda q: (
        np.abs(
            (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1])
            - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])
        )
        / 2
    )
    A = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2
    m = np.sqrt(np.maximum(1e-12, A) / np.maximum(1e-12, opp(uv) * S * S))  # m per beeldpunt
    maat = np.where(T >= 0, m[np.maximum(T, 0)], 1.0)
    vol = T >= 0
    # buiten de eilanden de rand doorzetten, anders ontstaat daar een richel
    G = H.astype("f4").copy()
    M = vol.astype("f4")
    for _ in range(3):
        som, n = cv2.blur(G * M, (3, 3)), cv2.blur(M, (3, 3))
        nieuw = (M == 0) & (n > 0)
        G[nieuw] = som[nieuw] / n[nieuw]
        M[nieuw] = 1
    gx = (np.roll(G, -1, 1) - np.roll(G, 1, 1)) / (2 * maat) * vol
    gy = (np.roll(G, 1, 0) - np.roll(G, -1, 0)) / (2 * maat) * vol
    N = np.stack([-gx * sterk, -gy * sterk, np.ones_like(gx)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    return np.uint8(np.clip(N * 127.5 + 128, 0, 255))


def dicht(A, vol, keer=8):
    """Kleur van de eilanden een stukje naar buiten trekken (tegen randen bij verkleinen)."""
    A, M = A.copy(), vol.astype("u1")
    k = np.ones((3, 3), "u1")
    for _ in range(keer):
        M2 = cv2.dilate(M, k)
        D = cv2.dilate(A * (M[..., None] if A.ndim == 3 else M), k)
        nieuw = (M2 > 0) & (M == 0)
        A[nieuw] = D[nieuw]
        M = M2
    return A
