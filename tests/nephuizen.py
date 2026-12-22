"""Huizen met echte dakvormen voor tests, en de bestandsvormen waarin landen ze aanbieden (geen internet nodig)."""

import json
import struct

import numpy as np

from app3d import gebouwdata as gd


def vlakken(soort, b, d, goot, nok):
    """Vlakken (ringen van [x, y, z]) van een huis van b bij d meter, voorkant op y = -d/2, nok langs x."""
    x, y = b / 2, d / 2
    dak = {
        'zadel': [
            [(-x, -y, goot), (x, -y, goot), (x, 0, nok), (-x, 0, nok)],
            [(x, y, goot), (-x, y, goot), (-x, 0, nok), (x, 0, nok)],
        ],
        'schild': [
            [(-x, -y, goot), (x, -y, goot), (x - y, 0, nok), (y - x, 0, nok)],
            [(x, y, goot), (-x, y, goot), (y - x, 0, nok), (x - y, 0, nok)],
            [(x, -y, goot), (x, y, goot), (x - y, 0, nok)],
            [(-x, y, goot), (-x, -y, goot), (y - x, 0, nok)],
        ],
        'lessenaar': [[(-x, -y, goot), (x, -y, goot), (x, y, nok), (-x, y, nok)]],
        'plat': [[(-x, -y, goot), (x, -y, goot), (x, y, goot), (-x, y, goot)]],
        'opbouw': [
            [(-x, -y, goot), (x, -y, goot), (x, 0, goot), (-x, 0, goot)],
            [(-x, 0, nok), (x, 0, nok), (x, y, nok), (-x, y, nok)],
        ],
    }
    if soort == 'dakkapel':  # zadeldak met een kapel in het voorvlak
        h = lambda q: goot + (nok - goot) * (q + y) / y
        k0, k1, w = -y * 0.75, -y * 0.2, x * 0.4
        top = h(k1) - 0.05
        voor = [(-x, -y, goot), (x, -y, goot), (x, 0, nok), (-x, 0, nok)]
        gat = [(-w, k0, h(k0)), (-w, k1, h(k1)), (w, k1, h(k1)), (w, k0, h(k0))]
        kapel = [(-w, k0, top), (w, k0, top), (w, k1, top), (-w, k1, top)]
        return [[voor, gat], [dak['zadel'][1]], [kapel]]
    if soort == 'L':  # twee zadeldaken haaks op elkaar; de nok van de aanbouw loopt dood tegen het hoofddak
        v = [[r] for r in dak['zadel'][1:]]
        a, s = x * 0.45, (nok - goot) / y
        n2, diep = goot + a * s, 5.0
        v.append(
            [
                [
                    (-x, -y, goot),
                    (0, -y, goot),
                    (a, -y + a, n2),
                    (2 * a, -y, goot),
                    (x, -y, goot),
                    (x, 0, nok),
                    (-x, 0, nok),
                ]
            ]
        )
        v.append([[(0, -y - diep, goot), (a, -y - diep, n2), (a, -y + a, n2), (0, -y, goot)]])
        v.append([[(2 * a, -y - diep, goot), (2 * a, -y, goot), (a, -y + a, n2), (a, -y - diep, n2)]])
        return v
    return [[r] for r in dak[soort]]


def huis(soort='zadel', b=9.0, d=8.0, goot=3.0, nok=7.0, plek=(0, 0), hoek=0.0, grond=0.0):
    """-> lijst van vlakken als arrays, met muren en vloer erbij zodat de lezer die moet herkennen."""
    c, s = np.cos(hoek), np.sin(hoek)
    draai = lambda r: np.array(
        [[c * p[0] - s * p[1] + plek[0], s * p[0] + c * p[1] + plek[1], p[2] + grond] for p in r]
    )
    dak = [[draai(r) for r in rs] for rs in vlakken(soort, b, d, goot, nok)]
    x, y = b / 2, d / 2
    vloer = [draai([(-x, -y, 0), (-x, y, 0), (x, y, 0), (x, -y, 0)])]
    muur = [draai([(-x, -y, 0), (x, -y, 0), (x, -y, goot), (-x, -y, goot)])]
    return dak, [vloer, muur]


