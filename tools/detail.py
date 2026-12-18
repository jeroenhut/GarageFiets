"""Generate small stand-ins at the exact pivot of the Lario originals."""

import numpy as np
from web3d.packs.lario.vorm import box, cone, ball, V, C, wood, iron, stone, red, cream
from app3d.glb import flat_normals, write_glb, optimize_meshes
from app3d.catalogus import PACK

D = PACK.parent / 'lario/lod'
D.mkdir(exist_ok=True)


def save(k):
    p = np.asarray(V)
    meshes = [dict(name=k, pos=p, col=np.array(C), uv=p[:, [0, 1]], nrm=flat_normals(p))]
    print(k, len(V) // 3)
    write_glb(D / (k + '.glb'), optimize_meshes(meshes))
    V.clear()
    C.clear()


box(stone, 0, -0.075, 0.31, 1.31, 0.13, 0.52)
box('b64e27', 0, 0.085, 0.31, 1.12, 0.19, 0.35)
box('415e24', 0, 0.245, 0.31, 1.16, 0.19, 0.43)
for x in (-0.43, -0.14, 0.14, 0.43):
    box('e02837', x, 0.387, 0.36, 0.19, 0.157, 0.26)
save('Davanzale')
box(wood, 0, 0.33, 0.31, 1.82, 0.1, 0.11)
for x in (-0.58, 0, 0.58):
    ball('476529', x, 0.305, 0.33, 0.34, 0.165, 0.25, 5)
for i, x in enumerate(np.linspace(-0.78, 0.78, 9)):
    cone(('a378c6', 'd39ed9', '8c61af')[i % 3], x, -0.15 + 0.09 * (i % 3), 0.43, 0.018, 0.11, 0.41, 5)
save('Glicine')
for x in (-1.88, 0, 1.88):
    box(wood, x, 0.8, 0, 0.1, 2.24, 0.1)
for y in (0.86, 1.43):
    box(iron, 0, y, 0, 4, 0.034, 0.034)
for i, x in enumerate(np.linspace(-1.6, 1.6, 5)):
    ball(('7a912f', '546622')[i % 2], x, 1.34 + 0.1 * (i % 2), 0, 0.46, 0.54, 0.35, 5)
save('Vigna')
box(stone, 0, 0.195, 0, 2, 0.39, 0.61)
box('38511f', 0, 0.453, 0, 1.84, 0.22, 0.52)
for i, x in enumerate(np.linspace(-0.78, 0.78, 5)):
    ball((red, cream, 'd92a51')[i % 3], x, 0.557, 0, 0.21, 0.128, 0.21, 4)
save('Fioriera')
cone('a54424', 0, 0, 0, 0.24, 0.393, 0.61, 7)
ball('3c641a', 0, 0.755, 0, 0.52, 0.31, 0.47, 6)
for x in (-0.32, 0, 0.32):
    ball('e73331', x, 0.96, 0.08, 0.168, 0.188, 0.18, 4)
save('Gerani')
