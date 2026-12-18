"""Run with python -m web3d.packs.lario.modellen from the project root."""

from .vorm import *
from .geometry import material

for y, r, s, h, c in [
    (0, 0.18, 0.18, 0.14, iron),
    (0.14, 0.14, 0.08, 0.72, iron),
    (0.86, 0.105, 0.105, 0.07, brass),
    (0.93, 0.078, 0.047, 2.4, iron),
    (3.3, 0.085, 0.23, 0.17, iron),
    (3.47, 0.2, 0.29, 0.48, 'ffdaa0'),
    (3.95, 0.36, 0.065, 0.24, iron),
    (4.19, 0.06, 0, 0.2, brass),
]:
    cone(c, 0, y, 0, r, s, h, 8)
for i in [-1, 1]:
    for j in [-1, 1]:
        box(iron, i * 0.18, 3.7, j * 0.18, 0.032, 0.5, 0.032)
save('Lanterna')
for k in range(5):
    box(wood, 0, 0.46, 0.12 * k - 0.24, 1.9, 0.05, 0.108)
    if k < 4:
        box(wood, 0, 0.61 + 0.113 * k, -0.255, 1.9, 0.095, 0.045)
for x in [-0.7, 0.7]:
    for z in [-0.23, 0.23]:
        box(iron, x, 0.22, z, 0.07, 0.45, 0.07)
    box(iron, x, 0.46, -0.28, 0.055, 0.92, 0.055)
    box(iron, x, 0.41, 0, 0.08, 0.08, 0.58)
save('Panchina')
for i in [-1, 1]:
    box(stone, i * 1.41, 0.45, 0, 0.16, 0.9, 0.16)
    box('dfd5ba', i * 1.41, 0.94, 0, 0.22, 0.11, 0.22)
for y in [0.18, 0.83]:
    box(iron, 0, y, 0, 2.8, 0.051, 0.056)
for x in np.linspace(-1.26, 1.26, 15):
    box(iron, x, 0.5, 0, 0.019, 0.66, 0.019)
save('Ringhiera')


def flowers(x, y, z, scale=1):
    for j in range(9):
        a, b, d = rng.uniform(-1, 1, 3) * scale
        ball(
            ['305b2c', '54823c', '40632b'][j % 3],
            x + a * 0.35,
            y + b * 0.14,
            z + d * 0.19,
            0.21 * scale,
            0.18 * scale,
            0.17 * scale,
            5,
        )
        ball(
            ['f83b54', 'c3234f', 'ff7389'][j % 3],
            x + a * 0.39,
            y + 0.16 * scale + b * 0.11,
            z + d * 0.23,
            0.094 * scale,
            0.09 * scale,
            0.09 * scale,
            5,
        )


cone('a7522f', 0, 0, 0, 0.31, 0.44, 0.55)
cone('d17846', 0, 0.51, 0, 0.49, 0.49, 0.12)
flowers(0, 0.71, 0, 1.28)
save('Gerani')
for i in [-1, 1]:
    flowers(i * 0.43, 0.36, 0, 0.93)
box(wood, 0, 0.16, 0, 1.94, 0.31, 0.54)
box('e5a377', 0, 0.295, 0, 2, 0.08, 0.6)
save('Fioriera')
cone('664631', 0, -0.55, 0, 0.21, 0.08, 6)
for i in range(25):
    a = i * 2.4
    y = 1.6 + i * 0.34
    w = 0.83 * (1 - (i / 27) ** 3)
    ball(
        ['1f4a35', '31542c', '3b6238', '284e30'][i % 4],
        0.28 * w * cos(a),
        y,
        0.28 * w * sin(a),
        0.8 * w,
        1.2 - 0.014 * i,
        0.8 * w,
    )
save('Cipresso')
for x in [-1.6, 0, 1.6]:
    cone(wood, x, -0.36, 0, 0.058, 0.051, 2.16, 6)
for y in [0.7, 1.2, 1.65]:
    box(iron, 0, y, 0, 3.6, 0.02, 0.02)
for i in range(19):
    x = -1.76 + 0.195 * i
    ball(['477634', '659343', '86a544'][i % 3], x, 1.38 + rng.uniform(-0.14, 0.14), 0.07 * cos(i), 0.29, 0.52, 0.32, 5)
    ball('41305a', x, 0.95 + rng.random() * 0.22, 0.24, 0.065, 0.136, 0.065, 5)
