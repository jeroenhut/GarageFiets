// Alle sneltoetsen op één plek (15.19.1). Het fietsmenu en Instellingen tekenen deze lijst allebei, zodat ze niet uit elkaar
// lopen. Wat een toets doet staat in app3d.js; tests/toetsen.mjs kijkt of daar geen toets bij is die hier ontbreekt.

// [naam op het scherm, wat hij doet, de waarden van e.key]
export const TOETSEN = [
  [
    'Rijden',
    [
      ['Spatie', 'pauze, en weer verder', [' ']],
      ['Esc of M', 'menu, je rijdt gewoon door', ['Escape', 'm']],
      ['?', 'deze lijst', ['?', '/']],
      ['L', 'nieuwe ronde', ['l']],
      ['S', 'screenshot', ['s']],
      ['O', 'opmerking: bewaart beeld en plek', ['o']],
      ['G', 'geluid aan of uit', ['g']],
      ['9 en 0', 'geluid zachter of harder', ['9', '0']],
    ],
  ],
  [
    'Training',
    [
      ['+ en −', '2% zwaarder of lichter', ['+', '=', '-']],
      ['E', 'ERG aan of uit', ['e']],
      ['E, + en −', 'zonder training: vast vermogen, per 5 W', ['e', '+', '-']],
      ['N', 'stap overslaan (alleen losse workout)', ['n']],
    ],
  ],
  [
    'Kaart',
    [
      ['J', 'kaart van de hele route', ['j']],
      ['K', 'minimap: dichtbij, hele route, uit', ['k']],
      [', en .', 'minimap uitzoomen of inzoomen', [',', '<', '.', '>']],
    ],
  ],
  [
    'Beeld',
    [
      ['A en D', 'naar links of rechts kijken', ['a', 'd']],
      ['X', 'achterom kijken', ['x']],
      ['C', 'volgende camerastand', ['c']],
      ['[ en ]', 'camera dichterbij of verder', ['[', ']']],
      ['T', 'ander licht', ['t']],
      ['B', 'ander weer', ['b']],
      ['H', 'alle gegevens verbergen of tonen', ['h']],
      ['F', 'beelden per seconde tonen', ['f']],
    ],
  ],
  [
    'Demo en simulator',
    [
      ['↑ en ↓', 'meer of minder vermogen', ['ArrowUp', 'ArrowDown']],
      ['← en →', 'cadans (alleen simulator)', ['ArrowLeft', 'ArrowRight']],
      ['Page Down/Up', '250 m vooruit of terug (demo)', ['PageDown', 'PageUp']],
      ['N en V', 'volgend of vorig fotopunt (demo Domaso)', ['n', 'v']],
      ['P', 'fotokwaliteit (Domaso)', ['p']],
    ],
  ],
];

/** Vult een element met de lijst, per groep een tabel. */
export function tekenToetsen(el) {
  for (const [kop, rijen] of TOETSEN) {
    const groep = document.createElement('div'),
      h = document.createElement('h3'),
      tabel = document.createElement('table');
    h.textContent = kop;
    tabel.className = 'keys';
    for (const [toets, doet] of rijen) {
      const rij = tabel.insertRow();
      rij.insertCell().textContent = toets;
      rij.insertCell().textContent = doet;
    }
    groep.append(h, tabel);
    el.append(groep);
  }
}
