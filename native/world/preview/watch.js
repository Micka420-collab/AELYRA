// Les calculs de la nuit, sans image : l'heure, les sens, les yeux et le point d'où regarder. Essayés à part dans tests/world/watch.mjs.
export const HOUR = 60000, DAY = 24 * HOUR;
// Le danger, d'une à trois lunes : ambre, orange, rouge. Les mêmes teintes pour les yeux, la carte et l'étiquette.
export const MOON = ["#93a5a8", "#ffc45e", "#ff8a3c", "#ff4d3d"];

// Une nuit porte un numéro et va de midi à midi, comme dans native/night : glisser l'heure de 23 h à 2 h ne change pas de nuit.
export const nightOf = ms => Math.floor((ms - 12 * HOUR) / DAY);
// La nuit qui compte à cette heure : celle en cours jusqu'à l'aube, la suivante dès cinq heures du matin.
export const tonight = ms => nightOf(ms + 7 * HOUR);
export const stamp = (night, hour) => (night + (hour < 12 ? 1 : 0)) * DAY + Math.round(hour * HOUR);
export function pass(at, seconds) {
  const next = at.hour + seconds * 1000 / HOUR;
  if (at.hour < 12 && next >= 12) at.night++;
  at.hour = next % 24;
}
// Heure arrêtée : le ciel ne bouge plus, mais les meutes marchent encore. À la fin de leur veille, elles la reprennent au début.
export function walking(ms, held, watches) {
  const into = (ms % DAY + DAY) % DAY;
  let back = DAY, ahead = DAY;
  for (const w of watches) { const from = w.from_h * HOUR; back = Math.min(back, (into - from + DAY) % DAY); ahead = Math.min(ahead, (from - into + DAY) % DAY || DAY); }
  return ms - back + (back + held) % (back + ahead);
}
// Jusqu'où une bête sent quelqu'un : la nuit élargit ses sens, jamais plus loin que sa laisse. Même règle que le serveur.
export const sight = (beast, senses, keep) => Math.max(beast.aggro_m, Math.min(beast.aggro_m * senses, beast.leash_m - keep));
// Jusqu'où une meute poursuit, compté depuis la plus proche de ses places : la plus longue laisse des siennes vaut pour toutes.
export const territory = (bodies, keep) => Math.max(...bodies.map(b => b.leash_m)) - keep;
// Ce qu'une meute décide d'un seul mouvement. `posts` : ses places, [x, y] ; `who` : la proie, ou null là où rien ne la poursuit ; `lost` :
// depuis combien de secondes elle est hors du territoire. Toutes renoncent à la fois, après `patience` secondes ; dans un abri, aussitôt.
export function pursue(posts, who, reach, lost, dt, patience) {
  const tied = who !== null && posts.some(([x, y]) => Math.hypot(who.x - x, who.z - y) <= reach), since = tied ? 0 : lost + dt;
  return { tied, lost: since, quit: who === null || since >= patience };
}

// Les yeux d'un mannequin : ses sommets qui luisent et qui ont un jumeau de l'autre côté de l'axe. Une lanterne ou une plume n'en a pas.
// Rend l'avant, l'écart et la hauteur de l'œil gauche ; le droit est en face.
export function eyesOf({ count, pos, rgba }, size) {
  const lit = [], e = 0.012 * size; let top = 0, front = 0;
  for (let i = 0; i < count; i++) { const p = [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]]; top = Math.max(top, p[2]); front = Math.max(front, p[0]); if (rgba[i * 4 + 3] > 100) lit.push(p); }
  if (!lit.length) return [0.1 * size, 0.032 * size, 0.935 * top];
  let pair = lit.filter(p => Math.abs(p[1]) > e && lit.some(q => Math.abs(q[0] - p[0]) < e && Math.abs(q[1] + p[1]) < e && Math.abs(q[2] - p[2]) < e));
  const mean = k => pair.reduce((s, p) => s + (k === 1 ? Math.abs(p[1] - mid) : p[k]), 0) / pair.length;
  let mid = 0;
  if (!pair.length) { pair = lit; mid = lit.map(p => p[1]).sort((a, b) => a - b)[lit.length >> 1]; }
  // Un masque plat luit de dos : ses yeux se portent sur son visage.
  const flat = front < 0.2 * size && mean(0) < front * 0.5;
  return [flat ? front : mean(0), Math.max(0.03 * size, mean(1)), mean(2)];
}

// D'où regarder passer une meute sans qu'elle sente personne : à pied sec, la vue dégagée sur l'endroit où elle sort et sur son chemin.
// `track` : où sera sa tête, instant après instant, [x, y] ; `crowd` : toutes ses bêtes, [x, y, instant] ; `shy` : la distance à garder
// à l'instant 0, quand elle sort de terre ; `scent` : celle à garder ensuite ; `stand(x, y)` : la hauteur du sol, ou null si l'on ne s'y
// tient pas ; `clear(de, à)` : vrai si rien ne cache la vue entre deux points [x, y, z].
export function lookout(track, crowd, shy, scent, stand, clear) {
  const aims = track.map(([x, y]) => { const h = stand(x, y); return h === null ? null : [x, y, h + 0.8]; });
  let best = null;
  for (let i = 2; i < track.length; i++) for (let ring = 0; ring < 3; ring++) for (let k = 0; k < 16; k++) {
    const a = k / 16 * 2 * Math.PI, far = scent + 1 + ring * 4, x = track[i][0] + Math.cos(a) * far, y = track[i][1] + Math.sin(a) * far;
    if (crowd.some(p => Math.hypot(p[0] - x, p[1] - y) < (p[2] ? scent : shy))) continue;
    const z = stand(x, y); if (z === null) continue;
    const eye = [x, y, z + 1.7], sees = aims.map(p => p !== null && clear(eye, p)), seen = sees.filter(Boolean).length / sees.length;
    // Voir tout le chemin compte le plus, puis la sortie de terre ; chaque mètre de trop les rapetisse.
    const open = seen * 3 + (sees[0] ? 1.5 : 0) - ring * 0.25 - Math.max(0, Math.hypot(track[0][0] - x, track[0][1] - y) - shy - 6) * 0.04;
    if (best && open <= best.score) continue;
    // Tourné vers l'endroit où elle sort, ou vers le premier point de son chemin que l'on voit, un peu en avance sur sa marche (`lean`) :
    // elle entre ainsi dans l'image au lieu de rester derrière le dos du visiteur.
    const from = Math.max(0, sees.indexOf(true)), p = aims[from] || [...track[0], z], q = track[Math.min(track.length - 1, from + 3)], d = Math.hypot(p[0] - x, p[1] - y), to = Math.atan2(p[1] - y, p[0] - x);
    const turn = Math.atan2(q[1] - y, q[0] - x) - to, lean = Math.sin(turn) < 0 ? -0.14 : 0.14, yaw = to + lean;
    // Une butte ou un arbre dans le dos colle la caméra au visiteur, qui cache alors tout.
    const score = open - (clear(eye, [x - Math.cos(yaw) * 7, y - Math.sin(yaw) * 7, z + 2.4]) ? 0 : 1.2);
    if (best && score <= best.score) continue;
    best = { x, y, yaw, lean, pitch: Math.max(-0.45, Math.min(0.3, Math.atan2(p[2] - eye[2], d))), seen, score };
  }
  return best;
}
