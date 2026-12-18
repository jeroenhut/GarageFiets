"""Domaso als losse GLB exporteren (python -m tools.export_lario vanuit de programmamap). Gebruikt numpy en opencv."""

import json, struct, math
from pathlib import Path
import numpy as np
import cv2
from app3d.glb import flat_normals

D = Path('domaso/world')
K = Path('web3d/packs/lario')
W = json.loads((D / 'world.json').read_text())
doc = dict(
    asset=dict(
        version='2.0',
        generator='Garagefiets Lario',
        copyright='OpenStreetMap contributors (ODbL), ESA WorldCover 2021 (CC BY 4.0), Mapzen terrain, Poly Haven (CC0). See credits.',
    ),
    scene=0,
    scenes=[dict(nodes=[], name='Domaso - Livo', extras=dict(origin=W['origin'], metres=W['length']))],
    nodes=[],
    meshes=[],
    materials=[],
    textures=[],
    images=[],
    bufferViews=[],
    accessors=[],
    buffers=[{}],
)
buf = bytearray()


def view(block, target=None):
    buf.extend(b'\0' * (-len(buf) % 4))
    v = dict(buffer=0, byteOffset=len(buf), byteLength=len(block))
    if target:
        v['target'] = target
    doc['bufferViews'].append(v)
    buf.extend(block)
    return len(doc['bufferViews']) - 1


def acc(a, kind, norm=False):
    a = np.ascontiguousarray(a)
    comp = {'float32': 5126, 'uint8': 5121, 'uint16': 5123, 'uint32': 5125}[str(a.dtype)]
    v = view(a.tobytes(), 34963 if kind == 'IDX' else 34962)
    b = dict(
        bufferView=v, componentType=comp, count=len(a), type='SCALAR' if kind == 'IDX' else 'VEC' + str(a.shape[1])
    )
    if kind == 'POSITION':
        b.update(min=a.min(0).tolist(), max=a.max(0).tolist())
    if norm:
        b['normalized'] = True
    doc['accessors'].append(b)
    return len(doc['accessors']) - 1


def node(name, mesh=None, par=None, **kw):
    ix = len(doc['nodes'])
    n = dict(name=name, **kw)
    if mesh is not None:
        n['mesh'] = mesh
    doc['nodes'].append(n)
    (doc['scenes'][0]['nodes'] if par is None else doc['nodes'][par].setdefault('children', [])).append(ix)
    return ix


mats = {}
shade = cv2.imread(str(D / 'Ombra.png'), cv2.IMREAD_GRAYSCALE)
assert shade is not None
mask = (K / 'models/Foglie.png').read_bytes()
doc['images'].append(dict(bufferView=view(mask), name='Foglie', mimeType='image/png'))
doc['textures'].append(dict(source=0))


def mat(name):
    if name in mats:
        return mats[name]
    pbr = dict(metallicFactor=0, roughnessFactor=0.87)
    m = dict(
        name=name,
        doubleSided=name not in ('terrain', 'roads', 'Asfalto', 'Segnaletica', 'Lago', 'Marciapiede', 'Pietra'),
        pbrMetallicRoughness=pbr,
    )
    tex = {
        'b_plaster': 'plaster',
        'b_wood': 'wood',
        'b_roof_tile': 'roof_tile',
        'b_brick': 'brick',
        'b_concrete': 'concrete',
        'b_stone': 'stone',
        'Asfalto': 'asphalt',
    }.get(name)
    if tex:
        for key in ['color', 'normal'] if tex == 'stone' else ['color', 'normal', 'rough']:
            path = (
                K / 'textures' / tex / (key + '.jpg')
                if tex != 'stone'
                else K.parent / 'streetsgl' / ('stone_wall_' + ('diffuse' if key == 'color' else 'normal') + '.jpg')
            )
            i = len(doc['images'])
            doc['images'].append(dict(bufferView=view(path.read_bytes()), name=tex + '_' + key, mimeType='image/jpeg'))
            doc['textures'].append(dict(source=i))
            if key == 'color':
                pbr['baseColorTexture'] = dict(index=i)
            elif key == 'rough':
                pbr['metallicRoughnessTexture'] = dict(index=i)
            else:
                m['normalTexture'] = dict(index=i, scale=0.48)
    if name in ['Platano', 'CipressoLario', 'Oleandro']:
        pbr.update(baseColorTexture=dict(index=0))
        m.update(alphaMode='MASK', alphaCutoff=0.385)
    if name == 'Barriera':
        pbr.update(metallicFactor=0.27, roughnessFactor=0.48)
    if name == 'Lago':
        pbr.update(roughnessFactor=0.21, metallicFactor=0.15)
    mats[name] = len(doc['materials'])
    doc['materials'].append(m)
    return mats[name]


