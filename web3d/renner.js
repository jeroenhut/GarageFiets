// De renner (15.5): één lichaam met skelet, in één tekenopdracht. De vorm en de platen komen uit tools/mensen (MakeHuman,
// CC0; schoenen en handen uit REZVIVO). De app kleurt de stof zelf in: elke pixel van -vlak.png zegt welke soort stof het is
// (R) en hoe licht of donker (G). Alle maten in meters, stelsel van de fiets: vooruit = -z, links = -x.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, y, z),
  pi = Math.PI;
const SOORT =
  'huid lip haar trui bies opdruk broek paneel broekopdruk sok sokstreep handschoen handopdruk schoen zool helm helmbinnen helmbies lens montuur riem nagel arm knie scheen nek zoom'.split(
    ' '
  );
/* Kleding per jaargetijde: welke stukken huid bedekt zijn. */
export const KLEDING = {
  zomer: { schoen: '#f4f5f6' },
  lente: { arm: 1, knie: 1, schoen: '#f4f5f6' },
  herfst: { arm: 1, knie: 1, scheen: 1, schoen: '#d9dde2' },
  winter: { arm: 2, knie: 1, scheen: 1, nek: 1, sok: 1, schoen: '#161b24' },
};
// ruwheid en metaal per soort; de rest is stof
const GLANS = {
  huid: [0.56, 0],
  arm: [0.56, 0],
  knie: [0.56, 0],
  scheen: [0.56, 0],
  nek: [0.58, 0],
  lip: [0.42, 0],
  haar: [0.6, 0],
  helm: [0.24, 0.04],
  helmbies: [0.3, 0.04],
  helmbinnen: [0.85, 0],
  lens: [0.07, 0.55],
  montuur: [0.35, 0.1],
  schoen: [0.36, 0.02],
  zool: [0.4, 0.1],
  nagel: [0.35, 0],
};
const hex = c => {
  const k = parseInt(new THREE.Color(c).getHexString(), 16);
  return [k >> 16, (k >> 8) & 255, k & 255];
};
const meng = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

/** Kleuren van de kleding per jaargetijde, met de eigen kleuren van de gebruiker. */
function palet(c, vrouw) {
  const st = KLEDING[c.seizoen] || KLEDING.zomer;
  const trui = hex(!c.jersey || c.jersey === '#1f6feb' ? (vrouw ? '#d8423f' : '#0a8f9c') : c.jersey),
    donker = hex(!c.jersey2 || c.jersey2 === '#0b2f6b' ? (vrouw ? '#6d1a37' : '#10304f') : c.jersey2),
    broek = hex(!c.shorts || c.shorts === '#15171a' ? '#171b23' : c.shorts),
    huid = hex(c.skin || '#d9a582'),
    accent = vrouw ? [255, 205, 144] : [154, 242, 228],
    wit = [244, 247, 247];
  const warm = meng(broek, [70, 78, 92], 0.16);
  const mouw = st.arm === 2 ? meng(trui, donker, 0.22) : warm;
  return {
    trui,
    donker,
    kleur: {
      huid,
      lip: meng(huid, [168, 74, 70], 0.5),
      haar: vrouw ? [92, 52, 32] : [50, 36, 30],
      bies: accent,
      opdruk: wit,
      broek,
      paneel: donker,
      broekopdruk: meng(broek, [120, 132, 150], 0.16),
      sok: st.sok ? broek : wit,
      sokstreep: st.sok ? warm : donker,
      handschoen: [28, 32, 40],
      handopdruk: accent,
      schoen: hex(c.shoes || st.schoen),
      zool: [24, 26, 30],
      helm: hex(c.helmet || '#f2f3f4'),
      helmbinnen: [20, 24, 31],
      helmbies: donker,
      lens: c.lens === 'split' ? [214, 92, 40] : [22, 74, 120],
      montuur: [16, 18, 22],
      riem: [22, 25, 31],
      nagel: meng(huid, [240, 190, 180], 0.4),
      arm: st.arm ? mouw : huid,
      knie: st.knie ? warm : huid,
      scheen: st.scheen ? warm : huid,
      nek: st.nek ? donker : huid,
      zoom: donker,
    },
    bloot: { huid: 1, lip: 1, nagel: 1, arm: !st.arm, knie: !st.knie, scheen: !st.scheen, nek: !st.nek },
  };
}

