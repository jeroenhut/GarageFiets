// Eén lokaal golfveld voor WebGL en WebGPU. Alleen aanmaken bij een rit met een meer.
import * as T from 'three';

let field;
export function ripples() {
  if (field) return field;
  const size = 256;
  field = new T.DataTexture(ripplePixels(), size, size);
  field.wrapS = field.wrapT = T.RepeatWrapping;
  field.minFilter = T.LinearMipmapLinearFilter;
  field.magFilter = T.LinearFilter;
  field.generateMipmaps = true;
  field.needsUpdate = true;
  return field;
}

// R en G zijn de lokale hellingen van het oppervlak. B is de windsterkte
// over een groter gebied. Om de randen te laten aansluiten loopt de index rond.
export function ripplePixels() {
  const size = 256, mask = size - 1;
  let seed = 73917;
  function noise(cells) {
    const grid = new Float32Array(cells * cells);
    for (let i = 0; i < grid.length; i++) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      grid[i] = seed / 2147483648 - 1;
    }
    const at = (x, y) => grid[(y % cells) * cells + x % cells];
    const smooth = t => t * t * (3 - 2 * t);
    const layer = new Float32Array(size * size);
    for (let y = 0; y < size; y++) {
      const v = y * cells / size, j = Math.floor(v), b = smooth(v - j);
      for (let x = 0; x < size; x++) {
        const u = x * cells / size, i = Math.floor(u), a = smooth(u - i);
        const top = at(i, j) * (1 - a) + at(i + 1, j) * a;
        const bottom = at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a;
        layer[y * size + x] = top * (1 - b) + bottom * b;
      }
    }
    return layer;
  }
  const swell = noise(27), wave = noise(59), chop = noise(113), wind = noise(7);
  for (let i = 0; i < swell.length; i++) swell[i] += wave[i] * 0.62 + chop[i] * 0.32;
  const height = (x, y) => swell[(y & mask) * size + (x & mask)];
  const bytes = new Uint8ClampedArray(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = y * size + x;
      bytes[i * 4] = 127.5 + 144 * (height(x - 1, y) - height(x + 1, y));
      bytes[i * 4 + 1] = 127.5 + 144 * (height(x, y - 1) - height(x, y + 1));
      bytes[i * 4 + 2] = 127.5 + 115 * wind[i];
      bytes[i * 4 + 3] = 255;
    }
  }
  return new Uint8Array(bytes.buffer);
}
