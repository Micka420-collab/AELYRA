// Socle commun des écrans d'AELYRA : ce qui s'affiche, où est le choix, ce qu'on demande au serveur.
//
// Un écran ne dessine rien. Il écrit « tel widget : tel texte, telle image, visible ou non » dans une View,
// qui ne retient que ce qui a changé. L'hôte (UMG dans Unreal, une page dans le navigateur) applique ces
// changements et transmet touches et clics. Il n'y a ni Tick ni liaison évaluée à chaque image.
//
// Un écran n'a aucune autorité : il émet des demandes, le serveur accepte ou refuse avec une raison.
// C++17 portable, sans exception ni RTTI, compilé tel quel dans Unreal et en WebAssembly.
#pragma once
#include <cstdint>
#include <map>
#include <set>
#include <string>
#include <vector>

#include "../combat/json.h"

namespace aelyra::ui {

// Gestes communs au clavier et à la manette. L'hôte traduit les touches réelles.
enum class Act : uint8_t { Up, Down, Left, Right, Accept, Back, PrevTab, NextTab, PageUp, PageDown, Alt1, Alt2, Alt3, Home, End, Count };
enum class Mouse : uint8_t { Enter, Leave, Click, WheelUp, WheelDown, Second, Count };   // Second : clic droit ou appui long
enum class Device : uint8_t { Keyboard, Gamepad, Touch };
enum class Prop : uint8_t { Text, Shown, Style, Image, Value, Enabled, Place, Size, Tint, About, Count };

struct Change {
    std::string widget;
    Prop prop = Prop::Text;
    std::string text;      // Text, Style, Image, Tint, About
    double a = 0, b = 0;   // Shown et Enabled : a vaut 0 ou 1. Value : a entre 0 et 1. Place : a, b en points du parent. Size : largeur et hauteur.
};

// Typographie française : espace fine insécable devant ; ! ?, insécable devant : et dans les guillemets. Le signe ne commence jamais une ligne.
std::string spaced(const std::string& text);

class View {
public:
    void text(const std::string& widget, const std::string& value) { put(widget, Prop::Text, spaced(value), 0, 0); }
    void typed(const std::string& field, const std::string& value) { put(field, Prop::Text, value, 0, 0); }   // champ de saisie : tel quel
    void style(const std::string& widget, const std::string& value) { put(widget, Prop::Style, value, 0, 0); }
    void image(const std::string& widget, const std::string& value) { put(widget, Prop::Image, value, 0, 0); }
    void shown(const std::string& widget, bool on) { put(widget, Prop::Shown, "", on ? 1 : 0, 0); }
    void enabled(const std::string& widget, bool on) { put(widget, Prop::Enabled, "", on ? 1 : 0, 0); }
    void value(const std::string& widget, double v);
    void place(const std::string& widget, double x, double y) { put(widget, Prop::Place, "", x, y); }
    void tint(const std::string& widget, const std::string& color) { put(widget, Prop::Tint, color, 0, 0); }   // « #C9A56B », pour un aplat venu des données
    void about(const std::string& widget, const std::string& subject) { put(widget, Prop::About, subject, 0, 0); }   // ce que montre un texte qui défile : il remonte en haut quand le sujet change
    void size(const std::string& widget, double w, double h) { put(widget, Prop::Size, "", w, h); }

    std::vector<Change> take();        // ce qui a changé depuis le dernier appel
    void forget();                     // l'écran est reconstruit : tout sera renvoyé
    void recall(const std::string& field, const std::string& seen);   // renvoie le texte d'un champ où la personne lit autre chose
    const Change* find(const std::string& widget, Prop prop) const;
    const std::map<std::pair<std::string, Prop>, Change>& all() const { return kept_; }

private:
    void put(const std::string& widget, Prop prop, const std::string& value, double a, double b);
    std::map<std::pair<std::string, Prop>, Change> kept_;
    std::vector<std::pair<std::string, Prop>> dirty_;
    std::pair<std::string, Prop> probe_;       // clé cherchée : réutilisée, un dessin sans changement n'alloue rien
};

// Groupe de cases qui se parcourt aux flèches : une liste (cols = 1), une grille ou une rangée de boutons.
// Seules rows * cols cases existent à l'écran ; elles montrent les éléments à partir de la rangée `top`.
struct Zone {
    std::string id;                    // préfixe des widgets : « Ligne » donne Ligne_00, Ligne_01…
    int cols = 1, rows = 1;
    std::string up, down, left, right; // groupe voisin dans chaque direction, vide si aucun
    int count = 0, at = 0, top = 0;

    int slots() const { return cols * rows; }
    int index(int slot) const { return top * cols + slot; }
    bool holds(int slot) const { return slot >= 0 && slot < slots() && index(slot) < count; }
    int lines() const { return (count + cols - 1) / cols; }
    bool scrolls() const { return lines() > rows; }
};

class Focus {
public:
    Zone& add(const Zone& zone);
    Zone& zone(const std::string& id);
    const Zone& zone(const std::string& id) const;
    const std::string& current() const { return current_; }
    bool on(const std::string& id) const { return current_ == id; }
    bool on(const std::string& id, int index) const { return current_ == id && zone(id).at == index; }

