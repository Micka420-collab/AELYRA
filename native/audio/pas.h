// Le pied des Titans, pour la musique : quand l'un d'eux passera au plus près de quelqu'un, et quand son pied se posera.
//
// Tout vient de la Ronde, qui est une fonction pure de l'heure du serveur : on connaît donc un pas une minute avant qu'il tombe,
// et l'orchestre a le temps de s'y préparer. C++17, sans exception ni RTTI.
#pragma once
#include <vector>

#include "../world/ronde.h"

namespace aelyra::audio {

// Un pied qui se pose. `distance` : du Titan à l'auditeur à cet instant, au sol, en mètres.
struct Step { bool ever = false; int walker = -1; double at = 0, distance = 0; };

class Steps {
public:
    explicit Steps(const world::Ronde& ronde);

    // Le pied qui tombe quand un Titan est au plus près de (x, y), s'il y passe entre `from` et `to`, à moins de `reach` mètres.
    // Rien s'il s'approche encore à la fin de la fenêtre : son heure viendra.
    Step closest(double x, double y, double from, double to, double reach) const;
    // Le dernier pas d'un Titan qui s'arrête entre `from` et `to`, à moins de `reach` mètres.
    Step halt(double x, double y, double from, double to, double reach) const;
    // Le premier pied qui se pose entre `from` et `to`, à moins de `reach` mètres : pour un passage au loin.
    Step first(double x, double y, double from, double to, double reach) const;
    // Le prochain pied tout proche, pour que la musique s'efface : distance de ce pied-là, pas du Titan, qui fait un kilomètre de long.
    Step under(double x, double y, double now, double ahead, double reach) const;
    double away(int walker, double x, double y, double at) const;      // du Titan à (x, y) à cet instant, au sol

private:
    // Le pied de ce Titan qui se pose le plus près de `when`, entre `from` et `to`.
    Step landing(int walker, double when, double from, double to) const;
    const world::Ronde& ronde_;
    mutable std::vector<world::Foot> feet_;      // gardé d'une question à l'autre : le jeu ne demande pas de mémoire en jouant
};

}  // namespace aelyra::audio
