// La couture des trempes, côté moteur. Même calcul que tools/objets/atelier/couture.py (dessin, lit, battement) : l'essai
// test_couture.py compile ce fichier et compare les deux, point par point. Une valeur changée d'un côté se change de l'autre.
//
// C        texture T_Objet_<id>_Couture (linéaire) : place dans le point (RV), distance au fil (B), place le long de l'arme (A)
// Trempe   0 à 5 ; à 0, l'arme garde exactement son aspect
// Temps    secondes
// Flou     taille d'un pixel de l'écran sur l'arme, en centimètres
// Long     longueur de la couture, en centimètres
// Rend     xyz : la couleur du fil ; w : sa clarté, battement compris.  Fil, Halo et Trou sortent à part, sans le battement.
//
// Le nœud Custom d'Unreal reçoit tout ce fichier. Entrées : C, Trempe, Temps, Long. Sorties en plus : Fil, Halo, Trou.
#define COUTURE_PAS 3.0
#define COUTURE_PORTEE 2.8
#define COUTURE_LARGE 1.15
#define COUTURE_CYCLE 8.0
#define COUTURE_BATTEMENT 0.56
#define COUTURE_COURSE 0.32
#define COUTURE_REPOS 0.16
#define COUTURE_RUBAN 12.0
#define COUTURE_TAU 6.28318530718

struct AelyraCouture
{
    float boudin(float x, float y, float demi, float r) { return r - length(float2(max(x - demi, 0.0), y)); }

    float segment(float2 p, float2 a, float2 b, float r)
    {
        float2 v = b - a;
        float k = saturate(dot(p - a, v) / dot(v, v));
        return r - length(p - a - v * k);
    }

    float penche(float x, float t) { return boudin(abs(x * 0.978 + t * 0.208), t * 0.978 - x * 0.208, 1.14, 0.33); }

    // distance au bord du fil, positive dedans
    float dessin(float x, float t, int n)
    {
        float a = abs(x);
        if (n == 1) return boudin(a, t, 0.70, 0.23);
        if (n == 2) return max(penche(x, t), penche(x - (x < 0.0 ? -COUTURE_PAS : COUTURE_PAS), t));
        if (n == 3) return segment(float2(a, abs(t)), float2(0.0, 0.0), float2(0.98, 0.98), 0.20);
        if (n == 4)
        {
            float z = segment(float2(a, t), float2(0.0, 0.84), float2(COUTURE_PAS * 0.5, -0.84), 0.19);
            return max(z, max(boudin(a, t - 0.84, 0.40, 0.19), boudin(COUTURE_PAS * 0.5 - a, t + 0.84, 0.40, 0.19)));
        }
        float s = sin(COUTURE_TAU * a / COUTURE_PAS), c = cos(COUTURE_TAU * a / COUTURE_PAS), q = 0.98 * COUTURE_TAU / COUTURE_PAS * c;
        float fils = 0.15 - abs(abs(t) - 0.98 * abs(s)) / sqrt(1.0 + q * q);
        return max(fils, 0.36 - length(float2(a - COUTURE_PAS * 0.25, t)));
    }

    // distance au bord des trous où le fil entre dans le métal, positive dedans
    float trous(float x, float t, int n)
    {
        float a = abs(x), b = abs(t);
        if (n == 1) return 0.24 - length(float2(a - 1.03, t));
        if (n == 2) return 0.27 - length(float2(COUTURE_PAS * 0.5 - a, t));
        if (n == 3) return 0.25 - length(float2(a - 1.10, b - 1.10));
        if (n == 4) return 0.21 - min(length(float2(a - 0.64, t - 0.84)), length(float2(COUTURE_PAS * 0.5 - a - 0.64, t + 0.84)));
        return 0.24 - length(float2(min(a, COUTURE_PAS * 0.5 - a), t));
    }

