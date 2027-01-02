// Couleur des couches. Chaque fonction rend une couleur prémultipliée : rgb = lumière émise, a = ce qui est caché.
// C et D sont propres à la matière ; teintes : cœur (presque blanc), teinte (couleur de la classe), encre (sombre).

// Coupe. uv.x : queue vers tête. uv.y : creux vers tranchant. B : celui de l'arc.
// C : usure 0..1, force du filet, densité du corps, part d'encre.
float4 matiere_lame(float2 uv, float4 B, float4 C, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(bruits)) {
    float s = lerp(B.x, B.y, uv.x);
    float v = uv.y;
    float fibre = VFX_LIRE(bruits, float2(s * .60 + graine, v * .34 + graine * 3.1)).b;
    float fibre2 = VFX_LIRE(bruits, float2(s * 1.5 - C.x * .35 + graine * 1.7, v * .95 + graine)).b;
    float volute = VFX_LIRE(bruits, float2(s * 1.4 + graine, v * .6 + graine * .3)).r;
    float bouts = vfx_lisse(0., .16, uv.x) * vfx_lisse(1., .965, uv.x);
    float filet = exp(-(1. - v) * 34.) * 1.5 + exp(-(1. - v) * 8.) * .50;
    float second = exp(-abs(v - .70 - .10 * (fibre - .5)) * 46.) * .55 * vfx_lisse(.15, .5, uv.x);
    float corps = pow(v, 1.45) * lerp(.08, 1.10, fibre * fibre) * lerp(.55, 1.15, fibre2);
    float vif = lerp(.22, 1.15, pow(uv.x, 1.8));
    float e = (filet * C.y + second + corps * C.z) * vif;
    // L'usure ronge d'abord la queue et le creux, puis sépare de longues fibres ; le filet part en dernier.
    float garde = .30 * uv.x + .34 * v + .26 * fibre2 + .10 * volute;
    float seuil = C.x * 1.12 - .06;
    float reste = vfx_lisse(seuil - .02, seuil + .07, garde);
    float braise = vfx_lisse(seuil + .16, seuil + .02, garde) * reste * step(.02, C.x);
    float a = saturate(e * 1.25) * reste * bouts * vfx_lisse(1., .985, v) * vfx_lisse(0., .10, v);
    float3 c = vfx_teinte(e + braise * .25, encre, teinte, coeur);
    return float4(c * (.35 + e * e * 1.9 + braise * .8) * a, a * C.w);
}

// Distance d'un point à un segment.
float vfx_trait(float2 p, float2 a, float2 b) { float2 q = p - a; float2 d = b - a; return length(q - d * saturate(dot(q, d) / max(dot(d, d), 1e-4))); }

// Un faisceau de brins torsadés, comme le fil d'un brodeur : bombé, rayé en biais. x : écart à son axe, le : place le long, en mètres ;
// demie : demi-largeur ; brins : combien. Les rayures s'effacent quand elles deviennent plus fines qu'un pixel.
float vfx_faisceau(float x, float le, float demie, float brins) {
    float v = x / demie;
    float phase = v * brins * 1.35 + le * 62.;
    float net = saturate(1.5 - fwidth(phase) * .8);
    float raie = lerp(.60, .30 + .85 * vfx_carre(.5 + .5 * sin(phase)), net);
    return sqrt(saturate(1. - v * v)) * raie;
}

// L'envers du monde, vu par une déchirure : le dos d'une broderie. p : place sur la couche, en mètres ; fuite : pente du
// regard. Deux nappes de faisceaux, des nœuds et leurs bouts qui pendent glissent les uns devant les autres : la fente a une profondeur.
float3 vfx_envers(float2 p, float2 fuite, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float2 dir = float2(cos(.5 + graine * 5.), sin(.5 + graine * 5.));
    float2 q = p - fuite * .14;
    float le = dot(q, dir);
    float x = (dir.x * q.y - dir.y * q.x) * 5.4 + (VFX_LIRE(bruits, q * .16 + graine).r - .5) * 2.2;
    float3 h = vfx_h3(floor(x) * 1.9 + graine * 53.);
    float proche = vfx_faisceau((frac(x) - .5 - (h.x - .5) * .5) / 5.4, le, .0125 + .003 * h.z, 5. + 3. * h.x) * step(.30, h.y);
    float court = pow(VFX_LIRE(bruits, float2(le * .35 - age * .8 + h.z, h.x)).b, 3.);       // une lueur court dans le fil
    float2 r = p - fuite * .40;
    float2 dir2 = float2(-dir.y, dir.x) * .94 + dir * .34;
    float y = (dir2.x * r.y - dir2.y * r.x) * 4.4 + (VFX_LIRE(bruits, r * .11 + graine * 2.).g - .3) * 2.6;
    float3 k = vfx_h3(floor(y) * 2.3 + graine * 19.);
    float loin = vfx_faisceau((frac(y) - .5 - (k.x - .5) * .5) / 4.4, dot(r, dir2), .0135, 5. + 3. * k.z) * step(.35, k.y) * (.4 + .6 * k.z);
    float2 s = (p - fuite * .26) * 3.6;
    float2 i = floor(s);
    float3 g = vfx_h3(i.x * 7.1 + i.y * 131.7 + graine * 17.);
    float2 o = (frac(s) - .5 - (g.xy - .5) * .5) / 3.6;                                       // écart au nœud, en mètres
    float pose = step(.52, g.z);
    float2 pend = float2(cos(g.x * 40.), sin(g.x * 40.));
    float px = length(fwidth(p)) * .7;                                                        // un pixel, en mètres
    float bouts = max(vfx_brin(vfx_trait(o, pend * .01, pend * .085 + pend.yx * float2(-.022, .022)), .0032, px),
                      vfx_brin(vfx_trait(o, pend.yx * .01, pend.yx * float2(-.07, .06)), .0032, px));
    float ro = length(o);
    float tours = .55 + .45 * sin(atan2(o.y, o.x) * 3. + ro * 260.) * saturate(1.6 - px * 190.);
    float noeud = vfx_lisse(.026 + px * .5, .015, ro) * tours * (.75 + .25 * sin(age * 13. + g.x * 40.));
    float3 c = encre * .05 + lerp(encre, teinte, .30) * loin * .50;
    c = lerp(c, encre * .02, exp(-ro * ro * 900.) * pose * .8);                               // l'ombre du nœud détache le relief
    return c + teinte * proche * (.42 + 1.5 * court) + (teinte * bouts * .55 + lerp(teinte, coeur, .55) * noeud * 1.15) * pose;
}

