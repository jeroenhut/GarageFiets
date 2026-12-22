"""Offline regression tests for the European scenery pack. Run from Garagefiets root."""

import json, os, tempfile, struct
from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient


def test_local_source(folder, kit):
    import rasterio
    from rasterio.transform import from_origin
    from app3d.velden import Parcels, copernicus, explicit

    folder.mkdir()
    with rasterio.open(
        folder / 'test.tif',
        'w',
        driver='GTiff',
        width=20,
        height=20,
        count=1,
        dtype='uint16',
        crs='EPSG:4326',
        transform=from_origin(6, 54, 0.01, 0.01),
    ) as t:
        t.write(np.full((20, 20), 1130, dtype=np.uint16), 1)
    assert copernicus(folder, np.array([53.92, 53.0]), np.array([6.04, 6.1])).tolist() == [1130, 0]
    assert explicit({'landuse': 'vineyard'}) == 'vine'
    assert explicit({'landuse': 'orchard', 'trees': 'olive_trees'}) == 'olive'
    p = Parcels(kit)
    pts = np.array([[0, 0], [1, 1], [1, 0]])
    for oid, t in enumerate([{'crop': 'wheat'}, {}], 1):
        p.register(t, oid, pts, 'farmland', 1, 15, 'right')

    class F:
        @staticmethod
        def latlon(x, z):
            return 53.91 + z * 0.01, 6.04 + x * 0.01

    x, z = np.meshgrid(np.arange(4), np.arange(4))
    ix = np.int32(1 + (x > 1))
    land = np.ones_like(ix)
    p.paint(
        np.zeros((4, 4, 3)),
        land,
        ['farmland', 'forest', 'meadow', 'heath', 'wetland'],
        ix,
        land == 1,
        land,
        land,
        F,
        x,
        z,
        folder,
    )
    assert p.items[1][0] == 'wheat' and p.items[1][4] == 'OSM'
    assert p.items[2][0] == 'maize' and p.items[2][4] == 'CTY'
    print('GeoTIFF coverage, crop precedence OK')


def test_inference(tmp):
    from app3d.europa import Kit, region, STYLES
    from app3d.world import roof_from_ortho

    poly = np.int32([[-1, 1], [18, 1], [18, 16], [-1, 16]])
    img = np.full((20, 20, 3), [57, 145, 67], dtype=np.uint8)
    assert roof_from_ortho(img, poly) is None
    img[:, :13] = [65, 85, 157]
    assert np.allclose(roof_from_ortho(img, poly), np.array([157, 85, 65]) / 255)
    assert roof_from_ortho(np.zeros_like(img), poly) is None
    print('Roof colour with foliage, shadow and a clipped tile OK')
    from tests.test_world import demo_route, test_analyze

    for la, lo, k in [
        (53.04, 6.5, 'laagland'),
        (54.5, 9.78, 'noordzee'),
        (52.4, -1.7, 'brits'),
        (48.2, -3.3, 'atlantisch'),
        (47.32, 2.4, 'frans'),
        (49.4, 8.5, 'midden'),
        (47.3, 11.3, 'alpen'),
        (59.3, 18.05, 'noords'),
        (56.9, 24.1, 'baltisch'),
        (52.23, 21.0, 'oost'),
        (47.49, 19.05, 'donau'),
        (40.4, -3.7, 'iberisch'),
        (46.15, 9.33, 'mediterraan'),
        (37.97, 23.72, 'adriatisch'),
    ]:
        assert region(la, lo, 100) == k, (la, lo, k, region(la, lo, 100))
    assert len(STYLES) == 14
    rt = demo_route().resample(2)
    s = dict(
        d=80,
        left={'built': 0.74, 'brick': 0.9, 'color': [0.65, 0.3, 0.2]},
        right={'veg_high': 0.8},
        image='1',
        src='labels',
    )
    kit = Kit(rt, [s, s, dict(s, image='2', alignment=0)])
    assert kit.observe(80, 'left')['trust'] == 0.98 and 'color' not in kit.observe(80, 'right')
    assert kit.observe(130, 'left') == {}
    t = {
        'building': 'house',
        'building:material': 'wood',
        'roof:shape': 'hipped',
        'roof:material': 'slate',
        'roof:colour': '#112233',
    }
    a = kit.choose('laagland', t, 7, [1, 5], 100, 10, 80, 'left', 12)
    assert (
        a['wall'] == 'eu_lariks'
        and a['hip']
        and a['roof'] == 'eu_lei'
        and np.allclose(a['roofcol'], np.array([17, 34, 51]) / 255)
    )

    def row():
        k = Kit(rt, [])
        for i in range(48):
            k.choose('laagland', {'building': 'house'}, i + 1, [i * 13, 8], 105, 9, i * 13, 'right', 8)
        return k.audit

    r = row()
    assert r == row()
    assert len(set(q['model'] for q in r[:8])) >= 6
    print('14 regions, 48 identical footprints, photo side/range, repeatability and tags OK')
    test_local_source(tmp / 'gewassen', kit)
    test_analyze()


