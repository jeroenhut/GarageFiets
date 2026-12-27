// Modellen uit hetzelfde pakket brengen elk hun eigen kopie van dezelfde plaatjes mee ('Leaves' zat zes keer in het
// geheugen van de videokaart, 5,6 MB per stuk). Hier houden we er één per pakket en gooien de rest weg.
const gedeeld = new Map();
/** Vervangt dubbele plaatjes in een materiaal door één gedeeld plaatje uit hetzelfde pakket. */
export function deelTexturen(pakket, materiaal) {
  for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'alphaMap']) {
    const t = materiaal[k];
    if (!t?.name || !t.image) continue; // zonder naam is niet te zien of het hetzelfde plaatje is
    const id = [pakket, k, t.name, t.image.width, t.image.height, t.wrapS, t.wrapT, t.flipY, t.repeat?.x].join();
    const al = gedeeld.get(id);
    if (!al) gedeeld.set(id, t);
    else if (al !== t) {
      materiaal[k] = al;
      t.dispose();
    }
  }
  return materiaal;
}
