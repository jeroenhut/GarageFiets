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
for name in ['Fenna', 'Floris']:
    model = glb(name)
    assert {'R_Thigh', 'L_Thigh', 'R_Foot', 'L_Foot', 'R_Hand', 'L_Hand', 'Head'} <= names(model)
    assert model['skins']
    assert any(
        model['materials'][p['material']]['name'] == 'Zipper hardware'
        and model['accessors'][p['attributes']['POSITION']]['count'] == 33
        for mesh in model['meshes']
        for p in mesh['primitives']
    )
assert glb('Fenna')['accessors'] != glb('Floris')['accessors']
with tempfile.TemporaryDirectory() as test:
    os.environ['GF_DATA'] = test
    from app3d.server import app

    for client, prefix in [(TestClient(app), '/gf')]:
        for path in (
            'atelier.html',
            'atelier.js',
            'anatomy.js',
            'riderExport.js',
            'rider.js',
            'packs/rider/Cube_Ride.glb',
            'packs/rider/helmet.glb',
            'packs/rider/Floris.glb',
            'packs/rider/Fenna.glb',
        ):
            assert client.get('/static3d/' + path).is_success
        url = prefix + '/api/config'
        before = client.get(url).json()['shared']['avatar']
        for choice in ['vrouw', 'man']:
            opts = dict(rider=choice, shell='aero', lens='split')
            assert client.post(url, json={'shared': {'avatar': opts}}).is_success
            assert client.get(url).json()['shared']['avatar'] == dict(before, **opts)
print('CUBE, beide fietsers, wereldbestanden en gedeelde instellingen OK')
