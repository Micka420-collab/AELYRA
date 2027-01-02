// Effets d'attaque d'AELYRA : lit les fiches de design/vfx et dit quoi dessiner à un instant donné.
// Le même code sert à l'aperçu (WebAssembly) et au jeu (plugin Unreal). C++17, sans exception ni RTTI.
//
// Une couche est une forme (géométrie) habillée d'une matière (couleur). Elle ne dépend que de l'instant demandé :
// rien n'est simulé d'une image à l'autre, donc une image perdue ou un ralenti ne change jamais le résultat.
#pragma once
#include "../combat/json.h"
#include "formula.h"

namespace aelyra {
namespace vfx {

enum Phase : uint8_t {
    PHASE_GESTURE,  // geste   : 0 au début de l'incantation, suit le corps
    PHASE_MARK,     // marque  : 0 au début de l'incantation, une fois par endroit visé
    PHASE_RELEASE,  // coup    : 0 quand le serveur confirme la technique
    PHASE_HIT,      // impact  : 0 au contact, une fois par corps touché
    PHASE_ZONE,     // zone    : 0 à la pose d'une zone au sol
    PHASE_STATE,    // etat    : 0 quand un état commence sur un corps
    PHASE_COUNT
};
enum Place : uint8_t {
    PLACE_GROUND, PLACE_CHEST, PLACE_HEAD, PLACE_HAND, PLACE_OFF_HAND, PLACE_HEEL, PLACE_TIP,  // sol, buste, tete, main, gauche, talon, pointe : celui qui agit
    PLACE_TARGET, PLACE_TARGET_FEET, PLACE_TARGET_HEAD,                                        // cible, pieds, front : le corps visé
    PLACE_ZONE,                                                                                // zone : centre d'un endroit visé
    PLACE_COUNT,
    PLACE_CUT = PLACE_COUNT  // coupe : centre du plan de coupe, sans ancre à fournir
};
enum Frame : uint8_t { FRAME_WAY, FRAME_WORLD, FRAME_WEAPON, FRAME_CUT, FRAME_TOWARD, FRAME_UP };  // sens, monde, arme, coupe, vers, haut
enum Role : uint8_t { ROLE_DANGER, ROLE_USEFUL, ROLE_SHAPE, ROLE_FLASH, ROLE_DETAIL, ROLE_AMBIENT };  // danger, utile, forme, eclat, detail, ambiance
enum Relation : uint8_t { REL_SELF, REL_ON_ME, REL_ALLY, REL_ENEMY };
enum Element : uint8_t { ELEMENT_NONE, ELEMENT_STONE, ELEMENT_SAP, ELEMENT_FROST, ELEMENT_FIRE, ELEMENT_STORM, ELEMENT_ECHO, ELEMENT_COUNT };
Element element_of(const std::string& affinity);  // « stone » dans design/data ; inconnu ou vide : ELEMENT_NONE

struct Color { float r = 0, g = 0, b = 0; };
struct Palette { std::string name; Color core, tint, ink; };

// Une couleur de fiche : fixe, ou prise dans la palette de la classe ou de l'élément au moment de jouer.
struct ColorRef {
    enum Kind : uint8_t { FIXED, CLASS, ELEMENT } kind = FIXED;
    uint8_t part = 1;  // 0 cœur, 1 teinte, 2 encre
    Color fixed;
};

struct Spot {  // où, dans quel repère
    uint8_t place = PLACE_GROUND, place2 = PLACE_GROUND, toward = PLACE_COUNT, frame = FRAME_WAY, cut = 0;
    bool live = false, live_end = false, grounded = false, has_mix = false;  // live_end : l'arrivée d'un fil suit le corps, même si son départ est fixe
    Formula mix, offset[3], turn[3];
};

struct LayerDef {
    uint8_t shape = 0, matter = 0, role = ROLE_SHAPE, quality = 0, copies = 1;
    float order = 5;
    Spot spot;
    bool segment = false, has_reach = false;  // un fil va jusqu'à « vers » ou « jusqua »
    Formula reach[3], start, life, slot[16], grains, gain, opacity, soft, seed;
    ColorRef core, tint, ink;
};
struct LightDef { Spot spot; Formula start, life, radius, power; ColorRef color; uint8_t quality = 1; };
struct SoundDef { uint16_t name = 0; Spot spot; Formula start, volume; };
struct ShakeDef { Formula start, force, decay, narrow, push[3]; };  // narrow : part du champ de vision qui se resserre ; push : élan donné à la caméra, dans le repère de l'attaque
struct BodyDef { uint8_t effect = 0; bool target = false; Formula start, life, force; ColorRef core, tint, ink; };
struct StopDef { float at = 0, hold = 0, catch_up = .1f; };  // le geste se fige, puis se rattrape

struct PhaseDef {
    bool used = false;
    float fade = .2f;  // effacement quand la phase est arrêtée
    std::vector<LayerDef> layers;
    std::vector<LightDef> lights;
    std::vector<SoundDef> sounds;
    std::vector<ShakeDef> shakes;
    std::vector<BodyDef> bodies;
    std::vector<StopDef> stops;
    bool has_screen = false;
    Formula shock, radial, aberration, night;
    Spot screen_spot;
    int flashes = 0;       // copies de couches « eclat » : chacune est comptée dans la limite de trois par seconde
    bool vital = false;    // contient une couche « danger » ou « utile » : la phase ne cède jamais sa place
};

struct Cut {  // coupe tracée par l'arme, mesurée sur le geste par tools/vfx/gestes.py
    std::string name;
    float centre[3] = {0, 0, 0}, turn[4] = {0, 0, 0, 1}, angle = 0, opening = 0, radius = 1, hollow = .5f;
    std::vector<std::pair<float, float>> head;  // (seconde du geste, avancée 0..1)
    float progress(float t) const;
};

struct Effect {
    std::string id, name, gesture;
    uint8_t palette = 0;
    float contact = 0;  // seconde du contact après la confirmation, pour une technique sans incantation
    float cast = 0;     // durée d'incantation pour laquelle le geste a été écrit
    std::vector<Cut> cuts;
    PhaseDef phase[PHASE_COUNT];
};

struct ParamDef { std::string name; uint8_t slot; float rest; };
struct ShapeDef { std::string name; bool segment = false, solid = false, swarm = false; std::vector<ParamDef> params; };
struct MatterDef { std::string name; bool distorts = false, dark = false, danger = false, solid = false; std::vector<ParamDef> params; std::vector<std::string> only; };  // dark : cache sans éclairer ; only : seules formes dont elle lit les valeurs

class Library {
public:
    // Dans cet ordre : couches.json, style.json, coupes.json, puis les fiches (communs.json en premier).
    // Rend false si quelque chose est refusé ; errors() dit quoi et où. Une fiche refusée n'empêche pas les autres.
    bool load_layers(const std::string& json);
    bool load_style(const std::string& json);
    bool load_cuts(const std::string& json);
    bool load_sheet(const std::string& json);

