#include "settings.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>

namespace aelyra::ui {

namespace {

constexpr const char* kLists[] = {"Detail", "Ecran", "OptionG", "OptionD", "ActeG", "ActeD"};
constexpr const char kSubtitles[] = "sous_titres", kLargeSubtitles[] = "sous_titres_grands";

bool acts(const std::string& zone) { return zone == "ActeG" || zone == "ActeD"; }
bool rows(const std::string& zone) { return zone == "Detail" || zone == "Ecran" || zone == "OptionG" || zone == "OptionD"; }
bool has(const std::vector<std::string>& list, const std::string& id) { return std::find(list.begin(), list.end(), id) != list.end(); }
bool starts(const std::string& text, const char* head) { return text.rfind(head, 0) == 0; }

// « 1920x1080 » : deux nombres, rien d'autre.
bool is_screen(const std::string& text) {
    const size_t x = text.find('x');
    if (x == std::string::npos || x < 3 || text.size() - x < 4 || text.size() > 11) return false;
    for (size_t i = 0; i < text.size(); ++i) if (i != x && (text[i] < '0' || text[i] > '9')) return false;
    return true;
}
bool whole(const std::string& text, int low, int high, int& out) {
    if (text.empty() || text.size() > 4) return false;
    int n = 0;
    for (char c : text) { if (c < '0' || c > '9') return false; n = n * 10 + (c - '0'); }
    out = n;
    return n >= low && n <= high;
}
std::string joined(const std::vector<std::string>& names, size_t most) {
    std::string out;
    for (size_t i = 0; i < names.size() && i < most; ++i) out += (i ? ", " : "") + names[i];
    if (names.size() > most) out += " et " + plural(static_cast<long long>(names.size() - most), "autre", "autres");
    return out;
}
std::vector<std::string> strings(const Json& list) {
    std::vector<std::string> out;
    for (auto& v : list.items) out.push_back(v.str());
    return out;
}

}  // namespace

Settings::Settings(const Catalog& catalog) : Board(catalog) {
    focus_.add({"Profil", 1, kProfiles, "", "Detail", "", ""});
    focus_.add({"OptionG", 1, kCards, "", "OptionD", "", ""});
    focus_.add({"ActeG", 2, kActs, "", "Defaut", "", "ActeD"});
    focus_.add({"Detail", 1, kDetail, "Profil", "Ecran", "", ""});
    focus_.add({"Ecran", 1, kScreen, "Detail", "Defaut", "", ""});
    focus_.add({"OptionD", 1, kCards, "OptionG", "Defaut", "", ""});
    focus_.add({"ActeD", 2, kMoreActs, "", "Defaut", "ActeG", "Defaut"});
    focus_.add({"Defaut", 1, 1, "", "Retablir", "", ""});
    focus_.add({"Retablir", 1, 1, "Defaut", "", "Defaut", ""});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});
}

// ---------------------------------------------------------------- Table

bool Settings::table(const Json& t) {
    std::vector<Tab> tabs;
    std::vector<Group> groups;
    std::vector<SettingValue> levels;
    std::vector<Setting> settings;
    std::vector<GameAction> actions;
    std::map<std::string, std::string> names[2], chords;
    for (auto& r : t["onglets"].items) tabs.push_back({r["id"].str(), r["nom"].str(), r["icone"].str(), r["forme"].str()});
    for (auto& r : t["groupes"].items) groups.push_back({r["id"].str(), r["onglet"].str(), r["nom"].str(), int(r["colonne"].num())});
    for (auto& r : t["niveaux"].items) levels.push_back({r["id"].str(), r["nom"].str(), r["texte"].str(), ""});
    if (t["schema_version"].num() != 1 || tabs.size() != size_t(kTabs) || levels.size() != size_t(kProfiles) || t["confirmation_s"].num() < 5) return false;
    auto grouped = [&](const std::string& id) { return std::any_of(groups.begin(), groups.end(), [&](const Group& g) { return g.id == id; }); };

    auto read = [&](const Json& r) {
        Setting s;
        s.key = r["cle"].str(); s.group = r["groupe"].str(); s.name = r["nom"].str(); s.help = r["aide"].str(); s.fallback = r["defaut"].str();
        s.unit = r["unite"].str(); s.only = r["seul"].str(); s.risky = r["risque"].truthy(); s.unreal = strings(r["unreal"]);
        const std::string kind = r["genre"].str();
        s.kind = kind == "bascule" ? Setting::Kind::Toggle : kind == "reglette" ? Setting::Kind::Range : Setting::Kind::Choice;
        s.low = int(r["min"].num()); s.high = int(r["max"].num()); s.step = std::max(1, int(r["pas"].num(1)));
        s.quality = r["valeurs"].str() == "niveaux"; s.screen = r["valeurs"].str() == "machine";
        for (auto& v : r["valeurs"].items) s.values.push_back({v["id"].str(), v["nom"].str(), r["precisions"][v["id"].str()].str(), v["unreal"].str()});
        if (s.quality) for (auto& l : levels) s.values.push_back({l.id, l.name, r["precisions"][l.id].str(), l.id});
        const Json& d = r["depend"];
        s.needs = d["cle"].str(); s.needs_text = d["raison"].str(); s.needs_lock = d["bloque"].truthy(); s.needs_except = d.find("sauf") != nullptr;
        s.needs_values = strings(s.needs_except ? d["sauf"] : d["valeurs"]);
        return s;
    };
    for (auto& r : t["reglages"].items) {
        settings.push_back(read(r));
        const Setting& s = settings.back();
        if (s.key.empty() || s.name.empty() || !grouped(s.group)) return false;
        if (s.kind == Setting::Kind::Range ? s.high <= s.low : s.kind == Setting::Kind::Choice && !s.screen && s.values.empty()) return false;
    }
    const Json& k = t["touches"];
    for (const char* family : {"clavier", "souris"}) for (auto& f : k[family].fields) names[0][f.first] = f.second.str();
    for (auto& f : k["manette"].fields) names[1][f.first] = f.second.str();
    for (auto& f : k["combinaison"].fields) chords[f.first] = f.second.str();
    for (auto& f : chords) for (auto& b : k["manette"].fields) names[1][f.first + "+" + b.first] = f.second + " + " + b.second.str();
    for (auto& r : t["actions"].items) {
        actions.push_back({r["id"].str(), r["groupe"].str(), r["nom"].str(), r["aide"].str(), r["touche"].str(), r["bouton"].str(), r["bouton_fixe"].str()});
        const GameAction& a = actions.back();
        if (a.id.empty() || a.name.empty() || !grouped(a.group) || (!a.key.empty() && !names[0].count(a.key)) || (!a.pad.empty() && !names[1].count(a.pad))) return false;
    }
    if (settings.empty() || actions.empty()) return false;

    profile_ = read(t["profil"]);
    profile_.values = levels;
    tabs_.swap(tabs); groups_.swap(groups); levels_.swap(levels); settings_.swap(settings); actions_.swap(actions);
    names_[0].swap(names[0]); names_[1].swap(names[1]); chords_.swap(chords);
    cancel_ = strings(k["annuler"]);
    speaker_ = catalog_.npc(t["exemple"]["personnage"].str());
    sample_ = t["exemple"]["texte"].str();
    patience_ = int(t["confirmation_s"].num());
    now_values_.clear();
    tab(0);
    return true;
}

