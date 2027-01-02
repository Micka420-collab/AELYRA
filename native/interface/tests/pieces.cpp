// Ce que tous les écrans ont en commun : typographie, demandes en attente, réponses tardives, réouverture.
#include "../pieces.h"
#include "kit.h"

namespace aelyra::ui::test {
namespace {

// Le plus petit écran possible : une case qui achète, une autre qui supprime.
class Stall : public Board {
public:
    using Board::Board;
    const char* id() const override { return "Etal"; }
    bool feed(const std::string&, const Json&) override { return false; }
    long long low = 0, high = 0, count = 0;       // quantité demandée par la question, et celle qui a été validée
    int gone = 0;                                  // réponses reçues pour « jeter »
    bool waits(const std::string& verb) const { return waiting(verb) != nullptr; }
    std::vector<std::string> heard;                // arguments de chaque réponse, dans l'ordre

protected:
    void settle() override { if (!focus_.zone("Case").count) { focus_.add({"Case", 2, 1, "", "", "", ""}); focus_.resize("Case", 2); } }
    void draw() override {
        for (int i = 0; i < 2; ++i) draw_button(view_, Focus::name("Case", i), i ? "Jeter" : "Acheter", !i, lit("Case", i));
        view_.typed("Champ", "Taro ! ?");
    }
    bool press(const std::string&, int index) override {
        Dialog d; d.tag = index ? "jeter" : "acheter"; d.title = "Sûr ?"; d.danger = index == 1; d.low = low; d.high = high;
        said_ = index ? "Jeté" : "Acheté : merci";
        confirm(d);
        return true;
    }
    void confirmed(const std::string& tag, long long value) override { count = value; ask_once(tag, {"pain"}, said_); }
    void answered(const Demand& sent, bool ok, const std::string& reason) override {
        heard.push_back(sent.args.empty() ? "" : sent.args[0]);
        gone += sent.verb == "jeter";
        Board::answered(sent, ok, reason);
    }

private:
    std::string said_;
};

void typography() {
    struct { const char *raw, *set; } const cases[] = {
        {"Combien ?", "Combien\u202F?"}, {"Ici : là ; oui !", "Ici\u00A0: là\u202F; oui\u202F!"}, {"« Taro » dit", "«\u00A0Taro\u00A0» dit"},
        {"", ""}, {" ", " "}, {"fin ", "fin "}, {" :", "\u00A0:"}, {"a  : b", "a \u00A0: b"}, {"14 h 20", "14 h 20"}, {"à 3:20", "à 3:20"}, {"Où\u202F? Là\u00A0: oui", "Où\u202F? Là\u00A0: oui"}, {"«", "«"}, {"« ", "«\u00A0"},
    };
    for (auto& c : cases) {
        check(spaced(c.raw) == c.set, std::string("typographie : ") + c.raw + " donne " + spaced(c.raw));
        check(spaced(spaced(c.raw)) == c.set, std::string("typographie déjà faite : ") + c.raw);
    }
}

void demands(const Catalog& catalog) {
    Stall s(catalog);
    s.clock(1000);
    s.refresh();
    check(text(s, "Champ") == "Taro ! ?", "ce qui s'écrit à la main reste tel quel");
    check(style(s, "Case_00_Fond") == "Vif" && style(s, "Case_01_Fond") == "Eteint", "boutons");
    s.act(Act::Right);
    check(style(s, "Case_00_Fond") == "Normal" && style(s, "Case_01_Fond") == "EteintVif", "la sélection se voit sur un bouton grisé");
    s.act(Act::Left);

    auto buy = [&] { s.mouse(Mouse::Click, "Case_00"); s.act(Act::Accept); return s.requests().size(); };
    check(buy() == 1, "une demande part");
    check(buy() == 0 && text(s, "Avis") == kWait, "la même ne part pas deux fois tant que le serveur se tait");

    // La réponse arrive pendant qu'une autre question est ouverte : elle dit sa phrase, pas celle de la question.
    s.mouse(Mouse::Click, "Case_01");
    s.answer("acheter", true, "");
    check(s.dialog().open && s.dialog().tag == "jeter" && text(s, "Avis") == "Acheté\u00A0: merci", "la question ouverte reste, la phrase est la bonne : " + text(s, "Avis"));
    s.act(Act::Right); s.act(Act::Accept);
    check(s.requests().size() == 1, "la question ouverte se valide ensuite");
    check(buy() == 1, "après la réponse, on peut redemander");
    s.answer("jeter", false, "Pas ici ?");
    check(text(s, "Avis") == "Pas ici\u202F?" && s.gone == 1, "un refus dit sa raison");
    s.answer("acheter", true, "");
    s.heard.clear();
    s.answer("acheter", true, "");
    check(s.heard == std::vector<std::string>{""} && text(s, "Avis").empty(), "une réponse que personne n'attend ne dit rien");

    // Une réponse perdue ne bloque pas pour toujours, et l'heure du serveur peut reculer.
    check(buy() == 1 && buy() == 0, "demande sans réponse");
    s.clock(1014); check(buy() == 0, "encore retenue après quatorze secondes");
    s.clock(1015); check(buy() == 1, "libre après quinze secondes");
    s.clock(900); check(buy() == 1, "une horloge qui recule ne bloque rien");
    check(s.waits("acheter") && !s.waits("jeter"), "la demande attend sa réponse");
    s.clock(915); check(!s.waits("acheter"), "après quinze secondes, l'écran ne l'attend plus");
    for (int i = 0; i < 100; ++i) { s.clock(2000 + i * 20); check(buy() == 1, "cent demandes sans une seule réponse"); }

    // Un geste que le serveur ne connaît pas encore ne part pas et ne laisse rien en attente.
    Stall early(catalog);
    early.verbs({"jeter"});
    early.refresh();
    for (int i = 0; i < 2; ++i) { early.mouse(Mouse::Click, "Case_00"); early.act(Act::Accept); check(early.requests().empty() && text(early, "Avis") == kLater, "geste inconnu du serveur"); }
}

void reopening(const Catalog& catalog) {
    for (bool leave : {false, true}) {
        Stall s(catalog);
        s.refresh();
        s.mouse(Mouse::Enter, "Case_01"); s.mouse(Mouse::Click, "Case_01");
        check(s.dialog().open && on(s, "Dialogue"), "question ouverte");
        if (leave) s.away(); else s.opened();
        check(!s.dialog().open && !on(s, "Dialogue") && !on(s, "Avis"), "l'écran se rouvre sans l'ancienne question");
        s.act(Act::Accept);
        check(s.requests().empty() && s.dialog().open, "Entrée repose la question au lieu d'y répondre");
        s.act(Act::Back);
        check(style(s, "Case_00_Fond") == "Normal" && style(s, "Case_01_Fond") == "EteintVif", "aucun survol oublié");
    }
}

// L'anneau passe au-dessus du liseré de rareté : c'est lui qui montre la sélection sur un objet rare, sur une case vide aussi.
void rings(const Catalog& catalog) {
    for (int i = 0; i < 16; ++i) {
        View v;
        Tile t;
        if (i & 8) t.item = "or";
        t.chosen = i & 1; t.lit = i & 2; t.far = i & 4;
        draw_tile(v, "Case_00", catalog, t);
        auto said = [&](const char* w, Prop p) { const auto it = v.all().find({w, p}); return it == v.all().end() ? Change{} : it->second; };
        const std::string back = said("Case_00_Fond", Prop::Style).text, ring = said("Case_00_Choix", Prop::Style).text;
        const std::string when = "case " + std::to_string(i) + ", fond " + back + ", anneau " + ring;
        check((said("Case_00_Choix", Prop::Shown).a > 0) == (back != "Normale"), when + " : l'anneau se montre avec le fond");
        check((ring == "Vif") == (back == "Vive" || back == "Choisie"), when + " : vif au même moment");
    }
    View v;
    const char* const states[] = {"Normal", "Choisi", "Vif", "ChoisiVif"};
    for (int i = 0; i < 4; ++i) {
        draw_tab(v, "Onglet_00", "Armes", "UI/ICO_Epee", i & 1, i & 2);
        check(v.all().at({"Onglet_00_Fond", Prop::Style}).text == states[i], std::string("onglet ") + states[i]);
    }
}

// Une quantité d'au moins 2 : « 12 » s'écrit chiffre par chiffre sans devenir « 22 ».
void amounts(const Catalog& catalog) {
    Stall s(catalog);
    s.low = 2; s.high = 35;
    s.refresh();
    auto field = [&] { return text(s, "Dialogue_Nombre"); };
    s.mouse(Mouse::Click, "Case_00");
    check(field() == "2", "la quantité part du minimum");
    s.type("Dialogue_Nombre", "1"); check(field() == "1" && s.dialog().value == 2, "un premier chiffre trop petit reste écrit : " + field());
    s.type("Dialogue_Nombre", "12"); check(field() == "12" && s.dialog().value == 12, "le second complète le nombre : " + field());
    s.type("Dialogue_Nombre", "1200"); check(field() == "35" && s.dialog().value == 35, "au-delà du maximum, le champ montre le maximum");
    s.type("Dialogue_Nombre", "1");
    s.act(Act::Accept); check(s.dialog().open && s.requests().empty() && field() == "2", "valider un nombre trop petit montre d'abord ce qui partira");
    s.act(Act::Accept); check(!s.dialog().open && s.requests().size() == 1 && s.count == 2, "puis la quantité montrée part");
}

}  // namespace

void pieces(const Catalog& catalog) {
    typography();
    demands(catalog);
    amounts(catalog);
    rings(catalog);
    reopening(catalog);
}

}  // namespace aelyra::ui::test