def tangents(p, n, u, ix):
    # Area-weighted, orthogonal vectors with handedness. Some caps have collapsed UVs.
    tri = np.arange(len(p)).reshape(-1, 3) if ix is None else ix.reshape(-1, 3)
    a, b, c = tri.T
    dx, dy = p[b] - p[a], p[c] - p[a]
    du, dv = u[b] - u[a], u[c] - u[a]
    det = du[:, 0] * dv[:, 1] - dv[:, 0] * du[:, 1]
    fac = np.linalg.norm(np.cross(dx, dy), axis=1) / np.where(np.abs(det) < 1e-8, 1, det)
    s = (dx * dv[:, 1, None] - dy * du[:, 1, None]) * fac[:, None]
    t = (dy * du[:, 0, None] - dx * dv[:, 0, None]) * fac[:, None]
    U = np.zeros_like(n)
    V = np.zeros_like(n)
    for k in (a, b, c):
        np.add.at(U, k, s)
        np.add.at(V, k, t)
    U -= n * np.sum(n * U, axis=1)[:, None]
    short = np.linalg.norm(U, axis=1) < 0.00001
    U[short] = np.cross(n[short], np.eye(3)[np.argmin(np.abs(n[short]), axis=1)])
    U /= np.linalg.norm(U, axis=1)[:, None]
    sign = np.where(np.sum(np.cross(n, U) * V, axis=1) < 0, -1.0, 1.0)
    return np.column_stack((U, sign)).astype('float32')


def mesh(name, p, n, c, u=None, ix=None):
    p = np.asarray(p, dtype='float32')
    n = np.asarray(n, dtype='float32').copy()
    norm = np.linalg.norm(n, axis=1)
    n[norm < 1e-5] = [0, 1, 0]
    n /= np.linalg.norm(n, axis=1)[:, None]
    c = np.asarray(c, dtype='float32')[:, :3]
    if name == 'terrain' or name.startswith('far_'):
        c = c**2.05
    if name in ['terrain', 'roads', 'Asfalto', 'Marciapiede']:
        xz = ((p[:, ::2] + [4000, 2500]) * 1.024).round().astype(int)
        ao = shade[np.clip(xz[:, 1], 0, 3583), np.clip(xz[:, 0], 0, 4607)] / 255.0
        if name == 'terrain':
            c = c * [0.81, 0.69, 0.87]
        if name == 'Asfalto':
            c = np.tile([0.735, 0.778, 0.82], (len(p), 1))
        c *= 0.14 + 0.86 * ao[:, None]
    if name == 'b_shutter':
        c = c * np.array([0.114, 0.382, 0.313])
    if name == 'b_trim':
        c = c * np.array([0.914, 0.816, 0.693])
    if name == 'b_roof_tile':
        c = np.ones_like(c)
    if name == 'b_glass':
        c = np.tile([0.045, 0.11, 0.15], (len(p), 1))

    if name == 'b_plaster':
        c = c * np.array([1.2, 1.08, 1.0])
    c = np.column_stack([np.clip(c * 255 + 0.5, 0, 255).astype('uint8'), np.full(len(c), 255, 'uint8')])
    if u is not None:
        u = np.asarray(u, 'float32') / (2.8 if name.startswith('b_') else 1.0)
    # Keep glTF core accessors and centimetre-independent positions. Round redundant
    # attributes on architectural solids for smaller, predictable archives.
    if name.startswith('b_'):
        if name in ('b_shutter', 'b_glass', 'b_trim', 'b_metal', 'b_door'):
            u = None
        if u is not None:
            u = u.round(3)
        n = n.round(5)
        n /= np.linalg.norm(n, axis=1)[:, None]
    if ix is None:
        allv = np.ascontiguousarray(np.column_stack([p, n, c] + ([u] if u is not None else [])), np.float32)
        keys = allv.view('V' + str(allv.shape[1] * 4)).ravel()
        _, keep, ix = np.unique(keys, return_index=True, return_inverse=True)
        p, n, c = p[keep], n[keep], c[keep]
        if u is not None:
            u = u[keep]
    attrs = {
        k: acc(v, k, k == 'COLOR_0')
        for k, v in [('POSITION', p), ('NORMAL', n), ('COLOR_0', c), ('TEXCOORD_0', u)]
        if v is not None
    }
    prim = dict(attributes=attrs, material=mat(name))
    if 'normalTexture' in doc['materials'][prim['material']]:
        attrs['TANGENT'] = acc(tangents(p, n, u, ix), 'TANGENT')
    if ix is not None:
        prim['indices'] = acc(np.asarray(ix, 'uint16' if len(p) <= 65535 else 'uint32').ravel(), 'IDX')
    doc['meshes'].append(dict(name=name, primitives=[prim]))
    return len(doc['meshes']) - 1