const Setting* Settings::find(const std::string& key) const {
    if (key == profile_.key && !key.empty()) return &profile_;
    for (auto& s : settings_) if (s.key == key) return &s;
    return nullptr;
}

std::string Settings::value(const std::string& key) const {
    auto it = now_values_.find(key);
    return it == now_values_.end() ? "" : it->second;
}

// « touche.sauter » donne l'action et la colonne ; -1 si ce n'est pas une commande.
static int binding(const std::vector<GameAction>& actions, const std::string& key, int& column) {
    column = starts(key, "touche.") ? 0 : starts(key, "bouton.") ? 1 : -1;
    if (column < 0) return -1;
    for (size_t i = 0; i < actions.size(); ++i) if (key.compare(7, std::string::npos, actions[i].id) == 0) return int(i);
    return -1;
}

bool Settings::values(const std::map<std::string, std::string>& now) {
    for (auto& [key, v] : now) {
        int column = 0, n = 0;
        const int a = binding(actions_, key, column);
        if (a >= 0) {
            if (!v.empty() && (!names_[column].count(v) || (column == 1 && !actions_[size_t(a)].stick.empty()))) return false;
            continue;
        }
        const Setting* s = find(key);
        if (!s) return false;
        if (s->kind == Setting::Kind::Range ? !whole(v, s->low, s->high, n) : s->screen ? !is_screen(v) : !has(ids(*s), v)) return false;
    }
    const bool fresh = now_values_.empty();
    for (auto& [key, v] : now) now_values_[key] = v;
    if (fresh && capture_ < 0 && !dialog().open) home();         // le profil en cours n'était pas encore connu
    return true;
}

bool Settings::feed(const std::string& what, const Json& data) {
    if (data.kind != Json::Object) return false;
    if (what == "table") {
        if (!table(data)) return false;
    } else if (what == "machine") {
        Machine m;
        m.card = data["carte"].str(); m.native = data["native"].str(); m.memory_gb = int(data["memoire_go"].num()); m.pad = data["manette"].truthy();
        m.screens = strings(data["resolutions"]);
        for (auto& s : m.screens) if (!is_screen(s)) return false;
        if (!is_screen(m.native)) return false;
        for (auto& [key, list] : data["impossible"].fields) {
            int column = 0;
            if (!find(key) && binding(actions_, key, column) < 0) return false;
            for (auto& [v, why] : list.fields) { if (why.str().empty()) return false; m.impossible[key][v] = why.str(); }
        }
        machine(m);
    } else if (what == "valeurs") {
        std::map<std::string, std::string> now;
        for (auto& [key, v] : data.fields) { if (v.kind != Json::String) return false; now[key] = v.str(); }
        if (!values(now)) return false;
    } else if (what == "touche") {
        return caught(data["touche"].str());
    } else if (what == "montrer") {
        return show(data["cle"].str());
    } else return false;
    refresh();
    return true;
}

// ---------------------------------------------------------------- Valeurs

std::vector<std::string> Settings::ids(const Setting& s) const {
    if (s.kind == Setting::Kind::Toggle) return {"non", "oui"};
    if (s.screen) return machine_.screens;
    std::vector<std::string> out;
    for (auto& v : s.values) out.push_back(v.id);
    return out;
}

std::string Settings::refused(const std::string& key, const std::string& v) const {
    auto it = machine_.impossible.find(key);
    if (it == machine_.impossible.end()) return "";
    auto why = it->second.find(v);
    return why == it->second.end() ? "" : why->second;
}

std::string Settings::level(const std::string& profile, const std::string& key) const {
    if (!closed(key).empty()) return value(key);
    std::string best, any;
    for (auto& l : levels_) {
        if (!refused(key, l.id).empty()) continue;
        if (any.empty()) any = l.id;
        if (l.id <= profile) best = l.id;                         // identifiants d'un seul chiffre, dans l'ordre
    }
    return best.empty() ? any : best;
}

std::string Settings::first(const std::string& key) const {
    int column = 0;
    const int a = binding(actions_, key, column);
    if (a >= 0) return column ? actions_[size_t(a)].pad : actions_[size_t(a)].key;
    const Setting* s = find(key);
    if (!s) return "";
    return s->quality ? level(profile_.fallback, key) : s->screen ? machine_.native : s->fallback;
}

std::string Settings::origin(const std::string& key) const {
    const Setting* s = find(key);
    return s && s->quality ? level(value(profile_.key), key) : first(key);
}

bool Settings::adjusted(const std::string& profile) const {
    for (auto& s : settings_) if (s.quality && value(s.key) != level(profile, s.key)) return true;
    return false;
}

