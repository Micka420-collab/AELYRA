#include "loom.h"

#include <algorithm>
#include <cstdlib>
#include <numeric>

#include "strict.h"

namespace aelyra::ui {

namespace {

struct School { const char *id, *name, *the; };
constexpr School kNames[] = {{"blade", "Épée", "l’épée"}, {"axe", "Hache", "la hache"}, {"staff", "Bâton", "le bâton"}, {"necromancer", "Cloche", "la cloche"}, {"bow", "Arc", "l’arc"}};
constexpr const char* kShapes[] = {"Rond", "Losange", "Noeud", "Sceau"};              // dans l'ordre de Knot
constexpr const char* kSorts[] = {"point à trois rangs", "motif", "couture", "maître-point"};
constexpr const char* kSilks[Loom::kBranches] = {"Or", "Corail", "Azur"};              // une soie par branche, comme tools/interface/trame.py
constexpr const char* kMotto = "Ce qui est cousu en toi ne tombe pas.";

const School& school(const std::string& id) {
    static constexpr School none{"", "", "cette arme"};
    for (auto& s : kNames) if (id == s.id) return s;
    return none;
}

// Les trois arbres d'une seule branche à gauche, les trois mélanges à droite.
constexpr int kAdviceOrder[Loom::kAdvices] = {0, 3, 1, 4, 2, 5};

int total(const std::vector<int>& ranks) { return std::accumulate(ranks.begin(), ranks.end(), 0); }

// Place d'un point pour les flèches : colonne de 0 à 10, étage de 0 à 6. Les coutures pendent entre deux étages et entre deux branches.
struct Spot { int col, row; };
Spot spot(int i) {
    if (i >= Loom::kBranch * Loom::kBranches) return {i % Loom::kBranch == 0 ? 3 : i % Loom::kBranch == 1 ? 7 : 5, 4};
    const int b = i / Loom::kBranch, k = i % Loom::kBranch;
    return k < 8 ? Spot{b * 4 + k % 2 * 2, k / 2} : Spot{b * 4 + 1, k - 3};
}

// L'image de la pièce qui porte un point : « Noeud_OrCorail » pour la couture des deux premières branches.
std::string medal(const TalentNode& n, const char* state) {
    std::string out = std::string("UI/Medaillon_") + kShapes[size_t(n.kind)] + "_";
    if (*state) return out + state;
    return n.kind == Knot::Seam ? out + kSilks[n.left] + kSilks[n.right] : out + kSilks[n.branch];
}

}  // namespace

Loom::Loom(const Catalog& catalog) : Board(catalog) {
    // À gauche, l'arbre ; à droite, du haut vers le bas : le point choisi, les arbres conseillés, la validation.
    focus_.add({"Point", kPoints, 1, "Ecole", "", "", "Geste"});
    focus_.add({"Ecole", kSchools, 1, "", "Point", "", "Geste"});
    focus_.add({"Geste", 2, 1, "Ecole", "Conseil", "Point", ""});
    focus_.add({"Conseil", 2, kAdvices / 2, "Geste", "Valider", "Point", ""});
    focus_.add({"Valider", 1, 1, "Conseil", "Pied", "Point", ""});
    focus_.add({"Pied", 2, 1, "Valider", "", "Point", ""});
    focus_.resize("Point", kPoints);
    focus_.resize("Ecole", kSchools);
    focus_.resize("Conseil", kAdvices);                                  // ceux d'une autre école se lisent aussi
    for (auto& t : catalog.talents) {
        kept_.push_back(std::vector<int>(t.nodes.size(), 0));
        const ItemInfo* first = nullptr;                                // l'icône d'une école : sa première arme
        for (auto& row : catalog.items) {
            const ItemInfo& i = row.second;
            if (i.slot == "weapon" && i.class_id == t.class_id && (!first || i.min_level < first->min_level)) first = &i;
        }
        icons_.push_back(first ? icon(first->id) : "UI/ICO_Epee");
    }
}

// ---------------------------------------------------------------- Données

bool Loom::feed(const std::string& what, const Json& data) {
    if (what != "trame" || data.kind != Json::Object) return false;
    Strict r;
    Weave w;
    w.class_id = r.word(data["classe"]);
    w.level = r.small(data["niveau"], 1, 1000);
    for (auto& f : r.table(data["arbres"]).fields) w.codes[f.first] = r.word(f.second);
    if (!r.ok || !woven(w)) return false;
    refresh();
    return true;
}

bool Loom::woven(const Weave& state) {
    std::vector<std::vector<int>> kept;
    int worn = -1;
    size_t known = 0;
    std::string error;
    for (size_t i = 0; i < catalog_.talents.size(); ++i) {
        const TalentTree& t = catalog_.talents[i];
        const auto code = state.codes.find(t.class_id);
        std::vector<int> ranks(t.nodes.size(), 0);
        if (code != state.codes.end()) {
            ++known;
            if (!catalog_.pattern.decode(t.nodes, code->second, ranks, error) || !catalog_.pattern.check(t.nodes, int(t.branches.size()), state.level, ranks, error)) return false;
        }
        if (t.class_id == state.class_id) worn = int(i);
        kept.push_back(std::move(ranks));
    }
    if (worn < 0 || state.level < 1 || known != state.codes.size()) return false;
    // Le brouillon survit s'il a été composé pour cette école, s'il différait de ce qui était cousu, et s'il tient dans le niveau d'aujourd'hui.
    const TalentTree& t = catalog_.talents[size_t(worn)];
    const bool stays = worn == worn_ && changed() && catalog_.pattern.check(t.nodes, int(t.branches.size()), state.level, draft_, error);
    if (worn != worn_) show(worn);
    worn_ = worn;
    level_ = state.level;
    kept_ = std::move(kept);
    if (!stays) draft_ = kept_[size_t(worn_)];
    return true;
}

const std::vector<int>& Loom::ranks() const { return mine() ? draft_ : kept_[size_t(shown_)]; }
int Loom::left() const { return mine() ? catalog_.pattern.points(level_) - total(draft_) : 0; }

// ---------------------------------------------------------------- Composer

std::string Loom::need(int point) const {
    const TalentTree& t = tree();
    const TalentNode& n = t.nodes[size_t(point)];
    std::string why;
    catalog_.pattern.opens(catalog_.pattern.hold(t.nodes, int(t.branches.size()), ranks()), n, level_, why);
    return why;
}

bool Loom::reset(const std::vector<int>& ranks) {
    if (draft_ == ranks) return false;
    draft_ = ranks;
    return true;
}

bool Loom::sew(int point) {
    if (!mine()) return refuse("Cet arbre est celui d’une autre école");
    const TalentTree& t = tree();
    const TalentNode& n = t.nodes[size_t(point)];
    const bool full = draft_[size_t(point)] >= catalog_.pattern.most(n.kind);
    if (full) return refuse(n.ranks.size() > 1 ? "Ce point a déjà tous ses rangs" : "Ce point est déjà cousu");
    const std::string why = need(point);
    if (!why.empty()) return refuse(why);
    // Un maître-point prend la place de l'autre : rien ne tient à lui, l'échange est donc toujours permis.
    std::vector<int> next = draft_;
    std::string gone;
    for (size_t i = 0; n.kind == Knot::Master && catalog_.pattern.masters() == 1 && i < next.size(); ++i)
        if (t.nodes[i].kind == Knot::Master && next[i]) { next[i] = 0; gone = t.nodes[i].name; }
    ++next[size_t(point)];
    std::string error;
    if (!catalog_.pattern.check(t.nodes, int(t.branches.size()), level_, next, error)) return refuse(error);
    draft_ = std::move(next);
    if (!gone.empty()) notice_ = "« " + gone + " » lui laisse la place : un seul maître-point à la fois.";
    cue("Regler");
    return true;
}

bool Loom::unpick(int point) {
    if (!mine()) return refuse("Cet arbre est celui d’une autre école");
    if (!draft_[size_t(point)]) return refuse("Rien n’est cousu ici");
    const TalentTree& t = tree();
    std::vector<int> next = draft_;
    --next[size_t(point)];
    std::string error;
    if (!catalog_.pattern.check(t.nodes, int(t.branches.size()), level_, next, error)) return refuse("D’autres points tiennent à celui-ci : reprends-les d’abord.");
    draft_ = std::move(next);
    cue("Annuler");
    return true;
}

std::vector<int> Loom::advised(int advice) const {
    const TalentTree& t = tree();
    std::vector<int> out(t.nodes.size(), 0);
    const auto& path = t.advices[size_t(kAdviceOrder[advice])].path;
    const size_t steps = std::min(path.size(), size_t(std::max(0, catalog_.pattern.points(level_))));
    for (size_t k = 0; k < steps; ++k) ++out[size_t(path[k])];
    return out;
}

bool Loom::follow(int advice) {
    if (!mine()) return refuse("Cet arbre est celui d’une autre école");
    if (!reset(advised(advice))) return refuse("Ton arbre est déjà ainsi");
    cue("Accepter");
    return true;
}

bool Loom::send() {
    if (!mine()) return refuse("Cet arbre est celui d’une autre école");
    if (!changed()) return refuse("Ton arbre est déjà ainsi");
    const std::string code = Pattern::encode(draft_);
    if (ask_once("weave", {tree().class_id, code.empty() ? "0" : code}, std::string("Ton arbre est cousu. ") + kMotto)) cue("Valider");
    return true;
}

void Loom::answered(const Demand& sent, bool ok, const std::string& reason) {
    // Accepté : c'est l'arbre parti qui est cousu, pas le brouillon, qui a pu changer entre-temps.
    for (size_t i = 0; ok && sent.verb == "weave" && sent.args.size() == 2 && i < catalog_.talents.size(); ++i) {
        std::string error;
        if (catalog_.talents[i].class_id == sent.args[0]) catalog_.pattern.decode(catalog_.talents[i].nodes, Pattern::tidy(sent.args[1]), kept_[i], error);
    }
    Board::answered(sent, ok, reason);
}

// ---------------------------------------------------------------- Gestes

void Loom::show(int to) {
    shown_ = (to % kSchools + kSchools) % kSchools;
    focus_.zone("Ecole").at = shown_;
}

int Loom::step(Act direction) const {
    const Spot from = spot(chosen());
    const bool across = direction == Act::Left || direction == Act::Right;
    const int sign = direction == Act::Up || direction == Act::Left ? -1 : 1;
    int best = -1, least = 0;
    for (int i = 0; i < kPoints; ++i) {
        const Spot to = spot(i);
        const int ahead = sign * (across ? to.col - from.col : to.row - from.row), aside = std::abs(across ? to.row - from.row : to.col - from.col);
        if (ahead <= 0 || (across && aside)) continue;
        // D'abord le premier étage où un point est presque en face ; à égalité, celui du milieu.
        const int cost = (aside > 1 ? 10000 : 0) + ahead * 100 + aside * 10 + std::abs(to.col - 5);
        if (best < 0 || cost < least) { best = i; least = cost; }
    }
    return best;
}

bool Loom::key(Act action) {
    switch (action) {
        case Act::PrevTab: case Act::NextTab: show(shown_ + (action == Act::NextTab ? 1 : -1)); cue("Page"); return true;
        case Act::Alt2: return send();
        case Act::Alt3: return click("Pied_01");
        case Act::Up: case Act::Down: case Act::Left: case Act::Right: {
            if (!focus_.on("Point")) return false;
            const int next = step(action);
            // Au bout de l'arbre, on passe aux écoles ou à la fiche ; ailleurs, on reste. Le geste est entendu : rendu au tableau, il irait au point d'avant.
            if (next >= 0) focus_.zone("Point").at = next;
            else if (!(action == Act::Up && focus_.go("Ecole")) && !(action == Act::Right && (focus_.go("Geste") || focus_.go("Conseil")))) return true;
            cue("Survol");
            return true;
        }
        default: return false;
    }
}

bool Loom::press(const std::string& zone, int index) {
    if (zone == "Ecole") { if (index != shown_) { show(index); cue("Page"); } return true; }
    if (zone == "Point") return device_ == Device::Touch && !again() ? false : sew(index);      // au doigt, le premier appui ne fait que montrer
    if (zone == "Geste") return index ? unpick(chosen()) : sew(chosen());
    if (zone == "Conseil") return follow(index);
    if (zone == "Valider") return send();
    return click(Focus::name("Pied", index));
}

bool Loom::second(const std::string& zone, int index) { return zone == "Point" && unpick(index); }

bool Loom::click(const std::string& widget) {
    if (widget != "Pied_00" && widget != "Pied_01") return false;
    if (!mine()) return refuse("Cet arbre est celui d’une autre école");
    const bool all = widget == "Pied_01";
    if (!reset(all ? std::vector<int>(draft_.size(), 0) : kept_[size_t(worn_)])) return refuse(all ? "Aucun point n’est cousu" : "Rien n’a changé");
    cue("Annuler");
    return true;
}

void Loom::leave() {
    if (!changed()) { close(); return; }
    Dialog d;
    d.tag = "partir";
    d.title = "Partir sans valider ?";
    d.text = "Ton nouvel arbre n’est pas encore cousu. Si tu pars, il s’efface, et l’ancien reste en place.";
    d.yes = "Partir";
    d.no = "Rester";
    d.danger = true;
    confirm(d);
}

void Loom::confirmed(const std::string& tag, long long) {
    if (tag != "partir") return;
    draft_ = kept_[size_t(worn_)];
    close();
}

void Loom::settle() {
    // La fiche suit la souris ; les flèches reprennent la main dès qu'elles servent, même si la souris n'a pas bougé.
    int over = -1;
    for (int i = 0; i < kPoints && device_ != Device::Touch; ++i) if (hovered(Focus::name("Point", i))) over = i;
    if (over != over_ && over >= 0) focus_.zone("Point").at = over;
    over_ = over;
    focus_.resize("Geste", mine() ? 2 : 0);
    focus_.resize("Valider", mine() ? 1 : 0);
    focus_.resize("Pied", mine() ? 2 : 0);
}

// ---------------------------------------------------------------- Dessin

void Loom::draw() {
    draw_header();
    draw_points();
    draw_card();
    draw_side();
    std::vector<std::pair<Act, std::string>> help;
    if (mine() && focus_.on("Point")) help = {{Act::Accept, "Coudre"}, {Act::Alt1, "Reprendre"}};
    else help = {{Act::Accept, focus_.on("Conseil") ? "Suivre" : "Choisir"}};
    if (changed()) help.push_back({Act::Alt2, "Valider"});
    if (mine() && total(draft_)) help.push_back({Act::Alt3, "Tout reprendre"});
    help.push_back({Act::NextTab, "École"});
    help.push_back({Act::Back, "Fermer"});
    draw_hints(help);
}

void Loom::draw_header() {
    for (int i = 0; i < kSchools; ++i) {
        const std::string w = Focus::name("Ecole", i);
        const std::string& id = catalog_.talents[size_t(i)].class_id;
        draw_tab(view_, w, school(id).name, icons_[size_t(i)], i == shown_, lit("Ecole", i));
    }
    const std::string name = catalog_.class_name(tree().class_id);
    view_.image("Metier", "UI/Metier_" + tree().class_id);
    view_.text("Niveau", worn_ < 0 ? name : name + " · niveau\u00A0" + number(level_));
    const int free = left();
    view_.text("Libres", worn_ < 0 ? kWait : !mine() ? std::string("Tu portes ") + school(catalog_.talents[size_t(worn_)].class_id).the
                         : free ? plural(free, "point à coudre", "points à coudre") : level_ < 2 ? "Ton premier point vient au niveau\u00A02" : changed() ? "Tous tes points sont posés" : "Tous tes points sont cousus");
    view_.style("Libres", free ? "Libre" : "Repos");
}

void Loom::draw_points() {
    const TalentTree& t = tree();
    const Pattern& rules = catalog_.pattern;
    const std::vector<int>& now = ranks();
    const std::vector<int>& kept = kept_[size_t(shown_)];
    const Pattern::Held held = rules.hold(t.nodes, int(t.branches.size()), now);
    for (int s = 0; s < kStrata; ++s) {
        TalentNode probe;
        probe.stratum = s + 1;
        const Pattern::Gate& gate = rules.gate(probe);
        const std::string w = Focus::name("Etage", s);
        view_.text(w, "Niv.\u00A0" + number(gate.level));
        view_.style(w, worn_ >= 0 && level_ >= gate.level ? "Ouvert" : "Ferme");
        view_.shown(w + "_Points", gate.spent > 0);
        if (gate.spent) view_.text(w + "_Points", plural(gate.spent, "point", "points"));
    }
    for (int b = 0; b < kBranches; ++b) {
        const std::string w = Focus::name("Branche", b);
        view_.text(w + "_Nom", t.branches[size_t(b)].name);
        view_.text(w + "_Compte", number(held.spent[size_t(b)]));
        view_.style(w + "_Compte", held.spent[size_t(b)] ? "Tendu" : "Vide");
    }
    for (int i = 0; i < kPoints; ++i) {
        const TalentNode& n = t.nodes[size_t(i)];
        const std::string w = Focus::name("Point", i);
        const int rank = now[size_t(i)], most = rules.most(n.kind);
        std::string why;
        const bool open = worn_ >= 0 && rules.opens(held, n, level_, why);
        view_.image(w + "_Fond", medal(n, rank ? "" : open ? "Ouvert" : "Clos"));
        view_.image(w + "_Signe", "UI/Signe_" + n.sign + (rank ? "_Creux" : ""));
        view_.style(w + "_Signe", rank || open ? "Vif" : "Pale");
        view_.shown(w + "_Halo", mine() && open && rank < most && left() > 0);
        view_.shown(w + "_Choix", i == chosen());
        if (i == chosen()) view_.style(w + "_Choix", lit("Point", i) ? "Vif" : "Loin");
        // La soie est posée quand le serveur a cousu le point ; un point du brouillon ne tient que par un fil de bâti.
        view_.shown(Focus::name("Soie", i), rank > 0 && kept[size_t(i)] > 0);
        view_.shown(Focus::name("Bati", i), rank > 0 && !kept[size_t(i)]);
        view_.shown(w + "_Bati", rank != kept[size_t(i)]);              // ce que « Valider » changera, en plus ou en moins
        for (int k = 0; n.kind == Knot::Stitch && k < kRanks; ++k)
            view_.style(w + "_Rang_" + std::to_string(k), k >= rank ? "Vide" : k >= kept[size_t(i)] ? "Bati" : "Plein");
    }
}

void Loom::draw_card() {
    const TalentTree& t = tree();
    const int i = chosen();
    const TalentNode& n = t.nodes[size_t(i)];
    const int rank = ranks()[size_t(i)], most = catalog_.pattern.most(n.kind);
    const std::string why = worn_ < 0 ? "" : need(i);
    const bool open = worn_ >= 0 && why.empty();
    view_.image("Fiche_Fond", medal(n, rank ? "" : open ? "Ouvert" : "Clos"));
    view_.image("Fiche_Signe", "UI/Signe_" + n.sign + (rank ? "_Creux" : ""));
    view_.text("Fiche_Nom", n.name);
    view_.text("Fiche_Genre", n.kind == Knot::Seam ? "Couture · " + t.branches[size_t(n.left)].name + ", " + t.branches[size_t(n.right)].name
                                                   : t.branches[size_t(n.branch)].name + " · " + kSorts[size_t(n.kind)]);
    for (int k = 0; k < kRanks; ++k) {
        const std::string w = Focus::name("Rang", k);
        const bool on = k < int(n.ranks.size());
        view_.shown(w, on);
        if (!on) continue;
        view_.shown(w + "_Perle", most > 1);
        if (most > 1) view_.image(w + "_Perle", std::string("UI/Perle_") + (k < rank ? kSilks[n.branch] : "Vide"));
        view_.text(w + "_Texte", n.ranks[size_t(k)]);
        view_.style(w + "_Texte", most == 1 || k < rank ? "Acquis" : k == rank ? "Prochain" : "Futur");
    }
    // Ce qui manque, avec les mots du serveur, puis où l'on en est : cousu chez lui, ou seulement posé ici.
    std::string state;
    const int sewn = kept_[size_t(shown_)][size_t(i)];
    const Pattern::Held held = catalog_.pattern.hold(t.nodes, int(t.branches.size()), ranks());
    if (rank >= most) state = rank > sewn ? "Posé : valide ton arbre pour le coudre." : most > 1 ? "Cousu, tous rangs compris." : "Cousu.";
    else if (!why.empty()) {
        state = why + ".";
        if (level_ >= catalog_.pattern.gate(n).level) {                 // il ne manque que des points plus bas
            int have = 0;
            for (int s = 1; n.kind != Knot::Seam && s < n.stratum; ++s) have += held.rows[size_t(n.branch)][size_t(s)];
            state += n.kind == Knot::Seam ? " Il y en a " + number(held.spent[size_t(n.left)]) + " et " + number(held.spent[size_t(n.right)]) + "." : " Il y en a " + number(have) + ".";
        }
    } else if (mine()) {
        const bool taken = n.kind == Knot::Master && held.masters >= catalog_.pattern.masters();
        state = taken ? "Un seul maître-point à la fois : il prendra la place de l’autre." : rank < sewn ? "Repris : valide ton arbre pour le découdre." : left() < 1 ? "Aucun point libre : reprends-en un, ou gagne un niveau." : rank ? "Un point de plus le rend plus fort." : "Un point suffit pour le coudre.";
    }
    view_.text("Fiche_Besoin", state);
    view_.style("Fiche_Besoin", rank >= most && rank == sewn ? "Cousu" : why.empty() ? "Normal" : "Ferme");
    const bool room = why.empty() && rank < most && (left() > 0 || (n.kind == Knot::Master && held.masters > 0));
    for (int k = 0; k < 2; ++k) {
        const std::string w = Focus::name("Geste", k);
        view_.shown(w, mine());
        if (mine()) draw_button(view_, w, k ? "Reprendre" : "Coudre", k ? rank > 0 : room, lit("Geste", k));
    }
}

void Loom::draw_side() {
    const TalentTree& t = tree();
    std::string said;                                                   // ce que dit l'arbre conseillé ou la branche que l'on regarde
    for (int b = 0; b < kBranches; ++b) if (hovered(Focus::name("Branche", b))) said = t.branches[size_t(b)].name + " : " + t.branches[size_t(b)].text;
    for (int i = 0; i < kAdvices; ++i) {
        const std::string w = Focus::name("Conseil", i);
        const TalentTree::Advice& a = t.advices[size_t(kAdviceOrder[i])];
        if (lit("Conseil", i) && (said.empty() || hovered(w))) said = a.name + " : " + a.text;
        view_.text(w + "_Nom", a.name);
        view_.style(w + "_Fond", mine() && draft_ == advised(i) ? (lit("Conseil", i) ? "ChoisiVif" : "Choisi") : lit("Conseil", i) ? "Vif" : "Normal");
    }
    const bool other = worn_ >= 0 && !mine();
    view_.text("Devise", !said.empty() ? said : other && total(kept_[size_t(shown_)]) ? "Ce que tu as cousu ici t’attend : rien ne s’efface quand tu changes d’arme." : kMotto);
    view_.shown("Devise", notice_.empty());
    view_.shown("Repos", other);
    if (other) view_.text("Repos", std::string("Cet arbre se coud avec ") + school(t.class_id).the + " en main. Change d’école d’arme hors combat, et il s’ouvrira.");
    view_.shown("Valider_00", mine());
    view_.shown("Pied_00", mine());
    view_.shown("Pied_01", mine());
    if (!mine()) return;
    const bool waits = waiting("weave") != nullptr;
    int changes = 0;
    for (size_t i = 0; i < draft_.size(); ++i) changes += std::abs(draft_[i] - kept_[size_t(worn_)][i]);
    draw_button(view_, "Valider_00", waits ? "Le serveur relit ton arbre…" : changes ? "Valider " + plural(changes, "changement", "changements") : "Arbre cousu", changes && !waits, lit("Valider", 0));
    draw_button(view_, "Pied_00", "Annuler", changes, lit("Pied", 0));
    draw_button(view_, "Pied_01", "Tout reprendre", total(draft_), lit("Pied", 1));
}

}  // namespace aelyra::ui
