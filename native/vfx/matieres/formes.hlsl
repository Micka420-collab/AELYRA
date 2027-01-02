// Géométrie des couches : chaque fonction place un point d'une grille ou d'un essaim, dans le repère de la
// couche (mètres, X devant, Y à droite, Z en haut). Tout dépend de l'âge : rien n'est gardé d'une image à l'autre.

// Croissant de coupe. A : rayon intérieur, rayon extérieur, angle de départ, ouverture.
// B : queue, tête (part de l'arc déjà couverte), bombé, vrille.
float3 forme_arc(float2 uv, float4 A, float4 B) {
    float s = lerp(B.x, B.y, uv.x);
    float a = A.z + A.w * s;
    float r = A.y - (A.y - A.x) * vfx_ventre(uv.x) * (1. - uv.y);
    float bas = 1. - uv.y;
    return float3(cos(a) * r, sin(a) * r, B.z * bas * bas * (A.y - A.x) + B.w * (s - .5));
}

// Ruban tourné vers l'œil, tendu entre l'origine et A.xyz. A.w : demi-largeur.
// B.xyz : flèche au milieu. B.w : frisson. bouts : part visible (début, fin).
float3 forme_fil(float2 uv, float4 A, float4 B, float2 bouts, float3 oeil, float age, float graine) {
    float s = lerp(bouts.x, bouts.y, uv.x);
    float libre = 4. * s * (1. - s);
    float3 h = vfx_h3(graine * 91.7) * 6.2831;
    float3 onde = float3(sin(s * 23. - age * 61. + h.x), sin(s * 31. + age * 53. + h.y), sin(s * 19. - age * 47. + h.z));
    float3 p = A.xyz * s + B.xyz * libre + onde * B.w * libre;
    float3 d = normalize(A.xyz + B.xyz * (4. - 8. * s) + float3(1e-5, 0., 0.));
    float3 c = normalize(cross(d, oeil - p) + float3(0., 0., 1e-5));
    return p + c * (uv.y * 2. - 1.) * A.w;
}

// Panneau tourné vers l'œil. A : largeur, hauteur, angle, avance vers l'œil.
float3 forme_panneau(float2 uv, float4 A, float3 oeil, float3 droite, float3 haut) {
    float2 c = vfx_tourne((uv * 2. - 1.) * A.xy, A.z);
    return droite * c.x + haut * c.y + normalize(oeil) * A.w;
}

// Étincelles lancées en gerbe autour de +X. grain : numéro, hasard propre. coin : -1..1 de large, 0..1 de long.
// A : vitesse mini, maxi, ouverture (rad), rayon de départ. B : poids, frein, taille, étirement. T : âge, vie, étalement du départ, sol.
// pixel : angle d'un pixel, en radians. Plus fine, une étincelle clignote : elle garde un pixel, et « fin » dit la part de lumière qui lui reste.
float4 forme_gerbe(float2 coin, float grain, float4 A, float4 B, float4 T, float3 oeil, float3 bas, float graine, float pixel, out float fin) {
    float3 h = vfx_h3(grain * 7.31 + graine * 113.);
    float3 g = vfx_h3(grain * 3.77 + graine * 57. + 19.);
    float t = T.x - h.x * T.z;
    float vie = T.y * lerp(.45, 1., g.x);
    float ecart = A.z * sqrt(h.y);
    float tour = h.z * 6.2831;
    float3 dir = float3(cos(ecart), sin(ecart) * cos(tour), sin(ecart) * sin(tour));
    float3 v0 = dir * lerp(A.x, A.y, g.y * g.y);
    float3 p0 = float3(0., cos(tour * 1.7), sin(tour * 1.7)) * A.w * g.z;
    float f = max(t, 0.);
    float3 p = vfx_vol(p0, v0, f, B.y, B.x, T.w, bas);
    float3 av = vfx_vol(p0, v0, max(f - .012, 0.), B.y, B.x, T.w, bas);
    float3 vit = (p - av) / .012 + dir * .02;
    float3 axe = normalize(vit);
    float3 cote = normalize(cross(axe, oeil - p) + float3(0., 0., 1e-5));
    float reste = saturate(1. - f / vie);
    float mince = B.z * lerp(.5, 1.3, g.z) * step(0., t) * (reste > 0. ? sqrt(reste) : 0.);
    float taille = mince > 0. ? max(mince, length(oeil - p) * pixel) : 0.;
    fin = mince / max(taille, 1e-6);
    float longueur = taille * 1.5 + min(length(vit) * B.w, .9) * step(0., t) * saturate(reste * 3.);
    return float4(p + cote * coin.x * taille - axe * (1. - coin.y) * longueur, reste);
}

