"""Exporteer voorbeeldpanden met dezelfde geometrie als de bouwer. python -m tools.bouwboek doelmap
De game heeft deze losse GLB's niet nodig. Dezelfde selectiegegevens zitten in catalogus.json en glTF extras.
"""

import argparse
import json
import struct
from functools import lru_cache
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from app3d import bouwboek as boek, buildings, europa, gevels, glb, kappen
from app3d.catalogus import PACK


def varianten():
    for o in boek.BOEK:
        for lagen in o.lagen:
            for dak in o.daken:
                for breed in (False, True):
                    jaar = (o.vanaf + min(o.tot, 2026)) // 2
                    zaad = europa.key(o.naam, lagen, dak, breed)
                    yield boek.maak(o, lagen, dak, breed, jaar, zaad, min(o.maten(breed)), {}, o.gebruik == 'rij')


def voorbeelden():
    """Eén herkenbaar referentiemodel per nieuwe combinatie van streek en familie."""
    for o in boek.BOEK:
        if not o.familie:
            continue
        lagen, dak, breed = o.voorbeeld()
        jaar = (o.vanaf + min(o.tot, 2026)) // 2
        zaad = europa.key(o.naam, lagen, dak, breed)
        yield boek.maak(o, lagen, dak, breed, jaar, zaad, min(o.maten(breed)), {}, o.gebruik == 'rij')


class Onderdelen(buildings.Out):
    def __init__(self, lijst, naam):
        super().__init__()
        self.lijst, self.naam = lijst, naam
        lijst[naam] = self

    def deel(self, rol):
        naam = self.naam + '_' + rol
        return self.lijst.get(naam) or Onderdelen(self.lijst, naam)


def pand(plan, dichtbij=True, delen=None, afwerking=None):
    o = plan.ontwerp
    zone = o.streek if o.streek != 'alle' else 'laagland'
    rng = np.random.default_rng(plan.zaad)
    st = boek.stijl(europa.style(zone, 0, {}, rng), plan, {})
    if afwerking:
        st.update(afwerking=afwerking)
    w, l = np.asarray(o.maten(plan.breed)) / 2
    P = np.array([[-w, l], [w, l], [w, -l], [-w, -l]])
    box = P if w <= l else np.roll(P, 1, axis=0)
    # Proefplattegronden met een terugliggende vleugel, afgeschuinde hoeken of een veelhoekig koor.
    # In de spelwereld wordt steeds de kaartomtrek gebruikt, ook op schuine kavels.
    if (
        plan.breed
        and o.gebruik in ('school', 'zorg', 'bestuur', 'kantoor', 'hotel', 'flat', 'klooster')
        and plan.dak in ('plat', 'lessenaar')
    ):
        P = np.array([[-w, l], [0.38 * w, l], [0.38 * w, 0.34 * l], [w, 0.34 * l], [w, -l], [-w, -l]])
    if plan.breed and o.gebruik in ('kerk', 'kathedraal') and o.gevel not in ('campanile', 'vrijstaand'):
        P = np.array(
            [
                [-w, l],
                [w, l],
                [w, -0.62 * l],
                [w * 0.67, -0.62 * l],
                [0.67 * w, -0.85 * l],
                [0.31 * w, -l],
                [-0.31 * w, -l],
                [-0.67 * w, -0.85 * l],
                [-w * 0.67, -0.62 * l],
                [-w, -0.62 * l],
            ]
        )
    if o.naam in ('kubusvilla', 'patio', 'villa_bianca', 'tuinbungalow', 'bosvilla', 'serrewoning') and plan.breed:
        P = np.array([[-w, l], [0.19 * w, l], [0.19 * w, 0.45 * l], [w, 0.45 * l], [w, -l], [-w, -l]])
    if plan.breed and o.naam in ('ensanche', 'winkelcentrum', 'kantoortoren', 'loftwoning'):
        P = np.array([[-w, l], [w * 0.61, l], [w, l * 0.6], [w, -l], [-w, -l]])
    out = buildings.Out()
    top = plan.goot
    for i, (a, b) in enumerate(zip(P, np.roll(P, -1, 0))):
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([-t[1], t[0]])
        wand = out if delen is None else Onderdelen(delen, f'gevel_{i:02}')
        gevels.gevel(wand, a, b, -0.2, top, n, st, rng, detailed=dichtbij, street=n[1] > 0.6, door=i == 0)
    kleur = np.clip(np.power(st['roofcol'] * 1.15, 2.2) * 1.28, 0.03, 0.9)
    kleur = 0.86 * (0.78 * kleur + 0.22 * kleur.mean())
    if plan.dak == 'plat':
        kleur = np.clip(st['roofcol'] * 1.15 * 0.62, 0.25, 0.62)
    if delen is not None:
        out = Onderdelen(delen, 'dak')
    assen = kappen.dak(out, P, box, top, st, kleur, dichtbij, np.array([0, 1]))
    assert assen is not None, plan.code
    if o.gebruik in boek.GEBED:
        kappen.torens(assen, st, kleur, dichtbij)
    return out, st


