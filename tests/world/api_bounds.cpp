// La porte d'entrée du navigateur, appelée avec tout ce qu'une page peut envoyer de faux : -1, 0, le dernier, le suivant,
// des nombres infinis, et des demandes avant que le monde n'existe. Compilé avec la surveillance de la mémoire : aucune
// lecture hors bornes n'est permise, et une demande refusée rend 0.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

#include "../../native/world/world.h"

extern "C" {
int aw_begin(const char*, uint32_t, uint32_t, uint32_t, uint32_t);
const char* aw_error(); const char* aw_stage_name(int); int aw_stage(int); const char* aw_describe(); uint32_t aw_text_size();
double aw_height(double, double); double aw_slope(double, double); int aw_zone(double, double); int aw_level(double, double);
int aw_chunk(double, double, double, int, int); const float* aw_chunk_geometry(); const uint8_t* aw_chunk_matter(); const float* aw_chunk_edge(); const float* aw_chunk_walk();
const void* aw_grid(int); int aw_forest(int); const uint8_t* aw_litter(); int aw_plants(int, int, int); const float* aw_plants_data();
int aw_leaf(int); const float* aw_floats(); int aw_mesh_plant(int, int, int, int); int aw_mesh_ruin(int, int);
int aw_mesh_town(int, int, int, double, double, double, int); int aw_mesh_crossing(int, int); int aw_mesh_fence(int, int);
int aw_mesh_arch(int, int); int aw_mesh_gate(int, int); int aw_mesh_door(const char*, int); int aw_mesh_find(const char*);
int aw_mesh_node(const char*, int); int aw_mesh_beast(const char*, double, int); const char* aw_dungeon(int, uint32_t, uint32_t);
int aw_mesh_dungeon(int); const float* aw_mesh_pos(); uint32_t aw_mesh_idx_count(); int aw_solids(); int aw_floors();
const float* aw_mesh_nrm(); const float* aw_mesh_uv(); const float* aw_mesh_sway(); const uint8_t* aw_mesh_rgba(); const uint8_t* aw_mesh_mat();
const uint32_t* aw_mesh_idx(); uint32_t aw_mesh_bark();
int aw_closed(int); int aw_finds(uint32_t, uint32_t, int); const int32_t* aw_ints();
int aw_watch(double); int aw_prowling(int, double); int aw_prowlers(double);
int aw_hull(double); const float* aw_hull_geometry(); const uint8_t* aw_hull_matter(); const uint32_t* aw_hull_idx();
uint32_t aw_hull_idx_count(); int aw_beards(); int aw_eyes();
}

static int bad = 0, seen = 0;
static void expect(bool ok, const char* what, long long with = 0) { ++seen; if (!ok) { ++bad; printf("  raté : %s (%lld)\n", what, with); } }
static const double kInf = std::numeric_limits<double>::infinity(), kNan = std::nan("");
static const int kOdd[] = {-2147483647 - 1, -1000000, -1, 0, 1, 2, 3, 7, 8, 62, 63, 64, 255, 256, 1000000, 2147483647};

// Le dernier modèle rendu, relu en entier comme la page le lit : `count` sommets, et des facettes qui ne visent qu'eux.
static bool whole(int count) {
    if (count <= 0) return false;
    const size_t n = size_t(count);
    double sum = 0;
    for (size_t i = 0; i < 3 * n; ++i) sum += double(aw_mesh_pos()[i]) + double(aw_mesh_nrm()[i]);
    for (size_t i = 0; i < 2 * n; ++i) sum += double(aw_mesh_uv()[i]);
    for (size_t i = 0; i < n; ++i) sum += double(aw_mesh_sway()[i]) + aw_mesh_mat()[i] + aw_mesh_rgba()[4 * i] + aw_mesh_rgba()[4 * i + 3];
    bool ok = std::isfinite(sum) && aw_mesh_idx_count() >= 3 && aw_mesh_idx_count() % 3 == 0 && aw_mesh_bark() <= aw_mesh_idx_count();
    for (uint32_t i = 0; i < aw_mesh_idx_count(); ++i) ok = ok && aw_mesh_idx()[i] < uint32_t(count);
    return ok;
}

