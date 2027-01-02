// Pièces communes aux écrans : cases d'objets, boutons, onglets, fiche d'objet, boîte de confirmation.
//
// Chaque fonction écrit un groupe de widgets dont les noms sont fixés par tools/interface/pieces.py.
// `Board` réunit ce que tous les écrans à cases font de la même façon : flèches, survol, clic, molette, confirmation.
#pragma once
#include "catalog.h"
#include "ui.h"

namespace aelyra::ui {

// Une case. `mark` : petite icône en coin (« UI/ICO_Cadenas »…). `image` remplace l'icône de l'objet.
struct Tile {
    std::string item, mark, image;
    long long count = 1;
    bool chosen = false, lit = false, dim = false;
    bool far = false;                            // choisie, mais le choix est dans un autre groupe
};
void draw_tile(View& view, const std::string& widget, const Catalog& catalog, const Tile& tile);   // item et image vides : case libre
void draw_button(View& view, const std::string& widget, const std::string& text, bool enabled, bool lit);
void draw_quiet(View& view, const std::string& widget, const std::string& text, bool enabled, bool lit);    // bouton discret : son texte pâlit aussi
void draw_tab(View& view, const std::string& widget, const std::string& name, const std::string& icon, bool chosen, bool lit);
void draw_rail(View& view, const Zone& zone, const std::string& name, double height);              // <name> et <name>_Curseur

// Fiche d'un objet. Le sens d'une ligne se lit au signe écrit autant qu'à la couleur.
struct Fact { std::string label, value; int trend = 0; };                                          // −1 moins bien, 1 mieux
struct Detail { std::string item, title, kind, text, warning, image; std::vector<Fact> facts; };   // title, kind, image : à défaut, ceux de l'objet
void draw_fact(View& view, const std::string& line, const Fact* fact);                             // nul : ligne cachée
void draw_detail(View& view, const std::string& widget, const Catalog& catalog, const Detail* detail);
inline constexpr int kFacts = 8;
std::string uses(const Catalog& catalog, const std::string& item, const std::string& but = "");    // « Sert à fabriquer : … », ou rien ; `but` : l'objet dont on lit déjà la recette
std::string about(const Catalog& catalog, const std::string& item);    // ce qu'il fait, à quoi il sert, où en trouver : ce que dit une fiche quand l'écran n'a rien à ajouter

// Le passage vers l'atelier depuis un autre écran : la recette de cet objet, sinon celles qui en demandent. Vide si l'atelier n'a rien à en dire.
struct Way { std::string text; std::vector<std::string> args; };                                   // args : ceux de la demande « ouvrir_ecran »
Way to_workshop(const ItemInfo& item);

// Question posée avant un geste qui coûte ou qui ne se défait pas, avec une quantité si besoin.
struct Dialog {
    std::string tag, title, text, yes = "Confirmer", no = "Annuler";
    long long low = 0, high = 0, value = 0;      // high > low : quantité à choisir
    bool danger = false;                         // le choix de départ est « Annuler »
    bool open = false, blank = false;            // blank : ce qui est écrit n'est pas encore une quantité permise
    std::string draft;                           // ce que montre alors le champ : rien, ou un nombre trop petit qu'un autre chiffre peut suivre
    int at = 0;                                  // 0 oui, 1 non, 2 quantité
    bool counts() const { return high > low; }
};

class Board : public Screen {
public:
    explicit Board(const Catalog& catalog) : catalog_(catalog) {}
    bool act(Act action) final;
    bool mouse(Mouse event, const std::string& widget) final;
    void type(const std::string& field, const std::string& text) final;
    void refresh() final;
    const Dialog& dialog() const { return dialog_; }
    const Focus& focus() const { return focus_; }

protected:
    virtual void settle() {}                                                    // taille des groupes qui dépendent de l'état, avant le dessin
    virtual void draw() = 0;                                                    // écrit tout l'écran, sans jamais changer l'état
    virtual bool press(const std::string& zone, int index) = 0;                 // Entrée, A ou clic sur une case
    virtual bool second(const std::string&, int) { return false; }              // clic droit, appui long ou Alt1 sur une case
    virtual bool key(Act) { return false; }                                     // gestes propres à l'écran, avant les communs
    virtual bool click(const std::string&) { return false; }                    // widget seul, hors de tout groupe
    virtual void leave() { close(); }                                           // la croix ; un écran peut poser une question avant
    virtual bool back() { leave(); return true; }
    virtual bool wheel(const std::string&, int) { return false; }               // molette sur un widget seul : −1 vers le haut, 1 vers le bas
    virtual void moved(const std::string&, int) {}                              // le choix vient de changer
    virtual void wrote(const std::string&, const std::string&) {}               // champ de saisie
    virtual void confirmed(const std::string&, long long) {}                    // réponse oui : étiquette et quantité
    virtual void declined(const std::string&) {}                                // réponse non
    virtual std::string dialog_note(const std::string&, long long) { return ""; }   // ligne qui suit la quantité : total, frais…

    void rest() override { Screen::rest(); dismiss(); hover_.clear(); }
    void confirm(Dialog dialog);
    void dismiss() { dialog_ = Dialog(); }
    bool lit(const std::string& zone, int slot) const;                          // choisi au clavier ou survolé
    bool again() const { return again_; }                                       // press vise la case déjà choisie : un premier clic ne fait que choisir
    bool hovered(const std::string& widget) const { return hover_ == widget; }
    void draw_hints(std::vector<std::pair<Act, std::string>> list) { help_ = std::move(list); }

    const Catalog& catalog_;
    Focus focus_;

private:
    bool ask_dialog(Act action);
    void draw_dialog();
    void answer_dialog(bool yes);
    std::string hover_;
    bool again_ = false;
    Dialog dialog_;
    std::vector<std::pair<Act, std::string>> help_;
};

long long stride(long long range);           // un vingtième de cette étendue, en chiffre rond : 1, 2, 5, 10, 20, 50…
std::string duration(long long seconds);      // « 3 h 20 », « 2 j 4 h », « moins d'une minute »
std::string moment(long long at, long long now);   // « demain à 14 h 05 », « hier à 9 h 00 », « il y a 3 jours »

}  // namespace aelyra::ui
