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
 * het terugzet. Voor en na wordt het volledige beeld gemeten. Wordt de laptop onderweg warm en trager, dan schuift de
 * vergelijking naar rato van de tijd mee; anders lijkt wat het eerst gemeten is het duurst. `achterstevoren` keert de volgorde
 * om, voor wat dan nog overblijft.
 * Geeft { alles, na, zonder: [{ wat, ms, scheelt }] }, de grootste besparing eerst.
 */
export async function meetKosten(teken, delen, n = 12, achterstevoren = false) {
  let klok = 0;
  const beeld = async () => {
    const ms = await teken();
    klok += ms;
    return ms;
  };
  const meet = async () => {
    for (let i = 0; i < 3; i++) await beeld(); // de eerste beelden na een wissel zijn altijd trager
    const t = [],
      van = klok;
    for (let i = 0; i < n; i++) t.push(await beeld());
    return { ms: rustig(t), op: (van + klok) / 2 };
  };
  const alles = await meet(),
    zonder = [];
  for (const [wat, uit] of achterstevoren ? [...delen].reverse() : delen) {
    const terug = uit();
    try {
      zonder.push({ wat, ...(await meet()) });
    } finally {
      terug();
    }
  }
  const na = await meet(),
    een = v => +v.toFixed(1),
    heel = op => alles.ms + ((na.ms - alles.ms) * (op - alles.op)) / (na.op - alles.op || 1);
  return {
    alles: een(alles.ms),
    na: een(na.ms),
    zonder: zonder
      .map(z => ({ wat: z.wat, ms: een(z.ms), scheelt: een(heel(z.op) - z.ms) }))
      .sort((a, b) => b.scheelt - a.scheelt),
  };
}