const beelden = new Map();
/** Laadt een plaatje één keer. */
function beeld(url) {
  if (!beelden.has(url))
    beelden.set(
      url,
      fetch(url)
        .then(r => {
          if (!r.ok) throw Error(url + ' ' + r.status);
          return r.blob();
        })
        .then(b => createImageBitmap(b, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }))
        .catch(e => {
          beelden.delete(url);
          throw e;
        })
    );
  return beelden.get(url);
}
function doek(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}

/** Kleurt de kleding in: materiaal met kleur, ruwheid en reliëf. */
async function kleed(plaats, soort, c) {
  const [vlak, relief] = await Promise.all([beeld(plaats(soort + '-vlak.png')), beeld(plaats(soort + '-relief.jpg'))]);
  const S = vlak.width,
    bron = doek(S, S),
    x = bron.getContext('2d', { willReadFrequently: true });
  x.drawImage(vlak, 0, 0);
  const beeldpunten = x.getImageData(0, 0, S, S),
    d = beeldpunten.data,
    p = palet(c, soort === 'vrouw');
  // per soort 256 kleuren van tevoren, dan is het inkleuren alleen opzoeken
  const lut = new Uint32Array(32 * 256),
    glans = new Uint32Array(32);
  SOORT.forEach((k, i) => {
    const bloot = p.bloot[k],
      basis = p.kleur[k];
    for (let g = 0; g < 256; g++) {
      let q;
      if (k === 'trui') q = meng(meng(p.trui, [255, 255, 255], 0.1 * (1 - g / 255)), p.donker, (g / 255) ** 1.6);
      else {
        const t = (g - 128) / 128;
        q = basis.map((v, j) => v * (1 + t * (bloot ? [0.55, 0.72, 0.8][j] : k === 'haar' ? 0.9 : 0.25)));
      }
      const [r, gr, b] = q.map(v => Math.max(0, Math.min(255, Math.round(v))));
      lut[i * 256 + g] = (255 << 24) | (b << 16) | (gr << 8) | r;
    }
    const huid = 'arm knie scheen nek'.includes(k) && !bloot;
    const [ruw, metaal] = (!huid && GLANS[k]) || [0.82, 0];
    glans[i] = (255 << 24) | (Math.round(metaal * 255) << 16) | (Math.round(ruw * 255) << 8) | 255;
  });
  const uit = new Uint32Array(d.buffer),
    ruw = new Uint32Array(uit.length);
  for (let i = 0; i < uit.length; i++) {
    const v = uit[i];
    uit[i] = lut[((v & 31) << 8) | ((v >> 8) & 255)];
    ruw[i] = glans[v & 31];
  }
  x.putImageData(beeldpunten, 0, 0);
  const g = doek(S, S);
  g.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(ruw.buffer), S, S), 0, 0);
  const klein = doek(S / 2, S / 2);
  klein.getContext('2d').drawImage(g, 0, 0, S / 2, S / 2);
  const plaat = (im, srgb) => {
    const t = new THREE.CanvasTexture(im);
    t.flipY = false;
    t.anisotropy = 8;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  const r = doek(relief.width, relief.height);
  r.getContext('2d').drawImage(relief, 0, 0);
  const glad = plaat(klein);
  return new THREE.MeshStandardMaterial({
    name: 'Renner',
    map: plaat(bron, true),
    normalMap: plaat(r),
    roughnessMap: glad,
    metalnessMap: glad,
    roughness: 1,
    metalness: 1,
    vertexColors: true,
    side: THREE.DoubleSide,
  });
}

