import { solar, seasons } from '../web3d/daylight.js';
import assert from 'node:assert/strict';
for (const s of seasons)
  for (const lat of [38.26, 46.15, 47.29, 53.05]) {
    const pos = m => solar({ lat, lon: 9 }, m, s);
    const a = pos('ochtend'),
      b = pos('middag'),
      c = pos('avond');
    assert(a.dir[0] > 0 && c.dir[0] < 0 && b.elevation > a.elevation && a.elevation > c.elevation);
    for (const d of [a, b, c, pos('echt')]) assert(Math.abs(Math.hypot(...d.dir) - 1) < 1e-6);
  }
const utc = new Date('2026-06-21T11:00:00Z');
assert(
  solar({ lat: 46, lon: 3 }, 'echt', 'winter', utc).elevation <
    solar({ lat: 46, lon: 13 }, 'echt', 'winter', utc).elevation
);
console.log('64 sun positions and longitude OK');
