// Le plan d'un lieu habité : par où l'on marche, où l'on s'arrête, par où l'on sort. Rien que des entiers, en millimètres et
// en 65 536es de tour : le même plan donne donc la même journée sur le serveur, dans Unreal et dans le navigateur.
#pragma once
#include <cstdint>
#include <string>
#include <vector>

#include "../combat/json.h"

namespace aelyra::life {

struct P3 { int32_t x = 0, y = 0, z = 0; };
int64_t isqrt(int64_t v);                                  // racine entière, arrondie vers le bas
inline int64_t span(P3 a, P3 b) { const int64_t x = int64_t(a.x) - b.x, y = int64_t(a.y) - b.y; return isqrt(x * x + y * y); }  // à plat

// Ce qu'un endroit permet de faire. Les métiers et les loisirs ne connaissent que ces mots : ils marchent dans toute ville.
enum class Kind : uint8_t { Home, Shop, Stall, Bench, Well, Circle, Ring, Dock, Boat, Crate, Lamp, Mast, Sign, View, Shelter, Hearth, Yard, Gate, Lot, Count };
extern const char* const kKindNames[];
int kind_of(const std::string& name);                      // -1 si inconnu
// Une place : derrière le comptoir, devant, à la porte… `Any` pour les endroits où toutes les places se valent.
enum class Role : uint8_t { Any, Keep, Front, Door };
struct Slot { P3 p; uint16_t yaw = 0; Role role = Role::Any; int32_t node = 0; };
struct Spot {
    std::string id, tag;                                   // tag : la boutique (tavern, forge…), la route d'un départ, la sorte d'un terrain
    Kind kind = Kind::Circle;
    P3 p;                                                  // ce que l'on regarde : le puits, l'étal, la mer
    uint16_t yaw = 0;
    bool roof = false;                                     // à l'abri de la pluie
    int32_t radius = 0;                                    // d'une ronde, d'un terrain
    int32_t piece = -1;                                    // le module bâti d'où vient l'endroit, pour l'affichage
    int32_t size = 0;                                      // étages d'une maison ; décimètres carrés d'un terrain
    int32_t needs = -1;                                    // le terrain qu'il faut avoir bâti pour que l'endroit serve
    std::vector<Slot> slots;
};
struct Node { P3 p; int32_t half = 0; };                   // half : jeu libre autour, corps déduit
struct Edge { int32_t a = 0, b = 0, length = 0, half = 0; };

struct Plan {
    std::string id, name, zone, kind;                      // kind : port, bourg, hameau, ville portée…
    std::vector<Node> nodes;
    std::vector<Edge> edges;
    std::vector<Spot> spots;
    std::string error;

    // Voisins de chaque nœud, rangés par numéro.
    struct Link { int32_t to, edge; };
    std::vector<int32_t> start;
    std::vector<Link> links;
    std::vector<int32_t> of[size_t(Kind::Count)];          // endroits de chaque sorte

    bool load(const Json& source);                         // refuse un plan abîmé, et dit lequel et pourquoi
    bool index();                                          // à rappeler après toute retouche ; vérifie aussi les liens
    std::string write() const;
    int find(const std::string& spot) const;
    int gate(const std::string& road) const;               // la porte par où passe cette route, -1 sinon
    uint64_t fingerprint() const;
};

// Les trajets d'un plan : un arbre par destination, calculé à la première demande et gardé. Trois octets par nœud.
class Routes {
public:
    void reset(const Plan& plan);
    // Distance approchée, par pas de 32 mm. kFar si l'on ne passe pas.
    static constexpr int32_t kFar = 0xFFFF * 32;
    int32_t distance(int from, int to);
    // Les nœuds de `from` à `to`, bouts compris, et la longueur exacte en millimètres. Faux si l'on ne passe pas.
    bool path(int from, int to, std::vector<int32_t>& nodes, std::vector<int32_t>& edges, int64_t& length);
    size_t trees() const { return count_; }

private:
    struct Tree { std::vector<uint16_t> far; std::vector<uint8_t> next; };
    const Tree& tree(int to);
    const Plan* plan_ = nullptr;
    std::vector<Tree> trees_;
    size_t count_ = 0;
};

}  // namespace aelyra::life
