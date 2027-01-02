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

// Une pente lue sur un bloc (dans son repère r) devient une pente dans le monde, sans connaître la rotation du bloc.
float3 vfx_vers_monde(float3 g, float3 r, float3 p) {
    float3 rx = ddx(r);
    float3 ry = ddy(r);
    float xx = dot(rx, rx);
    float xy = dot(rx, ry);
    float yy = dot(ry, ry);
    float gx = dot(g, rx);
    float gy = dot(g, ry);
    return (ddx(p) * (gx * yy - gy * xy) + ddy(p) * (gy * xx - gx * xy)) / max(xx * yy - xy * xy, 1e-20);
}

// Pierre feuilletée : les flancs montrent la terre en tranche, les dessus un feuillet fendu. p et n : dans le repère du bloc,
// en mètres. Rend la couleur et la rugosité ; pente : relief à soustraire de la normale ; feu : lumière qui passe aux joints.
float4 solide_feuilletee(float3 p, float3 n, float gain, float3 coeur, float3 teinte, float3 encre, VFX_TEX(strates), VFX_TEX(clivage), out float3 pente, out float3 feu) {
    float3 w = pow(abs(n) + .001, float3(5., 5., 5.));
    w /= w.x + w.y + w.z;
    float4 x = VFX_LIRE(strates, p.yz * 1.25);
    float4 y = VFX_LIRE(strates, p.xz * 1.25 + .37);
    float4 z = VFX_LIRE(clivage, p.xy * 1.25);
    float3 px = float3(0., x.g - .5, x.b - .5) * 4.;
    float3 py = float3(y.g - .5, 0., y.b - .5) * 4.;
    float3 pz = float3(z.g - .5, z.b - .5, 0.) * 4.;
    pente = px * w.x + py * w.y + pz * w.z;
    float ton = x.r * w.x + y.r * w.y + (z.r * .8 + .08) * w.z;
    float joint = x.a * w.x + y.a * w.y;
    float vif = (vfx_lisse(.90, .985, joint) + .16 * pow(saturate(joint), 7.)) * gain;
    feu = vfx_braise(vif, coeur, coeur) * vif;                 // l'or qui s'éteint rougit, il ne verdit pas
    return float4(vfx_roche(ton, teinte, encre), lerp(.88, .62, ton));
}