std::string Settings::blocked(const Setting& s) const {
    if (value(s.key).empty() || (s.screen && machine_.screens.empty())) return "Le jeu n’a pas encore lu ce réglage sur ta machine.";
    if (const std::string why = closed(s.key); !why.empty()) return why;
    if (!s.only.empty()) return s.only;
    if (s.needs.empty() || !s.needs_lock) return "";
    return has(s.needs_values, value(s.needs)) == s.needs_except ? s.needs_text : "";
}

std::string Settings::next(const Setting& s, int way, bool wrap, std::string& why) const {
    const std::string now = value(s.key);
    if (s.kind == Setting::Kind::Range) {
        const int v = std::atoi(now.c_str()), to = std::max(s.low, std::min(s.high, (way > 0 ? v / s.step + 1 : (v + s.step - 1) / s.step - 1) * s.step));
        return to == v ? "" : std::to_string(to);
    }
    const std::vector<std::string> all = ids(s);
    const int n = int(all.size()), at = int(std::find(all.begin(), all.end(), now) - all.begin());
    for (int k = 1; k <= n; ++k) {
        int i = (at == n ? (way > 0 ? -1 : n) : at) + way * k;
        if (wrap) i = (i % n + n) % n;
        if (i < 0 || i >= n || all[size_t(i)] == now) break;
        const std::string no = refused(s.key, all[size_t(i)]);
        if (no.empty()) { why.clear(); return all[size_t(i)]; }
        if (why.empty()) why = no;
    }
    return "";
}

std::string Settings::label(const std::string& key, const std::string& v) const {
    int column = 0;
    if (binding(actions_, key, column) >= 0) {
        auto it = names_[column].find(v);
        return it == names_[column].end() ? (column ? "Aucun" : "Aucune") : it->second;
    }
    const Setting* s = find(key);
    if (!s || v.empty()) return "—";
    if (s->kind == Setting::Kind::Toggle) return v == "oui" ? "Oui" : "Non";
    if (s->kind == Setting::Kind::Range) return number(std::atoi(v.c_str())) + "\u00A0" + s->unit;
    if (s->screen) return v.substr(0, v.find('x')) + "\u00A0×\u00A0" + v.substr(v.find('x') + 1);
    for (auto& c : s->values) if (c.id == v) return c.name;
    return "—";
}

std::string Settings::named(const std::string& key) const {
    int column = 0;
    const int a = binding(actions_, key, column);
    const Setting* s = a < 0 ? find(key) : nullptr;
    return a >= 0 ? actions_[size_t(a)].name : s ? s->name : "";
}

std::string Settings::clash(const std::string& key, const std::string& v) const {
    int column = 0;
    const int mine = binding(actions_, key, column);
    if (mine < 0 || v.empty() || !closed(key).empty()) return "";
    for (size_t i = 0; i < actions_.size(); ++i) {
        const std::string other = key.substr(0, 7) + actions_[i].id;
        if (int(i) != mine && value(other) == v && closed(other).empty()) return other;   // une action fermée ne gêne personne
    }
    return "";
}

Settings::Changes Settings::pending() const {
    Changes out;
    auto add = [&](const std::string& key) {
        const std::string to = first(key);
        int column = 0;
        if (now_values_.count(key) && value(key) != to && (!to.empty() || binding(actions_, key, column) >= 0)) out.push_back({key, to});
    };
    if (in("image")) add(profile_.key);
    for (const char* zone : kLists)
        for (int i : list(zone)) {
            if (!acts(zone)) { add(settings_[size_t(i)].key); continue; }
            add("touche." + actions_[size_t(i)].id);
            if (actions_[size_t(i)].stick.empty()) add("bouton." + actions_[size_t(i)].id);
        }
    return out;
}

// ---------------------------------------------------------------- Lignes

const std::vector<int>& Settings::list(const std::string& zone) const {
    static const std::vector<int> none;
    auto it = lists_.find(zone);
    return it == lists_.end() ? none : it->second;
}
const Setting* Settings::setting(const std::string& zone, int index) const {
    const std::vector<int>& l = list(zone);
    return rows(zone) && index >= 0 && index < int(l.size()) ? &settings_[size_t(l[size_t(index)])] : nullptr;
}
const GameAction* Settings::action(const std::string& zone, int index) const {
    const std::vector<int>& l = list(zone);
    return acts(zone) && index >= 0 && index / 2 < int(l.size()) ? &actions_[size_t(l[size_t(index / 2)])] : nullptr;
}
std::string Settings::picked() const {
    if (const Setting* s = setting(zone_, at_)) return s->key;
    if (const GameAction* a = action(zone_, at_)) return (at_ % 2 ? "bouton." : "touche.") + a->id;
    return "";
}

void Settings::tab(int index) {
    if (tabs_.empty()) return;
    tab_ = (index + int(tabs_.size())) % int(tabs_.size());
    const Tab& t = tabs_[size_t(tab_)];
    const int pair = in("image") ? 0 : in("commandes") ? 4 : 2;
    lists_.clear();
    for (auto& g : groups_) {
        if (g.tab != t.id) continue;
        std::vector<int>& l = lists_[kLists[pair + (g.column ? 1 : 0)]];
        const size_t n = pair == 4 ? actions_.size() : settings_.size();
        for (size_t i = 0; i < n; ++i) if ((pair == 4 ? actions_[i].group : settings_[i].group) == g.id) l.push_back(int(i));
    }
    const int most[] = {kDetail, kScreen, kCards, kCards, kActs, kMoreActs};
    for (int i = 0; i < 6; ++i) if (int(list(kLists[i]).size()) > most[i]) lists_[kLists[i]].resize(size_t(most[i]));
    Zone& back = focus_.zone("Defaut");
    back.up = back.left = kLists[pair + 1];
    for (const char* zone : kLists) focus_.zone(zone).at = 0;    // une nouvelle page se lit depuis le haut
    home();
}

