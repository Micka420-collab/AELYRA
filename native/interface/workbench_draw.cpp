// Dessin de l'Atelier. Chaque appel récrit tout l'onglet ouvert, sans jamais changer l'état.
#include <algorithm>
#include <cmath>

#include "../combat/temper.h"
#include "workbench.h"

namespace aelyra::ui {

using craft::Process;
using craft::Recipe;
using aelyra::Work;

namespace {

struct Label { const char *id, *name, *icon; };
constexpr Label kTabRows[Workbench::kTabs] = {{"", "Fabriquer", "UI/ICO_Enclume"}, {"", "Ouvrage soigné", "UI/ICO_Main"}, {"", "Tremper", "UI/ICO_Epee"}, {"", "Procédés", "UI/ICO_Relique"}};
constexpr Label kTradeRows[Workbench::kTrades] = {{"", "Tous les métiers", ""}, {"forge", "Forge", "UI/ICO_Enclume"}, {"woodwork", "Menuiserie", "UI/ICO_Fauteuil"}, {"alchemy", "Alchimie", "UI/ICO_Fiole"}, {"cooking", "Cuisine", "UI/ICO_Foyer"}};
constexpr Label kMoodRows[Workbench::kMoods] = {{"calm", "", "UI/Humeur_calm"}, {"supple", "", "UI/Humeur_supple"}, {"bright", "", "UI/Humeur_bright"}, {"sulky", "", "UI/Humeur_sulky"}};
constexpr const char* kActIcons[Workbench::kActs] = {"UI/ICO_Main", "UI/ICO_Plume", "UI/ICO_Pause", ""};      // le quatrième est le geste du métier : son icône
constexpr double kRail = 409, kGauge = 450, kGaugeWide = 450, kMarkY = 186, kLabelY = 212, kLabelWide = 130, kForMiddle = 176, kForEnd = 390, kForY = 7;   // mesures de la fiche
constexpr double kLineAt = 56, kLineWide = 282, kCountWide[Workbench::kTabs] = {66, 0, 46, 86};      // le nom prend toute la ligne, moins « 28 fois », « 0 / 5 » ou « 12 essais » en grands caractères
constexpr double kSheetWide = 308, kSheetShort = 410, kSheetLong = 540;
constexpr int kNameLong = 28;

const Label& trade(const std::string& id) {
    for (auto& t : kTradeRows) if (id == t.id) return t;
    return kTradeRows[0];
}
std::string gold(long long n) { return number(n) + "\u00A0or"; }
std::string times(const std::string& name, long long n) { return n > 1 ? name + "\u00A0×" + number(n) : name; }
std::string up(std::string word) { if (!word.empty() && word[0] >= 'a' && word[0] <= 'z') word[0] = char(word[0] - 32); return word; }
std::string signed_(int n) { return (n < 0 ? "−" : "+") + number(n < 0 ? -n : n); }
std::string gives(int form, int care, const char* between) {
    std::string out;
    if (form) out = "forme " + signed_(form);
    if (care) out += (out.empty() ? "" : between) + std::string("soin ") + signed_(care);
    return up(out);
}
int letters(const std::string& text) { int n = 0; for (char c : text) n += (static_cast<unsigned char>(c) & 0xC0) != 0x80; return n; }
std::string part(long long have, long long asked) { return number(std::min(have, asked)) + " / " + number(asked); }
std::string called(const std::string& name) { return letters(name) > 16 ? name.substr(0, name.find(' ')) : name; }      // un nom trop long pour une carte y laisse son premier mot
std::string first_words(const std::string& text) {                 // la première phrase, sans son point
    const size_t end = text.find(". ");
    return end == std::string::npos ? text : text.substr(0, end);
}

}  // namespace

// ---------------------------------------------------------------- Petits outils

void Workbench::draw_thing(const std::string& w, const std::string& item) {
    view_.image(w + "_Icone", icon(item));
    view_.style(w + "_Rarete", catalog_.item(item).rarity);
}

void Workbench::draw_back(const std::string& zone, int slot, bool chosen) {
    const bool here = focus_.on(zone, focus_.zone(zone).index(slot)) && device_ != Device::Touch;
    view_.style(Focus::name(zone, slot) + "_Fond", chosen ? (focus_.on(zone) ? "Choisi" : "ChoisiLoin") : here ? "Choisi" : lit(zone, slot) ? "Survol" : "Vide");
}

void Workbench::draw_note(const std::string& w, const std::string& text, bool alarm) {
    view_.text(w, text);
    view_.style(w, alarm ? "Alerte" : "Normal");
}

std::string Workbench::piles(const std::vector<craft::Pile>& list) const {
    std::string out;
    for (auto& [item, qty] : list) out += (out.empty() ? "" : ", ") + times(catalog_.item(item).name, qty);
    return out;
}

// ---------------------------------------------------------------- Colonne de gauche

void Workbench::draw_head() {
    view_.shown("TeteRecettes", tab_ == kMake); view_.shown("TetePieces", tab_ == kTemper); view_.shown("TeteProcedes", tab_ == kLost); view_.shown("Carnet", tab_ == kWork);
    if (tab_ == kTemper) view_.text("TetePieces_Texte", number(int(desk_.steps().size())) + " trempes, une par ville, dans l’ordre. Rien ne rate et rien ne casse.");
    if (tab_ == kLost) view_.text("TeteProcedes_Texte", number(desk_.slots()) + " matières parmi plusieurs, dans le bon ordre. Chaque monde a les siennes.");
    if (tab_ != kMake) return;
    view_.typed("Recherche", search_);
    view_.style("Faisable_00_Bascule_Etat", doable_ ? "Oui" : "Non");
    const bool over = lit("Faisable", 0);
    view_.style("Faisable_00_Fond", focus_.on("Faisable") && device_ != Device::Touch ? "Choisi" : over ? "Survol" : "Vide");
    for (int i = 0; i < kTrades; ++i) {
        const std::string w = Focus::name("Metier", i);
        if (i) view_.image(w + "_Icone", kTradeRows[i].icon);
        view_.style(w + "_Fond", i == trade_ ? (lit("Metier", i) ? "ChoisiVif" : "Choisi") : lit("Metier", i) ? "Vif" : "Normal");
    }
    const int over_trade = [&] { for (int i = 1; i < kTrades; ++i) if (lit("Metier", i)) return i; return trade_; }();      // le métier survolé se présente avant d'être choisi
    if (!over_trade) { view_.text("Metier_Texte", number(int(ready_.size())) + (ready_.size() > 1 ? " recettes" : " recette") + " à ta portée sur " + number(int(desk_.book().recipes().size()))); return; }
    const Label& t = kTradeRows[over_trade];
    const int level = desk_.skill(t.id);
    view_.text("Metier_Texte", std::string(t.name) + ", niveau\u00A0" + number(level) + ". Le suivant dans " + plural(std::max(0LL, craft::CraftDesk::gate(level) - desk_.made(t.id)), "recette", "recettes"));
}

void Workbench::draw_rows() {
    const Zone& z = focus_.zone("Ligne");
    view_.shown("Ligne", tab_ != kWork);
    for (int i = 0; i < kRows; ++i) {
        const std::string w = Focus::name("Ligne", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Row& row = rows_[size_t(z.index(i))];
        std::string name, sub, count, mark, item = row.id;
        bool dim = false, good = false;
        if (tab_ == kMake) {
            const Recipe& r = *desk_.book().recipe(row.id);
            const std::string why = desk_.why("craft.make", {r.id, "1"});
            int lacks = 0;
            for (auto& [id, qty] : r.inputs) lacks += desk_.held(id) < qty;
            item = r.item;
            name = times(catalog_.item(item).name, desk_.yields(r));
            dim = !why.empty(); good = !dim;
            sub = trade(r.trade).name + (desk_.skill(r.trade) < r.skill ? ", niveau\u00A0" + number(r.skill) + " demandé" : desk_.bench().level < catalog_.item(item).min_level ? " · pour le niveau\u00A0" + number(catalog_.item(item).min_level)
                 : !dim || !lacks ? " · niveau\u00A0" + number(r.skill) : " · il manque " + plural(lacks, "matière", "matières"));
            if (good) count = number(desk_.times(r, CraftBook::kMost)) + "\u00A0fois";
            if (good && letters(name) > kNameLong) name = catalog_.item(item).name;       // la fiche, à côté, dit combien il en sort
            if (good && !desk_.bench().done.count(r.id)) mark = "UI/ICO_Etoile";       // à portée, et jamais faite : elle rapporte
        } else if (tab_ == kTemper) {
            const int is = untemper(item).second, most = desk_.most(item);
            const long long held = desk_.held(item);
            Tempering t;
            std::string error;
            name = catalog_.item(untemper(item).first).name;
            sub = (row.worn ? "Sur toi" : held > 1 ? "Dans ton sac, ×" + number(held) : std::string("Dans ton sac")) + " · " + catalog_.rarity(catalog_.item(item).rarity);
            count = number(is) + " / " + number(most); good = is == most;
            if (good) mark = "UI/ICO_Coche";
            else if (desk_.step(item, t, error) && desk_.why("forge.temper", row.worn ? std::vector<std::string>{item, std::to_string(t.fee), "worn"} : std::vector<std::string>{item, std::to_string(t.fee)}).empty()) mark = "UI/ICO_Etoile";
        } else {
            const Process& p = *desk_.process(row.id);
            const auto q = desk_.bench().quests.find(p.id);
            const bool some = q != desk_.bench().quests.end();
            item = p.item; name = p.name; sub = "À " + p.city; good = some && q->second.known;
            count = good ? "Retrouvé" : some && !q->second.tries.empty() ? plural(static_cast<long long>(q->second.tries.size()), "essai", "essais") : "";
            if (good) mark = "UI/ICO_Coche";
        }
        draw_back("Ligne", i, z.index(i) == z.at);
        draw_thing(w, item);
        view_.text(w + "_Nom", name); view_.style(w + "_Nom", dim ? "Eteint" : "Normal");
        view_.size(w + "_Nom", count.empty() ? kLineWide : kLineWide - kCountWide[tab_] - 2, 30);
        view_.place(w + "_Compte", kLineAt + kLineWide - kCountWide[tab_], -1); view_.size(w + "_Compte", kCountWide[tab_], 29);
        view_.text(w + "_Sous", sub);
        view_.size(w + "_Sous", mark.empty() ? kLineWide : kLineWide - 28, 26);
        view_.text(w + "_Compte", count); view_.style(w + "_Compte", good ? "Assez" : "Normal");
        view_.shown(w + "_Marque", !mark.empty());
        if (!mark.empty()) view_.image(w + "_Marque", mark);
    }
    draw_rail(view_, z, "Rail", kRail);
    const bool none = tab_ != kWork && rows_.empty();
    view_.shown("Liste_Vide", none);
    if (none) view_.text("Liste_Vide", !opened_ ? "L’atelier ouvre dans un instant." : tab_ == kTemper ? "Aucune pièce à tremper. Une arme ou une armure suffit pour commencer." : !search_.empty() ? "Aucune recette ne porte ce nom, ni n’emploie cette matière."
                                      : doable_ ? "Rien à ta portée pour l’instant. Montre toutes les recettes pour voir ce qui manque." : "Aucune recette connue.");
}

void Workbench::draw_book() {
    const Work* w = desk_.work();
    const auto& moods = desk_.book().moods();
    for (int i = 0; i < kMoods; ++i) {
        const std::string n = Focus::name("Humeur", i);
        const bool some = i < int(moods.size());
        view_.shown(n, some);
        if (!some) continue;
        const auto& m = moods[size_t(i)];
        const bool now = w && w->mood == m.id, then = w && w->next == m.id;
        view_.style(n + "_Fond", now ? "Maintenant" : then ? "Ensuite" : "Autre");
        view_.image(n + "_Icone", sign(m.id));
        view_.text(n + "_Nom", up(desk_.mood(m.id).name));
        view_.text(n + "_Don", gives(m.form, m.care, ", "));
        view_.text(n + "_Quand", now && then ? "deux fois" : now ? "maintenant" : then ? "ensuite" : "");
    }
    const auto& grades = desk_.book().grades();
    for (int i = 0; i < kGrades; ++i) {
        const std::string n = Focus::name("Rang", i);
        const bool some = i < int(grades.size());
        view_.shown(n, some);
        if (!some) continue;
        const auto& g = grades[size_t(i)];
        const bool got = w && desk_.rank(*w) >= i, may = !w || hope_ >= i;
        std::string gift = g.back ? "rend " + number(g.back) + "\u00A0% des matières" : "l’objet, tel qu’il est";
        if (w) {                                                  // ce que cet ouvrage-là rendrait à ce rang
            Work then = *w;
            then.form = w->need; then.care = g.care;
            const craft::Outcome o = desk_.outcome(then);
            long long kept = 0;
            for (auto& p : o.back) kept += p.second;
            if (untemper(o.item).second > untemper(desk_.book().recipe(w->recipe)->item).second) gift = "sort déjà trempé une fois";
            else if (g.back) gift = kept ? "rend " + plural(kept, "matière", "matières") : "trop peu pour en rendre";
        }
        view_.style(n + "_Marque", got ? "Atteint" : may ? "Possible" : "Ferme");
        view_.text(n + "_Nom", up(desk_.grade(g.id).name)); view_.style(n + "_Nom", got ? "Bon" : may ? "Normal" : "Eteint");
        view_.text(n + "_Soin", g.care ? "soin " + number(g.care) : "");
        view_.text(n + "_Don", up(gift) + (g.practice ? ", métier +" + number(g.practice) : ""));
    }
}

// ---------------------------------------------------------------- Fabriquer

void Workbench::draw_make() {
    const Recipe* plan = recipe();
    if (!plan) return;
    const craft::Bench& b = desk_.bench();
    const ItemInfo& made = catalog_.item(plan->item);
    view_.shown("Retour_00", !trail_.empty());
    if (!trail_.empty()) {
        const Spot& from = trail_.back();
        draw_quiet(view_, "Retour_00", "Revenir", true, lit("Retour", 0));
        view_.text("Besoin_Sous", "Pour " + catalog_.item(from.tab == kMake ? desk_.book().recipe(from.row.id)->item : from.row.id).name);
    } else view_.text("Besoin_Sous", "Pour une fois");
    view_.place("Besoin_Sous", trail_.empty() ? kForEnd : kForMiddle, kForY);      // sans « Revenir », les mots rejoignent le bord de la colonne
    for (int i = 0; i < kNeeds; ++i) {
        const std::string w = Focus::name("Matiere", i);
        const bool on = i < int(plan->inputs.size());
        view_.shown(w, on);
        if (!on) continue;
        const auto& [item, qty] = plan->inputs[size_t(i)];
        const long long have = desk_.held(item);
        const Recipe* from = desk_.maker(item);
        const bool can_make = from && desk_.why("craft.make", {from->id, "1"}).empty();
        draw_back("Matiere", i, device_ == Device::Touch && focus_.on("Matiere", i));      // au doigt, rien ne survole : la matière de la fiche reste marquée
        draw_thing(w, item);
        view_.text(w + "_Nom", catalog_.item(item).name);
        view_.text(w + "_Sous", have >= qty ? "Dans ton sac : " + number(have) : have ? "Il en manque " + number(qty - have) : "Tu n’en as pas");
        view_.text(w + "_Compte", part(have, qty)); view_.style(w + "_Compte", have >= qty ? "Assez" : "Manque");
        view_.text(w + "_Etat", can_make ? "Tu peux en faire" : from ? "Voir sa recette" : ""); view_.style(w + "_Etat", can_make && have < qty ? "Bon" : "Normal");
    }
    const int skill = desk_.skill(plan->trade);
    const Fact lines[kCosts] = {{"Or demandé", plan->fee ? gold(plan->fee) : "rien", b.gold < plan->fee ? -1 : 0},
                                {std::string("Métier : ") + trade(plan->trade).name, "niveau\u00A0" + number(plan->skill) + (skill < plan->skill ? ", tu as " + number(skill) : ""), skill < plan->skill ? -1 : 0},
                                {"Ton niveau", number(made.min_level) + (b.level < made.min_level ? ", tu as " + number(b.level) : ""), b.level < made.min_level ? -1 : 0}};
    for (int i = 0; i < kCosts; ++i) draw_fact(view_, Focus::name("CoutLigne", i), i < 2 || made.min_level > 1 ? &lines[i] : nullptr);

    const std::string quick = desk_.why("craft.make", {plan->id, "1"}), slow = desk_.why("work.start", {plan->id, "1"});
    const auto hold = b.holds.find(plan->trade);
    const Work* open = desk_.work();
    draw_button(view_, "Faire_00", "Fabriquer", quick.empty(), lit("Faire", 0));
    draw_button(view_, "Faire_01", open ? "Voir l’ouvrage en cours" : "Soigner l’ouvrage", open || slow.empty(), lit("Faire", 1));
    draw_note("Fabriquer_Note", quick.empty() ? "Vite et bien. De quoi en faire " + number(desk_.times(*plan, CraftBook::kMost)) + "\u00A0fois." : first_words(quick) + ".", !quick.empty());
    draw_note("Soigner_Note", open ? "Il t’attend sur l’établi." : slow.empty() ? (hold == b.holds.end() ? "" : plural(hold->second, "geste", "gestes") + ". ") + "Au pire, l’objet est ordinaire." : first_words(slow) + ".", !open && !slow.empty());

    draw_sheet(*plan);
    const bool made_here = studied() == plan->item, fresh = made_here && desk_.first_points() > 0 && !b.done.count(plan->id);
    view_.size("Fiche", kSheetWide, made_here ? kSheetShort : kSheetLong);          // une matière a plus à raconter, et ce qui suit ne parle que de la recette
    view_.shown("Fiche_Filet", made_here); view_.shown("Premier", made_here);
    view_.shown("Inedite", fresh);
    if (fresh) view_.text("Inedite_Texte", "Jamais faite : la première fois rapporte " + plural(desk_.first_points(), "point", "points") + ".");
    const craft::First* name = desk_.first("master:" + plan->id);
    view_.text("Premier_Texte", !name ? "Personne n’en a encore fait un chef-d’œuvre." : "Premier chef-d’œuvre : " + (name->mine ? std::string("toi") : name->who) + ", " + moment(name->at, now_) + ".");
}

// L'objet de la recette, ou la matière que l'on regarde : ce qu'elle fait, d'où elle vient, à quoi d'autre elle sert.
void Workbench::draw_sheet(const Recipe& plan) {
    const std::string id = studied();
    const ItemInfo& item = catalog_.item(id);
    const bool made = id == plan.item;
    const long long have = desk_.held(id);
    Detail d;
    d.item = id;
    d.facts.push_back({"Dans ton sac", number(have), 0});
    if (made) {
        d.title = times(item.name, desk_.yields(plan));
        if (desk_.yields(plan) > plan.qty) d.facts.push_back({"Grâce au procédé", "+" + number(desk_.yields(plan) - plan.qty) + " chaque fois", 1});
    } else for (auto& [asked, qty] : plan.inputs) if (asked == id) d.facts.push_back({"Il en faut", number(qty), have < qty ? -1 : 0});
    if (item.price > 0) d.facts.push_back({"Valeur", gold(item.price), 0});

    std::vector<std::pair<int, std::string>> uses;                // les recettes les plus faciles d'abord
    for (auto& [key, r] : desk_.book().recipes()) for (auto& need : r.inputs) if (need.first == id && key != plan.id) uses.push_back({r.skill, catalog_.item(r.item).name});
    std::sort(uses.begin(), uses.end());
    std::vector<std::string> names;
    for (auto& u : uses) names.push_back(u.second);
    const std::string serves = names.empty() ? "" : (made ? "Sert à fabriquer : " : "Sert aussi à fabriquer : ") + several(names) + ".";
    for (const std::string& line : {item.text, made ? std::string() : item.origin, serves}) if (!line.empty()) d.text += (d.text.empty() ? "" : "\n") + line;
    draw_detail(view_, "Fiche", catalog_, &d);
}

// ---------------------------------------------------------------- L'ouvrage soigné

std::string Workbench::sign(const std::string& mood) const {
    for (auto& m : kMoodRows) if (mood == m.id) return m.icon;
    return kMoodRows[0].icon;
}

void Workbench::draw_measure(const std::string& w, const std::string& label, int is, int then, int goal, bool scored) {
    view_.text(w + "_Nom", label);
    view_.text(w + "_Valeur", number(is) + (then != is ? " → " + number(then) : "") + (scored ? " sur " + number(goal) : ""));
    const auto part = [&](int v) { return goal <= 0 ? 1.0 : std::max(0.0, std::min(1.0, double(v) / goal)); };
    view_.value(w + "_Barre", part(is));
    view_.value(w + "_Espoir", part(std::max(is, then)));
}

void Workbench::draw_work() {
    const Work* w = desk_.work();
    view_.shown("Ouvrage", w && !over_);
    view_.shown("Etabli", !w && !over_);                          // l'ouvrage posé prend toute la page
    const craft::Bench& b = desk_.bench();
    if (!w) {
        view_.text("Etabli_Titre", "Rien sur l’établi");
        view_.text("Etabli_Texte", desk_.text("work"));
        view_.text("Etabli_Reste", b.left > 0 ? "Encore " + plural(b.left, "ouvrage", "ouvrages") + " aujourd’hui" : "Tes mains ont assez travaillé aujourd’hui");
        draw_button(view_, "Choisir_00", "Choisir une recette", true, lit("Choisir", 0));
        return;
    }
    const Recipe& r = *desk_.book().recipe(w->recipe);
    const int aimed = aim();
    CraftBook::Turn turn;
    std::string error;
    turn.work = *w;
    const bool preview = aimed >= 0 && desk_.book().gesture(*w, gesture(aimed), turn, error);
    if (!preview) turn.work = *w;

    for (auto& m : kMoodRows) view_.shown(std::string("Aura_") + m.id, w->mood == m.id);
    view_.image("Ouvrage_Icone", icon(r.item));
    view_.image("Humeur_Signe", sign(w->mood));
    view_.text("Humeur_Titre", up(desk_.mood(w->mood).name));
    view_.text("Humeur_Texte", desk_.mood(w->mood).text);
    view_.image("Suite_Signe", sign(w->next));
    view_.text("Suite_Nom", up(desk_.mood(w->next).name));

    view_.text("Ouvrage_Nom", times(catalog_.item(r.item).name, r.qty * w->count));
    view_.text("Ouvrage_Sous", std::string(trade(r.trade).name) + (w->count > 1 ? " · " + plural(w->count, "fois", "fois") : "") + (w->sign ? " · « " + desk_.act("sign", r.trade).name + " » est fait" : ""));
    view_.text("Reste_Texte", plural(w->hold, "geste", "gestes"));
    for (int i = 0; i < kHolds; ++i) {
        const std::string n = Focus::name("Reste", i);
        view_.shown(n, i < w->hold);
        if (i < w->hold) view_.style(n, i >= turn.work.hold ? "Vise" : "Reste");
    }
    draw_measure("Forme", "Forme", w->form, turn.work.form, w->need, true);
    const auto& grades = desk_.book().grades();
    const int top = grades.back().care;
    draw_measure("Soin", "Soin", w->care, turn.work.care, top, false);
    for (int i = 0; i < kGrades - 1; ++i) {                       // les seuils se placent d'après les données
        const std::string n = Focus::name("Seuil", i);
        const bool some = i + 1 < int(grades.size()) && top > 0;
        view_.shown(n, some); view_.shown(n + "_Nom", some);
        if (!some) continue;
        const auto& g = grades[size_t(i + 1)];
        const double x = std::floor(kGauge + 8 + kGaugeWide * g.care / top + .5);
        view_.place(n, x - 3, kMarkY);
        view_.place(n + "_Nom", x - kLabelWide + 4, kLabelY);
        view_.text(n + "_Nom", desk_.grade(g.id).name);
        view_.style(n + "_Nom", w->care >= g.care ? "Bon" : hope_ > i ? "Normal" : "Eteint");
    }
    const int rank = desk_.rank(*w), lacks = w->need - w->form;
    const std::string best = desk_.grade(grades[size_t(hope_)].id).name;
    view_.text("Espoir_Texte", hope_ > rank ? "Au mieux : " + best + ", si l’humeur suit." : rank + 1 < int(grades.size()) ? "Il ne peut plus monter plus haut." : "Plus rien à lui apprendre.");
    const craft::Outcome o = desk_.outcome(*w);
    view_.text("Ouvrage_Rend", (lacks > 0 ? "Sans " + number(lacks) + " de forme en plus, il reste ordinaire. " : "") + "Posé maintenant : " + times(catalog_.item(o.item).name, o.qty) + (o.back.empty() ? "." : ", et tu gardes " + piles(o.back) + "."));
    draw_button(view_, "Finir_00", "Poser l’ouvrage : " + desk_.grade(o.grade).name, true, lit("Finir", 0));
    draw_acts(*w);
}

void Workbench::draw_acts(const Work& work) {
    const std::string job = desk_.book().recipe(work.recipe)->trade;
    for (int i = 0; i < kActs; ++i) {
        const std::string w = Focus::name("Geste", i), id = gesture(i);
        const craft::Words& words = desk_.act(id, job);
        CraftBook::Turn turn;
        std::string error;
        const bool ok = desk_.book().gesture(work, id, turn, error);
        const int form = ok ? turn.work.form - work.form : 0, care = ok ? turn.work.care - work.care : 0, cost = ok ? work.hold - turn.work.hold : 0;
        const bool last = ok && turn.work.hold <= 0, tired = ok && work.last == id;
        draw_back("Geste", i, false);
        view_.image(w + "_Icone", i + 1 < kActs ? kActIcons[i] : trade(job).icon); view_.style(w + "_Icone", ok ? "Normal" : "Eteint");
        view_.text(w + "_Nom", words.name); view_.style(w + "_Nom", ok ? "Normal" : "Eteint");
        const std::string gift = gives(form, care, ", ");
        view_.text(w + "_Effet", !ok ? "Déjà fait" : !gift.empty() ? gift : turn.fresh ? "Deux bonnes humeurs" : turn.good ? "Une bonne humeur" : "Rien");
        view_.style(w + "_Effet", !ok ? "Eteint" : "Bon");
        // Ce qui change la décision passe avant la description : le dernier geste, puis la répétition.
        draw_note(w + "_Texte", !ok ? "Une seule fois par ouvrage." : last ? "Dernier geste : l’ouvrage sera posé." : tired ? "Deux fois de suite : " + number(desk_.again()) + " de moins." : !cost ? "Sans prendre de temps." : words.text, last || tired);
    }
}

// ---------------------------------------------------------------- La trempe

void Workbench::draw_temper() {
    const Row& p = chosen();
    if (p.id.empty()) return;
    const ItemInfo& now = catalog_.item(p.id);
    const int is = untemper(p.id).second, most = desk_.most(p.id);
    Tempering t;
    const bool next = ahead(t);
    const ItemInfo& then = catalog_.item(next ? t.item : p.id);
    draw_thing("Piece", p.id);
    view_.text("Piece_Nom", catalog_.item(untemper(p.id).first).name);
    view_.text("Piece_Genre", catalog_.rarity(now.rarity) + " · " + catalog_.category(now.category) + (now.min_level > 1 ? " · niveau\u00A0" + number(now.min_level) : "")); view_.style("Piece_Genre", now.rarity);
    const craft::First* first = desk_.first("temper:" + untemper(p.id).first);
    view_.text("Piece_Trempe", (is == most ? "Trempée à fond" : is ? plural(is, "trempe", "trempes") + " sur " + number(most) : "Pas encore trempée. Elle en supporte " + number(most) + ".") + (first && is == most && first->mine ? ", la première du monde" : ""));

    // Aujourd'hui, et après la couture que l'on regarde.
    std::vector<Fact> facts;
    std::vector<std::string> before;
    const auto value = [](const ItemInfo& i, const std::string& label) { for (auto& f : i.facts) if (f.first == label) return f.second; return std::string("rien"); };
    for (auto& f : then.facts) { before.push_back(value(now, f.first)); facts.push_back({f.first, f.second, f.second != before.back()}); }
    std::string none;
    if (const long long a = desk_.book().threads(p.id, none), b = next ? desk_.book().threads(t.item, none) : a; a > 0) { before.push_back(plural(a, "fil", "fils")); facts.push_back({"Défaite, elle rend", plural(b, "fil", "fils"), b > a}); }
    view_.text("Gain_Apres", next ? "Trempe\u00A0" + number(step_ + 1) : "");
    for (int i = 0; i < kGains; ++i) {
        const std::string w = Focus::name("Gain", i);
        const bool on = i < int(facts.size());
        view_.shown(w, on);
        if (!on) continue;
        view_.text(w + "_Nom", facts[size_t(i)].label);
        view_.text(w + "_Avant", before[size_t(i)]);
        view_.text(w + "_Apres", next ? facts[size_t(i)].value : ""); view_.style(w + "_Apres", facts[size_t(i)].trend ? "Plus" : "Egal");
    }
    draw_steps(p.id);
}

void Workbench::draw_steps(const std::string& item) {
    const int is = untemper(item).second, most = desk_.most(item);
    const Request order = tempering();
    const std::string why = is < most ? desk_.why(order.verb, order.args) : "";
    for (int i = 0; i < kSteps; ++i) {
        const std::string w = Focus::name("Etape", i);
        const bool some = i < int(desk_.steps().size());
        view_.shown(w, some);
        if (!some) continue;
        const craft::Step& s = desk_.steps()[size_t(i)];
        Tempering t;
        const bool open = desk_.stage(item, i + 1, t);
        draw_back("Etape", i, i == step_);
        view_.style(w + "_Couture", i < is ? "Posee" : i == is && open ? "Prochaine" : "Attente");
        view_.text(w + "_Nom", s.name);
        view_.text(w + "_Ville", s.city);
        view_.text(w + "_Maitre", called(catalog_.npc(s.npc)));
        view_.style(w + "_Marque", i < is ? "Faite" : !open ? "Fermee" : i == is ? "Prochaine" : "Loin");
        view_.text(w + "_Etat", i < is ? "Posée" : !open ? "Trop pour elle" : gold(t.fee));
        view_.style(w + "_Etat", i < is ? "Bon" : !open ? "Eteint" : i == is && desk_.bench().gold < t.fee ? "Alerte" : "Normal");
    }
    const craft::Step& s = desk_.steps()[size_t(step_)];
    Tempering t, plain;
    std::string error;
    const bool next = ahead(t), here = step_ == is && is < most;
    const std::string seen = looked("Demande");                   // une matière que l'on regarde prend la place du récit, le temps de dire d'où elle vient
    view_.text("Etape_Titre", seen.empty() ? s.name + ", à " + s.city : catalog_.item(seen).name);
    view_.text("Etape_Texte", seen.empty() ? s.text : told(catalog_.item(seen)));
    const craft::First* first = desk_.first("temper:" + untemper(item).first);
    const bool alarm = here && !why.empty();
    draw_note("Etape_Note", alarm ? why + "." : here ? "Tout est prêt." : step_ < is ? "Cette couture est posée : elle bat " + plural(is, "fois", "fois") + ", puis se tait." : !next ? "Une pièce plus rare en supporte davantage."
                          : first ? "Première trempée à fond : celle de " + (first->mine ? std::string("toi") : first->who) + "." : "Personne n’en a encore trempé une à fond.", alarm);
    for (int i = 0; i < kAsks; ++i) {
        const std::string w = Focus::name("Demande", i);
        const bool on = next && i < int(t.asks.size());
        view_.shown(w, on);
        if (!on) continue;
        const auto& [asked, qty] = t.asks[size_t(i)];
        const long long have = desk_.held(asked);
        draw_back("Demande", i, false);
        draw_thing(w, asked);
        view_.text(w + "_Nom", catalog_.item(asked).name);
        view_.text(w + "_Sous", asked == CraftBook::kThread ? "En défaisant une pièce" : desk_.maker(asked) ? "Voir sa recette" : "Laissé par un boss"); view_.style(w + "_Sous", "Normal");
        view_.text(w + "_Compte", part(have, qty)); view_.style(w + "_Compte", have >= qty ? "Assez" : "Manque");
    }
    view_.shown("Demande_Vide", !next);
    if (!next) view_.text("Demande_Vide", step_ < is ? "Déjà payée, déjà posée." : "Cette pièce s’arrête à " + plural(most, "trempe", "trempes") + ".");
    Fact price{"Prix de la trempe", "", 0};
    if (next) {
        const std::string base = untemper(item).first;
        desk_.book().step(step_ ? base + "_t" + std::to_string(step_) : base, plain, error);      // le prix sans remise
        price.value = gold(t.fee) + (plain.fee > t.fee ? " au lieu de " + number(plain.fee) : "");
        price.trend = desk_.bench().gold < t.fee ? -1 : plain.fee > t.fee ? 1 : 0;
    }
    draw_fact(view_, "PrixLigne_00", next ? &price : nullptr);
    draw_button(view_, "Forger_01", is == most ? "Trempée à fond" : here ? "Tremper" : "Voir la prochaine", is < most && (!here || why.empty()), lit("Forger", 1));
    const std::string off = chosen().worn ? "Tu la portes : retire-la d’abord" : desk_.why("forge.undo", {item, "1"});
    draw_quiet(view_, "Forger_00", "Défaire", off.empty(), lit("Forger", 0));
    draw_note("Defaire_Note", off.empty() ? "Rend " + times(catalog_.item(CraftBook::kThread).name, desk_.book().threads(item, error)) + ". La pièce disparaît." : off + ".", !off.empty());
}

// ---------------------------------------------------------------- Les procédés perdus

void Workbench::draw_lost() {
    const Process* p = process();
    if (!p) return;
    const craft::Bench& b = desk_.bench();
    const auto q = b.quests.find(p->id);
    static const craft::Quest blank;
    const craft::Quest& quest = q == b.quests.end() ? blank : q->second;
    const Recipe& r = *desk_.book().recipe(p->recipe);
    const std::string item = catalog_.item(p->item).name;
    view_.text("Procede_Nom", p->name);
    view_.text("Procede_Texte", p->text);
    view_.text("Procede_Don", quest.known ? "Tu le sais : " + item + " sort avec " + number(desk_.extra()) + " de plus à chaque fois." : "Retrouvé, il donne " + number(desk_.extra()) + " de plus à chaque fois : " + item + ". Il se cherche à " + p->city + ".");

    const std::vector<std::string> now = laid();
    const auto out = aside_.find(p->id);
    std::string shown;                                            // la matière regardée, dite en toutes lettres
    for (int i = 0; i < kAmong; ++i) {
        const std::string w = Focus::name("Parmi", i);
        const bool on = !quest.known && i < int(p->among.size());
        view_.shown(w, on);
        if (!on) continue;
        const std::string& id = p->among[size_t(i)];
        const bool crossed = out != aside_.end() && out->second.count(id), here = lit("Parmi", i);
        Tile tile;
        tile.item = id; tile.count = desk_.held(id); tile.lit = here; tile.dim = crossed || !desk_.held(id);
        tile.chosen = tile.far = std::find(now.begin(), now.end(), id) != now.end();
        if (crossed) tile.mark = "UI/ICO_Cadenas";
        draw_tile(view_, w, catalog_, tile);
        if (here) shown = catalog_.item(id).name + (desk_.held(id) ? ", " + number(desk_.held(id)) + " dans ton sac" : ", aucun dans ton sac") + (crossed ? " · écarté par toi" : "");
    }
    for (int i = 0; i < kSlots; ++i) {
        const std::string w = Focus::name("Place", i);
        const bool on = !quest.known && i < int(now.size());
        view_.shown(w, on); view_.shown(w + "_Rang", on);
        if (!on) continue;
        Tile tile;
        tile.item = now[size_t(i)]; tile.lit = lit("Place", i); tile.dim = !tile.item.empty() && !desk_.held(tile.item);
        draw_tile(view_, w, catalog_, tile);
        if (tile.lit && !tile.item.empty()) shown = catalog_.item(tile.item).name + ", en " + (i ? number(i + 1) + "e" : "1re") + " place";
    }
    view_.text("Parmi_Nom", quest.known ? "" : shown.empty() ? "Choisis " + number(desk_.slots()) + " matières différentes" : shown);

    const Request order = trying(*p);
    const std::string why = desk_.why(order.verb, order.args), slow = desk_.why("lost.learn", {p->id, std::to_string(p->fee)});
    const craft::First* first = desk_.first("lost:" + p->id);
    for (const char* w : {"Chercher_00", "Chercher_01"}) view_.shown(w, !quest.known);
    view_.text("Essai_Note", quest.known ? "" : "Un essai use une pièce de chaque matière. " + (b.tries > 0 ? "Encore " + plural(b.tries, "essai", "essais") + " aujourd’hui." : std::string("Plus d’essai aujourd’hui.")));
    if (!quest.known) {
        draw_button(view_, "Chercher_00", "Essayer", why.empty(), lit("Chercher", 0));
        draw_button(view_, "Chercher_01", "Apprendre, " + gold(p->fee), slow.empty(), lit("Chercher", 1));
    }
    const long long taught = first ? first->at + desk_.teach_days() * 86400LL : 0;
    std::string said = !first ? "Personne ne l’a encore retrouvé. Le premier nom reste gravé." : "Retrouvé par " + (first->mine ? std::string("toi") : first->who) + ", " + moment(first->at, now_) + ".";
    if (first && !quest.known) said += quest.taught ? " Un maître l’enseigne." : " Un maître l’enseignera " + moment(std::max(taught, now_), now_) + ".";
    const int skill = desk_.skill(r.trade), asked = desk_.lost_skill(*p);
    if (!quest.known && skill < asked) said = std::string(trade(r.trade).name) + ", niveau\u00A0" + number(asked) + " demandé pour chercher. Tu as le niveau\u00A0" + number(skill) + ".";
    draw_note("Lecon_Note", said, !quest.known && skill < asked);

    for (int i = 0; i < kNotes; ++i) {
        const std::string w = Focus::name("Note", i);
        const bool on = i < int(quest.tries.size());
        view_.shown(w, on);
        if (!on) continue;
        const craft::Try& t = quest.tries[size_t(i)];
        for (int k = 0; k < kSlots; ++k) { const std::string n = w + "_" + std::to_string(k); view_.shown(n, k < int(t.order.size())); if (k < int(t.order.size())) view_.image(n, icon(t.order[size_t(k)])); }
        view_.text(w + "_Texte", number(t.placed) + " en place, " + number(t.strayed) + " ailleurs");
    }
    view_.shown("Notes_Vide", quest.tries.empty());
    if (quest.tries.empty()) view_.text("Notes_Vide", quest.known ? "Tu n’as plus rien à chercher ici." : "Tes essais s’écriront ici : combien de matières en place, combien ailleurs.");
}

// ---------------------------------------------------------------- L'ouvrage posé

/** Ce qui a manqué pour monter d'un rang : la forme d'abord, puisque sans elle le soin ne compte pas. */
std::string Workbench::almost() const {
    const int lacks = ended_.need - ended_.form, rank = desk_.rank(ended_);
    const auto& grades = desk_.book().grades();
    if (lacks > 0) return "Il manquait " + number(lacks) + " de forme : sans elle, le soin ne compte pas.";
    if (rank + 1 >= int(grades.size())) return "";
    const auto& g = grades[size_t(rank + 1)];
    return "Encore " + number(g.care - ended_.care) + " de soin, et il passait « " + desk_.grade(g.id).name + " ».";
}

void Workbench::draw_over() {
    view_.shown("Fini", over_);
    if (!over_) return;
    const craft::First* first = desk_.first("master:" + result_.recipe);
    view_.image("Fini_Icone", icon(result_.item));
    view_.text("Fini_Sous", "L’ouvrage est posé");
    view_.text("Fini_Rang", up(desk_.grade(result_.grade).name));
    view_.text("Fini_Nom", times(catalog_.item(result_.item).name, result_.qty));
    view_.text("Fini_Texte", desk_.grade(result_.grade).text);
    view_.text("Fini_Rend", result_.back.empty() ? "" : "Il te reste " + piles(result_.back) + ".");
    const bool named = !engraved_ && first && first->mine;
    const std::string word = named ? "Premier chef-d’œuvre du monde : ton nom est gravé." : almost();
    view_.shown("Fini_Mot", !word.empty());
    view_.text("Fini_Mot", word); view_.style("Fini_Mot", named ? "Premier" : "Conseil");
    draw_button(view_, "Suite_00", "Continuer", true, lit("Suite", 0));
    draw_button(view_, "Suite_01", "Recommencer", desk_.why("work.start", {result_.recipe, "1"}).empty(), lit("Suite", 1));
}

// ---------------------------------------------------------------- L'écran entier

void Workbench::draw_help() {
    const std::string& z = focus_.current();
    std::vector<std::pair<Act, std::string>> help;
    const auto filled = [&] { const auto l = laid(); const size_t at = size_t(focus_.zone("Place").at); return at < l.size() && !l[at].empty(); };
    const std::string verb = over_ ? (focus_.zone("Suite").at ? "Recommencer" : "Continuer") : z == "Ligne" ? "Voir" : z == "Metier" ? "Choisir" : z == "Faisable" ? "Faisables" : z == "Retour" ? "Revenir" : z == "Matiere" || z == "Demande" ? (desk_.maker(asked(z, focus_.zone(z).at)) ? "Sa recette" : "")
                           : z == "Faire" ? (focus_.zone("Faire").at ? "Soigner" : "Fabriquer") : z == "Choisir" ? "Choisir" : z == "Geste" ? "Faire ce geste" : z == "Finir" ? "Poser" : z == "Etape" ? "Vers la trempe" : z == "Forger" ? (focus_.zone("Forger").at ? "Tremper" : "Défaire")
                           : z == "Parmi" ? "Poser" : z == "Place" ? (filled() ? "Retirer" : "") : z == "Chercher" ? (focus_.zone("Chercher").at ? "Apprendre" : "Essayer") : "";
    if (!verb.empty() && focus_.zone(z).count) help.push_back({Act::Accept, verb});
    if (over_) { help.push_back({Act::Back, "Continuer"}); draw_hints(help); return; }
    if (z == "Parmi") help.push_back({Act::Alt1, "Écarter"});
    help.push_back({Act::NextTab, "Onglet suivant"});
    if (z != "Ligne" && !rows_.empty()) help.push_back({Act::PageDown, "Suivant"});
    if (tab_ == kMake) {
        help.push_back({Act::Alt1, "Faisables"});
        help.push_back({Act::Alt2, "Chercher"});
        if (z == "Ligne") help.push_back({Act::Alt3, "Métier"});
    }
    help.push_back({Act::Back, !trail_.empty() ? "Revenir" : tab_ == kMake && !search_.empty() ? "Effacer" : "Fermer"});
    draw_hints(help);
}

void Workbench::draw() {
    static constexpr const char* names[kTabs] = {"PageFabriquer", "PageOuvrage", "PageTremper", "PageProcedes"};
    view_.text("Bourse_Or", number(desk_.bench().gold));
    for (int i = 0; i < kTabs; ++i) {
        const std::string w = Focus::name("Onglet", i);
        view_.shown(w, i < pages());
        draw_tab(view_, w, kTabRows[i].name, kTabRows[i].icon, i == tab_, hovered(w));
    }
    draw_head();
    draw_rows();
    const bool some = opened_ && (tab_ == kWork || !chosen().id.empty());
    for (int i = 0; i < kTabs; ++i) view_.shown(names[i], some && i == tab_);
    view_.shown("Page_Vide", !some);
    if (!some) view_.text("Page_Vide", !opened_ ? "" : tab_ == kTemper ? "Reviens avec une arme ou une armure." : "Rien à montrer ici pour l’instant.");
    else if (tab_ == kMake) draw_make();
    else if (tab_ == kWork) { draw_book(); draw_work(); }
    else if (tab_ == kTemper) draw_temper();
    else draw_lost();
    draw_over();
    draw_help();
}

}  // namespace aelyra::ui
