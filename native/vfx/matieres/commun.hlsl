// Fonctions partagées par toutes les matières d'effets d'AELYRA.
// Ces fichiers sont lus tels quels par Unreal et traduits en GLSL pour l'aperçu (apercu/moteur.js).
// Ils restent donc dans la partie commune aux deux langages : nombres toujours décimaux, ni matrices ni
// tableaux, textures lues par VFX_LIRE. Une couleur rendue est prémultipliée : rgb = lumière, a = ce qui est caché.
#define VFX_TEX(n) Texture2D n, SamplerState n##Sampler
#define VFX_PASSE(n) n, n##Sampler
#define VFX_LIRE(n, uv) n.Sample(n##Sampler, uv)
#define VFX_LIRE_NIVEAU(n, uv, niveau) n.SampleLevel(n##Sampler, uv, niveau)
#define VFX_LIRE_PENTES(n, uv, px, py) n.SampleGrad(n##Sampler, uv, px, py)

static const float VFX_PI = 3.14159265;

float vfx_rampe(float a, float b, float x) { return saturate((x - a) / (b - a)); }
float vfx_lisse(float a, float b, float x) { float t = vfx_rampe(a, b, x); return t * t * (3. - 2. * t); }
// Un carré, sans pow : la puissance d'un nombre négatif n'est pas définie sur une carte graphique.
float vfx_carre(float x) { return x * x; }
float vfx_h1(float p) { float q = frac(p * .1031); q *= q + 33.33; q *= q + q; return frac(q); }
float3 vfx_h3(float p) {
    float3 q = frac(float3(p, p, p) * float3(.1031, .1030, .0973));
    q += dot(q, q.yzx + 33.33);
    return frac((q.xxy + q.yzz) * q.zyx);
}
float2 vfx_tourne(float2 p, float a) { float c = cos(a); float s = sin(a); return float2(p.x * c - p.y * s, p.x * s + p.y * c); }
float3 vfx_pivote(float3 p, float3 axe, float a) { // Rodrigues
    float c = cos(a); float s = sin(a);
    return p * c + cross(axe, p) * s + axe * dot(axe, p) * (1. - c);
}

// Un trait plus fin qu'un pixel clignote : il s'élargit jusqu'au pixel et perd autant de lumière. x, demie et pixel dans la même unité.
float vfx_brin(float x, float demie, float pixel) { float l = max(demie, pixel * .62); return exp(-x * x / (l * l)) * demie / l; }

// Largeur d'un croissant, 0 aux deux bouts, 1 au plus large, plus pleine vers la tête.
float vfx_ventre(float u) { return saturate(pow(saturate(u), .95) * pow(saturate(1. - u), .32) * 1.78); }

// Trois teintes par énergie : l'encre sombre, la couleur de la classe, puis le cœur presque blanc.
float3 vfx_teinte(float e, float3 encre, float3 teinte, float3 coeur) {
    float3 c = lerp(encre, teinte, vfx_lisse(.02, .42, e));
    return lerp(c, coeur, vfx_lisse(.55, 1.15, e));
}

// Lumière d'une matière chaude : elle rougeoie avant de dorer. Sans ce détour, un or qui s'éteint tourne au vert olive.
float3 vfx_braise(float e, float3 teinte, float3 coeur) {
    float3 c = lerp(teinte * float3(.90, .30, .10), teinte * float3(1.18, .80, .60), vfx_lisse(.04, .50, e));
    return lerp(c, coeur, vfx_lisse(.55, 1.30, e));
}

// Roche d'après son ton (strates.png, clivage.png) : ardoise sombre, pierre, ocre, ivoire.
float3 vfx_roche(float ton, float3 teinte, float3 encre) {
    float3 c = lerp(encre * 1.2, teinte, vfx_lisse(.10, .50, ton));
    c = lerp(c, teinte * float3(1.45, .92, .48), vfx_lisse(.40, .48, ton) * vfx_lisse(.66, .57, ton) * .50);
    return lerp(c, teinte * .9 + float3(.26, .235, .19), vfx_lisse(.60, .92, ton));
}

// Position d'un grain lancé, freiné par l'air, qui rebondit une fois au sol. bas : vers le sol, dans le repère de la couche.
// sol : hauteur du sol par rapport à la couche (négative si elle est au-dessus).
float3 vfx_vol(float3 p0, float3 v0, float t, float frein, float poids, float sol, float3 bas) {
    float k = max(frein, .01);
    float f = (1. - exp(-k * t)) / k;
    float3 p = p0 + v0 * f + bas * (.5 * poids * t * t);
    float dessous = dot(p, bas) + sol;
    return dessous > 0. ? p - bas * (dessous * (1. + .32 * exp(-dessous * .9))) : p;
}
