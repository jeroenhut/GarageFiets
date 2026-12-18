"""Generate two fitted rider meshes from the bundled REZVIVO rig.
Preserve weights, facial textures, clothing material boundaries and PSD channels.
Run from the program directory with python -m tools.athletes.
"""

from pathlib import Path
import struct, json
import numpy as np
from web3d.packs.lario.geometry import read

P = Path('web3d/packs/rider')


def build(female):
    g, bin0 = read(P / 'rider.glb')
    data = bytearray(bin0)
    changed = set()
    for mesh in g['meshes']:
        for p in mesh['primitives']:
            if mesh["name"].startswith(("Hands", "Fingerless")):
                # The hand carries the glove. Remap legacy forearm twist
                # influences so that the wrist can follow a rotated brake hood.
                a = g["accessors"][p["attributes"]["JOINTS_0"]]
                v = g["bufferViews"][a["bufferView"]]
                assert a["componentType"] == 5121
                ids = np.ndarray(
                    (a["count"], 4),
                    "u1",
                    buffer=data,
                    offset=v.get("byteOffset", 0) + a.get("byteOffset", 0),
                    strides=(v.get("byteStride", 4), 1),
                )
                names = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]]
                for i, name in enumerate(names):
                    if "ForearmTwist" in name:
                        ids[ids == i] = names.index(name[:2] + "Hand")
            idx = p['attributes']['POSITION']
            if idx in changed:
                continue
            changed.add(idx)
            a = g['accessors'][idx]
            v = g['bufferViews'][a['bufferView']]
            pts = np.ndarray(
                (a['count'], 3),
                '<f4',
                buffer=data,
                offset=v.get('byteOffset', 0) + a.get('byteOffset', 0),
                strides=(v.get('byteStride', 12), 4),
            )
            x, y, z = pts.T.copy()
            ax = abs(x)

            def G(t, r):
                return np.exp(-np.square(t / r))

            torso = G(ax, 0.205)
            waist = G(y - 1.078, 0.115) * torso
            hip = G(y - 0.887, 0.101)
            shoulders = G(y - 1.325, 0.103) * G(ax - 0.152, 0.13)
            neck = G(y - 1.431, 0.065)
            jaw = G(y - 1.49, 0.044)
            thigh = G(y - 0.704, 0.149)
            calf = G(y - 0.412, 0.088)
            # Apply identical continuous fields to garments, skin, seams and logos.
            if female:
                pts[:, 0] = x * (1 + 0.102 * hip - 0.112 * waist - 0.075 * shoulders - 0.10 * neck - 0.105 * jaw)
                pts[:, 2] = z * (1 + 0.102 * hip - 0.108 * waist - 0.051 * jaw - 0.035 * thigh - 0.052 * calf)
                pts[:, 2] += 0.043 * G(y - 1.204, 0.078) * G(ax - 0.063, 0.062) * np.clip((z + 0.012) / 0.08, 0, 1)
                pts[:, 1] += 0.004 * G(y - 1.465, 0.036) * torso
                pts[:, 2] -= 0.003 * G(y - 1.515, 0.016) * G(x, 0.014) * np.clip(z / 0.07, 0, 1)
                pts[:, 0] += x * 0.035 * G(y - 1.517, 0.018) * G(ax - 0.04, 0.02)
            else:
                pts[:, 0] = x * (
                    1
                    + 0.114 * shoulders
                    - 0.044 * waist
                    + 0.083 * jaw
                    + 0.045 * neck
                    + 0.04 * G(y - 1.231, 0.085) * torso
                )
                pts[:, 2] = z * (1 + 0.07 * shoulders + 0.064 * thigh + 0.083 * calf + 0.04 * neck)
                pts[:, 0] += (x - np.sign(x) * 0.116) * (0.078 * thigh + 0.081 * calf)
            a.update(min=pts.min(0).tolist(), max=pts.max(0).tolist())
    g['asset']['generator'] = 'Garagefiets 12.6 / REZVIVO rig'
    g['asset']['copyright'] = 'Adapted from supplied REZVIVO rider (GPL-3.0)'
    j = json.dumps(g, separators=(',', ':')).encode()
    j += b' ' * (-len(j) % 4)
    (P / ('Fenna.glb' if female else 'Floris.glb')).write_bytes(
        struct.pack('<4sIIII', b'glTF', 2, len(data) + len(j) + 28, len(j), 0x4E4F534A)
        + j
        + struct.pack('<II', len(data), 0x004E4942)
        + data
    )


if __name__ == '__main__':
    build(False)
    build(True)
