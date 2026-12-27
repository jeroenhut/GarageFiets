// Winkelpuien en ingangen (13.0). De bouwer schrijft per gevel één regel `pui` in de tegel (app3d/functies.py):
//   [x, y, z, hoek, breedte, hoogte begane grond, soort, naam, taal, hoogte van het gebouw]
// Hier wordt daar een etalage, deur, opschrift, luifel en uithangbord van gemaakt. Alles is getekend met code: geen
// logo's of huisstijlen van bestaande winkels, alleen de naam uit OpenStreetMap in gewone letters.
// Een nieuwe soort: regel bij SOORT, een pictogram bij PICTO en eventueel een inrichting bij ETALAGE.
import * as T from 'three';

// k: kozijn, b: bord, l: letters, e: etalage, doek: luifelkleuren, vorm: pui (standaard) | groot | ingang | poort
const SOORT = {
  bakker: { k: '#5b3a22', b: '#f3e3c3', l: '#5b3a22', e: 'brood', doek: ['#b9793a', '#f6ead2'], f: 'serif' },
  chocolade: { k: '#3c2317', b: '#3c2317', l: '#f0d9b0', e: 'bonbons', doek: ['#5a3422', '#5a3422'], f: 'serif' },
  slager: { k: '#efe9e2', b: '#a3202a', l: '#ffffff', e: 'vlees', doek: ['#b3242e', '#f7f3ee'] },
  groente: { k: '#2f6a35', b: '#2f6a35', l: '#fdf6dd', e: 'groente', doek: ['#3f8a3f', '#f5f2e4'] },
  supermarkt: { k: '#3d4a52', b: '#1f6fae', l: '#ffffff', e: 'super', vorm: 'groot' },
  kaas: { k: '#8a5c1c', b: '#f0b92d', l: '#4b2f0c', e: 'kaas', doek: ['#e6ab22', '#fbf1d3'], f: 'serif' },
  vis: { k: '#dfe9ee', b: '#13567e', l: '#ffffff', e: 'vis', doek: ['#1c6c9c', '#f2f7f9'] },
  slijter: { k: '#2a1d1d', b: '#4a1522', l: '#e9cf9c', e: 'flessen', f: 'serif' },
  drogist: { k: '#e9edf0', b: '#c5447a', l: '#ffffff', e: 'flacons' },
  apotheek: { k: '#e8efec', b: '#ffffff', l: '#15803d', e: 'medicijnen' },
  bloemen: { k: '#3e5e4a', b: '#f7efe8', l: '#b03a6a', e: 'bloemen', doek: ['#7fae86', '#f6f4ea'], f: 'serif' },
  boeken: { k: '#22384f', b: '#22384f', l: '#f2e6c8', e: 'boeken', f: 'serif' },
  kleding: { k: '#1f1f22', b: '#f2f0ec', l: '#1f1f22', e: 'kleding' },
  schoenen: { k: '#4a3b30', b: '#6c4f3a', l: '#ffffff', e: 'schoenen' },
  kapper: { k: '#202326', b: '#202326', l: '#f5f5f3', e: 'kapper' },
  fiets: { k: '#24333d', b: '#e2701e', l: '#ffffff', e: 'fietsen' },
  bouwmarkt: { k: '#3a3f42', b: '#e08a1e', l: '#23272a', e: 'verf', vorm: 'groot' },
  elektronica: { k: '#20262c', b: '#22496f', l: '#ffffff', e: 'schermen' },
  opticien: { k: '#e6ebee', b: '#0f6d78', l: '#ffffff', e: 'brillen' },
  juwelier: { k: '#1a1a1d', b: '#15161a', l: '#d9b665', e: 'sieraden', f: 'serif' },
  speelgoed: { k: '#d6452f', b: '#f7c331', l: '#c22f2a', e: 'speelgoed', doek: ['#e2543a', '#f9d55a'] },
  meubels: { k: '#54483d', b: '#e9e2d6', l: '#54483d', e: 'meubels' },
  kado: { k: '#7a4a6d', b: '#f4e4ee', l: '#7a3a66', e: 'kado', f: 'serif' },
  dier: { k: '#3f5a36', b: '#5d8a3a', l: '#ffffff', e: 'dieren' },
  winkel: { k: '#3c4850', b: '#e7e3d9', l: '#2b3338', e: 'super' },
  garage: { k: '#4a5157', b: '#c7402c', l: '#ffffff', e: 'auto', vorm: 'groot' },
  werkplaats: { k: '#5a4a38', b: '#6a5236', l: '#ffffff', e: 'verf' },
  cafe: { k: '#3a2415', b: '#1f3b2c', l: '#ecd49a', e: 'cafe', doek: ['#1f4a34', '#1f4a34'], f: 'serif' },
  restaurant: { k: '#2c2320', b: '#5a1f24', l: '#f1deb8', e: 'restaurant', doek: ['#7a2a2e', '#7a2a2e'], f: 'serif' },
  snackbar: { k: '#d9dcdd', b: '#e33f2b', l: '#ffe36b', e: 'balie' },
  ijssalon: { k: '#f3e8ea', b: '#f6b9c9', l: '#8c3350', e: 'ijs', doek: ['#f19ab2', '#fff6f2'] },
  bank: { k: '#2b3f52', b: '#2b3f52', l: '#ffffff', e: 'kantoor' },
  post: { k: '#6b5a2a', b: '#e9862a', l: '#ffffff', e: 'balie' },
  dokter: { k: '#e4ebee', b: '#eef4f6', l: '#22607c', e: 'wacht' },
  dierenarts: { k: '#dfe9e2', b: '#e9f3ec', l: '#2f6b4c', e: 'wacht' },
  school: {
    k: '#f0b52c',
    b: '#ffffff',
    l: '#1d4f7c',
    e: 'klas',
    vorm: 'ingang',
    blok: ['#e2543a', '#f0b52c', '#3b8fc4', '#58a55c'],
  },
  kinderopvang: {
    k: '#58a55c',
    b: '#fff5d6',
    l: '#c5533a',
    e: 'klas',
    vorm: 'ingang',
    blok: ['#f08a3c', '#58a55c', '#f3cf47', '#7bb7de'],
  },
  ziekenhuis: { k: '#dfe7ea', b: '#ffffff', l: '#1c5d86', e: 'wacht', vorm: 'ingang' },
  zorg: { k: '#d9dfd6', b: '#f4f6ee', l: '#4b6f4b', e: 'wacht', vorm: 'ingang' },
  politie: { k: '#e8ecf2', b: '#1c3f7c', l: '#ffffff', e: 'balie', vorm: 'ingang' },
  brandweer: { k: '#e9e7e2', b: '#f7f5f0', l: '#b3241c', vorm: 'poort' },
  gemeentehuis: { k: '#4c3a2a', b: '#f3ede0', l: '#3b2e22', e: 'kantoor', vorm: 'ingang', klok: true, f: 'serif' },
  station: { k: '#2c4a63', b: '#1d3f7a', l: '#ffffff', e: 'wacht', vorm: 'ingang', klok: true },
  bibliotheek: { k: '#38454f', b: '#eceae3', l: '#a33a2a', e: 'boeken', vorm: 'ingang' },
  museum: { k: '#33302c', b: '#26231f', l: '#e9dfca', e: 'museum', vorm: 'ingang', f: 'serif' },
  theater: { k: '#3a1a20', b: '#7a1a26', l: '#f6dc9a', e: 'museum', vorm: 'ingang', f: 'serif' },
  dorpshuis: { k: '#6b4a30', b: '#f1e8d4', l: '#5a3c25', e: 'cafe', vorm: 'ingang' },
  sporthal: { k: '#34434d', b: '#e4e8ea', l: '#1e6a94', e: 'sport', vorm: 'ingang' },
  hotel: { k: '#3a2f25', b: '#2a2f3a', l: '#e6cc8f', e: 'restaurant', vorm: 'ingang', f: 'serif' },
  kantoor: { k: '#59646b', b: '#e8ebec', l: '#364149', e: 'kantoor', vorm: 'ingang' },
  tankstation: { k: '#3d4a52', b: '#1f7a4a', l: '#ffffff', e: 'super' },
};
// opschrift als OSM geen naam geeft
const WOORD = {
  nl: 'bakker:Bakkerij slager:Slagerij groente:Groente & Fruit supermarkt:Supermarkt kaas:Kaaswinkel vis:Vishandel slijter:Slijterij drogist:Drogisterij apotheek:Apotheek bloemen:Bloemen boeken:Boekhandel kleding:Mode schoenen:Schoenen kapper:Kapper fiets:Fietsen bouwmarkt:Bouwmarkt elektronica:Elektronica opticien:Opticien juwelier:Juwelier speelgoed:Speelgoed meubels:Wonen kado:Cadeaus dier:Dierenwinkel winkel:Winkel garage:Garage cafe:Café restaurant:Restaurant snackbar:Cafetaria ijssalon:IJssalon bank:Bank post:Postkantoor dokter:Huisarts dierenarts:Dierenarts school:School kinderopvang:Kinderopvang ziekenhuis:Ziekenhuis zorg:Woonzorgcentrum politie:Politie brandweer:Brandweer gemeentehuis:Gemeentehuis station:Station bibliotheek:Bibliotheek museum:Museum theater:Theater dorpshuis:Dorpshuis sporthal:Sporthal hotel:Hotel kantoor:Kantoor tankstation:Tankstation chocolade:Bonbons werkplaats:Werkplaats',
  de: 'bakker:Bäckerei slager:Metzgerei groente:Obst & Gemüse supermarkt:Supermarkt kaas:Käse vis:Fisch slijter:Getränke drogist:Drogerie apotheek:Apotheke bloemen:Blumen boeken:Buchhandlung kleding:Mode schoenen:Schuhe kapper:Friseur fiets:Fahrräder bouwmarkt:Baumarkt elektronica:Elektronik opticien:Optiker juwelier:Juwelier speelgoed:Spielwaren meubels:Möbel kado:Geschenke dier:Zoohandlung winkel:Geschäft garage:Autohaus cafe:Café restaurant:Gasthaus snackbar:Imbiss ijssalon:Eiscafé bank:Bank post:Post dokter:Arztpraxis dierenarts:Tierarzt school:Schule kinderopvang:Kindergarten ziekenhuis:Krankenhaus zorg:Seniorenheim politie:Polizei brandweer:Feuerwehr gemeentehuis:Rathaus station:Bahnhof bibliotheek:Bücherei museum:Museum theater:Theater dorpshuis:Bürgerhaus sporthal:Sporthalle hotel:Hotel kantoor:Büro tankstation:Tankstelle chocolade:Confiserie werkplaats:Werkstatt',
  fr: 'bakker:Boulangerie slager:Boucherie groente:Primeur supermarkt:Supermarché kaas:Fromagerie vis:Poissonnerie slijter:Cave à vins drogist:Parfumerie apotheek:Pharmacie bloemen:Fleuriste boeken:Librairie kleding:Mode schoenen:Chaussures kapper:Coiffeur fiets:Cycles bouwmarkt:Bricolage elektronica:Électronique opticien:Opticien juwelier:Bijouterie speelgoed:Jouets meubels:Meubles kado:Cadeaux dier:Animalerie winkel:Magasin garage:Garage cafe:Café restaurant:Restaurant snackbar:Friterie ijssalon:Glacier bank:Banque post:La Poste dokter:Cabinet médical dierenarts:Vétérinaire school:École kinderopvang:Crèche ziekenhuis:Hôpital politie:Police brandweer:Pompiers gemeentehuis:Mairie station:Gare bibliotheek:Bibliothèque museum:Musée theater:Théâtre dorpshuis:Salle des fêtes sporthal:Gymnase hotel:Hôtel kantoor:Bureau tankstation:Station-service chocolade:Chocolatier werkplaats:Atelier',
  it: 'bakker:Panetteria slager:Macelleria groente:Frutta e Verdura supermarkt:Supermercato kaas:Formaggi vis:Pescheria slijter:Enoteca drogist:Profumeria apotheek:Farmacia bloemen:Fiori boeken:Libreria kleding:Abbigliamento schoenen:Calzature kapper:Parrucchiere fiets:Cicli bouwmarkt:Ferramenta elektronica:Elettronica opticien:Ottica juwelier:Gioielleria speelgoed:Giocattoli meubels:Mobili kado:Regali dier:Animali winkel:Negozio garage:Autofficina cafe:Bar restaurant:Ristorante snackbar:Paninoteca ijssalon:Gelateria bank:Banca post:Posta dokter:Medico dierenarts:Veterinario school:Scuola kinderopvang:Asilo ziekenhuis:Ospedale politie:Polizia brandweer:Vigili del Fuoco gemeentehuis:Municipio station:Stazione bibliotheek:Biblioteca museum:Museo theater:Teatro dorpshuis:Centro civico sporthal:Palestra hotel:Albergo kantoor:Ufficio tankstation:Distributore chocolade:Cioccolateria werkplaats:Officina',
  en: 'bakker:Bakery slager:Butcher groente:Greengrocer supermarkt:Supermarket kaas:Cheese vis:Fishmonger slijter:Wine & Spirits drogist:Chemist apotheek:Pharmacy bloemen:Florist boeken:Bookshop kleding:Fashion schoenen:Shoes kapper:Hairdresser fiets:Cycles bouwmarkt:Hardware elektronica:Electronics opticien:Optician juwelier:Jeweller speelgoed:Toys meubels:Furniture kado:Gifts dier:Pet Shop winkel:Shop garage:Garage cafe:Café restaurant:Restaurant snackbar:Takeaway ijssalon:Ice Cream bank:Bank post:Post Office dokter:Surgery dierenarts:Vet school:School kinderopvang:Nursery ziekenhuis:Hospital politie:Police brandweer:Fire Station gemeentehuis:Town Hall station:Station bibliotheek:Library museum:Museum theater:Theatre dorpshuis:Village Hall sporthal:Sports Hall hotel:Hotel kantoor:Office tankstation:Service Station chocolade:Chocolates werkplaats:Workshop',
  es: 'bakker:Panadería slager:Carnicería groente:Frutería supermarkt:Supermercado kaas:Quesería vis:Pescadería slijter:Vinos drogist:Perfumería apotheek:Farmacia bloemen:Floristería boeken:Librería kleding:Moda schoenen:Zapatería kapper:Peluquería fiets:Bicicletas bouwmarkt:Ferretería elektronica:Electrónica opticien:Óptica juwelier:Joyería speelgoed:Juguetería winkel:Tienda garage:Taller cafe:Bar restaurant:Restaurante ijssalon:Heladería bank:Banco post:Correos dokter:Médico school:Escuela ziekenhuis:Hospital politie:Policía brandweer:Bomberos gemeentehuis:Ayuntamiento station:Estación bibliotheek:Biblioteca museum:Museo hotel:Hotel tankstation:Gasolinera',
};
const woorden = {};
export function opschrift(soort, naam, taal) {
  if (naam) return naam;
  if (WOORD[taal] && !woorden[taal]) {
    // 'soort:Tekst met spaties soort2:...' -> tabel
    woorden[taal] = Object.fromEntries([...WOORD[taal].matchAll(/(\w+):(.+?)(?= \w+:|$)/g)].map(m => [m[1], m[2]]));
  }
  return woorden[taal]?.[soort] || '';
}
export const soorten = () => Object.keys(SOORT);

