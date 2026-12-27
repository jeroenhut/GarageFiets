// Verre bosrand (15.0): drie lagen boomkruinen aan de horizon die steeds verder in de nevel oplossen. Schuift met de
// fietser mee, zoals de lucht; echte bergen (far.glb) staan ervoor en dekken hem af.
import * as T from 'three';

// WebGL kent alleen een mist tussen 'near' en 'far'. Hier komt dezelfde lichte nevel bij als in beeld.js (WebGPU), anders is
// het land op 1 tot 5 km één helder groen vlak.
T.ShaderChunk.fog_fragment = T.ShaderChunk.fog_fragment.replace(
  'smoothstep( fogNear, fogFar, vFogDepth );',
  `1.0 - (1.0 - smoothstep( fogNear, fogFar, vFogDepth )) * (0.64 + 0.36 * exp( -max( 0.0, vFogDepth - 25.0 ) * 20.0 / fogFar ));`
);

const LAGEN = [
  // straal (m), hoogte (m), hoe ver al opgelost in de nevel, maat van de kruinen
  // Buiten het verre landschap (far.py, tot 14 km), anders staat het bos voor de bergen.
  // Net zo ver opgelost als het land ervoor: tot en met 15.3 staken ze er donker bovenuit.
  [18600, 430, 0.95, 0.62],
  [17200, 330, 0.9, 0.8],
  [15800, 225, 0.84, 1],
];
/** Tekent een rij boomkruinen als silhouet. */
function silhouet(maat, zaad) {
  const w = 2048,
    h = 128,
    c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const x = c.getContext('2d');
  let a = zaad;
  const r = () => (a = (a * 16807) % 2147483647) / 2147483647;
  const p = [r() * 6, r() * 6, r() * 6],
    // golvende heuvels die links en rechts op elkaar aansluiten
    Y = q => {
      const t = (q / w) * Math.PI * 2;
      return h * (0.5 - 0.17 * Math.sin(t * 2 + p[0]) - 0.1 * Math.sin(t * 5 + p[1]) - 0.05 * Math.sin(t * 11 + p[2]));
    };
  x.fillStyle = '#fff';
  x.beginPath();
  x.moveTo(0, h);
  for (let q = 0; q <= w; q += 4) x.lineTo(q, Y(q) + 9);
  x.lineTo(w, h);
  x.fill();
  for (let q = 0; q < w; q += (3 + r() * 9) * maat) {
    if (Math.sin((q / w) * 44 + p[1]) > 0.72) continue; // hier en daar een open plek
    const s = (5 + r() * 8) * maat,
      hoog = r() < 0.16 ? 1.9 : 1.1;
    for (const o of [0, w, -w]) {
      x.beginPath();
      x.ellipse(q + o, Y(q) + 7 - s * hoog * 0.55, s, s * hoog, 0, 0, 7);
      x.fill();
    }
  }
  const t = new T.CanvasTexture(c);
  t.wrapS = T.RepeatWrapping;
  t.repeat.set(3, 1);
  t.anisotropy = 4;
  return t;
}
/** Drie ringen bosrand aan de horizon. */
export function bosrand(scene) {
  const groep = new T.Group();
  groep.name = 'Verre bosrand';
  const lagen = LAGEN.map(([straal, hoog, op, maat], i) => {
    const mat = new T.MeshBasicMaterial({
      map: silhouet(maat, 71 + i * 313),
      alphaTest: 0.5,
      side: T.BackSide,
      fog: false,
    });
    const m = new T.Mesh(new T.CylinderGeometry(straal, straal, hoog, 72, 1, true).translate(0, hoog / 2 - 70, 0), mat);
    m.rotation.y = i * 1.9;
    m.renderOrder = -1;
    m.frustumCulled = false;
    m.userData.op = op;
    groep.add(m);
    return m;
  });
  scene.add(groep);
  return {
    groep,
    /** nevel = kleur van de lucht vlak boven de horizon, donker = kleur van het bos in de verte */
    kleur(nevel, donker) {
      for (const m of lagen) m.material.color.copy(donker).lerp(nevel, m.userData.op);
    },
  };
}