void Settings::home() {
    zone_ = in("image") ? "Profil" : in("commandes") ? "ActeG" : "OptionG";
    at_ = 0;
    if (in("image")) for (size_t i = 0; i < levels_.size(); ++i) if (levels_[i].id == value(profile_.key)) at_ = int(i);
    settle();
    focus_.go(zone_, at_);
}

bool Settings::show(const std::string& key) {
    int column = 0;
    const int a = binding(actions_, key, column);
    const Setting* s = a < 0 ? find(key) : nullptr;
    if (dialog().open || capture_ >= 0 || (a < 0 && !s)) return false;
    const std::string& group = a >= 0 ? actions_[size_t(a)].group : s->group;
    for (size_t i = 0; i < tabs_.size(); ++i) {
        const bool here = s == &profile_ ? tabs_[i].form == "image" : std::any_of(groups_.begin(), groups_.end(), [&](const Group& g) { return g.id == group && g.tab == tabs_[i].id; });
        if (!here) continue;
        tab(int(i));
        for (const char* zone : kLists)
            for (int row = 0; row < int(list(zone).size()); ++row) {
                const int index = acts(zone) ? row * 2 + column : row;
                zone_ = zone; at_ = index;
                if (picked() == key) { focus_.go(zone_, at_); refresh(); return true; }
            }
        home();
        refresh();
        return s == &profile_;
    }
    return false;
}

// ---------------------------------------------------------------- Demandes

void Settings::refuse(const std::string& why) { notice_ = why; cue("Refuser"); }

void Settings::change(const std::string& key, const std::string& v) {
    if (value(key) == v) return;
    for (const std::string& why : {closed(key), refused(key, v)}) if (!why.empty()) { refuse(why); return; }
    const Setting* s = find(key);
    if (s && s->risky) { attempt({{key, v}}); return; }
    ask("regler", {key, v});
    cue(s && s->kind == Setting::Kind::Range ? "Survol" : "Valider");
}

void Settings::step(const Setting& s, int way, bool wrap) {
    const std::string why = blocked(s);
    if (!why.empty()) { refuse(why); return; }
    std::string no;
    const std::string to = next(s, way, wrap, no);
    if (!to.empty()) change(s.key, to);
    else if (!no.empty()) refuse(no);
}

// Un affichage que l'écran ne supporte pas laisserait la personne devant du noir : sans réponse, tout revient.
void Settings::attempt(const Changes& changes) {
    std::string text;
    trial_.clear();
    for (auto& [key, to] : changes) {
        trial_.push_back({key, value(key), to});
        ask("essayer", {key, to});
        text += (text.empty() ? "" : "\n") + named(key) + " : " + label(key, to);
    }
    since_ = now_;
    Dialog d;
    d.tag = "essai"; d.title = "Garder cet affichage ?"; d.text = text; d.yes = "Garder"; d.no = "Revenir"; d.danger = true;
    confirm(d);
}

void Settings::revert() {
    for (auto& s : trial_) if (!s.was.empty()) ask("regler", {s.key, s.was});
    trial_.clear();
}

void Settings::apply(const Changes& changes) {
    Changes risky;
    for (auto& c : changes) {
        const Setting* s = find(c.first);
        if (s && s->risky) risky.push_back(c); else ask("regler", {c.first, c.second});
    }
    if (!risky.empty()) attempt(risky);
}

void Settings::profile(int index) {
    if (index < 0 || index >= int(levels_.size()) || value(profile_.key).empty()) return;
    const std::string to = levels_[size_t(index)].id;
    bool any = value(profile_.key) != to;
    std::vector<std::string> lost;
    for (auto& s : settings_) {
        if (!s.quality) continue;
        any = any || value(s.key) != level(to, s.key);
        if (value(s.key) != origin(s.key) && value(s.key) != level(to, s.key)) lost.push_back(s.name);
    }
    if (!any) { cue("Survol"); return; }
    if (lost.empty()) { confirmed("profil " + to, 0); cue("Valider"); return; }
    Dialog d;
    d.tag = "profil " + to; d.title = "Passer en " + levels_[size_t(index)].name + " ?"; d.yes = "Changer";
    d.text = "Tes choix de détail seront remplacés : " + joined(lost, 6) + ".";
    confirm(d);
}

void Settings::bind(const std::string& key, const std::string& v) {
    if (value(key) == v) return;
    const std::string other = clash(key, v);
    if (other.empty()) { change(key, v); return; }
    const bool pad = starts(key, "bouton."), swap = !value(key).empty();
    Dialog d;
    d.tag = "echange " + key + " " + v;
    d.title = pad ? "Bouton déjà pris" : "Touche déjà prise";
    d.text = "«\u00A0" + label(key, v) + "\u00A0» sert à «\u00A0" + named(other) + "\u00A0». ";
    d.text += swap ? (pad ? "Les deux actions peuvent échanger leurs boutons." : "Les deux actions peuvent échanger leurs touches.")
                   : pad ? "Cette action n’aura plus de bouton." : "Cette action n’aura plus de touche.";
    d.yes = swap ? "Échanger" : "Reprendre";
    d.danger = !swap;
    confirm(d);
}

void Settings::reset() {
    const std::string key = picked();
    if (key.empty()) return;
    const std::string to = origin(key);
    int column = 0;
    if (binding(actions_, key, column) >= 0) { bind(key, to); return; }
    const Setting* s = find(key);
    if (value(key) == to || to.empty()) return;
    const std::string why = blocked(*s);
    if (why.empty()) change(key, to); else refuse(why);
}

void Settings::confirmed(const std::string& tag, long long) {
    if (tag == "essai") {
        for (auto& s : trial_) ask("regler", {s.key, s.now});
        trial_.clear();
    } else if (tag == "retablir") {
        apply(pending());
    } else if (starts(tag, "profil ")) {
        const std::string to = tag.substr(7);
        Changes c;
        if (value(profile_.key) != to) c.push_back({profile_.key, to});
        for (auto& s : settings_) if (s.quality && value(s.key) != level(to, s.key)) c.push_back({s.key, level(to, s.key)});
        apply(c);
    } else if (starts(tag, "echange ")) {
        const size_t cut = tag.find(' ', 8);
        const std::string key = tag.substr(8, cut - 8), v = tag.substr(cut + 1), other = clash(key, v), was = value(key);
        ask("regler", {key, v});
        if (!other.empty()) ask("regler", {other, was});
    }
}

