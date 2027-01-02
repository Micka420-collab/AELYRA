// Programmes de dessin (GLSL ES 3.00). Les genres sont ceux de formes.js.
export const TETE = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DShadow;
`;
export const SOMMET = `${TETE}
layout(location=0) in vec3 aP; layout(location=1) in vec3 aN; layout(location=2) in vec3 aT; layout(location=3) in vec4 aC; layout(location=4) in vec4 aM;
uniform mat4 uVP; uniform vec4 uPose; uniform vec2 uHauteur;              // x, z, cos, sin ; levée, puis −1 dans le reflet
out vec3 vP, vN, vT; flat out vec4 vC, vM;
void main() {
  vec3 p = vec3(uPose.x + aP.x * uPose.z - aP.z * uPose.w, aP.y + uHauteur.x, uPose.y + aP.x * uPose.w + aP.z * uPose.z);
  vP = p; vN = vec3(aN.x * uPose.z - aN.z * uPose.w, aN.y, aN.x * uPose.w + aN.z * uPose.z); vT = aT; vC = aC; vM = aM;
  gl_Position = uVP * vec4(p.x, p.y * uHauteur.y, p.z, 1.);
}`;
export const VIDE = `${TETE}
in vec3 vT; flat in vec4 vC, vM; out vec4 s; void main() { if ((vM.x > 9.5 && vM.x < 10.5) || vC.a < .5) discard; s = vec4(1.); }`;
// Normale et profondeur, pour l'ombre des creux.
export const FOND = `${TETE}
in vec3 vP, vN; flat in vec4 vM; uniform vec3 uOeil, uDevant; out vec4 s;
void main() { if (vM.x > 9.5 && vM.x < 10.5) discard; vec3 n = normalize(vN); if (dot(n, uOeil - vP) < 0.) n = -n; s = vec4(n, dot(vP - uOeil, uDevant)); }`;

export const MATIERE = `${TETE}
in vec3 vP, vN, vT; flat in vec4 vC, vM; out vec4 sortie; uniform float uVoile;                          // part ôtée d'une pièce accrochée au mur qu'on a retiré
uniform sampler2D uGrain, uAtlas, uNuit, uAO, uReflet; uniform sampler2DShadow uOmbre, uOmbreLune;
uniform mat4 uVLampe, uVLune; uniform vec3 uOeil, uLampe, uVersLune; uniform vec4 uFenetre;   // centre x, y, plan z, rayon
uniform vec4 uLp[14]; uniform vec4 uLc[14]; uniform int uNb, uMur, uSol, uRapide; uniform vec2 uEcran, uSalle; uniform float uHeure, uForceLampe;
uniform vec3 uFondNuit; uniform vec4 uTeinte, uGrille, uPorte;                                   // teinte d'un meuble ; meuble tenu x, z, pas, présence ; porte largeur, dégagement, présence, gêne
const float TAU = 6.2831853;
float hash(float n) { return fract(sin(n * 127.1) * 43758.5453); }
vec4 gr(vec2 p) { return texture(uGrain, p); }
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
vec3 iris(float t) { return .5 + .5 * cos(TAU * (vec3(.0, .33, .67) + t)); }
vec3 relief(vec3 N, float h) {                                           // h en mètres
  if (uRapide > 0) return N;
  vec3 a = dFdx(vP), b = dFdy(vP), r1 = cross(b, N), r2 = cross(N, a); float det = dot(a, r1); if (abs(det) < 1e-12) return N;
  vec3 g = sign(det) * (clamp(dFdx(h), -.02, .02) * r1 + clamp(dFdy(h), -.02, .02) * r2); return normalize(abs(det) * N - g);
}
vec3 bois(vec3 t, vec3 c, out float h) {
  vec2 q = t.xy + t.z * vec2(.31, .83); float f = gr(vec2(q.x * .33, q.y * 2.3)).r, fin = gr(vec2(q.x * .9, q.y * 9.)).g, v = sin((q.y * 34. + f * 10.) * 1.) * .5 + .5;
  h = (v * .5 + fin) * .0004; return c * (.55 + .62 * f) * mix(.8, 1.1, v) * (.82 + .34 * fin);
}
vec3 plancher(vec2 p, out float h, out float r) {
  float large = .168, i = floor(p.x / large), fx = fract(p.x / large), dec = hash(i) * 2.3, j = floor((p.y + dec) / 2.3), fy = fract((p.y + dec) / 2.3), g = hash(i * 17.3 + j * 5.1), e = fwidth(p.x) / large + .012, e2 = fwidth(p.y) / 2.3 + .0012, hb;
  vec3 c = bois(vec3(p.y + g * 9., p.x + g * 5., 0.), mix(vec3(.115, .054, .029), vec3(.215, .108, .056), g), hb);
  float joint = smoothstep(0., e, fx) * smoothstep(0., e, 1. - fx) * smoothstep(0., e2, fy) * smoothstep(0., e2, 1. - fy); h = hb + joint * .0016; r = .3 + .3 * gr(p * .23).r + .12 * gr(p * 1.7).b; return c * mix(.22, 1., joint);
}
vec3 ardoise(vec2 p, out float h, out float r) {
  vec2 q = p / vec2(.62, .42); float j = floor(q.y); q.x += .5 * mod(j, 2.); vec2 f = fract(q), e = fwidth(q) + vec2(.012, .018); float g = hash(floor(q.x) * 3.7 + j * 9.1), n = gr(p * .6 + g).r, b = gr(p * 1.3 + g * 3.).b;
  float joint = smoothstep(0., e.x, f.x) * smoothstep(0., e.x, 1. - f.x) * smoothstep(0., e.y, f.y) * smoothstep(0., e.y, 1. - f.y); h = joint * .003 + n * .0022 + b * .0009; r = .42 + .3 * n;
  return mix(vec3(.030, .032, .036), mix(vec3(.052, .072, .092), vec3(.105, .124, .140), g) * (.6 + .75 * n) + vec3(.02, .008, 0.) * b * g, joint);
}
vec3 mosaique(vec2 p, out float h, out float r) {                        // écailles de vagues, en petites pierres
  float t = .034; vec2 c = (floor(p / t) + .5) * t, f = fract(p / t); float vu = 1. - smoothstep(.25, .6, fwidth(p.x) / t); vec2 q = mix(p, c, vu); float R = .42, k = 1e9, a = 0.;
  for (int j = 3; j >= -1; j--) { float ry = floor(q.y / (R * .5)) + float(j), cx = (floor(q.x / R - mod(ry, 2.) * .5 + .5) + mod(ry, 2.) * .5) * R * 1.; vec2 o = q - vec2(cx, ry * R * .5); float l = length(o); if (l < R * .5 * 1.12 && o.y > -.001 - R) { k = l / (R * .56); a = hash(ry * 3.1 + cx * 7.); break; } }
  float bord = min(uSalle.x * .5 - abs(q.x), uSalle.y * .5 - abs(q.y)), g = hash(c.x * 31.7 + c.y * 57.3); vec3 col = k > .9 ? vec3(.62, .54, .38) : k > .68 ? vec3(.055, .26, .27) : k > .5 ? vec3(.40, .55, .50) : k > .3 ? vec3(.035, .16, .24) : vec3(.52, .36, .12);
  if (bord < .34) col = bord > .29 ? vec3(.52, .36, .12) : bord > .1 ? (sin(q.x * 14. + q.y * 14.) > 0. ? vec3(.05, .22, .24) : vec3(.55, .52, .42)) : vec3(.035, .12, .19);
  float joint = smoothstep(0., .12, f.x) * smoothstep(0., .12, 1. - f.x) * smoothstep(0., .12, f.y) * smoothstep(0., .12, 1. - f.y); joint = mix(.86, joint, vu); h = joint * .0012 + g * .0005 * vu; r = .16 + .2 * g; return mix(vec3(.10, .09, .075), col * (.72 + .5 * g), joint);
}
vec3 enduit(vec3 N, vec3 V, out float h, out float r) {
  float n = gr(vP.xy * .21 + vP.zy * .21).r, b = gr((vP.xy + vP.zy) * 1.4).b, y = clamp((vP.y - .75) / 1.75, 0., 1.); h = n * .003 + b * .0008; r = .88; float u = vP.x * abs(N.z) + vP.z * abs(N.x);
  if (uMur == 1) { vec3 c = mix(vec3(.80, .30, .17), vec3(.86, .56, .36), smoothstep(0., .9, y + (n - .5) * .25)); return c * (.82 + .3 * n); }
  if (uMur == 2) { vec3 c = mix(vec3(.21, .11, .25), vec3(.055, .065, .19), smoothstep(.0, .95, y + (n - .5) * .22)); vec2 q = vec2(u, vP.y) * 5.; vec2 i = floor(q); float e = hash(i.x * 12.7 + i.y * 78.2); vec2 o = fract(q) - vec2(.25 + .5 * hash(e * 91.), .25 + .5 * hash(e * 37.)); float s = smoothstep(.055, .02, length(o)) * step(.72, e) * smoothstep(.35, .7, y); return mix(c * (.82 + .3 * n), vec3(.85, .62, .26), s * .85); }
  if (uMur == 3) { vec2 q = vec2(u, vP.y) / .2; float j = floor(q.y); q.x += .5 * mod(j, 2.); vec2 o = vec2(fract(q.x) - .5, fract(q.y)); float l = length(o * vec2(1., .8)), e = hash(floor(q.x) * 3.1 + j * 7.7); r = .22 + .1 * n; h += smoothstep(.5, .4, l) * .0012; vec3 c = mix(vec3(.62, .66, .63), iris(dot(N, V) * 1.1 + n * .7 + e * .2) * .6 + .32, .2) * .86; return c * mix(.72, 1.02, smoothstep(.56, .46, l)) * (.88 + .2 * n); }
  return vec3(.355, .315, .262) * (.70 + .46 * n) * (.94 + .1 * b);
}
float bruit(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }
float ombre(sampler2DShadow m, vec4 c, float rayon, float biais) {
  vec3 q = c.xyz / c.w * .5 + .5; if (c.w <= 0. || any(lessThan(q, vec3(0.))) || any(greaterThan(q, vec3(1.)))) return 1.;
  float a = bruit(gl_FragCoord.xy) * TAU, s = 0.; const int n = 10;
  for (int i = 0; i < n; i++) { float k = sqrt((float(i) + .5) / float(n)) * rayon, t = a + float(i) * 2.399963; s += texture(m, vec3(q.xy + vec2(cos(t), sin(t)) * k, q.z - biais)); } return s / float(n);
}
vec3 eclat(vec3 N, vec3 V, vec3 L, vec3 lum, vec3 base, float a2, vec3 F0, float enrobe) {
  float nl = dot(N, L), d = max(0., (nl + enrobe) / (1. + enrobe)); if (d <= 0.) return vec3(0.); vec3 r = base * d;
  if (uRapide == 0) { vec3 H = normalize(L + V); float nh = max(0., dot(N, H)), k = nh * nh * (a2 - 1.) + 1.; r += (F0 + (1. - F0) * pow(1. - max(0., dot(H, V)), 5.)) * min(6., a2 / (k * k) * .25) * max(0., nl); } return r * lum;
}
vec3 autour(vec3 R, float r) {                                           // ce que reflète un métal : lanternes en haut, nuit bleue, bois en bas
  float y = R.y; vec3 c = mix(vec3(.10, .045, .02), vec3(.055, .05, .075), smoothstep(-.5, .3, y)); c += vec3(1.5, .78, .32) * pow(max(0., dot(R, normalize(vec3(.25, .85, -.3)))), mix(26., 3., r)) + vec3(1., .5, .2) * .5 * pow(max(0., dot(R, normalize(vec3(-.8, .35, -.2)))), mix(18., 3., r)) + vec3(.22, .34, .8) * .7 * pow(max(0., dot(R, uVersLune)), mix(14., 3., r)); return c;
}
void main() {
  if (uVoile > 0. && bruit(floor(gl_FragCoord.xy)) < uVoile) discard;
  int g = int(vM.x + .5); vec3 V = normalize(uOeil - vP), N = normalize(vN), base = lin(vC.rgb), propre = vec3(0.); float rug = vM.y / 255., met = vM.z / 255., ecl = vM.w / 16., h = 0., enrobe = 0.; if (uRapide > 0) V.y = -V.y; if (dot(N, V) < 0. && g != 21) N = -N; float NV = max(0., dot(N, V));
  if (g == 22) {                                                          // la ville : une toile loin derrière le mur
    vec3 D = normalize(vP - uOeil), n = normalize(vN), t = normalize(cross(vec3(0., 1., 0.), n)); if (dot(n, D) > 0.) { n = -n; } vec3 T = normalize(cross(vec3(0., 1., 0.), n)); float s = -dot(D, n); float dx = dot(D, T) / max(.8, s), dy = D.y / max(.8, s), u0 = n.z < -.5 ? .262 : n.x < -.5 ? .66 : .46;
    vec2 uv = vec2(u0 + (vT.x + 2.6 * dx) / 8.4, .40 - (vT.y + 2.6 * (dy + .5)) / 4.3); vec3 c = lin(texture(uNuit, uv).rgb); sortie = vec4(c * 1.15 * (1. - .25 * float(uRapide)), 1.); return;
  }
  if (g == 10) {                                                          // flamme
    float n = gr(vec2(vT.x * .32 + vT.z, vT.y * .28 - uHeure * .55 + vT.z)).r, f = 1. - abs(vT.x * 2. - 1.) - vT.y * .82 + (n - .5) * 1.1 * (.3 + vT.y); if (f < .12) discard; sortie = vec4(mix(vec3(1., .16, .02), vec3(1., .72, .22), smoothstep(.1, .75, f)) * ecl * .55, 1.); return;
  }
  if (g == 1) { base = bois(vT, base, h); rug += .1 * gr(vT.xy).r; }
  else if (g == 2) { float n = gr(vP.xz * 7. + vP.y * 5.).g, m = gr(vP.xz * .9 + vP.y).r; base *= .72 + .34 * n + .2 * m; enrobe = .35; propre += base * pow(1. - NV, 3.) * .12; h = n * .0006; }
  else if (g == 3) { float n = gr(vP.xz * .9 + vP.y * .73).r, b = gr(vP.xy * 2.1 + vP.z).b, c = gr(vP.zy * 3.3 + vP.x).g; base *= .5 + .62 * n + .22 * c; h = n * .004 + b * .0016; }
  else if (g == 4) { rug += .16 * gr(vP.xy * 2. + vP.z * 2.).r; base *= .82 + .3 * gr(vP.xz * 1.3 + vP.y).r; }
  else if (g == 5) { float n = gr(vP.xy * 1.7 + vP.z * 1.1).r; base = mix(base, iris(NV * 1.15 + n * 1.2) * .7 + .28, .34); propre += base * pow(1. - NV, 3.) * .16; }
  else if (g == 6) { float n = gr(vP.xy * 3. + vP.z).r; propre += base * (.05 + .3 * pow(1. - NV, 2.) + ecl * .35) * (.6 + .8 * n); enrobe = .5; }
  else if (g == 7) { float n = gr(vT.xy * 3.).r; propre += mix(base * base * .5, base + vec3(.10, .07, .02), NV * NV) * ecl * (.22 + .72 * NV * NV) * (.75 + .5 * n); base *= .4; }
  else if (g == 8) { base = lin(texture(uAtlas, vT.xy).rgb); float n = gr(vT.xy * 60.).g; base *= .82 + .3 * n; enrobe = rug > .8 ? .3 : 0.; h = rug > .8 ? n * .0005 : 0.; }
  else if (g == 9) { base = lin(texture(uAtlas, vec2(vT.x, vT.y)).rgb); propre += base * ecl * (.28 + .5 * NV); }
  else if (g == 11) { enrobe = .6; float c = gr(vP.xy * 4. + vP.z * 3.).r; base *= .7 + .6 * c; propre += base * .16; }
  else if (g == 20) base = enduit(N, V, h, rug);
  else if (g == 21) base = uSol == 1 ? ardoise(vP.xz, h, rug) : uSol == 2 ? mosaique(vP.xz, h, rug) : plancher(vP.xz, h, rug);
  else if (g == 23) { float n = gr(vT.xy * .8).r, o = gr(vT.xy * .31 + .37).r; propre += base * ecl * (.13 + .16 * smoothstep(-.4, 1.3, vT.y)) * (.7 + .5 * n) * mix(.45, 1., smoothstep(.4, .62, o)); base *= .55; }
  if (h != 0.) { N = relief(N, h); NV = max(.02, dot(N, V)); }
  base = clamp(base, 0., .92); vec3 F0 = mix(vec3(.04), base, met), dif = base * (1. - met); float a2 = max(.002, rug * rug * rug * rug); vec2 ecran = gl_FragCoord.xy / uEcran; float ao = uRapide > 0 ? .85 : texture(uAO, ecran).r;
  vec3 c = vec3(0.), L = uLampe - vP; float d2 = dot(L, L), d = sqrt(d2); L /= d;
  float so = uRapide > 0 ? 1. : ombre(uOmbre, uVLampe * vec4(vP + N * .012, 1.), .0085, .0006); c += eclat(N, V, L, vec3(1., .60, .30) * uForceLampe / (d2 + .7) * so, dif, a2, F0, enrobe);
  for (int i = 0; i < uNb; i++) { vec3 l = uLp[i].xyz - vP; float q = dot(l, l), p = uLp[i].w * uLp[i].w; if (q > p) continue; float w = 1. - q * q / (p * p); c += eclat(N, V, l / sqrt(q), uLc[i].rgb * w * w / (q + .28), dif, a2, F0, max(enrobe, .12)); }
  if (uFenetre.w > 0. && uVersLune.z > 0.) {                             // la lune entre par la fenêtre ronde et dessine ses croisillons
    float t = (uFenetre.z - vP.z) / uVersLune.z; vec2 p = (vP.xy + uVersLune.xy * t - uFenetre.xy) / uFenetre.w; float e = .02 + t * .012, m = 1. - smoothstep(1. - e, 1. + e, length(p));
    if (m > 0. && t > 0.) { vec2 a = abs(p); m *= smoothstep(.0, .03 + e, abs(a.x - .56)) * smoothstep(.0, .02 + e, abs(a.x - .78)); m *= mix(1., smoothstep(0., .03 + e, abs(fract(p.y * 2.083) - .5)), step(.56, a.x)); if (uRapide == 0) m *= ombre(uOmbreLune, uVLune * vec4(vP + N * .012, 1.), .0022, .0012); c += eclat(N, V, uVersLune, vec3(.26, .46, 1.) * 1.25 * m, dif, a2, F0, enrobe); }
  }
  vec3 amb = mix(vec3(.078, .046, .032), vec3(.052, .054, .074), N.y * .5 + .5) + vec3(.022, .040, .088) * max(0., dot(N, vec3(0., .2, 1.)));
  c += dif * amb * ao * 1.25; c *= mix(.62, 1., ao); c += F0 * autour(reflect(-V, N), rug) * mix(.35, 1., met) * ao * (met > .5 ? 1. : pow(1. - NV, 4.) * 2.4 + .12) * (1. - .6 * rug); c += propre;
  if (g == 20 || g == 1) c = mix(uFondNuit, c, smoothstep(4.2, 2.9, vP.y));
  if (g == 21) {
    if (uRapide == 0) { float F = .035 + .55 * pow(1. - NV, 3.); vec3 r = textureLod(uReflet, ecran + N.xz * vec2(.05, .02), 1. + rug * 5.).rgb; c += r * F * (uSol == 2 ? 1.25 : uSol == 1 ? .75 : .95) * (1. - rug * .55); }
    float bord = min(uSalle.x * .5 - abs(vP.x), uSalle.y * .5 - abs(vP.z)); if (bord < -.005) c *= .35;
    if (uGrille.w > 0. && uGrille.z > 0. && bord > 0.) { vec2 q = vP.xz / uGrille.z, e = fwidth(q), f = abs(fract(q - .5) - .5) / max(e, vec2(1e-5)); float l = 1. - min(min(f.x, f.y), 1.), fin = clamp(1.4 - max(e.x, e.y) * 3., 0., 1.), z = smoothstep(2.4, .3, distance(vP.xz, uGrille.xy)); vec2 m = abs(fract(vP.xz - .5) - .5) / max(fwidth(vP.xz), vec2(1e-5)); l = max(l * .5 * fin, 1. - min(min(m.x, m.y), 1.)); c += vec3(.16, .62, .52) * l * z * .34 * uGrille.w; }
    if (uPorte.z > 0.) { vec2 q = vec2(abs(vP.x) - uPorte.x * .5, vP.z + uSalle.y * .5 - uPorte.y); if (q.x < 0. && q.y < 0. && bord > 0.) { float b = max(q.x, q.y), r = step(.5, fract((vP.x + vP.z) * 5.)); vec3 k = mix(vec3(.75, .5, .18), vec3(1., .16, .08), uPorte.w); c = mix(c, k * .5, uPorte.z * (.10 + .2 * r + .5 * smoothstep(-.03, -.012, b))); } }
  }
  c = mix(c, uTeinte.rgb * (.25 + dot(c, vec3(.33))), uTeinte.a * .45) + uTeinte.rgb * uTeinte.a * pow(1. - NV, 2.) * .5;
  sortie = vec4(min(c, vec3(24.)), 1.);
}`;

// Anneau, emprise et sens de la face, posés sur le sol sous le meuble choisi.
export const REPERE_S = `${TETE}
layout(location=0) in vec2 aQ; uniform mat4 uVP; uniform vec4 uPose; uniform vec2 uTaille; uniform float uRayon; out vec2 vQ;
void main() { vQ = aQ * (uRayon + .25); gl_Position = uVP * vec4(uPose.x + vQ.x * uPose.z - vQ.y * uPose.w, .022, uPose.y + vQ.x * uPose.w + vQ.y * uPose.z, 1.); }`;
export const REPERE = `${TETE}
in vec2 vQ; uniform vec2 uTaille; uniform float uRayon, uPlein; uniform vec3 uEncre; out vec4 s;
float trait(float d, float e) { float w = fwidth(d) * .8; return 1. - smoothstep(e, e + w + .002, abs(d)); }
void main() {
  float l = length(vQ), a = trait(l - uRayon, .008), halo = exp(-abs(l - uRayon) * 24.) * .4, dedans = step(l, uRayon) * (.07 + .1 * smoothstep(uRayon * .4, uRayon, l)); vec2 q = abs(vQ) - uTaille * .5; float b = max(q.x, q.y), e = trait(b, .004) * .55 * step(.4, fract((abs(q.x) < abs(q.y) ? vQ.x : vQ.y) * 9.));
  vec2 f = vQ - vec2(0., uRayon); float t = (abs(f.x) < .085 && f.y > .035 && f.y < .035 + (.085 - abs(f.x)) * 1.1) ? 1. : 0.;      // pointe : la face du meuble
  float o = max(max(a, halo), max(dedans, max(e, t))) * uPlein; s = vec4(uEncre * uEncre * (a * .85 + t * .8 + e * .5 + halo * .28 + dedans * .22) * uPlein, o * .45);
}`;

export const PLEIN = `${TETE}
out vec2 vU; void main() { vec2 p = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.; vU = p; gl_Position = vec4(p * 2. - 1., 0., 1.); }`;
export const CREUX = `${TETE}
in vec2 vU; uniform sampler2D uFond; uniform vec3 uDroite, uHaut, uDevant; uniform vec4 uLentille; out vec4 s;      // focale x, y ; décalage x, y
vec3 place(vec2 u, float z) { vec2 n = (u * 2. - 1. - uLentille.zw) / uLentille.xy; return (uDroite * n.x + uHaut * n.y + uDevant) * z; }
void main() {
  vec4 f = texture(uFond, vU); if (f.w <= 0.) { s = vec4(1.); return; } vec3 P = place(vU, f.w), N = f.xyz; float a = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) * 6.2831853, o = 0.; const int n = 12; const float R = .42;
  for (int i = 0; i < n; i++) { float k = (float(i) + .5) / float(n), t = a + float(i) * 2.399963, y = 1. - k * .92, r = sqrt(1. - y * y); vec3 h = abs(N.y) < .9 ? vec3(0., 1., 0.) : vec3(1., 0., 0.), T = normalize(cross(h, N)), B = cross(N, T), Q = P + (T * cos(t) * r + B * sin(t) * r + N * y) * R * (.15 + .85 * fract(k * 7.31 + a)); float z = dot(Q, uDevant); vec2 u = vec2(dot(Q, uDroite), dot(Q, uHaut)) / z * uLentille.xy + uLentille.zw; float q = texture(uFond, u * .5 + .5).w; if (q > 0. && q < z - .015) o += smoothstep(0., 1., R * 1.3 / max(1e-3, z - q)); }
  s = vec4(pow(1. - o / float(n), 1.35));
}`;
export const LISSE = `${TETE}
in vec2 vU; uniform sampler2D uImage, uFond; uniform vec2 uPas; out vec4 s;
void main() { float z = texture(uFond, vU).w, t = 0., p = 0.; for (int y = -2; y < 2; y++) for (int x = -2; x < 2; x++) { vec2 u = vU + (vec2(x, y) + .5) * uPas; float w = exp(-abs(texture(uFond, u).w - z) * 9.); t += texture(uImage, u).r * w; p += w; } s = vec4(p > 0. ? t / p : 1.); }`;
export const REDUIT = `${TETE}
in vec2 vU; uniform sampler2D uImage; uniform vec2 uPas; uniform float uSeuil; out vec4 s;
void main() { vec3 c = vec3(0.); for (int i = 0; i < 4; i++) { vec3 k = texture(uImage, vU + (vec2(i & 1, i >> 1) * 2. - 1.) * uPas).rgb; c += k / (1. + max(k.r, max(k.g, k.b)) * .12); } c *= .25; if (uSeuil > 0.) { float l = max(c.r, max(c.g, c.b)); c *= smoothstep(uSeuil * .55, uSeuil * 1.6, l); } s = vec4(c, 1.); }`;
export const MONTE = `${TETE}
in vec2 vU; uniform sampler2D uImage; uniform vec2 uPas; uniform float uPart; out vec4 s;
void main() { vec3 c = texture(uImage, vU).rgb * 4.; for (int i = 0; i < 4; i++) { c += texture(uImage, vU + (vec2(i & 1, i >> 1) * 2. - 1.) * uPas).rgb * 2.; vec2 d = i == 0 ? vec2(1, 0) : i == 1 ? vec2(-1, 0) : i == 2 ? vec2(0, 1) : vec2(0, -1); c += texture(uImage, vU + d * uPas * 1.5).rgb; } s = vec4(c / 16. * uPart, 1.); }`;
export const FINAL = `${TETE}
in vec2 vU; uniform sampler2D uImage, uHalo, uMasque; uniform vec2 uPas; uniform vec3 uTrait; uniform float uForce, uAspect; uniform vec2 uCentre; out vec4 s;
vec3 aces(vec3 x) { return clamp(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14), 0., 1.); }
void main() {
  vec3 c = texture(uImage, vU).rgb + texture(uHalo, vU).rgb * .42; vec2 q = (vU - uCentre) * vec2(uAspect, 1.); c *= mix(1., .28, smoothstep(.45, 1.25, length(q))); c = aces(c * 1.32); c = pow(c, vec3(1. / 2.2)); float l = dot(c, vec3(.3, .55, .15)); c = mix(vec3(l), c, .97); c += vec3(-.016, .003, .020) * (1. - smoothstep(.0, .55, l)); c = mix(c, c * c * (3. - 2. * c), .34);
  if (uForce > 0.) {                                                      // un point cerné de tous côtés est un jour du meuble, comme entre les cordes d'une harpe : pas de trait
    float m = texture(uMasque, vU).r, p = 0., g = 0., cerne = 0.;
    for (int i = 0; i < 8; i++) { float a = float(i) * .3926991; vec2 d = vec2(cos(a), sin(a)) * uPas, e = d * (4. + float(i & 3) * 3.5); vec2 o = vec2(texture(uMasque, vU + d * 2.2).r, texture(uMasque, vU - d * 2.2).r), l = vec2(texture(uMasque, vU + e).r, texture(uMasque, vU - e).r); p = max(p, max(o.x, o.y)); g += l.x + l.y; cerne += min(max(o.x, l.x), max(o.y, l.y)); }
    float dehors = smoothstep(4.2, 2.2, cerne); c = mix(c, uTrait * 1.08, clamp(p - m, 0., 1.) * dehors * uForce) + uTrait * g / 16. * (1. - m) * dehors * .34 * uForce;
  }
  c += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) - .5) / 255.; s = vec4(c, 1.);
}`;