// Les mêmes, arrachées le long d'un croissant : A et B sont ceux de l'arc, C : vitesse, poids, taille, étirement.
float4 forme_gerbe_arc(float2 coin, float grain, float4 A, float4 B, float4 C, float4 T, float3 oeil, float3 bas, float graine, float pixel, out float fin) {
    float3 h = vfx_h3(grain * 5.13 + graine * 71.);
    float3 g = vfx_h3(grain * 9.71 + graine * 37. + 5.);
    float s = h.x;
    float t = T.x - s * T.z;
    float vie = T.y * lerp(.4, 1., g.x);
    float a = A.z + A.w * s;
    float r = lerp(A.x, A.y, sqrt(h.y));
    float sens = A.w < 0. ? -1. : 1.;
    float3 rad = float3(cos(a), sin(a), 0.);
    float3 tan = float3(-sin(a), cos(a), 0.) * sens;
    float3 v0 = (tan * lerp(.35, 1., g.y) + rad * lerp(.05, .55, g.z) + float3(0., 0., h.z - .5) * .55) * C.x;
    float f = max(t, 0.);
    float k = 3.2;
    float e = (1. - exp(-k * f)) / k;
    float3 p = rad * r + v0 * e + bas * (T.w * .5 * C.y * f * f);
    float3 vit = v0 * exp(-k * f) + tan * .02 + bas * (T.w * C.y * f);
    float3 axe = normalize(vit);
    float3 cote = normalize(cross(axe, oeil - p) + float3(0., 0., 1e-5));
    float reste = saturate(1. - f / vie);
    float mince = C.z * lerp(.4, 1.3, g.z) * step(0., t) * (reste > 0. ? sqrt(reste) : 0.);
    float taille = mince > 0. ? max(mince, length(oeil - p) * pixel) : 0.;
    fin = mince / max(taille, 1e-6);
    float longueur = taille * 1.5 + min(length(vit) * C.w, .9) * step(0., t) * saturate(reste * 3.);
    return float4(p + cote * coin.x * taille - axe * (1. - coin.y) * longueur, reste);
}

// Bouffées : panneaux qui s'écartent du centre. A : écart, élan vers le haut, taille au départ, taille à la fin. T : âge, vie, étalement, écrasement.
float4 forme_bouffee(float2 coin, float grain, float4 A, float4 T, float3 oeil, float3 droite, float3 haut, float graine) {
    float3 h = vfx_h3(grain * 6.17 + graine * 83.);
    float3 g = vfx_h3(grain * 2.93 + graine * 29. + 11.);
    float t = T.x - h.x * T.z;
    float vie = T.y * lerp(.65, 1., g.x);
    float u = saturate(t / vie);
    float f = 1. - pow(saturate(1. - u), 3.);
    float tour = (grain * .618 + graine) * 6.2831;
    float loin = A.x * lerp(.35, 1., h.y) * f;
    float3 p = float3(cos(tour) * loin, sin(tour) * loin, A.y * lerp(.3, 1., g.y) * f + lerp(A.z, A.w, f) * .42);
    float taille = lerp(A.z, A.w, f) * lerp(.7, 1.15, g.z) * step(0., t) * step(u, .999);
    float2 c = vfx_tourne(coin, (h.z - .5) * 5. + u * (g.x - .5) * .9);
    return float4(p + droite * c.x * taille + haut * c.y * taille * T.w, u);
}

