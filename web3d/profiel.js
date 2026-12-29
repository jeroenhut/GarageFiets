// Welke computer is dit, en wat mag het beeld kosten? (15.10)
//   desktop: er verandert niets aan het beeld van 15.9.
//   laptop:  dichtbij blijft het beeld zoals het was; verder weg wordt het eenvoudiger. Daalt de snelheid, dan gaat eerst
//            de verte omlaag, dan het tempo (30 rustige beelden per seconde in plaats van een haperende 45), en pas daarna
//            iets wat je van dichtbij ziet.
//   zuinig:  zoals laptop, maar meteen lichter en op 30.
// De keuze staat in Instellingen, Beeld. Dit bestand rekent alleen; world3d.js past het toe.

export const PROFIELEN = {
  desktop: { licht: false, tempo: null },
  laptop: {
    licht: true,
    tempo: 60,
    pixels: 1.5e6, // hooguit zoveel beeldpunten voor het 3D-beeld; 1536 x 960 (een laptop op 125%) past er net in
    drawDist: 580,
    grass: 0.7,
    density: 0.8,
    shadows: 1024,
    ver: 1500, // bomen en dorpen in de verte (verteland.js); de heuvels zelf blijven altijd staan
    verDicht: 0.5,
    nieuw: { tempo: 30, pixels: 2.1e6 }, // in het nieuwe beeld
  },
  zuinig: {
    licht: true,
    tempo: 30,
    pixels: 0.95e6,
    drawDist: 450,
    grass: 0.45,
    density: 0.7,
    shadows: 1024,
    ver: 1200,
    verDicht: 0.4,
    nieuw: { tempo: 30, pixels: 1.5e6 },
  },
};
/**
 * Het profiel zoals het nieuwe beeld het gebruikt (15.19). Een laptop gaat dan voor 30 mooie, gelijkmatige beelden: dat geeft
 * per beeld twee keer zoveel tijd. Het venster is er scherper, want taa.js bouwt het uit meerdere kleinere beelden op.
 */
export const metNieuwBeeld = p => ({ ...p, ...p.nieuw });

// ------------------------------------------------------------------ schaduw in het nieuwe beeld
// Een schaduwvak is een eigen schaduwkaart voor een stuk van het zicht: van het einde van het vorige vak tot `tot` meter.
//   maat          beeldpunten van de kaart, in de breedte en de hoogte
//   elke, fase    teken dit vak elk zoveelste beeld, en welk beeld van die ronde
//   ruim, draai   eerder tekenen als de camera zoveel meter of radialen verder is
//   af, zacht     afstand tot het oppervlak en zachtheid: een grover vak heeft grotere schaduwpunten
// De laptop heeft twee vakken in plaats van vier: elk voorwerp gaat dan in hooguit twee kaarten. Het voorste is scherp genoeg
// voor de wielen in de schaduw van je fiets, daar kijk je de hele rit naar. Tot en met 15.18 kreeg hij in het nieuwe beeld de vier grote van de desktop.
export const SCHADUW = {
  vol: [
    { tot: 16, maat: 2048, elke: 1, fase: 0, ruim: 0, draai: 0, af: 0.025, zacht: 2.6 },
    { tot: 52, maat: 2048, elke: 2, fase: 1, ruim: 2.5, draai: 0.07, af: 0.06, zacht: 1.7 },
    { tot: 150, maat: 2048, elke: 4, fase: 2, ruim: 8, draai: 0.07, af: 0.16, zacht: 1.3 },
    { tot: 420, maat: 2048, elke: 8, fase: 4, ruim: 22, draai: 0.07, af: 0.42, zacht: 1.1 },
  ],
  licht: [
    { tot: 18, maat: 1536, elke: 1, fase: 0, ruim: 0, draai: 0, af: 0.032, zacht: 1.8 },
    { tot: 150, maat: 1024, elke: 3, fase: 1, ruim: 5, draai: 0.07, af: 0.28, zacht: 1.1 },
  ],
};
/** Waar begint elk vak, in meters van de camera? */
export const beginVan = vakken => vakken.map((_, i) => (i ? vakken[i - 1].tot : 0));
/** Kopie van een profiel, zodat een wijziging tijdens de rit nooit in de tabel terechtkomt. */
export const profielVoor = naam => ({ naam, ...PROFIELEN[naam] });
/** keuze: 'auto', 'desktop', 'laptop' of 'zuinig' uit de instellingen; soort: uitkomst van herken(). */
export function kiesProfiel(keuze, soort) {
  if (Object.hasOwn(PROFIELEN, keuze)) return keuze;
  return soort === 'laptop' ? 'laptop' : 'desktop';
}

// ------------------------------------------------------------------ videokaart herkennen
const merkVan = s =>
  /nvidia|geforce|quadro/i.test(s)
    ? 'nvidia'
    : /intel/i.test(s)
      ? 'intel'
      : /\bamd\b|\bati\b|radeon/i.test(s)
        ? 'amd'
        : /qualcomm|adreno/i.test(s)
          ? 'qualcomm'
          : /apple/i.test(s)
            ? 'apple'
            : '';
