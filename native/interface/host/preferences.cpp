#include "preferences.h"

#include <algorithm>

namespace aelyra::ui {

namespace {

constexpr const char kUnknown[] = "Ce réglage n’existe pas sur cette machine.";

bool named(const Json& list, const char* id, const std::string& value) {
    return std::any_of(list.items.begin(), list.items.end(), [&](const Json& r) { return r[id].str() == value; });
}
bool among(const Json& names, const std::string& value) { return names.find(value) != nullptr; }

// « touche.sauter » : la colonne et l'action.
bool split(const std::string& key, std::string& kind, std::string& action) {
    const size_t dot = key.find('.');
    if (dot == std::string::npos) return false;
    kind = key.substr(0, dot);
    action = key.substr(dot + 1);
    return true;
}

// Un nombre écrit d'une seule façon : « 007 » et « +5 » ne sont pas dans la table.
bool on_scale(const Json& r, const std::string& value) {
    if (value.empty() || value.size() > 4 || (value.size() > 1 && value[0] == '0')) return false;
    int n = 0;
    for (char c : value) { if (c < '0' || c > '9') return false; n = n * 10 + (c - '0'); }
    const int low = int(r["min"].num()), step = std::max(1, int(r["pas"].num(1)));
    return n >= low && n <= int(r["max"].num()) && (n - low) % step == 0;
}

}  // namespace

bool Preferences::load(const Json& table) {
    if (table["schema_version"].num() != 1 || table["reglages"].items.empty() || table["actions"].items.empty() || table["touches"]["clavier"].fields.empty() || table["profil"]["cle"].str().empty()) return false;
    table_ = table;
    settle();
    return true;
}

const Json* Preferences::row(const char* list, const char* id, const std::string& key) const {
    for (auto& r : table_[list].items) if (r[id].str() == key) return &r;
    return nullptr;
}

std::string Preferences::refused(const std::string& key, const std::string& value) const {
    const auto rows = machine_.impossible.find(key);
    if (rows == machine_.impossible.end()) return "";
    const auto why = rows->second.find(value);
    return why == rows->second.end() ? "" : why->second;
}

bool Preferences::allowed(const std::string& key, const std::string& value) const { return possible(key, value) && !closed(key) && refused(key, value).empty(); }

void Preferences::settle() {
    kept_ = defaults();
    for (auto& [key, value] : saved_) if (allowed(key, value)) kept_[key] = value;
    live_ = kept_;
}

void Preferences::machine(const Machine& machine) {
    const Values before = live_, was = kept_;
    machine_ = machine;
    settle();
    for (auto& [key, value] : before) if (was.at(key) != value && allowed(key, value)) live_[key] = value;   // un essai continue
}

Preferences::Values Preferences::defaults() const {
    Values out;
    out[table_["profil"]["cle"].str()] = table_["profil"]["defaut"].str();
    for (auto& r : table_["reglages"].items) {
        const std::string key = r["cle"].str();
        std::string value = r["defaut"].str();
        if (value == "machine") value = machine_.native;
        else if (r["valeurs"].str() == "niveaux")                 // un niveau impossible descend au plus haut possible
            for (std::string level = value; ; --level[0]) {
                if (refused(key, level).empty()) { value = level; break; }
                if (level == "0") break;
            }
        out[key] = value;
    }
    for (auto& a : table_["actions"].items) {
        out["touche." + a["id"].str()] = a["touche"].str();
        out["bouton." + a["id"].str()] = a["bouton"].str();
    }
    return out;
}

bool Preferences::possible(const std::string& key, const std::string& value) const {
    std::string kind, id;
    if (split(key, kind, id)) {
        const Json *a = row("actions", "id", id), &k = table_["touches"];
        if (!a || (kind != "touche" && kind != "bouton") || (kind == "bouton" && a->find("bouton_fixe"))) return false;
        if (value.empty()) return true;
        if (kind == "touche") return among(k["clavier"], value) || among(k["souris"], value);
        const size_t plus = value.find('+');
        return plus == std::string::npos ? among(k["manette"], value) : among(k["combinaison"], value.substr(0, plus)) && among(k["manette"], value.substr(plus + 1));
    }
    if (key == table_["profil"]["cle"].str()) return named(table_["niveaux"], "id", value);
    const Json* r = row("reglages", "cle", key);
    if (!r) return false;
    const std::string genre = (*r)["genre"].str(), values = (*r)["valeurs"].str();
    if (genre == "bascule") return value == "oui" || value == "non";
    if (genre == "reglette") return on_scale(*r, value);
    if (values == "machine") return std::find(machine_.screens.begin(), machine_.screens.end(), value) != machine_.screens.end();
    return values == "niveaux" ? named(table_["niveaux"], "id", value) : named((*r)["valeurs"], "id", value);
}

std::string Preferences::request(const std::string& verb, const std::string& key, const std::string& value) {
    if (!possible(key, value)) return kUnknown;
    for (const std::string& why : {refused(key, ""), refused(key, value)}) if (!why.empty()) return why;
    live_[key] = value;
    if (verb == "regler") kept_[key] = saved_[key] = value;
    return "";
}

bool Preferences::abandon() {
    if (live_ == kept_) return false;
    live_ = kept_;
    return true;
}

const std::string& Preferences::value(const std::string& key) const {
    static const std::string none;
    const auto it = live_.find(key);
    return it == live_.end() ? none : it->second;
}

// ---------------------------------------------------------------- Touches

std::vector<std::string> Preferences::settings() const {
    std::vector<std::string> out{table_["profil"]["cle"].str()};
    for (auto& r : table_["reglages"].items) out.push_back(r["cle"].str());
    return out;
}

std::vector<std::string> Preferences::actions() const {
    std::vector<std::string> out;
    for (auto& a : table_["actions"].items) out.push_back(a["id"].str());
    return out;
}

std::vector<std::string> Preferences::names() const {
    std::vector<std::string> out;
    for (const char* family : {"clavier", "souris", "manette", "combinaison", "azerty"}) for (auto& f : table_["touches"][family].fields) out.push_back(f.first);
    for (auto& k : table_["touches"]["annuler"].items) out.push_back(k.str());
    return out;
}

std::string Preferences::read(const std::string& key) const {
    const Json* same = table_["touches"]["azerty"].find(key);
    return same ? same->str() : key;
}

Preferences::Keys Preferences::keys(const std::string& value) const {
    Keys out;
    if (value.empty()) return out;
    const size_t plus = value.find('+');
    if (plus != std::string::npos) out.held = value.substr(0, plus);
    const std::string key = plus == std::string::npos ? value : value.substr(plus + 1);
    out.any.push_back(key);
    for (auto& [azerty, digit] : table_["touches"]["azerty"].fields) if (digit.str() == key) out.any.push_back(azerty);
    return out;
}

std::string Preferences::label(const std::string& value) const {
    const Json& k = table_["touches"];
    const size_t plus = value.find('+');
    if (plus != std::string::npos) return k["combinaison"][value.substr(0, plus)].str() + " + " + k["manette"][value.substr(plus + 1)].str();
    for (const char* family : {"clavier", "souris", "manette"}) if (const Json* name = k[family].find(value)) return name->str();
    return "";
}

std::string Preferences::owner(const std::string& key) const {
    const std::string name = read(key);
    if (!name.empty()) for (auto& a : table_["actions"].items) if (a["touche"].str() == name) return a["id"].str();
    return "";
}

bool Preferences::taken(const std::string& key) const {
    const std::string name = read(key);
    if (!name.empty()) for (auto& [id, value] : live_) if (value == name && id.find('.') != std::string::npos && !closed(id)) return true;
    return false;
}

bool Preferences::leads(const std::string& key) const { return among(table_["touches"]["combinaison"], key); }

}  // namespace aelyra::ui