    void resize(const std::string& id, int count);        // garde le choix s'il existe encore
    bool go(const std::string& id, int index = -1);       // -1 : reprendre le dernier choix du groupe
    bool move(Act direction);                             // faux si rien ne bouge
    bool page(int direction);
    bool scroll(const std::string& id, int lines);        // molette : la fenêtre bouge, pas le choix
    void reveal(const std::string& id);                   // ramène le choix dans la fenêtre
    static std::string name(const std::string& id, int slot);
    static bool parse(const std::string& widget, std::string& id, int& slot);  // « Ligne_03_Titre » donne Ligne, 3

private:
    std::vector<Zone> zones_;
    std::string current_;
    void clamp(Zone& zone);
};

struct Request { std::string verb; std::vector<std::string> args; };
// Demande partie, qui attend sa réponse. `done` : ce que l'écran dira si le serveur accepte.
struct Demand { std::string verb; std::vector<std::string> args; std::string done; long long at = 0; };

// Un écran. L'hôte appelle act, mouse, type ou answer, puis lit view().take(), requests() et cues().
class Screen {
public:
    virtual ~Screen() = default;
    virtual const char* id() const = 0;
    virtual bool act(Act action) = 0;                                 // vrai si l'écran a consommé le geste
    virtual bool mouse(Mouse event, const std::string& widget) = 0;
    virtual void type(const std::string&, const std::string&) {}      // champ de saisie, puis son contenu entier
    virtual std::string grab(const std::string&) { return ""; }       // image de ce que ce widget laisse emporter, vide sinon
    virtual bool drop(const std::string&, const std::string&) { return false; }   // du premier widget vers le second ; vide : dehors
    virtual bool slide(const std::string&, double) { return false; }  // réglette touchée, entre 0 et 1
    // Carte à explorer : point visé (x, y) depuis le coin du widget, glissement (dx, dy) et agrandissement, en points de maquette.
    // L'hôte l'appelle aussi, sans glisser ni agrandir, juste avant un clic : l'écran sait alors où l'on a cliqué.
    virtual bool explore(const std::string&, double, double, double, double, double) { return false; }
    // Réponse du serveur, dans l'ordre des demandes. L'écran reçoit la demande partie, jamais la question ouverte entre-temps.
    void answer(const std::string& verb, bool ok, const std::string& reason);
    virtual void refresh() = 0;
    virtual std::string scene() const { return ""; }                  // ce que montre le monde derrière l'écran, en JSON, pour la page d'essai
    // Données au format des essais et du navigateur. Unreal appelle les fonctions typées de chaque écran.
    // Rend faux, sans rien changer, si `what` ou une valeur est inconnue.
    virtual bool feed(const std::string& what, const Json& data) = 0;
    // Demandes que le serveur sait traiter. Sans appel, toutes. Une autre ne part pas : la personne lit pourquoi.
    void verbs(const std::vector<std::string>& known) { verbs_.clear(); verbs_.insert(known.begin(), known.end()); }
    void clock(long long seconds) { if (seconds != now_) { now_ = seconds; tick(); } }   // heure du monde, une fois par seconde
    void device(Device d) { if (device_ != d) { device_ = d; refresh(); } }
    void reopen() { view_.forget(); refresh(); }

    View& view() { return view_; }
    std::vector<Request> requests() { std::vector<Request> r; r.swap(requests_); return r; }
    std::vector<std::string> cues() { std::vector<std::string> r; r.swap(cues_); return r; }
    std::string editing() { std::string r; r.swap(editing_); return r; }   // champ auquel l'hôte doit donner la main
    bool closing() const { return closing_; }
    void opened() { closing_ = false; rest(); refresh(); }
    void away() { rest(); refresh(); }                                // l'hôte cache l'écran : plus aucune question ni écoute en cours

protected:
    bool can(const std::string& verb) const { return verbs_.empty() || verbs_.count(verb); }
    void ask(const std::string& verb, const std::vector<std::string>& args = {}, const std::string& done = "");
    // Pour ce qui se paie : refuse la même demande tant que la première attend. Rend faux si rien n'est parti.
    bool ask_once(const std::string& verb, const std::vector<std::string>& args = {}, const std::string& done = "");
    const Demand* waiting(const std::string& verb) const;               // la plus récente demande de ce verbe qui peut encore recevoir sa réponse
    virtual void answered(const Demand& sent, bool ok, const std::string& reason);
    virtual void rest() { notice_.clear(); }                          // l'écran s'ouvre ou se cache : rien ne reste en suspens
    void cue(const std::string& name) { cues_.push_back(name); }     // son ou animation nommés dans la fiche
    void edit(const std::string& field) { editing_ = field; cue("Saisir"); }
    void close() { closing_ = true; cue("Fermer"); }
    virtual void tick() {}                                            // l'heure a changé : ne récrire que ce qui en dépend
    void hints(const std::vector<std::pair<Act, std::string>>& list);  // aide des touches au bas de l'écran
    View view_;
    Device device_ = Device::Keyboard;
    long long now_ = 0;
    std::string notice_;                                              // dernière réponse du serveur, en français

private:
    std::vector<Request> requests_;
    std::vector<Demand> sent_;
    std::set<std::string> verbs_;
    std::vector<std::string> cues_;
    std::string editing_;
    bool closing_ = false;
};

inline constexpr const char* kWait = "Le serveur n’a pas encore répondu";
inline constexpr const char* kLater = "Pas encore possible dans cette version du jeu";
const char* key_label(Act action, Device device);    // « Entrée », « A »… remplacé dans Unreal par la touche réelle
std::string fold(const std::string& text);           // minuscules sans accents, pour chercher « epee » dans « Épée »
bool contains(const std::string& folded, const std::string& needle);  // tous les mots, dans n'importe quel ordre
std::string number(long long value);                 // 12 500 avec une espace fine insécable
std::string two(int n);                              // 3 donne « 03 »
std::string cut(const std::string& text, size_t bytes);   // coupe entre deux lettres, jamais au milieu d'un accent
std::string plural(long long n, const std::string& one, const std::string& many);

inline constexpr int kHints = 6;

}  // namespace aelyra::ui
