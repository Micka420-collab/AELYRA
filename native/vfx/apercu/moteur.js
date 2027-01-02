'use strict';
// Moteur de l'aperçu des effets, hors d'Unreal. WebGL2, sans bibliothèque.
// Même repère qu'Unreal, en mètres : X devant, Y à droite, Z en haut.

const V = {
  plus: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], moins: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  fois: (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  croix: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  long: a => Math.hypot(a[0], a[1], a[2]), unit: a => { const n = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / n, a[1] / n, a[2] / n]; },
  mel: (a, b, t) => a.map((x, i) => x + (b[i] - x) * t),
};
const serre = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const rampe = (a, b, x) => serre((x - a) / (b - a));
const lisse = (a, b, x) => { const t = rampe(a, b, x); return t * t * (3 - 2 * t); };

// Quaternion [x, y, z, w] depuis trois axes orthonormés (colonnes).
function quat(x, y, z) {
  const [a, b, c] = [x, y, z], t = a[0] + b[1] + c[2];
  let q;
  if (t > 0) { const s = Math.sqrt(t + 1) * 2; q = [(b[2] - c[1]) / s, (c[0] - a[2]) / s, (a[1] - b[0]) / s, s / 4]; }
  else if (a[0] > b[1] && a[0] > c[2]) { const s = Math.sqrt(1 + a[0] - b[1] - c[2]) * 2; q = [s / 4, (b[0] + a[1]) / s, (c[0] + a[2]) / s, (b[2] - c[1]) / s]; }
  else if (b[1] > c[2]) { const s = Math.sqrt(1 + b[1] - a[0] - c[2]) * 2; q = [(b[0] + a[1]) / s, s / 4, (c[1] + b[2]) / s, (c[0] - a[2]) / s]; }
  else { const s = Math.sqrt(1 + c[2] - a[0] - b[1]) * 2; q = [(c[0] + a[2]) / s, (c[1] + b[2]) / s, s / 4, (a[1] - b[0]) / s]; }
  return q;
}
const tourne = (q, v) => { const u = [q[0], q[1], q[2]], t = V.fois(V.croix(u, v), 2); return V.plus(V.plus(v, V.fois(t, q[3])), V.croix(u, t)); };

// Matrices 4x4 en colonnes.
const M = {
  mul(a, b) { const r = new Float32Array(16); for (let c = 0; c < 4; c++) for (let l = 0; l < 4; l++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + l] * b[c * 4 + k]; r[c * 4 + l] = s; } return r; },
  persp(fov, ratio, n, f) { const t = 1 / Math.tan(fov / 2); return new Float32Array([t / ratio, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]); },
  ortho(l, h, n, f) { return new Float32Array([1 / l, 0, 0, 0, 0, 1 / h, 0, 0, 0, 0, 2 / (n - f), 0, 0, 0, (f + n) / (n - f), 1]); },
  vue(o, d, h, f) { return new Float32Array([d[0], h[0], -f[0], 0, d[1], h[1], -f[1], 0, d[2], h[2], -f[2], 0, -V.dot(d, o), -V.dot(h, o), V.dot(f, o), 1]); },
};
function regard(oeil, cible, roulis = 0) {
  const f = V.unit(V.moins(cible, oeil));
  let d = V.unit(V.croix([0, 0, 1], f)), h = V.croix(f, d);
  if (roulis) { const c = Math.cos(roulis), s = Math.sin(roulis), d2 = V.plus(V.fois(d, c), V.fois(h, s)); h = V.plus(V.fois(h, c), V.fois(d, -s)); d = d2; }
  return { oeil, f, d, h, m: M.vue(oeil, d, h, f), pixel: 0 };
}

