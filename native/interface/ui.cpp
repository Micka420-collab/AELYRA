#include "ui.h"

#include <algorithm>
#include <cstdlib>

namespace aelyra::ui {

// ---------------------------------------------------------------- View

void View::value(const std::string& widget, double v) { put(widget, Prop::Value, "", v < 0 || v != v ? 0 : v > 1 ? 1 : v, 0); }

void View::put(const std::string& widget, Prop prop, const std::string& value, double a, double b) {
    probe_.first = widget;
    probe_.second = prop;
    const auto it = kept_.find(probe_);
    if (it == kept_.end()) {
        kept_.emplace(probe_, Change{widget, prop, value, a, b});
        dirty_.push_back(probe_);
        return;
    }
    Change& c = it->second;
    if (c.a == a && c.b == b && c.text == value) return;
    c.text = value; c.a = a; c.b = b;
    if (std::find(dirty_.begin(), dirty_.end(), probe_) == dirty_.end()) dirty_.push_back(probe_);
}

std::string spaced(const std::string& text) {
    static const char* const fine = "\u202F";
    static const char* const wide = "\u00A0";
    std::string out;
    size_t from = 0;                                              // rien n'est copié tant que rien ne change
    auto swap = [&](size_t space, const char* with) { out.append(text, from, space - from); out += with; from = space + 1; };
    for (size_t i = text.find(' '); i != std::string::npos; i = text.find(' ', i + 1)) {
        const char next = i + 1 < text.size() ? text[i + 1] : 0;
        if (next == ';' || next == '!' || next == '?') swap(i, fine);
        else if (next == ':' || text.compare(i + 1, 2, "»") == 0) swap(i, wide);
        else if (i >= 2 && text.compare(i - 2, 2, "«") == 0) swap(i, wide);
    }
    if (!from) return text;
    out.append(text, from, std::string::npos);
    return out;
}

std::vector<Change> View::take() {
    std::vector<Change> out;
    out.reserve(dirty_.size());
    for (auto& key : dirty_) out.push_back(kept_.at(key));
    dirty_.clear();
    return out;
}

void View::forget() { kept_.clear(); dirty_.clear(); }

void View::recall(const std::string& field, const std::string& seen) {
    const auto key = std::make_pair(field, Prop::Text);
    const auto it = kept_.find(key);
    if (it != kept_.end() && it->second.text != seen && std::find(dirty_.begin(), dirty_.end(), key) == dirty_.end()) dirty_.push_back(key);
}

const Change* View::find(const std::string& widget, Prop prop) const {
    auto it = kept_.find({widget, prop});
    return it == kept_.end() ? nullptr : &it->second;
}

// ---------------------------------------------------------------- Focus

Zone& Focus::add(const Zone& zone) {
    zones_.push_back(zone);
    if (current_.empty()) current_ = zone.id;
    return zones_.back();
}

const Zone& Focus::zone(const std::string& id) const {
    static const Zone none;
    for (auto& z : zones_) if (z.id == id) return z;
    return none;
}
Zone& Focus::zone(const std::string& id) {
    for (auto& z : zones_) if (z.id == id) return z;
    static Zone lost;       // un nom inconnu ne doit jamais modifier un vrai groupe
    lost = Zone();
    return lost;
}

void Focus::clamp(Zone& z) {
    z.at = std::max(0, std::min(z.at, z.count - 1));
    z.top = std::max(0, std::min(z.top, z.lines() - z.rows));
}

void Focus::resize(const std::string& id, int count) {
    Zone& z = zone(id);
    z.count = std::max(0, count);
    clamp(z);
    if (z.count || current_ != id) return;
    for (auto& other : zones_) if (other.count) { current_ = other.id; return; }
}

bool Focus::go(const std::string& id, int index) {
    Zone& z = zone(id);
    if (!z.count || index >= z.count) return false;
    if (index >= 0) z.at = index;
    current_ = id;
    reveal(id);
    return true;
}

void Focus::reveal(const std::string& id) {
    Zone& z = zone(id);
    clamp(z);
    const int line = z.at / std::max(1, z.cols);
    if (line < z.top) z.top = line;
    if (line >= z.top + z.rows) z.top = line - z.rows + 1;
}

bool Focus::move(Act direction) {
    Zone& z = zone(current_);
    const int col = z.at % z.cols, line = z.at / z.cols;
    int next = -1;
    switch (direction) {
        case Act::Up: if (line > 0) next = z.at - z.cols; break;
        case Act::Down: if (line + 1 < z.lines()) next = std::min(z.at + z.cols, z.count - 1); break;
        case Act::Left: if (col > 0) next = z.at - 1; break;
        case Act::Right: if (col + 1 < z.cols && z.at + 1 < z.count) next = z.at + 1; break;
        default: return false;
    }
    if (next >= 0) { z.at = next; reveal(z.id); return true; }
    // On sort du groupe : le premier voisin qui contient quelque chose, dans la même direction.
    const Zone* from = &z;
    for (size_t hop = 0; hop <= zones_.size(); ++hop) {
        const std::string& id = direction == Act::Up ? from->up : direction == Act::Down ? from->down : direction == Act::Left ? from->left : from->right;
        if (id.empty()) return false;
        Zone& to = zone(id);
        if (to.id.empty()) return false;
        if (to.count) {
            // Entre deux grilles côte à côte on garde la même hauteur ; sinon, le dernier choix du groupe.
            if ((direction == Act::Left || direction == Act::Right) && to.rows > 1 && z.rows > 1) {
                const int wanted = std::min(to.top + std::min(line - z.top, to.rows - 1), to.lines() - 1);
                to.at = std::min(to.count - 1, wanted * to.cols + (direction == Act::Left ? to.cols - 1 : 0));
            }
            current_ = to.id;
            reveal(to.id);
            return true;
        }
        from = &to;
    }
    return false;
}

bool Focus::page(int direction) {
    Zone& z = zone(current_);
    const int was = z.at, top = z.top, step = std::max(1, z.rows - 1) * z.cols;
    const int wanted = z.at + (direction < 0 ? -step : step);
    z.at = wanted < 0 ? z.at % z.cols : std::min(wanted, z.count - 1);
    clamp(z);
    reveal(z.id);
    return z.at != was || z.top != top;
}

bool Focus::scroll(const std::string& id, int lines) {
    Zone& z = zone(id);
    const int was = z.top;
    z.top += lines;
    clamp(z);
    return z.top != was;
}

std::string Focus::name(const std::string& id, int slot) { return id + "_" + two(slot); }

bool Focus::parse(const std::string& widget, std::string& id, int& slot) {
    const size_t cut = widget.find('_');
    if (cut == std::string::npos || cut == 0 || cut + 2 >= widget.size()) return false;
    const char a = widget[cut + 1], b = widget[cut + 2];
    if (a < '0' || a > '9' || b < '0' || b > '9') return false;
    size_t end = cut + 3;
    int n = (a - '0') * 10 + (b - '0');
    if (end < widget.size() && widget[end] >= '0' && widget[end] <= '9') n = n * 10 + (widget[end++] - '0');
    if (end < widget.size() && widget[end] != '_') return false;
    id = widget.substr(0, cut);
    slot = n;
    return true;
}

// ---------------------------------------------------------------- Écran

constexpr long long kPatience = 15;       // secondes : au-delà, une demande sans réponse ne retient plus la même
constexpr size_t kAwaited = 32;

void Screen::ask(const std::string& verb, const std::vector<std::string>& args, const std::string& done) {
    if (!can(verb)) { notice_ = kLater; cue("Refuser"); return; }
    requests_.push_back({verb, args});
    if (sent_.size() == kAwaited) sent_.erase(sent_.begin());
    sent_.push_back({verb, args, done, now_});
}

bool Screen::ask_once(const std::string& verb, const std::vector<std::string>& args, const std::string& done) {
    const auto same = [&](const Demand& s) { return s.verb == verb && s.args == args && std::llabs(now_ - s.at) < kPatience; };   // l'heure du serveur peut reculer
    if (std::any_of(sent_.begin(), sent_.end(), same)) { notice_ = kWait; cue("Refuser"); return false; }
    ask(verb, args, done);
    return can(verb);
}

const Demand* Screen::waiting(const std::string& verb) const {
    for (auto it = sent_.rbegin(); it != sent_.rend(); ++it) if (it->verb == verb && std::llabs(now_ - it->at) < kPatience) return &*it;
    return nullptr;
}

void Screen::answer(const std::string& verb, bool ok, const std::string& reason) {
    const auto it = std::find_if(sent_.begin(), sent_.end(), [&](const Demand& s) { return s.verb == verb; });
    Demand s{verb, {}, "", now_};
    if (it != sent_.end()) { s = *it; sent_.erase(it); }
    answered(s, ok, reason);
}

void Screen::answered(const Demand& sent, bool ok, const std::string& reason) {
    notice_ = ok ? sent.done : reason;
    cue(ok ? "Accepter" : "Refuser");
    refresh();
}

void Screen::hints(const std::vector<std::pair<Act, std::string>>& list) {
    for (int i = 0; i < kHints; ++i) {
        const std::string w = "Aide_" + two(i);
        const bool on = i < int(list.size()) && device_ != Device::Touch;
        view_.shown(w, on);
        if (!on) continue;
        view_.text(w + "_Touche", key_label(list[size_t(i)].first, device_));
        view_.text(w + "_Texte", list[size_t(i)].second);
    }
}

const char* key_label(Act action, Device device) {
    static const char* const keys[] = {"↑", "↓", "←", "→", "Entrée", "Échap", "A", "E", "Page haut", "Page bas", "F", "R", "Suppr", "Début", "Fin"};
    static const char* const pad[] = {"↑", "↓", "←", "→", "A", "B", "LB", "RB", "LT", "RT", "X", "Y", "R3", "", ""};
    static_assert(sizeof(keys) / sizeof(*keys) == size_t(Act::Count) && sizeof(pad) / sizeof(*pad) == size_t(Act::Count), "une touche par geste");
    return action < Act::Count ? (device == Device::Gamepad ? pad : keys)[size_t(action)] : "";
}

// ---------------------------------------------------------------- Texte

std::string fold(const std::string& text) {
    // Lettres accentuées de U+00C0 à U+017F ; le reste passe tel quel, ponctuation comprise.
    static const char* const latin = "aaaaaaaceeeeiiiidnooooo*ouuuuypsaaaaaaaceeeeiiiidnooooo/ouuuuypy";
    std::string out;
    out.reserve(text.size());
    for (size_t i = 0; i < text.size(); ++i) {
        const unsigned char c = static_cast<unsigned char>(text[i]);
        if (c < 0x80) { out += c >= 'A' && c <= 'Z' ? char(c + 32) : char(c); continue; }
        const unsigned char d = i + 1 < text.size() ? static_cast<unsigned char>(text[i + 1]) : 0;
        if (c == 0xC3 && d >= 0x80 && d < 0xC0) {
            const unsigned k = d - 0x80u;
            if (k == 6 || k == 38) out += "ae"; else out += latin[k];
            ++i;
        } else if (c == 0xC5 && (d == 0x92 || d == 0x93)) { out += "oe"; ++i; }
        else if (c == 0xC2 && d == 0xA0) { out += ' '; ++i; }
        else if (c == 0xE2 && d == 0x80 && i + 2 < text.size()) {
            const unsigned char e = static_cast<unsigned char>(text[i + 2]);
            out += e == 0x98 || e == 0x99 ? "'" : " ";     // apostrophes courbes, espaces fines, tirets
            i += 2;
        } else out += char(c);
    }
    return out;
}

bool contains(const std::string& folded, const std::string& needle) {
    size_t i = 0;
    while (i < needle.size()) {
        while (i < needle.size() && needle[i] == ' ') ++i;
        size_t j = i;
        while (j < needle.size() && needle[j] != ' ') ++j;
        if (j > i && folded.find(needle.substr(i, j - i)) == std::string::npos) return false;
        i = j;
    }
    return true;
}

std::string number(long long value) {
    std::string digits = std::to_string(value < 0 ? -value : value), out;
    for (size_t i = 0; i < digits.size(); ++i) {
        if (i && (digits.size() - i) % 3 == 0) out += "\u202F";
        out += digits[i];
    }
    return value < 0 ? "−" + out : out;
}

std::string two(int n) { return n < 10 ? "0" + std::to_string(n < 0 ? 0 : n) : std::to_string(n); }

std::string cut(const std::string& text, size_t bytes) {
    size_t n = std::min(text.size(), bytes);
    while (n && n < text.size() && (static_cast<unsigned char>(text[n]) & 0xC0) == 0x80) --n;
    return text.substr(0, n);
}

std::string plural(long long n, const std::string& one, const std::string& many) {
    return number(n) + "\u00A0" + (n > -2 && n < 2 ? one : many);
}

std::string several(const std::vector<std::string>& names, size_t most) {
    const size_t shown = names.size() > most ? most - 1 : names.size();      // jamais « et 1 autre » : à ce prix, autant donner le nom
    std::string out;
    for (size_t i = 0; i < shown; ++i) out += (!i ? "" : i + 1 == names.size() ? " et " : ", ") + names[i];
    return shown < names.size() ? out + " et " + number(static_cast<long long>(names.size() - shown)) + "\u00A0autres" : out;
}

}  // namespace aelyra::ui
