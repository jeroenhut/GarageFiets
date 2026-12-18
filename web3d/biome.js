// OSM species are authoritative. Infer unknown vegetation at local altitude.
const zones = {
  alpine: [
    ['beech', 'birch', 'beech'],
    ['spruce', 'fir', 'spruce'],
  ],
  north: [
    ['birch', 'birch', 'poplar'],
    ['spruce', 'pine', 'spruce'],
  ],
  south: [
    ['olive', 'oak', 'olive', 'plane'],
    ['pine', 'cypress', 'pine'],
  ],
  lake: [
    ['plane', 'oak', 'beech'],
    ['pine', 'fir', 'cypress'],
  ],
  coast: [
    ['oak', 'birch', 'poplar'],
    ['pine', 'pine', 'spruce'],
  ],
  central: [
    ['oak', 'beech', 'birch', 'poplar'],
    ['pine', 'spruce'],
  ],
};
export function regionFor(w, relative = 0) {
  const style = (w.europa?.styles || []).join(' ');
  const height = (w.origin?.ele ?? 0) + relative;
  if (height >= 1100 || (/Alpen|hoogland/i.test(style) && (w.europa.styles.length === 1 || height >= 720)))
    return 'alpine';
  if (w.lario) return 'lake';
  if (/Scandin|Baltisch|Noord-Europa/i.test(style)) return 'north';
  if (/Iberisch|Middellandse Zee|Adriatische|Egeïsche|Mediter|Zuid-Itali/i.test(style) || w.origin?.lat < 43)
    return 'south';
  if (/Noordzeekust|Atlantisch|Britse/i.test(style)) return 'coast';
  return 'central';
}
export const mixFor = (w, y = 0) => zones[regionFor(w, y)];
