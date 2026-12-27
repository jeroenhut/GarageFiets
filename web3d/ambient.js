// Zachte schaduw in hoeken (ambient occlusion) met WebGPU, uit de diepte van het beeld. Goedkoper dan een aparte
// schaduwpas.
import { RenderPipeline } from 'three/webgpu';
import { pass, screenUV, screenSize, vec2, vec4, uniform, perspectiveDepthToViewZ, smoothstep } from 'three/tsl';

// Four opposing depth pairs reject flat slopes. Large discontinuities and
// distant surfaces are excluded to avoid halos along the skyline.
export function ambientPass(renderer, scene, camera) {
  const beauty = pass(scene, camera, { samples: 0 });
  const color = beauty.getTextureNode('output'),
    depth = beauty.getTextureNode('depth');
  const near = uniform(camera.near),
    far = uniform(camera.far);
  const z = coord => perspectiveDepthToViewZ(depth.sample(coord).r, near, far).negate();
  const here = z(screenUV),
    radius = screenSize.y.mul(0.18).div(here.max(0.6)).clamp(2, 13);
  let dark;
  for (const [x, y] of [
    [0.45, 0],
    [0, 0.45],
    [0.71, 0.71],
    [-0.71, 0.71],
  ]) {
    const shift = vec2(x, y).mul(radius).div(screenSize);
    const a = here.sub(z(screenUV.add(shift).clamp(0.001, 0.999)));
    const b = here.sub(z(screenUV.sub(shift).clamp(0.001, 0.999)));
    const cutoff = smoothstep(0.42, 1.25, a.abs().max(b.abs())).oneMinus();
    const dip = smoothstep(0.018, 0.19, a.add(b)).mul(cutoff);
    dark = dark ? dark.add(dip) : dip;
  }
  const ao = dark
    .mul(0.069)
    .mul(smoothstep(12, 48, here).oneMinus())
    .oneMinus();
  const pipe = new RenderPipeline(renderer, vec4(color.rgb.mul(ao), color.a));
  return {
    render() {
      near.value = camera.near;
      far.value = camera.far;
      pipe.render();
    },
    setSize() {},
    setPixelRatio() {},
  };
}