def load(path, parent=None):
    data = path.read_bytes()
    l = struct.unpack_from('<I', data, 12)[0]
    g = json.loads(data[20 : 20 + l])

    def get(i):
        if i is None:
            return
        a = g['accessors'][i]
        v = g['bufferViews'][a['bufferView']]
        ar = np.frombuffer(
            data,
            dtype={5126: '<f4', 5121: 'u1', 5123: '<u2', 5125: '<u4'}[a['componentType']],
            count=a['count'] * dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)[a['type']],
            offset=28 + l + v.get('byteOffset', 0),
        ).reshape(a['count'], -1)
        return ar.astype('float32') / 255 if a.get('normalized') else ar

    for m in g['meshes']:
        prim = m['primitives'][0]
        a = prim['attributes']
        name = m['name']
        mid = mesh(
            name, *[get(a.get(k)) for k in ['POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0']], get(prim.get('indices'))
        )
        if parent is not None:
            node(name, mid, parent)
    return mid


def tree(pine):
    tri = []
    cols = []

    def ring(y1, y2, r1, r2, col, x=0, z=0):
        for i in range(7):

            def q(j, r, y):
                return [x + r * math.cos(j * 2 * math.pi / 7), y, z + r * math.sin(j * 2 * math.pi / 7)]

            a, b, c, d = q(i, r1, y1), q(i + 1, r1, y1), q(i + 1, r2, y2), q(i, r2, y2)
            if r1:
                tri.extend([a, c, b])
                cols.extend([col] * 3)
            if r2:
                tri.extend([a, d, c])
                cols.extend([col] * 3)

    ring(-0.35, 5, 0.25, 0.13, [0.12, 0.066, 0.028])
    if pine:
        for i in range(3):
            ring(2 + i * 2.1, 7 + i * 2.1, 2.38 - i * 0.46, 0, [0.025, 0.115 + i * 0.015, 0.051])
    else:
        for x, z, y, r in [(0, 0, 6.65, 2.22), (0.94, -0.77, 5.25, 1.8), (-1, 0.58, 5.43, 1.94)]:
            ring(y - r, y - 0.34, 0, r, [0.052, 0.128, 0.03], x, z)
            ring(y - 0.34, y + 0.88 * r, r, 0.28 * r, [0.108, 0.244, 0.045], x, z)
            ring(y + 0.88 * r, y + r, 0.28 * r, 0, [0.15, 0.29, 0.052], x, z)
    p = np.array(tri)
    return mesh('Pino' if pine else 'Latifoglia', p, flat_normals(p), cols)


def wall_geometry():
    p = np.array(
        [
            [-0.5, 0, -0.5],
            [-0.5, 0, 0.5],
            [0.5, 0, 0.5],
            [0.5, 0, -0.5],
            [-0.5, 1, -0.5],
            [-0.5, 1, 0.5],
            [0.5, 1, 0.5],
            [0.5, 1, -0.5],
        ]
    )
    t = p[[0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7, 4, 5, 6, 4, 6, 7, 0, 3, 2, 0, 2, 1]]
    return t


def put(parent, name, mid, a, scale=None):
    x, y, z, theta, size = a
    node(
        name,
        mid,
        parent,
        translation=[x, y, z],
        rotation=[0, math.sin(theta / 2), 0, math.cos(theta / 2)],
        scale=scale or [size] * 3,
    )