// Jets de terre : panneaux debout, plantés dans le sol et tournés vers l'œil, qui partent l'un après l'autre. coin : -1..1.
// A : rayon (ou longueur), angle de départ, ouverture (0 : en ligne le long de X, un côté puis l'autre), penché vers le dehors.
// B : demi-largeur, hauteur, désordre, nombre. D : temps, vie, étalement du premier au dernier, demi-écart de la ligne. Rend la place et l'âge (0..1).
float4 forme_jet(float2 coin, float grain, float4 A, float4 B, float4 D, float3 oeil, float graine) {
    float3 h = vfx_h3(grain * 5.23 + graine * 71.);
    float3 g = vfx_h3(grain * 3.61 + graine * 37. + 5.);
    float rang = (grain + .15 + .7 * h.x) / max(B.w, 1.);
    float t = D.x - rang * D.z;
    float u = saturate(t / (D.y * lerp(.72, 1., g.x)));
    float a = A.y + A.z * rang;
    float bord = floor(frac(grain * .5) * 2.) * 2. - 1.;
    float ligne = step(abs(A.z), 1e-4);
    float2 dehors = lerp(float2(cos(a), sin(a)), float2(.34, bord * .94), ligne);
    float2 place = lerp(dehors * (A.x * (1. + (h.y - .6) * .5 * B.z)), float2(A.x * rang, bord * D.w * lerp(.75, 1.2, h.y)), ligne);
    float taille = lerp(1., lerp(.45, 1.15, g.y), B.z) * step(0., t) * step(u, .999);
    float2 vers = oeil.xy - place;
    vers /= max(length(vers), 1e-3);
    float3 cote = float3(vers.y, -vers.x, 0.);
    float3 axe = normalize(float3(dehors * (A.w * lerp(.6, 1.3, h.z)), 1.));
    float haut = B.y * taille;
    return float4(float3(place, -.05 * haut) + cote * (coin.x * B.x * taille * lerp(1., lerp(.8, 1.25, g.z), B.z)) + axe * ((coin.y * .5 + .5) * haut), u);
}

// Lambeaux d'étoffe : jetés d'un coup, freinés par l'air, puis ils planent et se posent. coin : -1..1 de large, 0..1 de haut.
// A : vitesse mini, maxi, ouverture (rad), rayon de départ. B : vitesse de chute (m/s), frein, taille, balancement (m).
// T : âge, vie, étalement du départ, sol.
float4 forme_flottant(float2 coin, float grain, float4 A, float4 B, float4 T, float3 bas, float graine) {
    float3 h = vfx_h3(grain * 6.73 + graine * 97.);
    float3 g = vfx_h3(grain * 4.19 + graine * 53. + 13.);
    float t = max(T.x - h.x * T.z, 0.);
    float vie = T.y * lerp(.55, 1., g.x);
    float ecart = A.z * sqrt(h.y);
    float tour = h.z * 6.2831853;
    float3 dir = float3(cos(ecart), sin(ecart) * cos(tour), sin(ecart) * sin(tour));
    float k = max(B.y, .1) * lerp(.7, 1.3, g.z);
    float f = (1. - exp(-k * t)) / k;
    float3 p = float3(0., cos(tour * 1.7), sin(tour * 1.7)) * A.w * g.z + dir * lerp(A.x, A.y, g.y) * f;
    p += bas * (B.x * lerp(.6, 1.3, h.y) * (t - f));
    float libre = 1. - exp(-t * 2.);
    float3 cote = normalize(cross(bas, dir) + float3(1e-3, 2e-3, 0.));
    p += cote * (sin(t * lerp(1.7, 3.1, g.x) + h.z * 6.) * B.w * libre);
    float dessous = dot(p, bas) + T.w;                       // posé au sol, il ne tourne plus
    float pose = vfx_lisse(-.25, 0., dessous);
    if (dessous > -.012) p -= bas * (dessous + .012);
    float3 axe = normalize(g - .5 + float3(0., 0., 1e-3));
    float a = h.y * 6.2831853 + t * lerp(3., 9., g.y) * (h.x > .5 ? 1. : -1.);
    float3 u = vfx_pivote(float3(0., 1., 0.), axe, a);
    float3 w = vfx_pivote(float3(0., 0., 1.), axe, a);
    float3 plat = normalize(cross(bas, float3(.31, .93, .17)));
    u = normalize(lerp(u, plat, pose));
    w = normalize(lerp(w, cross(bas, plat), pose) + float3(0., 0., 1e-4));
    float reste = saturate(1. - t / vie);
    float taille = B.z * lerp(.45, 1.25, g.z * g.z) * step(1e-4, T.x - h.x * T.z) * step(1e-3, reste);
    return float4(p + (u * coin.x + w * (coin.y * 2. - 1.) * lerp(.55, 1.5, h.x)) * taille, reste);
}

