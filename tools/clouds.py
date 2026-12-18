"""Generate periodic, self-shaded cloud density for both renderers."""

import numpy as np
from pathlib import Path
from scipy.ndimage import map_coordinates, gaussian_filter
from PIL import Image


def atlas():
    size = 1024
    rng = np.random.default_rng(12891)
    coords = np.indices((size, size), dtype=float) / size

    def layer(n):
        return map_coordinates(rng.normal(size=(n, n)), coords * n, order=3, mode='grid-wrap')

    coords += np.stack([layer(6), layer(6)]) * 0.021
    base = layer(6) * 0.52 + layer(11) * 0.33 + layer(23) * 0.23
    for i in range(5):
        base += (0.67**i) * 0.16 * layer(38 * 2**i)
    opacity = np.clip((base + 0.22) * 1.24, 0, 1)
    opacity = opacity * opacity * (3 - 2 * opacity)
    relief = gaussian_filter(base, 6, mode='wrap')
    shade = np.clip(0.9 - 0.17 * relief + 0.31 * (relief - np.roll(relief, 12, axis=0)), 0.52, 1)
    return np.uint8(np.clip(np.stack([shade * 0.995, shade, shade * 0.9 + 0.10, opacity], axis=2), 0, 1) * 255)


if __name__ == '__main__':
    out = Path(__file__).resolve().parents[1] / 'web3d/packs/woodland/clouds.png'
    Image.fromarray(atlas()).save(out)
