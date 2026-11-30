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