// Éclats de pierre lancés puis posés. local : point de l'éclat. Rend la position ; forme_eclat_tour donne la rotation.
float forme_eclat_tour(float grain, float t, float graine) { float3 g = vfx_h3(grain * 4.41 + graine * 23.); return g.x * 6. + (1. - exp(-t * 2.6)) * (g.y - .5) * 26.; }
float3 forme_eclat_axe(float grain, float graine) { return normalize(vfx_h3(grain * 8.21 + graine * 47.) - .5 + float3(0., 0., 1e-3)); }
float4 forme_eclat(float grain, float4 A, float4 B, float4 T, float graine) {
    float3 h = vfx_h3(grain * 7.31 + graine * 113.);
    float3 g = vfx_h3(grain * 3.77 + graine * 57. + 19.);
    float t = max(T.x - h.x * T.z, 0.);
    float tour = h.z * 6.2831;
    float ecart = A.z * sqrt(lerp(.12, 1., h.y));
    float3 dir = float3(sin(ecart) * cos(tour), sin(ecart) * sin(tour), cos(ecart));
    float3 v0 = dir * lerp(A.x, A.y, g.y);
    float taille = B.z * lerp(.25, 1., g.z * g.z);
    float k = 1.1;
    float f = (1. - exp(-k * t)) / k;
    float3 p = float3(cos(tour), sin(tour), 0.) * A.w * sqrt(h.y) + v0 * f;
    // rebonds : deux arcs qui s'écrasent, puis la pierre reste au sol
    float vz = max(v0.z, .2);
    float t1 = 2. * vz / max(B.x, .01);
    float t2 = t1 * .42;
    float z = t < t1 ? vz * t - .5 * B.x * t * t : (t < t1 + t2 ? (t - t1) * .42 * vz - .5 * B.x * (t - t1) * (t - t1) : 0.);
    // Une pierre ne fond pas : à la fin elle s'enfonce entre les dalles, entière.
    float enfoui = vfx_lisse(T.y * .74, T.y, T.x);
    return float4(p.xy, max(z, 0.) + taille * (.28 - 1.25 * enfoui), taille * step(T.x, T.y));
}

// Le même, appliqué à un point du bloc. w : taille du bloc.
float4 forme_eclat_point(float3 p, float grain, float4 A, float4 B, float4 T, float graine) {
    float4 r = forme_eclat(grain, A, B, T, graine);
    float a = forme_eclat_tour(grain, max(T.x - vfx_h3(grain * 7.31 + graine * 113.).x * T.z, 0.), graine);
    return float4(r.xyz + vfx_pivote(p, forme_eclat_axe(grain, graine), a) * r.w, r.w);
}