// Toutes les fonctions, avec tous les indices bizarres. Rend le nombre d'appels qui ont rendu quelque chose.
static int storm() {
    int some = 0;
    for (int i : kOdd) {
        aw_stage_name(i); some += aw_grid(i) != nullptr;
        some += aw_forest(i > 0 && i < 4 ? -1 : i ? i : -1) > 0;  // les vraies couches ont leur propre essai
        some += aw_leaf(i) > 0; some += aw_mesh_ruin(i, i) > 0; some += aw_mesh_crossing(i, i) > 0; some += aw_mesh_fence(i, i) > 0;
        some += aw_mesh_node("rock", i) > 0; some += *aw_dungeon(i, 0, 0) != 0; some += aw_mesh_dungeon(i) > 0; aw_closed(i); aw_finds(1, 2, i);
        some += aw_mesh_arch(i, i) > 0; some += aw_mesh_gate(i, i) > 0; some += aw_prowling(i, 1380000) > 0;
        for (int k : kOdd) {
            some += aw_plants(i, k, 1) > 0; some += aw_mesh_plant(i, k, 2, 0) > 0; some += aw_mesh_plant(0, i, k, 0) > 0;
            some += aw_mesh_town(i, k, 4, 0, 0, 0, 1) > 0; some += aw_mesh_town(0, i, k > 64 ? 4 : k, 0, 0, 0, 1) > 0;
            some += aw_chunk(0, 0, 64, i > 256 ? i : i % 9, k) > 0;
        }
    }
    for (double v : {kNan, kInf, -kInf, 0.0, -1.0, 1e300, -1e300, 5000.0, -5000.0}) {
        aw_height(v, 0); aw_height(0, v); aw_slope(v, v); aw_zone(v, v); aw_level(v, v); aw_mesh_beast("silt_otter", v, 0); aw_hull(v);
        some += aw_watch(v) > 0; some += aw_prowling(5, v) > 0; some += aw_prowlers(v) > 0;
        aw_chunk(v, 0, 64, 4, 0); aw_chunk(0, v, 64, 4, 2); aw_chunk(0, 0, v, 4, 1); aw_mesh_town(0, 0, 2, v, 0, 0, 1);
    }
    aw_mesh_door(nullptr, 0); aw_mesh_door("inconnu", 0); aw_mesh_find(nullptr); aw_mesh_find("?"); aw_mesh_node(nullptr, 0); aw_mesh_beast(nullptr, 1, 0); aw_mesh_beast("?", 1, 0);
    aw_describe(); aw_text_size(); aw_solids(); aw_floors(); aw_litter(); aw_plants_data(); aw_floats(); aw_ints(); aw_mesh_pos(); aw_mesh_idx_count(); aw_eyes(); aw_beards(); aw_error();
    return some;
}

// Une dalle et le bas de sa jupe, le long de son bord ouest ou est, tous les `step` mètres.
struct Side { std::vector<float> top, hem; };
static Side side(double x0, double y0, double size, int n, int sheet, bool east) {
    Side s;
    if (aw_chunk(x0, y0, size, n, sheet) < 0) return s;
    const float *v = aw_chunk_geometry(), *e = aw_chunk_edge();
    for (int j = 0; j <= n; ++j) {
        s.top.push_back(v[(size_t(j) * size_t(n + 1) + size_t(east ? n : 0)) * 6 + 2]);
        s.hem.push_back(e[size_t(east ? n + j : (4 * n - j) % (4 * n))]);
    }
    return s;
}
static double along(const std::vector<float>& v, double t) {
    const double at = t * double(v.size() - 1); const size_t i = at >= double(v.size() - 1) ? v.size() - 2 : size_t(at);
    return v[i] + (v[i + 1] - v[i]) * (at - double(i));
}
// Entre deux dalles de finesses différentes, la jupe de la plus haute descend toujours sous la plus basse : aucun jour ne passe.
static double slit(int n, int sheet) {
    double worst = -1e9;
    for (double size : {504.0, 252.0, 126.0}) for (double x = -2016 + size; x < 2016; x += size) for (double y = -2016; y < 2016; y += size) {
        if (size < 200 && (int((x + 2016) / size) & 1) == (sheet & 1)) continue;   // hors des volumes, les deux nappes sont la même : une colonne sur deux chacune
        const Side a = side(x - size, y, size, n, sheet, true);
        for (int half = 0; half < 3; ++half) {   // la voisine a la même taille, puis deux dalles deux fois plus petites
            const double s = half ? size / 2 : size, from = half == 2 ? size / 2 : 0;
            const Side b = side(x, y + from, s, n, sheet, false);
            for (int k = 0; k <= 4 * n; ++k) {
                const double t = double(k) / (4 * n), u = (from + t * s) / size;
                const double za = along(a.top, u), zb = along(b.top, t), gap = za > zb ? along(a.hem, u) - zb : along(b.hem, t) - za;
                if (std::fabs(za - zb) > 0.01 && za > -4 && zb > -4) worst = gap > worst ? gap : worst;
            }
        }
    }
    return worst;
}

