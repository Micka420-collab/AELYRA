// Ce qu'un corps montre, image par image : son repos, sa garde, sa marche, le geste de sa technique, l'esquive, le saut, le coup
// reçu, la mort ; puis ses pieds sur le sol et son poids.
//
// Rien ici ne décide. Le serveur dit quel geste est en cours, quand il frappe et s'il a touché ; le déplacement d'Unreal dit où est
// le corps. Un corps, un acteur, un seul fil à la fois ; les fiches (Book) se partagent entre tous. Après la première image, rien
// n'est alloué tant que le corps ne change pas de geste.
#pragma once
#include <functional>

#include "body/body.h"
#include "gesture/gait.h"

namespace aelyra {
namespace gesture {

enum class Act { None, Light, Guard, Parry, Heavy, Dodge, Cast, Stun, Thrown, Dead, Rise };

// Ce que le jeu sait de ce corps à cette image. Centimètres et radians, dans le monde ou tout repère stable sous les pieds.
struct Scene {
    double dt = 0;
    Vec at, velocity, floor = body::kUp;        // bas de la capsule, vitesse, normale de la face du sol
    double yaw = 0;                             // regard du corps
    bool grounded = true, lunging = false;      // `lunging` : esquive, charge, bond, recul
    bool feet = true;                           // faux de loin : les pieds ne cherchent plus le sol
    bool walls = true;                          // faux de loin : ni les mains ni l'arme ne cherchent les murs
    bool alive = true, fighting = false, stunned = false, thrown = false, guarding = false;
    const std::string* weapon = nullptr;        // « epee », « arc » ; nul à mains nues
    bool minding = false;                       // quelqu'un retient son attention : la tête le suit, dans ce que permet une nuque
    Vec focus;                                  // le visage ou le cœur de ce quelqu'un

    // La technique en cours. `serial` change à chaque geste ; un geste deviné puis confirmé garde le même.
    unsigned serial = 0;
    const Gesture* cast = nullptr;              // nul : rien à montrer
    bool live = false;                          // pas encore fini ni brisé
    double since = 0, prepare = 0;              // secondes depuis l'appui ; préparation comptée par le serveur
    bool touched = false;                       // le coup a touché quelqu'un
    double stop = .05;                          // arrêt du corps au contact
};

using Look = std::function<body::Ground(const body::Ray&)>;  // lance un rayon, dans le même repère

// L'arme glisse sur un mur, un pilier ou un plafond : de quoi jeter des étincelles et racler. Mètres, repère du corps.
struct Rub { bool on = false; Vec at, out; double speed = 0; };     // où, face touchée, vitesse de l'arme le long d'elle en m/s

struct Show {
    Placed body;                                // mètres, repère du corps ; marches avalées comprises
    Vec edge{1, 0, 0};                          // tranchant
    Act act = Act::None;
    const Gesture* gesture = nullptr;
    double time = 0;                            // seconde de la fiche
    double hips = 0;                            // lacet du bassin, degrés
    bool backward = false;                      // marche à reculons
    bool down[2] = {true, true};                // ce pied porte
    double fist[2] = {0, 0};                    // doigts refermés, de 0 à 1 : main droite, main gauche
    Rub rub;
};

class Performer {
public:
    explicit Performer(const body::Settings& s = {});
    void hit(const Vec& way, double force, bool heavy);      // sens du coup dans le monde, force de 0 à 1 ; `heavy` : le geste en est brisé
    void parry() { parry_ = true; }                          // garde parfaite
    // `under` : la pose d'un graphe d'animation, sur laquelle gestes et garde se posent ; nul, le corps marche tout seul.
    const Show& step(const Book& book, const Build& build, const Scene& s, const Look& look, const Placed* under = nullptr);
    const Show& show() const { return show_; }
    void reset();                                            // téléportation, réapparition, corps de nouveau visible

private:
    void choose(const Book& book, const Scene& s, const std::string& weapon, const Vec& way);
    void start(Act act, const Gesture* gesture, double fade);
    void lie(const Scene& s, const Look& look, double scale, bool ready, bool first, Placed& p);
    void stand(const Build& build, const Scene& s, const Look& look, double yaw, const Arm& arm, Placed& p);
    void face(const Build& build, const Scene& s, bool whole, bool first, Placed& p);
    void shelter(const Build& build, const Scene& s, const Look& look, bool first, Placed& p);
    void brace(const Build& build, const Scene& s, const Look& look, const Arm& arm, bool first, Placed& p, Vec& edge);
    void clear(const Build& build, const Scene& s, const Look& look, const Arm& arm, Placed& p, Vec& edge);
    double bed(const Vec& v) const { return raise_.at + rise_.at * v.x + bank_.at * v.y; }  // hauteur du sol sous ce point, mètres