function toeval(seed) {
  let a = seed | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
// ------------------------------------------------------------------ pictogrammen in een vak van 100 × 100
const lijn = (c, ...p) => {
  c.beginPath();
  p.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
};
const vol = (c, ...p) => (lijn(c, ...p), c.closePath(), c.fill());
const rond = (c, x, y, r, q = r) => (c.beginPath(), c.ellipse(x, y, r, q, 0, 0, 7), c.fill());
const uit = (c, f) => {
  c.save();
  c.globalCompositeOperation = 'destination-out';
  f();
  c.restore();
};
const PICTO = {
  bakker(c) {
    rond(c, 50, 56, 40, 24);
    uit(c, () => {
      c.lineWidth = 6;
      for (const x of [30, 48, 66]) (lijn(c, [x, 66], [x + 9, 42]), c.stroke());
    });
  },
  chocolade: c => vol(c, [50, 88], [12, 44], [18, 24], [38, 20], [50, 34], [62, 20], [82, 24], [88, 44]),
  slager(c) {
    c.beginPath();
    c.ellipse(46, 50, 36, 28, -0.4, 0, 7);
    c.fill();
    c.lineWidth = 12;
    lijn(c, [72, 66], [90, 82]);
    c.stroke();
    uit(c, () => rond(c, 38, 48, 10));
  },
  groente(c) {
    rond(c, 37, 60, 25, 27);
    rond(c, 61, 60, 25, 27);
    c.lineWidth = 6;
    lijn(c, [50, 36], [54, 14]);
    c.stroke();
    c.beginPath();
    c.ellipse(69, 21, 14, 7, -0.5, 0, 7);
    c.fill();
  },
  supermarkt(c) {
    vol(c, [22, 28], [90, 28], [80, 62], [32, 62]);
    c.lineWidth = 6;
    lijn(c, [6, 14], [18, 14], [34, 72], [82, 72]);
    c.stroke();
    rond(c, 40, 84, 7);
    rond(c, 74, 84, 7);
  },
  kaas(c) {
    vol(c, [8, 62], [74, 22], [92, 46], [92, 80], [8, 80]);
    uit(c, () => (rond(c, 34, 68, 7), rond(c, 60, 56, 8), rond(c, 76, 70, 5)));
  },
  vis(c) {
    rond(c, 44, 50, 34, 19);
    vol(c, [70, 50], [94, 28], [94, 72]);
    uit(c, () => rond(c, 26, 45, 4));
  },
  slijter(c) {
    vol(c, [26, 10], [40, 10], [40, 32], [48, 44], [48, 90], [18, 90], [18, 44], [26, 32]);
    vol(c, [58, 38], [90, 38], [84, 62], [77, 66], [77, 84], [86, 90], [62, 90], [71, 84], [71, 66], [64, 62]);
  },
  drogist(c) {
    c.fillRect(38, 10, 24, 14);
    vol(c, [28, 32], [72, 32], [82, 48], [82, 90], [18, 90], [18, 48]);
    uit(c, () => c.fillRect(32, 56, 36, 18));
  },
  apotheek: c => (c.fillRect(36, 8, 28, 84), c.fillRect(8, 36, 84, 28)),
  bloemen(c) {
    vol(c, [50, 52], [26, 42], [24, 12], [38, 24], [50, 8], [62, 24], [76, 12], [74, 42]);
    c.lineWidth = 7;
    lijn(c, [50, 50], [50, 94]);
    c.stroke();
    c.beginPath();
    c.ellipse(68, 72, 20, 8, -0.7, 0, 7);
    c.fill();
  },
  boeken: c => (vol(c, [6, 22], [46, 30], [46, 86], [6, 76]), vol(c, [94, 22], [54, 30], [54, 86], [94, 76])),
  kleding: c =>
    vol(
      c,
      [32, 14],
      [42, 22],
      [58, 22],
      [68, 14],
      [96, 32],
      [84, 50],
      [74, 44],
      [74, 88],
      [26, 88],
      [26, 44],
      [16, 50],
      [4, 32]
    ),
  schoenen: c => vol(c, [8, 28], [36, 26], [48, 48], [84, 58], [94, 70], [94, 80], [8, 80]),
  kapper(c) {
    c.lineWidth = 8;
    lijn(c, [28, 70], [78, 10]);
    c.stroke();
    lijn(c, [72, 70], [22, 10]);
    c.stroke();
    c.lineWidth = 7;
    for (const x of [24, 76]) (c.beginPath(), c.arc(x, 78, 13, 0, 7), c.stroke());
  },
  fiets(c) {
    c.lineWidth = 6;
    for (const x of [22, 78]) (c.beginPath(), c.arc(x, 64, 18, 0, 7), c.stroke());
    lijn(c, [22, 64], [38, 36], [68, 36], [48, 64], [22, 64]);
    c.stroke();
    lijn(c, [48, 64], [34, 28], [26, 28]);
    c.stroke();
    lijn(c, [78, 64], [64, 24], [78, 22]);
    c.stroke();
  },
  bouwmarkt: c => (vol(c, [14, 18], [62, 18], [80, 34], [62, 34], [62, 42], [14, 42]), c.fillRect(32, 42, 14, 48)),
  elektronica: c => (
    c.fillRect(8, 18, 84, 54),
    uit(c, () => c.fillRect(16, 26, 68, 38)),
    c.fillRect(42, 72, 16, 10),
    c.fillRect(28, 82, 44, 7)
  ),
  opticien(c) {
    c.lineWidth = 7;
    for (const x of [27, 73]) (c.beginPath(), c.arc(x, 54, 19, 0, 7), c.stroke());
    lijn(c, [44, 50], [56, 50]);
    c.stroke();
  },
  juwelier: c => (
    vol(c, [26, 20], [74, 20], [94, 42], [50, 88], [6, 42]),
    uit(c, () => ((c.lineWidth = 4), lijn(c, [6, 42], [94, 42]), c.stroke()))
  ),
  speelgoed(c) {
    rond(c, 50, 60, 27, 26);
    rond(c, 50, 32, 20);
    rond(c, 31, 17, 9);
    rond(c, 69, 17, 9);
    rond(c, 22, 54, 10, 14);
    rond(c, 78, 54, 10, 14);
    uit(c, () => (rond(c, 43, 29, 3), rond(c, 57, 29, 3), rond(c, 50, 38, 5, 3.5)));
  },
  meubels: c => (
    c.fillRect(24, 10, 52, 40),
    c.fillRect(18, 54, 64, 12),
    c.fillRect(20, 66, 8, 26),
    c.fillRect(72, 66, 8, 26)
  ),
  kado: c => (
    c.fillRect(12, 34, 76, 14),
    c.fillRect(18, 52, 64, 38),
    uit(c, () => c.fillRect(45, 34, 10, 56)),
    rond(c, 36, 24, 13, 8),
    rond(c, 64, 24, 13, 8)
  ),
  dier: c => (
    rond(c, 50, 66, 22, 18),
    rond(c, 20, 46, 10, 13),
    rond(c, 80, 46, 10, 13),
    rond(c, 38, 24, 10, 14),
    rond(c, 62, 24, 10, 14)
  ),
  winkel(c) {
    vol(c, [16, 34], [84, 34], [90, 90], [10, 90]);
    c.lineWidth = 7;
    c.beginPath();
    c.arc(50, 34, 18, Math.PI, 0);
    c.stroke();
  },
  garage: c => (
    vol(c, [8, 56], [22, 52], [32, 32], [70, 32], [82, 52], [94, 56], [94, 72], [8, 72]),
    rond(c, 28, 73, 11),
    rond(c, 74, 73, 11),
    uit(c, () => (rond(c, 28, 73, 5), rond(c, 74, 73, 5)))
  ),
  cafe(c) {
    c.fillRect(20, 30, 46, 58);
    rond(c, 30, 28, 13);
    rond(c, 45, 23, 14);
    rond(c, 58, 29, 12);
    c.lineWidth = 8;
    c.beginPath();
    c.arc(68, 56, 16, -1.5, 1.5);
    c.stroke();
  },
  restaurant(c) {
    for (const x of [18, 27, 36]) c.fillRect(x, 10, 5, 28);
    vol(c, [18, 36], [41, 36], [34, 50], [34, 92], [25, 92], [25, 50]);
    vol(c, [62, 92], [62, 10], [78, 26], [80, 56], [71, 58], [71, 92]);
  },
  snackbar: c => (
    [22, 34, 46, 58, 70].forEach((x, i) => c.fillRect(x, 10 + (i % 3) * 7, 8, 40)),
    vol(c, [14, 42], [86, 42], [76, 92], [24, 92])
  ),
  ijssalon: c => (rond(c, 36, 32, 18), rond(c, 64, 32, 18), rond(c, 50, 20, 16), vol(c, [22, 46], [78, 46], [50, 96])),
  bank(c) {
    c.lineWidth = 11;
    c.beginPath();
    c.arc(58, 50, 30, 0.75, 5.55);
    c.stroke();
    c.fillRect(14, 38, 48, 8);
    c.fillRect(14, 54, 44, 8);
  },
  post(c) {
    c.fillRect(8, 24, 84, 54);
    uit(c, () => ((c.lineWidth = 6), lijn(c, [10, 28], [50, 58], [90, 28]), c.stroke()));
  },
  dokter(c) {
    PICTO.chocolade(c);
    uit(c, () => ((c.lineWidth = 6), lijn(c, [14, 50], [38, 50], [46, 36], [56, 64], [63, 50], [88, 50]), c.stroke()));
  },
  ziekenhuis: c => (c.fillRect(20, 12, 18, 76), c.fillRect(62, 12, 18, 76), c.fillRect(30, 41, 40, 18)),
  school: c => (
    vol(c, [66, 10], [88, 32], [36, 84], [12, 90], [16, 62]),
    uit(c, () => ((c.lineWidth = 5), lijn(c, [56, 20], [78, 42]), c.stroke()))
  ),
  brandweer: c =>
    vol(c, [50, 4], [62, 30], [74, 26], [84, 56], [72, 84], [50, 94], [28, 84], [16, 56], [32, 34], [40, 44]),
  politie: c => (
    vol(c, [50, 6], [88, 18], [84, 58], [50, 94], [16, 58], [12, 18]),
    uit(c, () =>
      vol(c, [50, 26], [56, 42], [73, 42], [59, 52], [64, 69], [50, 58], [36, 69], [41, 52], [27, 42], [44, 42])
    )
  ),
  gemeentehuis: c => (
    vol(c, [50, 8], [94, 34], [6, 34]),
    [14, 34, 56, 76].forEach(x => c.fillRect(x, 40, 11, 36)),
    c.fillRect(6, 80, 88, 11)
  ),
  tankstation: c => (
    c.fillRect(16, 12, 44, 78),
    uit(c, () => c.fillRect(24, 22, 28, 20)),
    (c.lineWidth = 7),
    lijn(c, [60, 50], [74, 54], [74, 80], [86, 80], [86, 34], [72, 20]),
    c.stroke()
  ),
  hotel: c => (
    c.fillRect(6, 22, 9, 62),
    c.fillRect(6, 58, 88, 14),
    c.fillRect(85, 50, 9, 34),
    rond(c, 30, 46, 11),
    vol(c, [44, 38], [80, 38], [92, 56], [44, 56])
  ),
  sporthal(c) {
    rond(c, 50, 50, 42);
    uit(c, () => {
      c.lineWidth = 5;
      lijn(c, [8, 50], [92, 50]);
      c.stroke();
      lijn(c, [50, 8], [50, 92]);
      c.stroke();
      for (const x of [4, 96]) (c.beginPath(), c.arc(x, 50, 28, 0, 7), c.stroke());
    });
  },
  station: c => (
    vol(c, [22, 12], [78, 12], [84, 72], [16, 72]),
    uit(c, () => (c.fillRect(28, 22, 44, 24), rond(c, 30, 60, 5), rond(c, 70, 60, 5))),
    vol(c, [30, 74], [38, 74], [24, 94], [14, 94]),
    vol(c, [62, 74], [70, 74], [86, 94], [76, 94])
  ),
  kantoor: c => (c.fillRect(8, 32, 84, 52), (c.lineWidth = 7), c.strokeRect(34, 17, 32, 16)),
  dorpshuis: c => (
    vol(c, [50, 10], [94, 48], [6, 48]),
    c.fillRect(18, 48, 64, 42),
    uit(c, () => c.fillRect(42, 60, 16, 30))
  ),
  theater(c) {
    rond(c, 50, 48, 36, 40);
    uit(
      c,
      () => (rond(c, 36, 40, 8, 5), rond(c, 64, 40, 8, 5), c.beginPath(), c.arc(50, 54, 18, 0, Math.PI), c.fill())
    );
  },
};
Object.assign(PICTO, {
  dierenarts: PICTO.dier,
  zorg: PICTO.chocolade,
  kinderopvang: PICTO.speelgoed,
  bibliotheek: PICTO.boeken,
  museum: PICTO.gemeentehuis,
  werkplaats: PICTO.bouwmarkt,
});
let palet = null;
/** Tekent een pictogram op een winkelbord. */
function picto(c, soort, x, y, s, kleur) {
  // apart tekenvel: 'uitsnijden' mag niet door het bord heen gaan
  palet ||= Object.assign(document.createElement('canvas'), { width: 200, height: 200 });
  const p = palet.getContext('2d');
  p.clearRect(0, 0, 200, 200);
  p.save();
  p.scale(2, 2);
  p.fillStyle = p.strokeStyle = kleur;
  p.lineCap = p.lineJoin = 'round';
  (PICTO[soort] || PICTO.winkel)(p);
  p.restore();
  c.drawImage(palet, x, y, s, s);
}

// ------------------------------------------------------------------ etalages: 512 × 320 per vak
const EW = 512,
  EH = 320;
const kies = (r, ...a) => a[Math.floor(r() * a.length)];
function planken(c, r, n, teken, hout = '#8b6a48', start = 70, dicht = 1) {
  const stap = (EH - start) / n;
  for (let i = 0; i < n; i++) {
    const y = start + stap * (i + 1) - 12;
    c.fillStyle = 'rgba(0,0,0,.25)';
    c.fillRect(0, y + 8, EW, 8);
    c.fillStyle = hout;
    c.fillRect(0, y, EW, 9);
    for (let x = 14; x < EW - 20;) x += teken(x, y, stap - 16, i) / dicht;
  }
}
const vak = (c, k, x, y, w, h) => ((c.fillStyle = k), c.fillRect(x, y, w, h));
const bol = (c, k, x, y, r, q) => ((c.fillStyle = k), rond(c, x, y, r, q));
/** Tafeltjes achter het raam van een café. */
function tafels(c, r, wit) {
  for (let i = 0; i < 4; i++) {
    const x = 60 + i * 130 + r() * 16;
    c.strokeStyle = '#2d2219';
    c.lineWidth = 3;
    lijn(c, [x, 0], [x, 74]);
    c.stroke();
    c.fillStyle = '#f7c765';
    c.beginPath();
    c.arc(x, 92, 20, Math.PI, 0);
    c.fill();
    const g = c.createRadialGradient(x, 100, 4, x, 100, 80);
    g.addColorStop(0, 'rgba(255,216,140,.6)');
    g.addColorStop(1, 'rgba(255,216,140,0)');
    c.fillStyle = g;
    c.fillRect(x - 80, 90, 160, 110);
    vak(c, wit ? '#f3eee4' : '#6b4427', x - 44, 226, 88, wit ? 26 : 9);
    vak(c, '#2a1d14', x - 4, 232, 8, 88);
    for (const s of [-1, 1]) {
      vak(c, '#3a2719', x + s * 62 - 5, 190, 10, 130);
      vak(c, '#3a2719', x + (s > 0 ? 38 : -62), 250, 24, 8);
    }
    bol(c, '#e9e4da', x - 14, 222, 9, 4);
    vak(c, kies(r, '#9c2f2c', '#d8b25a', '#7fa8b8'), x + 8, 204, 7, 20);
    if (r() < 0.6) {
      // gast
      bol(c, kies(r, '#c99a78', '#8a5c40', '#e2b997'), x + 62, 168, 13, 15);
      vak(c, kies(r, '#39546e', '#7d3b3b', '#52693f'), x + 46, 184, 32, 62);
    }
  }
}
function balie(c, r, kleur, extra) {
  vak(c, kleur, 90, 196, 330, 124);
  vak(c, '#f0ebe0', 80, 186, 350, 14);
  for (const x of [170, 330]) {
    bol(c, kies(r, '#c99a78', '#8a5c40', '#e2b997'), x, 120, 15, 18);
    vak(c, extra || '#3b5872', x - 22, 140, 44, 48);
  }
  plant(c, r, 40, 320);
  plant(c, r, 474, 320);
}
function plant(c, r, x, y) {
  vak(c, '#b9673f', x - 14, y - 34, 28, 34);
  for (let i = 0; i < 9; i++) {
    c.save();
    c.translate(x, y - 36);
    c.rotate((i - 4) * 0.27);
    bol(c, kies(r, '#3f7a3c', '#57934a', '#2f6233'), 0, -34 - r() * 14, 7, 32);
    c.restore();
  }
}
const ETALAGE = {
  brood: (c, r) =>
    planken(c, r, 3, (x, y, h, i) => {
      if (i === 2) {
        bol(c, kies(r, '#e8c49a', '#f4d9dd', '#7a4a2c', '#f3e5b8'), x + 20, y - 13, 19, 13);
        bol(c, kies(r, '#c8202f', '#fff', '#5a321c'), x + 20, y - 27, 6);
        return 48;
      }
      const w = kies(r, 58, 72, 34),
        k = kies(r, '#c78a45', '#a9692e', '#d9a45c');
      bol(c, k, x + w / 2, y - 16, w / 2, 17);
      c.strokeStyle = 'rgba(255,232,190,.75)';
      c.lineWidth = 3;
      for (let j = 1; j < w / 15; j++) (lijn(c, [x + j * 14 - 4, y - 10], [x + j * 14 + 4, y - 25]), c.stroke());
      return w + 9;
    }),
  bonbons: (c, r) =>
    planken(c, r, 4, (x, y) => {
      if (r() < 0.3) {
        vak(c, kies(r, '#b03a48', '#d9b665', '#5a3422'), x, y - 34, 44, 34);
        vak(c, '#f3e6c8', x + 18, y - 34, 7, 34);
        return 54;
      }
      bol(c, kies(r, '#4a2a1a', '#6b3f26', '#efe0c6'), x + 10, y - 9, 10, 9);
      return 25;
    }),
  vlees(c, r) {
    vak(c, '#c9ced0', 0, 44, EW, 6);
    for (let x = 24; x < EW; x += 40) {
      c.strokeStyle = '#8d9496';
      c.lineWidth = 3;
      lijn(c, [x, 48], [x, 62]);
      c.stroke();
      if (r() < 0.5) bol(c, '#8f3a2c', x, 100, 11, 40);
      else (bol(c, '#c7694f', x, 96, 16, 36), bol(c, '#efd2c0', x + 4, 88, 6, 16));
    }
    vak(c, '#eef1f1', 0, 206, EW, 114);
    vak(c, '#b7dbe4', 0, 200, EW, 10);
    for (let x = 14; x < EW - 30; x += 58) {
      bol(c, kies(r, '#b03a35', '#c5564a', '#8d2b2a'), x + 22, 238, 25, 15);
      bol(c, '#f0d8cb', x + 24, 235, 9, 5);
      bol(c, '#d9826f', x + 22, 282, 25, 11);
      vak(c, '#3f8a3f', x - 5, 254, 54, 5);
    }
  },
  groente(c, r) {
    planken(
      c,
      r,
      3,
      (x, y, h) => {
        const k = kies(r, '#c8301f', '#e58a1c', '#7aa52c', '#e2c52f', '#6d2f5a', '#3f7a34', '#c94f6b');
        for (let j = 0; j < 14; j++) bol(c, k, x + 8 + r() * 58, y - 24 - r() * 16, 10);
        vak(c, '#b88752', x, y - 24, 74, 24);
        vak(c, '#9c6c3c', x, y - 12, 74, 3);
        vak(c, '#fffdf2', x + 24, y - 21, 26, 15);
        return 80;
      },
      '#6d4b2c'
    );
  },
  super: (c, r) =>
    planken(
      c,
      r,
      5,
      (x, y, h) => {
        const w = 13 + r() * 15,
          k = kies(r, '#c8372c', '#e9b530', '#3b7fc0', '#f1efe6', '#5a9c4b', '#d9772b', '#7a4b9a'),
          q = h * (0.55 + r() * 0.35);
        vak(c, k, x, y - q, w, q);
        vak(c, 'rgba(255,255,255,.75)', x + 2, y - q * 0.62, w - 4, q * 0.24);
        return w + 2.5;
      },
      '#c9ced0'
    ),
  kaas: (c, r) =>
    planken(c, r, 3, (x, y, h) => {
      const k = kies(r, '#f0b92d', '#e8a31f', '#f3d06a', '#c4452c');
      if (r() < 0.65) {
        for (let j = 0; j < kies(r, 1, 2); j++) {
          bol(c, k, x + 34, y - 14 - j * 27, 34, 14);
          vak(c, 'rgba(120,70,10,.35)', x + 2, y - 15 - j * 27, 64, 3);
        }
        return 75;
      }
      c.fillStyle = k;
      vol(c, [x, y], [x + 46, y - 34], [x + 52, y]);
      bol(c, 'rgba(120,70,10,.4)', x + 34, y - 10, 4);
      return 60;
    }),
  vis(c, r) {
    vak(c, '#d5e8ee', 0, 170, EW, 150);
    for (let i = 0; i < 260; i++) bol(c, 'rgba(255,255,255,.85)', r() * EW, 176 + r() * 140, 6);
    for (let i = 0; i < 16; i++) {
      const x = 40 + (i % 8) * 60 + r() * 10,
        y = 212 + Math.floor(i / 8) * 58,
        k = kies(r, '#8fa6b4', '#e08d6e', '#5e7f92', '#b9c6cb');
      bol(c, k, x, y, 25, 9);
      c.fillStyle = k;
      vol(c, [x + 20, y], [x + 36, y - 10], [x + 36, y + 10]);
      bol(c, '#15222a', x - 17, y - 2, 2);
    }
    vak(c, '#1c6c9c', 0, 66, EW, 60);
    c.fillStyle = '#fff';
    for (let x = 30; x < EW; x += 84) picto(c, 'vis', x, 72, 50, '#ffffff');
  },
  flessen: (c, r) =>
    planken(
      c,
      r,
      4,
      (x, y, h) => {
        const k = kies(r, '#2f4a2c', '#5a1f28', '#c7a24a', '#1f2a24', '#8a5a2c');
        vak(c, k, x, y - h * 0.62, 15, h * 0.62);
        vak(c, k, x + 4, y - h * 0.92, 7, h * 0.34);
        vak(c, kies(r, '#f1e8cf', '#e3c98f', '#fff'), x + 1, y - h * 0.42, 13, h * 0.24);
        return 20;
      },
      '#4a3020'
    ),
  flacons: (c, r) =>
    planken(
      c,
      r,
      4,
      (x, y, h) => {
        const w = 16 + r() * 10,
          k = kies(r, '#e98ab0', '#9fd0d8', '#f4e3b0', '#ffffff', '#b59ad6', '#7dbb9a');
        vak(c, k, x, y - h * 0.55, w, h * 0.55);
        vak(c, '#6d7276', x + w * 0.3, y - h * 0.74, w * 0.4, h * 0.2);
        return w + 7;
      },
      '#e3e6e8'
    ),
  medicijnen: (c, r) => {
    planken(
      c,
      r,
      4,
      (x, y, h) => {
        const w = 22 + r() * 16,
          q = h * (0.45 + r() * 0.25);
        vak(c, '#f8faf9', x, y - q, w, q);
        vak(c, kies(r, '#15803d', '#2f7fb8', '#d2564a', '#e0a12c'), x, y - q, w, q * 0.3);
        return w + 5;
      },
      '#dfe7e3'
    );
    bol(c, 'rgba(255,255,255,.96)', 256, 168, 74);
    picto(c, 'apotheek', 206, 118, 100, '#15803d');
  },
  bloemen(c, r) {
    for (const [y, s] of [
      [150, 0.8],
      [232, 0.95],
      [318, 1.15],
    ])
      for (let x = 30; x < EW + 20; x += 66 * s) {
        const k = kies(r, '#d4334a', '#f2c62f', '#f3eef2', '#e07fae', '#7a4fb0', '#ee7a2c');
        for (let i = 0; i < 6; i++)
          bol(c, kies(r, '#3f7a3c', '#57934a'), x + (r() - 0.5) * 48 * s, y - 40 * s - r() * 26 * s, 6 * s, 17 * s);
        for (let i = 0; i < 13; i++) bol(c, k, x + (r() - 0.5) * 50 * s, y - 52 * s - r() * 34 * s, 8 * s);
        c.fillStyle = kies(r, '#7d8b8f', '#4b5a5e', '#b9673f');
        vol(c, [x - 23 * s, y - 36 * s], [x + 23 * s, y - 36 * s], [x + 17 * s, y], [x - 17 * s, y]);
      }
  },
  boeken: (c, r) =>
    planken(
      c,
      r,
      4,
      (x, y, h) => {
        const k = kies(r, '#8d2b2b', '#2c4a7c', '#d8c9a3', '#3e6b4f', '#c9862f', '#4b3a5e', '#e9e4d7', '#1f2a33');
        if (r() < 0.1) {
          vak(c, k, x, y - h * 0.8, 38, h * 0.8);
          vak(c, 'rgba(255,255,255,.8)', x + 6, y - h * 0.66, 26, 6);
          return 45;
        }
        const w = 7 + r() * 9,
          q = h * (0.62 + r() * 0.26);
        vak(c, k, x, y - q, w, q);
        vak(c, 'rgba(255,240,200,.6)', x + 1, y - q * 0.8, w - 2, 3);
        return w + 1;
      },
      '#6a4a30'
    ),
  kleding(c, r) {
    for (let i = 0; i < 4; i++) {
      const x = 74 + i * 122,
        k = kies(r, '#2f4a6d', '#c9a227', '#8c2f39', '#49705b', '#d98a6a', '#3a3a3f'),
        rok = r() < 0.5;
      bol(c, '#e8dfd2', x, 74, 14, 18);
      vak(c, '#e8dfd2', x - 4, 88, 8, 14);
      c.fillStyle = k;
      vol(
        c,
        [x - 30, 104],
        [x + 30, 104],
        [x + 38, 178],
        [x + 26, 178],
        [x + 22, 134],
        [x + 22, 190],
        [x - 22, 190],
        [x - 22, 134],
        [x - 26, 178],
        [x - 38, 178]
      );
      c.fillStyle = kies(r, '#1f2a33', '#d9d4c7', '#5a4636');
      if (rok) vol(c, [x - 22, 188], [x + 22, 188], [x + 36, 258], [x - 36, 258]);
      else (vak(c, c.fillStyle, x - 21, 188, 18, 108), vak(c, c.fillStyle, x + 3, 188, 18, 108));
      vak(c, '#8d9294', x - 26, 306, 52, 6);
      vak(c, '#8d9294', x - 2, 256, 4, 50);
    }
  },
  schoenen: (c, r) =>
    planken(
      c,
      r,
      4,
      (x, y) => {
        c.fillStyle = kies(r, '#5a3a24', '#1f2226', '#b03a2e', '#e9e5dc', '#2d5f8a', '#c08a4a');
        for (const o of [0, 9])
          vol(
            c,
            [x + o, y - 24],
            [x + 15 + o, y - 26],
            [x + 22 + o, y - 15],
            [x + 42 + o, y - 9],
            [x + 44 + o, y],
            [x + o, y]
          );
        return 66;
      },
      '#d9cdb8'
    ),
  kapper(c, r) {
    for (let i = 0; i < 3; i++) {
      const x = 90 + i * 166;
      vak(c, '#d9b665', x - 42, 54, 84, 124);
      vak(c, '#dcebf0', x - 36, 60, 72, 112);
      bol(c, '#c0dbe4', x - 12, 104, 16, 34);
      vak(c, '#efe9df', x - 56, 184, 112, 9);
      bol(c, '#a02c36', x, 244, 34, 26);
      vak(c, '#7d1f28', x - 34, 206, 68, 40);
      vak(c, '#b9c0c4', x - 5, 268, 10, 36);
      bol(c, '#8d9599', x, 306, 28, 6);
    }
  },
  fietsen(c, r) {
    for (let i = 0; i < 5; i++)
      picto(
        c,
        'fiets',
        -24 + i * 108,
        170 + (i % 2) * 12,
        148,
        kies(r, '#1f6f8b', '#c0392b', '#22262a', '#3f8f5a', '#e0962a')
      );
    for (let i = 0; i < 3; i++) picto(c, 'fiets', 40 + i * 160, 44, 110, kies(r, '#c0392b', '#22262a', '#2f6fb0'));
  },
  verf: (c, r) =>
    planken(
      c,
      r,
      4,
      (x, y, h) => {
        const k = kies(r, '#c8372c', '#e9b530', '#3b7fc0', '#5a9c4b', '#efece4', '#d9772b');
        vak(c, '#c3c8ca', x, y - h * 0.58, 32, h * 0.58);
        vak(c, k, x, y - h * 0.44, 32, h * 0.3);
        return 38;
      },
      '#a9927a'
    ),
  schermen(c, r) {
    for (let i = 0; i < 6; i++) {
      const x = 14 + (i % 3) * 166,
        y = 58 + Math.floor(i / 3) * 128;
      vak(c, '#14171a', x, y, 152, 96);
      const g = c.createLinearGradient(x, y, x + 150, y + 90);
      const a = [
        ['#2f7fd0', '#a8e0f0'],
        ['#e2703a', '#f6d365'],
        ['#1c5a3c', '#8fd18a'],
        ['#4b2a7a', '#d76fb0'],
      ][Math.floor(r() * 4)];
      g.addColorStop(0, a[0]);
      g.addColorStop(1, a[1]);
      c.fillStyle = g;
      c.fillRect(x + 6, y + 6, 140, 82);
      vak(c, '#2a2f33', x + 56, y + 96, 40, 7);
    }
  },
  brillen: (c, r) =>
    planken(
      c,
      r,
      5,
      (x, y) => {
        c.strokeStyle = kies(r, '#1f2226', '#8a3a2a', '#b08a3c', '#2f5f8a');
        c.lineWidth = 3.5;
        for (const o of [11, 35]) (c.beginPath(), c.arc(x + o, y - 15, 10, 0, 7), c.stroke());
        lijn(c, [x + 21, y - 17], [x + 25, y - 17]);
        c.stroke();
        return 62;
      },
      '#cfe3e6'
    ),
  sieraden(c, r) {
    vak(c, '#1c1a22', 0, 60, EW, 260);
    for (let i = 0; i < 7; i++) {
      const x = 42 + i * 72;
      c.fillStyle = '#efe7da';
      vol(c, [x - 22, 210], [x - 14, 130], [x + 14, 130], [x + 22, 210]);
      c.strokeStyle = kies(r, '#e3c063', '#dfe6ea');
      c.lineWidth = 4;
      c.beginPath();
      c.arc(x, 136, 17, 0.3, 2.84);
      c.stroke();
      bol(c, kies(r, '#c8203a', '#2f7fd0', '#dff3f7', '#2f9e57'), x, 158, 6);
      vak(c, '#3a3344', x - 25, 252, 50, 34);
      c.beginPath();
      c.arc(x, 246, 10, 0, 7);
      c.stroke();
    }
  },
  speelgoed: (c, r) =>
    planken(
      c,
      r,
      3,
      (x, y, h) => {
        const k = kies(r, '#d6452f', '#f0b52c', '#3b8fc4', '#58a55c', '#a05fb0');
        const v = r();
        if (v < 0.35) return (picto(c, 'speelgoed', x, y - 62, 62, kies(r, '#a9713c', '#d9a86a', '#7d5a3a')), 68);
        if (v < 0.65) return (vak(c, k, x, y - 28, 28, 28), vak(c, '#fff8', x + 8, y - 20, 12, 12), 34);
        bol(c, k, x + 20, y - 20, 20);
        bol(c, '#fff8', x + 14, y - 26, 6);
        return 48;
      },
      '#f0d9a8'
    ),
  meubels(c, r) {
    vak(c, '#cbb79b', 0, 260, EW, 60);
    vak(c, '#6f8f9a', 60, 170, 190, 60);
    vak(c, '#5d7a85', 44, 196, 26, 66);
    vak(c, '#5d7a85', 240, 196, 26, 66);
    vak(c, '#7f9faa', 66, 206, 180, 44);
    bol(c, '#e2b04a', 100, 200, 18, 16);
    vak(c, '#4a3a2c', 344, 130, 5, 150);
    c.fillStyle = '#f4dfae';
    vol(c, [322, 84], [372, 84], [386, 132], [308, 132]);
    vak(c, '#8a5a35', 392, 214, 96, 9);
    vak(c, '#8a5a35', 400, 222, 7, 56);
    vak(c, '#8a5a35', 474, 222, 7, 56);
    plant(c, r, 440, 214);
  },
  kado: (c, r) =>
    planken(
      c,
      r,
      3,
      (x, y, h) => {
        const w = 32 + r() * 26,
          q = 26 + r() * 30,
          k = kies(r, '#c8456f', '#5aa0b8', '#e9c36a', '#8fbf8a', '#a88ac8');
        vak(c, k, x, y - q, w, q);
        vak(c, '#fff6', x + w / 2 - 4, y - q, 8, q);
        bol(c, '#fffc', x + w / 2 - 7, y - q - 4, 7, 5);
        bol(c, '#fffc', x + w / 2 + 7, y - q - 4, 7, 5);
        return w + 12;
      },
      '#e6d2dd'
    ),
  dieren(c, r) {
    planken(c, r, 3, (x, y, h) => {
      const k = kies(r, '#c8573a', '#4f8f4a', '#3b7fc0', '#e0b03a');
      vak(c, k, x, y - h * 0.78, 48, h * 0.78);
      picto(c, 'dier', x + 9, y - h * 0.62, 30, '#fff');
      return 56;
    });
  },
  auto(c, r) {
    vak(c, '#b9bec0', 0, 250, EW, 70);
    for (let i = 0; i < 2; i++)
      picto(c, 'garage', 6 + i * 256, 92, 240, kies(r, '#a32a2a', '#28527c', '#3b4348', '#d8dcdd'));
  },
  cafe(c, r) {
    vak(c, '#6a4526', 0, 0, EW, EH);
    planken(c, r, 1, () => 40, '#4a2e18', 20);
    tafels(c, r, false);
  },
  restaurant(c, r) {
    vak(c, '#7a5a44', 0, 0, EW, EH);
    tafels(c, r, true);
  },
  balie: (c, r) => balie(c, r, '#c65a3a', '#a9322a'),
  ijs(c, r) {
    vak(c, '#fbe9ec', 0, 0, EW, EH);
    for (let i = 0; i < 3; i++) picto(c, 'ijssalon', 40 + i * 160, 50, 110, kies(r, '#e07a98', '#7fbf9c', '#c98a4a'));
    vak(c, '#d9e6ea', 0, 206, EW, 114);
    for (let i = 0; i < 9; i++)
      bol(c, kies(r, '#f6e3c4', '#e58aa4', '#6b3f26', '#a9d8b0', '#f2c94f', '#c94f6b'), 34 + i * 56, 210, 25, 17);
  },
  wacht(c, r) {
    vak(c, '#dfe9ec', 0, 0, EW, EH);
    vak(c, '#b8c4c2', 0, 268, EW, 52);
    for (let i = 0; i < 5; i++) {
      const x = 44 + i * 86;
      vak(c, '#3d7f9c', x, 186, 58, 44);
      vak(c, '#2f6a84', x, 230, 58, 14);
      vak(c, '#5b676c', x + 5, 244, 5, 38);
      vak(c, '#5b676c', x + 48, 244, 5, 38);
    }
    vak(c, '#fff', 60, 64, 90, 66);
    vak(c, '#7fb3a0', 68, 72, 74, 50);
    vak(c, '#fff', 300, 60, 110, 76);
    picto(c, 'dokter', 330, 72, 50, '#4f93b0');
    plant(c, r, 486, 300);
  },
  klas(c, r) {
    vak(c, '#cfe2ea', 0, 0, EW, EH);
    for (let i = 0; i < 10; i++) {
      const x = 14 + (i % 5) * 100,
        y = 44 + Math.floor(i / 5) * 116;
      c.save();
      c.translate(x + 42, y + 45);
      c.rotate((r() - 0.5) * 0.14);
      vak(c, '#fffdf4', -40, -46, 80, 92);
      const v = i % 5;
      if (v === 0) (bol(c, '#f3c533', 0, -8, 18), vak(c, '#6fae57', -36, 20, 72, 20));
      else if (v === 1)
        ((c.fillStyle = '#c8452f'), vol(c, [-26, 0], [0, -26], [26, 0]), vak(c, '#e6b35a', -20, 0, 40, 32));
      else if (v === 2) picto(c, 'bloemen', -28, -34, 60, '#d0457a');
      else if (v === 3) picto(c, 'speelgoed', -28, -34, 60, '#a9713c');
      else picto(c, 'vis', -30, -34, 60, '#3b8fc4');
      c.restore();
    }
  },
  kantoor(c, r) {
    vak(c, '#d9dfe1', 0, 0, EW, EH);
    vak(c, '#aeb8bb', 0, 272, EW, 48);
    for (let i = 0; i < 3; i++) {
      const x = 26 + i * 166;
      vak(c, '#9b7a55', x, 210, 126, 9);
      vak(c, '#6d7a80', x + 6, 218, 6, 62);
      vak(c, '#6d7a80', x + 114, 218, 6, 62);
      vak(c, '#1d2327', x + 38, 160, 54, 38);
      vak(c, '#6fa8c8', x + 42, 164, 46, 30);
      vak(c, '#2d3b44', x + 92, 180, 30, 80);
    }
    plant(c, r, 494, 300);
    for (let y = 8; y < 62; y += 9) vak(c, 'rgba(255,255,255,.7)', 0, y, EW, 5);
  },
  museum(c, r) {
    vak(c, '#efe9dc', 0, 0, EW, EH);
    for (let i = 0; i < 3; i++) {
      const x = 34 + i * 162;
      vak(c, '#b08a3c', x, 72, 118, 90);
      const g = c.createLinearGradient(x, 80, x, 154);
      g.addColorStop(0, kies(r, '#8fb8d0', '#e9c48a', '#c98a7a'));
      g.addColorStop(1, kies(r, '#4b6f3f', '#6b4a34', '#2f4a6a'));
      c.fillStyle = g;
      c.fillRect(x + 8, 80, 102, 74);
      vak(c, '#d8d0c0', x + 38, 232, 42, 88);
      bol(c, kies(r, '#a35c40', '#4f7f8f'), x + 59, 208, 16, 24);
    }
  },
  sport(c, r) {
    vak(c, '#c99a5c', 0, 0, EW, EH);
    vak(c, '#d8b078', 0, 220, EW, 100);
    c.strokeStyle = '#fff';
    c.lineWidth = 5;
    c.strokeRect(150, 90, 212, 128);
    c.lineWidth = 1.5;
    for (let x = 150; x < 362; x += 14) (lijn(c, [x, 90], [x, 218]), c.stroke());
    for (let y = 90; y < 218; y += 14) (lijn(c, [150, y], [362, y]), c.stroke());
    picto(c, 'sporthal', 392, 236, 54, '#e0702a');
  },
};
const VAKKEN = Object.keys(ETALAGE),
  RIJ = 4;
let etalageMat = null;
/** Alle etalages op één plaat, zodat elke winkel dezelfde textuur kan gebruiken. */
function etalages() {
  if (etalageMat) return etalageMat;
  const cv = document.createElement('canvas'),
    rijen = Math.ceil(VAKKEN.length / RIJ);
  cv.width = EW * RIJ;
  cv.height = EH * rijen;
  const c = cv.getContext('2d');
  VAKKEN.forEach((naam, i) => {
    const r = toeval(500 + i * 77);
    c.save();
    c.beginPath();
    c.rect((i % RIJ) * EW, Math.floor(i / RIJ) * EH, EW, EH);
    c.clip();
    c.translate((i % RIJ) * EW, Math.floor(i / RIJ) * EH);
    const g = c.createLinearGradient(0, 0, 0, EH);
    g.addColorStop(0, '#e9dcc4');
    g.addColorStop(1, '#b59a78');
    c.fillStyle = g;
    c.fillRect(0, 0, EW, EH);
    c.lineCap = c.lineJoin = 'round';
    ETALAGE[naam](c, r);
    // diepte (donkerder bovenin en onderin) en een schuine spiegeling van de lucht in het glas
    const d = c.createLinearGradient(0, 0, 0, EH);
    d.addColorStop(0, 'rgba(18,24,30,.5)');
    d.addColorStop(0.3, 'rgba(18,24,30,.12)');
    d.addColorStop(1, 'rgba(18,24,30,.3)');
    c.fillStyle = d;
    c.fillRect(0, 0, EW, EH);
    c.fillStyle = 'rgba(205,228,242,.16)';
    vol(c, [40, 0], [170, 0], [20, EH], [-110, EH]);
    vol(c, [330, 0], [390, 0], [240, EH], [180, EH]);
    c.restore();
  });
  const t = new T.CanvasTexture(cv);
  t.colorSpace = T.SRGBColorSpace;
  t.anisotropy = 8;
  etalageMat = new T.MeshLambertMaterial({ map: t, emissiveMap: t, emissive: 0x3a3630 });
  return etalageMat;
}

// ------------------------------------------------------------------ bouwen
class Vorm {
  constructor() {
    this.p = [];
    this.n = [];
    this.c = [];
    this.u = [];
  }
  plaats(x, y, z, a) {
    this.o = [x, y, z, Math.cos(a), Math.sin(a)];
  }
  /** Een vierhoek in maten van de gevel, omgezet naar de wereld. */
  vlak(a, b, c, d, kleur, uv = null) {
    // a linksonder, b rechtsonder, c rechtsboven, d linksboven (van buiten gezien), in gevelmaten
    const [ox, oy, oz, cs, sn] = this.o,
      w = ([x, y, z]) => [ox + x * cs + z * sn, oy + y, oz - x * sn + z * cs],
      A = w(a),
      B = w(b),
      C = w(c),
      D = w(d),
      e = [B[0] - A[0], B[1] - A[1], B[2] - A[2]],
      f = [D[0] - A[0], D[1] - A[1], D[2] - A[2]],
      n = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]],
      l = Math.hypot(...n) || 1;
    for (const q of [A, B, C, A, C, D]) {
      this.p.push(...q);
      this.n.push(n[0] / l, n[1] / l, n[2] / l);
      this.c.push(kleur.r, kleur.g, kleur.b);
    }
    const [u0, v0, u1, v1] = uv || [0, 0, 1, 1];
    this.u.push(u0, v0, u1, v0, u1, v1, u0, v0, u1, v1, u0, v1);
  }
  /** Een blok in maten van de gevel. */
  blok(x, y, z, w, h, d, kleur) {
    const x0 = x - w / 2,
      x1 = x + w / 2,
      y0 = y - h / 2,
      y1 = y + h / 2,
      z0 = z - d / 2,
      z1 = z + d / 2;
    this.vlak([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], kleur);
    this.vlak([x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0], kleur);
    this.vlak([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], kleur);
    this.vlak([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0], kleur);
    this.vlak([x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1], kleur);
  }
  net(mat) {
    if (!this.p.length) return null;
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(this.p, 3));
    g.setAttribute('normal', new T.Float32BufferAttribute(this.n, 3));
    g.setAttribute('color', new T.Float32BufferAttribute(this.c, 3));
    g.setAttribute('uv', new T.Float32BufferAttribute(this.u, 2));
    const m = new T.Mesh(g, mat);
    m.receiveShadow = true;
    return m;
  }
}
// opschriften van één tegel op één plaatje van 1024 breed; regels van 72 pixels
class Borden {
  constructor() {
    this.r = [];
    this.y = 0;
    this.x = 0;
    this.h = 0;
  }
  /** Reserveert ruimte voor een bord op de plaat met alle opschriften. */
  nieuw(w, h, teken) {
    // w × h in pixels -> uv-rechthoek (pas bekend na afronden: hoogte van het plaatje)
    if (this.x + w > 1024) {
      this.x = 0;
      this.y += this.h + 2;
      this.h = 0;
    }
    const q = { x: this.x, y: this.y, w, h, teken };
    this.x += w + 2;
    this.h = Math.max(this.h, h);
    this.r.push(q);
    return q;
  }
  /** Tekent alle gereserveerde borden in één keer op de plaat. */
  klaar() {
    const cv = document.createElement('canvas');
    cv.width = 1024;
    cv.height = Math.min(4096, Math.max(16, this.y + this.h));
    const c = cv.getContext('2d');
    for (const q of this.r) {
      c.save();
      c.beginPath();
      c.rect(q.x, q.y, q.w, q.h);
      c.clip();
      c.translate(q.x, q.y);
      q.teken(c, q.w, q.h);
      c.restore();
    }
    const t = new T.CanvasTexture(cv);
    t.colorSpace = T.SRGBColorSpace;
    t.anisotropy = 8;
    return t;
  }
}
const kl = {},
  kleur = h => (kl[h] ||= new T.Color(h)),
  wit = new T.Color(1, 1, 1);
