// Le chef d'orchestre d'AELYRA : quelle musique joue, quelles couches sont ouvertes, et à quel instant exact.
//
// À chaque battement le jeu décrit la situation d'un joueur, et le chef rend une feuille complète : un état, pas des ordres. Un
// battement perdu ne casse donc rien. Les instants sont en secondes du serveur : une boucle dont l'origine est passée se prend
// au milieu, si bien que deux joueurs côte à côte n'entendent jamais deux mesures différentes, sans rien s'envoyer.
// La musique ne dit jamais ce que le joueur ne peut pas voir : le jeu ne donne que les ennemis visibles.
//
// Les pièces viennent de design/audio/musiques.json, écrit d'après les partitions, et les règles de design/audio/chef.json.
// C++17, sans exception ni RTTI, et aucune mémoire demandée pendant le jeu.
#pragma once
#include <string>
#include <vector>

#include "../combat/json.h"
#include "pas.h"

namespace aelyra::audio {

constexpr int kLayers = 8, kFoes = 24, kShots = 8, kHeroes = 5;
constexpr double kNever = 1e18;

// ---- Ce que le jeu décrit ----

enum class Stage { Quiet, Title, Choice, Scene, Feast, World };   // Scene : une scène animée porte sa propre musique
enum class Rank { Common, Elite, Boss };

struct Foe { double distance = 1e9; int level = 1; Rank rank = Rank::Common; bool fighting = false; };   // visible, et rien d'autre
struct Guard { int ward = -1, phase = 1, phases = 1; double life = 1; bool fighting = false, down = false; };   // le gardien d'un donjon

struct Situation {
    double now = 0, hour = 12;               // secondes UTC du serveur ; heure du ciel, de 0 à 24
    Stage stage = Stage::World;
    int place = -1, dungeon = -1;            // rendus par Director::place() et dungeon() ; -1 : un lieu sans musique
    double x = 0, y = 0;                     // dans le monde, en mètres
    bool indoors = false, dead = false, third = false;   // third : la note absente est revenue (semaine 43)
    int level = 1, allies = 0;
    double life = 1;
    int foes_seen = 0;
    Foe foes[kFoes];
    Guard guard;
    double closeness = 0;                    // à la fête : 0 au loin, 1 devant les musiciens
    double zero = 0;                         // à la fête : l'instant zéro de la scène
    int watched = -1, greeted = 0;           // au choix du héros : celui qu'on regarde, et combien de fois on l'a salué
    bool entry = false, leaving = false;     // l'entrée sifflée se joue ; « Commencer » est pressé
};

// ---- Ce que le chef rend ----

// Une platine : une pièce, toutes ses couches ensemble. Si `serial` change, relancer : attendre `from`, puis entrer à la place
// qu'occuperait à cet instant une boucle partie à `origin`. Une boucle part trois centièmes avant `from` et s'ouvre en deux
// centièmes : ses attaques restent entières, et rien ne claque. Tout s'éteint dans les deux centièmes qui précèdent `until`.
// C'est ce que fait Mixer (platines.h).
struct Voice {
    int piece = -1;
    unsigned serial = 0;
    double origin = 0, from = 0, until = kNever;
    float gain[kLayers] = {};                // 0 à 1, en amplitude ; rejoint en un vingtième de seconde
};
enum Deck { kPlace, kFight, kGestureA, kGestureB, kHaltA, kHaltB, kDecks };
struct Shot { int piece = -1, layer = 0; unsigned serial = 0; double at = 0; };   // un son joué une fois, à cet instant

struct Score {
    Voice decks[kDecks];
    Shot shots[kShots];
    double mark = 0;                         // l'instant écrit dans le geste en cours : le titre d'un donjon, la mue, le pied
    double tread = 0;                        // au choix du héros : l'heure d'un pied ; un autre tombe toutes les huit secondes
    double zero = 0;                         // au choix du héros : quand commence la scène suivante, une fois le départ donné
    Step foot;                               // le prochain pied de Titan tout proche : la musique s'efface juste avant
    bool carried = false;                    // ce pied est écrit dans la musique qui joue : le monde se tait
};

// ---- Les pièces et les règles ----

struct Piece {
    std::string id, genre;
    double length = 0, beat = 0, bar = 0, hit = 0;       // secondes ; une pièce qui ne tourne pas n'a ni temps ni mesure
    std::vector<std::string> layers, files;
    int roles[kLayers] = {-1, -1, -1, -1, -1, -1, -1, -1};   // ce que fait chaque couche, selon le genre de la pièce ; -1 : rien de réglé
    int layer(const std::string& name) const;            // -1 si elle ne l'a pas
    bool has(int role) const { for (int r : roles) if (r == role) return true; return false; }
};

struct Span { double from = 0, to = 0; };                // en huitièmes de passage ; vide : la couche se tait
enum Part { kBed, kStir, kSong, kNight, kShade, kThird, kParts };   // fond, vie, chant, nuit, ombre, tierce
struct Form { std::string name; int weight = 1; Span spans[kParts]; };
struct Place {
    std::string id;
    int calm = -1, fight = -1, passage = -1;
    bool halt = false;                                   // le passage attend un Titan qui s'arrête, pas celui qui frôle
    double near = 0, far = 0;
    double distant[kLayers] = {};                        // gains du passage entendu de loin
};
struct Dungeon { std::string id; int entry = -1, fight = -1; };
struct Ward { std::string creature; int loop = -1, rise = -1, turn = -1, fall = -1; };
struct News { std::string id; int piece = -1, rank = 0; bool in_fight = true; double patience = 4, bond = 0; };

struct Rules {
    int rounds = 2, rests = 1;
    double enter = 1.5, open = 3, close = 3, settle = 0.6, fade = 6, move = 4, steady = 3, join = 25;
    int weary = 3;
    double weary_over = 3600, back = 900, indoors = 0.6;
    bool welcome[kParts] = {};
    std::vector<Form> forms;
    std::vector<int> bag;                                // chaque forme, autant de fois que son poids
    double dusk = 20.5, night = 21, dawn = 5, day = 5.5;
    double close_m = 12, far_m = 40, fear_up = 1.5, fear_down = 6, fearless = 5, fear_stir = 0.5, fear_song = 0.8;
    double passage_rest = 3600, passage_gap = 900, hush_before = 2, hush_after = 45, calm_since = 20, far_after = 180, better = 1800;
    double weight[3] = {1, 2.5, 6}, per_level = 0.15, half = 1.65, per_ally = 0.35;
    double wait = 1.2, drop = 1.5, hold = 2.5, exit = 2.2, resume = 10, after_fight = 20;
    int doors = 4;
    double pulse = 0.1, fight = 0.5, song = 0.68, margin = 0.1, song_after = 35, peril = 0.35, safe = 0.5;
    double one_phase[2] = {0.6, 0.25}, two_phases = 0.2, dip = 0.35, late = 0.9, bond = 0.6, unbond = 0.3, bond_half = 30;
    double give_up = 3, boss_exit = 2.5, after_boss = 20;
    int choice = -1, entry = -1, halts[kHeroes], greets[kHeroes], leaves[kHeroes];
    double look = 0.4, farewell = 1.2, tread = 1, stride = 8;
    int theme = -1, feast = -1;
    double theme_rest = 45;
    std::vector<int> feast_order;
    double shot_gap = 1.5, duck = 0.63, snap = 0.6;
    int elsewhere = -1;
};

// Un potentiomètre : il met `up` secondes à s'ouvrir en entier, `down` à se fermer. Sa position est droite, sa sortie est douce.
struct Fader {
    double at = 0;
    void go(double target, double up, double down, double dt) {
        const double step = dt / world::dmax(target > at ? up : down, 1e-3);
        at = target > at ? world::dmin(target, at + step) : world::dmax(target, at - step);
    }
    double out() const { return at * at * (3 - 2 * at); }
};

class Director {
public:
    std::string error;
    // `ronde` peut manquer : sans elle, aucun passage de Titan. Elle doit vivre aussi longtemps que le chef.
    bool load(const Json& pieces, const Json& rules, const world::Ronde* ronde);

