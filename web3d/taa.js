// Vloeiende randen (13.4): temporele anti-aliasing met opschaling, alleen in het nieuwe beeld (beeld.js).
// Elk beeld kijkt de camera een fractie van een beeldpunt anders. Door de laatste beelden over elkaar te leggen krijgt elke
// rand, elk blad en elke grasspriet veel meer meetpunten dan er beeldpunten zijn. Daardoor kan het beeld ook op een lagere
// schaal worden getekend (setScale) en toch op volle scherpte verschijnen: hetzelfde idee als DLSS, maar zonder AI.
//
// Eigen uitwerking naar TRAANode/TAAUNode van three.js (MIT) en de lezingen van Karis (2014) en Salvi (2016). Verschillen:
// - geen aparte bewegingskaart: de beweging volgt uit de diepte en de vorige camera. Wind in blad en gras telt zo niet als
//   beweging, en er hoeft niets extra te worden getekend;
// - de fietser beweegt met de camera mee. Beeldpunten binnen zijn 'doos' volgen zijn eigen verplaatsing, anders zou hij
//   een spook achter zich aan trekken. De mengkaart onthoudt in het alfakanaal waar hij stond;
// - het oude beeld wordt met een scherp filter (Catmull-Rom) opgehaald, anders wordt het tijdens het rijden wazig.
import {
  HalfFloatType,
  Vector2,
  Vector3,
  RenderTarget,
  RendererUtils,
  QuadMesh,
  NodeMaterial,
  Node,
} from 'three/webgpu';
import { NodeUpdateType, Matrix4, LinearFilter } from 'three/webgpu';
import {
  Fn,
  If,
  float,
  vec2,
  vec3,
  vec4,
  ivec2,
  uv,
  max,
  min,
  mix,
  exp,
  texture,
  uniform,
  passTexture,
  context,
  getViewPosition,
  OnBeforeRenderPipeline,
  OnAfterRenderPipeline,
} from 'three/tsl';

const quad = new QuadMesh(),
  maat = new Vector2();
let bewaard;

// Halton(2, 3): zestien plekken, gelijkmatig verdeeld binnen één beeldpunt
const halton = (i, b) => {
  let f = 1,
    r = 0;
  for (; i > 0; i = Math.floor(i / b)) r += (f /= b) * (i % b);
  return r;
};
const PLEKKEN = Array.from({ length: 16 }, (_, i) => [halton(i + 1, 2) - 0.5, halton(i + 1, 3) - 0.5]);

// Mengen gebeurt in samengedrukte helderheid (zon en lampen overstemmen anders de buren) en in YCoCg (strakkere grens).
const druk = c => c.div(max(c.r, c.g, c.b).add(1));
const ycc = c =>
  vec3(
    c.r.mul(0.25).add(c.g.mul(0.5)).add(c.b.mul(0.25)),
    c.r.sub(c.b).mul(0.5),
    c.g.mul(0.5).sub(c.r.add(c.b).mul(0.25))
  );
const rgb = c => vec3(c.x.add(c.y).sub(c.z), c.x.add(c.z), c.x.sub(c.y).sub(c.z));
/** Van de mengkaart terug naar gewoon licht. */
export const ontdruk = c => {
  const v = c.max(0).min(0.9995);
  return v.div(max(v.r, v.g, v.b).oneMinus());
};

/**
 * Vloeiende randen: elk beeld wordt een fractie verschoven en gemengd met de vorige. Zo is een lagere tekenschaal
 * ook bijna niet te zien.
 */