save('Vigna')
for x in [-1, 1]:
    for z in [-0.75, 0.75]:
        box(wood, x, 1.25, z, 0.13, 2.55, 0.13)
    box(wood, x, 2.52, 0, 0.14, 0.14, 2.35)
for z in np.linspace(-1, 1, 7):
    box(wood, 0, 2.65, z, 2.6, 0.13, 0.09)
for i in range(30):
    x, z = rng.uniform(-1.25, 1.25), rng.uniform(-1, 1)
    ball(['486a2f', '668b43'][i % 2], x, 2.76, z, 0.4, 0.18, 0.4, 5)
    if i % 2:
        ball('9578ce', x, 2.39, z, 0.14, 0.4, 0.14, 5)
save('Pergola')
cone(wood, 0, 0, 0, 0.043, 0.042, 2.65)
cone(iron, 0, 0, 0, 0.3, 0.3, 0.07)
for i in range(12):

    def point(j, y):
        return (1.45 * cos(j * pi / 6), y, 1.45 * sin(j * pi / 6))

    c = cream if i % 2 else red
    tri(c, point(i, 2.24), (0, 2.7, 0), point(i + 1, 2.24))
    quad(c, point(i, 2.24), point(i + 1, 2.24), point(i + 1, 2.08), point(i, 2.08))
cone(cream, 0, 0.77, 0, 0.59, 0.59, 0.06, 16)
for x in [-0.86, 0.86]:
    box(wood, x, 0.43, 0, 0.43, 0.045, 0.45)
    box(wood, x * 1.23, 0.72, 0, 0.04, 0.47, 0.45)
    for z in [-0.2, 0.2]:
        for dx in [-0.175, 0.175]:
            box(iron, x + dx, 0.215, z, 0.026, 0.43, 0.026)
save('Terrazza')


def hull(L, B, H, c):
    def shape(i, j):
        t = i / 10
        return (
            L * (t - 0.5) * [0.84, 1, 1][j],
            H * [-0.21, 0.77, 1][j],
            B * (0.83 + 0.29 * sin(t * pi) - 0.8 * t**5) * [0.63, 1, 1][j],
        )

    for i in range(10):
        for sign in [1, -1]:

            def p(i, j):
                x, y, z = shape(i, j)
                return (x, y, z * sign)

            for j in range(2):
                vs = [p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)]
                quad(c if not j else white, *vs[::sign])
            if sign == 1:
                left = [p(i, 2), p(i + 1, 2)]
        quad('c3a584', left[0], left[1], p(i + 1, 2), p(i, 2))
    for i in [0, 10]:
        x, y, z = shape(i, 2)
        X, Y, Z = shape(i, 0)
        quad(c, (x, y, z), (x, y, -z), (X, Y, -Z), (X, Y, Z))


hull(4, 0.81, 0.45, navy)
for x in [-1, -0.15, 0.7]:
    box(wood, x, 0.49, 0, 0.33, 0.09, 1.34)
save('Barca')
for col, name in [(red, 'VelaRossa'), (navy, 'VelaBlu')]:
    hull(7.5, 1.21, 0.69, col)
    box(white, -0.43, 0.88, 0, 2.68, 0.4, 1.55)
    for z in [-0.79, 0.79]:
        box(glass, -0.45, 0.94, z, 2.1, 0.2, 0.03)
    cone(iron, 0.25, 0.68, 0, 0.054, 0.04, 9)
    for a, b, c in [
        ((0.15, 9.43, 0), (-3.15, 1.67, 0), (0.15, 1.67, 0)),
        ((0.37, 8.35, 0), (0.37, 1.46, 0), (3.56, 1.05, 0)),
    ]:
        t = np.array(a) * 0.24 + np.array(b) * 0.76
        u = np.array(a) * 0.24 + np.array(c) * 0.76
        tri(white, a, t, u)
        quad(col, t, b, c, u)
    save(name)
hull(34, 3.8, 1.7, green)
for k in range(2):
    y = 1.72 + k * 2.7
    length = 24 - k * 5
    box(white, -1, y + 1.29, 0, length, 2.58, 5.6)
    for z in [-2.82, 2.82]:
        for x in np.arange(-length / 2, length / 2 - 1, 1.51):
            box(glass, x - 1, y + 1.5, z, 1.3, 1.28, 0.05)
    box(white, -1, y + 2.6, 0, length + 3, 0.22, 6.65)
    box(green, -1, y + 0.14, 0, length + 2, 0.16, 6.25)
