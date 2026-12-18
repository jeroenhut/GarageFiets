"""Offline controle met een kunstmatige noord-zuidgradiënt en vlak hoogteraster."""
import json
import struct
import tempfile
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from tools import lario_horizon as horizon


def synthetic(cache, client, source, xs, ys):
    image = np.zeros((len(ys) * 256, len(xs) * 256, 3), dtype=np.uint8)
    if source == horizon.EOX:
        image[:] = np.linspace(20, 140, len(image))[:, None, None]
    else:
        image[:, :, 2] = 132  # Terrarium, 1024 m
    return image


def test_horizon():
    w = json.loads((horizon.config.ROOT / "domaso/world/world.json").read_bytes())
    with tempfile.TemporaryDirectory() as tmp, patch.object(horizon, "mosaic", synthetic):
        out = Path(tmp)
        horizon.build(w, out, out)
        im = cv2.imread(str(out / "lario.jpg"))
        assert im.shape == (1664, 1792, 3)
        assert im[0].mean() + 80 < im[-1].mean()
        glb = (out / "ridges.glb").read_bytes()
        magic, version, size, length = struct.unpack_from("<4sIII", glb)
        assert magic == b"glTF" and version == 2 and size == len(glb)
        doc = json.loads(glb[20:20 + length])
        prim = doc["meshes"][0]["primitives"][0]
        pos = doc["accessors"][prim["attributes"]["POSITION"]]
        assert pos["min"][0] == -21600 and pos["max"][2] == 21600
        assert abs(pos["max"][1] - (1024 - w["origin"]["ele"])) < 0.1
        assert 0 < doc["accessors"][prim["indices"]]["count"] < 6 * 240**2


if __name__ == "__main__":
    test_horizon()
    print("Berglaag OK")
