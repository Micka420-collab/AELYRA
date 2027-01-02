// Arbres, feuilles, sous-bois et pierres : où ils poussent, et leur forme.
#pragma once
#include <string>
#include <vector>

#include "mesh.h"
#include "world.h"

namespace aelyra::world {

struct LeafSpec {
    std::string form = "none";   // palmate, pinnate, compound, lobed, needle, page, thorn, flame, none
    double width = 0.5, belly = 0.5, notch = 0, teeth = 0, size = 0.8;
    int lobes = 0;
};
struct TreeShape {
    std::string crown = "dome";  // dome, fan, umbrella, weep, flag, column, arc, candle, arm
    double height = 10, trunk = 0.4, crown_from = 0.3, bend = 0.2, flare = 1.5;
    int branches[2] = {8, 4}, twigs = 3, pods = 0;
    double angle[2] = {55, 45}, ratio[2] = {0.6, 0.5}, droop[2] = {0, 0};
};
enum class Layer : uint8_t { Tree, Shrub, Ground, Rock };
struct PlantSpec {
    std::string id, name, bark, leaves[4];
    Layer layer = Layer::Tree;
    double spacing = 8, scale_lo = 0.8, scale_hi = 1.2, wet_lo = 0, wet_hi = 1, slope_max = 0.8, alt_lo = 0, alt_hi = 500, clump = 60, clump_bias = 0;
    double fall[4] = {1, 1, 1, 1};
    bool hero = false;            // un arbre unique : quatre fois le budget d'un autre
    std::vector<double> density;  // par zone de la carte
    TreeShape shape;
    LeafSpec leaf;
};
struct Plant {
    uint8_t species = 0, variant = 0;
    float x = 0, y = 0, z = 0, yaw = 0, scale = 1, lean = 0, rank = 0;  // rank : seuil d'affichage, de 0 (toujours) à 1
};

class Flora {
public:
    std::vector<PlantSpec> species;
    int lod_budget[3] = {4500, 1400, 350};
    int cell_budget = 220;
    std::vector<std::pair<std::string, double>> profiles;

    bool load(const Json& table, const Recipe& recipe, std::string& error);

    // Plantes d'une dalle de 64 m. Chaque dalle se calcule seule, et deux dalles voisines s'accordent toujours.
    void cell(const World& w, int cx, int cy, Layer layer, std::vector<Plant>& out) const;
    static constexpr double kCellSize = 64;
    static constexpr int kCells = 63;        // de -2016 à 2016
    void forest(const World& w, Layer layer, std::vector<Plant>& out) const;  // toutes les dalles

    // Litière : les feuilles tombées sous les couronnes, sur la grille du sol (4 m). R, V, B : teinte des feuilles
    // mortes ; A : part du sol couverte en automne.
    void litter(const World& w, const std::vector<Plant>& trees, std::vector<uint8_t>& out) const;

    // Arbre complet. lod 0 à 2 ; `solid_leaves` découpe chaque feuille dans sa vraie forme (Nanite), sinon des bouquets plats.
    Mesh tree(int species, int variant, int lod, bool solid_leaves, uint64_t seed) const;
    Mesh rock(int species, int variant, int lod, uint64_t seed) const;
    Mesh shrub(int species, int variant, int lod, uint64_t seed) const;  // fougères, roseaux, herbes ; lod 0 ou 1
    Mesh plant(int species, int variant, int lod, bool solid_leaves, uint64_t seed) const;
    // Contour fermé d'une feuille : tige en (0, 0), pointe vers y = 1.
    std::vector<V2> leaf_outline(const LeafSpec& leaf, uint64_t seed) const;
};

}  // namespace aelyra::world