/** Net uit de glb, met alleen de gekozen helm. De puntkleur is schaduw in hoeken; de vierde waarde zegt bij welke helm een punt hoort. */
function net(bron, aero) {
  if (bron.userData[aero]) return bron.userData[aero];
  const g = bron.clone(),
    c = g.attributes.color,
    ix = g.index.array,
    weg = aero ? 1 : 2,
    tri = [];
  const deel = i => Math.round(c.getW(i) * 3); // 3 = altijd, 1 = gewone helm, 2 = aerohelm
  for (let i = 0; i < ix.length; i += 3) if (deel(ix[i]) !== weg) tri.push(ix[i], ix[i + 1], ix[i + 2]);
  g.setIndex(new THREE.BufferAttribute(Uint16Array.from(tri), 1));
  const licht = new Uint8Array(c.count * 4);
  for (let i = 0; i < c.count; i++) {
    const a = 255 * (0.34 + 0.66 * Math.pow(c.getX(i), 0.9));
    licht.set([a, a, a, 255], i * 4);
  }
  g.setAttribute('color', new THREE.BufferAttribute(licht, 4, true));
  return (bron.userData[aero] = g);
}

const draai = new THREE.Matrix4(),
  hulp = new THREE.Matrix4();
/** Draaiing die richting d0 (met dwarsrichting n0) op d1 (n1) legt. */
function richt(q, d0, n0, d1, n1) {
  const as = (m, d, n) => {
    const x = d.clone().normalize(),
      z = n.clone().addScaledVector(x, -n.dot(x)).normalize();
    return m.makeBasis(x, V(0, 0, 0).crossVectors(z, x), z);
  };
  as(draai, d1, n1);
  as(hulp, d0, n0);
  return q.setFromRotationMatrix(draai.multiply(hulp.transpose()));
}
export function knik(A, C, l1, l2, pool) {
  const AC = C.clone().sub(A),
    d = Math.min(AC.length(), l1 + l2 - 1e-4),
    u = AC.normalize(),
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d),
    dwars = pool.clone().addScaledVector(u, -pool.dot(u)).normalize();
  return A.clone()
    .addScaledVector(u, a)
    .addScaledVector(dwars, Math.sqrt(Math.max(0, l1 * l1 - a * a)));
}

