// Donjons générés, avec la preuve qu'on peut toujours les finir.
#pragma once
#include <string>
#include <vector>

#include "../combat/json.h"
#include "grid.h"

namespace aelyra::world {

enum class RoomKind : uint8_t { Entrance, Passage, Arena, Boss, Key, Lever, Cache, Lore, Secret, Hub };
enum class LinkKind : uint8_t {
    Open,      // passage libre
    Key,       // porte à clé, `arg` = clé
    Lever,     // herse, `arg` = levier
    Cleared,   // s'ouvre quand la rencontre `arg` est gagnée
    Drop,      // saut : a vers b seulement
    Shortcut,  // raccourci : s'ouvre depuis b, puis reste ouvert
    Lift,      // monte-charge : comme un raccourci, mais vertical, donc sans couloir au sol
    Secret,    // passage caché, praticable mais jamais nécessaire
    LowTide,   // praticable à marée basse
    HighTide   // praticable à marée haute
};

struct Cell { int x = 0, y = 0; };
struct Room {
    RoomKind kind = RoomKind::Passage;
    int x = 0, y = 0, w = 2, h = 2;   // en cases de 4 m
    double z = 0;
    int encounter = -1, key = -1, lever = -1, depth = 0;
    bool round = false, checkpoint = false;
    bool tide_switch = false;
    int scene = -1;                   // scène écrite jouée ici, dans l'ordre de DungeonRules::scenes
};
struct Link {
    int a = 0, b = 0;
    LinkKind kind = LinkKind::Open;
    int arg = -1;
    std::vector<Cell> path;           // cases du couloir, de a vers b
};
// Une scène du récit. `encounter` la lie au combat qui porte le même nom, sinon elle se joue entre deux combats.
struct Scene { std::string id, name; int encounter = -1; };
struct DungeonRules {
    std::string id, name, theme, variant, keeper;  // keeper : nom du gardien final, celui du récit
    int encounters = 3, extras = 5;
    double arena_radius = 16;
    bool tide = false;
    std::vector<std::string> encounter_ids;
    std::vector<Scene> scenes;
};
struct DungeonProof {
    bool solvable = false, no_dead_end = false, ordered = false, all_rooms = false, geometry = false;
    bool scenes = false;               // toute partie traverse toutes les scènes, dans l'ordre, avant le gardien
    int states = 0, shortest = 0;      // pièces traversées au plus court, retour compris
    bool ok() const { return solvable && no_dead_end && ordered && all_rooms && geometry && scenes; }
};
struct Dungeon {
    std::string id, theme, variant;
    DungeonRules rules;                // scènes et combats, pour les nommer à l'export
    uint64_t seed = 0;
    int attempts = 0, keys = 0, levers = 0, encounters = 0;
    int width = 0, height = 0;         // cases
    int start = 0, boss = 0;
    double walk_m = 0;                 // longueur du chemin critique
    std::vector<Room> rooms;
    std::vector<Link> links;
    std::vector<int16_t> cells;        // -1 vide, i < 1000 pièce i, 1000 + l couloir l
    std::vector<std::string> patterns;
    DungeonProof proof;
};

constexpr double kDungeonCell = 4;
constexpr double kDungeonWall = 0.86;  // épaisseur du mur et du pied de ses côtes, de chaque côté d'une salle ronde
// Côté, en cases, de la plus petite salle ronde où un combat de ce rayon tient entre ses murs.
inline int arena_cells(double radius) {
    int n = 3;
    while (0.5 * n * kDungeonCell - kDungeonWall < radius) n += 2;
    return n;
}

Dungeon make_dungeon(const DungeonRules& rules, uint64_t seed);
DungeonProof prove(const Dungeon& d);
uint64_t fingerprint(const Dungeon& d);

}  // namespace aelyra::world