// Déchirure : la lame fend l'étoffe du monde. Une lèvre blanche et nette, l'autre effilochée ; entre les deux, l'envers,
// sombre et profond. A et B sont ceux de l'arc ; vue : direction de l'œil dans le repère de la couche.
// C : ouverture 0..1, part refermée 0..1 (de la queue vers la tête), éclat des lèvres, chaleur de l'envers.
// D : effilochage, fils tendus par mètre, éclat de la cicatrice, part cachée.
float4 matiere_dechirure(float2 uv, float4 A, float4 B, float4 C, float4 D, float3 vue, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float s = lerp(B.x, B.y, uv.x);
    float ventre = vfx_ventre(uv.x);
    float large = max((A.y - A.x) * ventre, .004);             // largeur de la bande ici, en mètres
    float m = s * abs(A.w) * A.y;                              // place le long de l'arc, en mètres
    float v = uv.y;
    float ferme = vfx_lisse(C.y * 1.35 - .35, C.y * 1.35, uv.x);
    float gueule = C.x * ferme;
    float dent = VFX_LIRE_NIVEAU(bruits, float2(m * .21 + graine, graine * 3.1), 5.).r - .5;   // lu flou : la lèvre ondule, elle ne se hérisse pas
    float menu = VFX_LIRE_NIVEAU(bruits, float2(m * .60 + graine * 2., graine * 1.3), 5.).r - .5;
    float ext = .86;
    float inn = ext - gueule * (.58 + .55 * dent + .16 * D.x * menu);
    float dE = (ext - v) * large;                              // distances aux deux lèvres, en mètres, positives dedans
    float dI = (v - inn) * large;
    float dedans = vfx_lisse(-.007, .009, dI) * vfx_lisse(-.006, .006, dE) * step(.004, gueule);
    // L'envers, vu de biais, dans le plan de la coupe.
    float a = A.z + A.w * s;
    float2 p = float2(cos(a), sin(a)) * (A.y - large * (1. - v));
    float3 fond = vfx_envers(p, vue.xy / max(abs(vue.z), .34), coeur, teinte, encre, age, graine, VFX_PASSE(bruits));
    fond += teinte * (exp(-max(dE, 0.) * 15.) * .55 + exp(-max(dI, 0.) * 22.) * .30) * min(C.w, 1.4);
    // Le souffle blanc de la coupe : des fibres étirées dans le sens de la lame, qui s'éteignent en deux ou trois images.
    float f1 = VFX_LIRE(bruits, float2(m * .16 + graine, v * .62 + graine * 3.)).b;
    float f2 = VFX_LIRE(bruits, float2(m * .42 - age * .9 + graine, v * 1.7)).b;
    float souffle = saturate(C.w - .5) * exp(-max(dE, 0.) * 2.6) * (.10 + 2.6 * f1 * f1 * (.35 + f2)) * vfx_lisse(0., .5, uv.x);
    fond += lerp(teinte, coeur, saturate(souffle * 1.1)) * souffle * 2.2;
    // Fils qui tiennent encore les deux bords ; chacun casse quand la gueule s'ouvre trop pour lui.
    float k = m * max(D.y, .01);
    float3 hk = vfx_h3(floor(k) * 1.31 + graine * 71.);
    float dx = abs(frac(k) - .5 - (v - .5) * (hk.x - .5) * 1.3) / max(D.y, .01);
    float tendu = vfx_lisse(hk.y * 1.05 + .14, hk.y * 1.05 + .04, gueule);
    float bout = exp(-min(max(dI, 0.), max(dE, 0.)) * 19.);
    float fil = exp(-dx * dx * 30000.) * lerp(bout * .8, 1., tendu) * dedans * step(.02, D.y);
    // Les lèvres.
    float front = exp(-abs(uv.x - (C.y * 1.35 - .17)) * 15.) * step(.004, C.y) * step(C.y, .995);
    float vif = lerp(.30, 1., uv.x) * lerp(D.z, 1., ferme) + front * 1.4;
    float ep = .005 + .014 * ventre;
    float levre = (exp(-dE * dE / (ep * ep)) * 1.6 + exp(-abs(dE) * 24.) * .50) * vif;
    float autre = (exp(-dI * dI / (.0045 * .0045)) * .75 + exp(-abs(dI) * 40.) * .22) * vif * step(.004, gueule) * (.7 + menu);
    // Au-delà de la lèvre, l'étoffe s'effiloche : des fils inégaux sortent en retard, le vent de la lame les couche, un sur six s'en va.
    float hors = max(-dI, 0.);
    float couche = hors * (1.1 + 1.7 * dent) + hors * hors * (menu * 26. + 3.);
    float fm = fwidth(m);
    float fils = 0.;
    for (int j = 0; j < 2; j++) {
        float g = float(j);
        float n = (m - couche * (1. - 1.5 * g)) * lerp(27., 15., g) + (menu + dent) * 5. + g * 31.;
        float3 hf = vfx_h3(floor(n) * 1.7 + graine * 41. + g * 7.);
        float sorti = vfx_lisse(.02 + .13 * hf.y, .11 + .15 * hf.y, age);
        float parti = step(.84, hf.z) * vfx_lisse(.16, .55, age) * .26;
        float bout_f = (.016 + .27 * pow(hf.x, 3.)) * D.x * sorti * saturate(gueule * 3.);
        float ici = hors - parti;
        fils += vfx_brin((frac(n) - .5 - (hf.y - .5) * .5) / lerp(27., 15., g), .0021, fm) * step(-.0005, ici) * vfx_lisse(bout_f, bout_f * .45, ici) * step(.004, bout_f) * (1. - parti * 3.2);
    }
    fils *= step(dI, 0.) * step(.004, gueule) * (.45 + .75 * vif);
    float halo = exp(-max(-dE, 0.) * 13.) * step(dE, 0.) * .22 * vif;
    float marge = vfx_lisse(0., .05, uv.x) * vfx_lisse(1., .985, uv.x) * vfx_lisse(1., .95, v) * vfx_lisse(0., .05, v);
    float e = (levre + autre + fils + halo + fil * (.45 + .8 * tendu + front)) * marge;
    float3 c = vfx_teinte(e, encre, teinte, coeur) * e * C.z + fond * dedans * marge;
    return float4(c, saturate(max(dedans * D.w, saturate(levre + fil * .5) * .55)) * marge);
}

// Coupe de hache : la terre vue en tranche. Des couches de roche suivent le tranchant, à épaisseur constante : les plus basses
// s'arrêtent d'elles-mêmes quand la bande se resserre. Un filet de braise dort dans leurs joints ; puis la roche se rompt en
// blocs, de la queue vers la tête. A et B : ceux de l'arc.
// C : écart entre les couches 0..1, usure 0..1, éclat du tranchant, braise des joints. D : épaisseur d'une couche en mètres,
// cassure, part cachée, clarté.
float4 matiere_strate(float2 uv, float4 A, float4 B, float4 C, float4 D, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(strates), VFX_TEX(bruits)) {
    float s = lerp(B.x, B.y, uv.x);
    float m = s * abs(A.w) * A.y;                             // place le long de l'arc, en mètres
    float large = max((A.y - A.x) * vfx_ventre(uv.x), .004);
    float w = (1. - uv.y) * large;                            // distance au tranchant, en mètres
    float pas = max(D.x, .02);
    float pli = VFX_LIRE(bruits, float2(m * .16 + graine, graine * 1.9)).r - .5;
    float y = w / pas + pli * .9 * vfx_lisse(0., 1.2, w / pas);
    float i = floor(y + .5);                                  // joint le plus proche, puis la couche où l'on est
    float joint = i + (vfx_h1(i * 3.7 + graine * 29.) - .5) * .62 * step(.5, i);
    float dedans = step(joint, y);
    i = i - 1. + dedans;
    float haut = i + (vfx_h1(i * 3.7 + graine * 29.) - .5) * .62 * step(.5, i);
    float bas_ = i + 1. + (vfx_h1((i + 1.) * 3.7 + graine * 29.) - .5) * .62;
    float3 h = vfx_h3(i * 2.31 + graine * 17.);
    float grain = VFX_LIRE(bruits, float2(m * 1.3 + h.x, w * 1.3)).g - .3;
    float dh = max((y - haut) * pas + grain * .012, 0.);      // distances aux deux joints, en mètres
    float db = max((bas_ - y) * pas + grain * .012, 0.);
    // Blocs : chaque couche se rompt en travers, à son propre pas ; chaque bloc s'en va à son tour.
    float k = m * lerp(1.6, 4.2, h.y) + h.z * 7. + (y - haut) * (h.x - .5) * .5;
    float3 q = vfx_h3(floor(k) * 1.37 + i * 9.1 + graine * 31.);
    float cote = (.5 - abs(frac(k) - .5)) / lerp(1.6, 4.2, h.y);
    float ici = saturate(uv.x * .72 + (1. - uv.y) * .10 + q.x * .20);
    float use = saturate((C.y * 1.30 - ici) * 3.2);
    float jeu = C.x * lerp(.10, .34, h.z) * pas + use * .12;  // les blocs rétrécissent, donc s'écartent
    float net = max(fwidth(w), .0016);
    float plein = vfx_lisse(jeu * .5 - net, jeu * .5 + net, min(dh, db)) * vfx_lisse(jeu * D.y * .5 - net, jeu * D.y * .5 + net, cote);
    plein = plein * step(use, .999);
    // Roche : une tranche vraie par couche, plus claire vers le dessus du bloc.
    float4 roc = VFX_LIRE(strates, float2(m * 1.25 + h.x * 7., w * 1.25 + h.y));
    float jour = saturate(.60 - (roc.b - .5) * 2.2 + (roc.g - .5) * 1.2) * lerp(.55, 1.25, exp(-dh * 26.));
    float3 roche = vfx_roche(.14 + .56 * lerp(roc.r, h.x, .36), float3(.27, .245, .222), float3(.026, .023, .022)) * jour * D.w;
    // Braise : au fond des joints, vive près de la tête, mourante à la queue.
    float vif = pow(saturate(uv.x), 2.4);
    float fort = lerp(.12, 1.25, step(.62, vfx_h1(i * 5.1 + step(db, dh) + graine * 13.)));
    float dj = min(dh, db);
    float e = (exp(-dj * dj / .000040) * .85 + exp(-dj * 42.) * .34) * fort * C.w * lerp(.20, 1.1, vif) * (1. - use);
    float fil = (exp(-w * w / .00070) * 1.5 + exp(-w * 15.) * .40) * C.z * lerp(.12, 1., pow(saturate(uv.x), 1.5));
    float bouts = vfx_lisse(0., .04, uv.x) * vfx_lisse(1., .988, uv.x) * vfx_lisse(0., .010, w) * vfx_lisse(large, large - .02, w);
    float3 c = roche * plein + vfx_braise(e, teinte, coeur) * e * 1.5 + vfx_braise(fil * .8, teinte, coeur) * fil * 1.6;
    return float4(c, saturate(max(plein * D.z, saturate(e + fil) * .45))) * bouts;
}

