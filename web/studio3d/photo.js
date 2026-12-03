// PeakCut 3D: real photo skies and real ground and floor surfaces (studio/anim3d/photoreal.py; plan 20 part I).
//
// The scene keeps its own light (sun, sky light, fog). Only what is seen gets real:
//  - the sky: a dome round the camera with a sky photo, as bright as the scene's own sky would have been, its sun
//    turned to where the scene's sun is (or, at sunrise and sunset, to where the sun is seen), melting into the
//    scene's fog colour at the horizon, so far-away hills and houses fade into it as before. When the light changes
//    during the scene (night falls), the photo fades out to the scene's own changing sky.
//  - the ground outdoors and a room's floor: real detail (grass, leaves, sand, planks, tiles) in the place's own
//    colour: the surface's average colour is turned into the colour the set already had.
// The toon look keeps everything as it was; so does a scene without the download.
import * as THREE from "three";

const loader = new THREE.TextureLoader();
const load = url => loader.loadAsync(url).catch(() => null);

// everything a scene's world asks for, loaded before the world is built (a missing file: that part stays as it was)
export async function loadPhoto(w, style) {
  const p = (w && w.photo) || {};
  if ((style || "cinematic") === "toon" || !(p.sky || p.ground || p.floor)) return null;
  const out = { sky: null, ground: null, floor: null };
  const jobs = [];
  if (p.sky) jobs.push(load(p.sky.url).then(t => { if (t) { t.colorSpace = THREE.SRGBColorSpace; out.sky = { ...p.sky, tex: t }; } }));
  for (const where of ["ground", "floor"]) {
    const s = p[where]; if (!s) continue;
    jobs.push(Promise.all(["diff", "nor", "rough"].map(n => load(s.url + n + ".jpg"))).then(([d, n, r]) => {
      if (!d) return;
      d.colorSpace = THREE.SRGBColorSpace;
      out[where] = { ...s, maps: [d, n, r] };
    }));
  }
  await Promise.all(jobs);
  return out.sky || out.ground || out.floor ? out : null;
}


// the sky dome. world: what buildWorld returned (sky colours, the sun light, the scene's time)
export function photoSky(scene, photo, world, w, size = [1920, 1080]) {
  if (!photo || !photo.sky) return null;
  const s = photo.sky;
  // in the scene's own colours: at each height on the screen the photo is turned into the colour the scene's sky has
  // there (top, middle, bottom of the picture, as the plain sky is laid), fully in brightness and mostly in colour, so the real clouds and light come in and the
  // place's palette (a cheerful blue noon, a pink dusk) stays
  const cols = (world.sky || ["#9fd3ff", "#cfe8ff", "#e8f4ff"]).map(c => new THREE.Color(c));
  const fog = scene.fog ? scene.fog.color.clone() : new THREE.Color(cols[2] || cols[0]);
  const m = new THREE.MeshBasicMaterial({ map: s.tex, side: THREE.BackSide, fog: false, depthWrite: false, transparent: true });
  m.userData.uniforms = {
    uHorizon: { value: fog }, uLow: { value: -0.02 }, uHigh: { value: 0.06 },
    uTop: { value: cols[0] }, uMid: { value: cols[1] || cols[0] }, uBot: { value: cols[2] || cols[0] },
    uPH: { value: new THREE.Color(s.horizon || "#9aa6b4") }, uPT: { value: new THREE.Color(s.top || "#7f9cc8") },
    uGrade: { value: 0.7 }, uH: { value: size[1] },
  };
  m.onBeforeCompile = sh => {   // near the horizon the photo melts into the fog colour; below it, all fog colour
    Object.assign(sh.uniforms, m.userData.uniforms);
    sh.vertexShader = "varying vec3 vSkyDir;\n" + sh.vertexShader.replace("#include <begin_vertex>", "#include <begin_vertex>\nvSkyDir = normalize(position);");
    sh.fragmentShader = "uniform vec3 uHorizon, uTop, uMid, uBot, uPH, uPT; uniform float uLow, uHigh, uGrade, uH; varying vec3 vSkyDir;\n" +
      sh.fragmentShader.replace("#include <map_fragment>", `#include <map_fragment>
float el = vSkyDir.y;
float sy = 1.0 - gl_FragCoord.y / uH;   // 0 at the top of the picture, 1 at the bottom (as skyTexture in runtime.js)
vec3 want = sy < 0.55 ? mix(uTop, uMid, sy / 0.55) : mix(uMid, uBot, (sy - 0.55) / 0.45);
vec3 has = mix(uPH, uPT, smoothstep(0.0, 0.6, el));
vec3 L = vec3(0.2126, 0.7152, 0.0722);
float lk = clamp(dot(want, L) / max(dot(has, L), 0.002), 0.15, 6.0);
vec3 ck = clamp(want / max(has, vec3(0.002)) / lk, 0.2, 5.0);
diffuseColor.rgb *= lk * pow(ck, vec3(uGrade));
diffuseColor.rgb = mix(uHorizon, diffuseColor.rgb, smoothstep(uLow, uHigh, el));`);
  };
  const dome = new THREE.Mesh(new THREE.SphereGeometry(250, 64, 32), m);
  dome.renderOrder = -10; dome.frustumCulled = false;
  // its sun where the scene's sun is: at sunrise and sunset where the sun is seen (ahead, left or right), else
  // where the light comes from. The photo's sun is at u round the picture; the dome turns it there.
  const sp = world.sun ? world.sun.position.clone().normalize() : new THREE.Vector3(-0.5, 0.7, 0.5);
  const low = ["dawn", "golden", "dusk"].includes(w.time) || w.mood === "sunset";
  const dir = low ? new THREE.Vector2(sp.x * 90, -85) : new THREE.Vector2(sp.x, sp.z);
  const beta = Math.atan2(dir.y, dir.x), phi = 2 * Math.PI * (s.sun_u || 0);
  dome.rotation.y = Math.PI - phi - beta;
  scene.add(dome);
  return dome;
}

// the ground and floor: their own copy of the material, with the real surface in the place's own colour
export function photoSurfaces(scene, photo, renderer) {
  if (!photo) return;
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  scene.traverse(o => {
    const where = o.isMesh && o.userData.surface;
    const s = where && photo[where];
    if (!s) return;
    const g = o.geometry; g.computeBoundingBox();
    const b = g.boundingBox, span = Math.max(b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z);
    const rep = Math.max(1, span / (s.size || 2.5));
    const [d, n, r] = s.maps.map(t => { if (!t) return null; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); t.anisotropy = aniso; return t; });
    const m = o.material.clone();
    const own = m.color.clone(), avg = s.avg || [0.2, 0.2, 0.2];
    m.color.setRGB(...[own.r, own.g, own.b].map((c, i) => Math.max(0, Math.min(12, c / Math.max(0.01, avg[i])))));
    m.map = d; if (n) { m.normalMap = n; m.normalScale = new THREE.Vector2(0.8, 0.8); }
    if (r) { m.roughnessMap = r; m.roughness = 1; }
    m.needsUpdate = true;
    o.material = m;
  });
}

// each frame: the dome stays round the camera (as far away as the sky), and fades out as the light changes
export function updatePhotoSky(dome, camera, fade, fogColor) {
  if (!dome) return;
  dome.position.copy(camera.position);
  dome.material.opacity = fade;
  dome.visible = fade > 0.001;
  if (fogColor) dome.material.userData.uniforms.uHorizon.value.copy(fogColor);
}
