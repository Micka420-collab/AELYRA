// Porte d'entrée pour le navigateur (WebAssembly). Un seul monde à la fois, aucune exception, aucun fichier.
// Un indice faux, une demande d'un ancien monde ou un appel avant `aw_begin` rend 0 ou du vide : jamais une lecture hors bornes.
#include <algorithm>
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
    bool dug = false;
    std::vector<Plant> plants;
    std::vector<float> chunk, chunk_edge, chunk_walk, hull, bed;
    std::vector<uint8_t> chunk_mat, hull_mat;
    std::vector<uint32_t> hull_idx;
    std::vector<int32_t> ints;
    std::vector<float> outline;
    std::vector<uint8_t> litter;
    int stage = 0;  // étapes déjà faites : elles se suivent
};
State* g = nullptr;

const char* say(std::string s) { g->text.swap(s); return g->text.c_str(); }
int keep(Mesh m) { g->mesh = std::move(m); return int(g->mesh.vertices()); }
uint64_t join(uint32_t lo, uint32_t hi) { return (uint64_t(hi) << 32) | lo; }
bool sound(double v) { return v - v == 0; }
bool done() { return g && g->stage == g->world.stage_count(); }
bool hour(double ms) { return ms >= 0 && ms <= 1e15; }   // refuse aussi ce qui n'est pas un nombre
template <class T> bool has(const std::vector<T>& v, int i) { return i >= 0 && size_t(i) < v.size(); }
float byte(double v) { return float(std::floor(255 * sat(v) + 0.5)); }

// Deux dalles voisines n'ont pas la même finesse : le long de leur bord commun, chacune tend ses propres droites. Sur une falaise,
// l'écart se compte en dizaines de mètres. La jupe descend donc jusqu'au point le plus bas que la voisine peut atteindre.
void hem(double x0, double y0, double size, int n, int sheet) {
    const World& w = g->world;
    const double step = size / n, reach = dmax(8 * step, 12), margin = 0.5 + 0.012 * size;
    auto lowest = [&](double x, double y) {
        const int i = int(clamp(std::floor((x + 2016) / World::kCell), 0, World::kN - 2)), j = int(clamp(std::floor((y + 2016) / World::kCell), 0, World::kN - 2));
        double z = 1e9;
        for (int v = 0; v < 2; ++v) for (int u = 0; u < 2; ++u) {
            const size_t k = size_t(j + v) * World::kN + size_t(i + u);
            z = dmin(z, sheet && !w.low.v.empty() && w.base.v[k] - w.low.v[k] > 2 ? w.low.v[k] : w.ground.v[k]);
        }
        return z;
    };
    const int m = int(std::ceil((size + 2 * reach) / World::kCell)) + 1, half = int(std::ceil(reach / World::kCell));
    std::vector<double> line[4];   // nord, est, sud, ouest
    for (int s = 0; s < 4; ++s) for (int k = 0; k < m; ++k) {
        const double along = -reach + k * World::kCell;
        line[s].push_back(s == 0 ? lowest(x0 + along, y0) : s == 1 ? lowest(x0 + size, y0 + along) : s == 2 ? lowest(x0 + along, y0 + size) : lowest(x0, y0 + along));
    }
    auto under = [&](int s, double along) {
        const int c = int((along + reach) / World::kCell);
        double z = 1e9;
        for (int k = std::max(0, c - half); k <= std::min(m - 1, c + half + 1); ++k) z = dmin(z, line[s][size_t(k)]);
        return z;
    };
    g->chunk_edge.resize(size_t(4 * n));
    for (int e = 0; e < 4 * n; ++e) {
        const int i = e <= n ? e : e <= 2 * n ? n : e <= 3 * n ? 3 * n - e : 0, j = e <= n ? 0 : e <= 2 * n ? e - n : e <= 3 * n ? n : 4 * n - e;
        const double z = g->chunk[(size_t(j) * size_t(n + 1) + size_t(i)) * 6 + 2], x = x0 + i * step, y = y0 + j * step;
        double low = 1e9;
        if (j == 0) low = dmin(low, under(0, i * step));
        if (i == n) low = dmin(low, under(1, j * step));
        if (j == n) low = dmin(low, under(2, i * step));
        if (i == 0) low = dmin(low, under(3, j * step));
        // Sous un surplomb, l'air est vide : une jupe profonde s'y verrait comme un rideau.
        g->chunk_edge[size_t(e)] = float(sheet == 0 && w.hangs(x, y) ? z - dmin(3, margin) : dmin(z, low) - margin);
    }
}

}  // namespace