// Balafre : la même entaille, droite et tournée vers l'œil, pour marquer un corps ou l'air. uv.x la suit, uv.y la traverse.
// C : ouverture 0..1, éclat, usure, effilochage.
float4 matiere_balafre(float2 uv, float4 C, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float x = uv.x;
    float v = uv.y * 2. - 1.;
    float fuseau = saturate(pow(saturate(x), .85) * pow(saturate(1. - x), .60) * 2.62);
    float4 b = VFX_LIRE(bruits, float2(x * .8 + graine, graine * 2.3));
    float4 g = VFX_LIRE(bruits, float2(x * 3.1 + graine, v * .10 + graine));
    float n = x * 30. + (g.r - .5) * 11.;                      // effilochage : inégal, jamais un peigne
    float pique = pow(vfx_h1(floor(n) * 1.7 + graine * 41. + step(0., v) * 13.), 4.) * saturate(1. - abs(frac(n) - .5) * 2.3);
    float demi = .46 * fuseau * C.x * (.80 + .40 * b.r) + C.w * .20 * pique * fuseau * C.x;
    float d = abs(v) - demi;
    float dedans = vfx_lisse(.03, -.03, d) * step(.004, C.x);
    float levre = (exp(-d * d * 1500.) * 1.5 + exp(-abs(d) * 17.) * .30) * fuseau;
    float halo = exp(-max(d, 0.) * 6.5) * step(0., d) * .20 * fuseau;
    float garde = .5 * g.r + .3 * b.r + .2 * fuseau;
    float reste = vfx_lisse(C.z * 1.1 - .08, C.z * 1.1 + .02, garde);
    float marge = vfx_lisse(1., .72, abs(v)) * vfx_lisse(0., .02, x) * vfx_lisse(1., .98, x);
    float3 fond = encre * .06 + teinte * (.55 * pow(g.b, 4.) + .10 * exp(d * 9.));
    fond += lerp(teinte, coeur, .8) * saturate(C.y * .12 - .4) * exp(-abs(v) * 5.) * 2.;
    float e = (levre + halo) * reste * marge;
    float3 c = vfx_teinte(e, encre, teinte, coeur) * e * C.y + fond * dedans * reste * marge;
    return float4(c, saturate(max(dedans * .97, levre * .5)) * reste * marge);
}

// Plaie : une déchirure droite dans le sol, le long de X. demi : demi-tailles de la plaque, en mètres ; vue : direction de
// l'oeil. C : ouverture 0..1, part recousue 0..1 (de -X vers +X), éclat des lèvres, chaleur. D : effilochage, demi-largeur
// en mètres, éclat de la cicatrice, suie.
float4 matiere_plaie(float2 uv, float2 demi, float4 C, float4 D, float3 vue, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float2 p = (uv * 2. - 1.) * demi;
    float x = uv.x * 2. - 1.;
    float4 b = VFX_LIRE(bruits, float2(p.x * .085 + graine, graine * 1.7));
    float4 g = VFX_LIRE(bruits, float2(p.x * .31 + graine * 2., graine * .7));
    float y = p.y - (b.r - .5) * .34 - (g.r - .5) * .12;       // la fente serpente
    float court = max(C.x, .001);                               // elle court du centre vers les deux bouts en s'ouvrant
    float fuseau = pow(saturate(1. - pow(abs(x) / court, 2.2)), .72);
    float zip = vfx_lisse(C.y * 1.16 - .16, C.y * 1.16, uv.x);  // 0 : recousu, 1 : encore ouvert
    float cote = step(0., y);
    float n = p.x * 9. + (g.r - .5) * 7. * (cote - .5);
    float3 h = vfx_h3(floor(n) * 1.7 + graine * 41. + cote * 97.);
    float pique = pow(h.x, 3.5) * saturate(1. - abs(frac(n) - .5) * 2.2);
    float creux = VFX_LIRE(bruits, float2(p.x * .10 + graine * 3., .61)).r;
    float large = D.y * fuseau * zip * C.x * (.55 + .9 * creux) + D.x * .34 * pique * fuseau * zip * C.x;
    float d = abs(y) - large;                                   // en mètres, négatif dans la plaie
    float dedans = vfx_lisse(.010, -.010, d) * step(.002, large);
    float2 fuite = vue.xy / max(abs(vue.z), .30);
    float3 fond = vfx_envers(p, fuite, coeur, teinte, encre, age, graine, VFX_PASSE(bruits));
    // Épaisseur de la dalle : la paroi du fond montre la pierre en tranche, éclairée d'en bas par l'envers.
    float paroi = abs(y - fuite.y * .11) - large;
    float bord = dedans * vfx_lisse(-.006, .012, paroi);
    float bas = saturate(-d / max(paroi - d, .001));            // 0 : arête du haut, 1 : pied de la paroi
    float lit = VFX_LIRE(bruits, float2(p.x * .55 + graine, bas * .16 + graine * 5.)).b;
    float3 pierre = lerp(float3(.030, .026, .027), float3(.215, .190, .172), .20 + .75 * lit) * (.55 + .6 * exp(-bas * 5.));
    fond = lerp(fond, pierre + teinte * bas * bas * (.10 + .42 * min(C.w, 1.8)), bord);
    fond += teinte * exp(-max(-d, 0.) * 13.) * .45 * min(C.w, 1.6) + lerp(teinte, coeur, .7) * saturate(C.w - .7) * exp(-abs(y) * 5.5) * (.15 + 2.6 * pow(VFX_LIRE(bruits, float2(p.x * .10 - sign(p.x) * age * 1.3 + graine, p.y * .8)).b, 1.6));
    float vit = step(.002, fuseau);
    float levre = (exp(-d * d * 5200.) * 1.5 + exp(-abs(d) * 26.) * .34) * vit * lerp(D.z, 1., zip) * (.55 + .9 * g.b);
    float halo = exp(-max(d, 0.) * 5.5) * step(0., d) * .16 * vit * zip * C.x;
    float front = exp(-abs(uv.x - (C.y * 1.16 - .08)) * 26.) * step(.004, C.y) * step(C.y, .996) * vit * exp(-abs(y) * 9.) * 1.3;
    float suie = exp(-max(d, 0.) * 5.) * D.w * saturate(fuseau * 2.) * (.45 + .7 * b.b);
    float marge = vfx_lisse(1., .93, abs(x)) * vfx_lisse(1., .85, abs(uv.y * 2. - 1.));
    float e = (levre + halo + front) * marge;
    float3 c = vfx_teinte(e, encre, teinte, coeur) * e * C.z + fond * dedans * marge;
    return float4(c, saturate(max(dedans * .97, suie * .60)) * marge);
}