// Six ruisseaux dessinés à la main : la vraie carte n'en a que des bons, et le refus de chaque défaut doit pourtant être essayé.
static void streams() {
    using namespace aelyra::world;
    const auto river = [](std::vector<V3> pts, double dug = 1) { River r; r.width.assign(pts.size(), 3); r.pts = std::move(pts); r.dug = dug; return r; };
    Fall leap; leap.top = {500, 0, 200};
    const std::vector<Fall> falls{leap};
    const std::vector<River> all{
        river({{0, 0, 40}, {50, 0, 20}, {100, 0, 0.1}}),          // 0 : jusqu'à la mer
        river({{40, 60, 60}, {45, 30, 35}, {50, 5, 20.5}}),       // 1 : dans le ruisseau 0
        river({{0, 900, 40}, {50, 900, 30}, {100, 900, 25}}),     // 2 : au milieu d'un pré
        river({{0, 700, 40}, {50, 700, 30}, {100, 700, 31}, {150, 700, 0}}),   // 3 : il remonte
        river({{0, 500, 40}, {50, 500, 20}, {100, 500, 0}}, 9),   // 4 : neuf mètres sous la berge
        river({{400, 0, 210}, {500, 0, 200}}, 12),                // 5 : il saute ; son entaille perce le rebord
    };
    const char* said[] = {nullptr, nullptr, "ne mène nulle part", "remonte", "creuse une tranchée", nullptr};
    for (size_t i = 0; i < all.size(); ++i) {
        bool above = false;
        const char* fault = stream_fault(i, all, falls, false, &above);
        expect(std::string(fault ? fault : "") == (said[i] ? said[i] : "") && above == (i == 5), "un ruisseau est jugé sur son cours", (long long)i);
    }
    expect(!stream_fault(2, all, falls, true), "un gouffre avale le ruisseau du pré");
    expect(stream_fault(0, {River()}, {}, false), "un ruisseau sans eau est refusé");
}

