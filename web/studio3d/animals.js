// PeakCut 3D: animals that really move, for the animals a story names (studio/anim3d/animals.py; plan 20 part G).
//
// Quaternius' animated animals (CC0), read with three.js' FBX reader. Each animal the story names gets its own copy
// (its own skeleton), stands the size a real one does, faces the way it goes (side on, like a picture book) and
// plays its own recorded movement: breathing and looking about while it stands, walking or running while it comes
// in or runs off (an animal with no run hops along). The movement is worked out from the time alone, so any frame
// looks the same however the scene is drawn (in pieces, by several browsers, with motion blur).
// Without the download the story's animal is the shape built from balls (story.js PROPS), as before.
import * as THREE from "three";
import { FBXLoader } from "./vendor/addons/loaders/FBXLoader.js";
import { clone as cloneSkinned } from "./vendor/addons/utils/SkeletonUtils.js";

const loaded = new Map();   // url -> the loaded animal (with its movements), once per scene

export async function loadAnimals(story) {
  const urls = [...new Set(((story && story.props) || []).map(p => p.animal && p.animal.url).filter(Boolean))];
  await Promise.all(urls.map(u => loaded.has(u) ? null : new FBXLoader().loadAsync(u).then(g => loaded.set(u, g)).catch(e => console.warn("animal", u, e))));
}

const pick = (clips, rx) => clips.find(c => rx.test(c.name));

// one animal of the story: {g, size, anim}, or null when its file is not there (the old shape is used then)
export function makeAnimal(a) {
  const src = a && loaded.get(a.url);
  if (!src) return null;
  const inner = cloneSkinned(src);
  inner.traverse(o => {
    if (!o.isMesh) return;
    o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;   // (a moving skeleton: its box is the rest pose)
    o.material = [].concat(o.material).map(m => new THREE.MeshStandardMaterial({
      color: (a.paint && a.paint[m.name]) ? new THREE.Color(a.paint[m.name]) : m.color.clone(), roughness: 0.85 }));
    if (o.material.length === 1) o.material = o.material[0];
  });
  // its size: as tall as the real animal, standing on the ground
  const box = new THREE.Box3().setFromObject(inner), size = box.getSize(new THREE.Vector3());
  const k = (a.height || 1) / Math.max(0.001, size.y);
  inner.scale.multiplyScalar(k);
  inner.position.y = -box.min.y * k;
  // the farm animals look along +z; side on (+x) is the way a thing that comes in from the side faces (story.js)
  const long = size.z >= size.x;
  inner.rotation.y = long ? Math.PI / 2 : 0;
  const g = new THREE.Group(); g.add(inner);
  const mixer = new THREE.AnimationMixer(inner), clips = src.animations || [];
  const acts = {};
  for (const [key, rx] of [["idle", /idle/i], ["walk", /walk(?!slow)|walking/i], ["run", /run/i], ["hop", /jump/i]]) {
    const c = pick(clips, rx); if (c) { const act = mixer.clipAction(c); act.play(); act.enabled = false; acts[key] = act; }
  }
  return { g, size: Math.max(a.height || 1, size.x * k, size.z * k) * 0.9, anim: { mixer, acts } };
}

// how it moves at time t: "idle", "walk" or "run"; which way it faces (yaw) is set by story.js
export function poseAnimal(b, how, t) {
  const A = b.anim; if (!A) return;
  const want = how === "run" ? (A.acts.run || A.acts.walk || A.acts.hop || A.acts.idle)
    : how === "walk" ? (A.acts.walk || A.acts.hop || A.acts.idle) : (A.acts.idle || A.acts.walk);
  for (const k in A.acts) A.acts[k].enabled = A.acts[k] === want;
  if (!want) return;
  const d = want.getClip().duration || 1;
  want.setEffectiveWeight(1); want.time = ((t % d) + d) % d;
  A.mixer.update(0);
}
