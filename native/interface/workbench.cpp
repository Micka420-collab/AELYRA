#include "workbench.h"

#include <algorithm>

#include "../combat/temper.h"

namespace aelyra::ui {

using craft::Process;
using craft::Recipe;
using aelyra::Work;

namespace {

constexpr const char* kTradeIds[Workbench::kTrades] = {"", "forge", "woodwork", "alchemy", "cooking"};     // l'ordre des filtres, comme au marché
constexpr size_t kTrail = 8;
constexpr long long kPatience = 15;                               // secondes sans nouvelle de l'ouvrage : on rend la main

std::string gold(long long n) { return number(n) + "\u00A0or"; }
std::string times(const std::string& name, long long n) { return n > 1 ? name + "\u00A0×" + number(n) : name; }

}  // namespace

Workbench::Workbench(const Catalog& catalog) : Board(catalog), desk_(catalog) {
    // Chaque onglet a ses groupes, et ceux des autres sont vides. `key` relie la liste à la page.
    focus_.add({"Ligne", 1, kRows, "Metier", "", "", ""});
    focus_.add({"Metier", kTrades, 1, "Faisable", "Ligne", "", ""});
    focus_.add({"Faisable", 1, 1, "", "Metier", "", ""});
    focus_.add({"Retour", 1, 1, "", "Matiere", "Ligne", ""});
    focus_.add({"Matiere", 1, kNeeds, "Retour", "Faire", "Ligne", ""});
    focus_.add({"Faire", 2, 1, "Matiere", "", "Ligne", ""});
    focus_.add({"Choisir", 1, 1, "", "", "", ""});
    focus_.add({"Geste", kActs, 1, "Finir", "", "", ""});
    focus_.add({"Finir", 1, 1, "", "Geste", "", ""});
    focus_.add({"Etape", kSteps, 1, "", "Demande", "Ligne", ""});
    focus_.add({"Demande", 1, kAsks, "Etape", "Forger", "Ligne", ""});
    focus_.add({"Forger", 2, 1, "Demande", "", "Ligne", ""});
    focus_.add({"Parmi", kAmong, 1, "", "Place", "Ligne", ""});
    focus_.add({"Place", kSlots, 1, "Parmi", "Chercher", "Ligne", ""});
    focus_.add({"Chercher", 2, 1, "Place", "", "Ligne", ""});
    focus_.add({"Suite", 2, 1, "", "", "", ""});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});
    focus_.resize("Onglet", kTabs);
}

// ---------------------------------------------------------------- Données

bool Workbench::rules(const Json& data, std::string& error) {
    craft::CraftDesk next(catalog_);
    if (!next.load(data, error)) return false;
    // L'écran a un nombre fixe de cases : des règles plus longues que lui sont refusées, jamais coupées en silence.
    bool fits = next.steps().size() <= size_t(kSteps) && next.book().moods().size() <= size_t(kMoods) && next.book().grades().size() <= size_t(kGrades) && next.slots() <= kSlots && next.tries_kept() <= kNotes;
    for (auto& [id, r] : next.book().recipes()) fits = fits && r.inputs.size() <= size_t(kNeeds);
    for (auto& p : next.processes()) fits = fits && p.among.size() <= size_t(kAmong);
    for (auto& [id, s] : next.book().trades()) fits = fits && std::find(kTradeIds, kTradeIds + kTrades, id) != kTradeIds + kTrades;
    if (!fits) { error = "atelier : ces règles demandent plus de cases que l’écran n’en a"; return false; }
    desk_ = std::move(next);
    at_ = {}; rows_.clear(); trail_.clear(); draft_.clear(); aside_.clear(); ready_.clear(); search_.clear();
    follow_ = {}; seeking_.clear();
    settled_ = opened_ = starting_ = ending_ = over_ = stale_ = false;
    tab_ = kMake;
    focus_.resize("Ligne", 0);                                    // sans l'état de la personne, rien à montrer encore
    return true;
}

bool Workbench::state(const Json& data) {
    if (!desk_.read(data)) return false;
    renew();
    return true;
}