// Dalles (ou aiguilles) qui sortent du sol l'une après l'autre, penchées vers l'extérieur, puis s'enfoncent.
// p : point du bloc, de -.5 à .5. A : longueur, largeur (ou ouverture en radians), départ et motif : 0 ligne, 1 éventail, 2 couronne,
// 3 couture (de part et d'autre de X, du centre vers les deux bouts), 4 sillon (de part et d'autre de X, vers l'avant, de plus en plus haut).
// B : hauteur, largeur d'une dalle, penché, désordre. T : âge, tenue, étalement, nombre.
float3 forme_dalle_taille(float grain, float4 B, float graine) { // en mètres, pour que la matière garde son échelle
    float3 g = vfx_h3(grain * 2.37 + graine * 43. + 7.);
    float large = B.y * lerp(.6, 1.15, g.z);
    return float3(large * .42, large, B.x * lerp(.45, 1., g.y) * 1.25);
}
float3 forme_dalle(float3 p, float grain, float4 A, float4 B, float4 T, float graine) {
    float3 h = vfx_h3(grain * 5.91 + graine * 61.);
    float3 g = vfx_h3(grain * 2.37 + graine * 43. + 7.);
    float rang = (grain + .15 + .7 * h.x) / max(T.w, 1.);
    float cote = frac(grain * .618 + graine);
    float a = 0.;
    float loin = A.w + A.x * rang;
    float2 place = float2(loin, (cote - .5) * A.y);
    if (A.z > .5) { loin = A.w + A.x * sqrt(rang); a = (cote - .5) * A.y; place = float2(cos(a), sin(a)) * loin; }
    if (A.z > 1.5) { loin = A.w + A.x * h.y; a = 6.2831853 * rang; place = float2(cos(a), sin(a)) * loin; rang = h.x; }
    float bord = floor(frac(grain * .5) * 2.) * 2. - 1.;          // motif 3 : points de suture géants, un côté puis l'autre
    float vers = floor(frac(floor(grain * .5) * .5) * 2.) * 2. - 1.; // qui partent du centre vers les deux bouts
    float sillon = step(3.5, A.z);
    if (A.z > 2.5) { rang = (floor(grain * lerp(.25, .5, sillon)) + .2 + .6 * h.x) / max(T.w * lerp(.25, .5, sillon), 1.); loin = A.w + A.x * rang; a = 0.; place = float2(lerp(vers, 1., sillon) * loin, bord * A.y * lerp(.40, .62, h.y)); }
    float t = T.x - rang * T.z;
    float leve = vfx_rampe(0., .085, t);
    leve = 1. - pow(saturate(1. - leve), 3.) + .16 * sin(vfx_rampe(.05, .24, t) * 3.1416);
    float tombe = vfx_lisse(T.y * (.8 + .4 * g.x), T.y * (.8 + .4 * g.x) + .55, t);
    float haut = B.x * lerp(.45, 1., g.y) * (A.z > 1.5 ? 1. : lerp(.62, 1., sin(saturate(rang) * 3.1416)));
    if (A.z > 2.5) haut = B.x * lerp(.62, 1., g.y) * lerp(lerp(1., .38, saturate(rang)), lerp(.40, 1., saturate(rang)), sillon);
    float large = B.y * lerp(.6, 1.15, g.z);
    float3 q = p * float3(large * .42, large, haut * 1.25) * step(0., t);
    // la dalle bascule vers l'avant de la vague quand elle sort
    float pli = B.z * lerp(.6, 1.3, h.z) + (h.y - .5) * B.w * .7;
    if (sillon > .5) q = vfx_pivote(vfx_pivote(vfx_pivote(q, float3(0., 0., 1.), bord * 1.5708), float3(1., 0., 0.), -bord * pli), float3(0., 1., 0.), pli * .45); // les lames s'ouvrent vers le dehors, comme la terre derrière un soc
    else if (A.z > 2.5) q = vfx_pivote(vfx_pivote(q, float3(0., 1., 0.), (h.y - .5) * B.w), float3(1., 0., 0.), bord * pli); // il se couche au-dessus de la fente
    else q = vfx_pivote(q, float3(0., 1., 0.), pli);
    q = vfx_pivote(q, float3(0., 0., 1.), a + (h.z - .5) * B.w * 1.6);
    return float3(place + q.xy, q.z + haut * (leve * .50 - .58 - tombe * .75));
}

