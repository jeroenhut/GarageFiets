// Lario 2 • projection of the baked contact field, surface details and atmospheric perspective.
import * as gpu from './gpu.js';
import * as T from 'three';
let occlusion;
export const dusk = { value: 0 };
export async function lightField(slug) {
  if (occlusion) return;
  const field = await new T.TextureLoader().loadAsync('/worlds/' + slug + '/Ombra.png?v=2');
  field.flipY = false;
  field.colorSpace = T.NoColorSpace;
  occlusion = field;
}

// Compose with the application's existing wear, anti-tiling and land shaders.
export function finish(m, kind, eu = null, A = null) {
  if (!(eu || occlusion) || !m || m.userData.italia) return m;
  m.userData.italia = kind;
  if (gpu.active) {
    gpu.surface(m, kind, eu || { texture: occlusion, box: new T.Vector4(-4000, -2500, 4500, 3500) }, A, !!eu);
    return m;
  }
  const prev = m.onBeforeCompile,
    key = m.customProgramCacheKey();
  m.customProgramCacheKey = () => key + '|lario2-' + kind + (eu ? 'eu' : '');
  m.onBeforeCompile = function (s, r) {
    prev.call(this, s, r);
    s.uniforms.ombra = { value: eu?.texture || occlusion };
    s.uniforms.ocRect = { value: eu?.box || new T.Vector4(-4000, -2500, 4500, 3500) };
    s.uniforms.sera = dusk;
    s.vertexShader =
      'varying vec3 via; varying vec2 metri;\n' +
      s.vertexShader.replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
      via=(modelMatrix*vec4(transformed,1.)).xyz; metri=uv;`
      );
    s.fragmentShader =
      `varying vec3 via; varying vec2 metri;
      uniform sampler2D ombra;uniform vec4 ocRect; uniform float sera;
      float rndL(vec2 q){
        vec3 p=fract(vec3(q.xyx)*vec3(.1031,.1030,.0973));
        p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);
      }
      float nvL(vec2 q){
        vec2 i=floor(q);vec2 f=fract(q); f=f*f*(3.-2.*f);
        return mix(mix(rndL(i),rndL(i+vec2(1,0)),f.x),mix(rndL(i+vec2(0,1)),rndL(i+1.),f.x),f.y);
      }\n` + s.fragmentShader;
    let code = '';
    if (kind === 'asfalto' && A?.asphalt?.bump) {
      s.uniforms.granulaat = { value: A.asphalt.bump };
      s.fragmentShader = 'uniform sampler2D granulaat;\n' + s.fragmentShader;
    }
    if (['terrain', 'asfalto', 'roads', 'pietra', 'strisce'].includes(kind)) {
      code += `
      vec2 loc=(via.xz-ocRect.xy)/ocRect.zw;
      float oc=texture2D(ombra,loc).r;
      diffuseColor.rgb*=mix(vec3(.045,.071,.105),vec3(1.),oc);
      `;
    }
    if (kind === 'terrain')
      code += `
      vec2 q=via.xz+via.y*vec2(.31,-.23);
      float r1=nvL(q*.095)*.41+nvL(q*.33)*.25+nvL(q*1.082)*.15+nvL(q*.027)*.19;
      float verd=smoothstep(.011,.09,diffuseColor.g-diffuseColor.r*.77);
      float sat=dot(diffuseColor.rgb,vec3(.24,.62,.14));
      diffuseColor.rgb=mix(diffuseColor.rgb,mix(diffuseColor.rgb,vec3(sat),.23)*vec3(.795,.636,.917),verd);
      diffuseColor.rgb*=mix(vec3(.49,.57,.60),vec3(1.33,1.3,1.13),smoothstep(.15,.83,r1));
      diffuseColor.rgb*=mix(1.,.79,smoothstep(90.,610.,distance(via,cameraPosition)));
    `;
    if (kind === 'asfalto')
      code += `
      // Desaturate and compress the aggregate. Keep the underlying crack at a changing angle.
      float albedo=dot(diffuseColor.rgb,vec3(.29,.57,.14));
      diffuseColor.rgb=vec3(.049,.053,.058)+vec3(.45,.47,.491)*clamp(albedo,.036,.42);
      float wetTrack=abs(abs(metri.x)-1.12);
      float tire=exp(-wetTrack*wetTrack*7.);
      float joint=nvL(metri*vec2(2.5,.51));
      ${
        A?.asphalt?.bump
          ? `float chip=texture2D(granulaat,metri*.52).r-.5;
      float patches=nvL(metri*vec2(.34,.083))-.5;
      diffuseColor.rgb*=1.+chip*.77+patches*.23;
      diffuseColor.rgb+=vec3(.017,.014,.008)*smoothstep(1.7,3.8,abs(metri.x));`
          : ''
      }
      diffuseColor.rgb*=.878+.099*tire+.136*joint+.064*nvL(metri*1.76)-.108*(1.-oc);
    `;
    if (kind === 'strisce')
      code += `
      float wear=nvL(via.xz*12.);
      diffuseColor.rgb*=.61+.28*wear;
    `;
    if (kind === 'b_shutter')
      code += `
      float lamella=fract(metri.y*13.);
      float edging=smoothstep(.004,.033,metri.x)*smoothstep(.007,.03,metri.y);
      diffuseColor.rgb*=mix(.53,.53+.74*lamella,edging);
      diffuseColor.rgb*=.815+.25*nvL(via.xz*vec2(4.,3.)+metri.y*.19);
    `;
    if (kind === 'b_glass')
      code += `
      float d=distance(cameraPosition,via);
      float curtain=pow(.5+.5*cos(metri.x*47.),2.);
      float fx=nvL(via.xz*.18+via.y*.21);
      float shine=smoothstep(.025,.9,metri.y)*(.24+.76*fx);
      diffuseColor.rgb=mix(vec3(.013,.023,.028),vec3(.102,.199,.23),shine);
      diffuseColor.rgb+=vec3(.026,.019,.016)*curtain*smoothstep(.39,.66,fx)*(1.-smoothstep(8.,51.,d));
      diffuseColor.rgb*=1.-.7*smoothstep(.65,.94,metri.y)*smoothstep(.52,.96,fx);
      totalEmissiveRadiance+=vec3(.92,.44,.121)*sera*smoothstep(.45,.77,fx)*(.59+.2*curtain);
    `;
    if (eu && kind.startsWith('b_eu_'))
      code += `
      float grain=nvL(via.xz*.54+via.y*vec2(.093,.52));
      vec2 uvAO=(via.xz-ocRect.xy)/ocRect.zw;
      float shade=texture2D(ombra,uvAO).r;
      diffuseColor.rgb*=mix(vec3(.82,.77,.71),vec3(1.19,1.15,1.09),grain)*(.82+.26*shade);
      diffuseColor.rgb*=.79+.21*smoothstep(0.,1.4,metri.y);
    `;
    if (kind === 'b_plaster' || kind === 'b_concrete' || kind === 'b_stone')
      code += `
      float h=nvL(via.xz*.91+via.y*.75)*.6+nvL(via.xz*3.2-via.y*vec2(.24,.31))*.4;
      vec2 pL=(via.xz-ocRect.xy)/ocRect.zw;
      diffuseColor.rgb*=mix(vec3(.68,.56,.47),vec3(1.29,1.27,1.25),h)*(.79+.26*texture2D(ombra,pL).r);
    `;
    // This insertion also works when the land shader replaced <color_fragment>.
    s.fragmentShader = s.fragmentShader.replace(
      '#include <alphamap_fragment>',
      '{\n' + code + '\n}\n#include <alphamap_fragment>'
    );
  };
  return m;
}

export function distant(plain, rock, forest) {
  plain.customProgramCacheKey = () => 'lario2-mountains';
  plain.onBeforeCompile = s => {
    s.uniforms.cliff = { value: rock };
    s.uniforms.pines = { value: forest };
    s.vertexShader =
      'varying vec3 vL; varying vec3 nL;\n' +
      s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvL=position;nL=normal;');
    s.fragmentShader =
      `varying vec3 vL;varying vec3 nL;uniform sampler2D cliff;uniform sampler2D pines;
      float mhash(vec2 p){
        vec3 u=fract(vec3(p.xyx)*vec3(.1031,.11369,.13787));
        u+=dot(u,u.yzx+19.19);return fract((u.x+u.y)*u.z);
      }
      float monti(vec2 q){
        vec2 i=floor(q);vec2 f=fract(q); f=f*f*(3.-2.*f);
        return mix(mix(mhash(i),mhash(i+vec2(1,0)),f.x),mix(mhash(i+vec2(0,1)),mhash(i+1.),f.x),f.y);
      }\n` +
      s.fragmentShader.replace(
        '#include <color_fragment>',
        `#include <color_fragment>
      vec2 coord=vL.xz+vL.y*vec2(.13,.21);
      vec2 ridge=vec2(vL.x*.72+vL.z*.65,vL.y*.64);
      vec2 q=coord*.0055;
      q+=vec2(monti(q*.88),monti(q*.91+61.))*.37;
      q+=vec2(monti(q*4.29),monti(q*4.71+91.))*.12;
      float rib=abs(monti(q*1.6)-.48)*.8+abs(monti(q*3.1)-.5)*.51+monti(q*7.33)*.35;
      float wood=monti(q*23.)*.67+monti(q*38.1)*.33;
      float escarp=smoothstep(.35,.8,rib+wood*.21);
      float fleck=texture2D(pines,coord/215.).g;
      float grain=texture2D(pines,coord/48.-.07).g;
      vec3 r=texture2D(cliff,ridge/320.).rgb;
      float crease=texture2D(cliff,ridge*vec2(.004,.001)).r;
      float slope=1.-abs(normalize(nL).y);
      float rocky=smoothstep(.22,.51,slope+.54*r.r+.24*crease+.2*grain+(rib-.45)*.55);
      vec3 conifer=vec3(.046,.089,.057)*(.31+1.81*fleck+.87*grain+.9*crease);
      vec3 gneiss=vec3(.062,.074,.081)+r*.45;
      vec3 ridgeCol=mix(conifer,gneiss,max(rocky,smoothstep(1250.,2090.,vL.y)));
      float snow=smoothstep(1980.,2320.,vL.y+(r.r-.32)*498.-slope*640.);
      ridgeCol=mix(ridgeCol,vec3(.74,.82,.86),snow*.93);
      diffuseColor.rgb=mix(diffuseColor.rgb*.61,ridgeCol,.89);
      diffuseColor.rgb*=.38+.96*crease+.48*wood+.57*escarp;
      diffuseColor.rgb*=mix(vec3(.86,1.,1.02),vec3(1.09,1.,.92),smoothstep(.31,.61,rib));
      diffuseColor.rgb*=.52+.72*monti(coord*.0028);
      diffuseColor.rgb+=vec3(.051,.052,.043)*smoothstep(.66,.93,rib)*max(rocky,.27);
      diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.083,.158,.226),.31*smoothstep(305.,6100.,distance(vL,cameraPosition)));
    `
      );
  };
}
