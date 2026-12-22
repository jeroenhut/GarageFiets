"""Minimale glTF 2.0 binary (GLB) schrijver: meshes met posities, normalen, kleuren, uv en indices."""

from __future__ import annotations

import json
import struct

import numpy as np


def optimize_meshes(meshes):
    """Preserve hard edges, UV seams and per-face colours when indexing."""
    for m in meshes:
        p = np.asarray(m['pos'])
        if m.get('idx') is None and len(p) > 0:
            names = [a for a in ('pos', 'nrm', 'col', 'uv') if m.get(a) is not None]
            key = np.ascontiguousarray(np.column_stack([m[k] for k in names]), dtype='f4')
            _, keep, ind = np.unique(
                key.view('V' + str(key.strides[0])).ravel(), return_index=True, return_inverse=True
            )
            for k in names:
                m[k] = np.asarray(m[k])[keep]
            m['idx'] = ind.ravel()
        if m['name'] in ('terrain', 'roads', 'tracks', 'setts', 'pavement', 'shoulders', 'marks'):
            tri = m['idx'].reshape(-1, 3)
            a, b, c = np.asarray(m['pos'])[tri].transpose(1, 0, 2)
            flip = np.cross(b - a, c - a)[:, 1] < 0
            tri[flip] = tri[flip][:, [0, 2, 1]]
    return meshes


def write_glb(path, meshes: list[dict]):
    """meshes: [{name, pos (N,3), nrm (N,3), col (N,3) 0..1, uv (N,2) optioneel, idx (M,) optioneel}]"""
    buf = bytearray()
    views, accs, gl_meshes, nodes, mats = [], [], [], [], []

    def add(arr: np.ndarray, target: int | None, comp: int, typ: str, minmax=False, normalized=False):
        nonlocal buf
        while len(buf) % 4:
            buf += b"\0"
        data = arr.tobytes()
        v = {"buffer": 0, "byteOffset": len(buf), "byteLength": len(data)}
        if target:
            v["target"] = target
        views.append(v)
        buf += data
        a = {"bufferView": len(views) - 1, "componentType": comp, "count": int(arr.shape[0]), "type": typ}
        if normalized:
            a["normalized"] = True
        if minmax:
            a["min"] = arr.min(0).astype(float).tolist()
            a["max"] = arr.max(0).astype(float).tolist()
        accs.append(a)
        return len(accs) - 1

    for m in meshes:
        pos = np.ascontiguousarray(m["pos"], np.float32)
        if len(pos) == 0:
            continue
        attrs = {
            "POSITION": add(pos, 34962, 5126, "VEC3", minmax=True),
            "NORMAL": add(np.ascontiguousarray(m["nrm"], np.float32), 34962, 5126, "VEC3"),
        }
        col = np.clip(np.asarray(m["col"], np.float32) * 255 + 0.5, 0, 255).astype(np.uint8)
        col = np.concatenate([col, np.full((len(col), 1), 255, np.uint8)], 1)  # RGBA (uitlijning op 4 bytes)
        attrs["COLOR_0"] = add(np.ascontiguousarray(col), 34962, 5121, "VEC4", normalized=True)
        if m.get("uv") is not None:
            attrs["TEXCOORD_0"] = add(np.ascontiguousarray(m["uv"], np.float32), 34962, 5126, "VEC2")
        prim = {"attributes": attrs, "material": len(mats)}
        if m.get("idx") is not None:
            short = len(pos) <= 65535
            prim["indices"] = add(
                np.ascontiguousarray(m["idx"], np.uint16 if short else np.uint32).ravel(),
                34963,
                5123 if short else 5125,
                "SCALAR",
            )
        mats.append(
            {
                "name": m["name"],
                "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 0.9},
            }
        )
        gl_meshes.append({"name": m["name"], "primitives": [prim]})
        nodes.append({"name": m["name"], "mesh": len(gl_meshes) - 1})
    while len(buf) % 4:
        buf += b"\0"
    doc = {
        "asset": {"version": "2.0", "generator": "Garagefiets 3D"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": gl_meshes,
        "materials": mats,
        "accessors": accs,
        "bufferViews": views,
        "buffers": [{"byteLength": len(buf)}],
    }
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(buf)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(buf), 0x004E4942))
        f.write(bytes(buf))


def flat_normals(pos: np.ndarray) -> np.ndarray:
    """Normalen per driehoek voor niet-geïndexeerde geometrie (3 vertices per driehoek)."""
    p = pos.reshape(-1, 3, 3)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    return np.repeat(n, 3, axis=0).astype(np.float32)


def remap_points(img, px, py, interp=None, border=None):
    """cv2.remap voor losse punten, ook voor meer dan 32767 punten (OpenCV-grens per dimensie)."""
    import cv2

    px = np.asarray(px, np.float32).ravel()
    py = np.asarray(py, np.float32).ravel()
    n = len(px)
    if n == 0:
        return np.zeros((0,) + img.shape[2:], img.dtype)
    w = 4096
    rows = (n + w - 1) // w
    pad = rows * w - n
    mx = np.pad(px, (0, pad)).reshape(rows, w).astype(np.float32)
    my = np.pad(py, (0, pad)).reshape(rows, w).astype(np.float32)
    out = cv2.remap(
        img,
        mx,
        my,
        cv2.INTER_LINEAR if interp is None else interp,
        borderMode=cv2.BORDER_REPLICATE if border is None else border,
    )
    return out.reshape((rows * w,) + img.shape[2:])[:n]