// Feuillets de pierre que la hache soulève le long d'un croissant : ils se dressent derrière elle comme des écailles,
// restent suspendus, puis tombent l'un après l'autre. A : rayon, largeur de la bande, départ, ouverture.
// B : taille, hauteur gagnée, relevé des écailles, désordre. C : tête (0..1), temps, attente, étalement de la chute.
// D : distance du sol le long de bas, nombre de feuillets, vitesse vers le dehors, fin. Rend la position et ce qu'il reste.
float4 forme_feuillet(float3 p, float grain, float4 A, float4 B, float4 C, float4 D, float3 bas, float graine) {
    float3 h = vfx_h3(grain * 5.91 + graine * 61.);
    float3 g = vfx_h3(grain * 2.37 + graine * 43. + 7.);
    float rang = (grain + .15 + .7 * h.x) / max(D.y, 1.);
    float sorti = saturate((C.x - rang) * 15.);
    float ne = 1. - pow(1. - sorti, 3.) + .24 * sin(sorti * VFX_PI);
    float dedans = floor(frac(grain * .5) * 2.);              // une rangée devant, une plus petite derrière
    float ventre = saturate(vfx_ventre(rang));
    float taille = B.x * lerp(.62, 1.12, g.x) * lerp(.46, 1., ventre) * lerp(1., .62, dedans);
    float a = A.z + A.w * rang;
    float3 dehors = float3(cos(a), sin(a), 0.);
    float leve = (B.y * lerp(.25, 1., g.z) + .02 * sin(C.y * 7. + grain * 2.3)) * sorti;
    float3 o = dehors * (A.x - A.y * (dedans * .60 + .32 * h.y)) - bas * leve;
    float t = max(C.y - C.z - rang * C.w - .06 * g.z, 0.);
    float haut = max(D.x - dot(o, bas), .02);
    float chute = sqrt(haut / 6.6);                           // un peu plus lourd que nature
    float f = min(t, chute);
    float pose = saturate((t - chute) / .17);
    o += dehors * (D.z * f * lerp(.4, 1.3, h.z)) + bas * (6.6 * f * f - .22 * haut * pose * (1. - pose));
    float3 q = p * (taille * ne);
    q = vfx_pivote(q, float3(0., 1., 0.), -B.z * lerp(.65, 1.25, h.z));
    q = vfx_pivote(q, float3(1., 0., 0.), (g.y - .5) * B.w * 1.2);
    q = vfx_pivote(q, normalize(g - .5 + float3(.013, 0., 0.)), f * f * lerp(6., 17., h.y) + .35 * pose * (h.y - .5));
    q = vfx_pivote(q, float3(0., 0., 1.), a + (h.y - .5) * B.w);
    float reste = vfx_lisse(D.w, D.w - .38, C.y - rang * .22) * step(1e-4, sorti);
    return float4(o + q * reste, reste);
}

// Ruban tourné vers l'œil, enroulé autour de X. A : longueur, rayon au départ, rayon à l'arrivée, tours.
// B : demi-largeur, queue, tête, phase (en tours).
float3 forme_spire(float2 uv, float4 A, float4 B, float3 oeil) {
    float s = lerp(B.y, B.z, uv.x);
    float w = A.w * 6.2831853;
    float a = s * w + B.w * 6.2831853;
    float r = lerp(A.y, A.z, s);
    float3 p = float3(A.x * s, cos(a) * r, sin(a) * r);
    float3 d = normalize(float3(A.x, cos(a) * (A.z - A.y) - sin(a) * r * w, sin(a) * (A.z - A.y) + cos(a) * r * w) + float3(1e-5, 0., 0.));
    float3 c = normalize(cross(d, oeil - p) + float3(0., 0., 1e-5));
    float fin = pow(saturate(uv.x), .6) * pow(saturate(1. - uv.x), .3) * 1.5;
    return p + c * (uv.y * 2. - 1.) * B.x * min(fin, 1.);
}

// Coque : sphère aplatie ou dôme. A : demi-axes devant, côté, haut, part montrée (1 entière, .5 dôme).
// B.xyz : sens du dernier choc, B.w : creux de l'onde. Rend aussi le bord vu de biais, 0 de face, 1 au contour.
float4 forme_bulle(float2 uv, float4 A, float4 B, float3 oeil, float age, float graine) {
    float a = uv.x * 6.2831853;
    float c = 1. - 2. * A.w * uv.y;
    float s = sqrt(max(1. - c * c, 0.));
    float3 n = float3(s * cos(a), s * sin(a), c);
    float pres = dot(n, normalize(B.xyz + float3(1e-4, 0., 0.)));
    float pli = 1. - B.w * exp(-(1. - pres) * 7.) + .012 * sin(a * 3. + age * 2.1 + graine * 9.) * sin(c * 5. - age * 1.3);
    float3 p = n * A.xyz * pli;
    float3 v = normalize(oeil - p);
    float3 m = normalize(n / max(A.xyz, float3(.01, .01, .01)));
    return float4(p, 1. - abs(dot(m, v)));
}

