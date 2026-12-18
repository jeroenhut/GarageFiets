"""Dezelfde geometriefuncties als de wereldbouwer, hier met zelfstandige GLB-materialen."""

import json, struct, cv2
from pathlib import Path
import numpy as np
from app3d.catalogus import edition
from app3d import buildings as b, europa as e
from app3d.glb import write_glb, flat_normals
from web3d.packs.lario.geometry import read

P = Path(__file__).parent
D = P / 'huizen'
D.mkdir(exist_ok=True)
tex = json.loads((P / 'textures/assets.json').read_text())


def bake(path):
    g, z = read(path)
    g.update(images=[], textures=[])
    for mat in g['materials']:
        mat['doubleSided'] = True
        name = mat['name']
        if name not in tex:
            continue
        color = P / 'textures' / tex[name]['files']['color']
        pic = cv2.imencode(
            '.jpg',
            cv2.resize(cv2.imread(str(color)), (224, 224), interpolation=cv2.INTER_AREA),
            [cv2.IMWRITE_JPEG_QUALITY, 90],
        )[1].tobytes()
        i = len(g['images'])
        g['images'].append(dict(mimeType='image/jpeg', bufferView=len(g['bufferViews']), name=name))
        g['textures'].append(dict(source=i))
        g['bufferViews'].append(dict(buffer=0, byteOffset=len(z), byteLength=len(pic)))
        mat['pbrMetallicRoughness']['baseColorTexture'] = dict(index=i)
        z += pic
        z += b'\0' * (-len(z) % 4)
    g['buffers'][0]['byteLength'] = len(z)
    data = json.dumps(g, separators=(',', ':')).encode()
    data += b' ' * (-len(data) % 4)
    path.write_bytes(
        struct.pack('<IIIII', 0x46546C67, 2, len(z) + len(data) + 28, len(data), 0x4E4F534A)
        + data
        + struct.pack('<II', len(z), 0x004E4942)
        + z
    )


def make(zone, i, variant='basis'):
    rng = np.random.default_rng(e.key('voorbeeld', zone, i) if variant == 'basis' else e.key(zone, i, variant))
    st = e.style(zone, i, {}, rng, flavour=(i + list(e.STYLES).index(zone)) % 4)
    edition(st, variant, {})
    w, l, layers, *_ = e.SHAPES[i]
    w *= rng.uniform(0.97, 1.05)
    l *= rng.uniform(0.94, 1.08)
    if variant == 'galerij':
        w *= 1.17
        l *= 0.91
    if variant == 'atelier':
        w *= 0.87
        l *= 1.22
    top = (3.05 * layers + 0.30) if i != 10 else 4.3
    box = np.array([[-w, l], [-w, -l], [w, -l], [w, l]]) / 2
    o = b.Out()
    for j in range(4):
        a, c = box[(j + 1) % 4], box[j]
        t = (c - a) / np.linalg.norm(c - a)
        n = np.array([-t[1], t[0]])
        b.facade(o, a, c, 0, top, n, st, rng, detailed=True, street=j == 3, door=j == 3)
    if i in (9, 11):
        u, v = np.eye(3)[[0, 2]]
        o.box('eu_zink', np.array([0, top, 0]), u, v, w + 0.32, 0.42, l + 0.32, np.array([0.59, 0.61, 0.62]), True)
        o.box('eu_crepi', np.array([w * 0.22, top + 0.73, 0]), u, v, 1.6, 1.2, 2.1, np.array([0.63, 0.65, 0.62]), True)
    else:
        if w < l:
            box = np.roll(box, -1, axis=0)
        rt = np.clip(np.power(st['roofcol'] * 1.15, 2.2) * 1.28, 0.03, 0.9)
        b.gable_roof(o, box, top, st['pitch'], st['roof'], rt, st['wall'], st['tint'], rng, st['hip'])
        b.roof_detail(o, box, top, st)
    meshes = []
    for name, (pp, uv, c) in o.d.items():
        if not pp:
            continue
        p = np.array(pp)
        u = np.array(uv) / tex.get(name, {}).get('scale', 1)
        u[:, 1] *= -1
        q = p.reshape(-1, 3, 3)
        mask = np.repeat(np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) > 1.0e-6, 3)
        p = p[mask]
        normals = flat_normals(p)
        cols = np.array(c)[mask]
        uvs = u[mask]
        _, ix, inv = np.unique(
            np.column_stack([p, normals, cols, uvs]).astype('f4'), axis=0, return_index=True, return_inverse=True
        )
        meshes.append(dict(name=name, pos=p[ix], nrm=normals[ix], col=cols[ix], uv=uvs[ix], idx=inv.reshape(-1)))
    name = st['model']
    path = D / (name + '.glb')
    write_glb(path, meshes)
    bake(path)
    return dict(
        name=name,
        variant=variant,
        zone=zone,
        region=e.STYLES[zone][0],
        type=e.TYPES[i],
        wall=st['wall'],
        roof=st['roof'] if i not in (9, 11) else 'eu_zink',
        accent=st['accent'],
        triangles=sum(len(m['idx']) // 3 for m in meshes),
        m=np.ptp(np.concatenate([m['pos'] for m in meshes]), axis=0).round(2).tolist(),
    )


if __name__ == '__main__':
    items = [make(z, i, v) for z in e.STYLES for v in ('basis', 'galerij', 'atelier') for i in range(len(e.TYPES))]
    (D / 'index.json').write_text(json.dumps(items, ensure_ascii=False, indent=1), 'utf-8')
    print(len(items), 'GLB')