int main(int argc, char** argv) {
    if (argc < 2) { puts("usage : api_bounds tables.json"); return 2; }
    streams();
    expect(storm() == 0, "sans monde, tout est vide");
    expect(aw_begin(nullptr, 0, 0, 0, 0) == 0, "tables absentes refusées");
    expect(aw_begin("{", 1, 0, 0, 0) == 0, "tables illisibles refusées");
    expect(aw_chunk(0, 0, 64, 8, 0) == -1 && aw_grid(0) == nullptr, "après un refus, rien n'est lisible");
    std::ifstream f(argv[1], std::ios::binary); std::stringstream ss; ss << f.rdbuf(); const std::string t = ss.str();
    const int stages = aw_begin(t.data(), uint32_t(t.size()), 0, 0, 0);
    expect(stages > 0, "les tables du dépôt passent", stages);
    if (!stages) { printf("%s\n", aw_error()); return 1; }
    expect(!aw_stage(1), "une étape ne se saute pas"); expect(!aw_stage(-1), "pas d'étape avant la première");
    expect(aw_grid(0) == nullptr, "aucune grille avant la fin"); expect(!*aw_describe(), "aucune description avant la fin"); expect(aw_chunk(0, 0, 64, 8, 0) == -1, "aucune dalle avant la fin");
    for (int i = 0; i < stages; ++i) { expect(aw_stage(i), "chaque étape se fait une fois", i); expect(!aw_stage(i), "aucune étape ne se refait", i); }
    expect(!aw_stage(stages), "pas d'étape après la dernière");
    expect(*aw_describe() != 0, "la description existe");
    expect(storm() > 100, "avec un monde, les vrais indices répondent");
    for (int i = 0; i < 8; ++i) expect(aw_grid(i) != nullptr, "les huit grilles existent", i);
    expect(aw_grid(8) == nullptr && aw_grid(-1) == nullptr, "pas de neuvième grille");
    // Les dalles : relire le dernier sommet de chaque tableau.
    for (int sheet = 0; sheet < 3; ++sheet) for (int n : {1, 8, 32, 256}) {
        const int hung = aw_chunk(700, -500, 504, n, sheet); const size_t last = size_t(n + 1) * size_t(n + 1) - 1;
        expect(hung >= 0 && std::isfinite(aw_chunk_geometry()[last * 6 + 5]) && (aw_chunk_matter()[last * 12 + 11] == 0 || aw_chunk_matter()[last * 12 + 11] == 255), "dernier sommet lisible", n);
        bool sound = std::isfinite(aw_chunk_edge()[size_t(4 * n) - 1]);
        for (size_t k = 0; k <= last; ++k) {   // on marche sur le sol dessiné, ou au plus un pas et demi au-dessus de lui, là où il plonge sous la peau
            const float walk = aw_chunk_walk()[k], drawn = aw_chunk_geometry()[k * 6 + 2];
            sound = sound && walk - drawn > -0.01f && walk - drawn < (sheet ? 0.01f : 1.61f) && (!sheet || aw_chunk_matter()[k * 12 + 11] == 0);
        }
        expect(sound, "on marche sur le sol dessiné", n * 10 + sheet);
    }
    expect(aw_chunk(0, 0, 64, 0, 0) == -1 && aw_chunk(0, 0, 64, 257, 0) == -1 && aw_chunk(0, 0, 64, 8, 3) == -1, "dalles hors mesure refusées");
    for (int sheet = 1; sheet < 3; ++sheet) { const double gap = slit(32, sheet); expect(gap <= 0, "aucun jour entre deux dalles, en centimètres", (long long)(gap * 100)); }
    expect(aw_chunk(0, 0, 64, 1, 0) >= 0 && std::isfinite(aw_chunk_edge()[3]), "la jupe d'une dalle d'un seul carreau");
    // La forêt : relire le dernier nombre de chaque couche.
    for (int layer = 0; layer < 4; ++layer) { const int n = aw_forest(layer); expect(n > 1000, "une couche de forêt", n); }
    // Chaque sorte de modèle, relu en entier.
    expect(whole(aw_mesh_plant(0, 0, 0, 1)), "une plante"); expect(whole(aw_mesh_ruin(0, 1)), "une ruine"); expect(whole(aw_mesh_town(0, 0, 8, 0, 0, 0, 1)), "des maisons");
    expect(whole(aw_mesh_crossing(0, 1)), "une passerelle"); expect(whole(aw_mesh_fence(0, 1)), "un enclos"); expect(whole(aw_mesh_arch(1, 1)), "une arche");
    expect(whole(aw_mesh_gate(0, 1)), "un seuil"); expect(whole(aw_mesh_door("inconnu", 1)), "une entrée de donjon"); expect(whole(aw_mesh_find("rare")), "une trouvaille");
    expect(whole(aw_mesh_node("rock", 1)), "une récolte"); expect(whole(aw_mesh_beast("silt_otter", 3, 1)), "une bête");
    expect(*aw_dungeon(0, 7, 0) != 0 && whole(aw_mesh_dungeon(1)), "un donjon");
    // La nuit : un jour de 1 440 000 ms. Personne dehors à midi ni au crépuscule ; au cœur de la nuit, chaque bête est dans une zone où l'on rôde.
    const double noon = 720000, dusk = 1230000, heart = 1410000, year = 365 * 1440000.0;
    expect(aw_watch(noon) == 0 && aw_watch(dusk) == 1 && aw_watch(heart) == 3 && aw_watch(1440000 + 330000) == 5, "les moments de la nuit");
    expect(aw_prowlers(noon) == 0 && aw_prowlers(dusk) == 0, "personne dehors avant la nuit");
    for (double t : {heart, heart + year, heart + 50 * year}) {
        const int out = aw_prowlers(t);
        expect(out > 60, "des meutes dehors au cœur de la nuit", out);
        bool sound = true;
        for (int i = 0; i < out * 7; ++i) sound = sound && std::isfinite(aw_floats()[i]);
        const std::vector<float> beasts(aw_floats(), aw_floats() + size_t(out) * 7);
        for (size_t i = 0; i < size_t(out); ++i) sound = sound && aw_prowling(aw_zone(beasts[7 * i + 3], beasts[7 * i + 4]), t) == int(beasts[7 * i + 2]);
        expect(sound, "chaque bête est dans une zone où l'on rôde", out);
    }
    for (double v : {kNan, kInf, -kInf, -1.0, 1e300}) expect(!aw_watch(v) && !aw_prowling(5, v) && !aw_prowlers(v), "une heure absurde est le plein jour");
    // La peau : les facettes ne visent que des sommets qui existent.
    const int skin = aw_hull(4); const int hair = aw_beards(); const uint32_t* idx = aw_hull_idx(); uint32_t top = 0;
    for (uint32_t i = 0; i < aw_hull_idx_count(); ++i) top = idx[i] > top ? idx[i] : top;
    expect(skin > 50000 && int(top) < skin, "peau du Titan", skin); expect(hair > 200, "mousses pendantes", hair);
    for (int i = 0; i < skin * 10; ++i) if (!std::isfinite(aw_hull_geometry()[i])) { expect(false, "peau finie", i); break; }
    int shares = 0;
    for (int i = 0; i < skin; ++i) { int sum = 0; for (int k = 0; k < 8; ++k) sum += aw_hull_matter()[i * 16 + k]; shares += sum != 255; }
    expect(shares == 0, "chaque sommet de la peau a sa matière entière", shares);
    expect(aw_hull(1) == 0 && aw_hull(9) == 0, "finesse hors mesure refusée"); expect(aw_eyes() == 2, "deux yeux");
    printf("%d essais, %d ratés\n", seen, bad);
    return bad ? 1 : 0;
}