// Aiguille de tailleur, vue de côté : chas en uv.x = 0, pointe en 1. Acier sombre aux reflets nets, liseré de la classe.
// C : chaleur 0..1 (blanche), usure (part du chas), reflet qui court 0..1, liseré.
float4 matiere_aiguille(float2 uv, float4 C, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float x = uv.x;
    float v = uv.y * 2. - 1.;
    float corps = .26 * sqrt(saturate(x * 60.)) * (1. + .55 * exp(-vfx_carre((x - .085) / .055))) * pow(saturate(1. - pow(saturate(x), 3.5)), .75);
    float d = abs(v) - corps;
    float plein = vfx_lisse(.05, -.05, d);
    float2 q = float2((x - .085) / .050, v / .17);
    float chas = vfx_lisse(.75, 1.15, length(q));
    float n = clamp(v / max(corps, .02), -1., 1.);
    float bombe = sqrt(max(1. - n * n, 0.));
    float acier = .10 + .26 * bombe + 1.7 * exp(-vfx_carre((n + .38) / .17)) + .5 * exp(-vfx_carre((n - .55) / .13));
    acier *= .8 + .4 * VFX_LIRE(bruits, float2(x * .7 + graine, .4)).r;
    float glisse = exp(-abs(x - C.z * 1.5 + .25) * 13.);
    float lis = exp(-abs(d) * 20.) * C.w;
    float halo = exp(-max(d, 0.) * 7.5) * C.w * .20;
    float use = VFX_LIRE(bruits, float2(x * 1.7 + graine, v * .2)).r * .35 + x * .65;
    float reste = vfx_lisse(C.y * 1.1 - .05, C.y * 1.1 + .03, use);
    float brule = exp(-abs(use - C.y * 1.1) * 30.) * step(.01, C.y);
    float marge = vfx_lisse(1., .75, abs(v)) * vfx_lisse(0., .006, x);
    float3 metal = lerp(lerp(encre, float3(.62, .60, .66), .72) * acier, coeur * 3.2, saturate(C.x)) + coeur * glisse * 2.4;
    float3 c = metal * plein * chas + teinte * (lis * .80 + halo) + lerp(teinte, coeur, .6) * brule * plein * 2.;
    return float4(c * reste * marge, saturate(plein * chas * .97 + lis * .15) * reste * marge);
}

// Lambeau d'étoffe : bords déchirés qui rougeoient, trame visible, puis il se consume. reste : part de vie.
// D : braise des bords, clarté du tissu, déchiqueté, inutilisé.
float4 matiere_lambeau(float2 coin, float reste, float grain, float4 D, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(bruits)) {
    float2 q = float2(coin.x, coin.y * 2. - 1.);
    float4 b = VFX_LIRE(bruits, q * .16 + float2(grain * .173 + graine, grain * .091));
    float bord = max(abs(q.x), abs(q.y)) + (b.r - .5) * D.z * 1.4 + (b.g - .3) * D.z * .35;
    float use = vfx_lisse(.42, 0., reste);                      // il brûle du bord vers le centre
    float d = bord - lerp(.72, -.25, use);
    float plein = vfx_lisse(.03, -.03, d);
    float trame = .72 + .28 * sin(q.x * 38. + b.r * 5.) * sin(q.y * 38.);
    float feu = exp(-abs(d) * 17.) * (.35 + 1.6 * use) * D.x;
    float pli = .55 + .45 * sin(q.x * 2.3 + q.y * 1.9 + grain * 2.7);
    float3 c = lerp(encre, teinte, .16 + .20 * pli) * trame * D.y * pli * plein + lerp(teinte, coeur, saturate(feu * .5)) * feu * plein;
    return float4(c, plein * .97);
}

// Fil de suture : un cœur fin, un halo, des éclairs qui courent. C : halo, éclairs, vitesse, usure.
float4 matiere_fil(float2 uv, float4 C, float long_m, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float v = abs(uv.y * 2. - 1.);
    float brin = vfx_brin(v, .105, fwidth(uv.y) * 2.);
    float halo = exp(-v * 5.5) * C.x * (1. - v);
    float tour = uv.x * max(long_m, .2) * 118. + (uv.y - .5) * 9.;
    float torsade = .84 + .16 * sin(tour) * saturate(1.6 - fwidth(tour));
    float court = pow(VFX_LIRE(bruits, float2(uv.x * .7 - age * C.z, graine)).b, 5.) * C.y;
    float bouts = vfx_lisse(0., .03, uv.x) * vfx_lisse(1., .97, uv.x);
    float reste = vfx_lisse(C.w - .06, C.w + .02, VFX_LIRE(bruits, float2(uv.x * 2.3 + graine, .37)).r);
    float e = (brin * torsade * (1. + court * 2.) + halo * (.35 + court)) * bouts * reste;
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e * (1.2 + court), saturate(brin * .5) * bouts * reste);
}

// Points de couture le long d'une bande. C : nombre de points, part cousue 0..1, tension 0..1, usure.
// D : largeur d'un point (part de la bande), épaisseur, bande qui casse 0..1, inutilisé.
float4 matiere_couture(float2 uv, float4 C, float4 D, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(bruits)) {
    float n = C.x;
    float s = uv.x * n;
    float i = floor(s);
    float2 q = float2(frac(s) - .5, (uv.y - .5) * 2.);
    float3 h = vfx_h3(i + graine * 37.);
    float pousse = vfx_rampe(0., 1.6, C.y * (n + 1.6) - i); // chaque point sort après le précédent
    float saut = 1. + .7 * sin(min(pousse * 4.2, 3.1416)) * step(pousse, .999);
    float demi = D.x * lerp(1., .42, C.z) * lerp(.75, 1.2, h.x) * vfx_lisse(0., .45, pousse) * saut;
    float biais = lerp(.55, .22, C.z) * (h.y > .13 ? 1. : -1.);
    float x = q.x - q.y * biais * .5;
    float ep = D.y * lerp(1., 1.6, saturate(1. - abs(q.y) / max(demi, .01)));
    float point = vfx_lisse(ep * 1.8, ep * .4, abs(x)) * vfx_lisse(demi, demi * .72, abs(q.y));
    float halo = exp(-abs(x) / max(D.y, .004) * .55) * vfx_lisse(demi * 1.35, 0., abs(q.y)) * .22;
    float brin = exp(-q.y * q.y * 1600.) * step(uv.x * (n + 1.6) / n, C.y * (n + 1.6) / n) * .8;
    float neuf = vfx_lisse(1., .1, pousse) * 1.1;
    float ronge = VFX_LIRE(bruits, float2(uv.x * 3. + graine, uv.y * .5)).r;
    float reste = vfx_lisse(C.w - .05, C.w + .05, ronge * .9 + .05) * step(h.z * .98 + .02, 1.02 - D.z);
    float e = (point * (1. + neuf) + halo * (1. + neuf) + brin) * step(.001, pousse) * reste;
    float3 c = vfx_teinte(e * .9, encre, teinte, coeur);
    return float4(c * e, saturate(point * .55) * reste * step(.001, pousse));
}

