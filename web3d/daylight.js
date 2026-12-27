// North is -Z, east is +X. Approximate solar coordinates in the local tangent plane.
export const seasons = ['lente', 'zomer', 'herfst', 'winter'];
export function seasonSetting() {
  const name = localStorage.getItem('gf3d.season');
  return seasons.includes(name) ? name : 'zomer';
}
const rad = Math.PI / 180,
  bound = (x, min, max) => Math.max(min, Math.min(max, x));
/**
 * Stand van de zon voor een plek, jaargetijde en gekozen licht. `echt` volgt de klok; de andere standen zijn een
 * deel van de daglengte, zodat ook een winterdag een avond heeft.
 */
export function solar(origin, mode, season = 'zomer', now = new Date()) {
  const lat = bound(origin?.lat ?? 48, -89, 89) * rad,
    lon = origin?.lon ?? 8;
  const live = mode === 'echt';
  const day = live
    ? 1 + Math.floor((now - Date.UTC(now.getUTCFullYear(), 0, 1)) / 86400000)
    : ({ lente: 105, zomer: 182, herfst: 282, winter: 20 }[season] ?? 182);
  const b = ((day - 81) * 2 * Math.PI) / 365;
  const decl = 23.44 * rad * Math.sin(b);
  const eq = 9.87 * Math.sin(2 * b) - 7.53 * Math.cos(b) - 1.5 * Math.sin(b);
  const half = Math.acos(bound(-Math.tan(lat) * Math.tan(decl), -1, 1));
  // Presets follow a fraction of daylight, so late autumn still has an evening.
  // 'laat' = late middag met lage zon: altijd rond 19 graden hoog, in de winter naar verhouding lager (docs/STIJL.md)
  const top = 90 - Math.abs(lat - decl) / rad,
    hoog = Math.min(19, 0.62 * top) * rad;
  const laat = Math.acos(
    bound((Math.sin(hoog) - Math.sin(lat) * Math.sin(decl)) / (Math.cos(lat) * Math.cos(decl)), -1, 1)
  );
  const ha = live
    ? (now.getUTCHours() + now.getUTCMinutes() / 60 + eq / 60 + lon / 15 - 12) * 15 * rad
    : mode === 'laat'
      ? laat
      : half * ({ ochtend: -0.68, middag: 0.204, avond: 0.875 }[mode] ?? 0.204);
  const east = -Math.cos(decl) * Math.sin(ha);
  const south = Math.sin(lat) * Math.cos(decl) * Math.cos(ha) - Math.cos(lat) * Math.sin(decl);
  const elevation =
    Math.asin(bound(Math.sin(lat) * Math.sin(decl) + Math.cos(lat) * Math.cos(decl) * Math.cos(ha), -1, 1)) / rad;
  const heading = Math.atan2(east, south);
  const y = Math.max(4, elevation) * rad;
  return {
    elevation,
    dir: [Math.sin(heading) * Math.cos(y), Math.sin(y), Math.cos(heading) * Math.cos(y)],
    low: bound((36 - elevation) / 30, 0, 1),
    night: bound(-elevation / 8, 0, 1),
  };
}
