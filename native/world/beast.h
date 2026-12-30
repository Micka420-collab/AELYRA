// Mannequins : des volumes simples, à la taille des espèces, pour voir où elles vivent. Pas les modèles du jeu.
#pragma once
#include <string>

#include "mesh.h"
#include "../combat/json.h"

namespace aelyra::world {

struct Mannequin {
    std::string id, plan, horn, back, arms, head_kind;
    Ink body, second, glow;
    double stance = 0.4, girth = 0.35, neck = 0.2, head = 0.16, tail = 0.2, bulk = 1, claws = 0;
    int legs = 8;
    bool robe = false, tall = false, lit = false;
};

bool load_mannequins(const Json& table, std::vector<Mannequin>& out, std::string& error);
// uv.y porte l'animation : positif, une patte (balancement selon x) ; négatif, une aile (battement selon z). uv.x est la phase.
Mesh beast_mesh(const Mannequin& s, double length, int detail);

}  // namespace aelyra::world
