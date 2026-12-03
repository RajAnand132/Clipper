// Learned movements (the Motion Vault, studio/anim3d/motions.py): key poses over time, played smoothly.
//
// A movement is { seconds, loop, keys: [{ at, arm_l_raise, arm_r_raise, arm_l_out, arm_r_out, leg_l, leg_r, lean,
// turn, tilt, head_nod, head_turn, head_tilt, lift }] } with angles in radians (lift in metres). A joint a key does
// not set is at rest. Between two keys the pose eases from one to the other; the whole movement fades in and out over
// a quarter of a second, so it blends with whatever the character was doing.

const clamp01 = x => Math.max(0, Math.min(1, x));
const ease = x => { x = clamp01(x); return x * x * (3 - 2 * x); };
const lerp = (a, b, u) => a + (b - a) * u;

// the pose of a movement at time u (seconds into it): each joint, eased between the keys around u
export function poseAt(rec, u) {
  const keys = rec.keys || [];
  if (!keys.length) return {};
  const secs = Math.max(0.1, rec.seconds || keys[keys.length - 1].at || 1);
  if (rec.loop) u = ((u % secs) + secs) % secs; else u = Math.max(0, Math.min(secs, u));
  let i = 0;
  while (i < keys.length - 1 && keys[i + 1].at <= u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  // a recorded movement has many keys close together: straight between them; a designed one eases
  const f = b.at > a.at ? (u - a.at) / (b.at - a.at) : 0, k = rec.linear ? f : ease(f);
  const out = {};
  for (const j of ["arm_l_raise", "arm_r_raise", "arm_l_out", "arm_r_out", "elbow_l", "elbow_r", "leg_l", "leg_r",
                   "knee_l", "knee_r", "lean", "turn", "tilt", "head_nod", "head_turn", "head_tilt", "lift"]) {
    const va = a[j] || 0, vb = b[j] || 0;
    if (va || vb) out[j] = lerp(va, vb, k);
  }
  return out;
}

// put a character into the movement's pose at time t, mixed in by w (0: their own pose, 1: the movement's)
// The characters face the viewer, so their own left arm is arms[1] (on the right of the picture; it is also the one
// that holds things) and their right arm is arms[0]; legs the same way. Out to the side is +z for arms[1], -z for arms[0].
// only: "arms" plays just the arms, hands and head (a driver steering while sitting: the legs stay as they are)
export function playMotion(c, rec, t0, t1, t, only) {
  const fade = Math.min(0.25, (t1 - t0) / 3);
  const w = ease((t - t0) / fade) * ease((t1 - t) / fade);
  if (w <= 0) return;
  const p = poseAt(rec, t - t0);
  const arm = (a, raise, out, side) => {
    if (raise !== undefined) a.rotation.x = lerp(a.rotation.x, -raise, w);
    if (out !== undefined) a.rotation.z = lerp(a.rotation.z, side * out + (out ? 0 : a.userData.rest || 0), w);
  };
  arm(c.arms[1], p.arm_l_raise, p.arm_l_out, 1);
  arm(c.arms[0], p.arm_r_raise, p.arm_r_out, -1);
  if (only === "arms") {
    const jj = (l, v) => { const jt = l && l.userData.joint; if (jt && v !== undefined) jt.rotation.x = lerp(jt.rotation.x, -v, w); };
    jj(c.arms[1], p.elbow_l); jj(c.arms[0], p.elbow_r);
    if (p.head_turn !== undefined) c.head.rotation.y = lerp(c.head.rotation.y, p.head_turn, w);
    return;
  }
  if (p.leg_l !== undefined) c.legs[1].rotation.x = lerp(c.legs[1].rotation.x, -p.leg_l, w);
  if (p.leg_r !== undefined) c.legs[0].rotation.x = lerp(c.legs[0].rotation.x, -p.leg_r, w);
  // elbows bend forward, knees bend back (runtime.js limb)
  const j = (l, v, sign) => { const jt = l && l.userData.joint; if (jt && v !== undefined) jt.rotation.x = lerp(jt.rotation.x, sign * v, w); };
  j(c.arms[1], p.elbow_l, -1); j(c.arms[0], p.elbow_r, -1); j(c.legs[1], p.knee_l, 1); j(c.legs[0], p.knee_r, 1);
  if (p.lean !== undefined) c.body.rotation.x = lerp(c.body.rotation.x, p.lean, w);
  if (p.turn !== undefined) c.body.rotation.y = lerp(c.body.rotation.y, p.turn, w);
  if (p.tilt !== undefined) c.body.rotation.z = lerp(c.body.rotation.z, p.tilt, w);
  if (p.head_nod !== undefined) c.head.rotation.x = lerp(c.head.rotation.x, p.head_nod, w);
  if (p.head_turn !== undefined) c.head.rotation.y = lerp(c.head.rotation.y, p.head_turn, w);
  if (p.head_tilt !== undefined) c.head.rotation.z = lerp(c.head.rotation.z, p.head_tilt, w);
  if (p.lift !== undefined) c.root.position.y += p.lift * (c.scale || 1) * w;
}

// a walking style from real people (studio/anim3d/walks.py, 100STYLE; Step 6 part A5): one recorded step of 24
// poses, played round and round at the style's own pace (ph: the walk's phase in radians, as the cartoon walk's).
// amt: how much they are walking (0 standing .. 1), legK: smaller leg swings (a skirt or a long gown).
// Angles are absolute (legs, arms, elbows, knees, lean) or on top of what the body already does (head, turn, tilt).
export function styledWalk(c, st, ph, amt, legK = 1) {
  const K = st.keys, n = (K.leg_l || []).length;
  if (!n) return false;
  let u = ((ph * (st.rate || 1)) / (2 * Math.PI)) % 1; if (u < 0) u += 1;
  const x = u * n, i = Math.floor(x) % n, j = (i + 1) % n, f = x - Math.floor(x);
  const g = k => { const a = K[k]; return a ? a[i] + (a[j] - a[i]) * f : 0; };
  c.legs[1].rotation.x = -g("leg_l") * amt * legK; c.legs[0].rotation.x = -g("leg_r") * amt * legK;
  const jt = (l, v) => { const t = l && l.userData.joint; if (t) t.rotation.x = v; };
  jt(c.legs[1], g("knee_l") * amt * legK); jt(c.legs[0], g("knee_r") * amt * legK);
  c.arms[1].rotation.x = -g("arm_l_raise") * amt; c.arms[0].rotation.x = -g("arm_r_raise") * amt;
  const out = (a, v, side) => { if (v > 0) a.rotation.z = (a.userData.rest || a.rotation.z) + side * v * amt; };
  out(c.arms[1], g("arm_l_out"), 1); out(c.arms[0], g("arm_r_out"), -1);
  jt(c.arms[1], -g("elbow_l") * amt); jt(c.arms[0], -g("elbow_r") * amt);
  c.body.rotation.x = g("lean") * amt; c.body.rotation.z = g("tilt") * amt; c.body.rotation.y += g("turn") * amt * 0.6;
  c.body.position.y = g("lift") * amt;
  if (c.head) c.head.rotation.x += g("head_nod") * amt;
  if (c.skirt) c.skirt.rotation.z = Math.sin(ph) * 0.04 * amt;
  return true;
}
