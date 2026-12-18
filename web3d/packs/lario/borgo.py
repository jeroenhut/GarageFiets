"""Parametric shop fronts, ironwork and architectural details. +Z faces the street."""

from .vorm import *
from .geometry import material


def archway():
    # Projecting, segmented limestone surround around a recessed double door.
    box('271c1b', 0, 1.08, 0.063, 1.8, 2.38, 0.13)
    for s in (-1, 1):
        x = 0.965 * s
        box('ddc99e', x, 1.02, 0.161, 0.238, 2.15, 0.297)
        box('c8ab84', x, 0.19, 0.162, 0.286, 0.45, 0.333)
        box('fff0cd', x, 2.03, 0.185, 0.323, 0.144, 0.364)
        box('a9845b', x, 1.96, 0.17, 0.285, 0.045, 0.36)
        box('72442c', s * 0.392, 1, 0.169, 0.717, 2, 0.086)
        box('302b23', s * 0.392, 1.26, 0.219, 0.61, 1.25, 0.04)
        for k in range(3):
            box(['263339', '2e4248', '41555b'][k], s * 0.392, 0.872 + k * 0.400, 0.247, 0.557, 0.371, 0.038)
        for xx in [-0.20, 0.20]:
            box('8c5c37', s * 0.392 + xx, 0.345, 0.251, 0.29, 0.45, 0.035)
        box(brass, s * 0.092, 1.1, 0.29, 0.035, 0.28, 0.045)
    box('9b6b47', 0, 2.04, 0.215, 1.68, 0.083, 0.073)
    box('f0d8a7', 0, 0.025, 0.225, 1.84, 0.14, 0.56)

    def p(i, r, z):
        a = i * pi / 13
        return (r * cos(a), 2.08 + 0.68 * r * sin(a), z)

    for i in range(13):
        r = 1.19 if i == 6 else 1.082
        tri('243338', (0, 2.08, 0.18), p(i, 0.86, 0.18), p(i + 1, 0.86, 0.18))
        quad(
            ('f1e0bb', 'd5b994', 'e5cda3')[i % 3],
            p(i, 0.845, 0.34),
            p(i, r, 0.34),
            p(i + 1, r, 0.34),
            p(i + 1, 0.845, 0.34),
        )
        for rr in (r, 0.846):
            quad('ba9972', p(i, rr, 0.0), p(i, rr, 0.34), p(i + 1, rr, 0.34), p(i + 1, rr, 0.0))
        if i % 2:
            quad('8d693f', (0, 2.08, 0.196), p(i - 0.105, 0.85, 0.196), p(i + 0.105, 0.85, 0.196), (0, 2.10, 0.196))
    save('Portale')


def shade(col, name):
    box('775234', 0, 0.034, 0.111, 2.51, 0.114, 0.19)
    for s in [-1, 1]:
        box(iron, s * 1.14, -0.38, 0.534, 0.03, 0.044, 1.06)
        box(iron, s * 1.14, -0.2, 0.1, 0.041, 0.44, 0.038)
    for i in range(15):
        c = col if i % 2 == 0 else 'fff0ca'
        x = (i - 7.5) * 0.165
        z = x + 0.165
        quad(c, (x, 0.053, 0.08), (x, -0.372, 1.148), (z, -0.372, 1.148), (z, 0.053, 0.08))
        quad(c, (x, -0.372, 1.148), (x, -0.49, 1.15), (z, -0.49, 1.15), (z, -0.372, 1.148))
        for j in range(5):

            def lip(a):
                return (x + 0.0825 * (1 - cos(a * pi / 5)), -0.49 - 0.067 * sin(a * pi / 5), 1.15)

            tri(c, (x + 0.0825, -0.49, 1.15), lip(j), lip(j + 1))
    save(name)


def planter(x, y, z):
    box('8c472f', x, y, z, 1.017, 0.19, 0.235)
    box('d88054', x, y + 0.081, z, 1.08, 0.052, 0.281)
    box('4a3228', x, y + 0.106, z, 1.023, 0.01, 0.238)
    # Drooping sprays, faceted flower umbel clusters
    for i in range(25):
        a = 2.4 * i
        xx = x + 0.536 * sin(a)
        zz = z + 0.08 + 0.142 * cos(a)
        yy = y + 0.183 + rng.uniform(-0.094, 0.088) - 0.28 * (i % 6 == 0)
        if i % 6 == 0:
            zz = z + 0.19
        for j in range(3):
            t = a + 2.09 * j
            d = sin(t) * 0.12
            e = cos(t) * 0.126
            A = (xx, yy - 0.07, zz)
            B = (xx + d, yy + 0.065, zz + e)
            l = ['355923', '568124', '6a993d', '275324'][i % 4]
            tri(l, A, (xx + e * 0.6, yy, zz - d * 0.6), B)
            tri(l, A, B, (xx - e * 0.6, yy, zz + d * 0.6))
        if i % 2:
            for j in range(3):
                px = xx + 0.048 * sin(j * 2.9)
                py = yy + 0.074 + 0.035 * cos(j * 2)
                pz = zz + 0.031 * j
                for m in range(4):

                    def pt(k):
                        return (px + 0.061 * cos(k * pi / 2), py, pz + 0.061 * sin(k * pi / 2))

                    tri(
                        ['c40737', 'f63444', 'ff7367', 'd82240'][(i + j + m) % 4],
                        pt(m),
                        (px, py + 0.065, pz),
                        pt(m + 1),
                    )
                    tri('b7112f', pt(m + 1), (px, py - 0.05, pz), pt(m))