extern "C" {

void* aw_alloc(uint32_t n) { return std::malloc(n); }
void aw_free(void* p) { std::free(p); }

// `faces` : quatre bits par lieu à plusieurs visages. Rend le nombre d'étapes, ou 0 si la recette est refusée.
int aw_begin(const char* data, uint32_t n, uint32_t lo, uint32_t hi, uint32_t faces) {
    delete g;
    g = new State;
    if (!data || !JsonReader::parse(std::string(data, n), g->bundle)) { g->error = "données illisibles"; return 0; }
    for (int i = 0; i < 8; ++i) g->world.variant.push_back(int((faces >> (4 * i)) & 15));
    if (!g->world.begin(g->bundle, join(lo, hi))) { g->error = g->world.error; return 0; }
    if (!g->flora.load(g->bundle["flora"], g->world.recipe, g->error)) return 0;
    if (!load_mannequins(g->bundle["mannequins"], g->beasts, g->error)) return 0;
    return g->world.stage_count();
}
const char* aw_error() { return g ? (g->error = g->error.empty() ? g->world.error : g->error).c_str() : "pas de monde"; }
const char* aw_stage_name(int i) { return g && i >= 0 && i < g->world.stage_count() ? g->world.stage_name(i) : ""; }
// Les étapes s'enchaînent dans l'ordre : une étape sautée ou refaite est refusée. Rend 1 si elle est faite.
int aw_stage(int i) { if (!g || i != g->stage || i >= g->world.stage_count()) return 0; g->world.run_stage(i); ++g->stage; return 1; }
const char* aw_describe() { return done() ? say(describe(g->world)) : ""; }
uint32_t aw_text_size() { return g ? uint32_t(g->text.size()) : 0; }

double aw_height(double x, double y) { return done() && sound(x) && sound(y) ? g->world.height(x, y) : 0; }
double aw_slope(double x, double y) { return done() && sound(x) && sound(y) ? g->world.slope(x, y) : 0; }
int aw_zone(double x, double y) { return done() && sound(x) && sound(y) ? g->world.zone_at(x, y) : kNoZone; }
int aw_level(double x, double y) { const int z = aw_zone(x, y); return z == kNoZone ? 0 : g->world.level_at({x, y}, z); }

// Dalle de sol : (n + 1)² sommets. Six flottants par sommet : position relative, normale. Douze octets : huit poids de
// matière, la zone, puis trois octets pour la nappe du haut : 255 près d'une rupture, la pente sous laquelle un triangle y est un
// rideau qui pendrait dans le vide, et 255 là où elle ne se dessine pas, confondue avec celle du dessous ou plongée sous la peau.
// `sheet` : 0 la nappe où l'on marche, 1 celle du dessous là où un volume la recouvre, 2 celle du dessous partout.
// Rend le nombre de sommets recouverts par un volume, ou -1 si la demande est refusée.
int aw_chunk(double x0, double y0, double size, int n, int sheet) {
    if (!done() || !sound(x0) || !sound(y0) || !(size > 0 && size < 1e5) || n < 1 || n > 256 || sheet < 0 || sheet > 2) return -1;
    const World& w = g->world;
    const double step = size / n;
    const size_t count = size_t(n + 1) * size_t(n + 1);
    g->chunk.resize(count * 6);
    g->chunk_mat.resize(count * 12);
    g->chunk_walk.resize(count);
    // Une rangée de plus de chaque côté : les normales de deux dalles voisines sont identiques.
    const int m = n + 3;
    std::vector<double> h(size_t(m) * size_t(m));
    for (int j = 0; j < m; ++j) for (int i = 0; i < m; ++i) {
        const double x = clamp(x0 + (i - 1) * step, -2016, 2016), y = clamp(y0 + (j - 1) * step, -2016, 2016);
        h[size_t(j * m + i)] = sheet ? w.under(x, y) : w.height(x, y);
    }
    int hung = 0;
    for (int j = 0; j <= n; ++j) for (int i = 0; i <= n; ++i) {
        const size_t k = size_t(j) * size_t(n + 1) + size_t(i), c = size_t((j + 1) * m + i + 1);
        const double dx = (h[c + 1] - h[c - 1]) / (2 * step), dy = (h[c + size_t(m)] - h[c - size_t(m)]) / (2 * step);
        const V3 nn = norm3({-dx, -dy, 1});
        float* o = &g->chunk[k * 6];
        o[0] = float(i * step); o[1] = float(j * step); o[2] = float(h[c]); o[3] = float(nn.x); o[4] = float(nn.y); o[5] = float(nn.z);
        const double x = x0 + i * step, y = y0 + j * step;
        uint8_t* q = &g->chunk_mat[k * 12];
        w.surface(x, y, hypot2(dx, dy), q);
        q[8] = w.zone_at(x, y);
        g->chunk_walk[k] = float(h[c]);
        const bool hangs = w.hangs(x, y);
        hung += hangs;
        if (sheet) {
            q[9] = q[10] = q[11] = 0;
            if (hangs && w.height(x, y) - h[c] > 0.5) World::shaded(h[c], q);   // une terrasse taillée jusqu'au sol garde son dallage
            continue;
        }
        const double gap = h[c] - w.under(x, y), sunk = gap > 1 ? w.sunk(x, y) : 0;
        o[2] -= float(sunk);
        q[9] = !w.torn.v.empty() && w.torn.linear(clamp(x, -2016, 2016), clamp(y, -2016, 2016)) > 0.5 ? 255 : 0;
        q[10] = uint8_t(std::floor(255 * w.curtain(step)));
        q[11] = gap <= World::kSame || sunk > 0.98 * World::kSunk ? 255 : 0;
    }
    hem(x0, y0, size, n, sheet);
    return hung;
}
// Le bas de la jupe de chaque sommet du bord, en altitude : 4 n flottants, en tournant depuis le coin (x0, y0) vers l'est.
const float* aw_chunk_edge() { return g ? g->chunk_edge.data() : nullptr; }
const float* aw_chunk_walk() { return g ? g->chunk_walk.data() : nullptr; }   // l'altitude où l'on marche, même là où le sol dessiné plonge sous la peau
const float* aw_chunk_geometry() { return g ? g->chunk.data() : nullptr; }
const uint8_t* aw_chunk_matter() { return g ? g->chunk_mat.data() : nullptr; }

// La maille des volumes : tête, cou, épaules, rebord de la carapace. `cell` : taille d'une facette, de 1,5 à 8 m.
// Dix flottants par sommet : position, normale, puis corne, minéral, mousse et pli. Seize octets : huit poids de matière, la zone,
// écaille, carapace, ombre propre, et 255 là où le sol fin prend le relais de près. Rend le nombre de sommets.
int aw_hull(double cell) {
    if (!done() || !(cell >= 1.5 && cell <= 8) || g->world.field.empty()) return 0;
    const World& w = g->world;
    const World::Peel peel = w.peel(cell);
    const Net& net = peel.net;
    g->hull.resize(net.v.size() * 10); g->hull_mat.resize(net.v.size() * 16);
    for (size_t i = 0; i < net.v.size(); ++i) {
        const NetVertex& q = net.v[i];
        const double row[10] = {q.p.x, q.p.y, q.p.z, q.n.x, q.n.y, q.n.z, q.skin.horn, q.skin.mineral, dmax(q.skin.moss, peel.foot[i] / 255.0), q.skin.crease};
        for (int k = 0; k < 10; ++k) g->hull[i * 10 + size_t(k)] = float(row[k]);
        uint8_t* o = &g->hull_mat[i * 16];
        std::memset(o, 0, 16);
        if (peel.walk[i]) w.surface(q.p.x, q.p.y, hypot2(q.n.x, q.n.y) / dmax(0.05, q.n.z), o); else o[3] = 255;
        o[8] = w.zone_at(q.p.x, q.p.y);
        o[9] = uint8_t(byte(q.skin.scale)); o[10] = uint8_t(byte(q.skin.shell)); o[11] = uint8_t(byte(q.ao)); o[12] = peel.walk[i];
    }
    g->hull_idx = net.idx;
    g->outline.clear();
    const std::vector<Beard> hair = beards(net, w.recipe.hull.seed);
    for (auto& b : hair) for (double v : {b.p.x, b.p.y, b.p.z, b.out.x, b.out.y, b.length, b.width}) g->outline.push_back(float(v));
    return int(net.v.size());
}
const float* aw_hull_geometry() { return g ? g->hull.data() : nullptr; }
const uint8_t* aw_hull_matter() { return g ? g->hull_mat.data() : nullptr; }
const uint32_t* aw_hull_idx() { return g ? g->hull_idx.data() : nullptr; }
uint32_t aw_hull_idx_count() { return g ? uint32_t(g->hull_idx.size()) : 0; }
// Mousses pendantes de la dernière maille : sept flottants chacune (attache, dehors, longueur, largeur), à lire dans aw_floats.
int aw_beards() { return g ? int(g->outline.size() / 7) : 0; }
// Les yeux : dix flottants chacun (centre, regard, haut, rayon).
int aw_eyes() {
    if (!g) return 0;
    g->outline.clear();
    const std::vector<Hull::Eye> all = g->world.recipe.hull.eyes();
    for (auto& e : all) for (double v : {e.p.x, e.p.y, e.p.z, e.gaze.x, e.gaze.y, e.gaze.z, e.up.x, e.up.y, e.up.z, e.r}) g->outline.push_back(float(v));
    return int(all.size());
}

// Grilles : 0 sol, 1 distance aux chemins, 2 distance à l'eau douce, 3 humidité, 4 gouffre, 5 marche (octets), 6 zones (octets),
// 7 fond de l'eau : le sol, ou la nappe du dessous là où un volume surplombe.
const void* aw_grid(int which) {
    if (!done()) return nullptr;
    const World& w = g->world;
    switch (which) {
        case 0: return w.ground.v.data();
        case 1: return w.road_d.v.data();
        case 2: return w.river_d.v.data();
        case 3: return w.wet.v.data();
        case 4: return w.rift.v.data();
        case 5: return w.walk.v.data();
        case 6: return w.zone.v.data();
        case 7:
            g->bed = w.ground.v;
            if (!w.low.v.empty()) for (size_t k = 0; k < g->bed.size(); ++k) if (w.base.v[k] - w.low.v[k] > 2) g->bed[k] = w.low.v[k];
            return g->bed.data();
        default: return nullptr;
    }
}

// Une couche entière d'un coup ; aw_plants_data rend ensuite ses plantes, et aw_litter les feuilles tombées des arbres.
int aw_forest(int layer) {
    if (!done() || layer < 0 || layer > 3) return 0;
    g->plants.clear(); g->flora.forest(g->world, Layer(layer), g->plants); return int(g->plants.size());
}
const uint8_t* aw_litter() { if (!done()) return nullptr; g->flora.litter(g->world, g->plants, g->litter); return g->litter.data(); }
int aw_plants(int cx, int cy, int layer) {
    if (!done() || cx < 0 || cy < 0 || cx >= Flora::kCells || cy >= Flora::kCells || layer < 0 || layer > 3) return 0;
    g->plants.clear(); g->flora.cell(g->world, cx, cy, Layer(layer), g->plants); return int(g->plants.size());
}
// Huit flottants par plante : espèce, variante, x, y, z, lacet, échelle, rang.
const float* aw_plants_data() {
    if (!g) return nullptr;
    g->outline.clear();
    for (auto& p : g->plants) for (float v : {float(p.species), float(p.variant), p.x, p.y, p.z, p.yaw, p.scale, p.rank}) g->outline.push_back(v);
    return g->outline.data();
}
int aw_leaf(int species) {
    if (!g || !has(g->flora.species, species)) return 0;
    const std::vector<V2> o = g->flora.leaf_outline(g->flora.species[size_t(species)].leaf, key(g->world.seed, 641, species));
    g->outline.clear();
    for (auto& p : o) { g->outline.push_back(float(p.x)); g->outline.push_back(float(p.y)); }
    return int(o.size());
}
const float* aw_floats() { return g ? g->outline.data() : nullptr; }

int aw_mesh_plant(int species, int variant, int lod, int solid) {
    if (!g || !has(g->flora.species, species) || variant < 0 || variant > 255 || lod < 0 || lod > 2) return 0;
    return keep(g->flora.plant(species, variant, lod, solid != 0, g->world.seed));
}
int aw_mesh_ruin(int i, int detail) {
    if (!done() || !has(g->world.ruins, i)) return 0;
    const Ruin& r = g->world.ruins[size_t(i)]; return keep(pieces_mesh(r.pieces, {r.p.x, r.p.y, r.z}, detail != 0));
}
int aw_mesh_town(int i, int from, int count, double ox, double oy, double oz, int detail) {
    if (!done() || !has(g->world.towns, i) || from < 0 || count < 0 || !sound(ox) || !sound(oy) || !sound(oz)) return 0;
    const auto& all = g->world.towns[size_t(i)].pieces;
    const size_t a = std::min(all.size(), size_t(from)), b = std::min(all.size(), a + size_t(count));
    return keep(pieces_mesh({all.begin() + long(a), all.begin() + long(b)}, {ox, oy, oz}, detail != 0));
}
int aw_mesh_crossing(int i, int detail) {
    if (!done() || !has(g->world.crossings, i)) return 0;
    const Crossing& c = g->world.crossings[size_t(i)]; return keep(crossing_mesh(c, c.a, detail != 0));
}
int aw_mesh_fence(int i, int detail) { return done() && has(g->world.plots, i) ? keep(fence_mesh(g->world.plots[size_t(i)], detail != 0)) : 0; }
int aw_mesh_arch(int second, int detail) { return g ? keep(arch_mesh(second != 0, detail != 0)) : 0; }
int aw_mesh_gate(int ford, int detail) { return g ? keep(gate_mesh(ford != 0, detail != 0)) : 0; }
int aw_mesh_door(const char* theme, int detail) { return g && theme ? keep(door_mesh(theme, detail != 0)) : 0; }
int aw_mesh_find(const char* tier) { return g && tier ? keep(find_mesh(tier)) : 0; }
int aw_mesh_node(const char* kind, int variant) { return g && kind && variant >= 0 && variant < 256 ? keep(node_mesh(kind, variant)) : 0; }
int aw_mesh_beast(const char* id, double length, int detail) {
    if (!g || !id || !(length > 0 && length < 500)) return 0;
    for (auto& s : g->beasts) if (s.id == id) return keep(beast_mesh(s, length, detail != 0));
    return 0;
}

// Donjon : un des dix de la carte (seed 0) ou un nouveau tirage de la même règle.
const char* aw_dungeon(int rule, uint32_t lo, uint32_t hi) {
    if (!done() || !has(g->world.recipe.dungeons, rule)) return "";
    const uint64_t seed = join(lo, hi);
    if (!seed && !has(g->world.dungeons, rule)) return "";
    g->dungeon = seed ? make_dungeon(g->world.recipe.dungeons[size_t(rule)], seed) : g->world.dungeons[size_t(rule)];
    g->dug = !g->dungeon.rooms.empty();
    return say(describe(g->dungeon));
}
int aw_mesh_dungeon(int detail) { return g && g->dug ? keep(dungeon_mesh(g->dungeon, detail != 0)) : 0; }

const float* aw_mesh_pos() { return g ? g->mesh.pos.data() : nullptr; }
const float* aw_mesh_nrm() { return g ? g->mesh.nrm.data() : nullptr; }
const float* aw_mesh_uv() { return g ? g->mesh.uv.data() : nullptr; }
const float* aw_mesh_sway() { return g ? g->mesh.sway.data() : nullptr; }
const uint8_t* aw_mesh_rgba() { return g ? g->mesh.rgba.data() : nullptr; }
const uint8_t* aw_mesh_mat() { return g ? g->mesh.mat.data() : nullptr; }
const uint32_t* aw_mesh_idx() { return g ? g->mesh.idx.data() : nullptr; }
uint32_t aw_mesh_idx_count() { return g ? uint32_t(g->mesh.idx.size()) : 0; }
uint32_t aw_mesh_bark() { return g ? g->mesh.bark_indices : 0; }

// Collisions : huit flottants par obstacle (x, y, rayon, largeur, profondeur, lacet, bas, haut), sept par plancher.
int aw_solids() {
    if (!done()) return 0;
    g->outline.clear();
    const std::vector<Solid> all = g->world.solids();
    for (auto& s : all) for (double v : {s.p.x, s.p.y, s.r, s.w, s.d, s.yaw, s.z0, s.z1}) g->outline.push_back(float(v));
    return int(all.size());
}
int aw_floors() {
    if (!done()) return 0;
    g->outline.clear();
    const std::vector<Floor> all = g->world.floors();
    for (auto& s : all) for (double v : {s.p.x, s.p.y, s.w, s.d, s.yaw, s.z0, s.z1}) g->outline.push_back(float(v));
    return int(all.size());
}

int aw_closed(int week) { if (!done()) return 0; const std::vector<int> c = g->world.closed_paths(week); g->ints.assign(c.begin(), c.end()); return int(c.size()); }
// Dans le jeu, seul le serveur appelle ceci, avec sa clé. L'aperçu passe une clé d'exemple.
int aw_finds(uint32_t a, uint32_t b, int rotation) { if (!done()) return 0; const std::vector<int> c = g->world.active_finds(a, b, rotation); g->ints.assign(c.begin(), c.end()); return int(c.size()); }
const int32_t* aw_ints() { return g ? g->ints.data() : nullptr; }

// La nuit, à une heure du serveur en millisecondes UTC : les mêmes réponses que lui, sans rien lui demander. Un jour du jeu dure
// 1 440 000 ms et commence à minuit. Une heure qui n'en est pas une, ou une zone inconnue, rend 0 : le plein jour.
int aw_watch(double ms) { return done() && hour(ms) ? int(g->world.recipe.nights.watch(night::Ms(ms))) : 0; }
int aw_prowling(int zone, double ms) { return done() && hour(ms) && has(g->world.recipe.zones, zone) ? g->world.recipe.nights.prowling(g->world.seed, g->world.recipe.zones[size_t(zone)].id, night::Ms(ms)) : 0; }
// L'humeur de la nuit dans une zone, dans l'ordre de « moods ». L'après-midi annonce déjà celle de la nuit qui vient. -1 : la nuit n'y change rien.
int aw_mood(int zone, double ms) {
    if (!done() || !hour(ms) || !has(g->world.recipe.zones, zone)) return -1;
    const night::Night& law = g->world.recipe.nights;
    const std::string& id = g->world.recipe.zones[size_t(zone)].id;
    return law.wild(id) ? law.mood(g->world.seed, id, night::Night::night_of(night::Ms(ms))) : -1;
}
// Les bêtes de meute dehors : sept flottants chacune (meute, place dans la file, lunes, x, y, sens de la marche en x et en y), à lire dans aw_floats.
int aw_prowlers(double ms) {
    if (!done() || !hour(ms)) return 0;
    g->outline.clear();
    const std::vector<Prowler> all = g->world.prowlers(night::Ms(ms));
    for (auto& b : all) for (double v : {double(b.pack), double(b.den), double(b.moons), b.step.at.x, b.step.at.y, b.step.dx, b.step.dy}) g->outline.push_back(float(v));
    return int(all.size());
}

}  // extern "C"