// Onde au sol, volontairement inégale : des lambeaux d'anneau, jamais un cercle parfait.
// C : rayon (part du demi-côté), épaisseur, usure, pas des lambeaux.
float4 matiere_onde(float2 uv, float4 C, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(bruits)) {
    float2 p = uv * 2. - 1.;
    float r = length(p);
    float a = atan2(p.y, p.x) / 6.2831853 + .5;
    float ride = VFX_LIRE(bruits, float2(a * 2., graine)).r - .5;
    float fibre = VFX_LIRE(bruits, float2(r * .7 - C.x * .5 + graine, a * C.w)).b;
    float d = r - C.x * (1. + ride * .16);
    float front = vfx_lisse(C.y * .22, 0., d) * exp(-max(-d, 0.) / max(C.y, .001) * 2.4);
    float filet = exp(-abs(d) / max(C.y, .001) * 13.);
    float garde = .62 * fibre + .38 * VFX_LIRE(bruits, float2(a * 4. + graine, r * .8)).r;
    float reste = vfx_lisse(C.z - .05, C.z + .10, garde);
    float e = (front * lerp(.15, .9, fibre) + filet * .9) * reste * vfx_lisse(1., .93, r);
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e * 1.3, saturate(e * .35));
}

// Faille au sol. motif : fissure.png. C : ouverture 0..1, chaleur, part recousue le long de U, trace noire.
// vue : direction de l'œil dans le plan (xy) et sa hauteur (z), pour creuser la fente.
float4 matiere_faille(float2 uv, float4 C, float3 vue, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(motif), VFX_TEX(bruits)) {
    float4 m = VFX_LIRE(motif, uv);
    float bord = .06;
    float marge = vfx_lisse(0., bord, min(min(uv.x, 1. - uv.x), min(uv.y, 1. - uv.y)));
    float gagne = vfx_lisse(C.x * 1.15, C.x * 1.15 - .22, m.g);
    float zip = vfx_lisse(C.z * 1.2 - .02, C.z * 1.2 - .16, uv.x);
    float reste = 1. - zip;
    float large = .016 * gagne * reste;
    float d = (m.r - .5) * .2;
    float dedans = vfx_lisse(.0030, -.0012, d - large);
    // Trois étages de pierre sous le sol, vus de biais : la fente a une vraie profondeur.
    float2 fuite = vue.xy / max(vue.z, .22);
    float d1 = (VFX_LIRE(motif, uv - fuite * .008).r - .5) * .2;
    float d2 = (VFX_LIRE(motif, uv - fuite * .018).r - .5) * .2;
    float e1 = vfx_lisse(.002, -.002, d1 - large);
    float e2 = vfx_lisse(.002, -.003, d2 - large * .9);
    float feu = VFX_LIRE(bruits, uv * 2.3 + float2(graine, -C.y * .05)).r;
    float chaud = dedans * (.10 + .32 * e1 + .95 * e2 * lerp(.6, 1.4, feu)) * C.y;
    float levre = exp(-abs(d - large) * 300.) * gagne * reste * C.y * .9;
    float lueur = exp(-max(d - large, 0.) * 62.) * gagne * reste * C.y * .22;
    float cicatrice = exp(-abs(d) * 520.) * zip * gagne * C.y * .55;
    float e = (chaud + levre + lueur + cicatrice) * marge;
    float suie = exp(-max(d, 0.) * 15.) * vfx_lisse(.0, .5, gagne) * C.w * marge;
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e * e * 2.2 + c * e * .55, saturate(max(dedans * .96, suie * .55 * lerp(.6, 1., feu))) * marge * step(.001, gagne));
}

// Sol (ou air) fendu depuis un point, le long des joints de dalles.png : les mêmes dalles que « effondrement » fera tomber.
// Les fentes naissent au centre, s'amincissent vers le bord, et s'interrompent. A.xy : demi-côtés en mètres.
// C : rayon atteint 0..1, chaleur, demi-largeur d'une fente en mètres, suie. D : part des joints ouverts, dalles déboîtées 0..1.
float4 matiere_brisure(float2 uv, float2 demi, float4 C, float4 D, float3 vue, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(dalles), VFX_TEX(bruits)) {
    float2 p = uv * 2. - 1.;
    float r = length(p);
    float4 t = VFX_LIRE(dalles, uv);
    float metre = .08 * demi.x;
    float4 b = VFX_LIRE(bruits, uv * 1.35 + graine);
    float ouvre = vfx_lisse(D.x + .07, D.x - .07, b.r) * saturate((C.x * 1.25 - r) * 3.6);
    float large = C.z * ouvre * lerp(1.25, .22, saturate(r * 1.05)) * lerp(.6, 1.4, b.b);
    float d = t.r * metre;
    float net = max(fwidth(d), .0015);
    float dedans = vfx_lisse(large + net, large - net, d) * step(.0004, large);
    float2 fuite = vue.xy / max(vue.z, .25) * large * 1.6 / (2. * demi); // la paroi, puis le fond, vus de biais
    float fond = vfx_lisse(large * 1.05, large * .55, VFX_LIRE(dalles, uv - fuite).r * metre);
    float braise = VFX_LIRE(bruits, uv * 3.1 + float2(graine, -C.y * .03)).r;
    float e = dedans * lerp(.10, .95, fond) * lerp(.45, 1.35, braise) * C.y;
    e += exp(-abs(d - large) / (net + .005)) * ouvre * C.y * .22 + exp(-d * 15.) * ouvre * C.y * .050 * (1. - dedans);
    float marge = vfx_lisse(1., .90, max(abs(p.x), abs(p.y)));
    float3 k = vfx_h3(t.g * 311. + graine * 5. + 3.);
    float2 centre = (t.ba - .5) * 2.;                         // du point au milieu de sa dalle
    float penche = dot(centre, (k.xy - .5) * 6.) * ouvre * D.y; // une dalle déboîtée est claire d'un côté, sombre de l'autre
    float suie = exp(-d * 10.) * ouvre * C.w * lerp(.5, 1., braise);
    float3 c = vfx_braise(e, teinte, coeur);
    float a = saturate(max(dedans * .97, max(suie * .6, saturate(-penche) * .45)));
    return float4(c * e * e * 1.5 + c * e * .5 + (teinte * .25 + .12) * saturate(penche) * .30 * (1. - dedans), a) * marge;
}

