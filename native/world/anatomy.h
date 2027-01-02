// Le corps d'un Titan vu comme un relief : échine, côtes, plaques, membres, plis.
#pragma once
#include <string>
#include <vector>

#include "../combat/json.h"
#include "grid.h"

namespace aelyra::world {

struct SpinePoint { V2 p; double crest = 0, north = 0, south = 0, arc = 0; V2 dir; };
struct LimbPoint { V2 p; double r = 0, h = 0; };
struct Limb { std::string id; std::vector<LimbPoint> path; int claws = 0; };
struct CarvePoint { V2 p; double w = 0, z = 0; };
struct Carve { std::string id; std::vector<CarvePoint> path; double wall = 1; V2 lo, hi; };
struct Basin { std::string id; V2 p; double r = 0, depth = 0, floor = 1e9; };
struct Isle { V2 p; double r = 0, h = 0, mesa = 0; };  // une plaque tombée, dressée dans la mer : falaises, et la forêt au sommet

struct Anatomy {
    std::vector<SpinePoint> spine;  // échantillonnée finement
    double arc_length = 1;
    std::vector<Limb> limbs;
    std::vector<Carve> carves;
    std::vector<Basin> basins;
    std::vector<Isle> isles;
    int rib_count = 0;
    double rib_from = 0, rib_to = 1, rib_height = 0, rib_sweep = 0;
    int vertebra_count = 0;
    double vertebra_height = 0, vertebra_width = 1;
    double plate_length = 300, plate_width = 250, plate_step = 0;

    bool load(const Json& j, std::string& error);
    void settle_basins(uint32_t seed);  // cale le fond des cuvettes sous le relief qui les entoure
};

struct BodySample {
    double h = 0;         // relief voulu par l'anatomie, en mètres
    double hard = 0.5;    // dureté de la roche, 0 à 1
    double coast = 0;     // distance signée à la côte : négative à terre
    double t = 0;         // position le long de l'échine, 0 à la queue, 1 au museau
    double u = 0;         // distance latérale relative, 0 à l'échine, 1 à la côte ; signe : + au sud
    double rib = 0;       // 0 à 1, crête de côte
    double seam = 1e9;    // distance à la couture entre deux plaques, en mètres
    uint32_t plate = 0;   // identifiant de plaque
    double limb = 0;      // 0 à 1, appartenance à un membre
    double shell = 0;     // 0 à 1, carapace nue : lames dorsales et bords de plaque
    double isle = 0;      // 0 à 1, falaise d'une plaque dressée
    double kept = 0;      // 0 à 1, promontoire posé à la main : l'érosion le laisse tel quel
};

BodySample sample_body(const Anatomy& a, uint32_t seed, V2 p);

}  // namespace aelyra::world
