"""Small binary glTF helpers for rebuilding Lario assets, no editor required."""

import json, struct
from pathlib import Path
import numpy as np


def read(path):
    data = Path(path).read_bytes()
    l = struct.unpack_from('<I', data, 12)[0]
    return json.loads(data[20 : 20 + l]), data[28 + l :]


def arrays(path):
    g, b = read(path)

    def get(i):
        if i is None:
            return
        a = g['accessors'][i]
        v = g['bufferViews'][a['bufferView']]
        n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        ar = np.frombuffer(
            b,
            dtype={5126: '<f4', 5121: 'u1', 5123: '<u2', 5125: '<u4'}[a['componentType']],
            count=a['count'] * n,
            offset=v.get('byteOffset', 0),
        ).reshape(-1, n)
        return ar.astype('float32') / 255 if a.get('normalized') else ar

    for m in g['meshes']:
        p = m['primitives'][0]
        a = p['attributes']
        yield (
            m['name'],
            *(get(a.get(k)) for k in ['POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0']),
            get(p.get('indices')),
        )


def material(path, png=None):
    g, b = read(path)
    m = g['materials'][0]
    m['doubleSided'] = True
    if png:
        g['images'] = [dict(mimeType='image/png', bufferView=len(g['bufferViews']), name='Foglie')]
        g['textures'] = [dict(source=0)]
        g['bufferViews'].append(dict(buffer=0, byteOffset=len(b), byteLength=len(png)))
        b += png
        g['buffers'][0]['byteLength'] = len(b)
        m['pbrMetallicRoughness']['baseColorTexture'] = dict(index=0)
        m.update(alphaMode='MASK', alphaCutoff=0.385)
    data = json.dumps(g, separators=(',', ':')).encode()
    data += b' ' * (-len(data) % 4)
    b += b'\0' * (-len(b) % 4)
    path.write_bytes(
        struct.pack('<IIIII', 0x46546C67, 2, len(b) + len(data) + 28, len(data), 0x4E4F534A)
        + data
        + struct.pack('<II', len(b), 0x004E4942)
        + b
    )