bool Workbench::feed(const std::string& what, const Json& data) {
    if (data.kind != Json::Object) return false;
    if (what == "regles") {
        std::string error;
        if (!rules(data, error)) return false;
        refresh();
        return true;
    }
    if (!desk_.ready()) return false;
    if (what == "etat") return state(data);
    if (what != "montrer") return false;
    if (const Json* r = data.find("recette")) return show_recipe(r->str());
    if (const Json* i = data.find("objet")) return show_piece(i->str());
    if (const Json* m = data.find("matiere")) return show_uses(m->str());
    const double page = data["page"].num(-1);
    if (!(page >= 0 && page < pages()) || page != int(page)) return false;
    turn(int(page));
    return true;
}

void Workbench::renew() {
    const Work* w = desk_.work();
    if (stale_ && (!w || w->hold != before_.hold || w->sign != before_.sign)) stale_ = false;
    if (!opened_ && w) tab_ = kWork;                              // un ouvrage attend : il passe devant tout le reste
    opened_ = true;
    if (ending_ && !w) {
        ending_ = false;
        if (tab_ == kWork) { over_ = true; focus_.resize("Suite", 2); focus_.go("Suite", 0); }
        else notice_ = times(catalog_.item(result_.item).name, result_.qty) + " : l’ouvrage est posé, " + desk_.grade(result_.grade).name + ".";
    }
    if (starting_ && w) {
        starting_ = false;
        shut(); trail_.clear();
        tab_ = kWork;
        focus_.resize("Geste", kActs); focus_.go("Geste", 0);
    }
    if (!follow_.id.empty() && (follow_.worn ? desk_.wears(follow_.id) : desk_.held(follow_.id) > followed_)) {     // l'œil suit la pièce sous son nouveau nom
        pick(kTemper, follow_);
        follow_ = {};
    }
    if (const auto q = desk_.bench().quests.find(seeking_); q != desk_.bench().quests.end() && q->second.known) {
        notice_ = desk_.process(seeking_)->name + " : retrouvé. Tu le sauras toujours.";
        seeking_.clear();
    }
    hope_ = w ? desk_.hope(*w) : 0;
    list(false);
    refresh();
}

void Workbench::answered(const Demand& sent, bool ok, const std::string& reason) {
    if (!ok) {
        if (sent.verb == "work.start") starting_ = false;
        if (sent.verb == "work.play" || sent.verb == "work.finish") ending_ = stale_ = false;
        if (sent.verb == "forge.temper") follow_ = {};
        if (sent.verb == "lost.try") seeking_.clear();
    }
    Board::answered(sent, ok, reason);
}

// ---------------------------------------------------------------- Liste

bool Workbench::fits(const Recipe& r) const {
    if (trade_ && r.trade != kTradeIds[trade_]) return false;
    const std::string words = fold(search_);
    if (words.empty() || contains(fold(catalog_.item(r.item).name), words)) return true;
    return std::any_of(r.inputs.begin(), r.inputs.end(), [&](const craft::Pile& p) { return contains(fold(catalog_.item(p.first).name), words); });
}

