"""Generate periodic normal, cavity and roughness maps for the local texture pack."""

from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter
from PIL import Image

root = Path(__file__).resolve().parents[1] / 'web3d/packs/woodland'
rng = np.random.default_rng(1289)
n = 768
p = np.indices((n, n)) / n


def noise(n, m=None):
    v = map_coordinates(
        rng.normal(size=(n, m or n)), p * np.array([n, m or n])[:, None, None], mode='grid-wrap', order=3
    )
    return v / v.std()


def write(name, a):
    Image.fromarray(np.uint8(np.clip(a, 0, 255))).save(root / (name + '.png'))


def surface(name, h, strength, rough):
    dy, dx = [(np.roll(h, 1, i) - np.roll(h, -1, i)) * strength for i in [0, 1]]
    v = np.stack([dx, -dy, np.ones_like(h)], axis=-1)
    write(name + '-normal', 127.5 + 127.5 * v / np.linalg.norm(v, axis=-1, keepdims=True))
    write(name + '-rough', rough)
    write(name + '-height', 128 + 36 * (h - h.mean()) / h.std())


if __name__ == '__main__':
    stone = noise(7, 13) + 0.58 * noise(22, 37) + 0.36 * noise(55, 80)
    grain = noise(320)
    grit = gaussian_filter(np.clip(grain, -1.2, 1.3), 0.65, mode='wrap')
    aggregate = grit * 0.6 + 0.34 * noise(120) + 0.15 * noise(30)
    surface('asphalt', aggregate, 0.41, 208 + 11 * aggregate + 9 * noise(18) + 7 * noise(4))
    fracture = abs(stone + 0.14 * noise(92))
    ledge = stone + 0.34 * grain + 0.36 * noise(64) - 0.85 * np.exp(-fracture * 13)
    surface('rock', ledge, 0.58, 207 + 9 * ledge + 13 * noise(27))
    soil = grit + 0.29 * noise(16) + 0.3 * noise(62)
    surface('soil', soil, 0.39, 219 + 14 * soil + 12 * noise(7))
