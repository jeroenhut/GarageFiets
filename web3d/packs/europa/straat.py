"""Herbouw het losse straatmeubilair met python -m web3d.packs.europa.straat."""

from web3d.packs.lario.vorm import box, ball, cone, V, C, iron, stone, brass, cream, white, red, navy, wood
from web3d.packs.lario.geometry import material
from app3d.glb import write_glb, flat_normals
import numpy as np
from pathlib import Path
import json

P = Path(__file__).parent
D = P / 'models'


def build(k):
    if k == 'brievenbus':
        box(iron, 0, 0.49, 0, 0.095, 0.98, 0.12)
        box(red, 0, 1.10, 0, 0.50, 0.53, 0.33)
        box('d8441c', 0, 1.4, 0, 0.55, 0.09, 0.39)
        box(iron, 0, 1.27, 0.17, 0.40, 0.062, 0.025)
        box(cream, 0, 1.06, 0.17, 0.24, 0.14, 0.012)
        for y in (1.11, 1.08, 1.03):
            box(navy, 0, y, 0.18, 0.18, 0.012, 0.01)
    elif k == 'halte':
        cone(iron, 0, 0, 0, 0.045, 0.045, 2.77)
        box(navy, 0, 2.53, 0, 0.52, 0.56, 0.11)
        box(cream, 0, 2.54, 0.06, 0.43, 0.32, 0.034)
        box(iron, 0, 2.58, 0.08, 0.36, 0.15, 0.02)
        for x in (-0.123, 0.123):
            box(iron, x, 2.37, 0.06, 0.055, 0.09, 0.04)
        box(brass, 0, 1.4, 0, 0.34, 0.54, 0.15)
        box(white, 0, 1.4, 0.08, 0.30, 0.47, 0.02)
        for y in np.arange(1.25, 1.6, 0.044):
            box(navy, 0, y, 0.095, 0.24, 0.012, 0.01)
    elif k in ('straatbank', 'beekbank', 'picknick'):
        support = iron if k == 'straatbank' else '755035'
        for s in (-0.75, 0.75):
            for z in (-0.19, 0.19):
                box(support, s, 0.21, z, 0.115, 0.47, 0.12)
            box(support, s, 0.4, 0, 0.13, 0.083, 0.63 if k != 'picknick' else 1.65)
            if k == 'picknick':
                box(support, s, 0.54, 0, 0.12, 0.43, 0.31)
            else:
                box(support, s, 0.65, -0.26, 0.084, 0.54, 0.083)
        for z in (-0.7, 0.7) if k == 'picknick' else (0,):
            for j in range(4):
                box(('ab6432', 'c78649')[j % 2], 0, 0.47, z - 0.2 + j * 0.125, 1.97, 0.067, 0.117)
        if k == 'picknick':
            for j in range(6):
                box(wood, 0, 0.783, -0.33 + j * 0.13, 2.12, 0.08, 0.12)
        else:
            for j in range(3):
                box(('ab6432', 'c78649')[j % 2], 0, 0.62 + j * 0.13, -0.205, 1.97, 0.119, 0.052)
    elif k in ('fietsenrek', 'fietsnietje'):
        for z in [-0.6, 0, 0.6] if k == 'fietsenrek' else [0]:
            for x in (-0.43, 0.43):
                cone('77828a', x, 0, z, 0.033, 0.033, 0.82, 8)
            box('98a6a8', 0, 0.82, z, 0.92, 0.061, 0.061)
            box(iron, 0, 0.44, z, 0.87, 0.036, 0.04)
    elif k == 'tuinhek':
        for y in (0.22, 0.7):
            box('955834', 0, y, 0, 2.8, 0.12, 0.062)
        for x in np.linspace(-1.32, 1.32, 16):
            box('ca925c', x, 0.45, 0.06, 0.125, 0.92, 0.065)
            cone('d59e73', x, 0.91, 0.06, 0.085, 0, 0.11, 4)
    elif k in ('bloembak', 'pot', 'haag', 'pergola'):
        rng = np.random.default_rng(433)
        if k == 'pot':
            cone('ad5634', 0, 0, 0, 0.17, 0.29, 0.45)
            cone('dd7956', 0, 0.39, 0, 0.306, 0.306, 0.085)
        if k == 'bloembak':
            box(stone, 0, 0.25, 0, 1.27, 0.5, 0.5)
            box('5d4231', 0, 0.5, 0, 1.2, 0.032, 0.42)
        if k == 'pergola':
            for x in (-1.1, 1.1):
                for z in (-0.49, 0.49):
                    box(wood, x, 1.12, z, 0.13, 2.24, 0.13)
            for z in (-0.49, 0.49):
                box(wood, 0, 2.22, z, 2.72, 0.16, 0.12)
            for x in np.linspace(-1.2, 1.2, 7):
                box('a67e48', x, 2.32, 0, 0.095, 0.1, 1.53)
        if k == 'haag':
            box('385023', 0, 0.51, 0, 2.6, 0.96, 0.53)
        extent, level, r = {
            'pot': (0.16, 0.54, 0.13),
            'bloembak': (0.53, 0.56, 0.175),
            'haag': (1.19, 0.92, 0.31),
            'pergola': (1.23, 2.32, 0.32),
        }[k]
        for j, x in enumerate(np.linspace(-extent, extent, 11)):
            y = level + rng.uniform(-0.08, 0.08)
            z = rng.uniform(-0.8, 0.8) * r
            ball(('708531', '3c651c', '557538')[j % 3], x, y, z, r, 0.79 * r, r, 5)
            if k != 'haag':
                ball(('e95b56', 'fff2e1', 'cb274e')[j % 3], x, y + 0.64 * r, z + r * 0.56, 0.075, 0.068, 0.071, 4)
    else:
        return False
    return True


def main():
    index = D / 'index.json'
    items = json.loads(index.read_bytes())
    for a in json.loads((P / 'catalog.json').read_bytes())['assets']:
        k = a['id']
        if not build(k):
            continue
        p = np.array(V)
        c = np.array(C)
        V.clear()
        C.clear()
        path = D / (k + '.glb')
        write_glb(path, [dict(name=k, pos=p, col=c, nrm=flat_normals(p), uv=p[:, [0, 1]], idx=np.arange(len(p)))])
        material(path)
        items[k] = dict(
            m=np.ptp(p, axis=0).round(2).tolist(), triangles=len(p) // 3, label=a['label'], doubleSided=a['doubleSided']
        )
    index.write_text(json.dumps(items, ensure_ascii=False, indent=1), 'utf-8')


if __name__ == '__main__':
    main()