class TaaNode extends Node {
  static get type() {
    return 'GfTaaNode';
  }
  constructor(beeld, diepte, camera) {
    super('vec4');
    Object.assign(this, { beeld, diepte, camera });
    this.updateBeforeType = NodeUpdateType.FRAME;
    this.beurt = 0;
    this.fris = true; // geen bruikbaar oud beeld (start, sprong, ander venster)
    const doel = naam => {
      const t = new RenderTarget(1, 1, { depthBuffer: false, type: HalfFloatType });
      t.texture.name = naam;
      t.texture.minFilter = t.texture.magFilter = LinearFilter;
      return t;
    };
    this.oud = doel('taa.oud');
    this.nieuw = doel('taa.nieuw');
    this.materiaal = new NodeMaterial();
    this.materiaal.name = 'taa';
    this.uit = passTexture(this, this.nieuw.texture);
    this.u = {
      tik: uniform(new Vector2()), // verschuiving van dit beeld, in beeldpunten
      proj: uniform(new Matrix4()),
      projInv: uniform(new Matrix4()),
      terug: uniform(new Matrix4()), // camera nu -> camera vorig beeld
      naarFietser: uniform(new Matrix4()),
      vanFietser: uniform(new Matrix4()),
      doosMin: uniform(new Vector3(-0.75, 0.045, -1.25)),
      doosMax: uniform(new Vector3(0.75, 2.25, 1.25)),
      fietser: uniform(0),
      oud: uniform(0), // 0 = begin opnieuw
    };
    this.vorige = { cam: new Matrix4(), camInv: new Matrix4(), fiets: new Matrix4(), heeft: false };
    this.fietser = null; // Object3D
  }
  /** Vóór het tekenen: matrices van nu en van het vorige beeld klaarzetten. In dubbele precisie, want de wereld is groot. */
  beweeg() {
    const { u, vorige: v, camera } = this;
    camera.updateMatrixWorld();
    u.proj.value.copy(camera.projectionMatrix);
    u.projInv.value.copy(camera.projectionMatrixInverse);
    const f = this.fietser?.parent && this.fietser.visible ? this.fietser : null;
    f?.updateWorldMatrix(true, false);
    if (v.heeft) {
      u.terug.value.multiplyMatrices(v.camInv, camera.matrixWorld);
      if (f) {
        u.naarFietser.value.copy(f.matrixWorld).invert().multiply(camera.matrixWorld);
        u.vanFietser.value.multiplyMatrices(v.camInv, v.fiets);
      }
      // een sprong (andere plek op de route, andere camera) heeft niets aan het vorige beeld
      const m = u.terug.value.elements;
      if (Math.hypot(m[12], m[13], m[14]) > 12 || m[10] < 0.7) this.fris = true;
    }
    u.fietser.value = f ? 1 : 0;
    v.cam.copy(camera.matrixWorld);
    v.camInv.copy(camera.matrixWorldInverse);
    if (f) v.fiets.copy(f.matrixWorld);
    v.heeft = true;
  }
  tikAan() {
    const b = this.beeld.renderTarget,
      p = PLEKKEN[this.beurt++ % PLEKKEN.length];
    this.beweeg();
    this.u.tik.value.set(p[0], p[1]);
    this.camera.setViewOffset(b.width, b.height, p[0], p[1], b.width, b.height);
  }
  tikUit() {
    this.camera.clearViewOffset();
  }
  /** Rekent voor elk beeld het nieuwe mengsel uit. Na een andere venstermaat beginnen we opnieuw. */
  updateBefore({ renderer }) {
    bewaard = RendererUtils.resetRendererState(renderer, bewaard);
    renderer.getDrawingBufferSize(maat);
    if (this.nieuw.width !== maat.x || this.nieuw.height !== maat.y) {
      this.nieuw.setSize(maat.x, maat.y);
      this.oud.setSize(maat.x, maat.y);
      this.fris = true;
    }
    this.u.oud.value = this.fris ? 0 : 1;
    this.fris = false;
    renderer.setRenderTarget(this.nieuw);
    quad.material = this.materiaal;
    quad.name = 'taa';
    quad.render(renderer);
    renderer.setRenderTarget(null);
    renderer.copyTextureToTexture(this.nieuw.texture, this.oud.texture);
    RendererUtils.restoreRendererState(renderer, bewaard);
  }
  /**
   * De berekening per beeldpunt: waar was dit punt in het vorige beeld, en is die oude kleur nog te vertrouwen? Zo
   * niet, dan telt alleen het nieuwe beeld en ontstaan er geen spookranden.
   */
  setup(builder) {
    this.beeld.build(builder);
    this.diepte.build(builder);
    if (builder.renderPipeline && !builder.context.renderPipelineState.viewOffsetOwner) {
      builder.context.renderPipelineState.viewOffsetOwner = this;
      OnBeforeRenderPipeline(() => this.tikAan());
      OnAfterRenderPipeline(() => this.tikUit());
    }
    const { u, beeld, diepte } = this,
      oud = texture(this.oud.texture);

    // scherp ophalen (Catmull-Rom, 5 metingen)
    const haalOud = Fn(([q]) => {
      const size = vec2(oud.size()),
        p = q.mul(size),
        t1 = p.sub(0.5).floor().add(0.5).toVar(),
        f = p.sub(t1).toVar();
      const w0 = f.mul(f.mul(f.mul(-0.5).add(1)).sub(0.5)).toVar(),
        w1 = f.mul(f).mul(f.mul(1.5).sub(2.5)).add(1).toVar(),
        w2 = f.mul(f.mul(f.mul(-1.5).add(2)).add(0.5)).toVar(),
        w3 = f.mul(f).mul(f.mul(0.5).sub(0.5)).toVar(),
        w12 = w1.add(w2).toVar();
      const a = t1.sub(1).div(size).toVar(),
        b = t1.add(w2.div(w12)).div(size).toVar(),
        c = t1.add(2).div(size).toVar();
      const som = vec4(0).toVar(),
        gewicht = float(0).toVar();
      for (const [x, y, w] of [
        [b.x, b.y, w12.x.mul(w12.y)],
        [b.x, a.y, w12.x.mul(w0.y)],
        [a.x, b.y, w0.x.mul(w12.y)],
        [c.x, b.y, w3.x.mul(w12.y)],
        [b.x, c.y, w12.x.mul(w3.y)],
      ]) {
        som.addAssign(oud.sample(vec2(x, y)).mul(w));
        gewicht.addAssign(w);
      }
      return som.div(gewicht).max(0);
    });

    const meng = Fn(() => {
      const hier = uv(),
        inMaat = vec2(beeld.size()).toVar(),
        midden = vec2(0.5).add(u.tik),
        pIn = hier.mul(inMaat).toVar(),
        dichtst = pIn.sub(midden).round().toVar(),
        rand = ivec2(beeld.size()).sub(1);
      const lees = (node, t) => node.load(ivec2(t).clamp(ivec2(0), rand));

      // dichtstbijzijnde diepte in de buurt: een rand beweegt mee met wat ervoor staat
      const z = float(2).toVar(),
        zPlek = dichtst.toVar();
      for (const [x, y] of [
        [0, 0],
        [-1, -1],
        [1, -1],
        [-1, 1],
        [1, 1],
      ]) {
        const q = dichtst.add(vec2(x, y)),
          v = lees(diepte, q).r.toVar();
        If(v.lessThan(z), () => {
          z.assign(v);
          zPlek.assign(q);
        });
      }
      // waar stond dit punt in het vorige beeld?
      const plek = zPlek.add(midden).div(inMaat).toVar(),
        zicht = getViewPosition(plek, z, u.projInv).toVar(),
        lokaal = u.naarFietser.mul(vec4(zicht, 1)).xyz.toVar();
      const isFietser = u.fietser
        .greaterThan(0.5)
        .and(lokaal.greaterThan(u.doosMin).all())
        .and(lokaal.lessThan(u.doosMax).all())
        // onderin smal: het asfalt naast de wielen beweegt niet mee
        .and(lokaal.x.abs().lessThan(lokaal.y.mul(0.9).add(0.12)))
        .toVar();
      const toen = isFietser.select(u.vanFietser.mul(vec4(lokaal, 1)), u.terug.mul(vec4(zicht, 1))).toVar(),
        clip = u.proj.mul(vec4(toen.xyz, 1)).toVar(),
        plekToen = clip.xy.div(clip.w).mul(vec2(0.5, -0.5)).add(0.5);
      const vlucht = plek.sub(plekToen).toVar(),
        oudPlek = hier.sub(vlucht).toVar();

      // nu: 3x3 metingen, gewogen naar afstand tot dit punt
      const som = vec3(0).toVar(),
        gewicht = float(0).toVar(),
        beste = float(0).toVar(),
        m1 = vec3(0).toVar(),
        m2 = vec3(0).toVar(),
        laag = vec3(9).toVar(),
        hoog = vec3(-9).toVar();
      for (let y = -1; y <= 1; y++)
        for (let x = -1; x <= 1; x++) {
          const t = dichtst.add(vec2(x, y)),
            weg = pIn.sub(t.add(midden)).toVar(),
            w = exp(weg.dot(weg).mul(-3.1)).toVar(),
            c = ycc(druk(lees(beeld, t).rgb.max(0))).toVar();
          som.addAssign(c.mul(w));
          gewicht.addAssign(w);
          beste.assign(max(beste, w));
          m1.addAssign(c);
          m2.addAssign(c.mul(c));
          laag.assign(min(laag, c));
          hoog.assign(max(hoog, c));
        }
      const nu = som.div(gewicht).toVar(),
        gem = m1.div(9).toVar(),
        spreiding = m2.div(9).sub(gem.mul(gem)).max(0).sqrt();
      const snelheid = vlucht.mul(inMaat).length().toVar();

      // oud: ophalen en binnen het bereik van de buren houden, anders blijven er spoken staan
      const h = haalOud(oudPlek).toVar(),
        hc = ycc(h.rgb).toVar();
      const ruimte = spreiding
          .mul(mix(float(1.5), float(1.05), snelheid.div(10).saturate()))
          .add(1e-4)
          .toVar(),
        lo = max(gem.sub(ruimte), laag),
        hi = min(gem.add(ruimte), hoog);
      const mid = lo.add(hi).mul(0.5).toVar(),
        half = hi.sub(lo).mul(0.5).add(1e-5).toVar(),
        d = hc.sub(mid).toVar(),
        over = d.div(half).abs().toVar(),
        k = max(over.x, over.y, over.z);
      hc.assign(k.greaterThan(1).select(mid.add(d.div(k)), hc));

      // hoeveel telt het nieuwe beeld mee?
      const masker = isFietser.select(float(1), float(0)),
        a = mix(float(0.035), float(0.115), beste).toVar();
      a.addAssign(snelheid.div(60).saturate().mul(0.06));
      a.assign(max(a, h.a.sub(masker).abs().mul(0.5)));
      const buiten = oudPlek.lessThan(0).any().or(oudPlek.greaterThan(1).any());
      a.assign(buiten.or(u.oud.lessThan(0.5)).select(float(1), a));
      return vec4(rgb(mix(hc, nu, a)).max(0), masker);
    });
    this.materiaal.contextNode = context(builder.getSharedContext());
    this.materiaal.fragmentNode = meng();
    return this.uit;
  }
  dispose() {
    super.dispose();
    this.oud.dispose();
    this.nieuw.dispose();
    this.materiaal.dispose();
  }
}
export const vloeiend = (beeld, diepte, camera) => new TaaNode(beeld, diepte, camera);
