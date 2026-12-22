// Lagen: in welke schaduwvakken hoort iets thuis? Elk voorwerp dat schaduw geeft, werd vier keer per beeld getekend,
// één keer per vak (beeld.js), ook als het daar niets te zoeken had. three.js slaat een voorwerp over als zijn laag niet
// bij de camera hoort; elk schaduwvak heeft zijn eigen camera.
//   laag 0     gebouwen, bomen: alle vakken
//   NABIJ      de fietser: alleen de twee vakken om je heen (tot 52 m)
//   MIDDEN     auto's, mensen, straatmeubilair: niet in het verste vak (150 tot 420 m), daar zijn ze kleiner dan een stip
//   VAK + i    alleen in schaduwvak i, nooit in beeld (nabijebomen.js)
export const NABIJ = 10,
  MIDDEN = 12,
  VAK = 20;
export function kijker(camera) {
  camera.layers.enable(NABIJ);
  camera.layers.enable(MIDDEN);
}
export function schaduwvak(camera, i, aantal) {
  camera.layers.set(0);
  camera.layers.enable(VAK + i);
  if (i < 2) camera.layers.enable(NABIJ);
  if (i < aantal - 1) camera.layers.enable(MIDDEN);
}
export function opLaag(o, laag) {
  o.traverse(q => q.layers.set(laag));
}
