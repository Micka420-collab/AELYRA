// Ce qu'un état montre sur un corps : une fine couche posée sur sa peau, dessinée une seule fois quel que soit l'état.
// mode : rang dans « corps » de couches.json. p : point du corps au repos, en mètres (pieds à 0, tête vers 1,8).
// force : 0 à 1, plus pour une lueur. Couleur prémultipliée, comme les autres matières.

float4 vfx_peau(float3 p, float3 n, float e, VFX_TEX(bruits)) {
    float3 w = pow(abs(n) + .001, float3(4., 4., 4.));
    w /= w.x + w.y + w.z;
    return VFX_LIRE(bruits, p.yz * e) * w.x + VFX_LIRE(bruits, p.xz * e) * w.y + VFX_LIRE(bruits, p.xy * e) * w.z;
}

float4 corps_etat(float mode, float3 p, float3 n, float3 v, float force, float age, float3 coeur, float3 teinte, float3 encre, VFX_TEX(bruits)) {
    float f = saturate(force);
    float bord = pow(1. - saturate(abs(dot(n, v))), 2.4);
    float4 b = vfx_peau(p, n, 1.3, VFX_PASSE(bruits));
    float4 g = vfx_peau(p, n, 4.7, VFX_PASSE(bruits));
    if (mode < .5) { // rémanence : le corps d'un instant plus tôt, tissé de fibres
        float t = VFX_LIRE(bruits, float2((p.x + p.y) * .5, p.z * .9)).b;
        float e = (bord * bord * 1.15 + bord * .30 + .03) * (.70 + .6 * t) * f * f * 1.4;
        return float4(lerp(teinte, coeur, bord * .35) * e, 0.);
    }
    if (mode < 1.5) { // éclair : le contour du corps blanchit une fraction de seconde, sa matière reste lisible
        float e = f * (.05 + 1.7 * bord);
        return float4(lerp(teinte, coeur, .35 + .5 * bord) * e * max(force, 1.) * 3., f * .22);
    }
    if (mode < 2.5) { // lame : l'arme chauffe
        return float4(lerp(teinte, coeur, saturate(force * .05)) * force * (.10 + bord * .5), 0.);
    }
    if (mode < 3.5) { // givre : pousse depuis les pieds et les mains, en plaques à bord net
        float loin = saturate(p.z * .52 - abs(p.y) * .35);
        float seuil = f * 1.35 - .12;
        float pris = vfx_lisse(seuil + .02, seuil - .05, loin * .62 + b.r * .38);
        float cristal = vfx_lisse(.16, .02, g.g);
        float lisiere = exp(-abs(loin * .62 + b.r * .38 - seuil) * 46.) * step(.01, f);
        float e = pris * (.16 + cristal * .55 + bord * .7) + lisiere * .8;
        return float4(lerp(teinte, coeur, saturate(cristal + lisiere)) * e, pris * .62);
    }
    if (mode < 4.5) { // pierre : des plaques sombres séparées par des fentes claires
        float seuil = f * 1.25 - .10;
        float pris = vfx_lisse(seuil, seuil - .06, b.r * .55 + saturate(p.z * .5) * .45);
        float fente = vfx_lisse(.12, .02, vfx_peau(p, n, 2.1, VFX_PASSE(bruits)).g);
        float bat = .65 + .35 * sin(age * 3.1 - p.z * 5.);
        float e = pris * (fente * 1.5 * bat + bord * .28);
        return float4(lerp(teinte, coeur, fente * bat) * e + encre * pris * .25, pris * (.78 - fente * .3));
    }
    if (mode < 5.5) { // sève : des nervures montent sous la peau
        float veine = vfx_lisse(.11, .015, b.g);
        float monte = pow(saturate(sin((p.z * 1.4 - age * .9 + b.r * .7) * 6.2831853) * .5 + .5), 5.);
        float e = (veine * (.25 + 1.5 * monte) + bord * .18) * f;
        return float4(lerp(teinte, coeur, monte * veine) * e, veine * .25 * f);
    }
    if (mode < 6.5) { // braise : la peau noircit, le feu couve dans les fentes
        float fente = vfx_lisse(.17, .02, b.g + (g.r - .5) * .06);
        float couve = .45 + .55 * VFX_LIRE(bruits, float2(p.y + p.x, p.z * .6 - age * .22)).r;
        float e = fente * couve * 2.1 * f;
        return float4(lerp(teinte, coeur, saturate(couve * fente * 1.2 - .3)) * e, f * .45 * lerp(.6, 1., g.r));
    }
    if (mode < 7.5) { // orage : des traits brisés sautent d'un endroit à l'autre toutes les 50 ms
        float tirage = floor(age * 20.);
        float4 q = vfx_peau(p + vfx_h3(tirage * 3.7) * 3., n, .9, VFX_PASSE(bruits));
        float trait = vfx_lisse(.045, .004, q.g) * step(.52, vfx_h1(tirage + floor(p.z * 5.)));
        return float4(lerp(teinte, coeur, trait) * (trait * 2.6 + bord * .35) * f, 0.);
    }
    if (mode < 8.5) { // écho : des contours qui se répètent, de plus en plus pâles
        float d = 1. - saturate(abs(dot(n, v)));
        float anneau = pow(saturate(sin((d * 2.6 - age * 1.1) * 6.2831853) * .5 + .5), 9.);
        float e = (anneau * .7 * d + bord * .55) * f;
        return float4(lerp(teinte, coeur, anneau * d) * e, 0.);
    }
    if (mode < 9.5) { // ombre : le corps s'assombrit, seul son contour reste
        return float4(teinte * bord * .7 * f, f * .62);
    }
    if (mode < 10.5) { // sang : fils qui coulent, sans éclaboussure réaliste
        float x = (abs(n.x) > abs(n.y) ? p.y : p.x) * 21.;
        float h = vfx_h1(floor(x) + 3.);
        float coule = frac(p.z * .8 + age * (.18 + .22 * h) + h * 7.);
        float fil = vfx_lisse(.28, .05, abs(frac(x) - .5)) * step(.62, h) * vfx_lisse(.0, .35, coule) * vfx_lisse(1., .92, coule);
        return float4(lerp(encre, teinte, .5 + .5 * coule) * fil * 1.3 * f, fil * .75 * f);
    }
    // absence : le corps s'effiloche en lambeaux d'écriture ; le jeu cache le vrai corps pendant ce temps
    float garde = b.b * .6 + g.r * .25 + saturate(p.z * .5) * .15;
    float reste = vfx_lisse(f - .06, f + .02, garde);
    float fil2 = exp(-abs(garde - f) * 34.) * step(.02, f);
    return float4((teinte * (bord * .9 + .06) * reste + lerp(teinte, coeur, .6) * fil2 * 1.3), reste * .55 * (1. - f));
}
