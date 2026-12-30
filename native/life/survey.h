// Le relevé : tire d'une ville bâtie le plan où ses habitants vivront. Il mesure le décor tel qu'il est, avec les mêmes murs et
// les mêmes planchers que les joueurs : si la carte change, on refait le relevé et la vie suit.
#pragma once
#include "../world/land.h"
#include "plan.h"

namespace aelyra::life {

using world::V2;
using world::V3;

struct Scene {
    virtual ~Scene() = default;
    virtual double ground(V2 p) const = 0;                 // hauteur du sol nu ; world::City::kNowhere dans le vide
    double dry = -1e9;                                     // sous cette hauteur, l'eau de la marée haute
};
struct Exit { std::string road; std::vector<V3> pts; };    // une route qui part d'ici, du centre vers le lointain
struct Door { std::string tag; V2 p, inward; };            // une sortie sans route : ponton, nacelle, barque
struct Counter { std::string tag; V2 p; double yaw = 0; }; // un guichet déjà posé par le plan d'une ville
struct Order {
    std::string id, name, zone, kind;
    V2 centre, lo, hi;                                     // la grand-place, et le rectangle à relever
    double r = 60;                                         // rayon bâti
    std::vector<world::Piece> pieces;                      // les modules du lieu
    std::vector<world::Solid> solids;                      // tout ce qui arrête un corps, voisinage compris
    std::vector<world::Floor> floors;
    std::vector<Exit> exits;
    std::vector<Door> doors;
    std::vector<Counter> counters;
    std::vector<std::string> shops;                        // boutiques à loger, de la plus centrale à la plus lointaine
    uint64_t seed = 1;
};
// Faux et un motif si l'endroit ne peut pas vivre (aucune place, aucune maison qui s'atteigne).
bool survey(const Scene& scene, const Order& order, Plan& out, std::string& error);

// Les lieux habités d'une carte. `places` est la table design/data/life_places.json.
struct Surveyed { Plan plan; Order order; double z = 0; };
bool survey_world(const world::World& w, const Json& places, std::vector<Surveyed>& out, std::string& error);
bool survey_cities(const std::vector<world::City>& cities, const world::City* lauze, const Json& places, std::vector<Surveyed>& out, std::string& error);

}  // namespace aelyra::life