    const Effect* find(const std::string& id) const;
    const std::vector<Effect>& effects() const { return effects_; }
    const std::vector<ShapeDef>& shapes() const { return shapes_; }
    const std::vector<MatterDef>& matters() const { return matters_; }
    const std::vector<std::string>& sounds() const { return sounds_; }
    const std::vector<std::string>& bodies() const { return bodies_; }
    const std::vector<std::string>& errors() const { return errors_; }
    const FormulaBook& book() const { return book_; }
    int ally_slot() const { return ally_slot_; }
    int contrast_slot() const { return contrast_slot_; }
    Color color(const ColorRef& ref, uint8_t palette, uint8_t element) const;

private:
    friend class SheetReader;
    std::vector<Effect> effects_;
    std::vector<ShapeDef> shapes_;
    std::vector<MatterDef> matters_;
    std::vector<Palette> palettes_;
    uint8_t element_palette_[ELEMENT_COUNT] = {0, 0, 0, 0, 0, 0, 0};
    std::vector<std::pair<std::string, std::vector<Cut>>> cuts_;
    std::vector<std::pair<std::string, Json>> models_;
    std::vector<std::string> sounds_, bodies_, errors_;
    FormulaBook book_;
    int ally_slot_ = -1, contrast_slot_ = -1;  // cases de la matière « danger » remplies par le moteur

