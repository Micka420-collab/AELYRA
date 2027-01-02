// La caméra d'un joueur : elle suit sans à-coup, ne traverse rien, et ne retarde jamais le regard.
//
// Sans Unreal, sans allocation : le jeu donne où est le corps et ce que l'on regarde, et un moyen de savoir si une bille passe d'un point à
// un autre. Seul le joueur qui regarde en a besoin ; aucune règle n'en dépend. Repère et unités de body/math.h : centimètres, Z en haut.
#pragma once
#include <functional>

#include "body/body.h"

namespace aelyra {
namespace camera {
using body::Vec;

struct Settings {                           // centimètres, secondes, degrés
    double arm = 420, aside = 40, above = 60;  // recul, décalage vers l'épaule, hauteur au-dessus du milieu du corps
    double step = .07, step_most = 45;      // les marches : demi-vie du rattrapage en hauteur, retard le plus grand
    double trail = .03, trail_most = 60;    // le corps prend un peu d'avance quand il file
    double enter = .06, leave = .16;        // avancer devant un mur qu'on voit venir ; reculer quand il n'y est plus
    double thin = 50, patience = .35;       // un poteau de 26 cm au plus, soit 50 avec la bille, ne ramène la caméra que s'il reste entre elle et le corps
    double whisker = 24;                    // de combien de degrés elle regarde de chaque côté pour voir venir un mur
    double sprint = 4, dash = 6, widen = .12;  // degrés de champ gagnés en courant, dans un élan ; demi-vie
    double giant = 250, back = .6, back_most = 520, frame = .5;  // un adversaire plus haut que `giant` se regarde de plus loin
    double hide = 32;                       // plus près que cela du corps, il ne se montre plus à son propre joueur
};

struct Scene {
    double dt = 0;
    Vec at;                                 // milieu du corps
    double yaw = 0, pitch = 0;              // ce que le joueur regarde, radians
    bool grounded = true, sprinting = false, dashing = false;
    bool eyes = false;                      // vue par les yeux
    double eyes_up = 64;
    double foe = 0, apart = 0;              // hauteur de l'adversaire choisi, et sa distance ; 0 sans adversaire
    bool calm = false;                      // « réduire les mouvements »
    Vec jolt;                               // ce qu'un coup ajoute à l'œil, déjà selon le réglage du joueur
};

struct View {
    Vec eye;
    double widen = 0;                       // degrés à ajouter au champ de vision
    bool hide = false;                      // l'œil est dans le corps : ne pas le dessiner pour ce joueur
};

// La part du trajet, de 0 à 1, qu'une bille de la taille de la caméra fait avant de toucher quelque chose.
using Free = std::function<double(const Vec& from, const Vec& to)>;

class Rig {
public:
    const View& step(const Settings& s, const Scene& now, const Free& free);
    void cut() { first_ = true; }           // après une téléportation
    double arm() const { return arm_.at; }
private:
    Vec at_, was_;
    body::Spring trail_;                    // retard à plat
    body::Spring1 rise_, arm_, side_, widen_, far_;  // retard de hauteur ; recul ; part de l'épaule ; champ ; recul de plus
    double behind_ = 0;                     // depuis quand un objet mince est entre l'œil et le corps
    bool first_ = true;
    View view_;
};

}  // namespace camera
}  // namespace aelyra
