// Ce que vise un joueur : quelle créature, quel allié, quel endroit du sol. Calcul pur, chez lui, sans dépendance à Unreal.
//
// Rien ici ne décide d'un coup : le serveur vérifie tout de nouveau (native/zone). Se tromper coûte une visée, jamais une règle.
// Distances en mètres, z vers le haut.
#pragma once
#include <cstdint>
#include <functional>
#include <vector>

#include "combat/combat.h"

namespace aelyra {
namespace aim {

struct Point { double x = 0, y = 0, z = 0; };

// Le joueur et sa caméra. `look` est de longueur 1.
struct Sight { Point eyes, look, feet; };

// Un corps que l'on peut viser.
struct Mark { uint32_t key = 0; Point feet; double radius = .4; bool down = false; };

// Confort de visée, à régler sans toucher aux règles.
struct Feel {
    double sight = 40, lose = 46;           // choisir une cible jusque-là ; la garder un peu plus loin
    double front = .2;                      // cosinus de ce qui est « devant »
    double snap = 1, snap_deg = 8;          // le regard passe assez près d'une créature pour que le sort tombe sur elle
    double threat = 12;                     // une créature plus loin n'est ni à parer ni à fuir
};

// Ce qu'une technique demande à celui qui la lance.
enum class Need {
    Nothing,                                // elle part comme elle est
    Turn,                                   // faire face à la menace : garde, recul
    Flee,                                   // immobile, s'écarter de la menace
    Ahead,                                  // immobile, partir vers le regard
    Foe,                                    // une créature précise
    Front,                                  // une direction
    Friend,                                 // un allié, ou soi
    Ground,                                 // un endroit du sol
};
Need need(const Ability& ability);
double reach(const Ability& ability);       // jusqu'où elle touche : portée, ou rayon pour ce qui tourne autour de soi

using Seen = std::function<bool(const Mark&)>;  // un rayon de vue par appel : seuls les premiers choix sont interrogés

struct Choice { uint32_t key = 0; bool within = false; };  // key 0 : personne

// La créature que ce coup doit viser. `held` est la cible affichée ; `locked`, celle que le joueur a choisie lui-même.
// Une créature qui mord passe avant une cible hors d'atteinte, mais une cible choisie reste choisie.
Choice foe(const Sight& sight, const std::vector<Mark>& marks, double reach, uint32_t held, bool locked, const Seen& seen, const Feel& feel = {});
// Toutes les créatures devant soi, de la plus évidente à la moins évidente ; celles qu'un mur cache viennent en dernier.
std::vector<uint32_t> order(const Sight& sight, const std::vector<Mark>& marks, const Seen& seen, const Feel& feel = {});
bool holds(const Sight& sight, const Mark& mark, const Feel& feel = {});  // la cible affichée le reste

// L'allié qu'une aide vise. Zéro : soi-même. Une relève trouve la personne à terre sans qu'on la regarde.
uint32_t ally(const Sight& sight, const std::vector<Mark>& marks, double range, bool revives, const Seen& seen);

// Direction au sol, longueur 1.
Point away(const Sight& sight, const std::vector<Mark>& foes, const Feel& feel = {});
Point facing(const Sight& sight, const std::vector<Mark>& foes, uint32_t held, const Feel& feel = {});
Point ahead(const Sight& sight);

// Le regard part à hauteur du personnage : un mur entre la caméra et lui ne compte pas.
Point start(const Sight& sight);
// Où le regard tombe, ramené à portée. `probe` : ce point est en l'air, chercher le sol dessous. `rise` : dénivelé permis.
struct Landing { Point at; bool probe = false; };
Landing ground(const Sight& sight, const Point* hit, const Point& normal, double range, double rise);
// Le regard, arrêté en `end`, passe-t-il sur ce corps ?
bool onto(const Sight& sight, const Point& end, const Mark& mark, const Feel& feel = {});

}  // namespace aim
}  // namespace aelyra