// Choc de pierre : l'air se fend comme un bloc. Une fente maîtresse le long de X, et des éclats en coin chassés autour d'elle,
// plus longs du côté où part le coup (+X). C : avance 0..1, demi-ouverture de la fente, éclat, usure 0..1.
// D : nombre d'éclats, élan 0..1, demi-longueur de la fente, roche 0..1 (0 : lumière seule).
float4 matiere_choc(float2 uv, float4 C, float4 D, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(bruits)) {
    float2 p = uv * 2. - 1.;
    float r = length(p);
    float n = max(D.x, 3.);
    float tour = atan2(p.y, p.x) / 6.2831853 + .5;            // 0,5 du côté de +X
    float k = tour * n + .28 * sin(tour * 18.849556 + graine * 40.);
    float i = floor(k);
    float f = frac(k) - .5;
    float3 h = vfx_h3(i * 1.71 + graine * 51.);
    float3 g = vfx_h3(i * 3.13 + graine * 23. + 7.);
    float vers = saturate(1. - abs((i + .5) / n - .5) * 2.);  // 1 dans le sens du coup
    float portee = lerp(.40, .92, h.x) * lerp(1., .42 + .62 * vers * vers, D.y);
    float tete = portee * (1. - pow(1. - saturate(C.x), 3.));
    float pied = tete * lerp(.18, .74, saturate(C.x * 1.25 + h.y * .25 - .12));
    float x = saturate((r - pied) / max(tete - pied, .001));
    float demi = lerp(.34, .10, h.z) * (1. - x) * vfx_lisse(0., .16, x) * 6.2831853 / n * r; // coin : large au pied, pointu en tête
    float d = abs(f - (g.x - .5) * .3 * (1. - x)) * 6.2831853 / n * r - demi;
    float net = max(fwidth(r), .0025);
    float mort = step(g.y * .8 + .1, C.w);
    float eclat = vfx_lisse(net, -net, d) * step(pied, r) * step(r, tete) * (1. - mort);
    float face = step(0., f);                                 // deux facettes : une au jour, une à l'ombre
    float bord = exp(-max(-d, 0.) * lerp(95., 46., D.w)) * eclat;
    // La fente : une ligne brisée, jamais courbe, et trois rameaux qui s'en écartent comme dans un bloc qui cède.
    float u = p.x * 6.5 + graine * 9.;
    float u2 = p.x * 21. + graine * 31.;
    float brise = (lerp(vfx_h1(floor(u)), vfx_h1(floor(u) + 1.), frac(u)) - .5) * .20 + (lerp(vfx_h1(floor(u2)), vfx_h1(floor(u2) + 1.), frac(u2)) - .5) * .045;
    float fuseau = saturate(1. - abs(p.x - .10 * D.y) / max(D.z, .01));
    float demie = C.y * pow(fuseau, .65) * (.40 + .8 * lerp(vfx_h1(floor(u) + 3.), vfx_h1(floor(u) + 4.), frac(u)));
    float df = abs(p.y - brise * lerp(.35, 1., fuseau)) - demie;
    for (int j = 0; j < 3; j++) {
        float3 w = vfx_h3(float(j) * 5.7 + graine * 77.);
        float2 dir = float2(lerp(.35, .80, w.y), j == 1 ? -.75 : .75);
        float2 b = p - float2((w.x - .5) * 1.1 * D.z, 0.);
        float v = dot(b, dir) / dot(dir, dir);
        float bout = lerp(.22, .52, w.z) * saturate(C.x * 1.6);
        float zig = (lerp(vfx_h1(floor(v * 11.) + w.x * 40.), vfx_h1(floor(v * 11.) + 1. + w.x * 40.), frac(v * 11.)) - .5) * .07;
        float large = C.y * .42 * saturate(1. - v / bout);
        df = min(df, v > 0. && v < bout ? abs(dot(b, float2(-dir.y, dir.x)) + zig * saturate(v * 9.)) - large : 1.);
    }
    fuseau = max(fuseau, .5 * step(df, .06));
    float fente = vfx_lisse(net, -net, df) * step(.0005, C.y);
    float levre = exp(-abs(df) * 34.) * vfx_lisse(0., .1, fuseau) * step(.0005, C.y);
    float vif = C.z * (1. - C.w);
    float creux = .03 + .30 * (1. - x) * (1. - x) * (1. - x);   // de la lumière prise dans un éclat : vive à la cassure, vide à la pointe
    float e = (fente * 1.25 + levre * .42 + bord * lerp(.55, .40, D.w)) * vif + eclat * (1. - D.w) * vif * creux;
    float3 roche = lerp(encre, float3(.42, .37, .31), lerp(.18, .95, face) * (.55 + .45 * h.y)) * eclat * D.w;
    float lointain = vfx_lisse(1., .90, r);
    return float4(roche + vfx_braise(e * .55, teinte, coeur) * e, saturate(max(eclat * D.w * .96, max(fente, levre * .4) * (1. - C.w)))) * lointain;
}

// Lueur ronde avec un trait fin. C : dureté, longueur du trait, épaisseur du trait, nombre de branches (0, 1 ou 2).
float4 matiere_lueur(float2 uv, float4 C, float3 coeur, float3 teinte, float3 encre) {
    float2 p = uv * 2. - 1.;
    float r = length(p);
    float rond = exp(-r * C.x) - exp(-C.x);
    float2 q = abs(p);
    float t1 = exp(-q.y / max(C.z, .0005)) * exp(-q.x * C.y) * step(.5, C.w);
    float t2 = exp(-q.x / max(C.z, .0005)) * exp(-q.y * C.y) * step(1.5, C.w);
    float e = (max(rond, 0.) + t1 + t2) * vfx_lisse(1., .75, r);
    float3 c = vfx_teinte(e * 1.1, encre, teinte, coeur);
    return float4(c * e * e * 1.4 + c * e * .25, 0.);
}

// Étincelle : tête vive, traîne qui refroidit. reste : part de vie, 1 au départ.
float4 matiere_etincelle(float2 coin, float reste, float3 coeur, float3 teinte, float3 encre) {
    float trait = exp(-coin.x * coin.x * 5.) * vfx_lisse(0., .25, coin.y) * lerp(.2, 1., coin.y * coin.y) * vfx_lisse(1., .94, coin.y);
    float e = trait * (.35 + 1.3 * reste);
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e * 1.6, 0.);
}

// Fumée éclairée dans six directions. lum_a : lumière reçue de droite, du haut et de face ; lum_b : gauche, bas, derrière.
// C : opacité, chaleur au cœur, douceur, inutilisé. uv : place dans la planche ; mele : passage à l'image suivante.
float4 matiere_fumee(float2 uv0, float2 uv1, float mele, float4 C, float3 droite, float3 haut, float3 face, float3 gauche, float3 bas, float3 dos,
                     float3 teinte, float u, VFX_TEX(fumee_a), VFX_TEX(fumee_b)) {
    float4 a = lerp(VFX_LIRE(fumee_a, uv0), VFX_LIRE(fumee_a, uv1), mele);
    float4 b = lerp(VFX_LIRE(fumee_b, uv0), VFX_LIRE(fumee_b, uv1), mele);
    float3 l = droite * a.r + haut * a.g + face * a.b + gauche * b.r + bas * b.g + dos * b.b;
    float fin = vfx_lisse(1., .35, u);
    float o = saturate(a.a * C.x * fin * vfx_lisse(0., .04, u));
    float3 braise = teinte * C.y * pow(saturate(a.a), 3.) * (1. - a.g) * vfx_lisse(.35, 0., u);
    return float4((l + braise) * o, o);
}

