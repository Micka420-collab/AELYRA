// Les animations d'une bête, calées sur ce que le serveur décide.
//
// Un homme se bat avec les gestes calculés (performer.h). Une bête a son squelette et ses animations à elle : ici se décide laquelle
// jouer, à quelle seconde et avec quel poids. Le coup touche à l'instant exact où la règle frappe, même si la bête est pressée ; une
// patte posée ne glisse pas, à toute allure ; un geste brisé n'arrive jamais jusqu'au coup ; un corps vaincu garde sa dernière image.
//
// Rien ne dépend d'Unreal. Mètres, secondes.
#pragma once

namespace aelyra {
namespace gesture {

// Durée de chaque animation, et vitesse à laquelle la marche et la course ont été faites. Une durée nulle : la bête ne l'a pas.
struct Paces {
    double idle = 0;
    double walk = 0, walk_speed = 0;
    double run = 0, run_speed = 0;
    double hit = 0;                     // un sursaut, ajouté par-dessus le reste
    double death = 0;
};

// L'animation d'une attaque. `strike` : seconde où elle touche ; nulle, celle de la règle.
struct Swing {
    double length = 0, strike = 0;
};

// Ce que la bête fait, d'après le serveur.
struct Prowl {
    double dt = 0;
    double speed = 0;                   // au sol ; négative quand elle recule
    double turn = 0;                    // vitesse de ses pattes quand elle pivote sur place
    bool alive = true, grounded = true;
    int serial = 0;                     // change à chaque attaque
    bool live = false;                  // l'attaque se prépare ou vient de partir ; faux dès qu'elle est finie ou brisée
    double since = 0, prepare = 0;      // depuis le début du geste ; durée avant le coup, pour cette attaque-ci
    Swing swing;
    bool touched = false;               // le coup a atteint quelqu'un
    double stop = .05;                  // arrêt du geste sur ce qu'il touche
};

struct Layer {
    double weight = 0, time = 0;
};

// `idle`, `walk` et `run` font 1 à eux trois. `swing` puis `death` les recouvrent ; `hit` s'ajoute.
struct Prowling {
    Layer idle, walk, run, swing, hit, death;
};

class Beast {
public:
    const Prowling& step(const Paces& paces, const Prowl& now);
    const Prowling& show() const { return out_; }
    void hit(double force, bool heavy);  // de 0 à 1 ; `heavy` : elle en perd son geste
    void reset() { *this = Beast(); }

private:
    void legs(const Paces& paces, const Prowl& now);
    void strike(const Prowl& now);

    Prowling out_;
    Swing swing_;
    double phase_ = 0;                  // de 0 à 1, le même pas pour la marche et la course
    double going_ = 0, running_ = 0;    // part de la marche sur le repos, de la course sur la marche
    double blow_ = 0, haste_ = 1;       // seconde du coup dans l'animation ; vitesse à laquelle elle se joue
    double force_ = 0;                  // sursaut à venir
    int serial_ = 0;
    bool fresh_ = true, swinging_ = false, broken_ = false, heavy_ = false;
};

}  // namespace gesture
}  // namespace aelyra
