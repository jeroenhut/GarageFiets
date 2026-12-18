"""Integrity and simulated trainer test for the bundled Lario 2 route. Uses temporary storage."""

import json, tempfile, os, numpy as np
from pathlib import Path
from fastapi.testclient import TestClient
from web3d.packs.lario.geometry import arrays, read

D = Path('domaso/world')
K = Path('web3d/packs/lario')
w = json.loads((D / 'world.json').read_text())
assert w['lario']['edition'] == 2
line = json.loads(Path('domaso/rijlijn.json').read_text())
assert len(line) == len(w['route']['x']) == 10589
assert np.allclose(np.array(line)[:, 1:], np.column_stack([w['route'][k] for k in 'xyz']))
assert np.all(np.diff(np.array(line)[:, 0]) > 0) and abs(line[-1][0] - w['length']) < 0.001
a = np.asarray(line)
assert np.max(np.abs(np.diff(a[:, 2]) / np.diff(a[:, 0]))) < 0.22
assert w['profileV2']['steep'] == 0 and w['profileV2']['climb'] == 628
stops = json.loads(Path('web3d/larioStops.js').read_text().split('=', 1)[1].strip().rstrip(';'))
assert len(stops) == 20 and all(0 <= a['d'] < w['length'] for a in stops)
assert all(a['d'] < b['d'] for a, b in zip(stops, stops[1:]))
catalog = json.loads((K / 'models/catalog.json').read_text())
for row in json.loads((K / 'catalog.json').read_bytes())['assets']:
    if row['id'] not in catalog:
        assert (K / 'models' / (row['id'] + '.glb')).is_file()
assert len(catalog) >= 27
for model, spec in catalog.items():
    path = K / 'models' / (model + '.glb')
    name, p, n, c, u, ix = next(arrays(path))
    assert name == model and len(p) == 3 * spec['triangles'] and np.isfinite(p).all()
    assert np.isfinite(n).all() and np.isfinite(u).all()
    if 'alphaMask' in spec:
        d, b = read(path)
        assert d['materials'][0]['alphaMode'] == 'MASK' and d['images']
sets = json.loads((K / 'textures/assets.json').read_text())
assert len(sets) == 8
for cat in sets.values():
    for f in cat['files'].values():
        assert (K / 'textures' / f).stat().st_size > 2000
rows = []
for t in w['tiles']:
    name = t['id']
    tile = json.loads((D / 'tiles' / (name + '.json')).read_text())
    assert set(tile['lario']).issubset(set(catalog) | set(w['lario'].get('generated', [])))
    for a in tile['lario'].values():
        assert not a or (np.isfinite(a).all() and all(len(r) == 5 and r[4] > 0 for r in a))
        rows.extend(a)
assert len(rows) + sum(len(a) for a in w['lario']['global'].values()) == sum(w['lario']['counts'].values())
print(
    'Lario 2',
    len(catalog),
    'props',
    len(sets),
    'material groups',
    len(stops),
    'views',
    len(line),
    'points',
    len(rows),
    'tile placements',
)
with tempfile.TemporaryDirectory() as test:
    os.environ['GF_DATA'] = test
    from app3d.server import app

    c = TestClient(app)
    s = c.get('/api3d/worlds').json()[0]['slug']
    assert c.get('/worlds/' + s + '/Ombra.png').headers['content-type'] == 'image/png'
    assert c.get('/static3d/packs/lario/index.html').status_code == 200
    from app.server import riding_route

    ride = riding_route(s)
    assert (
        ride.is_world
        and np.allclose(ride.ele - w['origin']['ele'], np.asarray(line)[:, 2])
        and np.abs(ride.grade).max() < 0.22
    )
    assert c.post('/gf/api/trainer/connect?sim=true').is_success
    with c.websocket_connect('/gf/ws/ride/' + s) as ws:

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
        print('Simulator and pause/resume OK', a['power'], 'W', round(end['d'], 2), 'm')