// Sol qui cède. La couche reste une plaque posée au sol ; chaque pixel suit son rayon dans la terre, de dalle en dalle, et trouve
// un dessus, un flanc fait de couches de roche, ou la lumière qui dort dessous. dalles : image du sol brisé (textures.py).
// Le dessus d'une dalle est un plan : le rayon y entre par un calcul exact, et il saute d'une dalle à l'autre sans rien manquer.
// demi : demi-côté de la plaque, en mètres. C : rayon atteint par la cassure, profondeur, part refermée, lumière.
// D : rayon intact au centre, rayon du bord, bascule des dalles, pas du rayon (8 : léger, 24 : net).
// connu : 1 si l'hôte sait lire le sol du lieu (texture virtuelle du terrain dans le jeu). Le dessus d'une dalle garde alors la pierre
// de l'endroit : lieu.xy est le chemin, en mètres et dans le repère de la couche, de ce pixel au point trouvé ; lieu.z la part de sol.
float4 vfx_dalle_ici(float2 q, float2 demi, VFX_TEX(dalles)) { // milieu et numéro lus au centre d'un point de l'image : jamais entre deux dalles
    float2 uv = q / demi * .5 + .5;
    float4 net = VFX_LIRE_NIVEAU(dalles, (floor(uv * 1024.) + .5) / 1024., 0.);
    return float4(VFX_LIRE_NIVEAU(dalles, uv, 0.).r * .08 * demi.x, net.g, (net.ba - .5) * demi); // joint, numéro, chemin vers le milieu
}
// Le plan d'une dalle : xy sa pente, z sa hauteur au milieu (0 ou moins). fente : demi-largeur du joint ouvert. c : milieu.
float3 vfx_dalle_plan(float numero, float2 c, float4 C, float4 D, out float fente) {
    float r = length(c);
    float3 h = vfx_h3(numero * 311. + 3.);
    float recu = vfx_rampe(r - .15, r + .75, C.x);
    float ferme = vfx_lisse(.55 * (1. - r / D.y), .55 * (1. - r / D.y) + .45, C.z);
    float k = (1. - pow(1. - recu, 2.4)) * (1. + .22 * sin(recu * VFX_PI)) * (1. - ferme);
    k *= vfx_lisse(D.x * .8, D.x + 1.1, r) * vfx_lisse(D.y, D.y * .66, r);
    fente = (.013 + .030 * h.x) * saturate(recu * 3.) * (1. - ferme) * vfx_lisse(D.y * 1.04, D.y * .80, r);
    return float3((h.yz - .5) * (2. * D.z * k), -C.y * k * lerp(.28, 1., h.y));
}
// Le même plan pour un sol qui sursaute (C.y négatif) : l'onde part d'une ligne le long de X, chaque dalle bondit à son tour, penche,
// retombe. Au bord de la ligne, elle reste levée comme une lèvre tant que « referme » ne l'a pas rabattue, de -X vers +X.
// C : demi-longueur de la ligne (0 : un point), hauteur du bond (négative), part refermée, lumière. D : temps, portée, vitesse de l'onde, pas.
float3 vfx_dalle_bond(float numero, float2 c, float4 C, float4 D, out float fente) {
    float3 h = vfx_h3(numero * 311. + 3.);
    float2 v = float2(c.x - clamp(c.x, -C.x, C.x), c.y);
    float r = length(v);
    float trou = C.x > .01 ? .50 * pow(saturate(1. - vfx_carre(c.x / C.x)), .7) : 0.; // là où la ligne s'ouvre, plus de dalle à lever
    float part = saturate(1. - max(r - trou, 0.) / max(D.y, .01)) * step(trou, r + .02);
    float haut = -C.y * part * (2. - part) * lerp(.36, 1., h.x) * step(.34 - .5 * part, h.y);
    float u = (D.x - r / max(D.z, .1) - abs(c.x) * .018 * step(.01, C.x) - .02 * h.z) / max(2. * sqrt(haut * .28), .05);
    float vol = u <= 0. ? 0. : (u < 1. ? 4. * u * (1. - u) : .16 * abs(sin((u - 1.) * VFX_PI)) * exp((1. - u) * 2.4));
    float ici = C.x > .01 ? c.x / (2. * C.x) + .5 : 0.;
    float levre = .66 * vfx_lisse(.42, .85, part) * vfx_lisse(C.z * 1.2 - .2, C.z * 1.2, ici) * vfx_lisse(0., .5, u);
    float z = haut * max(vol, levre);
    float2 dehors = r > .05 ? v / r : h.yz - .5;
    fente = (.006 + .018 * h.x) * saturate(z * 40.);
    return float3(dehors * (z * -1.5) + (h.yz - .5) * (vol * haut * 1.3), C.y + z);
}
// Hauteur de la dalle en q, très bas dans un joint ouvert.
float vfx_dalle_haut(float2 q, float4 t, float4 C, float4 D, out float3 plan, out float fente) {
    fente = 0.;
    plan = C.y < 0. ? vfx_dalle_bond(t.y, q + t.zw, C, D, fente) : vfx_dalle_plan(t.y, q + t.zw, C, D, fente);
    return t.x < fente ? -9. : plan.z - dot(plan.xy, t.zw);
}
// Rend la couleur (rgb) et la rugosité (a). n : normale ; feu : lumière propre ; jour : part de ciel reçue au fond. jour < 0 : rien ici.
float4 solide_effondrement(float2 uv, float2 demi, float4 C, float4 D, float3 oeil, float3 coeur, float3 teinte, float3 encre, float gain, float graine, float connu,
                           VFX_TEX(dalles), VFX_TEX(bruits), VFX_TEX(strates), VFX_TEX(clivage), out float3 n, out float3 feu, out float jour, out float3 lieu) {
    float2 p0 = (uv * 2. - 1.) * demi;
    float2 dx = ddx(p0);
    float2 dy = ddy(p0);
    float niveau = clamp(log2(max(max(abs(dx.x), abs(dy.x)), max(abs(dx.y), abs(dy.y))) * 512. / demi.x) - .5, 0., 5.);
    lieu = float3(0., 0., 0.);
    float3 d = float3(p0, 0.) - oeil;
    float2 pente = d.xy / max(-d.z, .12 * length(d));         // chemin parcouru au sol par mètre de profondeur
    float lent = max(length(pente), .15);
    float base = max(-C.y, 0.);                               // un sol qui sursaute est vu depuis la hauteur de son plus haut bond
    float fond = base > 0. ? base + .26 : C.y * 1.25 + .16;
    n = float3(0., 0., 1.);
    feu = float3(0., 0., 0.);
    float2 q = p0;
    float4 t = vfx_dalle_ici(q, demi, VFX_PASSE(dalles));
    float3 plan;
    float fente = 0.;
    float h = vfx_dalle_haut(q, t, C, D, plan, fente);
    jour = h > -.003 ? -1. : 1.;
    if (base > 0.) jour = length(float2(max(abs(p0.x) - C.x, 0.), p0.y)) > D.y + 1.1 ? -1. : 1.;
    if (jour < 0.) return float4(0., 0., 0., 0.);
    float z = 0.;
    float avant = 0.;
    float trouve = 0.;                                        // 1 : un dessus, 2 : un flanc
    for (int i = 0; i < 32; i++) {
        if (float(i) >= D.w || trouve > .5 || z < -fond) break;
        float s = (z - h) / max(1. + dot(plan.xy, pente), .05); // descente jusqu'au plan de cette dalle
        if (h > -8. && s * lent <= max(t.x, .004)) {
            z -= s;
            q = p0 + pente * -z;
            trouve = 1.;
        } else {
            avant = z;
            z -= max(t.x, .030) / lent;                       // la dalle voisine n'est pas plus près que le joint
            q = p0 + pente * -z;
            t = vfx_dalle_ici(q, demi, VFX_PASSE(dalles));
            h = vfx_dalle_haut(q, t, C, D, plan, fente);
            trouve = h > z ? 2. : 0.;
        }
    }
    if (trouve > 1.5) {                                       // le flanc est entre les deux derniers points
        float haut = avant;
        for (int j = 0; j < 5; j++) {
            float m = (haut + z) * .5;
            float2 r = p0 + pente * -m;
            float4 u = vfx_dalle_ici(r, demi, VFX_PASSE(dalles));
            float3 autre;
            float ouvre = 0.;
            float g = vfx_dalle_haut(r, u, C, D, autre, ouvre);
            if (g > m) { z = m; q = r; t = u; h = g; plan = autre; fente = ouvre; } else haut = m;
        }
    }
    if (base > 0. && trouve > .5 && trouve < 1.5 && plan.z + base < .003) { // une dalle posée : le vrai sol suffit
        jour = -1.;
        return float4(0., 0., 0., 0.);
    }
    float creux = saturate(-z / fond);
    float braise = VFX_LIRE_NIVEAU(bruits, q * .31 + graine, niveau * .5).r;
    float vif = gain * C.w;
    if (trouve < .5 && z < fond * -.92) {                     // rien avant le fond : la fournaise
        float f = min(vif, 1.8) * (.16 + .62 * braise * braise);
        feu = vfx_braise(f, coeur, coeur) * f;
        return float4(encre * .5, .95);
    }
    float dessus = trouve < 1.5 ? 1. : vfx_lisse(.040, .006, h - z);
    // Le flanc regarde vers le joint : la pente de l'image des distances le dit, sans marche d'escalier.
    float2 a = q / demi * .5 + .5;
    float2 px = float2(2.5 / 1024., 0.);
    float2 vers = float2(VFX_LIRE_NIVEAU(dalles, a - px.xy, 0.).r - VFX_LIRE_NIVEAU(dalles, a + px.xy, 0.).r,
                         VFX_LIRE_NIVEAU(dalles, a - px.yx, 0.).r - VFX_LIRE_NIVEAU(dalles, a + px.yx, 0.).r);
    vers /= max(length(vers), 1e-4);
    float2 le = float2(-vers.y, vers.x);
    float3 k3 = vfx_h3(t.y * 311. + 3.);
    // Un pixel de l'écran, reporté sur le flanc puis sur le dessus : sans cela, le grain de la roche scintille au loin.
    float face = dot(pente, vers);
    face = (face < 0. ? -1. : 1.) * max(abs(face), .08);
    float sx = -dot(dx, vers) / face;
    float sy = -dot(dy, vers) / face;
    float4 s1 = VFX_LIRE_PENTES(strates, float2(dot(t.zw, le) * -1.25 + t.y * 7., z * 1.25 + t.y * .23),
                                float2(dot(dx + pente * sx, le), -sx) * 1.25, float2(dot(dy + pente * sy, le), -sy) * 1.25);
    float4 s2 = VFX_LIRE_PENTES(clivage, q * 1.1 + t.y * 5., dx * 1.1, dy * 1.1);
    float neuf = vfx_lisse(.014 + .034 * s2.r, .004, t.x - fente); // l'arête ébréchée montre la pierre fraîche
    float du_lieu = connu * dessus * (1. - neuf);
    lieu = float3(q - p0, du_lieu);
    float3 flanc = float3(vers, .10) - (float3(le, 0.) * (s1.g - .5) + float3(0., 0., 1.) * (s1.b - .5)) * 3.;
    float3 plat = float3(plan.xy * -.8 - (s2.gb - .5) * (2. * (1. - du_lieu)), 1.);
    n = normalize(lerp(normalize(flanc), normalize(plat), dessus));
    float3 haut_c = teinte * lerp(.62, 1.05, s2.r) * lerp(.88, 1.10, k3.x) * lerp(1., 1.25, neuf);
    float3 col = lerp(vfx_roche(s1.r, teinte, encre), haut_c, dessus);
    // La lumière d'en dessous monte le long des flancs et rougit en s'éloignant ; le ciel, lui, n'entre qu'en haut.
    float f = vif * (exp((z + fond) * -6. / fond) * .95 * (1. - dessus * .8) + vfx_lisse(.86, .99, s1.a) * (1. - dessus) * .30 + vfx_lisse(.008, .0, t.x) * dessus * .06);
    feu = vfx_braise(f, coeur, coeur) * f;
    jour *= lerp(1., .22, creux * lerp(1., .45, dessus)) * lerp(.80, 1., dessus);
    return float4(col, .82);
}