def sidewalks(root):
    r = W['route']
    a = np.column_stack([r['x'], r['y'], r['z']])
    d = np.gradient(a[:, ::2], axis=0)
    n = np.column_stack([-d[:, 1], np.zeros(len(d)), d[:, 0]])
    n /= np.maximum(1e-8, np.linalg.norm(n, axis=1)[:, None])
    verts = []
    colors = []
    for i in range(len(a) - 1):
        if W['lario']['omit'][i] or not W['road']['urban'][i // 10]:
            continue
        for side in (-1, 1):
            if any(si == side and abs(i * 2 + 1 - at) < diam / 2 + 3.5 for at, si, diam in W['road']['junctions']):
                continue

            def edge(j, lat, h):
                return a[j] + n[j] * (W['road']['width'][j // 10] * 0.5 + lat) * side + [0, h, 0]

            for pair, tint in [
                (((0, 0.009), (0, 0.16)), [0.19, 0.175, 0.157]),
                (((0, 0.16), (1.8, 0.16)), [0.318, 0.299, 0.273]),
                (((1.8, 0.16), (1.8, -0.4)), [0.181, 0.17, 0.147]),
            ]:
                b, c = pair
                v0, v1, v2, v3 = edge(i, *b), edge(i, *c), edge(i + 1, *c), edge(i + 1, *b)
                verts.extend([v0, v1, v2, v0, v2, v3] if side == 1 else [v0, v2, v1, v0, v3, v2])
                colors.extend([tint] * 6)
    pts = np.array(verts)
    node('Marciapiede', mesh('Marciapiede', pts, flat_normals(pts), colors), root)


models = {p.stem: load(p) for p in sorted((K / 'models').glob('*.glb')) if p.stem != 'Cipresso'}
oak, pine = tree(False), tree(True)
root = node('Lago di Como')
load(D / 'far.glb', root)
load(D / 'Strada.glb', root)
sidewalks(root)
r = W['route']
grades = np.diff(r['y']) / np.diff(np.minimum(W['length'], np.arange(len(r['y'])) * r['step']))
if not np.isfinite(grades).all() or np.abs(grades).max() >= 0.22:
    raise ValueError('Controleer de rijlijn van Domaso')
Path('domaso/rijlijn.json').write_text(
    json.dumps(
        [
            [round(min(W['length'], r['step'] * i), 3), x, y, z]
            for i, (x, y, z) in enumerate(zip(r['x'], r['y'], r['z']))
        ],
        separators=(',', ':'),
    )
)
for name, rows in W['lario']['global'].items():
    for a in rows:
        put(root, name, models[name], a)
for tile in W['tiles']:
    i = tile['id']
    root = node('Tile ' + i)
    if tile['glb']:
        load(D / 'tiles' / (i + '.glb'), root)
    inst = json.loads((D / 'tiles' / (i + '.json')).read_text())
    for name, rows in inst['lario'].items():
        for a in rows:
            put(root, name, models[name], a)
    for name, mid in [('tree', oak), ('conifer', pine)]:
        for x, y, z, s, t in inst.get(name, []):
            put(root, name, mid, [x, y, z, t, s])
    for x, y, z, t in inst.get('delineator', []):
        put(root, 'Segnalimite', models['Segnalimite'], [x, y, z, t, 1])
    for x, y, z, L, t, angle in inst.get('guardrail', []):
        sn, cs = math.sin(t / 2), math.cos(t / 2)
        sb, cb = math.sin(angle / 2), math.cos(angle / 2)
        node(
            'Barriera',
            models['Barriera'],
            root,
            translation=[x, y, z],
            rotation=[sn * sb, sn * cb, cs * sb, cs * cb],
            scale=[L / 4.15, 1, 1],
        )
    walls = []
    for a in inst.get('wall', []):
        x, y, z, l, t = a[:5]
        c, s = math.cos(t), math.sin(t)
        v = wall_geometry() * [l, 1.1 * (a[5] if len(a) > 5 else 1), 0.45]
        walls.append(v @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]) + [x, y, z])
    if walls:
        v = np.vstack(walls)
        node('Muro', mesh('Pietra', v, flat_normals(v), [[0.32, 0.30, 0.26]] * len(v)), root)
    print(i, len(buf) // 1048576, flush=True)
# Keep the tile tree, pack repeated transforms into GPU instance attributes.
ext = 'EXT_mesh_gpu_instancing'
nodes = doc['nodes']
removed = set()
for parent in doc['scenes'][0]['nodes']:
    groups = {}
    for child in nodes[parent].get('children', []):
        item = nodes[child]
        if 'translation' in item:
            groups.setdefault(item['mesh'], []).append(child)
    for group in groups.values():
        if len(group) < 2:
            continue
        fields = {}
        for k in ('translation', 'rotation', 'scale'):
            arr = np.array([nodes[j][k] for j in group], dtype='float32')
            fields[k.upper()] = acc(arr, k.upper())
        first = nodes[group[0]]
        for k in ('translation', 'rotation', 'scale'):
            del first[k]
        first['extensions'] = {ext: dict(attributes=fields)}
        removed.update(group[1:])
indices = {old: i for i, old in enumerate(j for j in range(len(nodes)) if j not in removed)}
doc['nodes'] = [nodes[j] for j in indices]
for n in doc['nodes']:
    if 'children' in n:
        n['children'] = [indices[i] for i in n['children'] if i in indices]
doc['scenes'][0]['nodes'] = [indices[i] for i in doc['scenes'][0]['nodes']]
doc['extensionsUsed'] = [ext]
doc['extensionsRequired'] = [ext]
buf.extend(b'\0' * (-len(buf) % 4))
doc['buffers'][0]['byteLength'] = len(buf)
data = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
data += b' ' * (-len(data) % 4)
out = Path('Domaso-Livo.glb')
with out.open('wb') as f:
    f.write(struct.pack('<IIIII', 0x46546C67, 2, len(buf) + len(data) + 28, len(data), 0x4E4F534A))
    f.write(data)
    f.write(struct.pack('<II', len(buf), 0x004E4942))
    f.write(buf)
print(len(doc['nodes']), len(doc['meshes']), out.stat().st_size)
