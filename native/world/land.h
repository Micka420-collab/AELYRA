// Les terres de la Ronde : seize kilomètres de pays autour d'Oréa, et l'anneau creusé par huit cents ans de pas.
// Repère du monde : origine au milieu de la Fracture, x vers l'est, y vers le sud, z vers le haut, mer à zéro.
// À l'intérieur du carré d'Oréa, la carte détaillée fait foi ; autour, ce fichier.
#pragma once
#include <array>
#include <string>
#include <vector>

#include "city.h"

namespace aelyra::world {

struct Country { std::string id, name, biome, zone; int side = 1; double from = 0, to = 24; int look = 0; };

// Range des disques par dalles de 128 m, pour ne regarder que les voisins.
class Tiles {
public:
    Tiles() : start_(size_t(kN) * kN + 1, 0) {}
    template <class At> void build(size_t count, At at) {  // at(i) rend {centre, portée}
        start_.assign(size_t(kN) * kN + 1, 0);
        for (int pass = 0; pass < 2; ++pass) {
            for (size_t i = 0; i < count; ++i) {
                const V3 d = at(i);
                for (int y = tile(d.y - d.z); y <= tile(d.y + d.z); ++y) for (int x = tile(d.x - d.z); x <= tile(d.x + d.z); ++x) {
                    const size_t k = size_t(y) * kN + size_t(x);
                    if (pass) ids_[start_[k + 1]++] = uint32_t(i); else ++start_[k + 1];
                }
            }
            if (pass) break;
            // Somme décalée d'une case : la seconde passe ramène chaque début à sa place.
            uint32_t sum = 0;
            for (uint32_t& s : start_) { const uint32_t n = s; s = sum; sum += n; }
            ids_.assign(sum, 0);
        }
    }
    const uint32_t* begin(double x, double y) const { return ids_.data() + start_[slot(x, y)]; }
    const uint32_t* end(double x, double y) const { return ids_.data() + start_[slot(x, y) + 1]; }

private:
    static constexpr int kN = 128;  // ± 8 192 m
    static int tile(double v) { const int t = int(std::floor(v / 128)) + kN / 2; return t < 0 ? 0 : (t >= kN ? kN - 1 : t); }
    static size_t slot(double x, double y) { return size_t(tile(y)) * kN + size_t(tile(x)); }
    std::vector<uint32_t> start_, ids_;
};

// Un lieu bâti hors d'Oréa : halte, étape du Chemin du Milieu, belvédère de la Fracture. Pièces dans le repère du monde.
struct Outpost { std::string id, name, kind; int stop = -1; V2 p; double yaw = 0, z = 0, r = 60; std::vector<Piece> pieces; };
struct Trail { std::string id, name; double width = 3.6; std::vector<V3> pts; };
// Là où une nacelle se pose pendant un arrêt.
struct Landing { int stop = 0, walker = 0; V2 p; double yaw = 0, z = 0; };

class Land {
public:
    static constexpr int kN = 1009;                 // nœuds de 16 m : 16 128 m
    static constexpr double kCell = 16, kNowhere = -1e9;

    std::string error;
    uint64_t seed = 0;
    const World* orea = nullptr;
    Ronde ronde;
    std::vector<City> cities;
    std::vector<Country> countries;
    std::vector<Footprint> prints;

    // `w` doit rester vivant : la carte d'Oréa est consultée à chaque point de son carré.
    bool begin(const Json& bundle, const World& w);
    int stage_count() const;
    const char* stage_name(int stage) const;
    void run_stage(int stage);
    void run() { for (int i = 0; i < stage_count(); ++i) run_stage(i); }

    double height(double x, double y) const;
    double slope(double x, double y) const { return hypot2(height(x + 1, y) - height(x - 1, y), height(x, y + 1) - height(x, y - 1)) / 2; }
    // Niveau de l'eau à cet endroit : la mer, ou le lac d'une empreinte. kNowhere quand il n'y en a pas.
    double water(double x, double y) const;
    void surface(double x, double y, double slope_here, uint8_t out[World::kLayers]) const;
    int country_at(double x, double y) const;       // -1 dans le carré d'Oréa
    bool in_orea(double x, double y, double margin = 0) const { return dabs(x - ronde.orea.x) < 2016 - margin && dabs(y - ronde.orea.y) < 2016 - margin; }

