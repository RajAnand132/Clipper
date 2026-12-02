// The camera finish: what turns a plain 3D render into something that feels filmed.
//
// The scene is drawn into an HDR picture first, then one last pass adds, in this order:
//   - depth of field: whoever the shot is about stays sharp, what is far behind them goes soft, like a real lens;
//   - glow: lamps, the sun, magic and lit windows bloom softly into the air around them;
//   - the film look: the same ACES tone curve as before, a gentle grade (cool shadows, warm light), a soft vignette
//     and fine grain that changes every frame, so flat colours do not look like a computer drawing.
// All of it follows from t and the shot, so a frame always renders the same.
import * as THREE from "three";

const QUAD_VS = `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

// a picture copied, times a weight (motion blur adds several moments of one frame together)
const COPY_FS = `uniform sampler2D tIn; uniform float uW; varying vec2 vUv; void main() { gl_FragColor = vec4(texture2D(tIn, vUv).rgb * uW, 1.0); }`;

const BRIGHT_FS = `
uniform sampler2D tColor; uniform float uThreshold; uniform float uExposure; varying vec2 vUv;
void main() {
  vec3 c = texture2D(tColor, vUv).rgb * uExposure;
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  gl_FragColor = vec4(c * smoothstep(uThreshold, uThreshold + 0.6, l), 1.0);
}`;

const BLUR_FS = `
uniform sampler2D tIn; uniform vec2 uDir; varying vec2 vUv;
void main() {
  vec3 s = texture2D(tIn, vUv).rgb * 0.227027;
  s += texture2D(tIn, vUv + uDir * 1.3846).rgb * 0.316216; s += texture2D(tIn, vUv - uDir * 1.3846).rgb * 0.316216;
  s += texture2D(tIn, vUv + uDir * 3.2308).rgb * 0.070270; s += texture2D(tIn, vUv - uDir * 3.2308).rgb * 0.070270;
  gl_FragColor = vec4(s, 1.0);
}`;

const FINAL_FS = `
uniform sampler2D tColor; uniform sampler2D tDepth; uniform sampler2D tBloom;
uniform vec2 uPx; uniform float uNear; uniform float uFar; uniform float uFocus; uniform float uAperture;
uniform float uMaxBlur; uniform float uExposure; uniform float uBloom; uniform float uTime; uniform float uGrain;
uniform float uVignette; uniform vec3 uShadowTint; uniform vec3 uLightTint;
varying vec2 vUv;

float viewDist(vec2 uv) {
  float d = texture2D(tDepth, uv).x;
  return (uNear * uFar) / (uFar - d * (uFar - uNear));
}
float coc(float z) { return clamp(uAperture * abs(z - uFocus) / max(z, 0.001), 0.0, 1.0); }