box(white, 5, 7.99, 0, 5, 1.65, 4.7)
box(glass, 5, 8.19, 0, 5.03, 0.86, 4.73)
cone(iron, -5, 7, 0, 0.9, 0.72, 3)
cone(red, -5, 9, 0, 0.8, 0.8, 0.52)
save('Battello')


def arch(x, y, z, r, h):
    box(glass, x, y + h / 2, z, 2 * r, h, 0.055)
    for i in range(16):

        def p(i, r):
            return (x + r * cos(i * pi / 16), y + h + r * sin(i * pi / 16), z)

        tri(glass, (x, y + h, z), p(i, r), p(i + 1, r))
        quad(cream, p(i, r), p(i, r + 0.145), p(i + 1, r + 0.145), p(i + 1, r))
    for s in [-1, 1]:
        box(cream, x + s * (r + 0.07), y + h / 2, z, 0.17, h, 0.19)


def roof(x, y, z, w, d, h):
    for s in [-1, 1]:
        a = (x + s * w, y, z - d)
        b = (x + s * w, y, z + d)
        c = (x + s * (w - d * 0.72), y + h, z)
        tri('b44f33', a, b, c)
        quad(
            'c35e3c',
            (x - w, y, z + s * d),
            (x + w, y, z + s * d),
            (x + w - d * 0.72, y + h, z),
            (x - w + d * 0.72, y + h, z),
        )
    box(cream, x, y - 0.11, z, w * 2, 0.24, d * 2)


for tint, name in [('e8ad61', 'CasaOcra'), ('e6a492', 'CasaRosa')]:
    box(tint, 0, 4.5, 0, 9, 11, 7)
    roof(0, 10, 0, 4.9, 3.9, 1.78)
    for k in [-3, 0, 3]:
        arch(k, 0, 3.55, 1.2, 2)
        for y in [4.96, 8.1]:
            box(cream, k, y, 3.55, 1.34, 2, 0.13)
            box(glass, k, y, 3.64, 1.1, 1.83, 0.07)
            for s in [-1, 1]:
                box(green, k + s * 0.96, y, 3.6, 0.55, 2, 0.12)
                for j in range(6):
                    box('337060', k + s * 0.96, y - 0.81 + 0.3 * j, 3.68, 0.53, 0.055, 0.06)
            box(cream, k, y, 3.7, 0.06, 1.83, 0.05)
            box(cream, k, y - 0.99, 3.7, 1.55, 0.13, 0.42)
            if y < 6:
                flowers(k, y - 0.65, 3.98, 0.97)
        box(cream, k, 3.39, 3.58, 3.06, 0.22, 0.33)
    for s in [-1, 1]:
        for k in [-2, 0, 2]:
            for y in [2, 5, 8]:
                box(glass, s * 4.51, y, k, 0.07, 1.68, 1.1)
        for k in [-3, 0, 3]:
            for y in [2, 5, 8]:
                box(glass, k, y, -3.52, 1.1, 1.7, 0.08)
    box(stone, -2, 11.31, 0, 0.69, 2.78, 0.65)
    box(wood, -2, 12.76, 0, 0.88, 0.25, 0.9)
    save(name)
box('edc284', 0, 7, 0, 4.2, 16, 4.2)
for y in [0, 6, 11.5, 14.95]:
    box(cream, 0, y, 0, 4.6, 0.36, 4.6)
for x in [-1.94, 1.94]:
    for z in [-1.94, 1.94]:
        box(cream, x, 7.5, z, 0.43, 14.9, 0.43)
for s in [-1, 1]:
    box(glass, 0, 13.3, s * 2.11, 2, 2.28, 0.09)
    box(glass, s * 2.11, 13.3, 0, 0.09, 2.28, 2)
    for y in [3, 8.5]:
        box(glass, 0, y, s * 2.11, 0.48, 1.42, 0.09)
cone('676862', 0, 15, 0, 3.22, 0.13, 4.48, 8)
box(iron, 0, 19.7, 0, 0.1, 1.5, 0.1)
box(iron, 0, 20, 0, 0.83, 0.09, 0.09)
save('Campanile')

for name in manifest:
    material(D / (name + '.glb'))
from .botanica import grow
from .borgo import build, strada

build()
strada()
grow()
(D / 'catalog.json').write_text(json.dumps(manifest, indent=2))