void Workbench::list(bool asked) {
    if (!opened_) return;
    asked = asked || !settled_;
    settled_ = true;
    const Row mine = chosen();
    const int was = focus_.zone("Ligne").at;
    const auto named = [&](const std::string& a, const std::string& b) { const std::string x = fold(catalog_.item(a).name), y = fold(catalog_.item(b).name); return x != y ? x < y : a < b; };
    rows_.clear();
    if (tab_ == kMake) {
        if (asked) { ready_.clear(); for (auto& [id, r] : desk_.book().recipes()) if (doable(r)) ready_.insert(id); }
        // La recette que l'on regarde reste sous les yeux, même quand la dernière fournée vient d'épuiser ses matières.
        for (auto& [id, r] : desk_.book().recipes()) if (fits(r) && (!doable_ || doable(r) || (!asked && id == mine.id))) rows_.push_back({id});
        std::sort(rows_.begin(), rows_.end(), [&](const Row& a, const Row& b) {
            const Recipe &x = *desk_.book().recipe(a.id), &y = *desk_.book().recipe(b.id);
            const size_t p = ready_.count(a.id), q = ready_.count(b.id);
            return p != q ? p > q : x.skill != y.skill ? x.skill < y.skill : x.item != y.item ? named(x.item, y.item) : a.id < b.id;
        });
    } else if (tab_ == kTemper) {
        for (auto& id : desk_.bench().worn) if (desk_.gear(id) && std::find(rows_.begin(), rows_.end(), Row{id, true}) == rows_.end()) rows_.push_back({id, true});
        const auto bag = std::ptrdiff_t(rows_.size());
        for (auto& [id, n] : desk_.bench().bag) if (desk_.gear(id)) rows_.push_back({id});
        std::sort(rows_.begin() + bag, rows_.end(), [&](const Row& a, const Row& b) {
            const int x = catalog_.item(a.id).item_level, y = catalog_.item(b.id).item_level;
            return x != y ? x > y : named(a.id, b.id);
        });
    } else if (tab_ == kLost) for (auto& p : desk_.processes()) rows_.push_back({p.id});

    focus_.resize("Ligne", int(rows_.size()));
    if (tab_ == kWork) return;
    if (rows_.empty()) { at_[size_t(tab_)] = {}; return; }
    const auto it = std::find(rows_.begin(), rows_.end(), mine);
    const int at = it != rows_.end() ? int(it - rows_.begin()) : asked ? 0 : std::min(was, int(rows_.size()) - 1);
    if (it == rows_.end()) pick(tab_, rows_[size_t(at)]);         // le choix a disparu : son voisin, ou le premier
    focus_.zone("Ligne").at = at;
    focus_.reveal("Ligne");
}

void Workbench::pick(int tab, const Row& row) {
    at_[size_t(tab)] = row;
    if (tab == kTemper) step_ = std::max(0, std::min(untemper(row.id).second, desk_.most(row.id) - 1));     // la prochaine couture, ou la dernière posée
}

void Workbench::neighbour(int by) {
    const int next = focus_.zone("Ligne").at + by;
    if (next < 0 || next >= int(rows_.size())) return;
    trail_.clear();
    pick(tab_, rows_[size_t(next)]);
    focus_.zone("Ligne").at = next;
    focus_.reveal("Ligne");
    cue("Page");
}

// ---------------------------------------------------------------- D'un onglet à l'autre

void Workbench::leaf(int page) {
    shut();
    trail_.clear();
    tab_ = (page % pages() + pages()) % pages();
    list(true);
    settle();
    home();
    cue("Page");
}

void Workbench::turn(int page) {
    leaf(page);
    refresh();
}

void Workbench::home() {
    for (const char* zone : {"Suite", "Geste", "Choisir", "Ligne", "Metier"}) if (focus_.go(zone)) return;
}

void Workbench::enter() {
    settle();
    for (const char* zone : {"Faire", "Etape", "Parmi"}) if (focus_.go(zone)) return;
}

bool Workbench::show_recipe(const std::string& id) {
    const Recipe* r = desk_.book().recipe(id);
    if (!r) return false;
    shut(); trail_.clear();
    open(*r);
    refresh();
    return true;
}

bool Workbench::show_piece(const std::string& item) {
    if (!desk_.gear(item) || (!desk_.wears(item) && !desk_.held(item))) return false;
    shut(); trail_.clear();
    tab_ = kTemper;
    pick(kTemper, {item, desk_.wears(item)});
    list(false);
    settle();
    focus_.go("Ligne");
    refresh();
    return true;
}

bool Workbench::show_uses(const std::string& material) {
    const ItemInfo& item = catalog_.item(material);
    if (item.serves.empty()) return false;
    shut(); trail_.clear();
    tab_ = kMake;
    trade_ = 0; doable_ = false; search_ = item.name;             // comme une recherche : elle se voit, et s'efface
    at_[kMake] = {};
    list(true);
    settle();
    focus_.go("Ligne");
    refresh();
    return true;
}

void Workbench::open(const Recipe& r) {
    tab_ = kMake;
    at_[kMake] = {r.id};
    if (!fits(r)) { trade_ = 0; search_.clear(); }                // un filtre ne cache jamais ce que l'on vient de demander
    settled_ = true;
    list(false);
    settle();
    focus_.go("Ligne");
}