void Settings::declined(const std::string& tag) { if (tag == "essai") revert(); }

void Settings::answered(const Demand& sent, bool ok, const std::string& reason) {
    if (sent.verb == "essayer" && !ok && trying()) { dismiss(); revert(); }
    Board::answered(sent, ok, reason);
}

// Quitter l'écran pendant un essai ou une écoute les annule : personne ne reste devant un affichage illisible.
void Settings::rest() {
    if (trying()) revert();
    if (capture_ >= 0) silence();
    Board::rest();
}

std::string Settings::dialog_note(const std::string& tag, long long) {
    if (tag != "essai") return "";
    const long long left = since_ > 0 ? std::max(1LL, patience_ - (now_ - since_)) : patience_;
    return "Retour à l’ancien réglage dans " + number(left) + "\u00A0s";
}

void Settings::tick() {                                          // l'heure ne compte que pendant un essai
    if (!trying()) return;
    if (since_ <= 0) since_ = now_;
    if (now_ >= since_ && now_ - since_ < patience_) { view_.text("Dialogue_Note", dialog_note("essai", 0)); return; }
    dismiss();
    revert();
    notice_ = "Sans réponse, l’ancien réglage est revenu.";
    cue("Annuler");
    refresh();
}

// ---------------------------------------------------------------- Touches

void Settings::listen(int slot) {
    const GameAction* a = action(zone_, slot);
    if (!a) return;
    const int column = slot % 2;
    const std::string key = (column ? "bouton." : "touche.") + a->id;
    if (const std::string why = closed(key); !why.empty()) { refuse(why); return; }
    if (column && !a->stick.empty()) { refuse(a->stick + " : cette commande ne se change pas."); return; }
    if (column && !machine_.pad) { refuse("Branche une manette pour choisir un bouton."); return; }
    if (!now_values_.count(key)) { refuse("Le jeu n’a pas encore lu tes commandes."); return; }
    capture_ = list(zone_)[size_t(slot / 2)] * 2 + column;
    deaf_.clear();
    ask("capturer", {column ? "manette" : "clavier"});
    cue("Question");
}

void Settings::silence() {
    capture_ = -1;
    deaf_.clear();
    ask("capturer", {""});
}

bool Settings::caught(const std::string& name) {
    if (capture_ < 0) return false;
    const int column = capture_ % 2;
    const bool from_pad = starts(name, "Gamepad_");
    const std::string key = (column ? "bouton." : "touche.") + actions_[size_t(capture_ / 2)].id;
    if (has(cancel_, name)) { silence(); cue("Annuler"); }
    else if (names_[column].count(name)) { silence(); bind(key, name); }
    else {
        deaf_ = from_pad != (column == 1) ? (column ? "Il faut un bouton de la manette." : "Il faut une touche du clavier ou un bouton de la souris.")
              : chords_.count(name) ? chords_.at(name) + " se tient en même temps qu’un autre bouton." : "Cette touche ne peut pas servir ici.";
        cue("Refuser");
    }
    refresh();
    return true;
}

// ---------------------------------------------------------------- Gestes

void Settings::moved(const std::string& zone, int index) {
    if (capture_ >= 0 || (zone != "Profil" && !rows(zone) && !acts(zone))) return;
    zone_ = zone;
    at_ = index;
}

bool Settings::press(const std::string& zone, int index) {
    if (capture_ >= 0) return true;                              // l'écran attend une touche
    if (zone == "Onglet") { tab(index); cue("Page"); return true; }
    if (zone == "Profil") { profile(index); return true; }
    if (zone == "Defaut") { reset(); return true; }
    if (zone == "Retablir") {
        const Changes c = pending();
        if (c.empty()) return true;
        std::vector<std::string> names;
        for (auto& p : c) if (!has(names, named(p.first))) names.push_back(named(p.first));
        Dialog d;
        d.tag = "retablir"; d.title = "Rétablir l’onglet " + tabs_[size_t(tab_)].name + " ?"; d.yes = "Rétablir"; d.danger = true;
        d.text = (names.size() == 1 ? "Un réglage retrouve sa valeur de départ : " : number(static_cast<long long>(names.size())) + "\u00A0réglages retrouvent leur valeur de départ : ") + joined(names, 5) + ".";
        confirm(d);
        return true;
    }
    if (acts(zone)) { listen(index); return true; }
    const Setting* s = setting(zone, index);
    if (!s || !again()) return false;                            // un premier clic choisit la ligne
    if (s->kind == Setting::Kind::Range) return false;
    step(*s, 1, true);
    return true;
}

bool Settings::second(const std::string& zone, int) {
    if (capture_ >= 0 || (!rows(zone) && !acts(zone))) return capture_ >= 0;
    reset();
    return true;
}

bool Settings::key(Act action) {
    if (capture_ >= 0) {                                         // les touches passent par caught(), sauf B quand on attend le clavier
        if (action == Act::Back && capture_ % 2 == 0) { silence(); cue("Annuler"); }
        return true;
    }
    const std::string zone = focus_.current();
    if (action == Act::NextTab || action == Act::PrevTab) { tab(tab_ + (action == Act::NextTab ? 1 : -1)); cue("Page"); return true; }
    if (action == Act::Left || action == Act::Right) {
        const Setting* s = setting(zone, focus_.zone(zone).at);
        if (!s) return false;
        step(*s, action == Act::Right ? 1 : -1, false);
        return true;
    }
    if ((action == Act::PageUp || action == Act::PageDown) && !in("commandes")) {      // d'un groupe à l'autre
        const std::vector<std::string> chain = in("image") ? std::vector<std::string>{"Profil", "Detail", "Ecran"} : std::vector<std::string>{"OptionG", "OptionD"};
        const int n = int(chain.size()), at = int(std::find(chain.begin(), chain.end(), zone_) - chain.begin());
        if (!focus_.go(chain[size_t((at + (action == Act::PageDown ? 1 : n - 1)) % n)])) return false;
        moved(focus_.current(), focus_.zone(focus_.current()).at);
        cue("Survol");
        return true;
    }
    if (action == Act::Alt3 && acts(zone)) {
        const std::string k = picked();
        if (!value(k).empty()) change(k, "");
        return true;
    }
    return false;
}