// Zone dangereuse au sol. demi : demi-côtés de la plaque, en mètres. C : motif (0 disque, 1 cône, 2 ligne, 3 couronne),
// mesure (ouverture du cône en radians, ou part vide de la couronne), avance 0..1 (1 = le coup tombe), âge.
// D : épaisseur du bord (m), pas des hachures (m), 1 si la zone vient d'un allié, 1 si le joueur a choisi le contraste.
// Le bord est mordu comme une feuille de pierre : on le reconnaît même sans voir les couleurs.
float4 matiere_danger(float2 uv, float2 demi, float4 C, float4 D, float3 coeur, float3 teinte, float3 encre, float graine, VFX_TEX(bruits)) {
    float2 p = (uv * 2. - 1.) * demi;
    float r = length(p);
    float R = demi.x;
    float d = r - R;
    float rang = r / max(R, .01);
    if (C.x > .5 && C.x < 1.5) { // cône : l'œil de la plaque est la pointe
        float a = abs(atan2(p.y, p.x)) - C.y * .5;
        d = max(r - R, a > 0. ? r * sin(min(a, 1.5)) : -r * sin(min(-a, 1.5)));
        if (a > 1.5) { d = r; }
    }
    if (C.x > 1.5 && C.x < 2.5) { d = max(abs(p.x) - demi.x, abs(p.y) - demi.y); rang = p.x / max(demi.x, .01) * .5 + .5; }
    if (C.x > 2.5) { d = max(r - R, R * C.y - r); rang = saturate((r / max(R, .01) - C.y) / max(1. - C.y, .01)); }
    float4 b = VFX_LIRE(bruits, p * .21 + graine);
    float mord = (b.r - .5) * .16 + (VFX_LIRE(bruits, p * .77 + graine).g - .5) * .07;
    float e = D.x * lerp(1., 1.8, D.w);
    float dedans = vfx_lisse(.015, -.015, d);
    float bord = dedans * vfx_lisse(-e * 1.25, -e * .75, d + mord * e * 1.2);
    float contour = vfx_lisse(.07, .0, abs(d + .01)) * .9;
    // hachures à 45° qui marchent vers le bord
    float h = frac((p.x + p.y) / max(D.y, .02) * .7071 - C.w * .55);
    float hachure = vfx_lisse(.0, .06, h) * vfx_lisse(lerp(.36, .52, D.w), lerp(.30, .46, D.w), h) * dedans * lerp(.55, 1., b.b);
    float rempli = vfx_lisse(C.z + .004, C.z - .02, rang) * dedans;
    float front = exp(-abs(rang - C.z) * R * 7.) * dedans * step(.01, C.z);
    float pointille = step(.42, frac(atan2(p.y, p.x) * R * .9 + C.w * .4)) * vfx_lisse(.055, .02, abs(d + .05));
    float allie = D.z;
    float urgence = vfx_lisse(.72, 1., C.z);
    float lum = lerp(bord * (.95 + urgence * .9) + hachure * (.16 + .34 * rempli) + front * (.9 + urgence) + contour * .25, pointille * .55, allie);
    float cache = lerp(saturate(bord * .85 + hachure * .30 + contour * .8 + dedans * (.13 + .20 * rempli)), pointille * .35, allie);
    float3 c = lerp(teinte, coeur, saturate(front * .8 + urgence * bord * .6));
    c = lerp(c, float3(1., 1., 1.), D.w * bord);
    return float4(c * lum, cache * lerp(1., 1.15, D.w));
}

// Écriture inconnue, tracée signe après signe puis rayée d'un trait ; l'encre s'envole ensuite. uv.x suit la ligne.
// C : signes, tracé 0..1, rature 0..1, usure. D : alphabet, épaisseur, penché, lignes.
float4 matiere_nom(float2 uv, float4 C, float4 D, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float lignes = max(D.w, 1.);
    float l = floor(uv.y * lignes);
    float2 q = float2(uv.x * C.x + l * .37, frac(uv.y * lignes));
    float i = floor(q.x);
    float2 p = float2(frac(q.x), q.y);
    p.x += (p.y - .5) * D.z;
    float rang = (uv.x + l) / lignes; // la main écrit ligne après ligne
    float plume = C.y * 1.06 * C.x * lignes - (i + l * C.x);
    float n = i + l * 31. + D.x * 53.;
    float trou = step(.86, vfx_h1(n * 3.3)); // espaces entre les mots
    float dmin = 9.;
    float2 avant = float2(.24 + .5 * vfx_h1(n * 1.9), .16 + .2 * vfx_h1(n * 2.7));
    for (int k = 0; k < 5; k++) { // quatre à cinq traits par signe, chacun part du précédent ou reprend plus loin
        float3 h = vfx_h3(n * 7.7 + float(k) * 3.1);
        float2 suite = float2(.16 + .68 * floor(h.x * 3.) * .5, .14 + .72 * floor(h.y * 4.) / 3.);
        suite.x += (vfx_h1(n + float(k)) - .5) * .12;
        float pose = saturate(plume * 5. - float(k));
        if (pose > 0. && h.z < .90) dmin = min(dmin, vfx_trait(p, avant, lerp(avant, suite, pose)));
        avant = h.z > .70 ? float2(suite.y, suite.x) : suite;
    }
    float4 b = VFX_LIRE(bruits, float2(uv.x * 1.3 + graine, uv.y * .7));
    float plein = D.y * lerp(.55, 1.35, b.b);
    float signe = vfx_lisse(plein + .035, plein - .02, dmin) * (1. - trou);
    float halo = exp(-dmin * 11.) * .35 * (1. - trou);
    float neuf = exp(-max(plume - 1., 0.) * .55);
    // la rature : un trait large et sec, plus haut au départ
    float yr = .54 + (uv.x - .5) * -.16 + (b.r - .5) * .05;
    float tranche = vfx_lisse(.085, .045, abs(uv.y - yr) + (b.b - .5) * .05) * step(uv.x, C.z * 1.04) * step(.001, C.z);
    float tete = exp(-abs(uv.x - C.z * 1.04) * 34.) * exp(-abs(uv.y - yr) * 13.) * step(.001, C.z) * step(C.z, .97);
    float usure = C.w * 1.15;
    float reste = vfx_lisse(usure - .12, usure + .03, VFX_LIRE(bruits, float2(uv.x * 2.1 - age * .12, uv.y * .8 + age * .30) + graine).r * .85 + .08);
    float barre = step(uv.x, C.z) * step(.001, C.z);
    float lum = (signe * lerp(.85 + neuf * 1.6, .22, barre) + halo * lerp(1., .25, barre)) * reste + tranche * 1.5 * reste + tete * 3.;
    float marge = vfx_lisse(0., .02, uv.x) * vfx_lisse(1., .98, uv.x);
    float3 c = vfx_teinte(lum * .8, encre, teinte, coeur);
    return float4(c * lum * marge, saturate((signe * .85 + tranche) * reste) * marge);
}

// Nervures qui poussent depuis le centre, comme la sève dans une feuille. motif : nervure.png (r distance, g ordre de pousse).
// C : pousse 0..1, chaleur, usure, voile de feuille.
float4 matiere_nervure(float2 uv, float4 C, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(nervure), VFX_TEX(bruits)) {
    float4 m = VFX_LIRE(nervure, uv);
    float bout = C.x * 1.10;
    float gagne = vfx_lisse(bout, bout - .07, m.g);
    float d = m.r * .12;
    float gros = lerp(.0045, .0012, m.g) * gagne;
    float veine = vfx_lisse(gros + .0022, gros, d) * gagne;
    float halo = exp(-max(d - gros, 0.) * 130.) * gagne;
    float seve = pow(saturate(sin((m.g * 9. - age * 1.7) * 6.2831853) * .5 + .5), 10.); // la sève bat vers les bords
    float tete = exp(-abs(m.g - bout + .035) * 60.) * step(C.x, .995);
    float4 b = VFX_LIRE(bruits, uv * 1.7 + graine);
    float feuille = gagne * C.w * (.35 + .65 * b.b) * vfx_lisse(1., .82, length(uv * 2. - 1.));
    float reste = vfx_lisse(C.z * 1.12 - .10, C.z * 1.12 + .02, b.r * .6 + (1. - m.g) * .4);
    float e = (veine * (.65 + 1.5 * seve + 2.2 * tete) + halo * (.16 + .30 * seve + .6 * tete) + feuille * .10) * C.y * reste;
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e, saturate(veine * .55 + feuille * .22) * reste);
}