// ---- les matières partagées avec Unreal : du HLSL vers le GLSL
function traduire(hlsl) {
  return hlsl.replace(/^#define VFX_.*$/gm, '').replace(/VFX_TEX\((\w+)\)/g, 'sampler2D $1').replace(/VFX_PASSE\((\w+)\)/g, '$1').replace(/VFX_LIRE_NIVEAU\(/g, 'textureLod(').replace(/VFX_LIRE_PENTES\(/g, 'textureGrad(').replace(/VFX_LIRE\(/g, 'texture(')
    .replace(/\bstatic const\b/g, 'const').replace(/\bfloat([234])\b/g, 'vec$1').replace(/\blerp\b/g, 'mix').replace(/\bfrac\b/g, 'fract')
    .replace(/\bsaturate\b/g, 'vfx_sature').replace(/\batan2\b/g, 'atan').replace(/\bddx\b/g, 'dFdx').replace(/\bddy\b/g, 'dFdy');
}
const SATURE = 'float vfx_sature(float x){return clamp(x,0.,1.);} vec2 vfx_sature(vec2 x){return clamp(x,0.,1.);} vec3 vfx_sature(vec3 x){return clamp(x,0.,1.);} vec4 vfx_sature(vec4 x){return clamp(x,0.,1.);}\n';

const ENTETE = '#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\nprecision highp sampler2DShadow;\n';
const TRI = ENTETE + 'out vec2 uv; void main(){ vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); uv = p; gl_Position = vec4(p * 2. - 1., 0., 1.); }';

const LUMIERE = `
uniform vec3 uOeil, uSoleil, uSoleilC, uCielH, uCielB, uSolC, uBrume;
uniform mat4 uOmbreM; uniform sampler2DShadow uOmbre; uniform float uNoir;
uniform vec4 uLampeP[6], uLampeC[6]; uniform int uLampes;
uniform vec4 uCapA[44], uCapB[44]; uniform int uCaps;
vec3 ciel(vec3 d, float flou) {
  float h = d.z, s = max(dot(d, uSoleil), 0.);
  vec3 c = mix(uCielB, uCielH, smoothstep(-.12 - flou * .4, .5 + flou * .3, h));
  c += uSoleilC * .11 * exp(-abs(h - .03) * mix(6., 2., flou)) * (.2 + .8 * pow(s, mix(4., 1.5, flou)));
  c += uSoleilC * .16 * pow(s, mix(26., 5., sqrt(flou)));
  return mix(c, uSolC * .5, smoothstep(.05 + flou * .3, -.15 - flou * .3, h));
}
float ombre(vec3 p, vec3 n) {
  vec4 q = uOmbreM * vec4(p + n * .012, 1.); vec3 c = q.xyz / q.w * .5 + .5;
  if (any(greaterThan(abs(c - .5), vec3(.499)))) return 1.;
  float s = 0., a = fract(52.9829 * fract(dot(gl_FragCoord.xy, vec2(.06711, .00584)))) * 6.2831;
  for (int i = 0; i < 12; i++) { float r = sqrt((float(i) + .5) / 12.) * .0016, t = a + float(i) * 2.39996; s += texture(uOmbre, vec3(c.xy + vec2(cos(t), sin(t)) * r, c.z - .0006)); }
  return s / 12.;
}
float d_segments(vec3 p1, vec3 d1, vec3 p2, vec3 d2, out float s) { // distance entre deux segments
  vec3 r = p1 - p2; float a = dot(d1, d1), e = max(dot(d2, d2), 1e-6), f = dot(d2, r), c = dot(d1, r), b = dot(d1, d2), k = a * e - b * b;
  s = k > 1e-6 ? clamp((b * f - c * e) / k, 0., 1.) : 0.; float t = (b * s + f) / e;
  if (t < 0.) { t = 0.; s = clamp(-c / a, 0., 1.); } else if (t > 1.) { t = 1.; s = clamp((b - c) / a, 0., 1.); }
  return length(p1 + d1 * s - p2 - d2 * t);
}
uniform vec4 uAmas[4]; uniform int uNAmas;
float cache(vec3 p, vec3 l) { // ombre douce des corps devant une lampe d'effet
  float o = 1.; vec3 d = l - p;
  for (int i = 0; i < uCaps; i++) { float s, r = uCapA[i].w, x = d_segments(p, d, uCapA[i].xyz, uCapB[i].xyz - uCapA[i].xyz, s); float flou = .02 + s * .16; o *= mix(.10, 1., smoothstep(r - flou * .5, r + flou, x)); }
  return o;
}
float creux(vec3 p, vec3 n) { // contact des corps sur le sol
  float o = 1.; bool pres = false; for (int i = 0; i < uNAmas; i++) pres = pres || distance(p.xy, uAmas[i].xy) < 1.7; if (!pres) return o;
  for (int i = 0; i < uCaps; i++) { vec3 a = uCapA[i].xyz, b = uCapB[i].xyz, ba = b - a; float t = clamp(dot(p - a, ba) / dot(ba, ba), 0., 1.); vec3 d = a + ba * t - p; float l = length(d), r = uCapA[i].w; o *= 1. - .8 * clamp(dot(n, d) / l + .15, 0., 1.) * r * r / max(l * l, r * r); }
  return o;
}
vec3 fresnel(vec3 f0, float c) { return f0 + (1. - f0) * pow(1. - c, 5.); }
vec3 brdf(vec3 n, vec3 v, vec3 l, vec3 alb, vec3 f0, float rug) {
  vec3 h = normalize(v + l); float nl = max(dot(n, l), 0.), nv = max(dot(n, v), 1e-3), nh = max(dot(n, h), 0.), vh = max(dot(v, h), 0.);
  float a = rug * rug, a2 = a * a, d = a2 / (3.14159 * pow(nh * nh * (a2 - 1.) + 1., 2.)), k = a * .5, g = .25 / ((nv * (1. - k) + k) * (nl * (1. - k) + k));
  vec3 f = fresnel(f0, vh); return (alb / 3.14159 * (1. - f) + d * g * f) * nl;
}
vec3 eclairer(vec3 p, vec3 n, vec3 v, vec3 alb, float rug, float met, float ao, bool sol) {
  vec3 f0 = mix(vec3(.04), alb, met), dif = alb * (1. - met); float nv = max(dot(n, v), 1e-3);
  vec3 c = brdf(n, v, uSoleil, dif, f0, rug) * uSoleilC * 3.14159 * ombre(p, n);
  vec3 amb = mix(uSolC, uCielH * 1.15 + uCielB * .35, n.z * .5 + .5);
  vec3 r = reflect(-v, n), f = f0 + (max(vec3(1. - rug), f0) - f0) * pow(1. - nv, 5.);
  float so = clamp(pow(nv + ao, exp2(-16. * rug - 1.)) - 1. + ao, 0., 1.);
  c += (dif * amb * ao + ciel(r, rug) * f * so * mix(1., .55, rug)) * uNoir;
  c += brdf(n, v, normalize(vec3(-.45, .75, .5)), dif, f0, rug) * vec3(.20, .24, .38) * ao * uNoir;
  for (int i = 0; i < uLampes; i++) {
    vec3 d = uLampeP[i].xyz - p; float l = length(d), w = uLampeP[i].w, att = pow(clamp(1. - pow(l / w, 4.), 0., 1.), 2.) / (l * l + .06);
    if (att * max(uLampeC[i].r, uLampeC[i].b) < .003) continue;
    float o = sol && i < 3 ? cache(p, uLampeP[i].xyz) : 1.;
    vec3 ld = d / l; vec3 b = brdf(n, v, ld, dif, f0, max(rug, .16));
    if (!sol) b += dif * .10 * max(.35 + .65 * dot(n, ld), 0.);
    c += b * uLampeC[i].rgb * att * o * mix(ao, 1., .6);
  }
  return c;
}
vec3 brumer(vec3 c, vec3 p) {
  vec3 d = p - uOeil; float l = length(d); d /= l; float s = max(dot(d, uSoleil), 0.);
  float f = 1. - exp(-l * .012 - max(l - 8., 0.) * .055);
  return mix(c, uBrume * uNoir + uSoleilC * .035 * pow(s, 5.) * uNoir, f);
}
`;

const CORPS_VS = ENTETE + `
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec2 m; layout(location=3) in uvec4 o; layout(location=4) in vec4 w;
uniform mat4 uVP; uniform vec4 uOs[78]; uniform bool uFixe;
out vec3 vP, vN, vR, vNR; flat out int vM; out float vAO;
void main() {
  vec3 q = p * 4.; vec4 a, b, c;
  a = vec4(0.); b = vec4(0.); c = vec4(0.);
  if (uFixe) { a = uOs[0]; b = uOs[1]; c = uOs[2]; }
  else for (int i = 0; i < 4; i++) { int k = int(o[i]) * 3; a += uOs[k] * w[i]; b += uOs[k + 1] * w[i]; c += uOs[k + 2] * w[i]; }
  vP = vec3(dot(a, vec4(q, 1.)), dot(b, vec4(q, 1.)), dot(c, vec4(q, 1.)));
  vN = vec3(dot(a.xyz, n), dot(b.xyz, n), dot(c.xyz, n)); vR = q; vNR = n; vM = int(m.x + .5); vAO = m.y / 255.;
  gl_Position = uVP * vec4(vP, 1.);
}`;
const OMBRE_FS = ENTETE + 'void main(){}';
// Image de choc : deux tons par corps, la lumière vient du point d'impact. r : au jour ; g : corps ; b : arme.
const CHOC_FS = ENTETE + 'in vec3 vP, vN, vR, vNR; flat in int vM; in float vAO; out vec4 sortie; uniform vec3 uFoyer, uOeil; uniform float uArme; void main() { vec3 n = normalize(vN), v = normalize(uOeil - vP), l = normalize(uFoyer - vP); if (dot(n, v) < 0.) n = -n; sortie = vec4(step(.10, dot(n, l) + .35 * vAO - .30), 1., uArme, 1.); }';

const CORPS_FS = ENTETE + `
in vec3 vP, vN, vR, vNR; flat in int vM; in float vAO; out vec4 sortie;
uniform sampler2D uBruits; uniform vec3 uCouleur[8]; uniform vec4 uCoeur; uniform float uEclair; uniform vec3 uEclairC;
${LUMIERE}
vec4 tri(vec3 p, vec3 n, float e) { vec3 w = pow(abs(n), vec3(4.)); w /= w.x + w.y + w.z; return texture(uBruits, p.yz * e) * w.x + texture(uBruits, p.xz * e) * w.y + texture(uBruits, p.xy * e) * w.z; }
void main() {
  vec3 n = normalize(vN), v = normalize(uOeil - vP), nr = normalize(vNR); if (dot(n, v) < 0. && (vM == 3 || vM == 7)) n = -n;
  vec4 g = tri(vR, nr, 1.7), f = tri(vR, nr, 9.); float ao = vAO * vAO;
  vec3 alb = uCouleur[vM]; float rug = .6, met = 0.; vec3 em = vec3(0.);
  if (vM == 0 || vM == 7) { float trame = .5 + .5 * sin(vR.z * 900. + sin(vR.x * 700. + vR.y * 700.)); alb *= .75 + .5 * g.r; rug = .86 - .1 * trame; em = vec3(0.); alb += alb * 2. * pow(1. - max(dot(n, v), 0.), 3.); if (vM == 7) { float r = pow(max(dot(-uSoleil, v), 0.), 2.); em = alb * uSoleilC * .18 * r; alb *= .8 + .4 * g.b; } }
  else if (vM == 1) { float strate = tri(vec3(vR.xy * .25, vR.z * 2.4), nr, 2.).b; alb *= mix(.62, 1.12, strate * .55 + g.r * .45); float us = smoothstep(.62, .95, vAO + (f.r - .5) * .5); alb = mix(alb * vec3(.62, .60, .64), alb * 1.12, us); rug = mix(.62, .36, us) + (f.r - .5) * .14; }
  else if (vM == 2) { alb *= .7 + .6 * g.r; alb = mix(alb, vec3(.10, .20, .17), smoothstep(.62, .25, vAO) * .8); rug = .30 + .28 * f.r; met = .95; }
  else if (vM == 3) { rug = .17 + .16 * texture(uBruits, vec2(vR.x * 6., vR.z * .6)).b; met = 1.; alb *= .9 + .2 * f.b; }
  else if (vM == 5) { em = uCoeur.rgb * uCoeur.a; alb = vec3(.02); }
  else { alb *= .7 + .6 * f.r; rug = .55 + .25 * g.r; }
  float pente = .10; n = normalize(n + ((tri(vR + .001, nr, 9.).rgr - f.rgr) * 3. + (f.rgr - .5) * pente) * (vM == 3 || vM == 5 ? 0. : .5));
  vec3 c = eclairer(vP, n, v, alb, rug, met, ao, false) + em;
  float liseré = pow(1. - max(dot(n, v), 0.), 2.5); c = mix(c, uEclairC * (.35 + 1.2 * liseré), uEclair);
  sortie = vec4(brumer(c, vP), 1.);
}`.replace(/liseré/g, 'lisere');

const SOL_VS = ENTETE + 'uniform mat4 uVP; out vec3 vP; void main(){ vec2 c = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)) * 2. - 1.; vP = vec3(c * 40., 0.); gl_Position = uVP * vec4(vP, 1.); }';
// Le sol est cuit une fois dans deux images : dallage tournant, joints, strates, éclats, usure.
const SOL_CUIT = ENTETE + `
in vec2 uv; layout(location=0) out vec4 s0; layout(location=1) out vec4 s1; uniform sampler2D uBruits; uniform float uCote;
float h1(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec4 B(vec2 p) { return textureLod(uBruits, p, 0.); }
float fbm(vec2 p) { return B(p).r * .55 + B(p * 2.7 + .31).r * .28 + B(p * 7.1 + .77).r * .17; }
// distance au joint, numéro de dalle
vec3 dalle(vec2 p) {
  vec2 c = p + (vec2(fbm(p * .13), fbm(p * .13 + .5)) - .5) * .20; float r = length(c), a = atan(c.y, c.x);
  float larg = .62, k = floor(r / larg), dr = r - k * larg; if (r < .95) { k = 0.; dr = .4; }
  float n = max(5., floor(6.2831 * (k + .5) * larg / mix(.72, 1.25, h1(vec2(k, 3.))))), dec = h1(vec2(k, 7.)) * 6.2831;
  float t = (a + dec) / 6.2831 * n, i = floor(t), biais = (h1(vec2(k, i)) - .5) * .28; t = t - i;
  float rm = (k + .5) * larg, da = min(t, 1. - t) * 6.2831 / n * max(rm, .5) + (dr / larg - .5) * biais * .3 * (t < .5 ? 1. : -1.);
  float e = min(da, min(dr, larg - dr)); if (r < .95) { e = .95 - r; i = 0.; }
  if (k == 1. && r > .95) e = min(da, min(r - .95, larg * 2. - r));
  return vec3(e, k * 71. + i, h1(vec2(k * 71. + i, 1.)));
}
float relief(vec2 p, out vec3 d, out float grav) {
  d = dalle(p); float h = 0.;
  float bord = d.x + (fbm(p * .9) - .5) * .030 + (B(p * 1.9).g - .5) * .010, joint = smoothstep(.004, .022, bord);
  float ch = smoothstep(.0, .045, bord); vec2 inc = vec2(h1(vec2(d.y, 4.)), h1(vec2(d.y, 5.))) - .5;
  vec2 q = p * mat2(cos(d.z * 6.), sin(d.z * 6.), -sin(d.z * 6.), cos(d.z * 6.));
  float strate = B(vec2(q.x * .16, q.y * .55 + d.z)).b, feuil = floor(fbm(q * .21 + d.z) * 5.) / 5.;
  grav = smoothstep(.35, .0, joint);
  h = joint * (.60 + d.z * .16 + dot(inc, p - floor(p)) * .05 + feuil * .10 + strate * .045 + ch * .07) + fbm(p * 1.3) * .05 + B(p * 5.).r * .018 * joint + grav * B(p * 4.3).g * .16;
  return h;
}
void main() {
  vec2 p = (uv - .5) * uCote; vec3 d, x; float g, y, e = uCote / 3072.;
  float h = relief(p, d, g), hx = relief(p + vec2(e, 0.), x, y), hy = relief(p + vec2(0., e), x, y);
  vec3 n = normalize(vec3((h - hx) * .055 / e, (h - hy) * .055 / e, 1.));
  vec3 ivoire = mix(vec3(.30, .265, .215), vec3(.205, .195, .185), d.z), c = ivoire * (.70 + .55 * fbm(p * .8 + d.z));
  c = mix(c, vec3(.115, .125, .095), smoothstep(.52, .85, fbm(p * .19 + .2)) * .55); // patine vert sauge
  c = mix(c, vec3(.16, .115, .085) * (.5 + B(p * 4.3).g * .7), g);
  float usure = smoothstep(.5, .9, h); c *= mix(.72, 1.1, usure);
  float mouille = smoothstep(.56, .74, fbm(p * .085 + .63));
  float rug = mix(.78 - .22 * usure + (B(p * 3.).r - .5) * .16, .17 + .2 * (1. - usure), mouille * .85); c *= mix(1., .55, mouille);
  n = normalize(mix(n, vec3(0., 0., 1.), mouille * .55 * (1. - usure)));
  s0 = vec4(sqrt(c), rug); s1 = vec4(n.xy * .5 + .5, mix(.35, 1., smoothstep(.15, .62, h)), h);
}`;
// Le sol du lieu, lu n'importe où : le sol lui-même s'en sert, et les dalles qu'une attaque arrache gardent la même pierre.
const SOL_LU = `uniform sampler2D uSol0, uSol1, uBruits; uniform float uCote;
vec4 sol_lu(vec2 p, vec2 dx, vec2 dy, out vec3 n, out float ao) {
  vec4 a = textureGrad(uSol0, p / uCote + .5, dx / uCote, dy / uCote), b = textureGrad(uSol1, p / uCote + .5, dx / uCote, dy / uCote);
  n.xy = b.xy * 2. - 1.; n.z = sqrt(max(1. - dot(n.xy, n.xy), .05)); n = normalize(n); vec3 alb = a.rgb * a.rgb;
  float hors = smoothstep(uCote * .40, uCote * .48, length(p) + (textureGrad(uBruits, p * .11, dx * .11, dy * .11).r - .5) * 1.6); vec4 tb = textureGrad(uBruits, p * .23, dx * .23, dy * .23), tc = textureGrad(uBruits, p * 1.1, dx * 1.1, dy * 1.1);
  alb = mix(alb, vec3(.060, .050, .050) * (.5 + tb.r * .7 + tc.r * .4), hors); n = normalize(mix(n, vec3((tc.rg - .5) * .5, 1.), hors)); ao = mix(b.z, 1., hors); return vec4(alb, mix(a.a, .92, hors));
}
`;
const SOL_FS = ENTETE + `
in vec3 vP; out vec4 sortie;
${LUMIERE}${SOL_LU}
void main() {
  vec3 n; float ao; vec4 a = sol_lu(vP.xy, dFdx(vP.xy), dFdy(vP.xy), n, ao);
  sortie = vec4(brumer(eclairer(vP, n, normalize(uOeil - vP), a.rgb, a.a, 0., ao * creux(vP, n), true), vP), 1.);
}`;
const FOND_FS = ENTETE + `in vec2 uv; out vec4 sortie; uniform mat4 uInv; ${LUMIERE}
void main() { vec4 a = uInv * vec4(uv * 2. - 1., 1., 1.); vec3 d = normalize(a.xyz / a.w - uOeil); vec3 c = ciel(d, 0.); float f = exp(-max(d.z, 0.) * 9.); sortie = vec4(mix(c, uBrume + uSoleilC * .035 * pow(max(dot(d, uSoleil), 0.), 5.), f * .8) * uNoir, 1.); }`;

// ---- couches d'effets : design/vfx/couches.json dit quelle fonction appeler, sur quel maillage, avec quelles images
const NOMS_VS = 'vec2 uv = aUV.xy; vec3 p = aP; float grain = aUV.z, age = uAge, graine = uGraine; vec4 A = uA, B = uB, C = uC, D = uD; vec3 oeil = uOeilL, droite = uDroiteL, haut = uHautL, bas = uBasL; float pixel = uPixel, fin = 1.;';
const COUCHE_VS = `
layout(location=0) in vec4 aUV; layout(location=1) in vec3 aP;
uniform mat4 uVP; uniform vec3 uP, uOeilL, uDroiteL, uHautL, uBasL; uniform vec4 uQ, uA, uB, uC, uD; uniform float uGraine, uAge, uPixel;
out vec2 vUV; out vec3 vP, vR; out float vReste, vGrain, vFin;
vec3 quat_t(vec4 q, vec3 v) { vec3 t = 2. * cross(q.xyz, v); return v + q.w * t + cross(q.xyz, t); }
`;
const NOMS_FS = 'vec2 uv = vUV; float reste = vReste, grain = vGrain, age = uAge, graine = uGraine; vec4 A = uA, B = uB, C = uC, D = uD; vec3 coeur = uCoeur, teinte = uTeinte, encre = uEncre, vue = uVue;';
const COUCHE_FS = `
in vec2 vUV; in vec3 vP; in float vReste, vGrain, vFin; out vec4 sortie;
uniform vec4 uA, uB, uC, uD; uniform vec3 uCoeur, uTeinte, uEncre, uVue; uniform float uGraine, uAge, uGain, uOpacite, uDoux; uniform vec2 uPlans; uniform sampler2D uProf;
float loin(float z) { return uPlans.x * uPlans.y / (uPlans.y + z * (uPlans.x - uPlans.y)); }
float fondu() { float s = loin(texelFetch(uProf, ivec2(gl_FragCoord.xy), 0).r), f = loin(gl_FragCoord.z); return s < f - .004 ? 0. : clamp((s - f + .004) / uDoux, 0., 1.); }
`;
// La fumée est la seule matière éclairée dans l'aperçu : six lumières reçues, comme dans le jeu.
const FUMEE_FS = m => `${LUMIERE}
uniform vec3 uDroite, uHaut, uFace; ${m.images.map(i => `uniform sampler2D u_${i};`).join(' ')}
void ajoute(vec3 d, vec3 c, inout vec3 r, inout vec3 h, inout vec3 f, inout vec3 g, inout vec3 b, inout vec3 k) { float x = dot(d, uDroite), y = dot(d, uHaut), z = -dot(d, uFace); r += c * max(x, 0.); g += c * max(-x, 0.); h += c * max(y, 0.); b += c * max(-y, 0.); f += c * max(z, 0.); k += c * max(-z, 0.); }
vec4 fumee() {
  vec3 r = vec3(0.), h = r, f = r, g = r, b = r, k = r;
  ajoute(uSoleil, uSoleilC * .55 * uNoir, r, h, f, g, b, k); ajoute(vec3(0., 0., 1.), uCielH * 1.6 * uNoir, r, h, f, g, b, k); ajoute(vec3(0., 0., -1.), uSolC * .8 * uNoir, r, h, f, g, b, k); ajoute(-uFace, vec3(.05, .06, .09) * uNoir, r, h, f, g, b, k);
  for (int i = 0; i < uLampes; i++) { vec3 d = uLampeP[i].xyz - vP; float l = length(d), w = uLampeP[i].w; ajoute(d / l, uLampeC[i].rgb * .16 * pow(clamp(1. - pow(l / w, 4.), 0., 1.), 2.) / (l * l + .25), r, h, f, g, b, k); }
  vec2 c = vUV * .5 + .5; if (fract(vGrain * .37) > .5) c.x = 1. - c.x;
  float x = clamp(vReste, 0., .999) * 62., i = floor(x); vec2 u0 = (vec2(mod(i, 8.), floor(i / 8.)) + vec2(c.x, 1. - c.y)) / 8., u1 = (vec2(mod(i + 1., 8.), floor((i + 1.) / 8.)) + vec2(c.x, 1. - c.y)) / 8.;
  if (fract(vGrain * .37) > .5) { vec3 t = r; r = g; g = t; }
  vec3 alb = uTeinte; return matiere_fumee(u0, u1, x - i, uC, r * alb, h * alb, f * alb, g * alb, b * alb, k * alb, uCoeur, vReste, ${m.images.map(i => 'u_' + i).join(', ')});
}`;
// Solides : éclairés comme le décor, normales de facette tirées de la géométrie elle-même.
const SOLIDE_FS = matiere => `
in vec3 vP, vR; in float vReste, vGrain; out vec4 sortie; uniform sampler2D uBruits; uniform vec3 uCoeur, uTeinte, uEncre; uniform float uGain;
${LUMIERE}
void main() {
  if (vReste <= .0005) discard;
  vec3 n = normalize(cross(dFdx(vP), dFdy(vP))), v = normalize(uOeil - vP), nr = normalize(cross(dFdx(vR), dFdy(vR)) + vec3(0., 0., 1e-7)); if (dot(n, v) < 0.) n = -n;
  float c = clamp(dot(n, v), 0., 1.); vec3 cote = normalize(cross(nr, abs(nr.z) < .9 ? vec3(0., 0., 1.) : vec3(1., 0., 0.))), vr = nr * c + cote * sqrt(1. - c * c), p = vR + vGrain * 1.7;
  vec4 m = ${matiere}(p, nr, vr, uTeinte, uEncre, uBruits); vec3 feu = ${matiere}_feu(p, nr, vr, uGain, uCoeur, uTeinte, uBruits);
  n = vfx_bosse(vP, n, ${matiere}_relief(p, nr, uBruits));
  sortie = vec4(brumer(eclairer(vP, n, v, m.rgb, m.a, 0., 1., false) + feu, vP), 1.);
}`;
// Un solide qui lit ses propres images : il rend sa couleur, la pente de son relief et sa lumière d'un seul coup.
const RELEVE_FS = m => `
in vec3 vP, vR; in float vReste, vGrain; out vec4 sortie; ${m.images.map(i => `uniform sampler2D u_${i};`).join(' ')} uniform vec3 uCoeur, uTeinte, uEncre; uniform float uGain;
${LUMIERE}
void main() {
  if (vReste <= .0005) discard;
  vec3 n = normalize(cross(dFdx(vP), dFdy(vP))), v = normalize(uOeil - vP), nr = normalize(cross(dFdx(vR), dFdy(vR)) + vec3(0., 0., 1e-9)); if (dot(n, v) < 0.) n = -n;
  vec3 pente, feu; vec4 c = ${m.appel}(vR + vGrain * vec3(1.7, 2.3, .31), nr, uGain, uCoeur, uTeinte, uEncre, ${m.images.map(i => 'u_' + i).join(', ')}, pente, feu);
  n = normalize(n - vfx_vers_monde(pente - nr * dot(pente, nr), vR, vP));
  sortie = vec4(brumer(eclairer(vP, n, v, c.rgb, c.a, 0., 1., false) + feu, vP), 1.);
}`;
// Un solide creux : la surface est plate, la matière cherche elle-même ce qu'on voit dessous, avec sa normale et sa lumière.
const CREUX_FS = m => `
in vec2 vUV; in vec3 vP; out vec4 sortie; ${m.images.map(i => `uniform sampler2D u_${i};`).join(' ')} uniform vec3 uCoeur, uTeinte, uEncre, uOeilL; uniform vec4 uA, uC, uD, uQ; uniform float uGain, uGraine;
${LUMIERE}${SOL_LU}
vec3 monde(vec3 v) { vec3 t = 2. * cross(uQ.xyz, v); return v + uQ.w * t + cross(uQ.xyz, t); }
void main() {
  vec2 dx = dFdx(vP.xy), dy = dFdy(vP.xy); vec3 n, feu, lieu; float jour, ao; vec4 c = ${m.appel}(vUV, uA.xy, uC, uD, uOeilL, uCoeur, uTeinte, uEncre, uGain, uGraine, 1., ${m.images.map(i => 'u_' + i).join(', ')}, n, feu, jour, lieu);
  if (jour < 0.) discard;
  vec3 g; vec4 s = sol_lu(vP.xy + monde(vec3(lieu.xy, 0.)).xy, dx, dy, g, ao);
  n = monde(n); n = normalize(n + vec3(g.xy / g.z, 0.) * lieu.z); c = mix(c, s, lieu.z); ao = mix(1., ao, lieu.z) * creux(vP, n);
  sortie = vec4(brumer(eclairer(vP, n, normalize(uOeil - vP), c.rgb, c.a, 0., jour * ao, true) * jour + feu, vP), 1.);
}`;
// Une fine couche posée sur un corps : états, éclair du coup, corps d'un instant plus tôt.
const ETAT_FS = `
in vec3 vP, vN, vR, vNR; flat in int vM; in float vAO; out vec4 sortie; uniform vec3 uOeil, uCoeur, uTeinte, uEncre; uniform float uMode, uForce, uAge; uniform sampler2D uProf, uBruits; uniform vec2 uPlans;
float loin(float z) { return uPlans.x * uPlans.y / (uPlans.y + z * (uPlans.x - uPlans.y)); }
void main() {
  float s = loin(texelFetch(uProf, ivec2(gl_FragCoord.xy), 0).r), f = loin(gl_FragCoord.z); if (s < f - (uMode < .5 ? 0. : .012)) discard;
  vec3 nr = normalize(vNR); float c = clamp(abs(dot(normalize(vN), normalize(uOeil - vP))), 0., 1.); vec3 cote = normalize(cross(nr, abs(nr.z) < .9 ? vec3(0., 0., 1.) : vec3(1., 0., 0.)));
  sortie = corps_etat(uMode, vR, nr, nr * c + cote * sqrt(1. - c * c), uForce, uAge, uCoeur, uTeinte, uEncre, uBruits);
}`;

const REPETE = { bruits: 1, strates: 1, clivage: 1 }; // les images qui se répètent sans raccord
const MAX_LAMPES = 6, MAX_CAPS = 44, MAX_AMAS = 4;

function moteur(toile, donnees, reglages = {}) {
  const gl = toile.getContext('webgl2', { antialias: false, alpha: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  if (!gl) throw new Error('WebGL2 indisponible');
  if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('Images flottantes indisponibles');
  gl.getExtension('OES_texture_float_linear'); const aniso = gl.getExtension('EXT_texture_filter_anisotropic');
  const commun = SATURE + traduire(donnees.hlsl.commun), formes = traduire(donnees.hlsl.formes), matieres = traduire(donnees.hlsl.matieres), solides = traduire(donnees.hlsl.solides), etats = traduire(donnees.hlsl.corps);
  const TABLE = donnees.couches;
  const programmes = {};
  function programme(nom, vs, fs) {
    if (programmes[nom]) return programmes[nom];
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { const j = gl.getShaderInfoLog(s), l = +(/:(\d+):/.exec(j) || [0, 1])[1]; throw new Error(nom + '\n' + j + '\n' + src.split('\n').slice(Math.max(0, l - 3), l + 2).join('\n')); }
      gl.attachShader(p, s);
    }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(nom + ' ' + gl.getProgramInfoLog(p));
    const u = {}; for (let i = 0, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name.replace('[0]', '')] = [gl.getUniformLocation(p, a.name), a.type, a.size]; }
    return programmes[nom] = { p, u };
  }
  let courant = null, unite = 0;
  function utilise(p) { courant = p; unite = 0; gl.useProgram(p.p); }
  function pose(nom, x) {
    const u = courant.u[nom]; if (!u) return; const [l, t] = u;
    if (t === gl.FLOAT) gl.uniform1f(l, x); else if (t === gl.FLOAT_VEC2) gl.uniform2fv(l, x); else if (t === gl.FLOAT_VEC3) gl.uniform3fv(l, x); else if (t === gl.FLOAT_VEC4) gl.uniform4fv(l, x);
    else if (t === gl.FLOAT_MAT4) gl.uniformMatrix4fv(l, false, x); else if (t === gl.INT || t === gl.BOOL) gl.uniform1i(l, x);
    else { gl.activeTexture(gl.TEXTURE0 + unite); gl.bindTexture(gl.TEXTURE_2D, x); gl.uniform1i(l, unite++); }
  }
  const poses = o => { for (const k in o) pose(k, o[k]); };

  // ---- maillages
  const vide = gl.createVertexArray();
  function maillage(attributs, index) {
    const v = gl.createVertexArray(); gl.bindVertexArray(v);
    for (const [loc, d, n, type, norme, entier] of attributs) {
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW); gl.enableVertexAttribArray(loc);
      if (entier) gl.vertexAttribIPointer(loc, n, type, 0, 0); else gl.vertexAttribPointer(loc, n, type, norme, 0, 0);
    }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW); gl.bindVertexArray(null);
    return { v, n: index.length };
  }
  const octets = s => { const b = atob(s), r = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) r[i] = b.charCodeAt(i); return r; };
  function sculpte(q) {
    const t = octets(q.t);
    return maillage([[0, new Int16Array(octets(q.p).buffer), 3, gl.SHORT, true], [1, new Int8Array(octets(q.n).buffer), 3, gl.BYTE, true], [2, octets(q.m), 2, gl.UNSIGNED_BYTE, false], [3, octets(q.o), 4, gl.UNSIGNED_BYTE, false, true], [4, octets(q.w), 4, gl.UNSIGNED_BYTE, true]], new Uint32Array(t.buffer));
  }
  function grille(nu, nv) {
    const d = [], t = []; for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) d.push(i / nu, j / nv, 0, 0);
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const a = j * (nu + 1) + i; t.push(a, a + 1, a + nu + 1, a + 1, a + nu + 2, a + nu + 1); }
    return maillage([[0, new Float32Array(d), 4, gl.FLOAT, false]], new Uint32Array(t));
  }
  function essaim(n, centre) {
    const d = [], t = []; for (let k = 0; k < n; k++) { for (const [x, y] of centre ? [[-1, -1], [1, -1], [1, 1], [-1, 1]] : [[-1, 0], [1, 0], [1, 1], [-1, 1]]) d.push(x, y, k, 0); t.push(k * 4, k * 4 + 1, k * 4 + 2, k * 4, k * 4 + 2, k * 4 + 3); }
    return maillage([[0, new Float32Array(d), 4, gl.FLOAT, false]], new Uint32Array(t));
  }
  const mesh = { bande: grille(96, 8), carre: grille(1, 1), globe: grille(48, 24), nappe: grille(64, 24), essaim: essaim(256), bouffees: essaim(48, true) };
  mesh.essaim.par = mesh.bouffees.par = 6;
  for (const k in donnees.corps) if (donnees.corps[k] && donnees.corps[k].sommets) mesh[k] = sculpte(donnees.corps[k]);
  for (const k of ['eclats', 'cristaux', 'piles', 'schistes', 'feuillets']) { const e = donnees.corps[k]; if (e) { mesh[k] = maillage([[0, new Float32Array(e.uv), 4, gl.FLOAT, false], [1, new Float32Array(e.p), 3, gl.FLOAT, false], [2, new Float32Array(e.n), 3, gl.FLOAT, false]], new Uint32Array(e.t)); mesh[k].par = e.par; } }

  // ---- images
  function texture(w, h, interne, format, type, o = {}) {
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    if (o.image) gl.texImage2D(gl.TEXTURE_2D, 0, interne, format, type, o.image); else gl.texImage2D(gl.TEXTURE_2D, 0, interne, w, h, 0, format, type, null);
    const bord = o.repete ? gl.REPEAT : gl.CLAMP_TO_EDGE; gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, bord); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, bord);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, o.brut ? gl.NEAREST : gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, o.brut ? gl.NEAREST : o.mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
    if (o.mip && o.image) gl.generateMipmap(gl.TEXTURE_2D); if (o.mip && aniso) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 8);
    return Object.assign(t, { w, h });
  }
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  const tex = {}; for (const k in donnees.images) tex[k] = texture(0, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, { image: donnees.images[k], mip: true, repete: !!REPETE[k] });
  tex.motif = tex.fissure; // les fiches de couches nomment l'image par son rôle
  const cible = (...ts) => { const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); ts.forEach((t, i) => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0)); if (ts.length > 1) gl.drawBuffers(ts.map((_, i) => gl.COLOR_ATTACHMENT0 + i)); return f; };
  const demi = (w, h, o) => texture(w, h, gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, o);

  const LO = reglages.ombre || 2048, ombreT = texture(LO, LO, gl.DEPTH_COMPONENT24, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL);
  const ombreF = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, ombreF); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, ombreT, 0); gl.drawBuffers([gl.NONE]);

  const COTE = 13, LS = reglages.sol || 3072, sol = [0, 1].map(() => texture(LS, LS, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, { mip: true }));
  { const f = cible(...sol); gl.viewport(0, 0, LS, LS); utilise(programme('sol_cuit', TRI, SOL_CUIT)); poses({ uBruits: tex.bruits, uCote: COTE }); gl.bindVertexArray(vide); gl.drawArrays(gl.TRIANGLES, 0, 3); for (const t of sol) { gl.bindTexture(gl.TEXTURE_2D, t); gl.generateMipmap(gl.TEXTURE_2D); } gl.deleteFramebuffer(f); }

  // ---- cibles à la taille de l'image
  const T = {}; const NIV = 7;
  function tailler(w, h) {
    if (T.w === w && T.h === h) return; T.w = w; T.h = h; toile.width = w; toile.height = h;
    const ech = Math.min(reglages.lissage ?? 4, gl.getParameter(gl.MAX_SAMPLES)), bloc = (fmt, att) => { const r = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, r); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, ech, fmt, w, h); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, att, gl.RENDERBUFFER, r); };
    T.msaa = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, T.msaa); bloc(gl.RGBA16F, gl.COLOR_ATTACHMENT0); bloc(gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT);
    T.hdr = demi(w, h); T.prof = texture(w, h, gl.DEPTH_COMPONENT24, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, { brut: true }); T.hdrF = cible(T.hdr); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, T.prof, 0); T.coucheF = cible(T.hdr);
    T.tord = texture(w, h, gl.RG16F, gl.RG, gl.HALF_FLOAT); T.tordF = cible(T.tord); T.avant = demi(w, h); T.avantF = cible(T.avant);
    T.bloom = []; for (let i = 0; i < NIV; i++) { const a = demi(Math.max(1, w >> (i + 1)), Math.max(1, h >> (i + 1))); T.bloom.push({ t: a, f: cible(a), w: a.w, h: a.h }); }
    T.haut = []; for (let i = 0; i < NIV - 1; i++) { const b = T.bloom[i], a = demi(b.w, b.h); T.haut.push({ t: a, f: cible(a), w: a.w, h: a.h }); }
    T.ldr = texture(w, h, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE); T.ldrF = cible(T.ldr);
  }

  const passe = (f, w, h, p, u) => { gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.viewport(0, 0, w, h); utilise(p); poses(u); gl.bindVertexArray(vide); gl.drawArrays(gl.TRIANGLES, 0, 3); };
  const DESC = ENTETE + `in vec2 uv; out vec4 s; uniform sampler2D uT; uniform vec2 uPx; uniform float uPremier; vec3 g(float x, float y) { vec3 c = texture(uT, uv + vec2(x, y) * uPx).rgb; return uPremier > .5 ? c / (1. + max(c.r, max(c.g, c.b)) * .06) : c; }
void main() { vec3 a = g(-2., -2.) + g(2., -2.) + g(-2., 2.) + g(2., 2.), b = g(0., -2.) + g(-2., 0.) + g(2., 0.) + g(0., 2.), c = g(-1., -1.) + g(1., -1.) + g(-1., 1.) + g(1., 1.); s = vec4(a * .03125 + b * .0625 + c * .125 + g(0., 0.) * .125, 1.); }`;
  const MONTE = ENTETE + `in vec2 uv; out vec4 s; uniform sampler2D uT, uD; uniform vec2 uPx; uniform float uPart; vec3 g(float x, float y) { return texture(uT, uv + vec2(x, y) * uPx).rgb; }
void main() { vec3 c = (g(-1., -1.) + g(1., -1.) + g(-1., 1.) + g(1., 1.)) * .0625 + (g(0., -1.) + g(-1., 0.) + g(1., 0.) + g(0., 1.)) * .125 + g(0., 0.) * .25; s = vec4(mix(texture(uD, uv).rgb, c, uPart), 1.); }`;
  // Flou radial en deux passes de huit lectures : 64 pas réguliers, donc aucun barreau sur les fils fins. uFlou : longueur, pas (1/8 puis 1).
  const RADIAL = ENTETE + `in vec2 uv; out vec4 s; uniform sampler2D uT; uniform vec2 uCentre, uPx, uFlou;
void main() { vec2 d = uv - uCentre; float l = uFlou.x * smoothstep(.04, .55, length(d * vec2(uPx.y / uPx.x, 1.))), n = 0.; vec3 c = vec3(0.); for (int i = 0; i < 8; i++) { float k = float(i) / 8. * uFlou.y, p = 1. - k * .5; c += texture(uT, uCentre + d * (1. - l * k)).rgb * p; n += p; } s = vec4(c / n, 1.); }`;
  const FINAL = ENTETE + `in vec2 uv; out vec4 s; uniform sampler2D uT, uB, uBruits, uSil; uniform vec2 uCentre, uPx; uniform vec3 uChoc; /* aberration, image de choc, bloom */ uniform float uExpo, uGrain, uSature; uniform vec3 uChocA, uChocB, uChocC, uVoile;
vec3 aces(vec3 v) { v = mat3(.59719, .07600, .02840, .35458, .90834, .13383, .04823, .01566, .83777) * v; vec3 a = v * (v + .0245786) - .000090537, b = v * (.983729 * v + .4329510) + .238081; return clamp(mat3(1.60475, -.10208, -.00327, -.53108, 1.10813, -.07276, -.07367, -.00605, 1.07602) * (a / b), 0., 1.); }
void main() {
  vec2 q = uv; vec2 d = q - uCentre; vec2 a = d * uChoc.x; vec3 c = uChoc.x > .0001 ? vec3(texture(uT, q - a).r, texture(uT, q).g, texture(uT, q + a).b) : texture(uT, q).rgb;
  vec3 b = texture(uB, q).rgb; c = mix(c, b, uChoc.z) + b * uChoc.z * .55; c *= uExpo;
  float vig = 1. - .42 * smoothstep(.25, 1.05, length((uv - .5) * vec2(1.25, 1.))); c *= vig;
  vec3 l = aces(c * 1.05); float y = dot(l, vec3(.2126, .7152, .0722)); l = mix(vec3(y), l, uSature); l = mix(l * l * (3. - 2. * l), l, .72);
  l = pow(l, vec3(1. / 2.2));
  if (uChoc.y > .001) { // image de choc : les combattants en deux tons, des traits qui fuient le point d'impact, rien d'autre
    vec2 e = d * vec2(uPx.y / uPx.x, 1.); float r = length(e), t = atan(e.y, e.x) / 6.2831853 * 118., i = floor(t), h = fract(sin(i * 12.99) * 43758.5), k = fract(sin(i * 78.23) * 24634.6), net = .16 / max(r * 6., .4);
    float trait = step(.60, h) * smoothstep(net, -net, abs(fract(t) - .5) - mix(.10, .40, k) * smoothstep(mix(.16, .42, k), 1.05, r));
    vec4 z = texture(uSil, uv); vec3 fond = mix(uChocA * .8, uChocC * .62, trait);
    l = mix(l, mix(fond, mix(uChocC * .50, uChocB, max(z.r, z.b)), z.g), uChoc.y); }
  l += uVoile; l += (texture(uBruits, gl_FragCoord.xy / 512. + uGrain * vec2(.754, .569)).a - .5) * .022; s = vec4(l, dot(l, vec3(.299, .587, .114)));
}`;
  const LISSE = ENTETE + `in vec2 uv; out vec4 s; uniform sampler2D uT; uniform vec2 uPx;
void main() { vec4 m = texture(uT, uv); float a = texture(uT, uv + vec2(-1., -1.) * uPx).a, b = texture(uT, uv + vec2(1., -1.) * uPx).a, c = texture(uT, uv + vec2(-1., 1.) * uPx).a, d = texture(uT, uv + vec2(1., 1.) * uPx).a, lo = min(m.a, min(min(a, b), min(c, d))), hi = max(m.a, max(max(a, b), max(c, d)));
  if (hi - lo < max(.05, hi * .125)) { s = vec4(m.rgb, 1.); return; } vec2 v = vec2(-((a + b) - (c + d)), (a + c) - (b + d)); v = clamp(v / (min(abs(v.x), abs(v.y)) + max((a + b + c + d) * .03125, .0078)), -8., 8.) * uPx;
  vec3 x = .5 * (texture(uT, uv - v / 6.).rgb + texture(uT, uv + v / 6.).rgb), y = x * .5 + .25 * (texture(uT, uv - v * .5).rgb + texture(uT, uv + v * .5).rgb); float l = dot(y, vec3(.299, .587, .114)); s = vec4(l < lo || l > hi ? x : y, 1.); }`;

  const IDENT = new Float32Array(78 * 4); for (let i = 0; i < 26; i++) { IDENT[i * 12] = 1; IDENT[i * 12 + 5] = 1; IDENT[i * 12 + 10] = 1; }

  function commune(e, cam, vp) { // réglages de lumière partagés par toutes les passes
    const L = e.lampes.slice(0, MAX_LAMPES), lp = new Float32Array(24), lc = new Float32Array(24); L.forEach((l, i) => { lp.set([...l.p, l.r], i * 4); lc.set([...l.c, 0], i * 4); });
    const ca = new Float32Array(MAX_CAPS * 4), cb = new Float32Array(MAX_CAPS * 4), caps = e.capsules.slice(0, MAX_CAPS), am = new Float32Array(MAX_AMAS * 4), amas = (e.amas || (caps[0] ? [caps[0][0]] : [])).slice(0, MAX_AMAS); amas.forEach((p, i) => am.set(p, i * 4)); caps.forEach((c, i) => { ca.set([...c[0], c[2]], i * 4); cb.set([...c[1], 0], i * 4); });
    return { uVP: vp, uOeil: cam.oeil, uLampeP: lp, uLampeC: lc, uLampes: L.length, uCapA: ca, uCapB: cb, uCaps: caps.length, uAmas: am, uNAmas: amas.length, uOmbre: ombreT, uBruits: tex.bruits, uNoir: e.jour ?? 1, ...e.lumiere };
  }
  function corps(e, prog, u, ombre, choc) {
    utilise(prog); poses(u);
    for (const c of e.corps) {
      if (ombre && c.sansOmbre || choc && c.decor) continue; if (choc) pose('uArme', c.fixe && c.mesh !== 'etoffe' ? 1 : 0); poses({ uOs: c.os || IDENT, uFixe: !!c.fixe, uCouleur: c.couleurs, uCoeur: c.coeur || [0, 0, 0, 0], uEclair: c.eclair || 0, uEclairC: c.eclairC || [1, 1, 1] });
      const m = mesh[c.mesh]; gl.bindVertexArray(m.v); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0);
    }
  }
  // étoffe : deux pans dont les points changent à chaque image
  const NB = 13, eP = new Float32Array(NB * 12), eN = new Float32Array(NB * 12), eM = new Float32Array(NB * 8).map((_, i) => i % 2 ? 235 : 7), eT = []; for (let j = 0; j < 2; j++) for (let i = 0; i < NB - 1; i++) { const a = j * NB * 2 + i * 2; eT.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  mesh.etoffe = (() => { const v = gl.createVertexArray(); gl.bindVertexArray(v); const b = [eP, eN, eM].map((d, l) => { const x = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, x); gl.bufferData(gl.ARRAY_BUFFER, d, gl.DYNAMIC_DRAW); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, l === 2 ? 2 : 3, gl.FLOAT, false, 0, 0); return x; }); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(eT), gl.STATIC_DRAW); gl.bindVertexArray(null); return { v, n: eT.length, b }; })();
  function etoffe(pts) {
    for (let j = 0; j < 2; j++) { let av = [0, 1, 0]; for (let i = 0; i < NB; i++) {
      const g = k => { const o = (j * NB + serre(k, 0, NB - 1)) * 3; return [pts[o], pts[o + 1], pts[o + 2]]; }, q = g(i), t = V.unit(V.moins(g(i + 1), g(i - 1))); let c = V.moins(av, V.fois(t, V.dot(av, t))); c = V.unit(V.long(c) > .05 ? c : [0, 1, 0]); av = c;
      const n = V.croix(c, t), l = (.052 - .022 * i / NB) * (1 + .15 * Math.sin(i * 1.3 + j)), k = (j * NB + i) * 6; for (const [z, s] of [[0, -1], [3, 1]]) { const p = V.plus(q, V.fois(c, s * l)); for (let d = 0; d < 3; d++) { eP[k + z + d] = p[d] / 4; eN[k + z + d] = n[d] + c[d] * s * .35; } } } }
    [eP, eN].forEach((d, l) => { gl.bindBuffer(gl.ARRAY_BUFFER, mesh.etoffe.b[l]); gl.bufferSubData(gl.ARRAY_BUFFER, 0, d); });
  }
  gl.vertexAttribI4ui(3, 0, 0, 0, 0); // l'étoffe n'a pas d'os : valeurs fixes, du bon type
  const conj = q => [-q[0], -q[1], -q[2], q[3]];
  const ZERO = new Float32Array(4);
  function rangs(c, cam) { const i = conj(c.q); return { uP: c.p, uQ: c.q, uOeilL: tourne(i, V.moins(cam.oeil, c.p)), uDroiteL: tourne(i, cam.d), uHautL: tourne(i, cam.h), uBasL: tourne(i, [0, 0, -1]), uA: c.A || ZERO, uB: c.B || ZERO, uC: c.C || ZERO, uD: c.D || ZERO, uGraine: c.graine || 0, uAge: c.age || 0, uPixel: cam.pixel }; }
  const appel = texte => traduire(texte.replace(/VFX_PASSE\((\w+)\)/g, 'u_$1'));
  const sommets = forme => { const f = TABLE.formes[forme]; return ENTETE + commun + formes + COUCHE_VS + `void main() { ${NOMS_VS} vec4 r = ${f.reste ? appel(f.appel) : `vec4(${appel(f.appel)}, 1.)`}; vUV = uv; vGrain = grain; vReste = r.w; vFin = fin; vR = (p${f.echelle ? ' * ' + appel(f.echelle) : f.solide && f.reste ? ' * max(r.w, .02)' : ''})${f.tourne ? '.' + f.tourne : ''}; vP = uP + quat_t(uQ, r.xyz); gl_Position = uVP * vec4(vP, 1.); }`; };
  function progCouche(forme, matiere) {
    const nom = forme + '/' + matiere; if (programmes[nom]) return programmes[nom];
    const m = TABLE.matieres[matiere], libre = m.appel === 'fumee', fond = libre ? FUMEE_FS(m) : m.images.map(i => `uniform sampler2D u_${i};\n`).join('');
    return programme(nom, sommets(forme), ENTETE + commun + COUCHE_FS + matieres + fond + `void main() { float o = fondu(); if (o <= 0.) discard; ${NOMS_FS} vec4 c = ${libre ? 'fumee()' : appel(m.appel)}; sortie = ${m.tord ? 'c * uGain * o' : 'vec4(c.rgb * uGain, c.a) * uOpacite * o * vFin'}; }`);
  }
  const progSolide = (forme, matiere) => programmes[forme + '/' + matiere] || programme(forme + '/' + matiere, sommets(forme), ENTETE + commun + solides + (TABLE.matieres[matiere].creux ? CREUX_FS : TABLE.matieres[matiere].releve ? RELEVE_FS : m => SOLIDE_FS(m.appel))(TABLE.matieres[matiere]));
  const progOmbre = forme => programmes[forme + '/ombre'] || programme(forme + '/ombre', sommets(forme), OMBRE_FS);
  // Compile d'avance tout ce qu'une scène peut demander, et dit ce qui est refusé au lieu de s'arrêter à la première erreur.
  function verifier(paires) { const e = []; for (const [f, m] of paires) try { TABLE.formes[f].solide ? progSolide(f, m) : progCouche(f, m); } catch (x) { e.push(x.message); } return e; }

  function dessine(e, w, h) {
    tailler(w, h); const cam = e.camera, n = .08, f = 60, vue = Object.assign(regard(cam.oeil, cam.cible, cam.roulis || 0), { pixel: 2 * Math.tan(cam.fov / 2) / h }), vp = M.mul(M.persp(cam.fov, w / h, n, f), vue.m);
    if (e.etoffe) etoffe(e.etoffe);
    const S = e.lumiere.uSoleil, sc = regard(V.plus(e.centre || [0, 0, 1], V.fois(S, 14)), e.centre || [0, 0, 1]), om = M.mul(M.ortho(5.2, 5.2, 1, 30), sc.m);
    gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.depthFunc(gl.LEQUAL); gl.disable(gl.CULL_FACE);
    // 1. ombres du soleil
    gl.bindFramebuffer(gl.FRAMEBUFFER, ombreF); gl.viewport(0, 0, LO, LO); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 2);
    corps(e, programme('ombre', CORPS_VS, OMBRE_FS), { uVP: om }, true);
    const solidesE = e.couches.filter(c => TABLE.formes[c.forme].solide);
    const tire = (c, p, u) => { utilise(p); poses(u); if (TABLE.matieres[c.matiere].creux) poses({ uSol0: sol[0], uSol1: sol[1], uCote: COTE }); poses({ ...rangs(c, vue), uCoeur: c.coeur, uTeinte: c.teinte, uEncre: c.encre, uGain: c.gain ?? 0 }); if (TABLE.matieres[c.matiere].creux || TABLE.matieres[c.matiere].releve) for (const i of TABLE.matieres[c.matiere].images) pose('u_' + i, tex[i]); const m = mesh[TABLE.formes[c.forme].maillage]; gl.bindVertexArray(m.v); gl.drawElements(gl.TRIANGLES, m.par ? Math.min((c.nombre || 24) * m.par, m.n) : m.n, gl.UNSIGNED_INT, 0); };
    for (const c of solidesE) if (!TABLE.formes[c.forme].sans_ombre) tire(c, progOmbre(c.forme), { uVP: om }); gl.disable(gl.POLYGON_OFFSET_FILL);
    // 2. corps, sol, ciel
    const u = { ...commune(e, vue, vp), uOmbreM: om };
    gl.bindFramebuffer(gl.FRAMEBUFFER, T.msaa); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    corps(e, programme('corps', CORPS_VS, CORPS_FS), u, false); for (const c of solidesE) tire(c, progSolide(c.forme, c.matiere), u);
    utilise(programme('sol', SOL_VS, SOL_FS)); poses({ ...u, uSol0: sol[0], uSol1: sol[1], uCote: COTE }); gl.bindVertexArray(vide); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    // le ciel, là où rien n'est dessiné
    gl.depthMask(false); utilise(programme('fond', TRI.replace('0., 1.)', '1., 1.)'), FOND_FS)); poses({ ...u, uInv: inverse(vp) }); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, T.msaa); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, T.hdrF); gl.blitFramebuffer(0, 0, w, h, 0, 0, w, h, gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST);
    // 3. couches d'effets, puis ce qui tord l'image
    gl.disable(gl.DEPTH_TEST);
    const couches = e.couches.filter(c => !TABLE.formes[c.forme].solide), tord = c => TABLE.matieres[c.matiere].tord; // déjà dans l'ordre de dessin
    const trace = c => {
      const p = progCouche(c.forme, c.matiere); utilise(p); if (TABLE.matieres[c.matiere].appel === 'fumee') poses(u); else pose('uVP', vp);
      const vl = V.unit(tourne(conj(c.q), V.moins(vue.oeil, c.p)));
      poses({ ...rangs(c, vue), uCoeur: c.coeur, uTeinte: c.teinte, uEncre: c.encre, uGain: c.gain ?? 1, uOpacite: c.opacite ?? 1, uDoux: c.doux ?? .12, uPlans: [n, f], uProf: T.prof, uVue: vl, uDroite: vue.d, uHaut: vue.h, uFace: vue.f });
      for (const i of TABLE.matieres[c.matiere].images) pose('u_' + i, tex[i]);
      const m = mesh[TABLE.formes[c.forme].maillage]; gl.bindVertexArray(m.v); gl.drawElements(gl.TRIANGLES, m.par ? Math.min((c.nombre || 24) * m.par, m.n) : m.n, gl.UNSIGNED_INT, 0);
    };
    const tordues = couches.filter(tord);
    if (tordues.length) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, T.tordF); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); for (const c of tordues) trace(c); gl.disable(gl.BLEND);
      passe(T.avantF, w, h, programme('tordre', TRI, ENTETE + 'in vec2 uv; out vec4 s; uniform sampler2D uT, uD; uniform vec2 uPx; vec2 miroir(vec2 p) { return 1. - abs(1. - abs(p)); } void main() { vec2 d = texture(uD, uv).rg * vec2(1., uPx.x / uPx.y); s = vec4(texture(uT, miroir(uv + d * .98)).r, texture(uT, miroir(uv + d)).g, texture(uT, miroir(uv + d * 1.02)).b, 1.); }'), { uT: T.hdr, uD: T.tord, uPx: [1 / w, 1 / h] });
      passe(T.coucheF, w, h, programme('copie', TRI, ENTETE + 'in vec2 uv; out vec4 s; uniform sampler2D uT; void main() { s = texture(uT, uv); }'), { uT: T.avant });
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, T.coucheF); gl.viewport(0, 0, w, h); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    if (e.etats && e.etats.length) {
      const p = programme('etat', CORPS_VS, ENTETE + commun + etats + ETAT_FS);
      for (const g of e.etats) { utilise(p); poses({ uVP: vp, uOeil: vue.oeil, uOs: g.os, uFixe: !!g.fixe, uMode: g.mode, uForce: g.force, uAge: g.age || 0, uCoeur: g.coeur, uTeinte: g.teinte, uEncre: g.encre, uProf: T.prof, uBruits: tex.bruits, uPlans: [n, f] }); const m = mesh[g.mesh]; gl.bindVertexArray(m.v); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0); }
    }
    for (const c of couches) if (!tord(c)) trace(c);
    gl.disable(gl.BLEND);
    // 4. flou radial, puis halo
    const x = e.post, pc = projette(vp, x.centre || cam.cible);
    if (x.radial > .001) for (const [vers, de, pas] of [[T.avantF, T.hdr, 1 / 8], [T.coucheF, T.avant, 1]]) passe(vers, w, h, programme('radial', TRI, RADIAL), { uT: de, uCentre: pc, uPx: [1 / w, 1 / h], uFlou: [x.radial, pas] });
    const d = programme('descend', TRI, DESC), m = programme('monte', TRI, MONTE); let src = T.hdr;
    T.bloom.forEach((b, i) => { passe(b.f, b.w, b.h, d, { uT: src, uPx: [1 / src.w, 1 / src.h], uPremier: i ? 0 : 1 }); src = b.t; });
    for (let i = NIV - 2; i >= 0; i--) { const a = T.haut[i]; passe(a.f, a.w, a.h, m, { uT: src, uD: T.bloom[i].t, uPx: [1 / src.w, 1 / src.h], uPart: .62 }); src = a.t; }
    // 5. image finale
    if (x.choc > .001) { // les combattants seuls, sans effet ni flou
      gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.bindFramebuffer(gl.FRAMEBUFFER, T.msaa); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      corps(e, programme('choc', CORPS_VS, CHOC_FS), { uVP: vp, uOeil: vue.oeil, uFoyer: x.centre || cam.cible }, false, true);
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, T.msaa); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, T.avantF); gl.blitFramebuffer(0, 0, w, h, 0, 0, w, h, gl.COLOR_BUFFER_BIT, gl.NEAREST); gl.disable(gl.DEPTH_TEST);
    }
    passe(T.ldrF, w, h, programme('final', TRI, FINAL), { uT: T.hdr, uB: src, uBruits: tex.bruits, uSil: T.avant, uCentre: pc, uPx: [1 / w, 1 / h], uChoc: [x.aberration || 0, x.choc || 0, x.halo ?? .10], uExpo: x.expo ?? 1, uGrain: e.temps * 60 % 1024, uSature: x.sature ?? 1.12, uChocA: x.chocA || [0, 0, 0], uChocB: x.chocB || [1, 1, 1], uChocC: x.chocC || [.5, .5, .5], uVoile: x.voile || [0, 0, 0] });
    passe(null, w, h, programme('lisse', TRI, LISSE), { uT: T.ldr, uPx: [1 / w, 1 / h] });
  }
  return { gl, dessine, mesh, V, verifier };
}
function projette(m, p) { const c = [0, 1, 3].map(l => m[l] * p[0] + m[4 + l] * p[1] + m[8 + l] * p[2] + m[12 + l]); return [c[0] / c[2] * .5 + .5, c[1] / c[2] * .5 + .5]; }
function inverse(m) {
  const a = Array.from(m), r = Array.from({ length: 16 }, (_, i) => +(i % 5 === 0));
  for (let c = 0; c < 4; c++) {
    let p = c; for (let l = c + 1; l < 4; l++) if (Math.abs(a[c * 4 + l]) > Math.abs(a[c * 4 + p])) p = l;
    for (let k = 0; k < 4; k++) { [a[k * 4 + c], a[k * 4 + p]] = [a[k * 4 + p], a[k * 4 + c]]; [r[k * 4 + c], r[k * 4 + p]] = [r[k * 4 + p], r[k * 4 + c]]; }
    const d = a[c * 4 + c]; for (let k = 0; k < 4; k++) { a[k * 4 + c] /= d; r[k * 4 + c] /= d; }
    for (let l = 0; l < 4; l++) if (l !== c) { const f = a[c * 4 + l]; for (let k = 0; k < 4; k++) { a[k * 4 + l] -= f * a[k * 4 + c]; r[k * 4 + l] -= f * r[k * 4 + c]; } }
  }
  return new Float32Array(r);
}
