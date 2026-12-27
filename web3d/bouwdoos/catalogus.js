// De catalogus van de bouwdoos: elk model met zijn bouwer en de regel waar het hoort te staan. Vraag een model op met
// `maak(id)`.
// Een nieuw model meld je aan met `reg` in het bestand van zijn soort (straat.js, erf.js, ...). Zie docs/BOUWDOOS.md.
import { Bouw } from './vorm.js';
import { bomen } from './bomen.js';
import { erf } from './erf.js';
import { straat } from './straat.js';
import { voertuigen } from './voertuig.js';
import { fietsen, bewegend } from './fiets.js';
import { buurt } from './buurt.js';
import { land } from './land.js';
export { tenue } from './fiets.js';

const regels = {
  markt: 'Op de bestaande marktkraampositie, met de toonbank naar het looppad. Bewaar de doorgang tussen twee rijen.',
  winkelstoep: 'Alleen op de plaats van een bestaande bloemenstal, zonder de vrije stoep te verkleinen.',
  erfgrens:
    'Lijnmodule van 2 m. Schaal alleen langs X, houd de toegang tot de woning vrij. Gebruik de poort alleen als toegang.',
  beplanting: 'Tuin of erf, op vlakke grond naast het voetpad. Houd de entree vrij.',
  terras: 'Verhard terras of achtertuin met voldoende vrije diepte. Een terras met gasten heeft voorrang.',
  boom: 'Expliciet herkende boomsoort of passende vruchtboom op een erf. Blad en vruchten volgen het seizoen.',
  achtertuin: 'Aan de achterzijde van een woning, voldoende afstand tot zijwegen en andere gebouwen.',
  lantaarn: 'Op een bestaande lichtmastpositie, arm naar de weg. Kies per straatvak dezelfde familie.',
  verkeersbord: 'Alleen op een waargenomen positie met passend type. Behoud bestaande snelheidswaarden.',
  zitplek: 'Bestaande banklocatie. Park, stadsplein, kade of rustpunt.',
  voorziening: 'Bij het betreffende kaartobject. Plaats geen laadpunt, automaat of drinkwaterpunt op basis van toeval.',
  caravan: 'Camping of standplaats, dissel in de lengteas. Reserveer ruimte naast de luifel.',
  trekker: 'Landbouwbedrijf, stal of erf. Groot gereedschap uitsluitend op een ruim erf.',
  aanhanger: 'Landbouwbedrijf of stal. Statisch op het erf, los van het rijdende verkeer.',
  landschap: 'Alleen overeenkomstig grondgebruik of objecttype. Gebruik de perceelrichting.',
  akker: 'Voren op braakgrond of ruggen bij wortelgewassen. Volg het terrein en de perceelrichting.',
  fiets: 'Fietsparkeren, huis of café. Zonder rijder.',
  fietser: 'Tegemoetkomer met dezelfde trapassen als leven.js. Lange kleding bij winter of herfst.',
};
const tabel = new Map();
function reg(groep, id, standaard, bouwer) {
  if (!regels[groep] || tabel.has(id)) throw Error(id);
  tabel.set(id, { groep, id, standaard: Object.freeze(standaard), gebruik: regels[groep], bouwer });
}
for (const vul of [erf, straat, voertuigen, land, bomen, fietsen, buurt]) vul(reg);
export const catalogus = [...tabel.values()].map(({ bouwer, ...r }) => Object.freeze(r));
export const recept = id => tabel.get(id);
// Bijvoorbeeld maak('rijder_dijk_lang',{fiets:'gravel',kleding:'kust',bagage:'rol'}).
export function maak(id, keuzes = {}, klein = false, los = false) {
  const r = tabel.get(id);
  if (!r) throw Error('Onbekend onderdeel ' + id);
  const o = { ...r.standaard, ...keuzes };
  if (r.groep === 'fietser') return bewegend(o, klein, los);
  const b = new Bouw(klein);
  r.bouwer(b, o);
  return b.samen(los);
}