void Workbench::visit(const std::string& recipe) {
    if (trail_.size() == kTrail) trail_.erase(trail_.begin());
    trail_.push_back({tab_, step_, chosen()});
    open(*desk_.book().recipe(recipe));
    focus_.go("Faire", 0);
    cue("Page");
}

void Workbench::pop() {
    const Spot from = trail_.back();
    trail_.pop_back();
    tab_ = from.tab;
    at_[size_t(tab_)] = from.row;
    list(false);
    if (chosen() == from.row) step_ = from.step;
    settle();
    if (!focus_.go(tab_ == kMake ? "Matiere" : "Demande")) enter();
    cue("Annuler");
}

void Workbench::shut() {
    if (!over_) return;
    over_ = false;
    focus_.resize("Suite", 0);
    settle();
    home();
}

// ---------------------------------------------------------------- Demandes

bool Workbench::refuse(const std::string& reason) {
    notice_ = reason;
    cue("Refuser");
    return true;
}

bool Workbench::busy() const { return waiting("work.play") || waiting("work.finish") || (stale_ && now_ - sent_at_ < kPatience); }

// Ce que l'écran dira quand le serveur aura accepté. Un geste de l'ouvrage n'a rien à dire : il se voit.
std::string Workbench::thanks(const Request& order) const {
    const auto count = [&](size_t i) { return std::max(1LL, std::strtoll(order.args[i].c_str(), nullptr, 10)); };
    if (order.verb == "craft.make") { const Recipe& r = *desk_.book().recipe(order.args[0]); return times(catalog_.item(r.item).name, desk_.yields(r) * count(1)) + " : c’est dans ton sac."; }
    if (order.verb == "forge.temper") return catalog_.item(follow_.id).name + " : c’est fait.";
    if (order.verb == "forge.undo") { std::string none; return times(catalog_.item(CraftBook::kThread).name, desk_.book().threads(order.args[0], none) * count(1)) + " : c’est dans ton sac."; }
    if (order.verb == "lost.learn") return desk_.process(order.args[0])->name + " : tu le sauras toujours.";
    return "";
}

void Workbench::send(const Request& order) {
    const std::string& verb = order.verb;
    const Work* w = desk_.work();
    if (verb == "forge.temper") {
        Tempering t;
        std::string error;
        if (!desk_.step(order.args[0], t, error)) { refuse(error); return; }
        follow_ = {t.item, order.args.size() > 2};
        followed_ = desk_.held(t.item);
    }
    if (!ask_once(verb, order.args, thanks(order))) return;
    if (verb == "work.start") starting_ = true;
    if (verb == "lost.try") seeking_ = order.args[0];
    if (!w || (verb != "work.play" && verb != "work.finish")) return;
    before_ = *w; stale_ = true; sent_at_ = now_;
    CraftBook::Turn turn;
    std::string error;
    turn.work = *w;
    if (verb == "work.play") desk_.book().gesture(*w, order.args[0], turn, error);
    if (verb == "work.play" && turn.work.hold > 0) return;
    ended_ = turn.work;
    result_ = desk_.outcome(ended_);                              // le hasard ne touche que les humeurs à venir : ce dernier geste est déjà connu
    engraved_ = desk_.first("master:" + w->recipe) != nullptr;
    ending_ = true;
}

void Workbench::question(const Request& order, Dialog d) {
    pending_ = order;                                             // ce qui partira est ce qui a été montré, même si le monde change
    d.tag = order.verb;
    confirm(std::move(d));
}

bool Workbench::go(const Request& order) {
    if (const std::string reason = desk_.why(order.verb, order.args); !reason.empty()) return refuse(reason);
    send(order);
    if (notice_.empty()) cue("Valider");
    return true;
}

bool Workbench::make() {
    const Recipe& r = *recipe();
    const Request one{"craft.make", {r.id, "1"}};
    const int most = desk_.times(r, CraftBook::kMost);
    if (most < 2 || !desk_.why(one.verb, one.args).empty()) return go(one);
    Dialog d;
    d.title = "Combien de fois\u00A0?"; d.yes = "Fabriquer"; d.low = 1; d.high = most; d.value = 1;
    d.text = "Une fois donne " + times(catalog_.item(r.item).name, desk_.yields(r)) + ". Tes matières suffisent pour " + number(most) + "\u00A0fois.";
    question(one, std::move(d));
    return true;
}