const LETTER = { serif: 'Georgia, "Times New Roman", serif', sans: '"Segoe UI", "Helvetica Neue", Arial, sans-serif' };
/** Tekst op een winkelbord, kleiner tot hij past. */
function bordtekst(s, tekst, soort) {
  return (c, w, h) => {
    c.fillStyle = s.b;
    c.fillRect(0, 0, w, h);
    let m = h * 0.62;
    c.textBaseline = 'middle';
    const font = () => (c.font = `600 ${m}px ${LETTER[s.f || 'sans']}`);
    font();
    const p = h * 0.74,
      vrij = w - p - h * 0.75;
    let b = c.measureText(tekst).width;
    if (b > vrij) ((m *= vrij / b), font(), (b = c.measureText(tekst).width));
    const x = Math.max(h * 0.18, (w - b - p - h * 0.2) / 2);
    picto(c, soort, x, (h - p) / 2, p, s.l);
    c.fillStyle = s.l;
    c.fillText(tekst, x + p + h * 0.2, h * 0.53);
  };
}
const HOUT = kleur('#6f6a62'),
  DEUR = kleur('#20282c'),
  STEEN = kleur('#8b867c');
/** Ruit met de etalage die bij de winkel past. */
function etalage(g, ruit, s, x0, x1, y0, y1, nr) {
  const i = Math.max(0, VAKKEN.indexOf(s.e)),
    rijen = Math.ceil(VAKKEN.length / RIJ),
    w = x1 - x0,
    deel = Math.min(1, w / ((y1 - y0) * 1.6)),
    schuif = (1 - deel) * ((nr * 0.618) % 1),
    u0 = ((i % RIJ) + 0.004 + schuif * 0.992) / RIJ,
    u1 = u0 + (deel * 0.992) / RIJ,
    v1 = 1 - (Math.floor(i / RIJ) + 0.004) / rijen,
    v0 = 1 - (Math.floor(i / RIJ) + 0.996) / rijen;
  ruit.vlak([x0, y0, 0.05], [x1, y0, 0.05], [x1, y1, 0.05], [x0, y1, 0.05], wit, [u0, v0, u1, v1]);
  const k = kleur(s.k);
  g.blok((x0 + x1) / 2, y0 - 0.035, 0.07, w + 0.14, 0.07, 0.16, k);
  g.blok((x0 + x1) / 2, y1 + 0.035, 0.07, w + 0.14, 0.07, 0.14, k);
  for (const x of [x0 - 0.035, x1 + 0.035]) g.blok(x, (y0 + y1) / 2, 0.07, 0.07, y1 - y0, 0.14, k);
}
function deur(g, ruit, s, x, b, h, nr) {
  etalage(g, ruit, s, x - b / 2, x + b / 2, 0.24, h, nr);
  g.blok(x, 0.13, 0.05, b, 0.2, 0.08, DEUR);
  if (b > 1.5) g.blok(x, h / 2 + 0.1, 0.09, 0.09, h - 0.2, 0.08, kleur(s.k));
  for (const o of b > 1.5 ? [-0.13, 0.13] : [b * 0.36]) g.blok(x + o, 1.12, 0.14, 0.035, 0.5, 0.035, kleur('#c9ccca'));
  g.blok(x, 0.02, 0.35, b + 0.5, 0.05, 0.6, STEEN);
}
/** Gestreepte luifel boven de pui. */
function luifel(g, x, w, y, diep, doek) {
  const n = Math.max(3, Math.round(w / 0.42)),
    val = 0.42;
  for (let i = 0; i < n; i++) {
    const a = x - w / 2 + (i * w) / n,
      b = a + w / n,
      k = kleur(doek[i % 2]);
    g.vlak([a, y - val, diep], [b, y - val, diep], [b, y, 0.08], [a, y, 0.08], k);
    g.vlak([b, y - val - 0.015, diep], [a, y - val - 0.015, diep], [a, y - 0.015, 0.08], [b, y - 0.015, 0.08], k);
    g.vlak([a, y - val - 0.17, diep], [b, y - val - 0.17, diep], [b, y - val, diep], [a, y - val, diep], k);
    g.vlak(
      [b, y - val - 0.17, diep - 0.01],
      [a, y - val - 0.17, diep - 0.01],
      [a, y - val, diep - 0.01],
      [b, y - val, diep - 0.01],
      k
    );
  }
}
/** Uithangbord dwars op de gevel. Een apotheek krijgt een groen kruis. */
function uithang(g, bord, borden, s, soort, x, y) {
  const m = 0.72;
  g.blok(x, y + m / 2 + 0.05, 0.5, 0.035, 0.035, 0.95, DEUR);
  if (soort === 'apotheek') {
    // groen kruis, van beide kanten zichtbaar
    const k = kleur('#17a04a');
    g.blok(x, y, 0.56, 0.12, m, m * 0.32, k);
    g.blok(x, y, 0.56, 0.12, m * 0.32, m, k);
    return;
  }
  const q = borden.nieuw(72, 72, (c, w, h) => {
    c.fillStyle = s.b;
    c.fillRect(0, 0, w, h);
    c.strokeStyle = s.l;
    c.lineWidth = 3;
    c.strokeRect(3, 3, w - 6, h - 6);
    picto(c, soort, 13, 13, w - 26, s.l);
  });
  g.blok(x, y, 0.56, 0.05, m + 0.06, m + 0.06, kleur(s.k));
  const a = 0.56 - m / 2,
    b = 0.56 + m / 2,
    d = m / 2;
  bord.push([q, [x + 0.03, y - d, b], [x + 0.03, y - d, a], [x + 0.03, y + d, a], [x + 0.03, y + d, b]]);
  bord.push([q, [x - 0.03, y - d, a], [x - 0.03, y - d, b], [x - 0.03, y + d, b], [x - 0.03, y + d, a]]);
}
/** Bord met de naam van de zaak boven de pui. */
function naambord(g, bord, borden, s, soort, tekst, x, y, w, h, z) {
  if (!tekst) tekst = ' ';
  const px = Math.min(1022, Math.round((72 * w) / h)),
    q = borden.nieuw(px, 72, bordtekst(s, tekst, soort));
  g.blok(x, y, z / 2, w + 0.08, h + 0.08, z, kleur(s.k));
  const d = z + 0.012;
  bord.push([
    q,
    [x - w / 2, y - h / 2, d],
    [x + w / 2, y - h / 2, d],
    [x + w / 2, y + h / 2, d],
    [x - w / 2, y + h / 2, d],
  ]);
}
/** Bouwt een hele pui of ingang uit één regel van de bouwer: plek, breedte, soort, naam en taal. */
function pui(rij, nr, g, ruit, bord, borden) {
  const [x, y, z, hoek, W, H0, soort, naam, taal, top = 9] = rij,
    s = SOORT[soort] || SOORT.winkel,
    tekst = opschrift(soort, naam, taal);
  g.plaats(x, y, z, hoek);
  ruit.plaats(x, y, z, hoek);
  const eigen = [];
  if (s.vorm === 'poort') {
    // brandweer: rode roldeuren over de hele breedte
    const n = Math.max(1, Math.floor((W - 0.6) / 4.3)),
      h = Math.min(3.9, top - 0.9),
      stap = Math.min(5, (W - 0.4) / n);
    for (let i = 0; i < n; i++) {
      const m = (i - (n - 1) / 2) * stap;
      g.blok(m, h / 2, 0.03, stap - 0.55, h, 0.06, kleur('#b3241c'));
      for (let k = 1; k < 7; k++) g.blok(m, (h * k) / 7, 0.07, stap - 0.6, 0.035, 0.03, kleur('#7e1611'));
      etalage(g, ruit, { ...s, e: 'auto', k: '#8d1a14' }, m - stap * 0.32, m + stap * 0.32, h * 0.44, h * 0.56, i);
      for (const o of [-1, 1]) g.blok(m + o * (stap / 2 - 0.2), h / 2, 0.06, 0.22, h, 0.14, kleur(s.k));
    }
    naambord(
      g,
      eigen,
      borden,
      s,
      soort,
      tekst.toUpperCase(),
      0,
      Math.min(top - 0.4, h + 0.48),
      Math.min(W - 0.6, 7),
      0.68,
      0.1
    );
  } else if (s.vorm === 'ingang') {
    const h = Math.min(2.65, H0 - 0.35),
      b = Math.min(W * 0.9, 7.2),
      db = Math.min(1.9, b * 0.6);
    deur(g, ruit, { ...s, e: s.e }, 0, db, h, nr);
    const zij = (b - db) / 2 - 0.12;
    if (zij > 0.7)
      for (const o of [-1, 1]) {
        const m = o * (db / 2 + 0.14 + zij / 2);
        etalage(g, ruit, s, m - zij / 2 + 0.05, m + zij / 2 - 0.05, 0.5, h, nr + 1 + o);
      }
    // luifel op twee kolommen, opschrift erbovenop of tegen de gevel
    const lb = b + 0.5,
      ly = h + 0.24;
    g.blok(0, ly, 0.95, lb, 0.2, 1.9, kleur(s.k));
    for (const o of [-1, 1]) g.blok(o * (lb / 2 - 0.15), ly / 2, 1.72, 0.13, ly, 0.13, kleur(s.k));
    if (s.blok)
      for (let i = 0; i < 12; i++)
        g.blok(-lb / 2 + ((i + 0.5) * lb) / 12, ly, 1.905, lb / 12 - 0.03, 0.2, 0.03, kleur(s.blok[i % s.blok.length]));
    const nb = Math.min(W - 0.2, Math.max(3.2, Math.min(9, 1.6 + tekst.length * 0.34))),
      ny = Math.min(top - 0.42, ly + 0.55);
    naambord(g, eigen, borden, s, soort, tekst, 0, ny, nb, 0.66, ny > ly + 0.5 ? 0.12 : 1.98);
    if (s.klok && top - ny > 1.3) {
      const q = borden.nieuw(72, 72, (c, w) => {
        c.fillStyle = s.k;
        c.fillRect(0, 0, w, w);
        c.fillStyle = '#fbf8ee';
        rond(c, 36, 36, 31);
        c.strokeStyle = c.fillStyle = '#1c1c1c';
        for (let i = 0; i < 12; i++)
          rond(c, 36 + Math.sin(i * 0.5236) * 25, 36 - Math.cos(i * 0.5236) * 25, i % 3 ? 1.6 : 3);
        c.lineWidth = 4;
        lijn(c, [36, 36], [22, 26]);
        c.stroke();
        c.lineWidth = 3;
        lijn(c, [36, 36], [48, 18]);
        c.stroke();
      });
      const m = Math.min(top - 0.75, ny + 1.35);
      g.blok(0, m, 0.06, 1.2, 1.2, 0.12, kleur(s.k));
      eigen.push([
        q,
        [-0.55, m - 0.55, 0.135],
        [0.55, m - 0.55, 0.135],
        [0.55, m + 0.55, 0.135],
        [-0.55, m + 0.55, 0.135],
      ]);
    }
  } else {
    // winkelpui: deur in het midden, ramen ernaast, bord eronder de verdieping
    const groot = s.vorm === 'groot',
      bh = groot ? 0.8 : 0.52,
      H = Math.max(2.5, groot ? Math.min(top - 0.15, H0 + 0.5) : H0),
      ry = H - bh - 0.24,
      db = groot ? 2.4 : W > 7.5 ? 1.7 : 1.02;
    g.blok(0, 0.16, 0.03, W, 0.32, 0.06, HOUT);
    if (W < 3.4) etalage(g, ruit, s, -W / 2 + 0.12, W / 2 - 0.12, 0.42, ry, nr);
    else {
      deur(g, ruit, s, 0, db, Math.min(ry, 2.45), nr);
      if (ry > 2.75) g.blok(0, (ry + 2.52) / 2, 0.05, db, ry - 2.52, 0.08, kleur(s.k));
      const zij = W / 2 - db / 2 - 0.24,
        n = Math.max(1, Math.round(zij / (groot ? 3 : 2.3)));
      for (const o of [-1, 1])
        for (let i = 0; i < n; i++) {
          const w = zij / n,
            m = o * (db / 2 + 0.14 + w * (i + 0.5));
          etalage(g, ruit, s, m - w / 2 + 0.05, m + w / 2 - 0.05, 0.42, ry, nr * 3 + i + (o > 0 ? 5 : 0));
        }
    }
    naambord(g, eigen, borden, s, soort, tekst, 0, H - bh / 2 - 0.06, W - 0.1, bh, 0.12);
    if (s.doek && W > 2.8)
      luifel(g, 0, W - 0.1, H - bh - 0.1, soort === 'cafe' || soort === 'restaurant' ? 1.55 : 1.15, s.doek);
    if (!groot) uithang(g, eigen, borden, s, soort, -W / 2 + 0.2, Math.min(top - 0.45, H + 0.42));
  }
  for (const b of eigen) bord.push([g.o, ...b]);
}