bool Settings::click(const std::string& widget) {
    if (capture_ >= 0) {
        const std::string k = (capture_ % 2 ? "bouton." : "touche.") + actions_[size_t(capture_ / 2)].id;
        if (widget == "Capture_Annuler") { silence(); cue("Annuler"); }
        else if (widget == "Capture_Vider" && !value(k).empty()) { silence(); change(k, ""); }
        return true;
    }
    std::string zone;
    int slot = 0;
    if (!Focus::parse(widget, zone, slot)) return false;
    for (const char* tail : {"Moins", "Plus", "Bascule"}) {
        const std::string t = tail;
        if (zone.size() <= t.size() || zone.compare(zone.size() - t.size(), t.size(), t) != 0) continue;
        const std::string base = zone.substr(0, zone.size() - t.size());
        const Setting* s = setting(base, slot);
        if (!s || !focus_.go(base, slot)) return false;
        moved(base, slot);
        step(*s, t == "Moins" ? -1 : 1, t == "Bascule");
        return true;
    }
    return false;
}

bool Settings::slide(const std::string& widget, double part) {
    std::string zone;
    int slot = 0;
    if (dialog().open || capture_ >= 0 || !Focus::parse(widget, zone, slot) || zone.size() < 6 || zone.compare(zone.size() - 5, 5, "Barre") != 0) return false;
    zone.resize(zone.size() - 5);
    const Setting* s = setting(zone, slot);
    if (!s || s->kind != Setting::Kind::Range || !(part >= 0 && part <= 1)) return false;
    const std::string why = blocked(*s);
    if (!why.empty() && notice_ == why && focus_.on(zone, slot)) return true;    // la souris glisse encore : le refus est déjà dit
    notice_.clear();
    focus_.go(zone, slot);
    moved(zone, slot);
    const int to = s->low + int(std::lround(part * (s->high - s->low) / s->step)) * s->step;
    if (!why.empty()) refuse(why); else change(s->key, std::to_string(std::min(s->high, to)));
    refresh();
    return true;
}

// ---------------------------------------------------------------- Dessin

void Settings::settle() {
    if (closing() && capture_ >= 0) silence();                   // on ferme l'écran sans avoir donné de touche
    focus_.resize("Onglet", int(tabs_.size()));
    const std::string key = picked();
    const bool resets = now_values_.count(key) > 0 && value(key) != origin(key);
    const bool restores = !pending().empty();
    // Un bouton qui n'a plus rien à faire rend la main à la ligne, pas à un autre coin de l'écran.
    if ((focus_.on("Defaut") && !resets) || (focus_.on("Retablir") && !restores)) focus_.go(zone_, at_);
    focus_.resize("Profil", in("image") ? int(levels_.size()) : 0);
    for (const char* zone : kLists) focus_.resize(zone, int(list(zone).size()) * (acts(zone) ? 2 : 1));
    focus_.resize("Defaut", resets ? 1 : 0);
    focus_.resize("Retablir", restores ? 1 : 0);
}

void Settings::draw_profiles() {
    const std::string now = value(profile_.key);
    for (int i = 0; i < kProfiles; ++i) {
        const std::string w = Focus::name("Profil", i);
        const bool here = i < int(levels_.size());
        view_.shown(w, here);
        if (!here) continue;
        const SettingValue& l = levels_[size_t(i)];
        const bool chosen = l.id == now;
        view_.text(w + "_Nom", l.name);
        view_.text(w + "_Texte", l.text);
        view_.shown(w + "_Coche", chosen);
        view_.text(w + "_Etat", !chosen ? "" : adjusted(now) ? "Choisi, détail modifié" : "Choisi");
        view_.style(w + "_Lueur", chosen ? (lit("Profil", i) ? "ChoisiVif" : "Choisi") : lit("Profil", i) ? "Vif" : "Normal");
    }
}

void Settings::draw_control(const std::string& zone, int slot, const Setting& s, int run) {
    const std::string w = Focus::name(zone, slot), bar = Focus::name(zone + "Barre", slot), flip = Focus::name(zone + "Bascule", slot);
    const std::string now = value(s.key), text = label(s.key, now), look = blocked(s).empty() ? "Normal" : "Eteint";
    view_.shown(w + "_Choix", s.kind == Setting::Kind::Choice);
    view_.shown(w + "_Reglette", s.kind == Setting::Kind::Range);
    view_.shown(w + "_Bascule", s.kind == Setting::Kind::Toggle);
    if (s.kind == Setting::Kind::Toggle) {
        view_.style(flip + "_Etat", now == "oui" ? "Oui" : "Non");
        view_.text(w + "_Mot", text);
        view_.style(w + "_Mot", look);
    } else if (s.kind == Setting::Kind::Range) {
        const double part = now.empty() ? 0 : double(std::atoi(now.c_str()) - s.low) / (s.high - s.low);
        view_.value(bar + "_Barre", part);
        view_.place(bar + "_Bouton", std::floor(part * run + 0.5), 1);
        view_.text(w + "_Mesure", text);
        view_.style(w + "_Mesure", look);
    } else {
        const std::vector<std::string> all = ids(s);
        const double at = double(std::find(all.begin(), all.end(), now) - all.begin());
        view_.text(w + "_Valeur", text);
        view_.style(w + "_Valeur", look);
        view_.shown(w + "_Niveau", s.quality);
        if (s.quality) view_.value(w + "_Niveau", (at + 1) / double(all.size()));
        for (int way : {-1, 1}) {
            const std::string arrow = Focus::name(zone + (way < 0 ? "Moins" : "Plus"), slot);
            std::string why;
            const bool can = look == "Normal" && !next(s, way, false, why).empty();
            view_.value(arrow + "_Fleche", way < 0 ? 0.25 : 0.75);
            view_.style(arrow + "_Fleche", !can ? "Eteint" : hovered(arrow) ? "Vif" : "Normal");
        }
    }
}