bool Workbench::begin(const Recipe& r) {
    const Request one{"work.start", {r.id, "1"}};
    if (const std::string reason = desk_.why(one.verb, one.args); !reason.empty()) return refuse(reason);
    const auto hold = desk_.bench().holds.find(r.trade);
    Dialog d;
    d.title = "Soigner cet ouvrage\u00A0?"; d.yes = "Commencer"; d.no = "Plus tard";
    d.low = 1; d.high = catalog_.item(r.item).stack > 1 ? desk_.times(r, desk_.book().batches()) : 1; d.value = 1;
    d.text = (hold == desk_.bench().holds.end() ? "" : "Tu auras " + plural(hold->second, "geste", "gestes") + ". ") + "Les matières quittent ton sac et t’attendent sur l’établi, même si tu t’en vas.";
    question(one, std::move(d));
    return true;
}

bool Workbench::play(int index) {
    if (busy()) return refuse(kWait);
    return go({"work.play", {gesture(index)}});
}

bool Workbench::finish() {
    const Work& w = *desk_.work();
    if (busy()) return refuse(kWait);
    const int rank = desk_.rank(w);
    if (rank >= hope_) return go({"work.finish", {}});
    Dialog d;
    d.title = "Poser l’ouvrage maintenant\u00A0?"; d.yes = "Le poser"; d.no = "Continuer"; d.danger = true;
    d.text = "Tel quel, il est " + desk_.grade(desk_.book().grades()[size_t(rank)].id).name + ". Avec " + (w.hold > 1 ? "les " + plural(w.hold, "geste", "gestes") + " qui restent" : std::string("le geste qui reste")) + ", il peut encore être "
           + desk_.grade(desk_.book().grades()[size_t(hope_)].id).name + ".";
    question({"work.finish", {}}, std::move(d));
    return true;
}

Request Workbench::tempering() const {
    const Row& p = chosen();
    Request order{"forge.temper", {p.id, "0"}};
    Tempering t;
    std::string error;
    if (desk_.step(p.id, t, error)) order.args[1] = std::to_string(t.fee);
    if (p.worn) order.args.push_back("worn");
    return order;
}

bool Workbench::dip() {
    const Row& p = chosen();
    const int next = untemper(p.id).second;
    if (step_ != next && next < desk_.most(p.id)) { step_ = next; cue("Survol"); return true; }      // on regardait plus loin : voici d'abord la prochaine
    const Request order = tempering();
    if (const std::string reason = desk_.why(order.verb, order.args); !reason.empty()) return refuse(reason);
    Tempering t;
    std::string error;
    desk_.step(p.id, t, error);
    Dialog d;
    d.title = "Poser cette couture\u00A0?"; d.yes = "Tremper"; d.no = "Attendre";
    d.text = catalog_.npc(t.npc) + " s’en occupe tout de suite. Rien ne rate et rien ne casse" + (p.worn ? ", et tu la gardes sur toi." : ".");
    question(order, std::move(d));
    return true;
}

bool Workbench::undo() {
    const Row& p = chosen();
    if (p.worn) return refuse("Tu la portes : retire-la d’abord");
    const Request one{"forge.undo", {p.id, "1"}};
    if (const std::string reason = desk_.why(one.verb, one.args); !reason.empty()) return refuse(reason);
    Dialog d;
    d.title = "Défaire cette pièce\u00A0?"; d.yes = "Défaire"; d.no = "Garder"; d.danger = true;
    d.low = 1; d.high = std::min<long long>(CraftBook::kMost, desk_.held(p.id)); d.value = 1;
    d.text = catalog_.item(p.id).name + " disparaît pour toujours. Ses fils serviront à une autre.";
    question(one, std::move(d));
    return true;
}

Request Workbench::trying(const Process& p) const {
    const auto it = draft_.find(p.id);
    return {"lost.try", {p.id, craft::one_argument(it == draft_.end() ? std::vector<std::string>(size_t(desk_.slots())) : it->second)}};
}