def balcony():
    box('cbb696', 0, -0.055, 0.46, 2.12, 0.154, 0.986)
    box('f5e5c4', 0, 0.02, 0.46, 2.20, 0.075, 1.017)
    for s in [-1, 1]:
        box('ba9c79', s * 0.712, -0.205, 0.287, 0.178, 0.259, 0.53)
        box('d9c5a5', s * 0.712, -0.351, 0.176, 0.152, 0.162, 0.325)
        for y in [0.21, 0.924]:
            box(iron, 1.018 * s, y, 0.48, 0.036, 0.035, 0.948)
        for k in range(6):
            box(iron, 1.018 * s, 0.51, 0.932 - 0.157 * k, 0.025, 0.902, 0.025)
    for y in [0.19, 0.76, 0.922]:
        box(iron, 0, y, 0.93, 2.075, 0.035, 0.034)
    for i in range(17):
        xx = (i - 8) * 0.127
        box('1b2926', xx, 0.49, 0.93, 0.018, 0.906, 0.021)
        if i % 2 == 0:
            box('735b37', xx, 0.436, 0.93, 0.049, 0.138, 0.049)
    planter(0.13, 0.825, 1.016)
    save('Balcone')


def build():
    archway()
    shade('aa3029', 'TendaRossa')
    shade('245e4a', 'TendaVerde')
    planter(0, 0.075, 0.233)
    save('Davanzale')
    balcony()
    for x in [-0.63, 0.63]:
        box(iron, x, 0.083, 0.254, 0.042, 0.183, 0.404)
    box('193e32', 0, 0.061, 0.295, 1.49, 0.195, 0.35)
    box('c2985c', 0, 0.144, 0.295, 1.515, 0.03, 0.359)
    for i in range(20):
        x = -0.753 + 0.079 * i
        ball(['426528', '31491b', '658d31'][i % 3], x, 0.242 + 0.052 * sin(i), 0.399, 0.16, 0.173, 0.125, 4)
        for k in range(3):
            r = rng.uniform(0.028, 0.062)
            ball(
                ['855caa', 'd4addb', 'b179be'][k],
                x,
                0.235 - 0.116 * k + 0.067 * sin(i * 8),
                0.485 + rng.random() * 0.09,
                r,
                r * 1.85,
                r,
                4,
            )
    save('Glicine')
    for n in ('Portale', 'TendaRossa', 'TendaVerde', 'Davanzale', 'Balcone', 'Glicine'):
        material(D / (n + '.glb'))


def strada():
    """W-section galvanised barrier and reflector post. Four metres between supports."""
    profile = [
        (0.424, 0.038, '666963'),
        (0.455, 0.016, 'c0bfba'),
        (0.501, 0.073, '969895'),
        (0.553, 0.082, '717774'),
        (0.595, 0.028, 'b3b6b5'),
        (0.617, 0.027, 'bebfba'),
        (0.658, 0.084, '828b8e'),
        (0.701, 0.085, '666e70'),
        (0.747, 0.029, 'b5bab7'),
        (0.779, 0.044, 'd0cfc7'),
    ]
    for (y, z, c), (y2, z2, c2) in zip(profile, profile[1:]):
        quad(c, (-2.082, y, z), (2.082, y, z), (2.082, y2, z2), (-2.082, y2, z2))
    box('797f7c', 0, 0.181, -0.059, 0.146, 1.203, 0.107)
    box('656c6a', 0, 0.614, 0.012, 0.2, 0.26, 0.061)
    for k in [-1, 1]:
        box('494d50', 0.052 * k, 0.606, 0.038, 0.033, 0.031, 0.013)
    box('3a3934', 0, 0.785, 0.0, 0.135, 0.173, 0.108)
    box('eeb780', 0.071, 0.804, 0.0, 0.018, 0.077, 0.081)
    box('bf3621', -0.071, 0.804, 0.0, 0.018, 0.077, 0.081)
    save('Barriera')
    material(D / 'Barriera.glb')
    for y, h, c in [(-0.268, 1.022, 'dedacf'), (0.754, 0.202, '24272a'), (0.956, 0.079, 'faf8ef')]:
        box(c, 0, y + 0.5 * h, 0, 0.137, h, 0.104)
    for k, c in zip([-1, 1], ['f27337', 'fdebcc']):
        box(c, k * 0.071, 0.86, 0, 0.012, 0.089, 0.057)
    save('Segnalimite')
    material(D / 'Segnalimite.glb')
