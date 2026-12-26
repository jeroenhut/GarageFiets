// Waar ligt de weg? Gras, bloemen, struiken, borden en verkeer vragen dat per strook duizenden keren. De route zit daarom
// in vakken van 10 m. Sinds 15.10 is het vaknummer een getal in plaats van tekst: dat zoekt bijna drie keer zo snel en
// geeft hetzelfde antwoord. Het masker van de zijwegen (wegmasker.js) gebruikt dezelfde nummering.

/** Eén getal voor vak (i, j), beide geheel. Uniek zolang j tussen -524288 en 524287 ligt: ruim 5.000 km bij vakken van 10 m. */
export const celSleutel = (i, j) => i * 1048576 + j;

const VAK = 10;
/**
 * route: { step, x, z }; breed(d): wegbreedte op afstand d (m); overslaan: punten die een tweede keer over dezelfde weg gaan.
 * Alleen maken als de hele wereld wisselt: het wegennet verandert tijdens een rit niet.
 */
export function maakWegindex(route, breed, overslaan) {
  const vakken = new Map(),
    n = route.x.length,
    half = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    if (overslaan?.[i]) continue;
    half[i] = breed(i * route.step) / 2;
    const k = celSleutel(Math.floor(route.x[i] / VAK), Math.floor(route.z[i] / VAK));
    const lijst = vakken.get(k);
    if (lijst) lijst.push(i);
    else vakken.set(k, [i]);
  }
  /** Ligt (x, z) op de weg of binnen marge ervan? Met `d` telt het stuk van 40 m rond die afstand niet mee. */
  return function raakt(x, z, marge, d = null) {
    const cx = Math.floor(x / VAK),
      cz = Math.floor(z / VAK);
    for (let a = -2; a <= 2; a++)
      for (let b = -2; b <= 2; b++) {
        const lijst = vakken.get(celSleutel(cx + a, cz + b));
        if (!lijst) continue;
        for (const i of lijst) {
          if (d !== null && Math.abs(i * route.step - d) < 40) continue;
          const w = half[i] + marge,
            dx = x - route.x[i],
            dz = z - route.z[i];
          if (dx * dx + dz * dz < w * w) return true;
        }
      }
    return false;
  };
}