vec3 RRTAndODTFit(vec3 v) { vec3 a = v * (v + 0.0245786) - 0.000090537; vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081; return a / b; }
vec3 aces(vec3 c) {
  const mat3 IM = mat3(vec3(0.59719, 0.07600, 0.02840), vec3(0.35458, 0.90834, 0.13383), vec3(0.04823, 0.01566, 0.83777));
  const mat3 OM = mat3(vec3(1.60475, -0.10208, -0.00327), vec3(-0.53108, 1.10813, -0.07276), vec3(-0.07367, -0.00605, 1.07602));
  c *= uExposure / 0.6; c = IM * c; c = RRTAndODTFit(c); c = OM * c; return clamp(c, 0.0, 1.0);
}
vec3 toSRGB(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
float hash(vec2 p) { p = fract(p * vec2(443.897, 441.423)); p += dot(p, p.yx + 19.19); return fract((p.x + p.y) * p.x); }

void main() {
  // depth of field: gather from a disc whose size follows how far this point is from the focus
  float z = viewDist(vUv);
  float r = coc(z) * uMaxBlur;
  vec3 col = texture2D(tColor, vUv).rgb;
  if (uAperture > 0.1 && r > 0.8) {
    vec3 acc = col; float wsum = 1.0;
    for (int i = 0; i < 14; i++) {
      float a = float(i) * 2.39996323;             // golden angle: an even spread of taps
      float rr = sqrt((float(i) + 0.5) / 14.0) * r;
      vec2 o = vec2(cos(a), sin(a)) * rr * uPx;
      float zs = viewDist(vUv + o);
      // a sharp thing in front must not smear over what is behind it
      float w = (zs < z - 0.5) ? coc(zs) : 1.0;
      acc += texture2D(tColor, vUv + o).rgb * w; wsum += w;
    }
    col = acc / wsum;
  }
  col += texture2D(tBloom, vUv).rgb * uBloom / max(uExposure, 0.001);
  col = aces(col);
  // grade: cool, slightly lifted shadows and warm light, a touch more colour, a soft S-curve
  float l = dot(col, vec3(0.2126, 0.7152, 0.0722));
  col = mix(col * uShadowTint, col * uLightTint, smoothstep(0.05, 0.75, l));
  col = mix(vec3(l), col, 1.08);
  col = clamp(col, 0.0, 1.0);
  col = col * col * (3.0 - 2.0 * col) * 0.18 + col * 0.82;
  // vignette and grain
  vec2 q = vUv - 0.5;
  col *= 1.0 - uVignette * smoothstep(0.25, 0.85, dot(q, q) * 2.2);
  vec3 sr = toSRGB(col);
  sr += (hash(vUv * 1024.0 + fract(uTime * 7.31) * 97.0) - 0.5) * uGrain;
  gl_FragColor = vec4(clamp(sr, 0.0, 1.0), 1.0);
}`;

function quadPass(fs, uniforms) {
  const m = new THREE.ShaderMaterial({ vertexShader: QUAD_VS, fragmentShader: fs, uniforms, depthTest: false, depthWrite: false });
  const s = new THREE.Scene(); s.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m));
  return { scene: s, mat: m };
}

export function makePost(renderer, W, H, style = "cinematic") {
  const toon = style === "toon";
  const main = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 });
  main.depthTexture = new THREE.DepthTexture(W, H);
  const bw = Math.max(64, Math.round(W / 4)), bh = Math.max(36, Math.round(H / 4));
  const a = new THREE.WebGLRenderTarget(bw, bh, { type: THREE.HalfFloatType });
  const b = new THREE.WebGLRenderTarget(bw, bh, { type: THREE.HalfFloatType });
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const bright = quadPass(BRIGHT_FS, { tColor: { value: main.texture }, uThreshold: { value: 1.1 }, uExposure: { value: 1 } });
  const blur = quadPass(BLUR_FS, { tIn: { value: null }, uDir: { value: new THREE.Vector2() } });
  const final = quadPass(FINAL_FS, {
    tColor: { value: main.texture }, tDepth: { value: main.depthTexture }, tBloom: { value: a.texture },
    uPx: { value: new THREE.Vector2(1 / W, 1 / H) }, uNear: { value: 0.1 }, uFar: { value: 300 },
    uFocus: { value: 8 }, uAperture: { value: 0 }, uMaxBlur: { value: 14 * H / 1080 }, uExposure: { value: 1 },
    uBloom: { value: toon ? 0.04 : 0.28 }, uTime: { value: 0 }, uGrain: { value: toon ? 0.0 : 0.035 }, uVignette: { value: toon ? 0.08 : 0.32 },
    uShadowTint: { value: new THREE.Vector3(0.95, 0.99, 1.06) }, uLightTint: { value: new THREE.Vector3(1.04, 1.0, 0.95) },
  });
  // motion blur (plan 20 part I): a real camera's shutter is open for part of each frame, so what moves is a little
  // smeared along its way; without it, fast movement at 24 frames a second jumps from place to place
  const accum = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType });
  const add = quadPass(COPY_FS, { tIn: { value: null }, uW: { value: 1 } });
  Object.assign(add.mat, { transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation,
    blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor });
  const put = quadPass(COPY_FS, { tIn: { value: accum.texture }, uW: { value: 1 } });
  return {
    // look: { focus: metres to keep sharp, aperture: 0 (all sharp) .. 1 (very soft background) }
    // moments: for motion blur, [{prep, done}, ...] — prep() puts the scene at one moment of the frame, done() tidies
    // after it is drawn; the last one is the frame's own moment (its depth is what the focus uses)
    render(scene, camera, t, look, moments) {
      const exposure = renderer.toneMappingExposure || 1;
      renderer.toneMapping = THREE.NoToneMapping;   // the final pass does the tone curve itself
      if (moments && moments.length > 1) {
        // the blend starts from black (the renderer's own clear colour is the sky: added in, it washed a day scene white)
        const was = renderer.getClearColor(new THREE.Color()), wasA = renderer.getClearAlpha();
        renderer.setClearColor(0x000000, 1); renderer.setRenderTarget(accum); renderer.clear(); renderer.setClearColor(was, wasA);
        const auto = renderer.autoClear;
        moments.forEach(m => {
          m.prep();
          renderer.setRenderTarget(main); renderer.render(scene, camera);
          if (m.done) m.done();
          add.mat.uniforms.tIn.value = main.texture; add.mat.uniforms.uW.value = 1 / moments.length;
          renderer.autoClear = false; renderer.setRenderTarget(accum); renderer.render(add.scene, cam); renderer.autoClear = auto;
        });
        renderer.autoClear = false; renderer.setRenderTarget(main); renderer.render(put.scene, cam); renderer.autoClear = auto;   // the blend, over the last moment's depth
      } else {
        renderer.setRenderTarget(main); renderer.render(scene, camera);
      }
      bright.mat.uniforms.uExposure.value = exposure;
      renderer.setRenderTarget(a); renderer.render(bright.scene, cam);
      for (let k = 0; k < 2; k++) {
        blur.mat.uniforms.tIn.value = a.texture; blur.mat.uniforms.uDir.value.set((1 + k) / bw, 0);
        renderer.setRenderTarget(b); renderer.render(blur.scene, cam);
        blur.mat.uniforms.tIn.value = b.texture; blur.mat.uniforms.uDir.value.set(0, (1 + k) / bh);
        renderer.setRenderTarget(a); renderer.render(blur.scene, cam);
      }
      const u = final.mat.uniforms;
      u.uNear.value = camera.near; u.uFar.value = camera.far; u.uExposure.value = exposure; u.uTime.value = t;
      u.uFocus.value = look.focus; u.uAperture.value = look.aperture;
      renderer.setRenderTarget(null); renderer.render(final.scene, cam);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
    },
  };
}

// light from the sky on every surface: a soft sky-and-ground dome turned into reflections and fill light
export function skyLight(renderer, scene, top, bottom, ground) {
  const env = new THREE.Scene();
  const geo = new THREE.SphereGeometry(10, 32, 16), cols = [];
  const T = new THREE.Color(top), B = new THREE.Color(bottom), G = new THREE.Color(ground);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i) / 10;
    const c = y >= 0 ? B.clone().lerp(T, Math.pow(y, 0.6)) : B.clone().lerp(G, Math.min(1, -y * 3));
    cols.push(c.r, c.g, c.b);
  }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3));
  env.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
  const pm = new THREE.PMREMGenerator(renderer);
  const tex = pm.fromScene(env, 0.04).texture;
  pm.dispose();
  scene.environment = tex;
  scene.traverse(o => {
    if (!o.isMesh) return;
    for (const m of [].concat(o.material)) if (m && m.isMeshStandardMaterial && m.userData.env == null) { m.envMapIntensity = 0.45; m.userData.env = 1; }
  });
}

// a soft dark patch on the ground under each character: where the light cannot reach, so they stand on it
export function contactShadow(root, radius) {
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const g = c.getContext("2d"), grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grd.addColorStop(0, "rgba(0,0,0,0.55)"); grd.addColorStop(0.6, "rgba(0,0,0,0.22)"); grd.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = grd; g.fillRect(0, 0, 64, 64);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(radius * 2, radius * 2),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
  m.rotation.x = -Math.PI / 2; m.position.y = 0.02; m.renderOrder = 1;
  root.add(m);
  return m;
}

// a fine woven or furry surface for clothes and fur, so they do not look like smooth plastic
let _weave = null;
export function weave() {
  if (_weave) return _weave;
  const n = 256, c = document.createElement("canvas"); c.width = c.height = n;
  const g = c.getContext("2d"), img = g.createImageData(n, n);
  let s = 12345; const R = () => (s = (s * 16807) % 2147483647) / 2147483647;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const thread = 0.5 + 0.25 * Math.sin(x * 1.6) * Math.sin(y * 1.6);
    const v = Math.max(0, Math.min(255, (thread * 0.6 + R() * 0.4) * 255));
    const k = (y * n + x) * 4; img.data[k] = img.data[k + 1] = img.data[k + 2] = v; img.data[k + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  _weave = new THREE.CanvasTexture(c); _weave.wrapS = _weave.wrapT = THREE.RepeatWrapping; _weave.repeat.set(3, 3);
  return _weave;
}
