"""Run from the program folder with python -m tests.check_cube."""

import tempfile, os, json, struct
from pathlib import Path
from fastapi.testclient import TestClient


def glb(name):
    data = (Path('web3d/packs/rider') / (name + '.glb')).read_bytes()
    magic, version, length, size = struct.unpack_from('<4sIII', data)
    assert magic == b'glTF' and version == 2 and length == len(data)
    return json.loads(data[20 : 20 + size])


def names(model):
    return {n.get('name') for n in model['nodes']}


assert {'Crankset', 'Pedal_L', 'Pedal_R', 'Wheel_Front', 'Wheel_Rear', 'Steering'} <= names(glb('Cube_Ride'))
for name in ['vrouw', 'man']:
    model = glb(name)
    assert {'DijR', 'DijL', 'VoetR', 'VoetL', 'HandR', 'HandL', 'Hoofd', 'Bekken', 'Staart'} <= names(model)
    assert model['skins']
    assert len(model['meshes']) == 1 and len(model['meshes'][0]['primitives']) == 1  # één tekenopdracht
assert glb('vrouw')['accessors'] != glb('man')['accessors']
with tempfile.TemporaryDirectory() as test:
    os.environ['GF_DATA'] = test
    from app3d.server import app

    for client, prefix in [(TestClient(app), '/gf')]:
        for path in (
            'atelier.html',
            'atelier.js',
            'renner.js',
            'riderExport.js',
            'rider.js',
            'packs/rider/Cube_Ride.glb',
            'packs/rider/man.glb',
            'packs/rider/man-vlak.png',
            'packs/rider/man-relief.jpg',
            'packs/rider/vrouw.glb',
            'packs/rider/vrouw-vlak.png',
            'packs/rider/vrouw-relief.jpg',
        ):
            assert client.get('/static3d/' + path).is_success
        url = prefix + '/api/config'
        before = client.get(url).json()['shared']['avatar']
        for choice in ['vrouw', 'man']:
            opts = dict(rider=choice, shell='aero', lens='split')
            assert client.post(url, json={'shared': {'avatar': opts}}).is_success
            assert client.get(url).json()['shared']['avatar'] == dict(before, **opts)
print('CUBE, beide fietsers, wereldbestanden en gedeelde instellingen OK')
