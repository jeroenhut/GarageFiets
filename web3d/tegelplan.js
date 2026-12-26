// Welke stukken landschap moeten er zijn, en in welke volgorde? Eén lijst voor het laden én voor de balk 'Landschap laden'.
// Tot 15.9 telde de balk ook stukken achter je mee die nooit geladen werden, en bleef dan bijvoorbeeld op 6 van 8 staan.

/**
 * tegels: [{ id, x, z }] met de hoek van elke tegel; maat: zijde (m); hier: { x, z }; rij en kijk: richting [x, z];
 * voor: punten verderop op de route, van dichtbij naar ver.
 * Geeft [{ t, d }], dichtstbij eerst. d is de afstand waarop de tegel meetelt: minder dan het zicht = laden.
 */
export function tegelplan({ tegels, maat, hier, rij, kijk, voor }) {
  const afstand = (t, p) => Math.hypot(t.x + maat / 2 - p.x, t.z + maat / 2 - p.z) - maat * 0.7;
  const uit = tegels.map(t => {
    const direct = afstand(t, hier),
      dx = t.x + maat / 2 - hier.x,
      dz = t.z + maat / 2 - hier.z,
      L = Math.hypot(dx, dz) || 1,
      // achter je: zowel tegen de rijrichting in als buiten het beeld (bij opzij kijken blijft de kaart dus staan)
      achter = (dx * rij[0] + dz * rij[1]) / L < -0.25 && (dx * kijk[0] + dz * kijk[1]) / L < 0.1;
    let d = achter ? direct * 2.2 + 60 : direct;
    voor.forEach((p, i) => (d = Math.min(d, 60 + i * 90 + afstand(t, p))));
    return { t, d };
  });
  return uit.sort((a, b) => a.d - b.d);
}
/** Na hoeveel ms mag een mislukt stuk opnieuw? Eerst snel (een hapering), daarna rustiger (de NAS is echt weg). */
export const wachttijd = pogingen => Math.min(60, 3 * 2 ** Math.max(0, pogingen - 1)) * 1000;
/** Hoe ver is het laden? staat(id): 'ready', 'error' of iets anders. Een mislukt stuk telt als klaar, en apart. */
export function voortgang(plan, zicht, staat) {
  let klaar = 0,
    nodig = 0,
    mislukt = 0;
  for (const { t, d } of plan) {
    if (d >= zicht) break;
    nodig++;
    const s = staat(t.id);
    if (s === 'ready' || s === 'error') klaar++;
    if (s === 'error') mislukt++;
  }
  return { klaar, nodig, mislukt };
}
