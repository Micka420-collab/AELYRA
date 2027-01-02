#include "pieces.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>

namespace aelyra::ui {

void draw_tile(View& view, const std::string& w, const Catalog& catalog, const Tile& t) {
    const bool full = !t.item.empty() || !t.image.empty();
    view.style(w + "_Fond", t.chosen && t.far ? (t.lit ? "Vive" : "ChoisieLoin") : t.chosen ? "Choisie" : t.lit ? "Vive" : "Normale");
    view.shown(w + "_Choix", t.chosen || t.lit);
    view.style(w + "_Choix", t.lit || (t.chosen && !t.far) ? "Vif" : "Loin");
    view.shown(w + "_Contenu", full);
    if (!full) return;
    view.image(w + "_Icone", t.image.empty() ? icon(t.item) : t.image);
    view.style(w + "_Icone", t.dim ? "Eteinte" : "Normale");
    view.shown(w + "_Rarete", !t.item.empty());
    if (!t.item.empty()) view.style(w + "_Rarete", catalog.item(t.item).rarity);
    view.text(w + "_Nombre", t.count > 1 ? number(t.count) : "");
    view.shown(w + "_Marque", !t.mark.empty());
    if (!t.mark.empty()) view.image(w + "_Marque", t.mark);
}

void draw_button(View& view, const std::string& w, const std::string& text, bool enabled, bool lit) {
    view.enabled(w, enabled);
    view.text(w + "_Texte", text);
    view.style(w + "_Fond", !enabled ? (lit ? "EteintVif" : "Eteint") : lit ? "Vif" : "Normal");
}

void draw_quiet(View& view, const std::string& w, const std::string& text, bool enabled, bool lit) {
    draw_button(view, w, text, enabled, lit);
    view.style(w + "_Texte", enabled ? "Normal" : "Eteint");
}

void draw_tab(View& view, const std::string& w, const std::string& name, const std::string& image, bool chosen, bool lit) {
    view.text(w + "_Nom", name);
    view.image(w + "_Icone", image);
    view.style(w + "_Fond", chosen ? (lit ? "ChoisiVif" : "Choisi") : lit ? "Vif" : "Normal");
}

void draw_rail(View& view, const Zone& zone, const std::string& name, double height) {
    view.shown(name, zone.scrolls());
    view.shown(name + "_Curseur", zone.scrolls());
    if (zone.scrolls()) view.place(name + "_Curseur", 0, std::floor(height * zone.top / (zone.lines() - zone.rows) + 0.5));
}

void draw_fact(View& view, const std::string& line, const Fact* f) {
    view.shown(line, f != nullptr);
    if (!f) return;
    view.text(line + "_Nom", f->label);
    view.text(line + "_Valeur", f->value);
    view.style(line + "_Valeur", f->trend > 0 ? "Plus" : f->trend < 0 ? "Moins" : "Egal");
}

void draw_detail(View& view, const std::string& w, const Catalog& catalog, const Detail* d) {
    view.shown(w, d != nullptr);
    if (!d) return;
    const ItemInfo& item = catalog.item(d->item);
    view.text(w + "_Nom", d->title.empty() ? item.name : d->title);
    std::string kind = d->kind;
    if (kind.empty()) {
        kind = catalog.rarity(item.rarity);
        const std::string category = catalog.category(item.category);
        if (!category.empty()) kind += " · " + category;
        if (item.min_level > 1) kind += " · niveau\u00A0" + number(item.min_level);
    }
    view.text(w + "_Genre", kind);
    view.style(w + "_Genre", item.rarity);
    view.image(w + "_Icone", !d->image.empty() ? d->image : icon(d->item));
    std::vector<Fact> facts = d->facts;
    for (auto& f : item.facts) facts.push_back({f.first, f.second, 0});
    for (int i = 0; i < kFacts; ++i) draw_fact(view, Focus::name(w + "Ligne", i), i < int(facts.size()) ? &facts[size_t(i)] : nullptr);
    const std::string text = d->text.empty() ? about(catalog, d->item) : d->text;
    view.shown(w + "_Texte", !text.empty());
    if (!text.empty()) view.text(w + "_Texte", text);
    view.shown(w + "_Alerte", !d->warning.empty());
    if (!d->warning.empty()) view.text(w + "_Alerte", d->warning);
}

std::string uses(const Catalog& catalog, const std::string& item, const std::string& but) {
    std::vector<std::string> names;
    for (auto& made : catalog.item(item).serves) if (made != but) names.push_back(catalog.item(made).name);
    return names.empty() ? "" : (but.empty() ? "Sert à fabriquer : " : "Sert aussi à fabriquer : ") + several(names) + ".";
}

std::string about(const Catalog& catalog, const std::string& item) {
    const ItemInfo& i = catalog.item(item);
    std::string out;
    for (const std::string& line : {i.text, uses(catalog, item), i.origin}) if (!line.empty()) out += (out.empty() ? "" : "\n") + line;
    return out;
}

Way to_workshop(const ItemInfo& item) {
    if (!item.made.empty()) return {"Voir sa recette", {"Atelier", "recette", item.made}};
    if (!item.serves.empty()) return {"Voir ce qu’on en fait", {"Atelier", "matiere", item.id}};
    return {};
}

// ---------------------------------------------------------------- Écran à cases

bool Board::lit(const std::string& zone, int slot) const {
    const std::string w = Focus::name(zone, slot);
    if (hover_ == w || (hover_.size() > w.size() && hover_[w.size()] == '_' && hover_.compare(0, w.size(), w) == 0)) return true;
    return !dialog_.open && device_ != Device::Touch && focus_.on(zone, focus_.zone(zone).index(slot));
}

void Board::refresh() {
    settle();
    draw();
    view_.text("Avis", notice_);
    view_.shown("Avis", !notice_.empty());
    draw_dialog();
    if (dialog_.open) {
        std::vector<std::pair<Act, std::string>> list = {{Act::Accept, dialog_.at == 1 ? dialog_.no : dialog_.yes}, {Act::Back, dialog_.no}};
        if (dialog_.counts()) { list.push_back({Act::PageUp, "Plus"}); list.push_back({Act::PageDown, "Moins"}); list.push_back({Act::Alt2, "Écrire"}); }
        hints(list);
    } else hints(help_);
}

bool Board::act(Act action) {
    const bool had = !notice_.empty();
    notice_.clear();                                  // un avis reste jusqu'au geste suivant
    bool used = false;
    if (dialog_.open) used = ask_dialog(action);
    else if (key(action)) used = true;
    else {
        const std::string zone = focus_.current();
        switch (action) {
            case Act::Up: case Act::Down: case Act::Left: case Act::Right: used = focus_.move(action); break;
            case Act::PageUp: case Act::PageDown: used = focus_.page(action == Act::PageUp ? -1 : 1); break;
            case Act::Home: used = focus_.go(zone, 0); break;
            case Act::End: used = focus_.go(zone, focus_.zone(zone).count - 1); break;
            case Act::Accept: again_ = true; if (focus_.zone(zone).count) used = press(zone, focus_.zone(zone).at); break;
            case Act::Alt1: if (focus_.zone(zone).count) used = second(zone, focus_.zone(zone).at); break;
            case Act::Back: used = back(); break;
            default: break;
        }
        if (used && action != Act::Accept && action != Act::Alt1 && action != Act::Back) {
            cue("Survol");
            moved(focus_.current(), focus_.zone(focus_.current()).at);
        }
    }
    if (used || had) refresh();
    return used;
}

bool Board::mouse(Mouse event, const std::string& widget) {
    std::string zone;
    int slot = 0;
    const bool pooled = Focus::parse(widget, zone, slot);
    if (event == Mouse::Enter || event == Mouse::Leave) {
        const std::string was = hover_;
        hover_ = event == Mouse::Enter ? widget : hover_ == widget ? "" : hover_;
        if (hover_ == was) return false;
        refresh();
        return true;
    }
    if (dialog_.open) {
        if (event != Mouse::Click) return false;
        if (dialog_.blank && (widget == "Dialogue_Oui" || widget == "Dialogue_Moins" || widget == "Dialogue_Plus")) { dialog_.blank = false; dialog_.at = 2; cue("Survol"); }
        else if (widget == "Dialogue_Oui") answer_dialog(true);
        else if (widget == "Dialogue_Non") answer_dialog(false);
        else if (widget == "Dialogue_Moins" || widget == "Dialogue_Plus") {
            dialog_.at = 2;
            dialog_.value = std::max(dialog_.low, std::min(dialog_.high, dialog_.value + (widget == "Dialogue_Plus" ? 1 : -1)));
            cue("Survol");
        } else return false;                          // tout le reste de l'écran attend la réponse
        refresh();
        return true;
    }
    if (event == Mouse::WheelUp || event == Mouse::WheelDown) {
        if (!pooled) zone = widget;                   // le fond d'une liste porte le nom de son groupe
        const int by = event == Mouse::WheelUp ? -1 : 1;
        if (!focus_.scroll(zone, by) && (pooled || !wheel(widget, by))) return false;
        hover_.clear();
        refresh();
        return true;
    }
    notice_.clear();
    bool used = false;
    if (widget == "Fermer" && event == Mouse::Click) { leave(); used = true; }
    else {
        if (!pooled) { zone = widget; slot = 0; }
        const Zone& z = focus_.zone(zone);
        if (z.holds(slot)) {
            const int index = z.index(slot);
            again_ = focus_.on(zone, index);
            focus_.go(zone, index);
            moved(zone, index);
            used = event == Mouse::Click ? press(zone, index) : second(zone, index);
            if (!used) { cue("Survol"); used = true; }
        } else if (event == Mouse::Click) used = click(widget);
    }
    refresh();
    return used;
}

void Board::type(const std::string& field, const std::string& text) {
    if (field == "Dialogue_Nombre") {
        if (!dialog_.open || !dialog_.counts()) return;
        long long v = 0;
        bool some = false;
        for (char c : cut(text, 48)) if (c >= '0' && c <= '9' && v < 1000000000000LL) { v = v * 10 + (c - '0'); some = true; }
        dialog_.blank = !some || v < dialog_.low;     // un champ vidé reste vide, et le 1 de « 12 » reste 1 quand il en faut au moins 2
        dialog_.draft = some ? number(v) : "";
        dialog_.value = std::max(dialog_.low, std::min(dialog_.high, v));
        dialog_.at = 2;
    } else if (!dialog_.open) wrote(field, cut(text, 200));
    refresh();
    view_.recall(field, text);                        // « 400 » ramené à 40 : le champ doit le montrer
}

void Board::confirm(Dialog dialog) {
    dialog_ = std::move(dialog);
    dialog_.open = true;
    dialog_.value = std::max(dialog_.low, std::min(std::max(dialog_.low, dialog_.high), dialog_.value));
    dialog_.at = dialog_.counts() ? 2 : dialog_.danger ? 1 : 0;
    hover_.clear();
    cue("Question");
}

void Board::answer_dialog(bool yes) {
    const Dialog d = dialog_;
    dismiss();                                        // avant la réponse, qui peut poser une autre question
    if (yes) { cue("Valider"); confirmed(d.tag, d.value); }
    else { cue("Annuler"); declined(d.tag); }
}

bool Board::ask_dialog(Act action) {
    Dialog& d = dialog_;
    if (d.blank && action != Act::Back && action != Act::Alt2) { d.blank = false; d.at = 2; cue("Survol"); return true; }   // la quantité se montre avant de pouvoir se valider
    auto step = [&](long long by) { d.value = std::max(d.low, std::min(d.high, d.value + by)); d.at = 2; cue("Survol"); return true; };
    switch (action) {
        case Act::Back: answer_dialog(false); return true;
        case Act::Accept:                                             // Entrée sur la quantité valide, sauf si le geste est lourd
            if (d.at == 2 && d.danger) { d.at = 1; cue("Survol"); } else answer_dialog(d.at != 1);
            return true;
        case Act::Left: if (d.at == 2) return step(-1); d.at = 1; cue("Survol"); return true;
        case Act::Right: if (d.at == 2) return step(1); d.at = 0; cue("Survol"); return true;
        case Act::Up: if (!d.counts()) return false; d.at = 2; cue("Survol"); return true;
        case Act::Down: if (d.at != 2) return false; d.at = d.danger ? 1 : 0; cue("Survol"); return true;
        case Act::PageUp: return d.counts() && step(std::max(10LL, stride(d.high - d.low)));
        case Act::PageDown: return d.counts() && step(-std::max(10LL, stride(d.high - d.low)));
        case Act::Alt2: if (!d.counts()) return false; d.at = 2; edit("Dialogue_Nombre"); return true;
        case Act::Home: return d.counts() && step(d.low - d.value);
        case Act::End: return d.counts() && step(d.high - d.value);
        default: return false;
    }
}

void Board::draw_dialog() {
    const Dialog& d = dialog_;
    view_.shown("Dialogue", d.open);
    if (!d.open) return;
    view_.text("Dialogue_Titre", d.title);
    view_.text("Dialogue_Texte", d.text);
    view_.shown("Dialogue_Quantite", d.counts());
    if (d.counts()) {
        view_.typed("Dialogue_Nombre", d.blank ? d.draft : number(d.value));
        view_.style("Dialogue_Nombre_Fond", d.at == 2 ? "Vif" : "Normal");
    }
    const std::string note = dialog_note(d.tag, d.value);
    view_.shown("Dialogue_Note", !note.empty());
    if (!note.empty()) view_.text("Dialogue_Note", note);
    draw_button(view_, "Dialogue_Oui", d.yes, true, hover_ == "Dialogue_Oui" || (d.at != 1 && device_ != Device::Touch));
    draw_button(view_, "Dialogue_Non", d.no, true, hover_ == "Dialogue_Non" || (d.at == 1 && device_ != Device::Touch));
}

long long stride(long long range) {
    long long s = 1;
    for (int k = 0; ; ++k) {
        const long long next = k % 3 == 1 ? s / 2 * 5 : s * 2;    // 1, 2, 5, 10…
        if (next > range / 20) return s;
        s = next;
    }
}

std::string duration(long long s) {
    if (s < 60) return "moins d’une minute";
    const long long m = s / 60, h = m / 60, d = h / 24;
    auto unit = [](long long n, const char* u) { return number(n) + "\u00A0" + u; };
    if (d) return h % 24 ? unit(d, "j") + " " + unit(h % 24, "h") : unit(d, "j");
    if (h) return m % 60 ? unit(h, "h") + " " + two(int(m % 60)) : unit(h, "h");
    return unit(m, "min");
}

std::string moment(long long at, long long now) {
    constexpr long long kDay = 86400;
    const long long days = at / kDay - now / kDay, m = at % kDay / 60;
    const std::string time = number(m / 60) + "\u00A0h\u00A0" + two(int(m % 60));
    if (days >= -1 && days <= 1) return std::string(days ? days > 0 ? "demain" : "hier" : "aujourd’hui") + " à " + time;
    return days > 0 ? "dans " + plural(days, "jour", "jours") + " à " + time : "il y a " + plural(-days, "jour", "jours");
}

}  // namespace aelyra::ui
