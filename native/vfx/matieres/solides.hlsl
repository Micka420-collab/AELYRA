// Pierre, glace et sève figée : éclairées par le jeu comme le décor. Chaque solide rend sa couleur de base (rgb) et sa
// rugosité (a) ; vfx_solide_feu donne la lumière qu'il produit lui-même. p : point du bloc, décalé d'un bloc à l'autre.

float4 vfx_trois(float3 p, float3 n, float e, VFX_TEX(bruits)) {
    float3 w = pow(abs(n) + .001, float3(4., 4., 4.));
    w /= w.x + w.y + w.z;
    return VFX_LIRE(bruits, p.yz * e) * w.x + VFX_LIRE(bruits, p.xz * e) * w.y + VFX_LIRE(bruits, p.xy * e) * w.z;
}

// Relief : penche la normale selon la pente d'une hauteur h, en mètres, lue à l'écran. Marche sur toute forme, sans tangentes.
float3 vfx_bosse(float3 p, float3 n, float h) {
    float3 sx = ddx(p);
    float3 sy = ddy(p);
    float3 r1 = cross(sy, n);
    float3 r2 = cross(n, sx);
    float det = dot(sx, r1);
    float3 g = (ddx(h) * r1 + ddy(h) * r2) * (det < 0. ? -1. : 1.);
    return normalize(n * max(abs(det), 1e-9) - g);
}

// Pierre de dalle fraîchement cassée : grandes taches, grain fin, quelques inclusions claires. Aucune veine droite : elle ferait bois.
float4 solide_pierre(float3 p, float3 n, float3 v, float3 teinte, float3 encre, VFX_TEX(bruits)) {
    float4 a = vfx_trois(p, n, .55, VFX_PASSE(bruits));
    float4 b = vfx_trois(p + 5.3, n, 2.6, VFX_PASSE(bruits));
    float gris = dot(teinte, float3(.30, .59, .11));
    float3 c = lerp(float3(gris, gris, gris), teinte, .70) * lerp(.74, 1.16, a.r) * lerp(.84, 1.12, b.r);
    c = lerp(c, encre, vfx_lisse(.10, .0, b.g) * .35);
    return float4(c + gris * .22 * vfx_lisse(.70, .92, b.b), .74 + (b.r - .5) * .22);
}
float solide_pierre_relief(float3 p, float3 n, VFX_TEX(bruits)) {
    float4 a = vfx_trois(p + 1.7, n, .8, VFX_PASSE(bruits));
    float4 b = vfx_trois(p + 9.1, n, 3.3, VFX_PASSE(bruits));
    return a.r * .040 + abs(b.r - .5) * .009;
}
float3 solide_pierre_feu(float3 p, float3 n, float3 v, float gain, float3 coeur, float3 teinte, VFX_TEX(bruits)) {
    float fente = vfx_lisse(.13, .01, vfx_trois(p, n, 1.3, VFX_PASSE(bruits)).g);
    return coeur * fente * gain;
}

float solide_givre_relief(float3 p, float3 n, VFX_TEX(bruits)) { return 0.; }
float4 solide_givre(float3 p, float3 n, float3 v, float3 teinte, float3 encre, VFX_TEX(bruits)) {
    float4 g = vfx_trois(p, n, 1.1, VFX_PASSE(bruits));
    float bulle = vfx_lisse(.55, .95, g.r);
    return float4(lerp(encre, teinte, .30 + .55 * bulle), lerp(.10, .42, bulle));
}
float3 solide_givre_feu(float3 p, float3 n, float3 v, float gain, float3 coeur, float3 teinte, VFX_TEX(bruits)) {
    float bord = pow(1. - saturate(abs(dot(n, v))), 2.2);
    float veine = vfx_lisse(.10, .01, vfx_trois(p, n, .9, VFX_PASSE(bruits)).g);
    float pointe = saturate(p.z + .35);
    return (teinte * (.22 + .5 * pointe) + coeur * (bord * .85 + veine * .35)) * gain;
}

float solide_ambre_relief(float3 p, float3 n, VFX_TEX(bruits)) { return 0.; }
float4 solide_ambre(float3 p, float3 n, float3 v, float3 teinte, float3 encre, VFX_TEX(bruits)) {
    float4 g = vfx_trois(p, n, .8, VFX_PASSE(bruits));
    return float4(lerp(encre, teinte, .35 + .5 * g.r), .16 + .2 * g.b);
}
float3 solide_ambre_feu(float3 p, float3 n, float3 v, float gain, float3 coeur, float3 teinte, VFX_TEX(bruits)) {
    float face = saturate(abs(dot(n, v)));
    float fil = vfx_trois(p, n, .7, VFX_PASSE(bruits)).b;
    return (teinte * (.35 + .5 * face * fil) + coeur * pow(saturate(1. - face), 3.) * .7) * gain;
}
