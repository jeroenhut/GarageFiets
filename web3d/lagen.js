// Lagen: in welke schaduwvakken hoort iets thuis? Elk voorwerp dat schaduw geeft, werd vier keer per beeld getekend,
// één keer per vak (beeld.js), ook als het daar niets te zoeken had. three.js slaat een voorwerp over als zijn laag niet
// bij de camera hoort; elk schaduwvak heeft zijn eigen camera.
//   laag 0     gebouwen, bomen: alle vakken
//   NABIJ      de fietser: alleen vakken die binnen 40 m beginnen
//   MIDDEN     auto's, mensen, straatmeubilair: niet in een vak dat pas op 150 m begint, daar zijn ze kleiner dan een stip
//   VAK + i    alleen in schaduwvak i, nooit in beeld (nabijebomen.js)
export const NABIJ = 10,
  MIDDEN = 12,
  VAK = 20,
  VER_VAK = 150; // m; vanaf hier staat alleen nog wat groot is in de schaduwkaart
export function kijker(camera) {
  camera.layers.enable(NABIJ);
  camera.layers.enable(MIDDEN);
}
/** Zet de lagen van schaduwvak i, dat op `begin` meter van de camera begint. */
export function schaduwvak(camera, i, begin) {
  camera.layers.set(0);
  camera.layers.enable(VAK + i);
  if (begin < 40) camera.layers.enable(NABIJ);
  if (begin < VER_VAK) camera.layers.enable(MIDDEN);
}
export function opLaag(o, laag) {
  o.traverse(q => q.layers.set(laag));
}