    std::vector<River> rivers;
    std::vector<Outpost> outposts;
    std::vector<Trail> trails;                      // le premier est le Chemin du Milieu, en boucle
    std::vector<Landing> landings;
    std::vector<Arch> arches;                       // quatre paires, d'un croisement au suivant ; zone_a et zone_b sont des arrêts
    std::vector<Pad> pads;
    City lauze;                                     // le village au pied d'Oréa, dans son propre repère
    V2 lauze_p; double lauze_yaw = 0, lauze_z = 14, lauze_r = 168;

    // Où l'on est par rapport à la Ronde : écart signé à la ligne médiane, demi-écart des pistes, sol des pistes.
    struct Belt { double off = 0, gap = 0, z = 0; };
    Belt belt(double x, double y) const { return {off_.linear(x, y), gap_.linear(x, y), lane_z_.linear(x, y)}; }
    // Le point du Chemin du Milieu à cet angle.
    V2 milieu(double angle) const;
    // Hauteur où une nacelle se pose, d'après le sol des pistes : au sec, ou au-dessus de la marée haute.
    static bool wet(double lane_z) { return lane_z < 1.2; }
    static double landing_z(double lane_z) { return wet(lane_z) ? 1.8 : lane_z + 0.2; }
    std::vector<Solid> solids() const;
    std::vector<Floor> floors() const;
    std::vector<Check> prove() const;
    uint64_t fingerprint() const;                   // identique sur toutes les machines, comme celle d'Oréa
    // Niveau du lac laissé dans une empreinte, dont z est le fond.
    static double pond(const Footprint& f) { return f.z + f.depth - 1.2; }

private:
    double relief(V2 p) const;                      // ce que l'érosion doit sculpter
    double fracture_edge(double angle) const;
    double lane_floor(V2 p, const Belt& b, double& weight) const;
    double lauze_shelter(V2 p) const { return 1 - smooth(lauze_r + 70, lauze_r + 300, dist(p, lauze_p)); }
    double meander(double angle, double half) const;
    void stage_sites();
    void build_stop(int stop);
    void build_milieu();
    void build_jetty();
    void build_lauze();
    bool load_sites();
    void index_pads();
    void lay(Trail t, const std::vector<V2>& line);   // pose un sentier sur le terrain, sans marche ni falaise
    bool blaze(const std::string& id, const std::string& name, V2 a, V2 b);  // ouvre un sentier : le plus court à flanc doux
    double cold(double y) const { return smooth(snow_lo_, snow_hi_, y); }
    uint32_t s32(uint32_t salt) const { return uint32_t(mix64(seed ^ (uint64_t(salt) << 32))); }

    Json table_, plots_, zones_, cities_, ronde_;
    Loop bank_[2], rough_[2], open_;                // 0 : dehors, 1 : dedans
    double ridge_h_ = 9, lane_half_ = 246, ridge_slope_ = 16;
    double fr_ = 900, fw_ = 130, fdepth_ = 430, flip_ = 16, fsea_ = -3, breach_ = 2150;
    double sea_r_ = 2790, sea_w_ = 260, sea_z_ = 45, spring_ = 0.9e6;
    double snow_lo_ = -3000, snow_hi_ = -5400;
    std::vector<std::array<double, World::kLayers>> looks_;
    std::vector<std::string> look_ids_;
    int look(const std::string& id) const;
    bool gap_too_small() const { for (double g : ronde.ring.half_gap.c) if (g < lane_half_ + ridge_slope_ + 20) return true; return false; }  // il faut la place d'une halte
    Grid<float> off_, gap_, lane_z_;                // 32 m
    Grid<float> coarse_, coarse_target_, hard_;     // 32 m
    Grid<float> base_;                              // 16 m
    double crest_ = 54, crest_at_ = 330;
    double lamp_step_ = 120, milieu_w_ = 4.4, jetty_z_ = 1.9, jetty_w_ = 4.4;
    int bench_every_ = 4, shelter_every_ = 8;       // bancs et abris du Chemin du Milieu, comptés en lampes
    V2 jetty_from_, jetty_bend_;                    // repère d'Oréa
    Tiles near_print_, near_river_, near_pad_, near_trail_;
    struct Step { V3 a, b; double w = 3.6; };
    std::vector<Step> steps_;                       // tronçons de sentier
    struct Reach { V3 a, b; double wa = 0, wb = 0; };
    std::vector<Reach> reaches_;                    // tronçons de rivière
    bool river_at(double x, double y, double& d, double& z, double& w) const;
};

std::string describe(const Land& l);

}  // namespace aelyra::world