// Paroi autour de Z : pilier, tourbillon ou jupe d'onde. A : rayon en bas, en haut, hauteur, torsion (tours).
// B : ouverture, angle de départ, bombé, ondulation. Rend aussi le bord vu de biais.
float4 forme_colonne(float2 uv, float4 A, float4 B, float3 oeil, float age, float graine) {
    float a = B.y + B.x * uv.x + A.w * 6.2831853 * uv.y;
    float r = lerp(A.x, A.y, uv.y) + B.z * 4. * uv.y * (1. - uv.y);
    r *= 1. + B.w * sin(a * 3. + uv.y * 5. - age * 6. + graine * 20.);
    float3 p = float3(cos(a) * r, sin(a) * r, uv.y * A.z);
    float3 v = normalize(oeil - p);
    float2 n = float2(cos(a), sin(a));
    return float4(p, 1. - abs(dot(n, normalize(v.xy + float2(1e-5, 0.)))));
}

// Lame d'eau qui se dresse, s'enroule et avance vers X. A : distance parcourue, ouverture (rad), hauteur, déferlement 0..1.
// B : épaisseur du dos, ondulation, largeur (si elle avance droit), inutilisé. uv.y : du dos vers la lèvre.
float4 forme_vague(float2 uv, float4 A, float4 B, float3 oeil, float age, float graine) {
    float u = uv.x * 2. - 1.;
    float bouts = 1. - pow(abs(u), 3.);
    float houle = 1. + B.y * (sin(u * 7. + graine * 20. + age * 3.) * .6 + sin(u * 17. - age * 5. + graine * 7.) * .3);
    float h = max(A.z * bouts * houle, .001);
    float k = vfx_rampe(0., .58, uv.y);
    float l = vfx_rampe(.58, 1., uv.y);
    float r = h * .30;
    float phi = l * (.35 + A.w * 2.9);
    float x = -B.x * pow(saturate(1. - k), 1.7) + sin(phi) * r + A.w * l * h * .10;
    float z = h * (1. - pow(saturate(1. - k), 2.2)) - (1. - cos(phi)) * r;
    x -= abs(u) * abs(u) * B.x * .8;
    float a = u * .5 * A.y;
    float3 p = B.z > 0. ? float3(A.x + x, u * .5 * B.z, z) : float3(cos(a) * (A.x + x), sin(a) * (A.x + x), z);
    float3 v = normalize(oeil - p);
    float3 n = normalize(float3(cos(a) * (.3 + l), sin(a) * (.3 + l), .55 - l * .5));
    return float4(p, 1. - abs(dot(n, v)));
}

// Ligne brisée, redessinée toutes les 50 ms. A.xyz : arrivée ; A.w : demi-largeur. B : écart, cassures, part tracée, vie d'un tracé (s).
float3 forme_eclair_point(float s, float4 A, float4 B, float tirage) {
    float3 d = normalize(A.xyz + float3(1e-5, 0., 0.));
    float3 c1 = normalize(cross(d, abs(d.z) > .8 ? float3(0., 1., 0.) : float3(0., 0., 1.)));
    float3 c2 = cross(d, c1);
    float2 e = float2(0., 0.);
    float force = 1.;
    float pas = max(B.y, 1.);
    for (int o = 0; o < 3; o++) {
        float x = s * pas;
        float i = floor(x);
        float f = x - i;
        float3 h0 = vfx_h3(i * 1.7 + tirage * 13.1 + pas);
        float3 h1 = vfx_h3((i + 1.) * 1.7 + tirage * 13.1 + pas);
        e += (lerp(h0.xy, h1.xy, f) - .5) * force;
        force *= .46;
        pas *= 2.6;
    }
    float libre = sqrt(saturate(s * 5.)) * sqrt(saturate((1. - s) * 5.));
    return A.xyz * s + (c1 * e.x + c2 * e.y) * B.x * libre * 2.;
}
float3 forme_eclair(float2 uv, float4 A, float4 B, float3 oeil, float age, float graine) {
    float tirage = floor(age / max(B.w, .02)) + graine * 57.;
    float s = uv.x * B.z;
    float3 p = forme_eclair_point(s, A, B, tirage);
    float3 q = forme_eclair_point(min(s + .012, 1.), A, B, tirage);
    float3 d = normalize(q - p + A.xyz * 1e-4 + float3(1e-6, 0., 0.));
    float3 c = normalize(cross(d, oeil - p) + float3(0., 0., 1e-5));
    float vif = .55 + .9 * vfx_h1(floor(s * B.y) + tirage * 3.);
    return p + c * (uv.y * 2. - 1.) * A.w * vif * lerp(1., .35, uv.x);
}
