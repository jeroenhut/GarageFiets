"""Rebuild the redistributable European tree meshes and seamless detail maps."""

import io, json, struct, random
from pathlib import Path
from math import sin, cos, pi
import numpy as np
from PIL import Image, ImageDraw
from app3d.glb import write_glb

ROOT = Path(__file__).resolve().parents[1] / 'web3d/packs/woodland'
# height, radius, crown base, hue, silhouette
profiles = {
    'oak': (11.5, 4.7, 0.30, '668331', 'round'),
    'beech': (13, 4.2, 0.26, '547331', 'round'),
    'poplar': (15.5, 2.1, 0.22, '739346', 'column'),
    'birch': (10.2, 2.65, 0.31, '839d3d', 'open'),
    'apple': (4.5, 2.3, 0.24, '608736', 'round'),
    'olive': (5, 2.9, 0.27, '88915f', 'open'),
    'spruce': (14, 3.0, 0.10, '325d40', 'spire'),
    'fir': (16, 3.6, 0.15, '456c57', 'spire'),
    'pine': (12, 4.3, 0.57, '486b37', 'umbrella'),
    'cypress': (10, 1.22, 0.11, '355734', 'column'),
    'plane': (10.4, 4.2, 0.36, '74933d', 'round'),
    'hazel': (1.63, 0.93, 0.025, '648037', 'round'),
}


TWIJG = (236, 150, 255)  # keer het groen van het blad (de vertexkleur) geeft dit grijsbruin


def unit(x):
    return x / (np.linalg.norm(x) + 1e-10)


def rgb(code):
    return (np.array(list(bytes.fromhex(code))) / 255.0) ** 2.2


def branch(needle):
    # Cutout with a twig network, gaps and clusters of discrete sunlit leaves.
    r = random.Random(822 if needle else 17)
    im = Image.new('RGBA', (384, 384), (140, 140, 132, 0))
    pen = ImageDraw.Draw(im)
    for i in range(78):
        t = r.random() * 2 * pi
        length = r.uniform(0.2, 1) ** 0.46
        x = 192 + 158 * length * cos(t)
        y = 189 + 151 * length * sin(t)
        pen.line([(192, 351), (192 + (x - 192) * 0.45, (y + 350) * 0.54), (x, y)], (105, 92, 76, 255), width=2)
        glow = r.uniform(0.62, 1.04) * (1.08 - y / 1250)
        for j in range(86 if needle else 43):
            u, v = r.gauss(x, 14), r.gauss(y, 14)
            a = r.random() * 2 * pi if not needle else t + r.uniform(-0.7, 0.7)
            k = r.uniform(5, 12) if not needle else r.uniform(8, 19)
            w = k * (0.43 if not needle else 0.13)
            c = int(min(255, r.uniform(145, 260) * glow))
            pen.polygon(
                [
                    (u + k * cos(a), v + k * sin(a)),
                    (u - w * sin(a), v + w * cos(a)),
                    (u - k * cos(a), v - k * sin(a)),
                    (u + w * sin(a), v - w * cos(a)),
                ],
                (c, c, int(c * 0.94), 255),
            )
    return im


