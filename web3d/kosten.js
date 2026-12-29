// Wat kost elk onderdeel van het beeld op deze computer? (15.19, voor de controleronde)
// Teken steeds hetzelfde beeld zonder één onderdeel en kijk hoeveel sneller het klaar is. De klok loopt van het begin van de
// tekenopdracht tot de videokaart klaar is; de grens van 30 of 60 beelden en de verversing van het scherm tellen dus niet
// mee. De verschillen zijn betrouwbaarder dan de losse getallen, en ze tellen niet op tot het geheel.

/** Gemiddelde zonder de traagste: één hapering mag de meting niet bepalen. */
export function rustig(tijden) {
  const t = [...tijden].sort((a, b) => a - b).slice(0, Math.max(1, tijden.length - 1));
  return t.reduce((a, b) => a + b, 0) / t.length;
}
/**
 * teken: tekent één beeld en geeft de duur in ms. delen: [[naam, uit]]; uit() zet het onderdeel uit en geeft een functie die
 * het terugzet. Voor en na wordt het volledige beeld gemeten: wordt de laptop onderweg warm en trager, dan zie je dat.
 * Geeft { alles, na, zonder: [{ wat, ms, scheelt }] }, de grootste besparing eerst.
 */
export async function meetKosten(teken, delen, n = 12) {
  const meet = async () => {
    for (let i = 0; i < 3; i++) await teken(); // de eerste beelden na een wissel zijn altijd trager
    const t = [];
    for (let i = 0; i < n; i++) t.push(await teken());
    return +rustig(t).toFixed(1);
  };
  const alles = await meet(),
    zonder = [];
  for (const [wat, uit] of delen) {
    const terug = uit();
    try {
      const ms = await meet();
      zonder.push({ wat, ms });
    } finally {
      terug();
    }
  }
  const na = await meet(),
    heel = (alles + na) / 2;
  for (const z of zonder) z.scheelt = +(heel - z.ms).toFixed(1);
  return { alles, na, zonder: zonder.sort((a, b) => b.scheelt - a.scheelt) };
}
