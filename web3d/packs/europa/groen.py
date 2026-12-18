"""Herbruikbare veldmodules in meters, gebladerte en losse 3D-planten."""

from web3d.packs.lario.vorm import *
from web3d.packs.lario import botanica as bot
from web3d.packs.lario.geometry import material
import cv2

D = Path(__file__).parent / 'models'
D.mkdir(exist_ok=True)
bot.D = D


def export(name):
    p = np.asarray(V)
    n = flat_normals(p)
    q = p[:, [0, 2]].copy()
    a = abs(n[:, 1]) < 0.6
    q[a, 1] = -p[a, 1]
    write_glb(D / (name + '.glb'), [dict(name=name, pos=p, nrm=n, col=C, uv=q)])
    material(D / (name + '.glb'))
    manifest[name] = dict(m=np.ptp(p, axis=0).round(2).tolist(), triangles=len(p) // 3)
    V.clear()
    C.clear()


greenery = {
    'wheat': ('d9af55', 0.93, 240),
    'barley': ('d8c780', 0.83, 205),
    'maize': ('81a235', 2.03, 13),
    'sunflower': ('669235', 1.50, 13),
    'rape': ('8da331', 1.03, 115),
    'roots': ('557329', 0.48, 50),
    'meadow': ('88a346', 0.39, 330),
    'flowers': ('709237', 0.58, 205),
    'reeds': ('9f9e48', 1.26, 95),
    'vine': ('698437', 1.32, 40),
    'heather': ('7c834f', 0.57, 160),
    'fern': ('537a2e', 0.69, 52),
}


def strip(kind, c, h, count):
    N = 768
    leaf = np.zeros((512, N, 4), np.uint8)
    base = np.array(tuple(bytes.fromhex(c)))[::-1]
    leaf[:, :, :3] = base * 0.7

    def col(rgb, v):
        return tuple(int(e) for e in np.clip(rgb * v, 0, 255)) + (255,)

    for i in range(count):
        x = rng.uniform(-12, N + 12)
        y = 508 + rng.uniform(-16, 32)
        dr = rng.normal(12, 21)
        top = rng.uniform(47, 180) + 65 * (i / count)
        r = rng.uniform(0.68, 1.24) * (1 - 0.32 * i / count)
        wheat = kind in ('wheat', 'barley')
        large = kind in ('maize', 'sunflower')

        def pt(t):
            return np.array([x + dr * t * t + 6 * sin(3 * t), y + (top - y) * t])

        cv2.polylines(
            leaf, [np.int32([pt(t) for t in np.arange(0, 1.01, 0.1)])], False, col(base, r), 6 if large else 2
        )
        for j in range(8 if large or kind in ('vine', 'fern', 'roots') else 3):
            t = 0.11 + 0.76 * j / 8 if j >= 3 or large or kind in ('vine', 'fern', 'roots') else 0.24 + j * 0.16
            p = pt(t)
            s = (-1) ** j
            length = rng.uniform(43, 117) if large else rng.uniform(12, 38)
            a = rng.uniform(16, 87) * (1.36 if wheat else 1)
            w = 19 if kind in ('sunflower', 'vine', 'roots') else (10 if large else 3)
            ps = [
                p,
                p + [s * length * 0.4, -a * 0.67 - w],
                p + [s * length * 0.82, -a - w],
                p + [s * length, -a + (21 if large else 0)],
                p + [s * length * 0.55, -a * 0.73 + w],
            ]
            cv2.fillConvexPoly(leaf, np.int32(ps), col(base, r * rng.uniform(0.8, 1.13)))
            if kind == 'fern':
                for u in range(8):
                    p0 = p + np.array([length * s, -a]) * u / 9
                    cv2.line(
                        leaf, tuple(p0.astype(int)), tuple((p0 + [s * 14, -11]).astype(int)), col(base, r * 1.17), 4
                    )
        p = pt(1).astype(int)
        xy = tuple(p)
        if wheat or kind == 'reeds':
            cv2.ellipse(
                leaf, xy, (3 if wheat else 5, 22), int(dr * 0.27), 0, 360, col(base, r * 1.26 if wheat else 0.56), -1
            )
            for k in range(10):
                dx = (-1) ** k * 5
                dy = k * 4 - 22
                cv2.line(
                    leaf,
                    (p[0], p[1] + dy),
                    (p[0] + dx, p[1] + dy - (18 if kind == 'barley' else 8)),
                    col(base, r * 1.28),
                    2,
                )
        if kind in ('sunflower', 'rape', 'heather', 'flowers'):
            co = {
                'sunflower': 'ffb919',
                'rape': 'ffdb22',
                'heather': 'bb709a',
                'flowers': rng.choice(['fdf3dd', 'ab93e8', 'edb435', 'd64024']),
            }[kind]
            pet = np.array(tuple(bytes.fromhex(co)))[::-1]
            for k in range(12):
                t = k * pi / 6
                d = 20 if kind == 'sunflower' else (rng.uniform(1, 17) if kind in ('rape', 'heather') else 6)
                pp = tuple((p + [cos(t) * d, sin(t) * d]).astype(int))
                cv2.ellipse(leaf, pp, (12 if kind == 'sunflower' else 6, 5), k * 30, 0, 360, col(pet, r * 1.22), -1)
            cv2.circle(
                leaf,
                xy,
                15 if kind == 'sunflower' else 3,
                (21, 48, 84, 255) if kind == 'sunflower' else (20, 171, 210, 255),
                -1,
            )
    leaf[:, :, :3] = np.uint8(leaf[:, :, :3] * np.linspace(1, 0.58, 512)[:, None, None])
    png = cv2.imencode('.png', leaf, [cv2.IMWRITE_PNG_COMPRESSION, 8])[1].tobytes()
    (D / (kind + '.png')).write_bytes(png)
    verts = []
    uv = []
    colors = []

    def card(x, z, w, t):
        u = cos(t) * w * 0.5
        v = sin(t) * w * 0.5
        h0 = h * rng.uniform(0.86, 1.13)
        verts.extend(
            [
                (x - u, -0.17, z - v),
                (x + u, -0.17, z + v),
                (x + u + 0.06, h0, z + v),
                (x + u + 0.06, h0, z + v),
                (x - u + 0.06, h0, z - v),
                (x - u, -0.17, z - v),
            ]
        )
        uv.extend([(0, 1), (1, 1), (1, 0), (1, 0), (0, 0), (0, 1)])
        colors.extend([np.ones(3) * rng.uniform(0.83, 1)] * 6)

    if kind == 'vine':
        for j in (-1, 0, 1):
            card(0, j * 0.22, 5, 0.02 * j)
    elif kind in ('flowers', 'reeds', 'heather', 'fern'):
        for j in range(4):
            card(rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 1.8, j * 0.92)
    else:
        for j in range(7):
            q = j * 0.73 - 2.19
            card(0, q, 5.25, rng.uniform(-0.025, 0.025))
            if kind not in ('maize', 'sunflower', 'roots') or j % 3 == 0:
                card(q, 0, 5.25, pi / 2 + 0.033)
    p = np.array(verts)
    n = np.tile([0.0, 1.0, 0.0], (len(p), 1))
    write_glb(D / (kind + '.glb'), [dict(name=kind, pos=p, uv=uv, col=colors, nrm=n)])
    material(D / (kind + '.glb'), png)
    manifest[kind] = dict(m=np.ptp(p, axis=0).round(2).tolist(), triangles=len(p) // 3, alphaMask=kind + '.png')


def tree(name, h, w, colors):
    bot.branch((0, -0.27, 0), (0, h * 0.53, 0), h * 0.035, h * 0.021, 7)
    for k in range(11):
        t = k * 2.399
        pos = np.array([0, h * (0.22 + 0.03 * k), 0])
        b = np.array([cos(t) * w * 0.54, h * (0.49 + k * 0.034), sin(t) * w * 0.54])
        bot.branch(pos, b, h * 0.013, h * 0.007, 5)
        for j in (-1, 0, 1):
            t1 = t + 0.61 * j
            v = w * (1 - (k / 12) ** 2 * 0.67) * rng.uniform(0.77, 1.15)
            a = np.array([cos(t1) * v, b[1] + h * rng.uniform(-0.02, 0.12), sin(t1) * v])
            bot.branch(b, a, 0.027, 0.012, 4)
            for ii in range(5):
                ang = ii * 1.29 + t
                bot.frond(
                    a - [0, h * 0.076, 0],
                    a + [cos(ang) * w * 0.58, h * (0.18 if k > 6 else 0.12), sin(ang) * w * 0.58],
                    w * 0.99,
                    str(rng.choice(colors.split())),
                    rng.uniform(-0.86, 0.86),
                )
    bot.finish(name, twig)


def bale(name, wrapped=False):
    for i in range(24):
        t = i * pi / 12
        a = t + pi / 12

        def q(t, x):
            return x, 0.68 + 0.69 * cos(t), 0.69 * sin(t)

        co = rng.choice(['c9984c', 'd7b771', 'c89c58', 'bc9555'] if not wrapped else ['fcf6dc', 'dadbc7'])
        quad(co, q(t, -0.69), q(t, 0.69), q(a, 0.69), q(a, -0.69))
        for s in (-1, 1):
            tri(co, q(t, s * 0.69), q(a, s * 0.69), (s * 0.69, 0.68, 0))
    export(name)


def plant(name):
    for x, z in [(0, 0), (0.38, 0.34), (-0.49, 0.62), (-0.3, -0.48), (0.45, -0.66)]:
        h = rng.uniform(1.26, 1.85)
        cone('60823b', x, 0, z, 0.024, 0.012, h, 5)
        for k in range(7):
            t = k * 2.36
            y = h * (0.22 + 0.084 * k)
            a = np.array([x, y, z])
            v = np.array([cos(t), 0, sin(t)])
            u = np.array([sin(t), 0, -cos(t)])
            b = a + 0.25 * v + [0, 0.19, 0]
            d = a + 0.47 * v + [0, 0.12, 0]
            quad('739332', a, b + u * 0.098, d, b - u * 0.098)
        if name == 'helianthus':
            for j in range(12):
                t = j * pi / 6
                a = np.array([x, h, z])
                v = np.array([cos(t), sin(t), 0])
                u = np.array([sin(t), -cos(t), 0])
                quad('fcbe22', a, a + v * 0.12 + u * 0.032, a + v * 0.178, a + v * 0.12 - u * 0.032)
            ball('573821', x, h, z, 0.089, 0.092, 0.04)
        else:
            for j in (-1, 1):
                ball('d9b140', x + 0.046 * j, h * (0.52 + 0.11 * j), z, 0.041, 0.14, 0.037, 5)
    export(name)


if __name__ == '__main__':
    for k, v in greenery.items():
        strip(k, *v)
    twig = bot.atlas()
    (D / 'Foglie.png').write_bytes(twig)
    for v in [
        ('apple', 3.65, 1.61, '668931 46692d 718b31'),
        ('olive', 4.1, 1.86, '879563 809565 687d52'),
        ('oak', 10.7, 3.98, '71903b 64823e 57752b'),
        ('beech', 11.4, 2.77, '79983f 6c8833 658836'),
        ('poplar', 13.5, 1.61, '617c33 789745 86a54b'),
        ('birch', 8.63, 2.06, '96ac4c 83a949 96a958'),
    ]:
        tree(*v)
    bale('bale')
    bale('silage', True)
    plant('helianthus')
    plant('corn')
    for s in (-1, 1):
        box('6d5237', s * 2.38, 0.67, 0, 0.088, 1.61, 0.091)
    for y in (0.48, 0.92, 1.19):
        box('4f5142', 0, y, 0, 4.92, 0.025, 0.02)
    export('trellis')
    for i in range(7):
        x = i * 0.42 - 1.26
        for j in range(4 - abs(i - 3)):
            box('795233', x, j * 0.35 + 0.18, 0, 0.38, 0.34, 1.71)
            box('d5975b', x, j * 0.35 + 0.18, 0.86, 0.32, 0.28, 0.033)
    export('woodpile')
    for i in (-1, 1):
        for j in (-1, 1):
            box('948469', i * 0.66, 0.67, j * 0.39, 0.115, 1.52, 0.115)
            box('745739', i * 0.66, 1.72, j * 0.39, 0.116, 1.13, 0.116)
    for i in range(5):
        box('b98b58', 0, 0.6 + i * 0.135, 0, 1.73, 0.11, 0.92)
    for i in (-1, 1):
        for j in (-1, 1):
            box('735337', i * 0.48, 1.5, j * 0.52, 0.084, 2.94, 0.085)
        quad('614637', (-1, 2.81, 0), (1, 2.81, 0), (1, 2.33, i * 0.95), (-1, 2.33, i * 0.95))
    export('hayrack')
    (D / 'index.json').write_text(json.dumps(manifest, indent=2))
    print(len(manifest), 'landscape models')
