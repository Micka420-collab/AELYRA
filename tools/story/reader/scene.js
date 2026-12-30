'use strict';
/* Oréa vue du large. L'image suit la semaine et les votes : la voile de la fête, la tempête, le quartier, Halmyre, Cindre, les balises. */
const Scene = (() => {
  const NS = 'http://www.w3.org/2000/svg';
  const s = (tag, props, ...kids) => {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(props)) if (v != null) el.setAttribute(k, v);
    el.append(...kids.flat(9).filter(Boolean));
    return el;
  };
  const path = (d, fill, more = {}) => s('path', { d, fill, ...more });
  const range = n => [...Array(n).keys()];

  /* Ciel de chaque chapitre, du haut vers l'horizon. */
  const SKIES = [['#533f6e', '#c4707f', '#f9bd94'], ['#3c4f78', '#8d8fb4', '#e6c4b2'], ['#40566a', '#8a94a4', '#ecc9a4'], ['#4d7f9c', '#a5c6c6', '#fae0b4'],
    ['#37305f', '#83588a', '#ee9c85'], ['#543a44', '#a5624f', '#f0ae76'], ['#23586a', '#64a09c', '#d9e4c2'], ['#222b5c', '#54609a', '#cf9fae']];
  const STORM = ['#26353f', '#4b626b', '#8fa29d'];
  const SEA = ['#2d7175', '#1f5a61', '#174a52', '#103c44'];
  const WALLS = ['#f3dcbd', '#e9b99a', '#dfe3cf', '#d99a86', '#f0cfa2'], ROOFS = ['#8c3f3c', '#a4543f', '#6b3a4a', '#7c4a35'];

  function house(x, y, w, n, lit = true) {
    const h = w * (1.05 + (n % 3) * 0.22), wall = WALLS[n % WALLS.length], roof = ROOFS[n % ROOFS.length];
    return s('g', {}, s('rect', { x, y: y - h, width: w, height: h + 6, fill: wall }), s('rect', { x: x + w * 0.62, y: y - h, width: w * 0.38, height: h + 6, fill: '#3a2438', opacity: 0.2 }),
      path(`M${x - 3} ${y - h}L${x + w / 2} ${y - h - w * 0.7}L${x + w + 3} ${y - h}Z`, roof),
      s('rect', { x: x + w * 0.24, y: y - h * 0.68, width: w * 0.24, height: w * 0.3, fill: lit ? '#ffcf70' : '#5b4a55' }),
      n % 2 ? s('rect', { x: x + w * 0.6, y: y - h * 0.4, width: w * 0.2, height: w * 0.28, fill: lit ? '#ffb45e' : '#5b4a55' }) : null);
  }
  /* Le dos d'Oréa : hauteur de la carapace à une abscisse donnée. */
  const back = x => 128 + 0.00235 * (x - 690) ** 2;

  function lanterns(x1, y1, x2, y2, n, sag, r = 5) {
    const mid = [(x1 + x2) / 2, (y1 + y2) / 2 + sag];
    const at = t => [(1 - t) ** 2 * x1 + 2 * t * (1 - t) * mid[0] + t * t * x2, (1 - t) ** 2 * y1 + 2 * t * (1 - t) * mid[1] + t * t * y2];
    return s('g', {}, path(`M${x1} ${y1}Q${mid} ${x2} ${y2}`, 'none', { stroke: '#c79a86', 'stroke-width': 1.4 }),
      range(n).map(i => at((i + 0.5) / n)).map(([x, y], i) => s('ellipse', { cx: x, cy: y + r, rx: r * 0.82, ry: r, fill: ['#ffd36b', '#ff9d66', '#ffe9b0'][i % 3] })));
  }
  /* Les vagues débordent du cadre : un écran large et bas montre plus de mer, jamais un bord. */
  const EDGE = 2100;
  const wave = (y, step, high, fill, shift) => path(`M${-EDGE} 520V${y}${`q${step / 4} ${-high} ${step / 2} 0t${step / 2} 0`.repeat(Math.ceil((1300 + 2 * EDGE) / step))}V520Z`, fill, { class: `wave ${shift}` });
  function star(x, y, on, size = 5) {
    return on ? path(`M${x} ${y - size * 2}L${x + size * 0.5} ${y - size * 0.5}L${x + size * 2} ${y}L${x + size * 0.5} ${y + size * 0.5}L${x} ${y + size * 2}L${x - size * 0.5} ${y + size * 0.5}L${x - size * 2} ${y}L${x - size * 0.5} ${y - size * 0.5}Z`, '#fff3cf')
      : s('circle', { cx: x, cy: y, r: 3, fill: 'none', stroke: '#fff3cf', 'stroke-width': 1.2, opacity: 0.5 });
  }
  const BEACONS = [[118, 84], [214, 42], [330, 96], [432, 46], [858, 40], [964, 92], [1058, 38], [1140, 104]];

  /* Halmyre, la huitième : des toits qui sortent de l'eau, sous le regard d'Oréa. */
  function halmyre(week) {
    const lit = week >= 36;
    return s('g', {}, path('M26 366C44 322 96 300 168 300S292 326 306 366Z', '#3d6a72'), path('M168 300C240 300 292 326 306 366H214C216 336 200 312 168 300Z', '#2b525c'),
      [[70, 326, 22], [104, 312, 25], [140, 306, 28], [180, 306, 24], [214, 315, 26], [250, 330, 20]].map(([x, y, w], i) => house(x, y, w, i + 2, lit)));
  }

  /* Les villes qui marchent, de profil, tête à gauche. Sol à y = 0, dos vers y = -84, environ 300 de long.
     Pattes, plans et repères suivent la Ronde de la carte : six pattes pour Ostrelle, quatre pour les autres. */
  const leg = (x, knee, w, fill, lift = 0) => s('g', {}, path(`M${x} -66L${x + knee * 11} ${-34 - lift}L${x} ${-5 - lift}`, 'none', { stroke: fill, 'stroke-width': w, 'stroke-linejoin': 'round' }),
    s('rect', { x: x - w * 0.85, y: -8 - lift, width: w * 1.7, height: 9, rx: 3, fill }));
  const legs = (rows, near, dark) => [...rows.map(([x, k, w, l]) => leg(x + 13, k, w * 0.86, dark, l ? 0 : 5)), ...rows.map(([x, k, w, l]) => leg(x, k, w, near, l))];
  const pane = (x, y, w = 5, h = 7, fill = '#ffcf70') => s('rect', { x, y, width: w, height: h, fill });
  const eye = (x, y) => [s('circle', { cx: x, cy: y, r: 3.4, fill: '#1c2028' }), s('circle', { cx: x - 1, cy: y - 1, r: 1.1, fill: '#fff3cf' })];
  const puff = (rows, fill, opacity) => rows.map(([cx, cy, r]) => s('circle', { cx, cy, r, fill, opacity }));

  /* Ostrelle : un horaire bâti. Un étage, une horloge, et toutes d'accord. */
  function ostrelle() {
    const [near, dark, light] = ['#6d7f99', '#4b5a73', '#8496af'];
    return s('g', { class: 'beat' }, legs([[-92, -1, 15, 0], [6, 1, 15, 7], [104, 1, 15, 0]], near, dark),
      path('M-122 -86L-150 -100H-172L-180 -92L-176 -84L-150 -80L-122 -58Z', near), eye(-160, -93), path('M132 -86L176 -80L134 -62Z', dark),
      path('M-128 -88H136L146 -74L134 -54H-118L-132 -68Z', near), path('M40 -88H136L146 -74L134 -54H52Z', dark),
      [[236, 84], [180, 106], [124, 128], [68, 150]].map(([w, y], i) => s('g', {}, s('rect', { x: 4 - w / 2, y: -y - 22, width: w, height: 23, fill: i % 2 ? light : '#a9b8cb' }), s('rect', { x: 4 + w * 0.16, y: -y - 22, width: w * 0.34, height: 23, fill: near }),
        range(Math.floor(w / 28)).map(k => k * 14 + 16).flatMap(dx => [pane(4 - dx - 5, -y - 15), pane(4 + dx, -y - 15)]),
        s('circle', { cx: 4, cy: -y - 11, r: 8, fill: '#fff3cf' }), path(`M4 ${-y - 11}V${-y - 17}M4 ${-y - 11}H8.5`, 'none', { stroke: '#2b1410', 'stroke-width': 1.8 }))),
      path('M-2 -172L4 -192L10 -172Z', '#8c3f3c'));
  }

  /* Cindre : le grand four au milieu, des cheminées plus hautes que les toits, et ce que le serveur a fait de son Ancre. */
  function cindre(outcome) {
    const [near, dark, lit] = ['#5c464e', '#3d2c34', '#ff9a4d'], down = outcome === 'cindre_fallen';
    const smoke = outcome === 'cindre_freed' || down ? null : puff([[8, -196, 13], [36, -214, 19], [76, -226, 26], [122, -220, 21], [160, -204, 15]], outcome === 'cindre_tided' ? '#f4ebe0' : '#7d666c', 0.85);
    return s('g', { class: down ? null : 'cough' }, smoke, down ? null : legs([[-78, -1, 19, 0], [88, 1, 19, 6]], near, dark),
      s('g', { transform: down ? 'translate(0 46) rotate(7)' : null },
        path('M-112 -82C-136 -84 -150 -98 -168 -92C-180 -88 -182 -74 -172 -70L-146 -66C-136 -58 -126 -52 -108 -54Z', near), down ? path('M-164 -83h7', 'none', { stroke: '#1c2028', 'stroke-width': 2 }) : eye(-160, -83), path('M118 -78C146 -78 160 -66 176 -72C164 -54 138 -50 112 -56Z', dark),
        [[-78, 32], [-44, 48], [0, 58], [44, 50], [80, 34]].map(([x, h]) => [s('rect', { x: x - 7, y: -128 - h * 0.55, width: 14, height: h + 26, fill: '#2f2128' }), down ? null : s('rect', { x: x - 5, y: -128 - h * 0.55, width: 10, height: 4, fill: lit })]),
        path('M-122 -78C-112 -126 -58 -146 2 -146S114 -126 126 -78C120 -56 92 -48 0 -48S-116 -56 -122 -78Z', near), path('M30 -145C82 -138 118 -118 126 -78C120 -56 92 -48 34 -48C60 -76 58 -118 30 -145Z', dark),
        [[-1, 56], [-1, 82]].map(([cx, r], ring) => range(ring ? 9 : 6).map(i => Math.PI * (1.1 + (i + 0.5) * (ring ? 0.0889 : 0.1333))).map(a => pane(cx + Math.cos(a) * r * 1.22 - 3, -76 + Math.sin(a) * r * 0.7 - 3, 6, 6, down ? '#2f2128' : '#ffb45e'))),
        path('M-20 -62V-84C-20 -96 -10 -102 0 -102S20 -96 20 -84V-62Z', '#2f2128'), down ? null : path('M-13 -62V-82C-13 -90 -6 -95 0 -95S13 -90 13 -82V-62Z', lit, { class: 'glow' }),
        outcome === 'cindre_sworn' ? s('circle', { cx: 0, cy: -80, r: 23, fill: 'none', stroke: '#e79a5c', 'stroke-width': 5 }) : null));
  }

  /* Vesperine : la forteresse de l'arrière-garde. Un pas léger, un pas lourd, et la Grande Lampe pour ceux qui suivent. */
  function vesperine() {
    const [near, dark, light] = ['#7b6a80', '#564960', '#988799'];
    return s('g', { class: 'limp' }, s('g', { fill: '#e6e4e6' }, [[128, -30, 60, 26], [186, -46, 58, 32], [240, -26, 62, 24]].map(([cx, cy, rx, ry]) => s('ellipse', { cx, cy, rx, ry, opacity: 0.2 }))),
      legs([[-86, -1, 14, 6], [86, 1, 25, 0]], near, dark),
      path('M-124 -74C-140 -84 -158 -78 -172 -68C-184 -60 -182 -48 -170 -46L-140 -48L-116 -48Z', near), eye(-163, -60), path('M128 -72C152 -66 164 -56 186 -58C168 -42 140 -44 122 -50Z', dark),
      path('M-132 -66C-126 -92 -70 -102 4 -102S130 -92 138 -66C132 -46 92 -40 0 -40S-128 -46 -132 -66Z', near), path('M44 -101C96 -98 132 -88 138 -66C132 -46 92 -40 40 -40C66 -58 68 -84 44 -101Z', dark),
      [[-116, 232, 88, 24], [-78, 178, 108, 26], [-38, 116, 130, 26]].map(([x, w, y, h], i) => s('g', {}, path(`M${x} ${-y + 14}Q${x + w * 0.55} ${-y - h * 0.9} ${x + w} ${-y + 14}V${-y + 26}H${x}Z`, i % 2 ? near : light),
        range(4 - i).map(k => x + 18 + k * (w - 36) / (3.4 - i)).map(bx => path(`M${bx} ${-y + 2}l-9 26h12Z`, dark)))),
      [[-92, -92, 17], [-60, -104, 16], [-20, -122, 17], [44, -104, 18], [76, -90, 17]].map(([x, y, w], i) => house(x, y, w, i * 2 + 1)), [[-50, -112], [60, -112]].map(([x, y], i) => path(`M${x} ${y}l9 -7l9 7Z`, ['#ff8f6b', '#a9e6b0'][i])),
      s('rect', { x: 14, y: -176, width: 16, height: 46, fill: light }), s('circle', { cx: 22, cy: -184, r: 27, fill: '#ffd36b', opacity: 0.28, class: 'glow' }), s('rect', { x: 11, y: -196, width: 22, height: 22, rx: 4, fill: '#ffe9b0' }), path('M7 -196L22 -210L37 -196Z', '#4a2f3f'),
      path('M150 -56V-34M168 -56V-26', 'none', { stroke: '#c79a86', 'stroke-width': 1.6 }), s('rect', { x: 142, y: -34, width: 16, height: 10, fill: '#8c3f3c' }), path('M162 -26h12l-3 9h-6Z', '#caa27a'));
  }

  /* Aumelin : tout existe deux fois. Deux collines, deux tours, une passerelle, et les pieds joints. */
  function aumelin() {
    const [near, dark, moss] = ['#8a9562', '#667044', '#a9b67b'];
    return s('g', { class: 'amble' }, puff([[-60, -196, 6], [-50, -208, 9], [-34, -218, 12], [70, -196, 6], [80, -208, 9], [96, -218, 12]], '#f1e6d6', 0.7),
      legs([[-82, -1, 16, 0], [70, 1, 16, 0]], near, dark),
      path('M-122 -80C-138 -96 -158 -98 -172 -88C-182 -80 -178 -68 -166 -66L-142 -64L-116 -52Z', near), eye(-162, -81), path('M124 -76C146 -74 158 -84 172 -80C166 -62 144 -54 118 -56Z', dark),
      path('M-132 -74C-128 -112 -96 -126 -66 -126S-14 -112 0 -94C14 -112 36 -126 66 -126S128 -112 132 -74C126 -54 90 -48 0 -48S-126 -54 -132 -74Z', near), path('M84 -125C110 -120 130 -104 132 -74C126 -54 90 -48 36 -48C82 -62 104 -94 84 -125Z', dark), path('M0 -94C-10 -80 -10 -62 0 -48', 'none', { stroke: dark, 'stroke-width': 2.5 }),
      [[-100, -74], [-34, -66], [30, -72], [92, -68]].map(([cx, cy]) => s('ellipse', { cx, cy, rx: 13, ry: 6, fill: moss })),
      [-66, 66].map(x => [s('rect', { x: x - 8, y: -170, width: 16, height: 50, fill: '#f3dcbd' }), s('rect', { x: x + 2, y: -170, width: 6, height: 50, fill: '#3a2438', opacity: 0.2 }), s('rect', { x: x - 4, y: -164, width: 8, height: 10, fill: '#ffcf70' }), path(`M${x - 11} -170L${x} -188L${x + 11} -170Z`, '#8c3f3c')]),
      path('M-58 -146Q0 -136 58 -146', 'none', { stroke: '#6d5a55', 'stroke-width': 4 }), lanterns(-58, -158, 58, -158, 7, 15, 3.6),
      [[-114, -96], [-46, -112], [22, -106], [90, -102]].map(([x, y], i) => [house(x, y + 8, 15, i), house(x + 15, y + 8, 15, i)]));
  }

  /* Tessane, couchée sur le flanc : des rues qui montent le long des murs, et un port au creux de l'épaule. */
  function tessane() {
    const [near, dark, light] = ['#6f8f98', '#4d6974', '#8aa8ae'];
    const at = t => [[-34, -148], [44, -156], [98, -98], [98, 8]].reduce((sum, [x, y], i) => { const k = [1, 3, 3, 1][i] * (1 - t) ** (3 - i) * t ** i; return [sum[0] + k * x, sum[1] + k * y]; }, [0, 0]);
    const homes = [0.2, 0.33, 0.46, 0.59, 0.72, 0.85].map((t, i) => { const [x, y] = at(t), [u, v] = at(t + 0.01); return s('g', { transform: `translate(${x} ${y}) rotate(${Math.atan2(v - y, u - x) * 180 / Math.PI})` }, house(-8, 3, 16, i)); });
    return s('g', {}, homes, path('M-34 -112C-62 -120 -84 -112 -98 -96C-92 -88 -80 -90 -70 -94L-34 -84ZM-34 -58C-58 -64 -76 -56 -86 -42C-80 -36 -70 -38 -62 -40L-34 -32Z', dark),
      path('M-34 8V-148C44 -156 98 -98 98 8Z', near), path('M-34 8V-148C-22 -149 -10 -148 0 -146C-16 -96 -16 -44 -6 8Z', light),
      [[14, -143, 40], [48, -128, 66]].map(([x, y, end]) => path(`M${x} ${y}Q${end + 8} -70 ${end} 4`, 'none', { stroke: dark, 'stroke-width': 2.2, opacity: 0.7 })), range(5).map(i => pane(12 + i * 5, -112 + i * 22, 6, 5)), range(4).map(i => pane(44 + i * 5, -92 + i * 24, 6, 5)),
      path('M-34 -14C-60 -44 -92 -48 -122 -36C-146 -28 -158 -10 -150 4H-34Z', near), path('M-138 -14q7 5 14 0', 'none', { stroke: '#1c2028', 'stroke-width': 2.4 }), s('rect', { x: -62, y: -4, width: 70, height: 5, fill: '#6d5a55' }));
  }

  const RING = ['titan_ostrelle', 'titan_cindre', 'titan_vesperine', 'titan_aumelin'];
  const TOWNS = { titan_ostrelle: ostrelle, titan_cindre: cindre, titan_vesperine: vesperine, titan_aumelin: aumelin };
  /* Pose une ville. Une échelle négative la retourne : elle regarde alors vers la droite. */
  const place = (x, y, k, ...kids) => s('g', { transform: `translate(${x} ${y}) scale(${k} ${Math.abs(k)})` }, kids);

  /* Les Vannes-Basses, au pied du dos, selon le vote de la tempête. */
  function district(outcome) {
    const row = [[868, 24], [898, 27], [931, 23], [960, 26]];
    if (outcome === 'district_moved') return s('g', {}, path('M820 268h34v15h32v15h32v14h30l8 28H856Z', '#365a51'), [[812, 262, 22], [842, 276, 24], [874, 291, 22], [906, 304, 24]].map(([x, y, w], i) => house(x, y, w, i)));
    if (outcome === 'district_flooded') return s('g', {}, row.map(([x, w], i) => house(x, 366, w, i, false)), range(3).map(i => s('rect', { x: 872 + i * 38, y: 336 - (i % 2) * 4, width: 26, height: 5, fill: '#caa27a' })),
      s('rect', { x: 936, y: 316, width: 3, height: 20, fill: '#4a2f3f' }), path('M938 316L958 322L938 328Z', '#ff8f6b'));
    return s('g', {}, s('rect', { x: 850, y: 332, width: 150, height: 14, fill: '#6d5a55' }), row.map(([x, w], i) => house(x, 332, w, i)),
      outcome === 'district_saved' ? s('g', { fill: 'none', stroke: '#e08a55', 'stroke-width': 6, 'stroke-linecap': 'round' }, s('path', { d: 'M1020 286V336M1004 320Q1020 350 1036 320' }), s('circle', { cx: 1020, cy: 280, r: 6 })) : null);
  }

  function orea(week, outcomes) {
    const party = week === 1 || week === 52, homes = [[486, 24], [518, 26], [552, 28], [588, 25], [622, 30], [660, 27], [738, 28], [772, 25], [806, 24], [838, 22]];
    return s('g', { class: 'breath' },
      path('M452 250C410 214 372 206 334 222C300 236 276 262 268 286C264 302 282 310 304 304C328 300 344 300 362 312C390 330 420 350 452 350Z', '#4c7566'),
      path('M268 286C264 302 282 310 304 304C328 300 344 300 362 312C390 330 420 350 452 350L452 312C410 300 380 282 344 282C316 282 290 288 268 286Z', '#365a51'),
      path('M356 214C350 196 356 184 372 178C380 194 382 206 376 220Z', '#365a51'), s('circle', { cx: 318, cy: 256, r: 6, fill: '#1c2f2e' }), s('circle', { cx: 316, cy: 254, r: 2, fill: '#fff3cf' }),
      range(4).map(i => path(`M${470 + i * 126} 300h64l8 110h-80Z`, i % 2 ? '#365a51' : '#416a5d')),
      path(`M420 338C430 ${back(480)} 560 128 690 128S944 230 962 338C850 366 540 366 420 338Z`, '#5b8a71'),
      path('M690 128C822 128 944 230 962 338C900 354 820 360 742 360C820 300 800 180 690 128Z', '#41695a'),
      range(6).map(i => path(`M690 130Q${470 + i * 88} 190 ${446 + i * 98} ${346 + (i % 5 ? 8 : 0)}`, 'none', { stroke: '#8fb38d', 'stroke-width': 2.4, opacity: 0.55 })),
      range(9).map(i => s('ellipse', { cx: 474 + i * 52, cy: back(474 + i * 52) + 24 + (i % 3) * 9, rx: 16, ry: 8, fill: '#86ad6f' })),
      homes.map(([x, w], i) => house(x, back(x + w / 2) + 8, w, i)), [[570, 26], [612, 24], [648, 28], [716, 26], [752, 24]].map(([x, w], i) => house(x, back(x + w / 2) + 46, w, i + 3)),
      s('rect', { x: 694, y: 66, width: 22, height: 68, fill: '#f3dcbd' }), s('rect', { x: 706, y: 66, width: 10, height: 68, fill: '#3a2438', opacity: 0.2 }), s('rect', { x: 690, y: 50, width: 30, height: 18, fill: '#4a2f3f' }), s('rect', { x: 695, y: 53, width: 20, height: 12, fill: '#a9e6b0' }), path('M687 50L705 34L723 50Z', '#8c3f3c'),
      party || (week >= 22 && week <= 23) ? s('g', {}, s('rect', { x: 635, y: 22, width: 4, height: 118, fill: '#a8796c' }), lanterns(637, 26, 452, 262, 11, 34), lanterns(637, 26, 860, 208, 11, 30), party ? lanterns(637, 60, 494, 220, 7, 24, 4.5) : null, party ? lanterns(637, 60, 806, 176, 7, 22, 4.5) : null) : null,
      week >= 4 && week < 48 ? range(9).map(i => s('ellipse', { cx: 950 + i * 9, cy: 304 + i * 12, rx: i % 2 ? 3 : 7, ry: 8, fill: 'none', stroke: '#c97b4c', 'stroke-width': 3, transform: `rotate(-36 ${950 + i * 9} ${304 + i * 12})` })) : null,
      district(outcomes.storm_of_oaths));
  }

  const lamp = (x, y, r) => [s('circle', { cx: x, cy: y, r: r * 4, fill: '#ffd36b', opacity: 0.25, class: 'glow' }), s('circle', { cx: x, cy: y, r, fill: '#fff3cf' }), s('ellipse', { cx: x, cy: y + r * 6, rx: r * 3, ry: r * 0.6, fill: '#ffd36b', opacity: 0.5 })];
  /* Un pas d'eau : l'empreinte pleine que laisse une ville qui marche. */
  const print = (x, y, k) => s('g', {}, s('ellipse', { cx: x, cy: y, rx: 26 * k, ry: 7 * k, fill: '#123f47' }), s('ellipse', { cx: x + 2 * k, cy: y + 1.5 * k, rx: 22 * k, ry: 5 * k, fill: '#7fb3b4' }), s('ellipse', { cx: x - 5 * k, cy: y, rx: 8 * k, ry: 1.4 * k, fill: '#dff0ea' }));
  const air = sky => s('defs', {}, s('linearGradient', { id: 'air', x1: 0, y1: 0, x2: 0, y2: 1 }, sky.map((c, i) => s('stop', { offset: [0, 0.55, 1][i], 'stop-color': c }))));
  const sky = (week, chapter) => (week === 12 ? STORM : SKIES[chapter - 1]);

  /* Portrait d'une cité vue de loin, au ciel de la semaine. Chacune est montrée comme on la connaît à cette date. */
  function portrait(id, week, outcomes) {
    const land = RING.includes(id), risen = week >= 13, close = week >= 44;
    const sea = [s('rect', { x: 0, y: 156, width: 320, height: 44, fill: SEA[1] }), path(`M0 160${'q20 -5 40 0'.repeat(8)}V200H0Z`, SEA[2])];
    const picture = {
      titan_orea: () => [s('g', { transform: 'translate(-92 13) scale(0.41)' }, orea(week, outcomes)), sea],
      titan_halmyre: () => (risen ? [s('g', { transform: 'translate(-7 -204)' }, halmyre(week)), sea] : [sea, [[120, 178], [150, 184], [186, 178], [206, 186]].map(([cx, cy]) => s('ellipse', { cx, cy, rx: 9, ry: 2.4, fill: '#ffe08a', opacity: 0.75, class: 'glow' }))]),
      titan_tessane: () => [place(172, 162, 0.92, tessane()), sea, [[92, 168], [122, 174], [150, 168]].map(([x, y]) => [path(`M${x - 11} ${y}h22l-5 7h-12Z`, '#4a2f3f'), path(`M${x} ${y}v-26l13 19Z`, '#f3dcbd')])],
      titan_ileane: () => (close ? [lamp(206, 118, 7), s('g', { transform: 'translate(8 -48) scale(0.56)' }, halmyre(week)), sea] : [sea, lamp(236, 140, 3)]),
    };
    return s('svg', { viewBox: '0 0 320 200', preserveAspectRatio: 'xMidYMid slice', 'aria-hidden': 'true' }, s('rect', { x: 0, y: 0, width: 320, height: 200, fill: 'url(#air)' }),
      land ? [s('rect', { x: 0, y: 172, width: 320, height: 28, fill: '#3c5a4e' }), print(262, 186, 0.7), print(300, 191, 0.8), place(158, 180, 0.76, TOWNS[id](outcomes.cindre_wound))] : picture[id]());
  }

  /* Deux villes se rencontrent : au bout de la jetée d'Oréa, face à face, ou sans se voir. */
  function meeting({ meet, stop, titans, at }, week, outcomes) {
    const town = id => TOWNS[id](outcomes.cindre_wound), ground = [path('M-2100 372H3300V520H-2100Z', '#2f5046'), path('M-2100 408Q300 384 1200 404T3300 398V520H-2100Z', '#274439')], shore = wave(450, 260, 7, SEA[3], 'mid');
    if (meet === 'mole') return [wave(350, 180, 5, SEA[0], 'slow'), week >= 13 ? s('g', { transform: 'translate(-150 0)' }, halmyre(week)) : null, s('g', { transform: 'translate(-170 0)' }, orea(week, outcomes)),
      place(1030, 384, 1.18, town(titans.find(t => t !== 'titan_orea'))), s('g', { fill: '#6d5a55' }, s('rect', { x: 770, y: 350, width: 132, height: 8 }), range(5).map(i => s('rect', { x: 778 + i * 29, y: 356, width: 6, height: 30 }))), lanterns(772, 322, 902, 322, 6, 16, 4), wave(382, 140, 6, SEA[1], 'mid'), wave(410, 200, 8, SEA[2], 'slow'), wave(440, 260, 7, SEA[3], 'mid')];
    if (meet === 'hand') return [...ground, print(118, 426, 1.5), print(1085, 430, 1.6), path('M452 292Q600 186 748 292', 'none', { stroke: '#6d5a55', 'stroke-width': 8 }), lanterns(452, 276, 748, 276, 12, -104, 5),
      place(290, 408, -1.42, town(titans[0])), place(910, 408, 1.42, town(titans[1])), shore];
    return [...ground, shore, range(6).map(i => print(300 - i * 62, 428 - i * 9, 1.7 - i * 0.24)), place(760, 410, 1.42, town(at)),
      stop === 'stop_salt' ? s('g', { transform: 'translate(0 -6)' }, s('rect', { x: 404, y: 396, width: 46, height: 48, rx: 8, fill: '#7c4a35' }), s('rect', { x: 402, y: 408, width: 50, height: 4, fill: '#3a2438' }), s('rect', { x: 402, y: 428, width: 50, height: 4, fill: '#3a2438' }), s('rect', { x: 394, y: 388, width: 66, height: 9, fill: '#f3dcbd' }), range(4).map(i => s('rect', { x: 394 + i * 16.5, y: 388, width: 8, height: 9, fill: '#3a2438' })),
        s('ellipse', { cx: 412, cy: 386, rx: 6, ry: 3, fill: '#8a8f98' }), s('ellipse', { cx: 440, cy: 386, rx: 6, ry: 3, fill: '#fff3cf' }), week >= 47 ? [366, 476].map(x => path(`M${x - 14} 416h28v6h-28ZM${x - 11} 422l-3 24h5l3 -24ZM${x + 6} 422l3 24h5l-3 -24Z`, '#a4543f')) : null)
        : s('g', { transform: 'translate(0 -4)', 'stroke-width': 4, 'stroke-linecap': 'round' }, [[396, 330], [414, 296], [432, 340], [448, 322], [380, 350]].map(([x, y], i) => path(`M${x + 6} 446Q${x + 2} ${(446 + y) / 2} ${x} ${y}`, 'none', { stroke: i % 2 ? '#a9b67b' : '#8a9562' })), path('M412 318c-9 0 -11 8 -9 15l4 11h12l2 -11c8 2 10 -6 4 -9l-5 -1c-1 -4 -4 -5 -8 -5Z', '#e0523f', { stroke: 'none' }))];
  }

  function draw(svg, { week, chapter, outcomes, wide = false, meet = null }) {
    const storm = week === 12, colours = sky(week, chapter), lit = week < 40 ? 0 : week < 42 ? 7 : 8, passing = RING[week % 4];
    svg.setAttribute('preserveAspectRatio', wide ? 'xMidYMax meet' : 'xMidYMax slice');
    svg.replaceChildren(air(colours), s('rect', { x: -EDGE, y: -300, width: 1200 + 2 * EDGE, height: 680, fill: 'url(#air)' }),
      storm ? null : s('circle', { cx: 752, cy: 236, r: 152, fill: '#fff3cf', opacity: chapter > 6 ? 0.22 : 0.34 }),
      BEACONS.map(([x, y], i) => star(x, y, i < lit)), week < 44 ? lamp(1330, 336, 3) : null,
      ...(meet ? meeting(meet, week, outcomes) : [
        /* Au loin, une ville différente passe chaque semaine. */
        storm || (week >= 26 && week <= 39) ? null : s('g', { opacity: 0.5 }, place(1120, 356, 0.62, TOWNS[passing](outcomes.cindre_wound))),
        wave(350, 180, 5, SEA[0], 'slow'),
        week >= 26 && week <= 39 ? place(1130, 384, -1.05, cindre(outcomes.cindre_wound)) : null,
        week >= 13 ? halmyre(week) : null, orea(week, outcomes),
        wave(372, 140, storm ? 24 : 7, SEA[1], 'mid'), wave(404, 200, storm ? 18 : 8, SEA[2], 'slow'),
        week >= 46 ? s('g', { class: 'glow' }, s('ellipse', { cx: 166, cy: 420, rx: 40, ry: 9, fill: '#ff8f6b', opacity: 0.5 }), s('ellipse', { cx: 166, cy: 420, rx: 16, ry: 4.5, fill: '#fff3cf' })) : null,
        outcomes.storm_of_oaths === 'district_deep_port' ? range(5).map(i => s('g', {}, s('ellipse', { cx: 862 + i * 31, cy: 392 + (i % 2) * 14, rx: 13, ry: 11, fill: '#ffe08a', opacity: 0.2 }), s('ellipse', { cx: 862 + i * 31, cy: 392 + (i % 2) * 14, rx: 4.5, ry: 6, fill: '#ffe9b0' }))) : null,
        wave(440, 260, 7, SEA[3], 'mid'),
        storm ? s('g', { stroke: '#dfeae6', 'stroke-width': 1.6, opacity: 0.45 }, range(170).map(i => { const x = ((i * 137) % 3000) - 900, y = (i * 71) % 330; return s('path', { d: `M${x} ${y}l-10 30` }); })) : null]).flat(9).filter(Boolean));
  }
  return { draw, portrait };
})();
