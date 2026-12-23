// Openingsvlucht (15.4): de camera begint hoog boven de streek, draait om je heen terwijl hij zakt, en eindigt precies op de
// gewone plek achter de fietser. Alleen rekenwerk, geen three.js: world3d.js zet de camera neer.
const zacht = u => u * u * u * (u * (u * 6 - 15) + 10),
  klem = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)),
  meng = (a, b, t) => a + (b - a) * t;

export const DUUR = 9.5; // s
const VER = 430, // m van de fietser bij het begin
  HOOG = 0.36; // hoogte per meter afstand (ruim 150 m bij het begin)

/**
 * u: 0 (begin) tot 1 (achter de fietser).
 * ik: {x, y, z} van de fietser, want en look: waar de gewone camera nu zou staan en heen kijkt, land: het punt in de verte
 * waar de vlucht mee begint. kant: 1 of -1, om welke kant heen gedraaid wordt.
 */
export function baan(u, ik, want, look, land, kant = 1) {
  u = klem(u);
  const s = zacht(u),
    dx = want.x - ik.x,
    dz = want.z - ik.z,
    eind = Math.max(1.5, Math.hypot(dx, dz)),
    hoek = Math.atan2(dz, dx),
    // de afstand krimpt steeds met hetzelfde deel: dan voelt de snelheid gelijkmatig
    r = eind * Math.exp(Math.log(VER / eind) * (1 - s)),
    a = hoek + kant * 2.5 * (1 - zacht(klem(u / 0.86))),
    af = zacht(klem((u - 0.72) / 0.28)),
    top = ik.y + r * meng(HOOG, 0.5, klem(1 - r / VER)),
    k = zacht(klem((u - 0.12) / 0.7));
  return {
    x: meng(ik.x + Math.cos(a) * r, want.x, af ** 3),
    y: meng(top, want.y, af),
    z: meng(ik.z + Math.sin(a) * r, want.z, af ** 3),
    kx: meng(land.x, look.x, k),
    ky: meng(land.y, look.y, k),
    kz: meng(land.z, look.z, k),
  };
}