// klein bord naast de deur of boven het raam (15.13): een praktijk of kantoor aan huis, of een huis met een eigen naam
const PLAAT = [
  { k: '#2f2a24', b: '#24402f', l: '#f3e6c4', f: 'serif' },
  { k: '#efe8d8', b: '#f6f1e4', l: '#3a2c20', f: 'serif' },
  { k: '#4a3524', b: '#5c4029', l: '#f2e2bf', f: 'serif' },
];
const ZAAK = [
  { k: '#c9ced1', b: '#f7f8f8', l: '#22384c' },
  { k: '#23282c', b: '#2a3137', l: '#f1f3f3' },
  { k: '#d8d3c6', b: '#ffffff', l: '#7a2b22' },
];
/** Naambord aan een gebouw zonder winkelpui, zoals een school of hotel. */
function plaat([x, y, z, hoek, W, naam, zaak], g, bord, borden) {
  let som = 7;
  for (const q of naam) som = (som * 31 + q.charCodeAt(0)) >>> 0;
  const s = (zaak ? ZAAK : PLAAT)[som % 3],
    h = W > 2.6 ? 0.8 : 0.48,
    w = Math.min(W, Math.max(0.9, (naam.length * 0.5 + 1.1) * h * 0.72)),
    px = Math.min(1022, Math.round((72 * w) / h));
  g.plaats(x, y, z, hoek);
  g.blok(0, 0, 0.09, w + 0.06, h + 0.06, 0.18, kleur(s.k));
  const q = borden.nieuw(px, 72, (c, b, d) => {
    c.fillStyle = s.b;
    c.fillRect(0, 0, b, d);
    c.strokeStyle = s.l;
    c.globalAlpha = 0.55;
    c.lineWidth = 2;
    c.strokeRect(5, 5, b - 10, d - 10);
    c.globalAlpha = 1;
    let m = 42;
    const font = () => (c.font = `600 ${m}px ${LETTER[s.f || 'sans']}`);
    font();
    const l = c.measureText(naam).width;
    if (l > b - 34) ((m *= (b - 34) / l), font());
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.fillStyle = s.l;
    c.fillText(naam, b / 2, d * 0.53);
  });
  bord.push([g.o, q, [-w / 2, -h / 2, 0.192], [w / 2, -h / 2, 0.192], [w / 2, h / 2, 0.192], [-w / 2, h / 2, 0.192]]);
}