bool Workbench::learn() {
    const Process& p = *process();
    const Request order{"lost.learn", {p.id, std::to_string(p.fee)}};
    if (const std::string reason = desk_.why(order.verb, order.args); !reason.empty()) return refuse(reason);
    Dialog d;
    d.title = "Apprendre ce procédé\u00A0?"; d.yes = "Apprendre"; d.no = "Chercher encore";
    d.text = p.name + " : quelqu’un l’a déjà retrouvé, et un maître peut te le montrer. Tu le sauras toujours.";
    question(order, std::move(d));
    return true;
}

void Workbench::confirmed(const std::string& tag, long long value) {
    if (tag != pending_.verb) return;
    if (tag == "craft.make" || tag == "work.start" || tag == "forge.undo") pending_.args[1] = std::to_string(std::max(1LL, value));
    // Le monde a pu changer pendant la question : on le dit, sans rien envoyer.
    if (const std::string reason = desk_.why(tag, pending_.args); !reason.empty()) refuse(reason);
    else send(pending_);
}

std::string Workbench::dialog_note(const std::string& tag, long long value) {
    value = std::max(1LL, value);
    const std::string id = pending_.args.empty() ? "" : pending_.args[0];
    if (tag == "craft.make" || tag == "work.start") {
        const Recipe* r = desk_.book().recipe(id);
        if (!r) return "";
        const std::string price = r->fee ? "Prix : " + gold(r->fee * value) + "." : "Sans frais d’établi.";
        return tag == "craft.make" ? "Tu auras " + times(catalog_.item(r->item).name, desk_.yields(*r) * value) + ". " + price
                                   : price + " Ensuite, " + (desk_.bench().left > 1 ? "encore " + plural(desk_.bench().left - 1, "ouvrage", "ouvrages") : std::string("plus aucun ouvrage")) + " aujourd’hui.";
    }
    if (tag == "forge.temper") {
        Tempering t;
        std::string error, price = "Prix : " + gold(std::strtoll(pending_.args[1].c_str(), nullptr, 10));
        if (desk_.step(id, t, error)) for (auto& [item, qty] : t.asks) price += ", " + times(catalog_.item(item).name, qty);
        return price + ".";
    }
    if (tag == "forge.undo") { std::string error; return "Tu récupères " + times(catalog_.item(CraftBook::kThread).name, desk_.book().threads(id, error) * value) + "."; }
    if (tag == "lost.learn") return "Prix : " + gold(std::strtoll(pending_.args[1].c_str(), nullptr, 10)) + ".";
    return "";
}

// ---------------------------------------------------------------- Gestes

std::string Workbench::gesture(int index) const {
    static constexpr const char* ids[kActs] = {"shape", "polish", "rest", "sign"};
    return ids[size_t(index)];
}

int Workbench::aim() const {
    if (tab_ != kWork || !desk_.work()) return -1;
    for (int i = 0; i < kActs; ++i) if (hovered(Focus::name("Geste", i))) return i;
    return focus_.on("Geste") && device_ != Device::Touch ? focus_.zone("Geste").at : -1;
}

std::vector<std::string>& Workbench::draft(const Process& p) {
    auto& laid = draft_[p.id];
    laid.resize(size_t(desk_.slots()));
    return laid;
}

std::vector<std::string> Workbench::laid() const {
    const Process* p = process();
    const auto it = p ? draft_.find(p->id) : draft_.end();
    return it == draft_.end() ? std::vector<std::string>(size_t(desk_.slots())) : it->second;
}

