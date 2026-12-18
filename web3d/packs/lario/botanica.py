"""Generate branched, cutout foliage meshes, with an embedded procedural twig atlas."""

from .vorm import *
from .geometry import material
import cv2


def atlas():
    # One square is a leafy twig fan, plus a white texel block in the corner for bark.
    tex = np.full((512, 512, 4), [114, 148, 122, 0], np.uint8)

    def xy(x, y):
        return int(x), int(y)

    def leaf(x, y, t, k):
        h = rng.uniform(6, 15) * k
        w = h * rng.uniform(0.31, 0.67)
        f = np.array([cos(t), sin(t)]) * h
        q = np.array([-sin(t), cos(t)]) * w
        center = (x, y) + f * 0.34
        col = rng.uniform(0.46, 0.93) + 0.16 * (1 - y / 500)
        val = np.clip(np.array([220, 246, 244]) * col, 0, 255)
        c = tuple(int(i) for i in val) + (255,)
        cv2.fillConvexPoly(
            tex,
            np.asarray(
                [
                    center - f * 0.82,
                    center - q * 0.68 - f * 0.16,
                    center + f * 0.42 - q * 0.84,
                    center + f,
                    center + q * 0.7 + f * 0.24,
                    center + q * 0.76 - f * 0.34,
                ],
                np.int32,
            ),
            c,
        )
        if h > 13:
            cv2.line(tex, xy(x, y), xy(*(center + f * 0.64)), tuple(int(i * 0.77) for i in val) + (255,), 1)

    def twig(x, y, t, h, level):
        t += rng.uniform(-0.19, 0.19)
        x1 = x + h * cos(t)
        y1 = y + h * sin(t)
        if not (24 < x1 < 488 and 22 < y1 < 479):
            return
        cv2.line(tex, xy(x, y), xy(x1, y1), (74, 112, 154, 255), max(1, level))
        if level < 2:
            for i in range(6):
                tx = (i + 0.4) / 6
                leaf(x + tx * (x1 - x), y + tx * (y1 - y), t + (-1) ** i * rng.uniform(0.58, 1.52), 1.01)
        if level > 0:
            twig(x1, y1, t, h * 0.84, level - 1)
            for s in [-1, 1]:
                a = rng.uniform(0.36, 0.86)
                twig(
                    x + a * (x1 - x),
                    y + a * (y1 - y),
                    t + s * rng.uniform(0.46, 1.15),
                    h * rng.uniform(0.55, 0.93),
                    level - 1,
                )

    for t in [-0.98, 0.93, -0.33, 0.25]:
        twig(255, 468, t - 1.57, rng.uniform(100, 114), 4)
    tex[:, 0:3, 3] = 0
    tex[:, -3:, 3] = 0
    tex[:3, :, 3] = 0
    tex[-3:, :, 3] = 0
    tex[482:512, :30] = 255
    return cv2.imencode('.png', tex)[1].tobytes()


UV = []


def branch(a, b, r, s, n=6):
    a, b = np.array(a), np.array(b)
    ax = (b - a) / np.linalg.norm(b - a)
    q = np.cross(ax, [1, 0, 0])
    q /= np.linalg.norm(q)
    v = np.cross(ax, q)

    def pt(c, k, t):
        return c + k * (cos(t * 2 * pi / n) * q + sin(t * 2 * pi / n) * v)

    for i in range(n):
        co = ['8c7c65', '887963', '796d58', '94856f', '826e58', '756851', '998873'][i % 7]
        quad(co, pt(a, r, i), pt(a, r, i + 1), pt(b, s, i + 1), pt(b, s, i))
        UV.extend([(0.026, 0.97)] * 6)


def frond(a, b, w, col, spin=0):
    a, b = np.asarray(a), np.asarray(b)
    axis = b - a
    axis /= np.linalg.norm(axis)
    ref = np.array([0.041, 1.0, 0.026]) if abs(axis[1]) < 0.97 else np.array([1.0, 0.0, 0.0])
    q = np.cross(axis, ref)
    q /= np.linalg.norm(q)
    side = (q * cos(spin) + np.cross(q, axis) * sin(spin)) * w * 0.5
    k = len(V)
    # A gentle fold across the centre gives the leaf sprays volume.
    e = a + 0.14 * (b - a)
    aa = a - side
    bb = a + side
    cc = b + side
    dd = b - side
    tip = b + np.cross(side, axis) * 0.208
    for A, B, H, J, lo, hi in [(aa, e, tip, dd, 0.01, 0.5), (e, bb, cc, tip, 0.5, 0.99)]:
        quad(col, A, B, H, J)
        UV.extend([(lo, 0.938), (hi, 0.938), (hi, 0.006), (hi, 0.006), (lo, 0.006), (lo, 0.938)])
    # Ambient occlusion, darker at the centre of each branch fan.
    for i in (0, 1, 5, 6, 7, 11):
        C[k + i] = C[k + i] * 0.56