def make(name, h, radius, base, color, style, variant, atlas):
    r = random.Random(name + str(variant))
    h *= r.uniform(0.93, 1.06)
    radius *= r.uniform(0.9, 1.08)
    spire = style == 'spire'
    P, N, C, U, I = [], [], [], [], []
    up = np.array([0.0, 1.0, 0.0])
    bark = rgb('dbd4bd' if name == 'birch' else '675b4e' if name != 'olive' else '6d6455')
    green = rgb(color)

    def quad(xyz, normals, c, uv):
        k = len(P)
        P.extend(xyz)
        N.extend(normals)
        C.extend([c] * 4)
        U.extend(uv)
        I.extend([k, k + 1, k + 2, k, k + 2, k + 3])

    def wood(a, b, s, e, n=6):
        w = unit(b - a)
        u = unit(np.cross(w, [0.55, 0, 0.73]))
        v = np.cross(w, u)
        ring = [u * cos(2 * pi * j / n) + v * sin(2 * pi * j / n) for j in range(n + 1)]
        for j, (p, q) in enumerate(zip(ring, ring[1:])):
            u0 = 0.758 + 0.23 * j / n
            u1 = 0.758 + 0.23 * (j + 1) / n
            quad(
                [a + p * s, a + q * s, b + q * e, b + p * e],
                [p, q, q, p],
                bark,
                [(u0, 0.74), (u1, 0.74), (u1, 0.01), (u0, 0.01)],
            )

    def leaf(p, a, w, l, tint, lean):
        dx = np.array([cos(a), 0, sin(a)]) * w * 0.5
        dy = (up * cos(lean) + np.array([-sin(a), 0, cos(a)]) * sin(lean)) * l * 0.5
        n = unit(np.array([p[0], radius * 1.3, p[2]]))
        quad(
            [p - dx - dy, p + dx - dy, p + dx + dy, p - dx + dy],
            [n] * 4,
            green * tint,
            [(0.004, 0.746), (0.746, 0.746), (0.746, 0.004), (0.004, 0.004)],
        )

    drift = np.array([r.uniform(-1, 1), 0, r.uniform(-1, 1)]) * radius * 0.148

    def axis(t):
        return up * h * t + drift * t

    thick = min(h * 0.019, radius * 0.091)
    wood(axis(-0.048), axis(base), thick * 1.45, thick * 0.88, 11)
    wood(axis(base), axis(0.958), thick * 0.9, thick * 0.055, 8)
    # A spiral scaffold, forked boughs and non-coplanar branch sprays.
    count = 42 if spire else 22 if style == 'open' else 29
    for i in range(count):
        q = (i + r.random() * 0.6) / count
        t = base + q * (1 - base) * 0.89
        a = 2.39996 * i + r.random() * 0.61
        span = (1 - q) ** 0.76 if spire else (0.61 + 0.39 * sin(pi * q) ** 0.46) * (1 - 0.64 * q**5)
        length = radius * span * r.uniform(0.58, 0.93)
        v = np.array([cos(a), 0, sin(a)])
        root = axis(max(0.03, t - (0 if spire else 0.135)))
        tip = axis(t) + length * v
        mid = root * 0.56 + tip * 0.44 + up * h * (0.012 if spire else -0.022)
        wood(root, mid, thick * (0.18 if spire else 0.43), thick * 0.16, 5)
        wood(mid, tip, thick * 0.16, thick * 0.045, 4)
        diameter = radius * (0.87 if spire else 1.01) * span**0.55
        if style == 'column':
            diameter *= 1.33
        for j in range(3):
            off = (j - 1) * 0.44
            p = mid + (tip - mid) * (0.55 + 0.4 * r.random()) + np.array([-sin(a), 0, cos(a)]) * off * diameter * 0.84
            p[1] += diameter * (r.uniform(-0.12, 0.13) if spire else r.uniform(-0.1, 0.28))
            if j:
                wood(mid, p, thick * 0.10, thick * 0.022, 3)
            tint = (0.7 + 0.66 * q) * r.uniform(0.82, 1.31)
            for k in range(2):
                leaf(
                    p,
                    a + k * 1.57 + r.random() * 0.32,
                    diameter,
                    diameter * (0.8 if spire else 1.15),
                    tint,
                    r.uniform(-1.3, 1.3),
                )
    for j in range(5):
        leaf(
            axis(0.903 if spire else 0.924),
            j * 1.26,
            radius * (0.40 if spire else 0.64),
            h * (0.226 if spire else 0.168),
            1.38,
            0.13,
        )
    # Distant trees take the same silhouette and colours in two crossed planes.
    top = max(p[1] for p in P)
    width = 2.03 * max(abs(p[0]) for p in P)
    stam = 0
    if variant == 0:

        def render(source):
            canvas = Image.new('RGBA', (384, 512), (55, 76, 30, 0))
            pen = ImageDraw.Draw(canvas)

            def proj(p):
                return (192 + p[0] * 378 / width, 507 - 503 * p[1] / top)

            for k in sorted(range(0, len(P), 4), key=lambda j: P[j][2]):
                points = [proj(p) for p in P[k : k + 4]]
                hout = U[k][0] > 0.75
                # van dichtbij dempt de schorsplaat (gemiddeld 0,43 lineair) de kleur; zonder dit gloeien de stammen in de verte
                c = np.clip(((C[k] * (0.5 if hout else 1)) ** (1 / 2.2)) * 255, 0, 255).astype(int)
                if hout:
                    pen.polygon(points, tuple(c) + (255,))
                    continue
                u, v = zip(*points)
                w, l = round(max(u) - min(u)), round(max(v) - min(v))
                if min(w, l) < 2:
                    continue
                b = source.crop((0, 0, 384, 384)).resize((w, l), Image.Resampling.BILINEAR)
                x = np.array(b)
                x[:, :, :3] = x[:, :, :3] * (c / 255.0)
                canvas.alpha_composite(Image.fromarray(x), (round(min(u)), round(min(v))))
            source.paste(canvas, (512, 0))
            # waar de kroon begint: de onderste rij die breder is dan een stam
            breed = (np.array(canvas)[:, :, 3] > 90).sum(1)
            return max(0.0, round(1 - int(np.nonzero(breed > 60)[0].max()) / 507, 3))

        stam = render(atlas)
        if name not in ('pine', 'spruce', 'fir', 'cypress', 'olive'):
            dry = atlas.copy()
            twig = Image.new('RGBA', (384, 384), TWIJG + (0,))
            draw = ImageDraw.Draw(twig)

            def fork(x, y, a, l, depth):
                X, Y = x + cos(a) * l, y + sin(a) * l
                draw.line((x, y, X, Y), TWIJG + (255,), max(2, depth))
                if depth:
                    for side in (-1, 1):
                        fork(X, Y, a + side * r.uniform(0.13, 0.65), l * r.uniform(0.53, 0.85), depth - 1)

            for a in [-2.16, -1.04]:
                fork(192, 318, a, 77, 3)
            dry.paste(twig, (0, 0))
            render(dry)
            dry.save(ROOT / (name + '-winter.png'))
    return dict(name=name + '_' + str(variant), pos=P, nrm=N, col=C, uv=U, idx=I), top, width, stam


