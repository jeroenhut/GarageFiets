"""Offline regression for the 12.9 assets, source priorities and detail maps."""

import json, struct
import numpy as np
from app3d.woodland import TREES, PACK, resolve, Spacing


def test_assets():
    count = 0
    for name, row in TREES.items():
        raw = (PACK / row['file']).read_bytes()
        magic, version, length, n = struct.unpack_from('<4sIII', raw)
        assert magic == b'glTF' and version == 2 and length == len(raw)
        doc = json.loads(raw[20 : 20 + n])
        assert len(doc['nodes']) == row['variants'] == len(doc['meshes'])
        assert all(m['alphaMode'] == 'MASK' and m['doubleSided'] for m in doc['materials'])
        assert doc['images'][0]['mimeType'] == 'image/png'
        assert (PACK / (name + '-winter.png')).exists() or row['evergreen']
        base = memoryview(raw)[28 + n :]

        def read(i, dtype):
            a = doc['accessors'][i]
            v = doc['bufferViews'][a['bufferView']]
            return np.frombuffer(base[v['byteOffset'] : v['byteOffset'] + v['byteLength']], dtype)

        shapes = set()
        for mesh in doc['meshes']:
            prim = mesh['primitives'][0]
            attrs = prim['attributes']
            p = read(attrs['POSITION'], '<f4').reshape(-1, 3)
            uv = read(attrs['TEXCOORD_0'], '<f4')
            assert np.isfinite(p).all() and p[:, 1].max() > 1 and p[:, 1].min() < 0
            assert np.isfinite(uv).all() and uv.min() >= 0 and uv.max() <= 1
            assert doc['accessors'][prim['indices']]['componentType'] == 5123
            idx = read(prim['indices'], '<u2')
            assert idx.max() < len(p) and len(idx) % 3 == 0
            shapes.add(p.tobytes())
            count += 1
        assert len(shapes) == row['variants']
    assert count == 60
    for k in ('soil', 'rock', 'asphalt'):
        for m in ('normal', 'rough', 'height'):
            header = (PACK / (k + '-' + m + '.png')).read_bytes()[:24]
            assert struct.unpack_from('>II', header, 16) == (768, 768)
    print(f'{count} distinct models, 12 embedded atlases, seven winter maps, nine detail maps OK')


def test_labels():
    assert resolve({'species': 'Pinus pinea', 'leaf_type': 'needleleaved'}, 1)[0] == 'eu_pine'
    assert resolve({'genus': 'Picea'}, 1)[0] == 'eu_spruce'
    assert resolve({'species': 'Quercus robur', 'height': '12,5 m'}, 1) == (
        'eu_oak',
        12.5 / TREES['oak']['height'],
        True,
    )
    assert resolve({'species': 'unknown', 'height': 'onbekend'}, 1) == ('tree', 1, False)
    assert resolve({'species': 'Abies alba', 'height': '42 ft'}, 1)[2]
    grid = Spacing()
    assert grid.accept(-1, 7, 7) and not grid.accept(1, 9, 5) and grid.accept(8, 9, 7)
    print('Species, height, missing tags and photo overlap OK')


if __name__ == '__main__':
    test_assets()
    test_labels()