def finish(name, tex):
    p = np.asarray(V)
    n = flat_normals(p)
    t = np.array(UV)
    # Weld the shading normals at the branch rings without welding the UV seams.
    trunk = t[:, 1] > 0.95
    if trunk.any():
        _, idx = np.unique(p[trunk].round(5), axis=0, return_inverse=True)
        a = np.zeros((idx.max() + 1, 3))
        np.add.at(a, idx.ravel(), n[trunk])
        n[trunk] = (a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 0.00001))[idx.ravel()]
    # Soften shading across crossed sprays.
    mask = t[:, 1] < 0.945
    q = p[mask].copy()
    q[:, 1] = np.maximum(0.3, q[:, 1] - 0.42 * np.max(q[:, 1])) + 0.9
    n[mask] = q / np.linalg.norm(q, axis=1)[:, None]
    write_glb(D / (name + '.glb'), [dict(name=name, pos=p, col=np.array(C), uv=t, nrm=n)])
    material(D / (name + '.glb'), tex)
    manifest[name] = dict(m=np.ptp(p, axis=0).round(2).tolist(), triangles=len(p) // 3, alphaMask='Foglie.png')
    V.clear()
    C.clear()
    UV.clear()


def grow():
    tex = atlas()
    (D / 'Foglie.png').write_bytes(tex)
    # Spreading plane, pruned well above a cyclist's head.
    base = (0.205, 2.594, 0.018)
    branch((0, -0.55, 0), (0.098, 1.41, 0.016), 0.348, 0.252, 10)
    branch((0.098, 1.41, 0.016), base, 0.252, 0.233, 10)
    for i in range(9):
        t = i * 2.4
        a = np.array([1.13 * cos(t), 3.75 + i * 0.258, 1.08 * sin(t)])
        origin = np.array(base) + [0.017 * sin(t), -0.123 * (i % 3), 0.028 * cos(t)]
        brk = origin * 0.51 + a * 0.49 + [0.21 * cos(t + 0.9), -0.204, 0.19 * sin(t + 0.9)]
        branch(origin, brk, 0.122, 0.091, 7)
        branch(brk, a, 0.091, 0.068, 7)
        for k in range(3):
            ang = t + (k - 1) * 0.517
            r = 2.92 - 1.64 * (i / 8) ** 2 + rng.random() * 0.565
            b = np.array([r * cos(ang), 4.36 + i * 0.433 + rng.random() * 0.489, r * sin(ang)])
            joint = a * 0.46 + b * 0.54 + np.array([0.22 * cos(t * 4.12), 0.29 * sin(ang * 3.1), -0.12])
            branch(a, joint, 0.064, 0.043, 5)
            branch(joint, b, 0.043, 0.018, 5)
            for m in range(5):
                t1 = m * 2.4 + i * 1.3
                r1 = rng.uniform(1.25, 2.39)
                v = np.array([cos(t1) * r1, rng.uniform(-0.75, 1.44) + max(0, (6 - b[1]) * 0.26), sin(t1) * r1])
                frond(
                    b - (b - a) * 0.31,
                    b + v,
                    2.64,
                    ('93ae56', 'b2bb5c', '87ab49', '71944b', 'a4b64d')[(m + i) % 5],
                    m * 1.63 + i * 0.23,
                )
    finish('Platano', tex)
    branch((0, -0.7, 0), (0.03, 7.27, 0.09), 0.177, 0.057)
    for i in range(82):
        t = i * 2.4
        h = 1.5 + i * 0.094
        r = (1.34 - 0.82 * (i / 82) ** 1.9) * rng.uniform(0.61, 0.96)
        frond(
            (0.0, h - 0.51, 0.0),
            (r * cos(t), h + 1.31, r * sin(t)),
            1.46 * (1 - 0.45 * (i / 82) ** 4),
            ('497035', '567a42', '678d56', '466334')[i % 4],
            i * 0.261,
        )
    finish('CipressoLario', tex)
    for i in range(25):
        t = i * 2.38
        p = np.array([cos(t) * rng.uniform(0.24, 0.91), rng.uniform(0.49, 1.32), sin(t) * rng.uniform(0.27, 0.75)])
        frond((0, -0.18, 0.0), p, 0.929, ('63883c', '86a449', '597c41')[i % 3], i * 0.831)
        if i % 2:
            for k in range(4):
                x, y, z = p + 0.093 * np.array([cos(k * 2), sin(k * 2), cos(k * 3)])
                for j in range(5):

                    def pt(a):
                        return (x + 0.071 * cos(a * 1.2566), y + 0.074 * sin(a * 1.2566), z + 0.033 * sin(a * 2))

                    tri(['cb204d', 'fb728a', 'fc567f'][j % 3], pt(j), pt(j + 1), (x, y, z - 0.032))
                    UV.extend([(0.026, 0.97)] * 3)
    finish('Oleandro', tex)