    int place(const std::string& zone) const;            // -1 : ce lieu n'a pas de musique prête
    int dungeon(const std::string& id) const;
    int ward(const std::string& creature) const;
    int news(const std::string& id) const;
    int piece(const std::string& id) const;
    const std::vector<Piece>& pieces() const { return pieces_; }
    int margin() const { return margin_; }           // ce que chaque fichier porte de plus, avant et après le son, en images

    void tell(int news);                                 // un fait vient d'arriver : niveau gagné, accord réussi…
    const Score& tick(const Situation& s);
    const Score& score() const { return score_; }
    int wanted(const Situation& s, int* out, int most) const;   // les pièces à garder prêtes ici
    void clean(Situation& s) const;                      // chaque nombre ramené dans ses bornes ; tick() commence par là

    // Pour les essais et pour l'éditeur.
    double heat() const { return heat_; }
    double danger() const { return fear_.at; }
    double bond() const { return bond_; }
    int form(int piece, int64_t pass) const;             // la forme de ce passage-là, la même pour tous
    struct Plan { Step step; double origin = 0; bool far = false; };
    const Plan& plan() const { return plan_; }

private:
    enum class Mode { Calm, Fight, Exit, Boss, Leave };
    struct Table {                                       // l'envers d'une platine
        Fader open, layers[kLayers];
        bool on = false;                                 // un geste en cours : il reste ouvert sans qu'on le redemande
        double want = 0, up = 1, down = 1, rest = 1;     // ce que ce battement demande ; `rest` : la descente par défaut
        double level[kLayers] = {}, heard = 0;
    };
    struct Wait { int news = -1; double since = 0; };

