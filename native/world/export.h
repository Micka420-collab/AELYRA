// Sorties du générateur : une description JSON complète, des calques bruts, des budgets par cellule.
#pragma once
#include <string>

#include "beast.h"
#include "flora.h"
#include "kit.h"
#include "world.h"

namespace aelyra::world {

std::string describe(const World& w);    // tout sauf les grilles ; mêmes octets sur toutes les machines
std::string describe(const Dungeon& d);

// Charge posée par une cellule World Partition de 128 m, et par la vue la plus lourde de la carte.
struct Budget {
    struct Cell { int x = 0, y = 0, trees = 0, shrubs = 0, rocks = 0, modules = 0, beasts = 0; };
    std::vector<Cell> cells;
    struct View { std::string profile; double share = 1; int instances = 0, triangles = 0, beasts = 0; V2 at; };
    std::vector<View> views;  // la pire vue sur 90 degrés, par profil graphique
};
Budget measure_budget(const World& w, const Flora& f);
std::string describe(const Budget& b);

std::string gltf_binary(const Mesh& m, const std::string& name);  // GLB autonome, couleurs aux sommets
// La peau du Titan en GLB. COLOR_0 : corne, minéral, mousse, pli. TEXCOORD_0 : écaille, carapace. TEXCOORD_1 : ombre propre, et 1
// là où l'on marche dessus.
std::string gltf_skin(const World::Peel& peel, const std::string& name);
std::string gltf_crust(const World::Crust& crust, const std::string& name);

}  // namespace aelyra::world
