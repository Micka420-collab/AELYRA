// Érosion et hydrologie sur une grille : l'eau sculpte le corps du Titan.
#pragma once
#include <vector>

#include "grid.h"

namespace aelyra::world {

// Écoulement complet : chaque nœud connaît son aval, même au fond d'une cuvette.
struct Flow {
    std::vector<int32_t> down;    // indice du nœud aval, -1 pour les exutoires
    std::vector<int32_t> order;   // de l'aval vers l'amont
    std::vector<float> filled;    // altitude après remplissage des cuvettes
    std::vector<float> area;      // surface drainée, en m²
};

// `sink` marque les nœuds qui absorbent l'eau (mer, gouffres). `wobble` non nul fait hésiter l'eau entre
// deux pentes proches : sans lui, les ravines s'alignent sur les huit directions de la grille.
void route_flow(const Grid<float>& h, const std::vector<uint8_t>& sink, uint32_t wobble, Flow& out);

struct ErodeParams {
    int iterations = 20;
    double strength = 0.012;   // entaille des cours d'eau
    double relax = 0.1;        // rappel vers le relief voulu par l'anatomie
    double talus_soft = 0.62;  // pente limite des sols meubles
    double talus_hard = 2.6;   // pente limite de la carapace nue
    uint32_t seed = 1;
};

// `target` est le relief anatomique, `hard` la dureté (0 à 1), `keep` les cuvettes à ne pas combler.
void erode(Grid<float>& h, const Grid<float>& target, const Grid<float>& hard, const std::vector<uint8_t>& keep, const ErodeParams& p);

// Plaines alluviales : le fond des vallées drainées s'aplatit et s'élargit avec le débit.
void widen_valleys(Grid<float>& h, const Flow& flow, const std::vector<uint8_t>& keep, double from_area);

// Bandes au sol (chemins, rivières) : distance exacte au segment le plus proche, sans l'escalier d'une grille.
struct Strip { V3 a, b; float wa = 0, wb = 0; };
class StripIndex {
public:
    // Range les segments par dalles de 16 m ; on ne pourra interroger qu'à moins de `reach` mètres.
    void build(std::vector<Strip> strips, double reach);
    bool nearest(double x, double y, double& d, double& z, double& w) const;
    bool empty() const { return strips_.empty(); }

private:
    static constexpr int kTiles = 256;
    double reach_ = 0;
    std::vector<Strip> strips_;
    std::vector<uint32_t> start_, ids_;
};

// Double la résolution d'un écart et l'ajoute au relief fin.
Grid<float> refine(const Grid<float>& coarse, const Grid<float>& coarse_target, const Grid<float>& fine_target);

}  // namespace aelyra::world
