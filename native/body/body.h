// Le corps visible d'un personnage : appuis, jambes, poids, coups reçus, hanches, et de quoi mesurer ce qui le traverse.
//
// Rien ici ne décide. La position, la vitesse et les dégâts viennent des règles et du déplacement d'Unreal ; on ne fait que poser
// un corps dessus, sur chaque machine, pour l'œil. Aucune fonction n'alloue ni ne touche à un état partagé : un corps, un jeu
// d'objets, un seul fil à la fois ; deux corps peuvent se calculer en même temps.
//
// Ordre, à chaque image : Lift place le corps visible ; Turn tourne le bassin et redresse le dos ; on relève alors les chevilles ;
// Weight et Flinch penchent le bassin et le dos, on relève les hanches ; on remplit Pace, Footing::probe dit quels rayons lancer,
// Footing::step les lit ; le bassin descend de `hips` ; enfin reach pour chaque jambe, et `tilt` pour chaque pied.
// À une téléportation, reset avant probe.
//
// La cadence reste à l'appelant : jouer la marche à la vitesse du corps, dans ce que l'animation supporte. Ce qui dépasse, un appui
// l'absorbe sans glisser tant que l'animation ne dérive pas de plus de deux fois `slip` pendant qu'il dure (environ 0,6 à 1,35 fois
// l'allure) ; au-delà, le pied quitte le sol plus tôt.
//
// « Monde » peut être tout repère stable sous les pieds : sur un pont qui bouge, donner le repère du pont.
#pragma once
#include "body/math.h"