def driehoeken(vl):
    import mapbox_earcut as earcut

    uit = []
    for ringen in vl:
        p = np.concatenate(ringen)
        as_ = int(np.argmax(np.abs(np.cross(ringen[0][1] - ringen[0][0], ringen[0][2] - ringen[0][0]))))
        q = np.delete(p, as_, 1)
        t = earcut.triangulate_float64(q, np.cumsum([len(r) for r in ringen]).astype(np.uint32))
        uit.append(p[t.reshape(-1, 3)])
    return np.concatenate(uit)


def llh(p, lon, lat):
    """Meters rond (lon, lat) -> lon, lat, hoogte."""
    p = np.asarray(p, float)
    k = gd.M * np.cos(np.radians(lat))
    return lon + p[..., 0] / k, lat + p[..., 1] / gd.M, p[..., 2]


def glb(punten, nummers=None, midden=None, draco=False):
    """Punten als driehoeken (n, 3) in het bestandsstelsel (y omhoog) -> GLB."""
    n = len(punten)
    buf = bytearray()
    js = {'asset': {'version': '2.0'}, 'scenes': [{'nodes': [0]}], 'scene': 0, 'nodes': [{'mesh': 0}]}
    if midden is not None:
        js['nodes'][0]['translation'] = list(map(float, midden))
    acc, bvs = [], []
    if draco:
        import DracoPy

        buf += DracoPy.encode(punten.astype(np.float32), np.arange(n).reshape(-1, 3), quantization_bits=16)
        bvs.append({'buffer': 0, 'byteOffset': 0, 'byteLength': len(buf)})
        acc = [
            {'componentType': 5126, 'count': n, 'type': 'VEC3'},
            {'componentType': 5125, 'count': n, 'type': 'SCALAR'},
        ]
        pr = {'attributes': {'POSITION': 0}, 'indices': 1}
        pr['extensions'] = {'KHR_draco_mesh_compression': {'bufferView': 0, 'attributes': {'POSITION': 0}}}
    else:
        delen = [('POSITION', punten.astype('<f4'), 'VEC3')]
        if nummers is not None:
            delen.append(('_FEATURE_ID_0', np.asarray(nummers, '<f4').reshape(-1, 1), 'SCALAR'))
        pr = {'attributes': {}}
        for i, (naam, a, t) in enumerate(delen):
            bvs.append({'buffer': 0, 'byteOffset': len(buf), 'byteLength': a.nbytes})
            acc.append({'bufferView': i, 'componentType': 5126, 'count': n, 'type': t})
            pr['attributes'][naam] = i
            buf += a.tobytes()
    js.update(meshes=[{'primitives': [pr]}], accessors=acc, bufferViews=bvs, buffers=[{'byteLength': len(buf)}])
    j = json.dumps(js).encode()
    j += b' ' * (-len(j) % 4)
    buf += b'\0' * (-len(buf) % 4)
    lijf = struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(buf), 0x004E4942) + bytes(buf)
    return b'glTF' + struct.pack('<II', 2, 12 + len(lijf)) + lijf


def b3dm(g, midden):
    f = json.dumps({'BATCH_LENGTH': 0, 'RTC_CENTER': list(map(float, midden))}).encode()
    f += b' ' * (-(28 + len(f)) % 8)
    return b'b3dm' + struct.pack('<IIIIII', 1, 28 + len(f) + len(g), len(f), 0, 0, 0) + f + g


def yop(p):
    """Aardvaste assen (z omhoog) -> assen van glTF (y omhoog)."""
    return np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])


def tegelset(huizen, lon, lat, nummers=True):
    """Zoals basemap.de: een lijst met tegelsets, daarin GLB's met de punten rond een middelpunt. -> {url-einde: bytes}"""
    tri = [driehoeken(dak + rest).reshape(-1, 3) for dak, rest in huizen]
    e = gd.llh_naar_ecef(*llh(np.concatenate(tri), lon, lat))
    m = e.mean(0)
    nr = np.repeat(np.arange(len(tri)), [len(t) for t in tri]) if nummers else None
    lo, la, _ = llh(np.concatenate(tri), lon, lat)
    vak = [*np.radians([lo.min(), la.min(), lo.max(), la.max()]), 0, 60]
    ver = [v + d for v, d in zip(vak, (0.05, 0.05, 0.05, 0.05, 0, 0))]
    wortel = {'root': {'children': [
        {'geometricError': 25, 'refine': 'ADD', 'boundingVolume': {'region': vak}, 'content': {'uri': 'd/t_1.json'}},
        {'geometricError': 25, 'refine': 'ADD', 'boundingVolume': {'region': ver}, 'content': {'uri': 'd/t_2.json'}},
    ]}}  # fmt: skip
    eens = {'asset': {'version': '1.0'}, 'root': {'refine:': 'ADD', 'transform': np.eye(4).ravel().tolist(),
        'boundingVolume': {'region': vak}, 'geometricError': 30,
        'children': [{'boundingVolume': {'region': vak}, 'content': {'uri': 'content/6_6_52.glb'}}]}}  # fmt: skip
    return {
        'lod2_4326_null.json': json.dumps(wortel).encode(),
        'd/t_1.json': json.dumps(eens).encode(),
        'content/6_6_52.glb': glb(yop(e - m), nr, yop(m[None])[0]),
    }