    float moyenne(int n) { return n == 1 ? 0.119 : n == 2 ? 0.264 : n == 3 ? 0.329 : n == 4 ? 0.307 : 0.525; }
    float halo(int n) { return n == 1 ? 1.0 : n == 2 ? 1.2 : n == 3 ? 1.3 : n == 4 ? 1.5 : 1.65; }

    float3 teinte(int n, float k)
    {
        if (n == 1) return float3(0.02, 0.20, 0.95);
        if (n == 2) return float3(1.0, 0.42, 0.015);
        if (n == 3) return float3(0.95, 0.86, 0.62);
        if (n == 4) return float3(1.0, 0.07, 0.003);
        return float3(0.95, 0.12, 0.62) + (float3(0.04, 0.80, 0.85) - float3(0.95, 0.12, 0.62)) * k;
    }

    float battement(float place, float temps, int n)
    {
        float c = temps - COUTURE_CYCLE * floor(temps / COUTURE_CYCLE) - COUTURE_COURSE * place;
        float f = c / COUTURE_BATTEMENT;
        float bat = (c >= 0.0 && f < float(n)) ? 1.0 : 0.0;
        f = f - floor(f);
        return COUTURE_REPOS + (1.0 - COUTURE_REPOS) * bat * smoothstep(0.0, 0.14, f) * exp(-4.0 * f) * 1.75;
    }

    float4 calcule(float4 C, float Trempe, float Temps, float Flou, float Long, out float Fil, out float Halo, out float Trou)
    {
        int n = int(floor(Trempe + 0.5));
        Fil = 0.0;
        Halo = 0.0;
        Trou = 0.0;
        if (n < 1) return float4(0.0, 0.0, 0.0, 0.0);
        n = min(n, 5);
        float2 uv = float2(C.x, C.y) * 2.0 - 1.0;
        if (length(uv) < 0.0001) uv = float2(-0.0001, 0.0);
        float net = saturate((length(uv) - 0.35) / 0.40);          // de loin, les points se confondent : on passe à leur moyenne
        float s = C.w * Long;
        float tour = atan2(uv.y, uv.x) / COUTURE_TAU;
        float x = (tour - floor(tour) - 0.5) * COUTURE_PAS;
        float t = (C.z * 2.0 - 1.0) * COUTURE_PORTEE;
        t = t + 0.06 * sin(1.9 * s) + 0.04 * sin(0.73 * s + 1.0);  // cousu à la main : la ligne respire un peu
        float d = dessin(x, t, n), b = abs(t);
        float bande = saturate(1.0 - (b - COUTURE_LARGE) / halo(n));
        Fil = smoothstep(-Flou, Flou, d) * net + (1.0 - net) * moyenne(n) * (1.0 - smoothstep(COUTURE_LARGE - Flou, COUTURE_LARGE + Flou, b));
        Halo = n == 5 ? bande : saturate(1.0 + d / halo(n)) * net + (1.0 - net) * bande;
        Halo = Halo * Halo;
        Trou = smoothstep(-Flou, Flou, trous(x, t, n)) * net * (1.0 - Fil);
        float brins = (0.62 + 0.38 * smoothstep(0.0, 0.15, d)) * (1.0 + 0.24 * saturate(1.0 - 7.0 * Flou) * sin(COUTURE_TAU * (2.6 * x + 3.4 * t)));
        brins = 1.0 - net * (1.0 - brins);
        float k = smoothstep(-0.14, 0.14, sin(3.14159265 * s / COUTURE_RUBAN));
        if (length(float2(abs(x) - COUTURE_PAS * 0.25, t)) < 0.42) k = 1.0 - k;
        float3 couleur = teinte(n, k) * brins;
        return float4(couleur.x, couleur.y, couleur.z, battement(C.w, Temps, n));
    }
};

// ---- appel, dans le nœud Custom ----
AelyraCouture couture;
float travers = (C.z * 2.0 - 1.0) * COUTURE_PORTEE;
float flou = max(0.7 * length(float2(ddx(travers), ddy(travers))), 0.01);
return couture.calcule(C, Trempe, Temps, flou, Long, Fil, Halo, Trou);
