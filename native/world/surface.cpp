// Matière du sol. Le même calcul peint l'aperçu et écrit les calques d'Unreal.
#include "world.h"

namespace aelyra::world {
namespace {

enum { Grass, Earth, Rock, Shell, Sand, Mud, Ash, Paving };

// Mélange de base de chaque milieu, avant la pente, l'eau et les chemins.
void biome_mix(const std::string& b, double k, double* w) {
    double grass = 0.72, earth = 0.28, rock = 0, sand = 0, mud = 0, ash = 0, shell = 0;
    if (b == "ash") { grass = 0.06; earth = 0.12; ash = 0.74; rock = 0.08; }
    else if (b == "suture") { grass = 0.10; earth = 0.42; rock = 0.36; ash = 0.12; }
    else if (b == "star") { grass = 0.34; earth = 0.16; rock = 0.38; shell = 0.12; }
    else if (b == "molt") { grass = 0.22; sand = 0.52; shell = 0.16; earth = 0.10; }
    else if (b == "roofs") { mud = 0.48; sand = 0.22; rock = 0.24; grass = 0.06; }
    else if (b == "sluices") { grass = 0.52; mud = 0.26; earth = 0.22; }
    else if (b == "fold") { grass = 0.62; earth = 0.30; mud = 0.08; }
    else if (b == "gallery") { grass = 0.40; earth = 0.30; rock = 0.30; }
    else if (b == "arena") { grass = 0.40; sand = 0.40; earth = 0.20; }
    else if (b == "amber") { grass = 0.56; earth = 0.44; }
    else if (b == "meadow" || b == "crown") { grass = 0.88; earth = 0.12; }
    else if (b == "bridgehead") { grass = 0.50; earth = 0.20; rock = 0.30; }
    w[Grass] += grass * k; w[Earth] += earth * k; w[Rock] += rock * k; w[Sand] += sand * k; w[Mud] += mud * k; w[Ash] += ash * k; w[Shell] += shell * k;
}
void cover(double* w, int layer, double k) {
    k = sat(k);
    for (int i = 0; i < World::kLayers; ++i) w[i] *= 1 - k;
    w[layer] += k;
}

}  // namespace

void World::shaded(double z, uint8_t out[kLayers]) {
    // Du sable au bord de l'eau, de la roche au-dessus.
    for (int k = 0; k < kLayers; ++k) out[k] = 0;
    out[4] = uint8_t(std::floor(255 * (1 - smooth(2, 7, z)) + 0.5));
    out[2] = uint8_t(255 - out[4]);
}
void World::surface(double x, double y, double slope_here, uint8_t out[kLayers]) const {
    double w[kLayers] = {0};
    const uint32_t s = s32(77);
    const double n1 = noise(x / 23, y / 23, s), n2 = noise(x / 6.1, y / 6.1, s + 1), n3 = noise(x / 71, y / 71, s + 2);
    // Frontières de zones brouillées sur une dizaine de mètres.
    const double jx = 9 * n1 + 4 * n2, jy = 9 * noise(x / 21, y / 21, s + 3) - 4 * n2;
    int seen = 0;
    static const double ox[5] = {0, 7, -7, 0, 0}, oy[5] = {0, 0, 0, 7, -7};
    for (int i = 0; i < 5; ++i) { const uint8_t z = zone.nearest({x + jx + ox[i], y + jy + oy[i]}); if (z != kNoZone) { biome_mix(recipe.zones[z].biome, 1, w); ++seen; } }
    if (seen) for (double& v : w) v /= seen; else w[Sand] = 1;
    // Taches : l'herbe s'ouvre sur la terre là où le bruit le dit.
    const double bare = 0.55 * smooth(0.18, 0.62, n3 * 0.6 + n1 * 0.5 + n2 * 0.25);
    w[Earth] += w[Grass] * bare; w[Grass] *= 1 - bare;

    const double h = ground.linear(x, y), wetness = wet.linear(x, y);
    cover(w, Rock, smooth(0.52, 0.95, slope_here + 0.14 * n2 + 0.10 * n1));
    // Sur la tête et le cou, le sol est de la mousse et de la terre prises dans les plis de la peau : jamais de roche en lits.
    const double on = hide.v.empty() ? 0 : w[Rock] * smooth(0.35, 0.65, hide.linear(x, y));
    w[Rock] -= on; w[Grass] += 0.65 * on; w[Earth] += 0.35 * on;
    // La peau reste visible sous les pas : la mousse n'y tient que par plaques aux bords déchirés, jamais en pelouse.
    const double bald = hide.v.empty() ? 0 : w[Grass] * smooth(0.35, 0.65, hide.linear(x, y)) * (1 - 0.75 * smooth(0.05, 0.45, n1 + 0.7 * n2));
    w[Grass] -= bald; w[Shell] += 0.7 * bald; w[Earth] += 0.3 * bald;
    cover(w, Shell, smooth(0.40, 0.78, double(shell.linear(x, y)) + 0.12 * n2) * 0.92);
    // Rivages : sable au-dessus de la marée, vase dessous, là où la pente est douce.
    const double shore = h - recipe.tide_high + 0.9 * n1 + 0.4 * n2;
    if (shore < 3 && slope_here < 1.1) {
        cover(w, Sand, 0.9 * (1 - smooth(1.1, 2.8, shore)) * (1 - smooth(0.6, 1.1, slope_here)));
        cover(w, Mud, 0.8 * (1 - smooth(-1.6, 0.1, shore)) * (0.55 + 0.45 * smooth(-0.3, 0.4, n3)));
    }
    const double river = river_d.linear(x, y) - 0.5 * river_w.linear(x, y);
    cover(w, Mud, 0.7 * (1 - smooth(0.4, 3.2 + n2, river)) * (1 - smooth(0.7, 1.2, slope_here)));
    cover(w, Mud, 0.45 * smooth(0.86, 0.97, wetness) * smooth(0, 0.4, n1 + 0.2));
    // Le lit d'un gouffre est de la roche nue.
    cover(w, Rock, 0.95 * (1 - smooth(10, 17, rift.linear(x, y) + 2 * n2)));
    // Chemins : pavés au milieu, terre battue sur les bords. Les places sont dallées.
    const double road = road_d.linear(x, y) + 0.5 * n2;
    cover(w, Earth, 0.85 * (1 - smooth(2.2, 4.6, road)));
    cover(w, Paving, 0.8 * (1 - smooth(1.5, 2.6, road)));
    for (auto& p : places) {
        const double d = dist(p.p, {x, y});
        if (d > p.r + 4 || p.kind == "camp") continue;
        cover(w, Paving, (p.kind == "town" || p.id == "sluice_square" ? 0.9 : 0.6) * (1 - smooth(p.r * 0.62, p.r * 0.86, d + 2.5 * n1)));
    }

    double total = 0;
    for (double v : w) total += v;
    int left = 255, best = 0;
    for (int i = 0; i < kLayers; ++i) { out[i] = uint8_t(std::floor(255 * w[i] / total)); left -= out[i]; if (out[i] > out[best]) best = i; }
    out[best] = uint8_t(out[best] + left);
}

}  // namespace aelyra::world