    body::Settings s_;
    body::Lift lift_;
    body::Turn turn_;
    body::Weight weight_;
    body::Flinch flinch_;
    body::Footing footing_;
    Gait gait_;
    Player player_;
    Show show_;
    Pose pose_ = rest(), gap_{};                // pose montrée ; ce qui la séparait de la suivante quand le geste a changé
    double age_ = 1, fade_ = .1;
    std::string weapon_;
    Act act_ = Act::None;
    const Gesture* gesture_ = nullptr;
    double clock_ = 0, pause_ = -1;             // temps du geste ; seconde où il s'est arrêté sur sa cible
    unsigned serial_ = 0;
    bool lunging_ = false, heavy_ = false, light_ = false, parry_ = false, fresh_ = true;
    body::Spring1 ready_, moving_, air_, climb_, steady_, over_, legs_, grade_, toe_[2], aim_, lying_;
    body::Spring1 rise_, bank_, raise_;         // le sol sous le corps : sa pente devant et à droite, et ce dont il soulève un corps étendu
    body::Spring1 bend_[4], under_[2];             // genoux et coudes tournés hors du sol ; sol sous le bout de l'arme le plus bas
    body::Spring1 wring_[2][2];                 // coude, puis main libre, tournés pour qu'un avant-bras ne se torde pas ; droite, gauche
    body::Spring aside_, shift_, away_[2];             // ce dont la main tourne, et les poignets s'écartent, pour que rien ne traverse le corps
    body::Spring lean_, press_[2], back_;       // ce dont l'arme tourne, dont les mains et le buste reculent, devant un mur
    body::Spring1 glance_[2];                   // lacet et tangage que la tête ajoute à sa pose pour suivre quelqu'un
    bool minds_ = false;                        // il est devant, ou assez de côté pour ne pas lâcher des yeux
    int scrape_ = -1;                           // bout de l'arme qui touche un mur, et où il était dans le monde, en mètres
    Vec scraped_;
    Vec low_;                                   // bas du corps visible à l'image d'avant
};

// Ce que le corps occupe, sans la main ni l'avant-bras qui portent l'arme, et l'arme elle-même, en segments. Mètres, repère du corps.
struct Bulk { body::Volume part[9]; };     // jambes, ventre, poitrine, tête, haut du bras qui porte, haut de l'autre
Bulk bulk(const Build& build, const Placed& placed, const Arm& arm);
struct Shaft { Vec end[3][2]; int count = 0; };
Shaft shaft(const Placed& placed, const Vec& edge, const Arm& arm);
double inside(const Bulk& bulk, const Shaft& shaft, Vec* push = nullptr, Vec* where = nullptr);  // profondeur de l'arme dans le corps ; par où en sortir, et de quel point

// Le geste s'arrête un instant sur ce qu'il touche, puis rattrape. Seconde montrée, pour `t` secondes de la fiche et un arrêt à `at`.
double held(double t, double at, double stop);

}  // namespace gesture
}  // namespace aelyra