/** De renner op de fiets: een skelet dat elke stand van trapas en stuur aankan. */
export class Renner {
  constructor(bron, materiaal, aero) {
    const skin = bron.getObjectByProperty('isSkinnedMesh', true);
    this.root = new THREE.Group();
    this.bot = {};
    this.rust = {};
    const botten = skin.skeleton.bones.map(b => {
      const k = new THREE.Bone();
      k.name = b.name;
      k.position.copy(b.position);
      this.bot[b.name] = k;
      this.rust[b.name] = b.position.clone();
      this.root.add(k);
      return k;
    });
    const mesh = (this.mesh = new THREE.SkinnedMesh(net(skin.geometry, aero), materiaal));
    mesh.name = 'Renner';
    mesh.frustumCulled = false;
    mesh.bind(
      new THREE.Skeleton(
        botten,
        skin.skeleton.boneInverses.map(m => m.clone())
      ),
      new THREE.Matrix4()
    );
    this.root.add(mesh);
    const r = this.rust;
    this.lengte = [
      r.DijR.distanceTo(r.ScheenR),
      r.ScheenR.distanceTo(r.VoetR),
      r.BovenarmR.distanceTo(r.OnderarmR),
      r.OnderarmR.distanceTo(r.HandR),
    ];
    this.vlak = {}; // dwarsrichting van arm en been in de bindstand
    for (const s of ['L', 'R']) {
      const n = (a, b, c) => V(0, 0, 0).crossVectors(b.clone().sub(a), c.clone().sub(b)).normalize();
      this.vlak['arm' + s] = n(r['Bovenarm' + s], r['Onderarm' + s], r['Hand' + s]);
      this.vlak['been' + s] = n(r['Dij' + s], r['Scheen' + s], r['Voet' + s]);
      this.vlak['pool' + s] = r['Onderarm' + s]
        .clone()
        .addScaledVector(r['Bovenarm' + s], -0.5)
        .addScaledVector(r['Hand' + s], -0.5);
    }
  }
  zet(naam, plek, q) {
    const b = this.bot[naam];
    b.position.copy(plek);
    if (q) b.quaternion.copy(q);
  }
  /** Romp, hoofd en staart. ang = kruk, kijk en leun = blik en schuinte in de bocht. */
  romp(ang, kijk, leun) {
    const r = this.rust,
      Q = (x, y, z) => new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z, 'YXZ'));
    const s = Math.sin(ang);
    const qb = Q(0, 0.012 * Math.cos(ang), 0.017 * s),
      pb = r.Bekken.clone().add(V(0.004 * s, 0, 0));
    const qr = Q(0.004 * Math.sin(ang * 2), 0.016 * Math.cos(ang), -0.012 * s),
      pr = r.Borst.clone().sub(r.Bekken).applyQuaternion(qb).add(pb);
    this.zet('Bekken', pb, qb);
    this.zet('Borst', pr, qr);
    const op = k => r[k].clone().sub(r.Borst).applyQuaternion(qr).add(pr);
    const aan = k => r[k].clone().sub(r.Bekken).applyQuaternion(qb).add(pb);
    const nek = op('Nek'),
      qn = Q(0, -0.34 * kijk, -0.25 * leun);
    this.zet('Nek', nek, qn);
    const hoofd = r.Hoofd.clone().sub(r.Nek).applyQuaternion(qn).add(nek),
      qh = Q(0.012 * Math.sin(ang * 2), 0.012 * s - 0.75 * kijk, -0.6 * leun);
    this.zet('Hoofd', hoofd, qh);
    const staart = r.Staart.clone().sub(r.Hoofd).applyQuaternion(qh).add(hoofd);
    this.zet('Staart', staart, qh.clone().multiply(Q(0.05 * Math.sin(ang * 2), 0.13 * Math.sin(ang + 0.7), 0)));
    return { op, aan };
  }
  /**
   * Buigt een arm of been zodat hand of voet precies op zijn plek komt (inverse kinematica): begin en eind liggen
   * vast, de knie of elleboog volgt.
   */
  ledemaat(soort, s, A, C, a, b, qc) {
    const r = this.rust,
      been = soort === 'been',
      [x, y, z] = been ? ['Dij' + s, 'Scheen' + s, 'Voet' + s] : ['Bovenarm' + s, 'Onderarm' + s, 'Hand' + s];
    const K = knik(A, C, a, b, been ? V(s === 'L' ? -0.034 : 0.034, 0.23, -1) : this.vlak['pool' + s]);
    const n0 = this.vlak[soort + s],
      n1 = V(0, 0, 0).crossVectors(K.clone().sub(A), C.clone().sub(K));
    if (n1.dot(n0) < 0) n1.negate();
    const q = new THREE.Quaternion();
    this.zet(x, A, richt(q, r[y].clone().sub(r[x]), n0, K.clone().sub(A), n1));
    this.zet(y, K, richt(q, r[z].clone().sub(r[y]), n0, C.clone().sub(K), n1));
    this.zet(z, C, qc);
    return K;
  }
  weg() {
    const m = this.mesh.material;
    for (const k of ['map', 'normalMap', 'roughnessMap']) m[k]?.dispose();
    m.dispose();
    this.mesh.skeleton.dispose();
  }
}
export async function maakRenner(laad, plaats, soort, c) {
  const [bron, materiaal] = await Promise.all([laad(soort + '.glb'), kleed(plaats, soort, c)]);
  return new Renner(bron, materiaal, c.shell === 'aero');
}
export { V, pi };