    int palette_index(const std::string& name) const;
    bool fail(const std::string& where, const std::string& why);
};

// ---- jouer

struct Anchors {
    float place[PLACE_COUNT][3] = {};
    float way[2] = {1, 0};           // sens de l'attaque au sol, longueur 1
    float weapon[4] = {0, 0, 0, 1};  // orientation de l'arme : Z le long de la lame, X vers le tranchant
};

struct Request {
    const Effect* effect = nullptr;
    Phase phase = PHASE_GESTURE;
    double at = 0;  // seconde de départ, sur l'horloge du jeu ; un impact appris en retard part à l'instant où il est appris, sinon ses sons sont jugés trop vieux
    float cast = 0, radius = 2, range = 2, width = 1, angle = 1.5f, power = 1, size = 1, target_size = 1;
    float duration = 0;  // zone ou état ; 0 : jusqu'à stop()
    bool hit = false;    // le coup a touché : le geste marque l'arrêt
    uint8_t element = ELEMENT_NONE;
    Relation relation = REL_SELF;
    uint32_t seed = 1;
    Anchors anchors;
};

struct Settings {  // réglages du joueur, noms de design/interface/tables/reglages.json
    int quality = 2;             // effets, 0 à 4
    bool fewer_flashes = false;  // effets_flashs = reduit
    float shake = 1;             // effets_secousse / 100 ; 0 si « mouvements » vaut oui
    int allies = 0;              // effets_allies : 0 complets, 1 discrets, 2 essentiels
    bool contrast = false;       // effets_danger = contraste
};

struct Layer {
    float place[3], age;
    float turn[4];
    float slot[16];
    float core[3], gain;
    float tint[3], opacity;
    float ink[3], seed;
    float soft, grains, order, score;
    uint8_t shape, matter, role, relation;
};
struct Light { float place[3], radius, color[3], score; };
struct Sound { uint16_t name; float volume, place[3]; double at; };
struct Body { int play; uint8_t effect; bool target; float force, age; Color core, tint, ink; };
struct Screen { float shock = 0, radial = 0, aberration = 0, night = 0, centre[3] = {0, 0, 0}; Color ink, core, tint; };  // shock : héros, cibles et armes en deux tons sur fond d'encre
struct Shake { float move[3] = {0, 0, 0}, aim[3] = {0, 0, 0}, roll = 0, narrow = 0; };  // décalages de l'œil et du point visé, en mètres ; champ de vision à multiplier par 1 − narrow

struct Frame3 { float eye[3] = {0, 0, 0}; double now = 0; };

struct Output {
    std::vector<Layer> layers;  // triées par ordre de dessin
    std::vector<Light> lights;  // de la plus forte à la plus faible
    std::vector<Sound> sounds;  // à déclencher maintenant
    std::vector<Body> bodies;
    Screen screen;
    Shake shake;
    int dropped = 0;  // couches laissées de côté pour tenir le budget
};

struct Budget { int layers, lights; float grains, far; };
const Budget& budget(int quality);

// Un éclat à venir : son instant sur l'horloge du jeu, et son rang parmi les copies « eclat » de la phase (−1 : l'image de choc).
struct Flash { double at; int rank; };
const int MAX_FLASHES = 128;  // copies « eclat » par phase
// Éclats d'une phase, du premier au dernier. out reçoit au plus MAX_FLASHES + 8 éclats ; rend leur nombre.
int flash_times(const FormulaBook& book, const Request& request, Flash* out);
// Ajoute un éclat à ceux déjà acceptés, triés. Faux s'il en ferait plus de « most » dans une même seconde ; deux éclats presque simultanés n'en font qu'un.
bool admit_flash(std::vector<double>& kept, double at, size_t most);

class Scene {
public:
    explicit Scene(const Library& library);
    int play(const Request& request);          // numéro à garder, 0 si l'effet n'a rien pour cette phase ou si la demande contient un nombre illisible
    void follow(int id, const Anchors& now);   // ancres du moment, pour ce qui suit un corps
    void hit(int id);                          // le coup a touché
    void stop(int id, double now);
    void clear();
    void collect(const Frame3& frame, const Settings& settings, Output& out);
    // Seconde du geste à afficher : suit la durée réelle de l'incantation et marque l'arrêt au contact. −1 si l'effet est fini.
    float gesture_time(int id, double now) const;
    int active() const { return static_cast<int>(plays_.size()); }

private:
    struct Play {
        int id;
        Request request;
        Anchors live;
        double stopped, heard;
        uint64_t dim[2];     // éclats refusés par la limite, un bit par rang
        uint32_t dark;       // lampes qui accompagnent un éclat refusé
        bool shock_off;      // image de choc refusée
    };
    // Une couche vivante, avant d'être calculée en entier : de quoi choisir lesquelles tiennent dans le budget.
    struct Candidate { float score, order, age, life, gain, opacity; uint32_t play; uint16_t layer; uint8_t copy, role; };
    const Library& library_;
    std::vector<Play> plays_;
    std::vector<double> flashes_;  // éclats acceptés, triés
    std::vector<Candidate> pool_;
    std::vector<uint32_t> order_, rank_;  // rangs gardés dans l'ordre du dessin, et place de chacun dans la liste rendue
    std::vector<Light> lamps_;
    double now_ = 0;
    int next_ = 1;

    const Play* find(int id) const;
    void plan_flashes(Play& play);
};

}  // namespace vfx
}  // namespace aelyra
