// Les villes portées par les Titans en marche. Une ville est immobile dans son propre repère : x vers la tête, y vers
// tribord, z vers le haut, origine au centre de la grand-place. C'est le paysage qui défile, pas la maison du joueur.
#pragma once
#include <string>
#include <vector>

#include "ronde.h"
#include "world.h"

namespace aelyra::world {

struct Square { std::string id, name; V2 p; double r = 0; bool open = false; };   // open : balcon, sans maison autour, tourné vers le paysage
struct Street { std::string id, name; double width = 6; std::vector<V2> pts; };
struct Ramp { V3 a, b; double width = 6; bool stairs = false; };
struct Spot { std::string id, name; V2 p; double yaw = 0; };             // guichet ou étal servi par quelqu'un, qui regarde vers +y
struct Prop { uint8_t kind = 0; V2 p; double yaw = 0; };                  // objet posé à la main
struct Landmark { std::string kind, name; V2 p; double r = 6, h = 40; };
struct CityTree { std::string species; V3 p; double yaw = 0, scale = 1; };

struct City {
    std::string id, zone, name, plan;
    double half_x = 208, half_y = 150, power = 4;                          // contour du plateau : une superellipse
    double upper = 12, ux0 = 0, ux1 = 0, uy0 = 0, uy1 = 0;                 // terrasse haute
    // Règle de construction des maisons du décor.
    double w_lo = 8, w_hi = 11, d_lo = 7, d_hi = 9, gap = 1.6, setback = 1, lamp_step = 22;
    int floors_lo = 1, floors_hi = 3;
    bool aloft = true;                                                     // faux pour un village : ni ponton, ni barque, ni terrasse
    bool pairs = false, mirror = false;                                    // maisons mitoyennes ; plan en miroir de part et d'autre de x
    std::vector<std::string> trees;
    double pier_root = 150, pier_reach = 245, pier_width = 24;
    V2 lift, berth;
    std::vector<Square> squares;
    std::vector<Street> streets;
    std::vector<Ramp> ramps;
    std::vector<Spot> spots;
    std::vector<Prop> props;
    std::vector<Plot> plots;                                               // z, dans le repère de la ville
    Landmark landmark, second;                                             // second : monument de la terrasse, facultatif
    V2 door;                                                               // porte de la nuque, si `has_door`
    bool has_door = false;
    // Produit par build().
    std::vector<Piece> pieces;
    std::vector<CityTree> grove;

    static constexpr double kNowhere = -1e9;
    bool inside(V2 p, double margin = 0) const;
    // Hauteur du sol de la ville, ou kNowhere dans le vide. Sur une rampe, la pente ; sur le ponton, zéro.
    double deck(V2 p) const;
    bool on_upper(V2 p) const { return aloft && p.x >= ux0 && p.x <= ux1 && p.y >= uy0 && p.y <= uy1; }
    std::vector<V2> outline(int points) const;
    struct Edge { V3 a, b; };                                              // parapet, à hauteur de hanche
    std::vector<Edge> edges() const;
    struct Gate { const char* id; const char* opens; V2 a, b; };           // barrière qui ne s'ouvre que lorsqu'il y a quelque chose derrière
    std::vector<Gate> gates() const;
    std::vector<Solid> solids() const;
    void build(uint64_t seed);
    // Tout s'atteint à pied depuis la grand-place : terrains, guichets, nacelles, barque, chaque porte de maison.
    std::vector<Check> prove() const;

private:
    struct Box { V2 p; double w, d, yaw; };
    static bool apart(const Box& a, const Box& b, double gap);
    bool street_clear(const Box& b, double margin, const Street* but = nullptr) const;
    bool room(const Box& b, double level, const std::vector<Box>& taken, double gap) const;
    std::vector<uint8_t> reach() const;
};

// Un plan de ville ou de village. `plots` peut être vide pour un village sans terrain à vendre.
bool load_city(const Json& plan, const Json& plots, City& out, std::string& error);
bool load_cities(const Json& table, const Json& plots, const Ronde& ronde, std::vector<City>& out, std::string& error);
std::string describe(const std::vector<City>& cities);

}  // namespace aelyra::world