void Settings::draw_rows(const std::string& zone, int count, int run, bool card) {
    for (int i = 0; i < count; ++i) {
        const std::string w = Focus::name(zone, i);
        const Setting* s = setting(zone, i);
        view_.shown(w, s != nullptr);
        if (!s) continue;
        const bool here = zone_ == zone && at_ == i && device_ != Device::Touch;
        view_.style(w + "_Lueur", here ? (focus_.on(zone) ? "Choisi" : "ChoisiLoin") : lit(zone, i) ? "Survol" : "Normal");
        view_.text(w + "_Nom", s->name);
        view_.style(w + "_Nom", blocked(*s).empty() ? "Normal" : "Eteint");
        view_.shown(w + "_Marque", !value(s->key).empty() && value(s->key) != origin(s->key));
        if (card) view_.text(w + "_Aide", s->help);
        draw_control(zone, i, *s, run);
    }
}

void Settings::draw_acts(const std::string& zone) {
    const std::vector<int>& l = list(zone);
    for (int i = 0; i < int(l.size()); ++i) {
        const GameAction& a = actions_[size_t(l[size_t(i)])];
        const std::string name = Focus::name("Nom" + zone, i);
        view_.text(name, a.name);
        view_.style(name, zone_ == zone && at_ / 2 == i && device_ != Device::Touch ? "Choisi" : "Normal");
        for (int column = 0; column < 2; ++column) {
            const std::string w = Focus::name(zone, i * 2 + column), key = (column ? "bouton." : "touche.") + a.id;
            const bool fixed = column && !a.stick.empty(), empty = value(key).empty(), twice = !fixed && !clash(key, value(key)).empty();
            const bool shut = !closed(key).empty();
            const std::string look = fixed || shut ? "Fixe" : twice ? "Conflit" : empty ? "Vide" : "Normal";
            view_.text(w + "_Texte", fixed ? a.stick : (twice ? "! " : "") + label(key, value(key)));
            view_.style(w + "_Texte", look);
            view_.style(w + "_Fond", fixed || shut || empty ? "Vide" : "Normal");
            view_.shown(w + "_Lueur", lit(zone, i * 2 + column));
        }
    }
}

void Settings::draw_panel() {
    Detail d;
    d.image = tabs_.empty() ? "UI/ICO_Engrenage" : tabs_[size_t(tab_)].icon;
    const std::string key = picked();
    int card = -1;
    if (in("image")) {
        for (int i = 0; i < kProfiles; ++i) if (hovered(Focus::name("Profil", i))) card = i;
        if (card < 0 && zone_ == "Profil") card = at_;
    }
    int column = 0;
    const int a = binding(actions_, key, column);
    const Setting* s = find(key);
    if (card >= 0 && card < int(levels_.size())) {
        const SettingValue& l = levels_[size_t(card)];
        d.title = l.name;
        d.kind = l.id == value(profile_.key) ? "Ton profil" : "Ce que ce profil changerait";
        for (auto& f : settings_) {
            if (!f.quality) continue;
            const std::string now = value(f.key), to = level(l.id, f.key);
            d.facts.push_back({f.name, now == to || now.empty() ? label(f.key, to) : label(f.key, now) + " → " + label(f.key, to), 0});
            const std::string why = to == l.id ? "" : refused(f.key, l.id);
            if (!why.empty() && d.warning.empty()) d.warning = f.name + " : " + why;
        }
        d.text = l.text;
    } else if (a >= 0) {
        const GameAction& act = actions_[size_t(a)];
        const std::string other = column && !act.stick.empty() ? "" : clash(key, value(key));
        d.title = act.name;
        for (auto& g : groups_) if (g.id == act.group) d.kind = g.name;
        d.image = column ? "UI/ICO_Manette" : "UI/ICO_Clavier";
        const std::string pad = "bouton." + act.id, board = "touche." + act.id;
        d.facts.push_back({"Clavier et souris", label(board, value(board)), 0});
        d.facts.push_back({"Manette", act.stick.empty() ? label(pad, value(pad)) : act.stick, 0});
        if (value(key) != first(key)) d.facts.push_back({"Au départ", label(key, first(key)), 0});
        d.text = act.help;
        if (!closed(key).empty()) d.warning = closed(key);
        else if (!other.empty()) d.warning = "Aussi donné à « " + named(other) + " » : les deux partiraient ensemble.";
        else if (value(key).empty() && act.stick.empty()) d.warning = column ? "Aucun bouton : cette action ne répond pas à la manette." : "Aucune touche : cette action ne répond pas au clavier.";
        else if (column && !act.stick.empty()) d.warning = "Le stick ne se change pas.";
    } else if (s) {
        const std::string now = value(key), was = origin(key);
        d.title = s->name;
        for (auto& g : groups_) if (g.id == s->group) d.kind = g.name;
        d.facts.push_back({"Maintenant", label(key, now), 0});
        if (now != was && !was.empty()) d.facts.push_back({s->quality ? "Dans ton profil" : "Au départ", label(key, was), 0});
        d.text = s->help;
        for (auto& v : s->values) if (v.id == now && !v.text.empty()) d.text += "\n" + v.text;
        const std::vector<std::string> all = ids(*s);
        if (s->kind == Setting::Kind::Choice && !s->quality && all.size() > 1) {
            std::vector<std::string> names;
            for (auto& v : all) names.push_back(label(key, v));
            d.text += "\nAu choix : " + joined(names, names.size()) + ".";
        }
        d.warning = blocked(*s);
        if (d.warning.empty() && !s->needs.empty() && has(s->needs_values, value(s->needs)) == s->needs_except) d.warning = s->needs_text;
        auto no = machine_.impossible.find(key);
        if (d.warning.empty() && no != machine_.impossible.end() && !no->second.empty()) {
            std::vector<std::string> names;
            for (auto& [v, why] : no->second) names.push_back(label(key, v));
            d.warning = joined(names, 4) + " : " + no->second.begin()->second;
        }
    }
    const bool any = !d.title.empty();
    draw_detail(view_, "Fiche", catalog_, any ? &d : nullptr);

    const bool talks = (key == kSubtitles || key == kLargeSubtitles) && value(kSubtitles) == "oui" && card < 0, large = value(kLargeSubtitles) == "oui";
    view_.shown("Apercu", talks);
    if (talks) {
        view_.style("Apercu_Fond", large ? "Grand" : "Normal");
        view_.shown("Apercu_Normal", !large);
        view_.shown("Apercu_Grand", large);
        for (const char* w : {"Apercu_Normal", "Apercu_Grand"}) view_.text(std::string(w) + "_Texte", speaker_ + " : " + sample_);
    }

    const bool resets = focus_.zone("Defaut").count > 0;
    view_.shown("Defaut_00", resets);
    if (resets) {
        const std::string to = origin(key);
        draw_button(view_, "Defaut_00", to.empty() ? (column ? "Laisser sans bouton" : "Laisser sans touche") : "Revenir à «\u00A0" + label(key, to) + "\u00A0»", true, lit("Defaut", 0));
    }
    const bool restores = focus_.zone("Retablir").count > 0;
    draw_button(view_, "Retablir_00", restores ? "Rétablir l’onglet" : "Tout est d’origine", restores, lit("Retablir", 0));
}