// Voile de protection : un bord clair, des strates qui glissent et des mailles inégales. bord : 0 de face, 1 au contour.
// C : force du bord, force de la trame, usure, échelle. D : place du choc (uv), âge du choc, écho (décalage des répétitions).
float4 matiere_voile(float2 uv, float bord, float4 C, float4 D, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float2 q = float2(uv.x * 2., uv.y) * C.w;
    float4 b = VFX_LIRE(bruits, q * .55 + float2(graine, age * .03));
    float maille = vfx_lisse(.20, .02, VFX_LIRE(bruits, q * .42 + graine * 3.1 + float2(0., -age * .02)).g);
    float strate = pow(saturate(1. - abs(frac(uv.y * 5. * C.w + (b.r - .5) * 1.1 - age * .22) - .5) * 2.), 9.);
    float lisere = pow(saturate(bord), 2.6);
    float2 k = float2((frac(uv.x - D.x + .5) - .5) * 2., uv.y - D.y);
    float l = length(k);
    float onde = exp(-abs(l - D.z * 1.5) * 26.) * exp(-D.z * 4.5) + .55 * exp(-abs(l - D.z * 1.5 + D.w) * 30.) * exp(-D.z * 3.5);
    float reste = vfx_lisse(C.z * 1.1 - .09, C.z * 1.1 + .01, b.r * .75 + .15 + lisere * .1);
    float fil = vfx_lisse(C.z * 1.1 + .10, C.z * 1.1 + .01, b.r * .75 + .15) * step(.01, C.z);
    float e = (lisere * C.x + (maille * .55 + strate * .35) * C.y * (.25 + .75 * lisere) + onde * (1.2 + maille) + fil * .9) * reste;
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e, saturate(lisere * .22 + .03 * C.y) * reste);
}

// Courant : des traits de vent ou d'eau qui filent le long de uv.x. C : lignes, vitesse, finesse, usure.
// D : longueur d'un trait, fondu des bords, corps coloré, tête brillante.
float4 matiere_courant(float2 uv, float4 C, float4 D, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float4 b = VFX_LIRE(bruits, float2(uv.x * .6 - age * C.y * .3 + graine, uv.y * .5 + graine * 2.));
    float y = uv.y * C.x + (b.r - .5) * .9;
    float i = floor(y);
    float v = abs(frac(y) - .5) * 2.;
    float3 h = vfx_h3(i + graine * 91.);
    float x = frac(uv.x * lerp(.6, 1.3, h.x) - age * C.y * lerp(.7, 1.4, h.y) + h.z);
    float corps = vfx_lisse(1. - D.x, 1., x) * vfx_lisse(1., .985, x);
    float gros = lerp(.25, 1., x) * lerp(.45, 1., h.z);
    float ligne = exp(-vfx_carre(v / max(C.z * gros, .01))) * corps;
    float tete = vfx_lisse(.94, .985, x) * corps * exp(-v * v * 9.) * D.w;
    float fond = pow(b.b, 2.) * D.z;
    float marge = vfx_lisse(0., D.y, uv.y) * vfx_lisse(1., 1. - D.y, uv.y) * vfx_lisse(0., .10, uv.x) * vfx_lisse(1., .93, uv.x);
    float reste = vfx_lisse(C.w * 1.1 - .08, C.w * 1.1 + .02, b.r * .7 + .3 * uv.x);
    float e = (ligne * (.55 + .6 * x) + tete * 1.6 + fond * .35) * marge * reste;
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e, saturate(ligne * .25 + fond * .18) * marge * reste);
}

// Eau dressée : corps translucide, veines d'écume qui montent, lèvre blanche. bord : bord vu de biais.
// C : écume, opacité, usure, vitesse.
float4 matiere_eau(float2 uv, float bord, float4 C, float3 coeur, float3 teinte, float3 encre, float age, float graine, VFX_TEX(bruits)) {
    float2 q = float2(uv.x * 2.2 + graine, uv.y * .8 - age * C.w);
    float4 b = VFX_LIRE(bruits, q);
    float maille = vfx_lisse(.24, .03, VFX_LIRE(bruits, float2(uv.x * 2.6 - graine, uv.y * 1.1 - age * C.w * 1.4)).g);
    float levre = vfx_lisse(.62, .98, uv.y + (b.r - .5) * .38);
    float veine = maille * vfx_lisse(.05, .55, uv.y) * lerp(.35, 1., b.b);
    float pied = vfx_lisse(.12, .0, uv.y) * vfx_lisse(.35, .75, b.r);
    float ecume = saturate((levre * 1.15 + veine * .75 + pied * .8) * C.x);
    float marge = vfx_lisse(0., .05, uv.x) * vfx_lisse(1., .95, uv.x) * vfx_lisse(0., .04, uv.y);
    float reste = vfx_lisse(C.z * 1.12 - .10, C.z * 1.12 + .02, b.r * .7 + uv.y * .3);
    float3 corps = lerp(encre, teinte, .25 + .55 * uv.y + .35 * bord) * (.30 + .9 * uv.y * uv.y + .7 * pow(saturate(bord), 2.));
    float3 c = lerp(corps, coeur * 1.15, ecume);
    float a = saturate(lerp(C.y * (.55 + .45 * bord), 1., ecume)) * marge * reste;
    return float4(c * a, a * .96);
}

// Foudre : un cœur blanc très fin dans une gaine colorée qui tremble. C : halo, tremblement, usure, inutilisé.
float4 matiere_foudre(float2 uv, float4 C, float3 coeur, float3 teinte, float3 encre, float age, float graine) {
    float v = abs(uv.y * 2. - 1.);
    float tirage = floor(age * 20.);
    float nerf = lerp(1., .45 + .9 * vfx_h1(floor(uv.x * 9.) + tirage * 7. + graine * 31.), C.y);
    float brin = exp(-v * v * 110.);
    float gaine = exp(-v * 7.) * (1. - v) * C.x;
    float bouts = vfx_lisse(0., .015, uv.x) * lerp(1., .35, uv.x);
    float reste = step(C.z, .999) * vfx_lisse(C.z - .1, C.z, vfx_h1(floor(uv.x * 14.) + graine * 77.) + .001);
    float e = (brin * 1.7 + gaine) * nerf * bouts * reste;
    float3 c = vfx_teinte(e, encre, teinte, coeur);
    return float4(c * e * 1.25, 0.);
}

// Goutte lourde, avec son reflet. reste : part de vie.
float4 matiere_goutte(float2 coin, float reste, float3 coeur, float3 teinte, float3 encre) {
    float2 q = float2(coin.x, coin.y * 2. - 1.);
    float large = lerp(.45, .95, saturate(.5 - q.y * .5));
    float r = length(float2(q.x / large, q.y));
    float plein = vfx_lisse(1., .86, r);
    float reflet = exp(-length(q - float2(-.28, .30)) * 7.) * 1.7;
    float bord = vfx_lisse(.35, .95, r) * plein;
    float e = (.30 + bord * .55 + reflet) * plein * vfx_lisse(0., .15, reste);
    float3 c = lerp(vfx_teinte(e, encre, teinte, coeur), coeur, saturate(reflet));
    return float4(c * e, plein * .55 * vfx_lisse(0., .15, reste));
}

// Ce qui tord l'image. Rend un décalage d'écran dans xy, aucune couleur.
// Anneau qui s'ouvre. C : rayon du front (part du demi-côté), épaisseur, sens (-1 aspire).
float4 matiere_tordre(float2 uv, float4 C) {
    float2 p = uv * 2. - 1.;
    float r = length(p);
    float q = (r - C.x) / max(C.y, .01);
    float s = exp(-q * q) * vfx_lisse(1., .85, r);
    return float4(p / max(r, .01) * s * C.z, 0., 0.);
}
// Air fendu derrière une lame. C.x : usure.
float4 matiere_sillage(float2 uv, float4 C, float graine, VFX_TEX(bruits)) {
    float s = vfx_lisse(1., .25, C.x) * vfx_lisse(0., .4, uv.y) * vfx_lisse(1., .8, uv.y) * vfx_lisse(0., .3, uv.x) * vfx_lisse(1., .9, uv.x);
    float2 q = float2(uv.x * .8, uv.y * .22 + graine);
    return float4((float2(VFX_LIRE(bruits, q).r, VFX_LIRE(bruits, q + float2(.37, 0.)).r) - .5) * s, 0., 0.);
}