let mat = null,
  draad = null;
/** Zet de puien, knooppuntborden en hoogspanningslijnen van één tegel neer. Geeft op te ruimen dingen terug. */
export function puien(group, inst) {
  const { pui: rijen = [], knoop = [], kabel = [], plaat: platen = [] } = inst;
  delete inst.pui;
  delete inst.plaat;
  delete inst.knoop;
  delete inst.kabel;
  const eigen = [];
  if (rijen.length || knoop.length || platen.length) {
    mat ||= new T.MeshLambertMaterial({ vertexColors: true });
    const g = new Vorm(),
      ruit = new Vorm(),
      bv = new Vorm(),
      borden = new Borden(),
      bord = [];
    rijen.forEach((r, i) => pui(r, i, g, ruit, bord, borden));
    for (const r of platen) plaat(r, g, bord, borden);
    for (const [x, y, z, a, nr] of knoop) {
      g.plaats(x, y, z, a);
      g.blok(0, 1.05, 0, 0.09, 2.1, 0.09, kleur('#5d6a5f'));
      g.blok(0, 1.86, 0.06, 0.46, 0.46, 0.03, kleur('#1f7a3c'));
      const q = borden.nieuw(72, 72, (c, w) => {
        c.fillStyle = '#fbfcf8';
        c.fillRect(0, 0, w, w);
        c.fillStyle = '#1f7a3c';
        rond(c, 36, 36, 32);
        c.fillStyle = '#fff';
        c.textAlign = 'center';
        c.textBaseline = 'middle';
        c.font = `700 38px ${LETTER.sans}`;
        c.fillText(String(nr), 36, 39);
      });
      bord.push([g.o, q, [-0.2, 1.66, 0.082], [0.2, 1.66, 0.082], [0.2, 2.06, 0.082], [-0.2, 2.06, 0.082]]);
    }
    const t = borden.klaar(),
      hoog = t.image.height;
    for (const [o, q, a, b, c, d] of bord) {
      bv.o = o;
      bv.vlak(a, b, c, d, wit, [
        (q.x + 0.5) / 1024,
        1 - (q.y + q.h - 0.5) / hoog,
        (q.x + q.w - 0.5) / 1024,
        1 - (q.y + 0.5) / hoog,
      ]);
    }
    const bm = new T.MeshLambertMaterial({ map: t, emissiveMap: t, emissive: 0x222222 });
    eigen.push(t, bm);
    const gm = g.net(mat);
    if (gm) {
      gm.castShadow = true;
      gm.name = 'puien';
    }
    for (const m of [gm, ruit.net(etalages()), bv.net(bm)]) if (m) group.add(m);
  }
  if (kabel.length) {
    // zes geleiders en een bliksemdraad, doorhangend tussen de masten (maten: winkels.py, hoogspanningsmast)
    draad ||= new T.LineBasicMaterial({ color: 0x3a4146 });
    const p = [];
    for (const [x0, y0, z0, x1, y1, z1] of kabel) {
      const L = Math.hypot(x1 - x0, z1 - z0) || 1,
        nx = -(z1 - z0) / L,
        nz = (x1 - x0) / L,
        zak = Math.min(9, L * 0.028);
      for (const [o, h, d] of [
        [8.6, 23.2, 1],
        [4.7, 23.2, 1],
        [-8.6, 23.2, 1],
        [-4.7, 23.2, 1],
        [6.6, 29.2, 1],
        [-6.6, 29.2, 1],
        [0, 39.4, 0.7],
      ])
        for (let i = 0; i < 14; i++)
          for (const t of [i / 14, (i + 1) / 14])
            p.push(
              x0 + (x1 - x0) * t + nx * o,
              y0 + (y1 - y0) * t + h - zak * d * 4 * t * (1 - t),
              z0 + (z1 - z0) * t + nz * o
            );
    }
    const geo = new T.BufferGeometry();
    geo.setAttribute('position', new T.Float32BufferAttribute(p, 3));
    group.add(new T.LineSegments(geo, draad));
    eigen.push(geo);
  }
  return eigen;
}
