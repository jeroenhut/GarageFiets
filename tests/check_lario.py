"""Run from the application root with python -m tests.check_lario."""

import tempfile, os, struct, json, math
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as test:
    os.environ['GF_DATA'] = test
    from app3d.server import app, gf

    c = TestClient(app)
    listing = c.get('/api3d/worlds').json()[0]
    assert listing['ready'] and listing['builtin']
    slug = listing['slug']
    root = '/worlds/' + slug + '/'
    assert c.post('/api3d/worlds/' + slug + '/build').status_code == 409
    w = c.get(root + 'world.json').json()
    prof = c.get('/api3d/routes/' + slug).json()['profile']
    assert len(w['tiles']) == 36 and abs(prof['length'] - w['length']) < 0.01
    assert len(w['lario']['omit']) == len(w['route']['x'])
    assert all(math.isfinite(v) for k in 'xyz' for v in w['route'][k])
    assert len(w['road']['width']) * 20 > w['length']
    assert gf.load_shelter(slug)['surface']
    assert gf.load_route(slug).length == w['length']

    def glb(path):
        response = c.get(path)
        assert response.status_code == 200, path
        b = response.content
        assert struct.unpack_from('<4sII', b) == (b'glTF', 2, len(b))
        n = struct.unpack_from('<I', b, 12)[0]
        d = json.loads(b[20 : 20 + n])
        assert all(v.get('byteOffset', 0) + v['byteLength'] <= d['buffers'][0]['byteLength'] for v in d['bufferViews'])

    glb(root + 'far.glb')
    cnt = {}
    tot = 0
    for t in w['tiles']:
        url = root + 'tiles/' + t['id']
        if t['glb']:
            glb(url + '.glb')
        tile = c.get(url + '.json').json()
        tot += sum(len(tile.get(k, [])) for k in ['tree', 'conifer'])
        for name, rows in tile['lario'].items():
            cnt[name] = cnt.get(name, 0) + len(rows)
    assert tot == w['stats']['trees']
    for name in w['lario']['global']:
        cnt[name] = len(w['lario']['global'][name])
    for name in cnt:
        glb('/static3d/packs/lario/models/' + name + '.glb')
    assert all(cnt[k] == n for k, n in w['lario']['counts'].items())
    assert c.get('/static3d/packs/lario/Cielo.hdr').status_code == 200
    print(
        len(w['tiles']),
        'tiles,',
        len(cnt),
        'models,',
        sum(cnt.values()),
        'placements,',
        tot,
        'trees,',
        w['length'],
        'm',
    )