def test_rides():
    from app3d import woodland
    from app3d.server import app, gf

    c = TestClient(app)
    listing = c.get('/api3d/worlds').json()
    assert sum(1 for r in listing if r['builtin']) == 5
    pack = Path('web3d/packs/europa')
    models = json.loads((pack / 'models/index.json').read_text())
    houses = json.loads((pack / 'huizen/index.json').read_text('utf-8'))
    textures = json.loads((pack / 'textures/assets.json').read_text())
    assert len(models) >= 110 and len(houses) == 504 and len(textures) == 24
    for k in textures:
        assert set(textures[k]['files']) == {'color', 'normal', 'rough'}
        for f in textures[k]['files'].values():
            assert (pack / 'textures' / f).stat().st_size > 1000
    for path in list((pack / 'huizen').glob('*.glb')) + list((pack / 'models').glob('*.glb')):
        data = path.read_bytes()
        assert struct.unpack_from('<4sII', data) == (b'glTF', 2, len(data))
    for item in listing:
        if not item.get('europe'):
            continue
        slug = item['slug']
        root = '/worlds/' + slug + '/'
        assert c.post('/api3d/worlds/' + slug + '/build').status_code == 409
        w = c.get(root + 'world.json').json()
        assert w['europa']['demo'] and w['europa']['variants'] > 40
        assert set(w['europa']['materials']).issubset(textures)
        assert len(c.get(root + 'keuzes.json').json()['buildings']) == w['stats']['buildings']
        assert c.get(root + 'contact.png').content.startswith(b'\x89PNG')
        assert gf.load_shelter(slug)['surface']
        assert abs(c.get('/api3d/routes/' + slug).json()['profile']['length'] - w['length']) < 1
        for t in w['tiles']:
            path = root + 'tiles/' + t['id']
            if t['glb']:
                assert c.get(path + '.glb').content.startswith(b'glTF')
            if t.get('meshopt'):
                assert c.get(path + '.meshopt.glb').content.startswith(b'glTF')
            inst = c.get(path + '.json').json()
            for k, rows in inst.items():
                if k.startswith('eu_'):
                    # bomen staan in packs/woodland (en in het nieuwe beeld in bomen.js)
                    assert k[3:] in models or k in woodland.KINDS, k
                    assert np.isfinite(rows).all() and all(len(r) in (5, 7) for r in rows)
        print(slug, 'OK', w['stats']['buildings'], w['europa']['variants'])
    assert c.post('/gf/api/trainer/connect?sim=true').is_success
    with c.websocket_connect('/gf/ws/ride/eu-veldzoom-v1') as ws:

        def cmd(k, **extra):
            ws.send_text(json.dumps(dict(cmd=k, **extra)))

        def frames(n):
            return [json.loads(ws.receive_text()) for i in range(n)]

        cmd('wind', value=False)
        cmd('start')
        a = frames(16)[-1]
        assert a['running'] and a['power'] > 0 and a['d'] > 0
        cmd('pause')
        b = frames(8)
        assert not b[-1]['running']
        cmd('start')
        end = frames(9)[-1]
        assert end['running'] and end['d'] > a['d']
        cmd('pause')
        frames(3)
    print('Veldzoom, simulator, pause and resume OK')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        os.environ['GF_DATA'] = d
        test_inference(Path(d))
        test_rides()