def write_tree(name, spec):
    atlas = Image.new('RGBA', (1024, 512), (93, 101, 70, 0))
    atlas.paste(branch(name in ('spruce', 'fir', 'pine', 'cypress')), (0, 0))
    noise = np.random.default_rng(77).normal(175, 29, (38, 92))
    bark = Image.fromarray(np.uint8(noise.clip(40, 255))).resize((128, 384), Image.Resampling.BICUBIC)
    atlas.paste(bark, (384, 0))
    meshes = []
    for i in range(5):
        m, top, width, stam = make(name, *spec, i, atlas)
        if i == 0:
            H, W, S = top, width, stam
        m['uv'] = [(u / 2, v) for u, v in m['uv']]
        meshes.append(m)
    path = ROOT / (name + '.glb')
    write_glb(path, meshes)
    blob = path.read_bytes()
    n = struct.unpack_from('<I', blob, 12)[0]
    doc = json.loads(blob[20 : 20 + n])
    buf = blob[28 + n :]
    pic = io.BytesIO()
    atlas.save(pic, 'PNG')
    doc['images'] = [dict(bufferView=len(doc['bufferViews']), mimeType='image/png')]
    doc['textures'] = [dict(source=0)]
    doc['bufferViews'].append(dict(buffer=0, byteOffset=len(buf), byteLength=pic.tell()))
    buf += pic.getvalue()
    buf += b'\0' * (-len(buf) % 4)
    doc['buffers'][0]['byteLength'] = len(buf)
    for i, mat in enumerate(doc['materials']):
        mat.update(alphaMode='MASK', alphaCutoff=0.31, doubleSided=True)
        mat['pbrMetallicRoughness']['baseColorTexture'] = dict(index=0)
        doc['nodes'][i]['translation'] = [i * 12.0, 0, 0]
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    path.write_bytes(
        struct.pack('<4sIII4s', b'glTF', 2, 28 + len(buf) + len(js), len(js), b'JSON')
        + js
        + struct.pack('<I4s', len(buf), b'BIN\0')
        + buf
    )
    return dict(
        file=path.name,
        height=round(H, 3),
        width=round(W, 3),
        stam=S,
        variants=5,
        evergreen=name in ('pine', 'spruce', 'fir', 'cypress', 'olive'),
    )


if __name__ == '__main__':
    ROOT.mkdir(exist_ok=True, parents=True)
    records = {name: write_tree(name, spec) for name, spec in profiles.items()}
    (ROOT / 'catalog.json').write_text(json.dumps(records, indent=2))
