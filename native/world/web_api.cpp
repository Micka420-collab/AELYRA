// Porte d'entrée pour le navigateur (WebAssembly). Un seul monde à la fois, aucune exception, aucun fichier.
#include <cstdlib>
#include <cstring>

#include "export.h"

using namespace aelyra;
using namespace aelyra::world;

namespace {

struct State {
    World world;
    Flora flora;
    std::vector<Mannequin> beasts;
    Json bundle;
    std::string text, error;
    Mesh mesh;
    Dungeon dungeon;
    std::vector<Plant> plants;
    std::vector<float> chunk;
    std::vector<uint8_t> chunk_mat;
    std::vector<int32_t> ints;
    std::vector<float> outline;
    std::vector<uint8_t> litter;
};
State* g = nullptr;

const char* say(std::string s) { g->text.swap(s); return g->text.c_str(); }
int keep(Mesh m) { g->mesh = std::move(m); return int(g->mesh.vertices()); }
uint64_t join(uint32_t lo, uint32_t hi) { return (uint64_t(hi) << 32) | lo; }

}  // namespace

extern "C" {

void* aw_alloc(uint32_t n) { return std::malloc(n); }
void aw_free(void* p) { std::free(p); }

// `faces` : quatre bits par lieu à plusieurs visages. Rend le nombre d'étapes, ou 0 si la recette est refusée.
int aw_begin(const char* data, uint32_t n, uint32_t lo, uint32_t hi, uint32_t faces) {
    delete g;
    g = new State;
    if (!JsonReader::parse(std::string(data, n), g->bundle)) { g->error = "données illisibles"; return 0; }
    for (int i = 0; i < 8; ++i) g->world.variant.push_back(int((faces >> (4 * i)) & 15));
    if (!g->world.begin(g->bundle, join(lo, hi))) { g->error = g->world.error; return 0; }
    if (!g->flora.load(g->bundle["flora"], g->world.recipe, g->error)) return 0;
    if (!load_mannequins(g->bundle["mannequins"], g->beasts, g->error)) return 0;
    return g->world.stage_count();
}
const char* aw_error() { return g ? (g->error = g->error.empty() ? g->world.error : g->error).c_str() : "pas de monde"; }
const char* aw_stage_name(int i) { return g->world.stage_name(i); }
void aw_stage(int i) { g->world.run_stage(i); }
const char* aw_describe() { return say(describe(g->world)); }
uint32_t aw_text_size() { return uint32_t(g->text.size()); }

double aw_height(double x, double y) { return g->world.height(x, y); }
double aw_slope(double x, double y) { return g->world.slope(x, y); }
int aw_zone(double x, double y) { return g->world.zone_at(x, y); }
int aw_level(double x, double y) { const int z = g->world.zone_at(x, y); return z == kNoZone ? 0 : g->world.level_at({x, y}, z); }

// Dalle de sol : (n + 1)² sommets. Six flottants par sommet (position relative, normale), puis huit poids de matière et la zone.
void aw_chunk(double x0, double y0, double size, int n) {
    const World& w = g->world;
    const double step = size / n, eps = dmax(0.75, step * 0.5);
    const size_t count = size_t(n + 1) * size_t(n + 1);
    g->chunk.resize(count * 6);
    g->chunk_mat.resize(count * 9);
    // Une rangée de plus de chaque côté : les normales de deux dalles voisines sont identiques.
    const int m = n + 3;
    std::vector<double> h(size_t(m) * size_t(m));
    for (int j = 0; j < m; ++j) for (int i = 0; i < m; ++i) h[size_t(j * m + i)] = w.height(clamp(x0 + (i - 1) * step, -2016, 2016), clamp(y0 + (j - 1) * step, -2016, 2016));
    (void)eps;
    for (int j = 0; j <= n; ++j) for (int i = 0; i <= n; ++i) {
        const size_t k = size_t(j) * size_t(n + 1) + size_t(i), c = size_t((j + 1) * m + i + 1);
        const double dx = (h[c + 1] - h[c - 1]) / (2 * step), dy = (h[c + size_t(m)] - h[c - size_t(m)]) / (2 * step);
        const V3 nn = norm3({-dx, -dy, 1});
        float* o = &g->chunk[k * 6];
        o[0] = float(i * step); o[1] = float(j * step); o[2] = float(h[c]); o[3] = float(nn.x); o[4] = float(nn.y); o[5] = float(nn.z);
        const double x = x0 + i * step, y = y0 + j * step;
        w.surface(x, y, hypot2(dx, dy), &g->chunk_mat[k * 9]);
        g->chunk_mat[k * 9 + 8] = w.zone_at(x, y);
    }
}
const float* aw_chunk_geometry() { return g->chunk.data(); }
const uint8_t* aw_chunk_matter() { return g->chunk_mat.data(); }

// Grilles : 0 sol, 1 distance aux chemins, 2 distance à l'eau douce, 3 humidité, 4 gouffre, 5 marche (octets), 6 zones (octets).
const void* aw_grid(int which) {
    const World& w = g->world;
    switch (which) {
        case 0: return w.ground.v.data();
        case 1: return w.road_d.v.data();
        case 2: return w.river_d.v.data();
        case 3: return w.wet.v.data();
        case 4: return w.rift.v.data();
        case 5: return w.walk.v.data();
        default: return w.zone.v.data();
    }
}

// Une couche entière d'un coup ; aw_plants_data rend ensuite ses plantes, et aw_litter les feuilles tombées des arbres.
int aw_forest(int layer) { g->plants.clear(); g->flora.forest(g->world, Layer(layer), g->plants); return int(g->plants.size()); }
const uint8_t* aw_litter() { g->flora.litter(g->world, g->plants, g->litter); return g->litter.data(); }
int aw_plants(int cx, int cy, int layer) { g->plants.clear(); g->flora.cell(g->world, cx, cy, Layer(layer), g->plants); return int(g->plants.size()); }
// Huit flottants par plante : espèce, variante, x, y, z, lacet, échelle, rang.
const float* aw_plants_data() {
    g->outline.clear();
    for (auto& p : g->plants) for (float v : {float(p.species), float(p.variant), p.x, p.y, p.z, p.yaw, p.scale, p.rank}) g->outline.push_back(v);
    return g->outline.data();
}
int aw_leaf(int species) {
    const std::vector<V2> o = g->flora.leaf_outline(g->flora.species[size_t(species)].leaf, key(g->world.seed, 641, species));
    g->outline.clear();
    for (auto& p : o) { g->outline.push_back(float(p.x)); g->outline.push_back(float(p.y)); }
    return int(o.size());
}
const float* aw_floats() { return g->outline.data(); }

int aw_mesh_plant(int species, int variant, int lod, int solid) {
    return keep(g->flora.plant(species, variant, lod, solid != 0, g->world.seed));
}
int aw_mesh_ruin(int i, int detail) { const Ruin& r = g->world.ruins[size_t(i)]; return keep(pieces_mesh(r.pieces, {r.p.x, r.p.y, r.z}, detail)); }
int aw_mesh_town(int i, int from, int count, double ox, double oy, double oz, int detail) {
    const auto& all = g->world.towns[size_t(i)].pieces;
    const size_t a = std::min(all.size(), size_t(from)), b = std::min(all.size(), a + size_t(count));
    return keep(pieces_mesh({all.begin() + long(a), all.begin() + long(b)}, {ox, oy, oz}, detail));
}
int aw_mesh_crossing(int i, int detail) { const Crossing& c = g->world.crossings[size_t(i)]; return keep(crossing_mesh(c, c.a, detail)); }
int aw_mesh_fence(int i, int detail) { return keep(fence_mesh(g->world.plots[size_t(i)], detail)); }
int aw_mesh_arch(int second, int detail) { return keep(arch_mesh(second != 0, detail)); }
int aw_mesh_gate(int ford, int detail) { return keep(gate_mesh(ford != 0, detail)); }
int aw_mesh_door(const char* theme, int detail) { return keep(door_mesh(theme, detail)); }
int aw_mesh_find(const char* tier) { return keep(find_mesh(tier)); }
int aw_mesh_node(const char* kind, int variant) { return keep(node_mesh(kind, variant)); }
int aw_mesh_beast(const char* id, double length, int detail) {
    for (auto& s : g->beasts) if (s.id == id) return keep(beast_mesh(s, length, detail));
    return 0;
}

// Donjon : un des dix de la carte (seed 0) ou un nouveau tirage de la même règle.
const char* aw_dungeon(int rule, uint32_t lo, uint32_t hi) {
    const uint64_t seed = join(lo, hi);
    g->dungeon = seed ? make_dungeon(g->world.recipe.dungeons[size_t(rule)], seed) : g->world.dungeons[size_t(rule)];
    return say(describe(g->dungeon));
}
int aw_mesh_dungeon(int detail) { return keep(dungeon_mesh(g->dungeon, detail)); }

const float* aw_mesh_pos() { return g->mesh.pos.data(); }
const float* aw_mesh_nrm() { return g->mesh.nrm.data(); }
const float* aw_mesh_uv() { return g->mesh.uv.data(); }
const float* aw_mesh_sway() { return g->mesh.sway.data(); }
const uint8_t* aw_mesh_rgba() { return g->mesh.rgba.data(); }
const uint8_t* aw_mesh_mat() { return g->mesh.mat.data(); }
const uint32_t* aw_mesh_idx() { return g->mesh.idx.data(); }
uint32_t aw_mesh_idx_count() { return uint32_t(g->mesh.idx.size()); }
uint32_t aw_mesh_bark() { return g->mesh.bark_indices; }

// Collisions : huit flottants par obstacle (x, y, rayon, largeur, profondeur, lacet, bas, haut), sept par plancher.
int aw_solids() {
    g->outline.clear();
    const std::vector<Solid> all = g->world.solids();
    for (auto& s : all) for (double v : {s.p.x, s.p.y, s.r, s.w, s.d, s.yaw, s.z0, s.z1}) g->outline.push_back(float(v));
    return int(all.size());
}
int aw_floors() {
    g->outline.clear();
    const std::vector<Floor> all = g->world.floors();
    for (auto& s : all) for (double v : {s.p.x, s.p.y, s.w, s.d, s.yaw, s.z0, s.z1}) g->outline.push_back(float(v));
    return int(all.size());
}

int aw_closed(int week) { const std::vector<int> c = g->world.closed_paths(week); g->ints.assign(c.begin(), c.end()); return int(c.size()); }
// Dans le jeu, seul le serveur appelle ceci, avec sa clé. L'aperçu passe une clé d'exemple.
int aw_finds(uint32_t a, uint32_t b, int rotation) { const std::vector<int> c = g->world.active_finds(a, b, rotation); g->ints.assign(c.begin(), c.end()); return int(c.size()); }
const int32_t* aw_ints() { return g->ints.data(); }

}  // extern "C"