void Settings::draw_capture() {
    view_.shown("Capture", capture_ >= 0);
    if (capture_ < 0) return;
    const bool pad = capture_ % 2 == 1;
    const GameAction& a = actions_[size_t(capture_ / 2)];
    const std::string key = (pad ? "bouton." : "touche.") + a.id;
    view_.text("Capture_Titre", a.name);
    view_.image("Capture_Icone", pad ? "UI/ICO_Manette" : "UI/ICO_Clavier");
    view_.text("Capture_Texte", pad ? "Appuie sur le nouveau bouton, seul ou avec LT ou RT." : "Appuie sur la nouvelle touche, ou sur un bouton de la souris.");
    view_.text("Capture_Touche", label(key, value(key)));
    view_.text("Capture_Avis", !deaf_.empty() ? deaf_ : pad ? "Échap ou Menu pour annuler" : "Échap pour annuler");
    view_.style("Capture_Avis", deaf_.empty() ? "Normal" : "Refus");
    draw_button(view_, "Capture_Annuler", "Annuler", true, hovered("Capture_Annuler"));
    draw_button(view_, "Capture_Vider", pad ? "Aucun bouton" : "Aucune touche", !value(key).empty(), hovered("Capture_Vider"));
}

void Settings::draw() {
    for (int i = 0; i < kTabs; ++i) {
        const std::string w = Focus::name("Onglet", i);
        const bool here = i < int(tabs_.size());
        view_.shown(w, here);
        if (here) draw_tab(view_, w, tabs_[size_t(i)].name, tabs_[size_t(i)].icon, i == tab_, hovered(w));
    }
    view_.shown("PageImage", in("image"));
    view_.shown("PageListe", in("liste"));
    view_.shown("PageCommandes", in("commandes"));
    view_.shown("Vide", tabs_.empty());
    if (in("image")) {
        draw_profiles();
        draw_rows("Detail", kDetail, 0, false);
        draw_rows("Ecran", kScreen, kRowRun, false);
        view_.shown("Machine", !machine_.card.empty());
        if (!machine_.card.empty()) view_.text("Machine", machine_.card + (machine_.memory_gb > 0 ? ", " + number(machine_.memory_gb) + "\u00A0Go" : ""));
    } else if (in("commandes")) {
        draw_acts("ActeG");
        draw_acts("ActeD");
    } else if (in("liste")) {
        for (auto& g : groups_) if (g.tab == tabs_[size_t(tab_)].id) view_.text(g.column ? "TitreD" : "TitreG", g.name);
        draw_rows("OptionG", kCards, kCardRun, true);
        draw_rows("OptionD", kCards, kCardRun, true);
    }
    draw_panel();
    draw_capture();

    std::vector<std::pair<Act, std::string>> help;
    const std::string zone = focus_.current();
    const Setting* s = setting(zone, focus_.zone(zone).at);
    if (capture_ >= 0) { if (capture_ % 2 == 0) help.push_back({Act::Back, "Annuler"}); }     // B peut être le nouveau bouton
    else {
        if (s && s->kind == Setting::Kind::Toggle) help.push_back({Act::Accept, value(s->key) == "oui" ? "Couper" : "Activer"});
        else if (s) { help.push_back({Act::Left, s->kind == Setting::Kind::Range ? "Moins" : "Précédent"}); help.push_back({Act::Right, s->kind == Setting::Kind::Range ? "Plus" : "Suivant"}); }
        else if (zone == "Profil") help.push_back({Act::Accept, "Choisir"});
        else if (acts(zone)) { help.push_back({Act::Accept, "Changer"}); if (!value(picked()).empty()) help.push_back({Act::Alt3, "Retirer"}); }
        else if (zone == "Defaut") help.push_back({Act::Accept, "Revenir"});
        else if (zone == "Retablir") help.push_back({Act::Accept, "Rétablir"});
        if (focus_.zone("Defaut").count && zone != "Defaut") help.push_back({Act::Alt1, "Comme au départ"});
        if (!in("commandes")) help.push_back({Act::PageDown, "Autre groupe"});
        help.push_back({Act::NextTab, "Onglet suivant"});
        help.push_back({Act::Back, "Fermer"});
    }
    draw_hints(help);
}

}  // namespace aelyra::ui