bool Workbench::press(const std::string& zone, int index) {
    if (zone == "Onglet") { leaf(index); return true; }
    if (zone == "Ligne") { if (!again()) return false; enter(); cue("Page"); return true; }
    if (zone == "Metier") { trade_ = index; list(true); cue("Plier"); return true; }
    if (zone == "Faisable") { doable_ = !doable_; list(true); cue("Plier"); return true; }
    if (zone == "Retour") { pop(); return true; }
    if (zone == "Matiere" || zone == "Demande") {
        const std::string item = asked(zone, index);
        const Recipe* r = desk_.maker(item);
        const ItemInfo& raw = catalog_.item(item);
        if (r) { visit(r->id); return true; }
        if (device_ == Device::Touch && !again()) return false;   // au doigt, toucher une première fois ouvre la fiche
        if (!raw.tradable) return refuse(raw.name + " ne s’achète pas : sa fiche dit où en trouver");
        ask("ouvrir_ecran", {"Marche", "acheter", item});
        return true;
    }
    if (zone == "Faire") { if (!index) return make(); if (desk_.work()) { leaf(kWork); return true; } return begin(*recipe()); }
    if (zone == "Choisir") { leaf(kMake); return true; }
    if (zone == "Geste") return play(index);
    if (zone == "Finir") return finish();
    if (zone == "Etape") { if (!again()) return false; focus_.go("Forger", 1); cue("Survol"); return true; }
    if (zone == "Forger") return index ? dip() : undo();
    if (zone == "Suite") {
        const Recipe* r = desk_.book().recipe(result_.recipe);
        shut();
        if (index) return begin(*r);
        cue("Page");
        return true;
    }
    const Process* p = process();
    if (!p) return false;
    if (zone == "Chercher") return index ? learn() : go(trying(*p));
    if (zone == "Parmi") {
        auto& laid = draft(*p);
        const std::string& item = p->among[size_t(index)];
        auto it = std::find(laid.begin(), laid.end(), item);
        if (it != laid.end()) { it->clear(); cue("Annuler"); return true; }
        it = std::find(laid.begin(), laid.end(), "");
        if (it == laid.end()) return refuse("Toutes les places sont prises : libères-en une");
        *it = item;
        cue("Valider");
        return true;
    }
    if (zone == "Place") {
        auto& laid = draft(*p);
        if (laid[size_t(index)].empty()) return refuse("Choisis une matière au-dessus : elle viendra à la première place libre");
        laid[size_t(index)].clear();
        cue("Annuler");
        return true;
    }
    return false;
}

// Une matière que les essais ont écartée : la marque ne sert qu'à soi, et n'empêche rien.
bool Workbench::second(const std::string& zone, int index) {
    const Process* p = process();
    if (!p || zone != "Parmi") return false;
    auto& out = aside_[p->id];
    const std::string& item = p->among[size_t(index)];
    if (!out.erase(item)) out.insert(item);
    cue("Plier");
    return true;
}

bool Workbench::key(Act action) {
    if (action == Act::NextTab || action == Act::PrevTab) { leaf(tab_ + (action == Act::NextTab ? 1 : -1)); return true; }
    if (over_) return false;
    if (tab_ == kMake) {
        if (action == Act::Alt1) return press("Faisable", 0);
        if (action == Act::Alt2) { edit("Recherche"); return true; }
        if (action == Act::Alt3) return press("Metier", (trade_ + 1) % kTrades);
    }
    // D'une page, on passe à la ligne voisine sans revenir à la liste.
    if ((action == Act::PageUp || action == Act::PageDown) && !focus_.on("Ligne") && !rows_.empty()) { neighbour(action == Act::PageUp ? -1 : 1); return true; }
    const Zone& z = focus_.zone(focus_.current());
    if (action == Act::Right && focus_.on("Ligne") && z.count) { enter(); cue("Survol"); return true; }
    if (action == Act::Left && z.left == "Ligne" && z.at % z.cols == 0 && focus_.go("Ligne")) { cue("Survol"); return true; }
    return false;
}

bool Workbench::click(const std::string& widget) {
    if (widget != "Fini_Voile" || !over_) return false;
    shut();
    cue("Page");
    return true;
}

bool Workbench::back() {
    if (over_) { shut(); cue("Annuler"); return true; }
    if (!trail_.empty()) { pop(); return true; }
    if (tab_ == kMake && !search_.empty()) { search_.clear(); list(true); return true; }
    close();
    return true;
}

void Workbench::moved(const std::string& zone, int index) {
    if (zone != "Suite") shut();
    if (zone == "Ligne" && index < int(rows_.size())) {
        if (!(rows_[size_t(index)] == chosen())) trail_.clear();
        pick(tab_, rows_[size_t(index)]);
    }
    if (zone == "Etape") step_ = index;
}

void Workbench::wrote(const std::string& field, const std::string& text) {
    if (field != "Recherche") return;
    search_ = text;
    list(true);
    if (!rows_.empty()) focus_.go("Ligne");
}