def gebouw(dak, lon, lat, ident, bron='proef', **extra):
    """Dakvlakken in meters rond (lon, lat) -> gebouw zoals gebouwdata het bewaart."""
    lo, la, z = llh(np.concatenate([r for rs in dak for r in rs]), lon, lat)
    n, ringen = 0, []
    for rs in dak:
        ringen.append([])
        for r in rs:
            ringen[-1].append(np.arange(n, n + len(r)))
            n += len(r)
    return gd._gebouw(ident, bron, lo, la, z, ringen, 0.0, **extra)


def cityjson_deel(ident, dak, rest, x0, y0, z0, **kenmerken):
    """Eén gebouw zoals de API van 3DBAG het geeft: gehele getallen, solide met soort per vlak."""
    punten, schaal, soort = [], [], []
    for wat, groep in ((2, dak), (0, rest[:1]), (1, rest[1:])):
        for ringen in groep:
            vl = []
            for r in ringen:
                vl.append(list(range(len(punten), len(punten) + len(r))))
                punten += [[round((p[0]) * 1000), round((p[1]) * 1000), round((p[2]) * 1000)] for p in r]
            schaal.append(vl)
            soort.append(wat)
    geo = {'type': 'Solid', 'lod': '2.2', 'boundaries': [schaal],
        'semantics': {'surfaces': [{'type': 'GroundSurface'}, {'type': 'WallSurface'}, {'type': 'RoofSurface'}], 'values': [soort]}}  # fmt: skip
    laag = {'type': 'Solid', 'lod': '1.2', 'boundaries': [schaal[:1]]}
    return {'id': ident, 'type': 'CityJSONFeature', 'vertices': punten, 'CityObjects': {
        ident: {'type': 'Building', 'children': [ident + '-0'], 'attributes': {'b3_h_maaiveld': z0, **kenmerken}},
        ident + '-0': {'type': 'BuildingPart', 'parents': [ident], 'geometry': [laag, geo]}}}  # fmt: skip


def citygml(dak, rest, e0, n0, z0):
    pl = lambda r: ' '.join(f'{e0 + p[0]:.3f} {n0 + p[1]:.3f} {z0 + p[2]:.3f}' for p in [*r, r[0]])
    ring = lambda r: f'<gml:LinearRing><gml:posList srsDimension="3">{pl(r)}</gml:posList></gml:LinearRing>'
    vl = lambda soort, rs: (
        f'<bldg:boundedBy><bldg:{soort}><bldg:lod2MultiSurface><gml:MultiSurface><gml:surfaceMember><gml:Polygon>'
        f'<gml:exterior>{ring(rs[0])}</gml:exterior>'
        + ''.join(f'<gml:interior>{ring(r)}</gml:interior>' for r in rs[1:])
        + f'</gml:Polygon></gml:surfaceMember></gml:MultiSurface></bldg:lod2MultiSurface></bldg:{soort}></bldg:boundedBy>'
    )
    lijf = ''.join(vl('RoofSurface', r) for r in dak) + vl('GroundSurface', rest[0]) + vl('WallSurface', rest[1])
    return (
        '<?xml version="1.0"?><core:CityModel xmlns:core="http://www.opengis.net/citygml/1.0" '
        'xmlns:bldg="http://www.opengis.net/citygml/building/1.0" xmlns:gml="http://www.opengis.net/gml">'
        '<gml:boundedBy><gml:Envelope srsName="urn:adv:crs:ETRS89_UTM32*DE_DHHN2016_NH"/></gml:boundedBy>'
        '<core:cityObjectMember><bldg:Building gml:id="DE_1"><bldg:yearOfConstruction>1965</bldg:yearOfConstruction>'
        f'{lijf}</bldg:Building></core:cityObjectMember></core:CityModel>'
    ).encode()