@lru_cache(None)
def bron():
    return json.loads((PACK / 'textures/assets.json').read_text('utf-8'))


def meshes(out):
    lijst = []
    for mat, (pos, uv, col) in out.d.items():
        if not pos:
            continue
        x = np.array(pos, dtype='f4').reshape(-1, 3, 3)
        gebied = np.linalg.norm(np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]), axis=1)
        geldig = gebied > 1e-7
        punten = x[geldig].reshape(-1, 3)
        if not len(punten):
            continue
        schaal = bron().get(mat, {}).get('scale', 1)
        tex = np.array(uv).reshape(-1, 3, 2)[geldig].reshape(-1, 2) / schaal
        tex[:, 1] = 1 - tex[:, 1]
        kleuren = np.array(col).reshape(-1, 3, 3)[geldig].reshape(-1, 3)
        normaal = glb.flat_normals(punten)
        normaal /= np.maximum(1e-12, np.linalg.norm(normaal, axis=1, keepdims=True))
        assert np.isfinite(np.column_stack([punten, normaal, tex, kleuren])).all()
        lijst.append(dict(name='b_' + mat, pos=punten, nrm=normaal, uv=tex if mat in bron() else None, col=kleuren))
    return glb.optimize_meshes(lijst)


@lru_cache(None)
def textuur(pad):
    return pad.read_bytes()


def groepeer(doc, namen):
    """Eén glTF-node per bouwdeel. Materialen en texturen gedeeld binnen elk pand."""
    groepen, materialen, uniek = {}, [], {}
    for naam, mesh in zip(namen, doc['meshes'], strict=True):
        prim = mesh['primitives'][0]
        m = doc['materials'][prim['material']]
        if m['name'] not in uniek:
            uniek[m['name']] = len(materialen)
            materialen.append(m)
        prim['material'] = uniek[m['name']]
        groepen.setdefault(naam, []).append(prim)
    doc['materials'] = materialen
    doc['meshes'] = [dict(name=k, primitives=v) for k, v in groepen.items()]
    doc['nodes'] = [dict(name=k, mesh=i) for i, k in enumerate(groepen)]
    doc['scenes'][0]['nodes'] = list(range(len(groepen)))


