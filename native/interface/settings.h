// Réglages : image, son, commandes, accessibilité et jeu.
//
// Des préférences de l'appareil : rien ne passe par le serveur. L'écran demande, l'hôte applique et garde, puis redonne les
// valeurs en vigueur : rien ne s'affiche avant d'être vrai. La liste vient de design/interface/tables/reglages.json.
//
// Demandes à l'hôte :
//   regler clé valeur     appliquer et garder
//   essayer clé valeur    appliquer sans garder ; « regler » suit, avec la nouvelle valeur ou l'ancienne
//   capturer genre        donner à caught() la prochaine touche (« clavier », « manette ») ; vide : arrêter
#pragma once
#include "pieces.h"

namespace aelyra::ui {

struct SettingValue { std::string id, name, text, unreal; };      // text : ce que change ce niveau

struct Setting {
    enum class Kind : uint8_t { Choice, Range, Toggle };
    std::string key, group, name, help, fallback, unit, only;     // fallback : valeur de départ ; only : pourquoi une seule valeur
    Kind kind = Kind::Choice;
    bool quality = false, screen = false, risky = false;          // quality : suit le profil ; screen : valeurs données par la machine
    int low = 0, high = 0, step = 1;
    std::vector<SettingValue> values;
    std::string needs, needs_text;                                // autre réglage dont celui-ci dépend
    std::vector<std::string> needs_values;
    bool needs_except = false, needs_lock = false;
    std::vector<std::string> unreal;                              // variables et fonctions visées, pour l'hôte
};

struct GameAction { std::string id, group, name, help, key, pad, stick; };   // stick : commande de manette qui ne change pas

// Ce que l'hôte sait de l'appareil. `impossible` : réglage ou touche → valeur → raison, en français. À la valeur vide, la raison
// ferme tout le réglage : il se voit, avec sa raison, et ne se change pas.
struct Machine {
    std::string card, native;
    int memory_gb = 0;
    bool pad = false;
    std::vector<std::string> screens;                             // « 1920x1080 », de la plus petite à la plus grande
    std::map<std::string, std::map<std::string, std::string>> impossible;
};

class Settings final : public Board {
public:
    static constexpr int kTabs = 5, kProfiles = 5, kDetail = 6, kScreen = 5, kCards = 3, kActs = 14, kMoreActs = 16;
    static constexpr int kRowRun = 134, kCardRun = 262;           // course des réglettes : largeur dans la fiche, moins 24

    explicit Settings(const Catalog& catalog);
    const char* id() const override { return "Reglages"; }
    bool feed(const std::string& what, const Json& data) override;
    bool slide(const std::string& widget, double part) override;

    bool table(const Json& data);                                 // la table des réglages, une fois au départ
    void machine(const Machine& machine) { machine_ = machine; }
    bool values(const std::map<std::string, std::string>& now);   // tout ou rien : faux si une clé ou une valeur est inconnue
    bool caught(const std::string& key);                          // touche captée, au nom d'Unreal ; « A+B » pour une combinaison
    bool show(const std::string& key);                            // ouvre l'onglet de ce réglage et le choisit

    std::string value(const std::string& key) const;
    std::string origin(const std::string& key) const;             // où revient « valeur de départ » ; un détail revient au profil
    const Setting* find(const std::string& key) const;
    const std::string& profile_key() const { return profile_.key; }
    bool capturing() const { return capture_ >= 0; }
    bool trying() const { return !trial_.empty(); }               // un essai attend : l'hôte doit continuer d'appeler clock()

protected:
    void rest() override;
    void answered(const Demand& sent, bool ok, const std::string& reason) override;
    void settle() override;
    void draw() override;
    bool press(const std::string& zone, int index) override;
    bool second(const std::string& zone, int index) override;
    bool key(Act action) override;
    bool click(const std::string& widget) override;
    void moved(const std::string& zone, int index) override;
    void confirmed(const std::string& tag, long long value) override;
    void declined(const std::string& tag) override;
    std::string dialog_note(const std::string& tag, long long value) override;
    void tick() override;

private:
    struct Tab { std::string id, name, icon, form; };
    struct Group { std::string id, tab, name; int column = 0; };
    struct Step { std::string key, was, now; };
    using Changes = std::vector<std::pair<std::string, std::string>>;

    void tab(int index);
    void home();                                                  // place le choix sur la première ligne de l'onglet
    bool in(const char* form) const { return tab_ < int(tabs_.size()) && tabs_[size_t(tab_)].form == form; }
    const std::vector<int>& list(const std::string& zone) const;  // lignes d'une colonne : rang dans settings_ ou actions_
    const Setting* setting(const std::string& zone, int index) const;
    const GameAction* action(const std::string& zone, int index) const;
    std::string picked() const;                                   // clé de la ligne choisie, vide pour un profil

    std::string first(const std::string& key) const;              // valeur de départ, profil de départ compris
    std::string level(const std::string& profile, const std::string& key) const;   // niveau d'un détail sous ce profil, sur cette machine
    bool adjusted(const std::string& profile) const;              // un détail s'écarte de ce profil
    std::vector<std::string> ids(const Setting& s) const;
    std::string next(const Setting& s, int way, bool wrap, std::string& why) const;
    std::string blocked(const Setting& s) const;                  // raison de ne pas pouvoir changer
    std::string refused(const std::string& key, const std::string& value) const;
    std::string closed(const std::string& key) const { return refused(key, ""); }
    std::string label(const std::string& key, const std::string& value) const;
    std::string named(const std::string& key) const;              // nom du réglage ou de l'action
    std::string clash(const std::string& key, const std::string& value) const;     // autre action sur la même touche
    Changes pending() const;                                      // ce que « rétablir l'onglet » changerait

    void change(const std::string& key, const std::string& value);
    void bind(const std::string& key, const std::string& value);
    void apply(const Changes& changes);
    void attempt(const Changes& changes);
    void revert();
    void step(const Setting& s, int way, bool wrap);
    void profile(int index);
    void reset();                                                 // la ligne choisie revient à sa valeur de départ
    void refuse(const std::string& why);
    void listen(int slot);
    void silence();

    void draw_profiles();
    void draw_control(const std::string& zone, int slot, const Setting& s, int run);
    void draw_rows(const std::string& zone, int count, int run, bool card);
    void draw_acts(const std::string& zone);
    void draw_panel();
    void draw_capture();

    std::vector<Tab> tabs_;
    std::vector<Group> groups_;
    std::vector<SettingValue> levels_;
    Setting profile_;
    std::vector<Setting> settings_;
    std::vector<GameAction> actions_;
    std::map<std::string, std::string> names_[2], chords_;        // touches permises : clavier et souris, manette, combinaisons
    std::vector<std::string> cancel_;
    std::string speaker_, sample_;                                // sous-titre d'exemple
    Machine machine_;
    std::map<std::string, std::string> now_values_;
    std::map<std::string, std::vector<int>> lists_;

    int tab_ = 0;
    std::string zone_;                                            // dernière ligne choisie, gardée quand on va aux boutons
    int at_ = 0;
    int capture_ = -1;                                            // action × 2 + colonne
    std::string deaf_;                                            // pourquoi la dernière touche n'a pas servi
    std::vector<Step> trial_;
    long long since_ = 0;
    int patience_ = 0;                                            // secondes pour garder un essai
};

}  // namespace aelyra::ui
