// Les gestes d'AELYRA : quelques poses clés par technique (design/vfx/gestes), changées en rotations d'os.
//
// C'est le calcul de tools/vfx/gestes.py, écrit pour le jeu : mêmes voies, mêmes courbes, même cinématique inverse. Rien ici ne
// décide : le serveur dit quand un geste commence, quand il frappe et quand il s'arrête.
//
// Mètres, X devant, Y à droite, Z en haut, comme les fiches. Les angles des fiches sont en degrés.
#pragma once
#include <array>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "body/math.h"

namespace aelyra {
namespace gesture {

using body::Quat;
using body::Vec;

// Ce que dit une pose clé. Chaque voie porte jusqu'à cinq valeurs.
enum Voice { Pelvis, Hips, Chest, Gaze, Hand, Weapon, Free, Grip, Apart, Slide, ElbowR, ElbowL, FootR, FootL, Root, Roll, kVoices };
using Pose = std::array<std::array<double, 5>, kVoices>;
Pose rest();                                // ce que vaut une voie dont aucune clé ne parle

// Articulations placées. Les autres os du squelette suivent leur parent.
enum Joint { PelvisJ, Spine1, Spine2, Spine3, Neck, Head, ClavicleR, UpperArmR, LowerArmR, HandR, ThighR, CalfR, FootJR, BallR,
             ClavicleL, UpperArmL, LowerArmL, HandL, ThighL, CalfL, FootJL, BallL, kJoints };
const char* name(Joint joint);              // le nom de l'os sur un squelette de Manny
Joint parent(Joint joint);

// Arme : qui la porte, un seul tranchant, écart des mains, prise à pointe ; les deux bouts de sa lame, X vers le tranchant et Z vers la pointe.
struct Arm { bool left = false, single = false; double apart = .112, length = 1; Vec heel, tip; };

// Le corps qui joue : ses articulations au repos, bras ouverts à quarante-cinq degrés, face à X.
struct Build {
    Vec at[kJoints];
    Vec palm[2] = {{0, .70710678118654752, -.70710678118654752}, {0, -.70710678118654752, -.70710678118654752}};  // du poignet vers les doigts : droite, gauche
    double scale = 1;                       // part de la taille pour laquelle les fiches sont écrites
    explicit Build(const Vec (&joints)[kJoints]);
    Build() = default;
};

struct Placed {
    Quat turn[kJoints];                     // depuis le repos : nouvelle = turn * repos, dans le repère du corps
    Vec at[kJoints];
    Vec grip, blade, forearm;               // prise de l'arme, sens du manche ou de la lame, avant-bras qui la tient
    double missing = 0;                     // ce qui manque au membre le plus court pour atteindre son but
};
// `root` : false laisse au déplacement du jeu le soin de porter le corps ; seule la hauteur d'un saut reste.
Placed place(const Build& build, const Pose& pose, const Arm& arm, bool root = true);

struct Key { double t = 0, v[5] = {}, slope[5] = {}; bool hold = false; };
using Track = std::vector<Key>;

struct Gesture {
    std::string id, guard, weapon;
    Track track[kVoices];                   // vide : le geste ne parle pas de cette voie
    std::map<std::string, std::pair<double, double>> marks, cuts;  // instants repérés ; temps où l'arme coupe
    double end = 0;                         // dernière clé
    double drawn = 0;                       // préparation pour laquelle la fiche est écrite : celle de la technique dans les règles
    double loop[2] = {0, 0};                // un état qui dure reprend entre ces deux instants
    bool loops() const { return loop[1] > loop[0]; }
    std::vector<Vec> edge;                  // où regarde le tranchant, à kRate images par seconde
};
constexpr int kRate = 60;

class Book {
public:
    // `files` : « squelette », « abilities » (les règles) et un texte par geste, sous le nom de sa fiche. Tout ou rien.
    bool load(const std::map<std::string, std::string>& files, std::string& error);
    const Gesture* find(const std::string& id) const;
    const Arm& arm(const std::string& weapon) const;
    const Gesture* guard(const std::string& weapon) const;         // comment la classe qui porte cette arme se tient
    const std::string& weapon(const std::string& school) const;    // arme d'une école, d'après les gestes de ses techniques ; vide sinon
    const Gesture* like(const std::string& weapon, double drawn) const;  // geste d'une technique qui n'a pas le sien : même arme, préparation la plus proche
    const Build& build() const { return build_; }
    const std::map<std::string, Gesture>& all() const { return gestures_; }

private:
    std::map<std::string, Gesture> gestures_;
    std::map<std::string, Arm> arms_;
    std::map<std::string, std::string> guards_, schools_;
    Build build_;
    Arm bare_;
};

// Passe par chaque clé, sans la dépasser là où le mouvement s'arrête ou repart.
void smooth(Track& track);
void read(const Track& track, double t, double (&out)[5]);
Pose read(const Gesture& gesture, double t, const Pose& other);  // les voies dont le geste ne parle pas viennent de `other`
Pose gap(const Pose& from, const Pose& to);                      // from - to, sans les tours entiers qu'une pirouette laisse derrière elle
Pose add(const Pose& pose, const Pose& gap, double k);

// Un corps qui enchaîne des gestes. Chacun se joue comme il est écrit, depuis la garde ; ce qui séparait le corps de cette garde
// s'efface en `fade` seconde. Un geste coupé en plein vol ne saute donc pas, et le suivant frappe quand même à sa place.
class Player {
public:
    void play(const Book& book, const Gesture& gesture, const std::string& weapon, double fade = .1);
    // Seconde de la fiche à montrer. Un geste fini garde sa dernière pose ; un état qui dure tourne.
    const Pose& at(double t);
    void show(const Pose& pose) { pose_ = pose; }  // ce que le corps montre en ce moment, quand un autre l'a changé
    Vec edge(const Placed& placed) const;   // tranchant à cet instant, à l'équerre de la lame
    const Gesture* gesture() const { return gesture_; }
    const Arm& arm() const { return arm_; }
    void reset() { gesture_ = nullptr; fresh_ = true; }

private:
    const Gesture* gesture_ = nullptr;
    Arm arm_;
    Track track_[kVoices];
    Pose pose_ = rest(), apart_{};          // pose montrée ; écart laissé par le geste d'avant
    double fade_ = 0, t_ = 0;
    mutable Vec edge_{1, 0, 0};
    bool fresh_ = true;
};

// Seconde de la fiche pour `since` secondes après l'appui : la préparation s'étire ou se tasse pour que le coup tombe quand le
// serveur le compte. `drawn` : préparation pour laquelle la fiche est écrite. Un coup devenu immédiat garde un éclair d'élan.
double sheet(double since, double drawn, double cast);

}  // namespace gesture
}  // namespace aelyra