def sluit_in(pad, mapje, info, namen=None):
    """Zelfstandig GLB met interne JPEG's. De gewone wereldtegels delen hun materialen via de speler."""
    data = pad.read_bytes()
    n = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    binair = bytearray(data[28 + n :])
    doc['scenes'][0].update(name=info['id'], extras=info)
    if namen:
        groepeer(doc, namen)
    for m in doc['materials']:
        sleutel = m['name'][2:]
        materiaal = m['pbrMetallicRoughness']
        if sleutel in ('glass', 'metal'):
            materiaal.update(metallicFactor=0.27, roughnessFactor=0.29)
        if sleutel not in bron():
            continue
        plaat = textuur(mapje / bron()[sleutel]['files']['color'])
        i = len(doc.setdefault('textures', []))
        materiaal['baseColorTexture'] = {'index': i}
        doc['textures'].append(dict(source=i))
        doc.setdefault('images', []).append(dict(bufferView=len(doc['bufferViews']), mimeType='image/jpeg'))
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(binair), byteLength=len(plaat)))
        binair += plaat
        binair += b'\0' * (-len(binair) % 4)
    doc['buffers'][0]['byteLength'] = len(binair)
    js = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
    js += b' ' * (-len(js) % 4)
    pad.write_bytes(
        struct.pack('<4sIII4s', b'glTF', 2, 28 + len(js) + len(binair), len(js), b'JSON')
        + js
        + struct.pack('<I4s', len(binair), b'BIN\0')
        + binair
    )


def exporteer(taak):
    plan, mapje, tex, *opties = taak
    delen = {} if opties and opties[0] else None
    out, st = pand(plan, delen=delen)
    namen = []
    if delen is None:
        model = meshes(out)
    else:
        model = []
        for naam, deel in delen.items():
            for m in meshes(deel):
                namen.append(naam)
                model.append(m)
    o = plan.ontwerp
    rel = Path('modellen') / o.streek / (plan.code + '.glb')
    pad = mapje / rel
    pad.parent.mkdir(exist_ok=True, parents=True)
    glb.write_glb(pad, model)
    info = dict(
        id=plan.code,
        bestand=rel.as_posix(),
        ontwerp=o.naam,
        streek=o.streek,
        gebruik=o.gebruik,
        vanaf=o.vanaf,
        tot=o.tot,
        omgeving=[boek.PLAATS[p] for p in o.plek],
        lagen=plan.lagen,
        dak=plan.dak,
        gevel=o.gevel,
        muur=st['wall'],
        dakmateriaal=st['roof'],
        voetafdruk_m=o.maten(plan.breed),
        goot_m=round(plan.goot, 2),
        hoogte_m=round(float(max(m['pos'][:, 1].max() for m in model)), 3),
        driehoeken=sum(len(m['idx']) // 3 for m in model),
    )
    if o.familie:
        info.update(
            familie=o.familie, streekdetail=st['streekdetail'], mogelijke_lagen=o.lagen, mogelijke_daken=o.daken
        )
    if namen:
        info.update(delen=list(dict.fromkeys(namen)), zaad=str(plan.zaad))
    sluit_in(pad, tex, info, namen)
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map', type=Path)
    parser.add_argument('--texturen', type=Path, default=PACK / 'textures')
    parser.add_argument('--processen', type=int, default=4)
    parser.add_argument('--delen', action='store_true', help='Gevels, entree, ramen en dak als aparte onderdelen')
    parser.add_argument('--ontwerp', nargs='+')
    parser.add_argument('--voorbeelden', action='store_true', help='Eén voorbeeld per nieuwe streekfamilie')
    parser.add_argument('--streek', nargs='+')
    parser.add_argument('--gebruik', nargs='+')
    args = parser.parse_args()
    taken = [
        (p, args.map, args.texturen, args.delen)
        for p in (voorbeelden() if args.voorbeelden else varianten())
        if (not args.ontwerp or p.ontwerp.naam in args.ontwerp)
        and (not args.streek or p.ontwerp.streek in args.streek)
        and (not args.gebruik or p.ontwerp.gebruik in args.gebruik)
    ]
    if not taken:
        parser.error('geen ontwerpen gevonden')
    with ProcessPoolExecutor(max_workers=args.processen) as pool:
        lijst = list(pool.map(exporteer, taken, chunksize=4))
    assert len(set(m['id'] for m in lijst)) == len(lijst)
    (args.map / 'catalogus.json').write_text(json.dumps(lijst, ensure_ascii=False, indent=1), 'utf-8')
    print(f"{len(lijst)} modellen uit {len({m['ontwerp'] for m in lijst})} ontwerpen")


if __name__ == '__main__':
    main()