std::string Workbench::grab(const std::string& widget) {
    std::string zone;
    int slot = 0;
    const Process* p = process();
    if (!p || dialog().open || !Focus::parse(widget, zone, slot) || !focus_.zone(zone).holds(slot)) return "";
    const std::string item = zone == "Parmi" ? p->among[size_t(slot)] : zone == "Place" ? laid()[size_t(slot)] : "";
    return item.empty() ? "" : icon(item);
}

bool Workbench::drop(const std::string& from, const std::string& to) {
    std::string a, b;
    int i = 0, j = 0;
    if (grab(from).empty() || !Focus::parse(from, a, i)) return false;
    const Process& p = *process();
    auto& laid = draft(p);
    if (to.empty() && a == "Place") laid[size_t(i)].clear();      // posée dehors, elle retourne au choix
    else if (!Focus::parse(to, b, j) || b != "Place" || !focus_.zone(b).holds(j)) return false;
    else if (a == "Place") std::swap(laid[size_t(i)], laid[size_t(j)]);
    else {
        const std::string& item = p.among[size_t(i)];
        const auto was = std::find(laid.begin(), laid.end(), item);
        if (was != laid.end()) std::swap(*was, laid[size_t(j)]); else laid[size_t(j)] = item;
    }
    refresh();
    return true;
}

// ---------------------------------------------------------------- Groupes

std::string Workbench::asked(const std::string& zone, int index) const {
    if (const Recipe* r = recipe(); r && zone == "Matiere") return r->inputs[size_t(index)].first;
    Tempering t;
    return ahead(t) && index < int(t.asks.size()) ? t.asks[size_t(index)].first : "";
}

std::string Workbench::looked(const std::string& zone) const {
    for (int i = 0; i < focus_.zone(zone).count; ++i) if (hovered(Focus::name(zone, i))) return asked(zone, i);
    return focus_.on(zone) ? asked(zone, focus_.zone(zone).at) : "";
}

std::string Workbench::studied() const {
    const Recipe* plan = recipe();
    const std::string seen = plan ? looked("Matiere") : "";
    return !plan || !seen.empty() ? seen : plan->item;
}

bool Workbench::ahead(Tempering& out) const {
    const Row& p = chosen();
    return tab_ == kTemper && !p.id.empty() && step_ >= untemper(p.id).second && desk_.stage(p.id, step_ + 1, out);
}

void Workbench::settle() {
    // Un groupe qui réapparaît reprend son choix, que Focus oublie quand il se vide.
    const auto size = [&](const char* id, int count, int at = 0) {
        const bool back = !focus_.zone(id).count && count;
        focus_.resize(id, count);
        if (back || (count && focus_.zone(id).at != at && std::string(id) == "Etape")) { focus_.zone(id).at = std::min(at, count - 1); focus_.reveal(id); }
    };
    const Recipe* r = opened_ ? recipe() : nullptr;
    const Work* w = tab_ == kWork ? desk_.work() : nullptr;
    const bool piece = tab_ == kTemper && !chosen().id.empty();
    const Process* p = process();
    const auto quest = p ? desk_.bench().quests.find(p->id) : desk_.bench().quests.end();
    const bool open = p && !(quest != desk_.bench().quests.end() && quest->second.known);
    Tempering t;
    size("Metier", tab_ == kMake && opened_ ? kTrades : 0, trade_); size("Faisable", tab_ == kMake && opened_);
    size("Retour", tab_ == kMake && !trail_.empty()); size("Matiere", r ? int(r->inputs.size()) : 0); size("Faire", r ? 2 : 0);
    size("Choisir", tab_ == kWork && opened_ && !w); size("Geste", w ? kActs : 0); size("Finir", w != nullptr);
    size("Etape", piece ? int(desk_.steps().size()) : 0, step_); size("Demande", ahead(t) ? std::min(kAsks, int(t.asks.size())) : 0); size("Forger", piece ? 2 : 0, 1);
    size("Parmi", open ? int(p->among.size()) : 0); size("Place", open ? desk_.slots() : 0); size("Chercher", open ? 2 : 0);
    size("Suite", over_ ? 2 : 0); size("Onglet", pages());
    if (!focus_.zone(focus_.current()).count || focus_.on("Onglet")) home();
}

}  // namespace aelyra::ui