/**
 * vendor en arch komen van WebGPU, naam van WebGL ('ANGLE (AMD, AMD Radeon(TM) 780M Graphics (0x000015BF) Direct3D11 ...)').
 * WebGPU alleen is niet genoeg: een ingebouwde Radeon 780M en een losse RX 7600 heten daar allebei 'amd, rdna-3'.
 * Geeft 'software', 'laptop' (ingebouwde of heel lichte videochip), 'desktop' (losse kaart) of 'onbekend'.
 */
export function herken({ vendor = '', arch = '', naam = '' } = {}) {
  if (/swiftshader|llvmpipe|software|microsoft basic/i.test(`${arch} ${naam}`)) return 'software';
  const merk = merkVan(vendor) || merkVan(naam);
  // Een computer met twee chips kan WebGL op de ene en WebGPU op de andere draaien. Dan zegt de naam niets over het beeld.
  if (merkVan(naam) !== merk) naam = '';
  const nr = parseInt(/0x0*([0-9a-f]{4})\b/i.exec(naam)?.[1] || '0', 16),
    reeks = nr >> 8;
  if (merk === 'nvidia') return /\bMX ?\d{3}\b/i.test(naam) ? 'laptop' : 'desktop';
  if (merk === 'intel') {
    // losse kaarten: Arc A (0x4F, 0x56) en Arc B (0xE2). 'Arc' zonder zo'n nummer is ook de naam van ingebouwde chips.
    if (nr) return [0x4f, 0x56, 0xe2].includes(reeks) ? 'desktop' : 'laptop';
    if (/\barc\b.*\b(A[357]\d0M?|B5[78]0|pro [AB]\d0)\b/i.test(naam)) return 'desktop';
    return /12.?hp|hpg/i.test(arch) ? 'desktop' : 'laptop';
  }
  if (merk === 'amd') {
    // ingebouwd in de processor: nummers 0x11 t/m 0x19 en 0x98 t/m 0x9F
    if (nr) return (reeks >= 0x11 && reeks <= 0x19) || (reeks >= 0x98 && reeks <= 0x9f) ? 'laptop' : 'desktop';
    if (/\bRX ?\d{3,4}|\bRX Vega (56|64)|Radeon (VII|Pro)|\bR9\b|\bHD\b/i.test(naam)) return 'desktop';
    if (/\b[1-9]\d0M\b|\b80[4-6]0S\b|Vega ?\d*|Radeon(\(TM\))? (R\d )?Graphics/i.test(naam)) return 'laptop';
    return 'onbekend';
  }
  return merk ? 'laptop' : 'onbekend';
}
/** Korte naam van de videochip voor het scherm en het logboek. */
export function korteNaam(naam) {
  const m = /^ANGLE \([^,]*, (.*?)(?: \(0x[0-9a-f]+\))?(?: Direct3D.*| \(.*|, .*)?\)$/i.exec(naam || '');
  return (m ? m[1] : naam || '').replace(/\((TM|R)\)/gi, '').trim();
}

function webglNaam() {
  try {
    const gl = document.createElement('canvas').getContext('webgl2', { powerPreference: 'high-performance' }),
      naam = gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL);
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return naam || '';
  } catch {
    return '';
  }
}
/** Deze computer: { soort, naam }. info = adapterInfo van WebGPU als die er al is. */
export async function computer(info) {
  if (!info)
    try {
      info = (await navigator.gpu?.requestAdapter({ powerPreference: 'high-performance' }))?.info;
    } catch {}
  const { vendor = '', architecture: arch = '' } = info || {},
    naam = webglNaam(),
    past = naam && (!merkVan(vendor) || merkVan(vendor) === merkVan(naam));
  return { soort: herken({ vendor, arch, naam }), naam: past ? korteNaam(naam) : `${vendor} ${arch}`.trim() };
}

// ------------------------------------------------------------------ beeldpunten en tempo
/** Hoogste beeldverhouding waarmee een venster van w x h (CSS-maat) onder `pixels` beeldpunten blijft. */
export function pixelGrens(w, h, pixels, basis) {
  if (!pixels || !(w > 0 && h > 0)) return basis;
  return Math.min(basis, Math.sqrt(pixels / (w * h)));
}
/**
 * Teken elk hoeveelste schermbeeld? Alleen hele delen geven een gelijkmatig beeld: 30 op een scherm van 144 Hz wordt 28,8
 * (elk vijfde), en 60 op 90 Hz blijft 90. 1 = elk beeld.
 */
export const deelVoor = (hz, doel) => (doel ? Math.max(1, Math.floor(hz / doel + 0.4)) : 1);
/** Laat beelden door in het gekozen tempo. Een beeld dat te laat komt verschuift de volgende, er wordt nooit ingehaald. */
export class Tempo {
  laatste = -Infinity;
  mag(nu, hz, doel) {
    const deel = deelVoor(hz, doel),
      scherm = 1000 / hz;
    if (deel > 1 && nu >= this.laatste && nu - this.laatste < (deel - 0.4) * scherm) return false;
    this.laatste = nu;
    return true;
  }
}
/** Gras op een laptop: vlak bij de fietser vol, verderop dunner. Samen kost het evenveel als overal `gras`. */
export const grasDeel = (gras, stroken) => (stroken >= -1 && stroken <= 2 ? Math.min(1, gras * 1.35) : gras * 0.65);