namespace aelyra {
namespace body {

// Du confort pour l'œil, pas des règles. Les demi-vies sont le temps qu'un écart met à se réduire de moitié.
struct Settings {
    // Jambes
    double stretch = .995, fold = .25;      // la cheville reste entre ces parts de la longueur de la jambe
    double ease = .97;                      // le bassin descend dès cette part, pour que le genou ne claque pas en fin de course
    double drop = 45, heel = 8;             // descente maximale du bassin ; talon que le pied arrière lève avant que le bassin ne descende, cm
    // Appuis
    double low = 5, high = 9;               // cheville à moins de `low` cm de sa hauteur de repos : l'appui peut prendre ; au-delà de `high`, il lâche
    double slip = 18, twist = 35;           // écart avec l'animation qui libère un pied : cm (moitié sur place) et degrés
    double settle = 2.5;                    // écart sous lequel un pied qui se replace peut reprendre appui, cm
    double reach = 90;                      // un sol plus bas que ça, sous le corps, n'est pas pour ce pied
    double ahead = 70;                      // le pied en l'air cherche où il se posera, à cette distance au plus, cm
    double climb = 400;                     // vitesse maximale du bassin, cm/s
    double tilt = 30;                       // inclinaison maximale du pied, degrés
    double foot = .05, pelvis = .07, leave = .05;  // demi-vies : pied qui rejoint son but, bassin, passage du sol à l'air
    double teleport = 100;                  // un saut de plus que ça, en une image, n'est pas une marche, cm
    // Marches avalées d'un coup par la capsule
    double lift = .05, step = 50;           // demi-vie ; décalage maximal, cm. Un pied ne monte pas non plus sur plus haut que `step` d'un coup
    // Poids
    double lean = 7, lean_at = 1500;        // inclinaison maximale en degrés ; accélération qui en donne les sept dixièmes, cm/s²
    double weight = .09;                    // demi-vie
    double dip = 22, dip_from = 250, dip_at = 1100;  // écrasement maximal, cm ; chute où il commence, et où il est entier, cm/s
    // Coups reçus
    double flinch = 16, recoil = 5;         // dos en degrés, bassin en cm, au plus
    double blow = .07, busy = .25;          // demi-vie ; part gardée en plein geste
    // Hanches
    double hips = 75, back = 105;           // rotation maximale du bassin ; angle au-delà duquel on marche à reculons, degrés
    double turn = .09;                      // demi-vie
};

// Ressort amorti critique, résolu exactement : même chemin à 30 ou à 144 images par seconde, sans rebond ni dépassement depuis l'arrêt.
template <class T> struct Damped {
    T at{}, speed{};
    void step(const T& goal, double halflife, double dt) {
        if (!(dt > 0)) return;
        if (!(halflife > 1e-6)) { at = goal; speed = T{}; return; }
        const double y = 1.6783469900166605 / halflife, e = std::exp(-y * dt);
        const T gap = at - goal, push = speed + gap * y;
        at = goal + (gap + push * dt) * e;
        speed = (speed - push * (y * dt)) * e;
    }
    void kick(const T& impulse) { speed = speed + impulse; }
    // L'élan qui, depuis le repos, mène à cette distance avant de revenir.
    static T impulse(const T& peak, double halflife) { return peak * (1.6783469900166605 * 2.718281828459045 / halflife); }
};
using Spring = Damped<Vec>;
using Spring1 = Damped<double>;

// ---------------------------------------------------------------- jambe à deux os

struct Leg { Vec hip, knee, ankle; };       // pose animée, repère du corps

// `thigh` et `calf` se multiplient devant les rotations de la cuisse et du mollet, toutes deux dans le repère du corps :
// nouvelle = thigh * ancienne. Celle du mollet est complète, elle ne s'ajoute pas à celle de la cuisse.
struct Reach {
    Quat thigh, calf;
    Vec knee, ankle;                        // où ils sont maintenant
    double missing = 0;                     // distance restante jusqu'au but, cm
};
// De quel côté plie le genou animé ; `front` tranche quand la jambe est presque droite.
Vec pole(const Leg& leg, const Vec& front);
Reach reach(const Leg& leg, const Vec& goal, const Vec& side, const Settings& s);  // `side` : ce que rend `pole`

// ---------------------------------------------------------------- appuis

struct Ground { bool hit = false; Vec point, normal = kUp; };

struct Tread {
    Vec hip, ankle;                         // repère du monde : hanche une fois le corps penché, cheville comme l'animation la donne
    double length = 0;                      // cuisse et mollet, cm
    Ground ground, ahead, front;            // ce qu'ont touché les rayons `under`, `ahead` et `front` de `probe`
};

struct Pace {
    double dt = 0;
    bool grounded = true, dashing = false;  // `dashing` : esquive, bond, tout élan où l'animation garde ses jambes
    Vec at, velocity;                       // le bas du corps visible (décalage de Lift compris) et la vitesse du corps
    double lift = 0;                        // ce décalage, tel que Lift l'a rendu
    double yaw = 0;                         // lacet des hanches
    double sole = 9;                        // hauteur de la cheville quand le pied est à plat, cm
    Tread foot[2];
};

struct Plant {
    Vec ankle;                              // but de la cheville, monde ; en l'air, c'est la cheville animée
    Quat tilt;                              // à multiplier devant la rotation animée du pied, monde : pente, et lacet gardé par l'appui
    double weight = 0;                      // part du sol dans ce pied, déjà comptée dans `ankle` et `tilt`
    bool planted = false;
};
struct Stance { double hips = 0; Plant foot[2]; };  // `hips` : à ajouter à la hauteur du bassin, toujours négatif ou nul

// Un rayon à lancer de `from` vers `to` ; rien à lancer quand les deux se confondent. Un rayon qui part de l'intérieur d'un volume
// (bStartPenetrating) n'a rien touché : c'est ainsi qu'une caisse trop haute ne se prend pas pour une marche.
struct Ray {
    Vec from, to;
    bool idle() const { return !(length(to - from) > 1e-6); }
};

class Footing {
public:
    explicit Footing(const Settings& s = {}) : s_(s) {}
    // Sous le pied et là où il va se poser, de haut en bas ; `front`, à plat, trouve le mur ou la contremarche devant la pointe.
    // Un pied en appui ne demande que le premier. Sans `front`, la pointe peut entrer dans une marche ; sans `ahead`, le pied la découvre tard.
    struct Probe { Ray under, ahead, front; };
    Probe probe(int side, const Pace& pace) const;             // le même Pace que recevra `step`, rayons encore vides
    Stance step(const Pace& pace);
    void reset() { fresh_ = true; lead_ = 0; }                 // téléportation, réapparition, corps de nouveau visible

private:
    // Ce qui peut changer d'un coup d'une image à l'autre. La hauteur suit le reste sans retard et n'adoucit que ces changements.
    struct Floor { Ground ground; double over = 0, hop = 0; bool air = true; };
    // Ce que dit l'animation : cheville dans le repère du corps, sa hauteur, sa vitesse à plat et sa descente ; temps et trajet avant la pose.
    struct Flight { Vec local, flow, plan; double lift = 0, sink = 0, left = 0; };
    enum class Spot { Free, Nose, Short, Wall };
    struct Foot {
        Floor floor;                        // là où va le pied : le sol sous lui, et de combien monte celui où il se posera
        Ground under;                       // le sol qu'il surplombe vraiment
        bool planted = false, spent = false;  // en appui ; appui usé, à ne pas reprendre
        Spot spot = Spot::Free;             // où il se pose : là où l'animation va, sur un nez de marche, devant elle, devant un mur
        Flight fly;
        Vec hold, out, ankle;               // appui ; cheville rendue ; cheville animée
        Vec goal, edge;                     // écart voulu avec l'animation ; contremarche à passer
        double yaw = 0, aim = 0;            // lacet des hanches à l'appui ; hauteur du sol où il se posera
        double shift = 0, slide = 0, span = 0, heel = 0;  // décalage de la pose, le long du pied ; dérive de l'animation pendant ce contact, et sa durée ; talon levé
        Spring gap, normal;                 // écart à plat avec l'animation ; verticale du sol
        Spring1 rise, turn;                 // écart de hauteur ; écart de lacet
    };
    Flight flight(const Foot& f, const Vec& ankle, const Pace& pace) const;
    double height(const Floor& f, const Vec& at, double lift, const Pace& pace) const;
    double ceiling(const Vec& at, double base, double mine, const Pace& pace) const;
    double own(const Foot& f, const Vec& at, double base) const;
    Spring follow(const Foot& f, double dt) const;
    double aside(const Foot& f, const Vec& land, const Vec& face) const;
    Settings s_;
    Foot foot_[2];
    Spring1 hips_, weight_, climb_;         // bassin ; part du sol ; pente que gravit le corps
    Vec at_;                                // corps à l'image d'avant
    double base_ = 0;                       // bas de la capsule à l'image d'avant
    double lead_ = 0;                       // avance à prendre en se posant, le long de la marche : la moitié de la dérive du dernier appui
    bool fresh_ = true;
};

// ---------------------------------------------------------------- marches

// La capsule monte une marche en une image ; le corps visible, lui, la monte en douceur. Rend le décalage vertical du corps visible.
// Un saut n'est jamais absorbé ; ce qui restait d'une marche à cet instant finit de s'effacer, sans à-coup.
class Lift {
public:
    explicit Lift(const Settings& s = {}) : s_(s) {}
    // Bas de la capsule, et normale de la face du sol sous elle : ImpactNormal, jamais Normal. Contre une arête, celle-ci penche
    // comme la capsule, et la marche passerait pour une pente.
    double step(double dt, bool grounded, const Vec& at, const Vec& normal);
    void reset() { *this = Lift(s_); }

private:
    Settings s_;
    Spring1 rise_;
    Vec at_, normal_ = kUp;
    bool grounded_ = false;
};

// ---------------------------------------------------------------- poids

struct Heft { Angles lean; double dip = 0; };   // inclinaison du corps entier autour de ses pieds ; `dip` s'ajoute au bassin, négatif

class Weight {
public:
    explicit Weight(const Settings& s = {}) : s_(s) {}
    Heft step(double dt, bool grounded, const Vec& velocity, double yaw);     // vitesse dans le monde, vz compris
    void reset() { *this = Weight(s_); }

private:
    Settings s_;
    Spring flow_;
    Spring1 dip_;
    double fall_ = 0;
    bool fresh_ = true;
};

// ---------------------------------------------------------------- coups reçus

struct Jolt { Angles back; Vec hips; };     // repère du corps

class Flinch {
public:
    explicit Flinch(const Settings& s = {}) : s_(s) {}
    void hit(const Vec& way, double force);                    // sens du coup dans le monde : de qui frappe vers qui reçoit
    Jolt step(double dt, double yaw, double busy);             // `busy` de 0 à 1 : le corps est en plein geste
    void reset() { *this = Flinch(s_); }

private:
    Settings s_;
    Spring push_;
    Spring1 busy_;
};

// ---------------------------------------------------------------- hanches

// Lacets ; `backward` : jouer la marche à l'envers. Il tient jusqu'à ce que le corps s'arrête et que les hanches soient revenues.
struct Swing { double hips = 0, back = 0; bool backward = false; };

class Turn {
public:
    explicit Turn(const Settings& s = {}) : s_(s) {}
    Swing step(double dt, const Vec& velocity);                // dans le repère du corps : X devant, Y à droite
    void reset() { *this = Turn(s_); }

private:
    Settings s_;
    Spring1 hips_;
    bool backward_ = false, moving_ = false;
};

// ---------------------------------------------------------------- ce qui traverse

// Un segment épais (sphère si ses deux bouts se confondent) ou une boîte de demi-côtés `half`, tournée autour de `a`.
struct Volume { Vec a, b; double radius = 0; bool box = false; Vec half; Quat turn; };
inline Volume sphere(const Vec& at, double radius) { return {at, at, radius, false, {}, {}}; }
inline Volume capsule(const Vec& a, const Vec& b, double radius) { return {a, b, radius, false, {}, {}}; }
inline Volume box(const Vec& at, const Vec& half, const Quat& turn) { return {at, at, 0, true, half, turn}; }

struct Near { double distance = 0; Vec on, at; };              // les deux points les plus proches, un sur chaque segment
Near nearest(const Vec& p, const Vec& q, const Vec& a, const Vec& b);
double depth(const Vec& point, const Volume& v);               // cm jusqu'à la surface : positif dedans, négatif dehors
double depth(const Vec& p, const Vec& q, const Volume& v);     // la même chose pour le point le plus enfoncé d'un segment
Vec out(const Vec& point, const Volume& v, double margin);     // le point, poussé au plus court à `margin` de la surface s'il en est plus près

}  // namespace body
}  // namespace aelyra
