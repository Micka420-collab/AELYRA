// La ville haute d'Oréa : les monuments que le récit pose, les terrasses taillées dans la carapace, les rues bordées de
// maisons. La table dit où et de quel style ; la graine choisit chaque maison, et chaque terrasse a son escalier.
#pragma once
#include <string>
#include <vector>

#include "../combat/json.h"
#include "grid.h"

namespace aelyra::world {

class Rim;
struct Recipe;

// Ce qu'une rangée de maisons tire au sort.
struct HouseStyle {
    std::string id;
    struct Pick { uint8_t part = 0; double weight = 0; };
    std::vector<Pick> picks;
    double wide[2] = {9, 13}, deep[2] = {9, 11}, tall[2] = {12, 18}, gap[2] = {0, 2}, garden = 0;
};
struct Quarter {
    std::string id, name;
    int zone = 0;
    V2 p;
    double r = 0;
    struct Item { uint8_t part = 0, variant = 0; V2 at; double yaw = 0, sx = 1, sy = 1, sz = 1, z = -1e9, lift = 0; };
    // Une rue : les maisons bordent un chemin déjà tracé, à `setback` mètres de la chaussée.
    struct Street { std::string path; double from = 0, to = 0, setback = 1; int side = 0, style = 0; };  // side : -1 gauche, 1 droite, 0 les deux
    // Un palier : un mur à `d` mètres du bord, un dallage profond de `depth`, des rangées de maisons, un escalier vers lui (`flights` à zéro : autant de volées qu'il en faut).
    struct Row { double at = 6, s0 = -1, s1 = -1; int style = 0; };
    struct Level { double d = 0, depth = 20, z = -1e9, stair = -1; int flights = 0; std::vector<Row> rows; };
    // `access` : là où le palier du haut rejoint la rue la plus proche.
    struct Terrace { double s0 = 0, s1 = 0, access = -1; std::vector<Level> levels; };
    struct Tree { std::string plant; V2 at; double yaw = 0, scale = 1, lift = 0; };
    struct Reserve { V2 p; double r = 0; };
    // Une liaison de `a` à `b` : volée de marches ou petit pont. Une altitude absente se lit sur le sol.
    struct Link { V2 a, b; double za = -1e9, zb = -1e9, width = 3.4; bool stone = true; };
    std::vector<Item> items;
    std::vector<Street> streets;
    std::vector<Terrace> terraces;
    std::vector<Tree> trees;
    std::vector<Reserve> reserve;   // là où le générateur ne pose ni terrain, ni ruine
    std::vector<Link> flights, bridges;
    std::vector<std::vector<V3>> lanes;  // cheminements voulus sur les quais et les escaliers posés à la main
};
struct UpperCity {
    std::vector<HouseStyle> styles;
    std::vector<Quarter> quarters;
    bool load(const Json& table, const Json& flora, const Recipe& recipe, std::string& error);
};

}  // namespace aelyra::world