    bool load_pieces(const Json& j);
    bool load_rules(const Json& j);
    bool load_forms(const Json& j);
    bool load_places(const Json& j);
    // Une pièce nommée dans une table. `parts` : combien de couches connues elle doit avoir, dans l'ordre de son genre. Une telle
    // pièce suit les mesures : elle doit donc tourner.
    bool name(const Json& from, const char* key, const std::string& where, int& out, bool needed = true, int parts = 0);
    static int part_of(const std::string& layer);

    void blank();
    void forget(double now);
    void enter(const Situation& s);
    void launch(int deck, int piece, double origin, double from);
    bool clear(int deck, int piece, double down);
    bool sounding(int deck) const;
    void gesture(int piece, double origin, double cut, const double* gains = nullptr);
    void halt_gestures(double down);
    bool gesturing() const;
    void shoot(int piece, int layer, double at);
    double next_beat(double t, double share) const;
    void finish(double now, double dt);

    void title(const Situation& s);
    void choice(const Situation& s, double dt);
    void feast(const Situation& s, double dt);
    void worldly(const Situation& s, double dt);
    void weigh(const Situation& s, double dt);
    double gate(const Span& s, double at, double eighth) const;
    bool skips(int64_t pass, double now) const;
    void arrive(const Situation& s);
    void calm(const Situation& s, double dt);
    void passage(const Situation& s);
    void fight(const Situation& s, double dt);
    int level_of(const Guard& g) const;
    void boss(const Situation& s, double dt);
    void signals(const Situation& s);

    std::vector<Piece> pieces_;
    int margin_ = 0;
    std::vector<Place> places_;
    std::vector<Dungeon> dungeons_;
    std::vector<Ward> wards_;
    std::vector<News> news_;
    Rules r_;
    std::vector<Steps> steps_;                           // vide sans la Ronde

    Score score_;
    Table tables_[kDecks];
    unsigned serial_ = 0, shots_ = 0;
    bool started_ = false;
    double last_ = 0;
    Stage stage_ = Stage::Quiet;
    int gesture_ = kGestureA;
    bool carried_ = false;

    // Le calme
    int here_ = -1, coming_ = -1, form_ = 0;
    double since_ = 0, arrived_ = 0, quiet_ = 0, hold_ = 0, listened_ = 0;
    bool welcome_ = false, linked_ = false, skipped_ = false, hushed_ = true;
    int64_t pass_ = -1;
    std::vector<double> heard_, crossed_, met_, tired_;  // par lieu : dernière écoute, dernier Titan, dernier tout près, derniers tours
    Fader fear_, inside_;

    // Les Titans
    Plan plan_;
    double look_ = 0, look_far_ = 0;
    bool better_ = false;

    // Le combat et le gardien. `bar_`, `beat_` : la prochaine barre, le prochain temps à décider.
    Mode mode_ = Mode::Calm;
    bool facing_ = false, wants_[4] = {};
    double heat_ = 0, engaged_ = 0, began_ = 0, ended_ = -kNever, bar_ = 0, beat_ = 0, out_ = 0;
    int dungeon_ = -1, ward_ = -1, phase_ = 1, level_ = 1;
    double loop_at_ = 0, turn_ = 0, seen_ = 0, bond_ = 0;

    // Les signaux
    Wait queue_[kShots];
    std::vector<double> told_;                           // par fait : la dernière fois
    double next_shot_ = 0, duck_from_ = 0, ducked_ = 0;
    Fader duck_;

    // Le titre et le choix du héros
    double next_theme_ = 0, choir_ = 0, suite_ = 0;
    bool entry_ = false;
    int watched_ = -1, greeted_ = 0, halt_ = kHaltA;
};

}  // namespace aelyra::audio
