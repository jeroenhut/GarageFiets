"""Herhaalbare materiaalsets, met kleur, OpenGL-normalen en lineaire ruwheid."""

from pathlib import Path
import cv2, json, numpy as np

D = Path(__file__).parent / 'textures'
D.mkdir(exist_ok=True)
R = np.random.default_rng(5768)
N = 768
Y, X = np.mgrid[0:N, 0:N].astype('f') / N


def noise(n, m=None):
    a = R.normal(size=(m or n, n)).astype('f')
    return cv2.remap(a, X * n, Y * (m or n), cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)


def sat(x):
    return np.clip(x, 0, 1)


info = {}


def surface(kind, k, scale, b, cols, rows):
    base = np.array(tuple(bytes.fromhex(b)))
    grain = R.standard_normal(X.shape) * 0.65 + noise(280) * 0.6
    wash = noise(5) * 0.4 + noise(16) * 0.3 + noise(42) * 0.18
    pit = noise(180) * 0.52 + noise(75) * 0.4 + grain * 0.32
    mic = grain * 0.055 + wash * 0.055 + pit * 0.035
    h = mic * 0.004
    al = (1 + mic)[..., None] * base
    rr = (0.49 if kind == 'zinc' else 0.84) - grain * 0.045 - wash * 0.035
    if kind in ('brick', 'block', 'roof', 'slate', 'flag'):
        block = kind in ('block', 'flag')
        irregular = noise(22) * 0.003 + noise(66) * 0.0014 + noise(192) * 0.0007 if block else pit * 0.00053
        y = (Y + irregular) * rows
        j = np.floor(y).astype(int) % rows
        x = (X + irregular + noise(280) * 0.0004) * cols + 0.5 * (j % 2)
        if block:
            x += noise(3, rows) * 0.035 + R.random(rows)[j]
        i = np.floor(x).astype(int) % cols
        tone = R.normal(0, 0.098, (rows, cols))[j, i]
        hue = R.normal(0, 4, (rows, cols))[j, i]
        sx, sy = x % 1, y % 1
        dx = np.minimum(sx, 1 - sx) / cols * scale
        dy = np.minimum(sy, 1 - sy) / rows * scale
        if kind in ('brick', 'block', 'flag'):
            d = np.minimum(dx, dy) - (0.003 if not block else 0.006) + pit * 0.001
            bevel = sat(d / (0.008 if not block else 0.016))
            al = al * (1 + tone[..., None]) + hue[..., None] * np.array([1, 0.25, -0.6])
            mortar = (
                np.array([184, 175, 158] if kind == 'brick' else [128, 123, 111])
                * (0.98 + grain * 0.065 + pit * 0.05)[..., None]
            )
            al = mortar * (1 - bevel[..., None]) + al * bevel[..., None]
            h += bevel * (0.008 + tone * 0.014) + pit * (0.0013 if block else 0.00065)
            rr += 0.08 * (1 - bevel)
        else:
            edge = sat(dx / 0.01) * sat(dy / 0.012)
            wave = np.sin(sx * np.pi * 2) * 0.5 + 0.5 if kind == 'roof' else noise(25) * 0.025
            prof = 0.64 + 0.18 * wave + 0.15 * sat(sy * 4) + 0.065 * edge
            h += edge * 0.006 + sy * 0.018 + wave * 0.026
            al *= ((prof + tone * 0.46) * (0.8 + 0.2 * edge))[..., None]
    elif kind in ('timber', 'boards', 'zinc'):
        p = (Y if kind == 'boards' else X) * cols
        z = noise(400, 10)
        if kind == 'boards':
            z = z.T
        w = z * 0.045 + np.cos((p + z * 0.004 + noise(16) * 0.025) * 95) * 0.038
        gap = sat((np.minimum(p % 1, 1 - p % 1) - 0.009) / 0.05)
        if kind == 'zinc':
            w = grain * 0.02
        pat = R.normal(0.0, 0.065, cols)[np.floor(p).astype(int) % cols]
        al *= (0.55 + (w + pat + 0.45) * gap)[..., None]
        h += w * 0.009 + gap * (0.007 if kind != 'zinc' else -0.014)
    elif kind == 'field':
        furrow = np.cos((X + noise(8) * 0.005) * cols * 2 * np.pi)
        streak = noise(260, 30) + noise(64, 14)
        h += furrow * 0.015 + pit * 0.003
        al *= (1 + furrow * 0.093 + pit * 0.094 + streak * 0.046)[..., None]
    else:
        h += pit * 0.00088 + np.minimum(0, noise(92) - 0.7) * 0.001
        al *= 1 + noise(100, 9)[..., None] * 0.027
    tag = 'eu_' + k
    gy, gx = [(np.roll(h, -1, a) - np.roll(h, 1, a)) * N / (scale * 2) for a in (0, 1)]
    n = np.dstack((-gx, gy, np.ones_like(h)))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 0.001)
    info[tag] = {'scale': scale, 'files': {}}
    for suf, a in [('color', al[..., ::-1] / 255), ('normal', n[..., ::-1] * 0.5 + 0.5), ('rough', rr)]:
        path = tag + '_' + suf + '.jpg'
        cv2.imwrite(
            str(D / path),
            (255 * sat(a) + 0.5).astype('uint8'),
            [cv2.IMWRITE_JPEG_QUALITY, 91 if suf == 'color' else 88],
        )
        info[tag]['files'][suf] = path


for t in [
    ('brick', 'klinker', 2.4, 'af6043', 10, 30),
    ('brick', 'turf', 2.4, '824234', 11, 30),
    ('brick', 'geel', 2.4, 'd4ac78', 11, 32),
    ('brick', 'handvorm', 2.4, 'b3785b', 9, 26),
    ('block', 'kalk', 3.6, 'd3c4a7', 7, 12),
    ('block', 'graniet', 3.6, '978e80', 6, 11),
    ('block', 'zandsteen', 3.6, 'ccab84', 6, 10),
    ('block', 'breuksteen', 3.6, '887465', 9, 16),
    ('stucco', 'kalkwit', 3.0, 'f0ede4', 0, 0),
    ('stucco', 'pleister', 3.0, 'e9d8bd', 0, 0),
    ('stucco', 'crepi', 2.0, 'd9d3ca', 0, 0),
    ('timber', 'rabat', 2.4, 'e4dfd5', 16, 0),
    ('boards', 'lariks', 2.4, 'a2734f', 14, 0),
    ('boards', 'delen', 2.4, 'e4e0db', 13, 0),
    ('timber', 'eiken', 2.4, '70503b', 12, 0),
    ('zinc', 'zink', 3.2, 'a5afb0', 8, 0),
    ('roof', 'hollepan', 3.0, 'efe1d9', 14, 10),
    ('roof', 'romana', 3.0, 'edddd4', 10, 8),
    ('slate', 'lei', 3.0, 'd5dae2', 14, 16),
    ('slate', 'shingle', 3.0, 'c6bab3', 18, 12),
    ('flag', 'kassei', 2.5, '958e84', 17, 21),
    ('field', 'akker', 5.0, 'b59665', 9, 0),
    ('field', 'grasland', 5.0, '86a355', 4, 0),
    ('field', 'stro', 5.0, 'ceaa5d', 16, 0),
]:
    surface(*t)
(D / 'assets.json').write_text(json.dumps(info, indent=2))
