#include "journal.h"

#include <algorithm>
#include <cmath>

namespace aelyra::ui {

namespace {

// Dimensions de la fiche « Journal », en points de maquette.
constexpr double kMapW = 400, kMapH = 432, kRuler = 150, kRailH = 344;

const char* const kTabName[] = {"Principales", "Secondaires", "Exploration"};
const char* const kTabIcon[] = {"UI/ICO_Etoile", "UI/ICO_Plume", "UI/ICO_Montagne"};
const char* const kStateIcon[] = {"UI/ICO_Coche", "UI/ICO_Cercle", "UI/ICO_Etoile", "UI/ICO_Pause", "UI/ICO_Cadenas"};
const char* const kStateStyle[] = {"Finie", "Active", "Ouverte", "Pause", "Pause"};

int rank(QuestState s) {
    switch (s) {
        case QuestState::Done: return 0;
        case QuestState::Active: return 1;
        case QuestState::Open: return 2;
        default: return 3;
    }
}

bool can_track(const QuestRow& q) { return q.state == QuestState::Active || q.state == QuestState::Open; }

}  // namespace

Journal::Journal(const Catalog& catalog) : catalog_(catalog) {
    focus_.add({"Ligne", 1, kRows, "", "", "", "Suivre"});
    focus_.add({"Suivre", 1, 1, "Butin", "", "Ligne", "Carte"});
    focus_.add({"Butin", kTiles, 1, "", "Suivre", "Ligne", "Carte"});
    focus_.add({"Carte", 1, 1, "", "", "Suivre", ""});
}

const QuestRow* Journal::find(const std::string& id) const {
    for (auto& r : rows_) if (r.id == id) return &r;
    return nullptr;
}

void Journal::quests(std::vector<QuestRow> rows) { rows_ = std::move(rows); rebuild(); refresh(); }

void Journal::patch(const std::vector<QuestRow>& rows) {
    for (auto& r : rows) {
        auto it = std::find_if(rows_.begin(), rows_.end(), [&](const QuestRow& q) { return q.id == r.id; });
        if (it == rows_.end()) rows_.push_back(r);
        else *it = r;
    }
    const QuestRow* t = find(tracked_);
    if (t && !can_track(*t)) tracked_.clear();        // une quête finie n'est plus suivie
    rebuild();
    refresh();
}

void Journal::hero(const std::string& zone, double x, double y, double yaw) {
    hero_zone_ = zone; hero_x_ = x; hero_y_ = y; hero_yaw_ = yaw;
    draw_map(chosen_row());
}

void Journal::trail(std::vector<std::pair<double, double>> points) { trail_ = std::move(points); draw_map(chosen_row()); }

void Journal::track(const std::string& quest) {
    const QuestRow* q = find(quest);
    tracked_ = q && can_track(*q) ? quest : "";
    refresh();
}

bool Journal::show(const std::string& quest) {
    const QuestRow* q = find(quest);
    if (!q || q->state == QuestState::Refused) return false;
    chosen_ = quest;
    search_.clear();
    open_[size_t(q->tab)] = true;
    rebuild();
    if (chosen_ != quest) { history_ = true; chosen_ = quest; rebuild(); }   // une quête finie, rangée dans l'historique
    refresh();
    return true;
}

void Journal::shelter(bool safe) { safe_ = safe; view_.style("Decor", safe ? "Table" : "Monde"); }

// La liste visible : sections, puis quêtes finies, en cours et ouvertes. Une quête refusée reste cachée,
// car son titre dévoilerait la suite.
void Journal::rebuild() {
    const std::string needle = fold(search_);
    const bool searching = needle.find_first_not_of(' ') != std::string::npos;
    lines_.clear();
    for (int t = 0; t < int(QuestTab::Count); ++t) {
        std::vector<int> found;
        for (int i = 0; i < int(rows_.size()); ++i) {
            const QuestRow& q = rows_[size_t(i)];
            if (int(q.tab) != t || q.state == QuestState::Refused) continue;
            if (searching && !contains(fold(q.title + " " + catalog_.zone(q.zone) + " " + catalog_.npc(q.npc)), needle)) continue;
            found.push_back(i);
        }
        std::sort(found.begin(), found.end(), [&](int a, int b) {
            const QuestRow &x = rows_[size_t(a)], &y = rows_[size_t(b)];
            if (rank(x.state) != rank(y.state)) return rank(x.state) < rank(y.state);
            return x.order != y.order ? x.order < y.order : x.id < y.id;
        });
        if (!searching && !history_) {
            // Seule la dernière quête finie reste sous les yeux ; les autres sont dans l'historique.
            int done = 0;
            while (done < int(found.size()) && rows_[size_t(found[size_t(done)])].state == QuestState::Done) ++done;
            if (done > 1) found.erase(found.begin(), found.begin() + done - 1);
        }
        if (searching && found.empty()) continue;
        lines_.push_back({QuestTab(t), -1});
        if (searching || open_[t]) for (int i : found) lines_.push_back({QuestTab(t), i});
    }
    const int before = focus_.zone("Ligne").at;
    focus_.resize("Ligne", int(lines_.size()));
    auto at = [&](const std::string& id) {
        for (int i = 0; i < int(lines_.size()); ++i) if (lines_[size_t(i)].quest >= 0 && rows_[size_t(lines_[size_t(i)].quest)].id == id) return i;
        return -1;
    };
    int line = at(chosen_);
    if (line < 0 && !find(chosen_)) line = at(tracked_);
    if (line < 0 && !find(chosen_))
        for (int i = 0; i < int(lines_.size()) && line < 0; ++i)
            if (lines_[size_t(i)].quest >= 0 && rows_[size_t(lines_[size_t(i)].quest)].state == QuestState::Active) line = i;
    if (line < 0 && (searching || !find(chosen_)))
        for (int i = 0; i < int(lines_.size()) && line < 0; ++i) if (lines_[size_t(i)].quest >= 0) line = i;
    Zone& z = focus_.zone("Ligne");
    if (line >= 0) { z.at = line; chosen_ = rows_[size_t(lines_[size_t(line)].quest)].id; }
    else z.at = std::min(before, std::max(0, z.count - 1));
    focus_.reveal("Ligne");
}

void Journal::follow_focus() {
    const Zone& z = focus_.zone("Ligne");
    if (!focus_.on("Ligne") || z.at >= int(lines_.size())) return;
    const Line& l = lines_[size_t(z.at)];
    if (l.quest >= 0 && rows_[size_t(l.quest)].id != chosen_) { chosen_ = rows_[size_t(l.quest)].id; cue("Page"); }
    else cue("Survol");
}

bool Journal::jump(int direction) {
    const int at = focus_.zone("Ligne").at;
    for (int i = at + direction; i >= 0 && i < int(lines_.size()); i += direction)
        if (lines_[size_t(i)].quest < 0) { focus_.go("Ligne", i); cue("Survol"); return true; }
    return false;
}

bool Journal::press() {
    const std::string zone = focus_.current();
    if (zone == "Ligne" && lines_[size_t(focus_.zone(zone).at)].quest < 0) {
        if (!search_.empty()) return false;
        const Line l = lines_[size_t(focus_.zone(zone).at)];
        open_[size_t(l.tab)] = !open_[size_t(l.tab)];
        cue("Plier");
        rebuild();
        for (int i = 0; i < int(lines_.size()); ++i) if (lines_[size_t(i)].tab == l.tab && lines_[size_t(i)].quest < 0) focus_.go("Ligne", i);
        return true;
    }
    const QuestRow* q = chosen_row();
    if (zone == "Carte") {
        if (!q) return false;
        ask("ouvrir_ecran", {"Carte", q->zone, q->id});
        cue("Valider");
        return true;
    }
    if (!q || !can_track(*q) || zone == "Butin") return false;
    tracked_ = tracked_ == q->id ? "" : q->id;
    ask("suivre_quete", {tracked_});                  // pour l'affichage du joueur seulement, jamais une règle
    cue(tracked_.empty() ? "Lacher" : "Suivre");
    return true;
}

bool Journal::act(Act action) {
    const bool had = !notice_.empty();
    notice_.clear();                                  // un avis reste jusqu'au geste suivant
    bool used = false;
    const Zone& list = focus_.zone("Ligne");
    const bool on_list = focus_.on("Ligne") && list.count > 0;
    const bool on_title = on_list && lines_[size_t(list.at)].quest < 0;
    switch (action) {
        case Act::Left:
            if (on_title && search_.empty() && open_[size_t(lines_[size_t(list.at)].tab)]) used = press();
            else if (on_list && !on_title) used = jump(-1);
            else if (!on_list) used = focus_.move(action);
            break;
        case Act::Right:
            if (on_title && search_.empty() && !open_[size_t(lines_[size_t(list.at)].tab)]) { used = press(); break; }
            [[fallthrough]];
        case Act::Up: case Act::Down:
            used = focus_.move(action);
            if (used) follow_focus();
            break;
        case Act::PageUp: case Act::PageDown:
            used = on_list && focus_.page(action == Act::PageUp ? -1 : 1);
            if (used) follow_focus();
            break;
        case Act::Home: used = focus_.go("Ligne", 0); if (used) follow_focus(); break;
        case Act::End: used = focus_.go("Ligne", list.count - 1); if (used) follow_focus(); break;
        case Act::PrevTab: used = jump(-1); break;
        case Act::NextTab: used = jump(1); break;
        case Act::Accept: used = press(); break;
        case Act::Alt1: history_ = !history_; cue("Plier"); rebuild(); used = true; break;
        case Act::Alt2: edit("Recherche"); used = true; break;
        case Act::Back:
            if (!search_.empty()) search("");
            else if (!on_list && list.count) focus_.go("Ligne");
            else close();
            used = true;
            break;
        default: break;
    }
    if (used || had) refresh();
    return used;
}

bool Journal::mouse(Mouse event, const std::string& widget) {
    std::string zone;
    int slot = 0;
    const bool pooled = Focus::parse(widget, zone, slot);
    if (event == Mouse::WheelUp || event == Mouse::WheelDown) {
        if (widget != "Liste" && zone != "Ligne") return false;
        const bool moved = focus_.scroll("Ligne", event == Mouse::WheelUp ? -3 : 3);
        if (moved) { hover_.clear(); refresh(); }
        return moved;
    }
    if (event == Mouse::Enter || event == Mouse::Leave) {
        const std::string was = hover_;
        hover_ = event == Mouse::Enter ? widget : hover_ == widget ? "" : hover_;
        if (hover_ == was) return false;
        refresh();
        return true;
    }
    if (event != Mouse::Click) return false;
    if (widget == "Fermer") { close(); return true; }
    if (widget == "Historique") return act(Act::Alt1);
    if (!pooled) { zone = widget; slot = 0; }
    const Zone& z = focus_.zone(zone);
    const bool had = !notice_.empty();
    notice_.clear();
    if (!z.holds(slot)) { if (had) refresh(); return false; }
    focus_.go(zone, z.index(slot));
    const bool quest = zone == "Ligne" && lines_[size_t(z.at)].quest >= 0;
    if (quest) follow_focus();                        // un clic choisit la quête, il ne la suit pas
    else press();
    refresh();
    return true;
}

void Journal::type(const std::string& field, const std::string& text) { if (field == "Recherche") search(text); }

void Journal::search(const std::string& text) {
    const std::string next = cut(text, 64);           // au-delà, c'est un collage par erreur
    if (next == search_) return;
    search_ = next;
    rebuild();
    focus_.go("Ligne");                               // chercher ramène toujours à la liste
    refresh();
}

void Journal::refresh() {
    const QuestRow* q = chosen_row();
    focus_.resize("Suivre", q && can_track(*q) ? 1 : 0);
    focus_.resize("Butin", q ? std::min(int(tiles(*q).size()), kTiles) : 0);
    focus_.resize("Carte", q ? 1 : 0);
    shelter(safe_);
    draw_list();
    draw_page(q);
    draw_steps(q);
    draw_rewards(q);
    draw_map(q);

    const bool title = focus_.on("Ligne") && !lines_.empty() && lines_[size_t(focus_.zone("Ligne").at)].quest < 0;
    std::vector<std::pair<Act, std::string>> help;
    if (title && search_.empty()) help.push_back({Act::Accept, open_[size_t(lines_[size_t(focus_.zone("Ligne").at)].tab)] ? "Replier" : "Déplier"});
    else if (focus_.on("Carte")) help.push_back({Act::Accept, "Ouvrir la carte"});
    else if (q && can_track(*q) && !focus_.on("Butin")) help.push_back({Act::Accept, tracked_ == q->id ? "Ne plus suivre" : "Suivre"});
    help.push_back({Act::NextTab, "Section suivante"});
    help.push_back({Act::Alt1, history_ ? "Masquer les finies" : "Voir les finies"});
    help.push_back({Act::Alt2, "Chercher"});
    help.push_back({Act::Back, !search_.empty() ? "Effacer la recherche" : focus_.on("Ligne") ? "Fermer" : "Retour à la liste"});
    hints(help);
}

void Journal::draw_list() {
    const Zone& z = focus_.zone("Ligne");
    view_.typed("Recherche", search_);
    view_.shown("Liste_Vide", lines_.empty());
    view_.text("Liste_Vide", search_.empty() ? "Aucune quête pour l’instant. Parle aux habitants d’Oréa." : "Aucune quête ne correspond à cette recherche.");
    view_.style("Historique_Fond", history_ ? "Actif" : hover_ == "Historique" ? "Vif" : "Normal");
    view_.shown("Rail", z.scrolls());
    view_.shown("Curseur", z.scrolls());
    if (z.scrolls()) view_.place("Curseur", 0, std::floor(kRailH * z.top / (z.lines() - z.rows) + 0.5));
    for (int i = 0; i < kRows; ++i) {
        const std::string w = Focus::name("Ligne", i);
        const bool on = z.holds(i);
        view_.shown(w, on);
        if (!on) continue;
        const Line& l = lines_[size_t(z.index(i))];
        const bool focused = focus_.on("Ligne", z.index(i));
        const bool hover = hover_.compare(0, w.size(), w) == 0;
        view_.shown(w + "_Section", l.quest < 0);
        view_.shown(w + "_Quete", l.quest >= 0);
        if (l.quest < 0) {
            int live = 0;
            for (auto& r : rows_) live += r.tab == l.tab && r.state == QuestState::Active;
            const bool open = !search_.empty() || open_[size_t(l.tab)];
            view_.image(w + "_Icone", kTabIcon[size_t(l.tab)]);
            view_.text(w + "_Nom", kTabName[size_t(l.tab)]);
            view_.text(w + "_Compte", live ? number(live) : "");
            view_.value(w + "_Chevron", open ? 0 : 0.75);     // un quart de tour quand la section est repliée
            view_.style(w + "_Fond", focused ? "Survol" : hover ? "Survol" : "Vide");
            continue;
        }
        const QuestRow& q = rows_[size_t(l.quest)];
        const bool chosen = q.id == chosen_;
        view_.text(w + "_Titre", q.title);
        view_.style(w + "_Titre", chosen ? "Choisie" : kStateStyle[size_t(q.state)]);
        view_.shown(w + "_Suivie", q.id == tracked_);
        view_.image(w + "_Etat", kStateIcon[size_t(q.state)]);
        view_.style(w + "_Fond", chosen ? (focused ? "Choisi" : "ChoisiLoin") : hover ? "Survol" : "Vide");
    }
}

void Journal::draw_page(const QuestRow* q) {
    view_.shown("Page", q != nullptr);
    view_.shown("Page_Vide", q == nullptr);
    view_.text("Avis", notice_);
    view_.shown("Avis", !notice_.empty());
    view_.shown("Avis_Bloc", !notice_.empty());
    if (!q) { view_.text("Page_Vide", "Choisis une quête dans le sommaire."); return; }
    view_.text("Page_Titre", q->title);
    std::string where = catalog_.zone(q->zone);
    const std::string who = catalog_.npc(q->npc);
    if (!who.empty()) where += (where.empty() ? "" : " · ") + who;
    view_.text("Page_Lieu", where);
    std::string need = "Niveau " + number(q->level);
    if (q->group > 1) need += " · " + plural(q->group, "joueur", "joueurs") + " ou plus";
    view_.text("Page_Niveau", need);
    view_.text("Page_Texte", q->text);

    std::string note, style = "Calme";
    if (q->state == QuestState::Paused) { note = q->reason.empty() ? "En pause : cette quête suit une autre voie." : q->reason; }
    else if (can_track(*q) && q->risk) { note = "Passage en zone dangereuse : ton sac et l’équipement porté sont en jeu."; style = "Danger"; }
    else if (can_track(*q)) note = q->reason;                        // sans récompense : la quête dit pourquoi
    view_.shown("Page_Note", !note.empty());
    if (!note.empty()) { view_.text("Page_Note_Texte", note); view_.style("Page_Note_Texte", style); view_.style("Page_Note_Icone", style); }

    const bool track = can_track(*q), on = tracked_ == q->id, aimed = focus_.on("Suivre") || hover_ == "Suivre";
    view_.enabled("Suivre", track);
    view_.text("Suivre_Texte", q->state == QuestState::Done ? "Quête terminée" : !track ? "En pause" : on ? "Ne plus suivre" : q->state == QuestState::Open ? "Suivre la piste" : "Suivre la quête");
    view_.style("Suivre_Fond", !track ? (aimed ? "EteintVif" : "Eteint") : aimed ? "Vif" : on ? "Actif" : "Normal");
}

void Journal::draw_steps(const QuestRow* q) {
    const int total = q ? int(q->steps.size()) : 0;
    view_.shown("Etapes", total > 0);
    if (q) view_.text("Etapes_Nom", q->state == QuestState::Open ? "Pour commencer" : "Objectifs");
    // Au-delà de six lignes, les premières étapes franchies se résument en une seule. Ce qui reste à faire vient en tête :
    // sous un long texte, la dernière ligne de la page serait hors de vue.
    const int folded = total > kSteps ? total - kSteps + 1 : 0, lines = std::min(total, kSteps);
    const bool live = total > 0 && !q->steps.back().done;
    for (int i = 0; i < kSteps; ++i) {
        const std::string w = Focus::name("Etape", i);
        view_.shown(w, i < lines);
        if (i >= lines) continue;
        const int line = live ? (i ? i - 1 : lines - 1) : i, at = folded ? (line ? folded + line - 1 : -1) : line;
        if (at < 0) {
            view_.text(w + "_Texte", plural(folded, "étape franchie", "étapes franchies"));
            view_.style(w + "_Texte", "Faite");
            view_.style(w + "_Case", "Faite");
            continue;
        }
        const QuestStep& s = q->steps[size_t(at)];
        std::string text = s.text;
        if (!s.done && s.goal > 1) text += " (" + number(std::min(s.count, s.goal)) + "\u00A0/\u00A0" + number(s.goal) + ")";
        view_.text(w + "_Texte", text);
        view_.style(w + "_Texte", s.done ? "Faite" : "Normal");
        view_.style(w + "_Case", s.done ? "Faite" : "Normal");
    }
}

std::vector<QuestReward> Journal::tiles(const QuestRow& q) const {
    std::vector<QuestReward> out;
    if (q.gold > 0) out.push_back({"or", int(std::min<long long>(q.gold, 1000000000))});
    for (auto& r : q.rewards) {
        auto it = std::find_if(out.begin(), out.end(), [&](const QuestReward& o) { return o.item == r.item; });
        if (it == out.end()) out.push_back(r);
        else it->count += r.count;
    }
    return out;
}

void Journal::draw_rewards(const QuestRow* q) {
    const std::vector<QuestReward> list = q ? tiles(*q) : std::vector<QuestReward>();
    view_.shown("Butins", !list.empty());
    if (q) view_.text("Butins_Nom", q->state == QuestState::Done && !q->unsure ? "Récompenses reçues" : "Récompenses");
    int open = -1;
    for (int i = 0; i < kTiles; ++i) {
        const std::string w = Focus::name("Butin", i);
        const bool on = i < int(list.size());
        view_.shown(w, on);
        if (!on) continue;
        const QuestReward& r = list[size_t(i)];
        const bool gold = r.item == "or";
        const ItemInfo& item = catalog_.item(r.item);
        view_.image(w + "_Icone", icon(r.item));
        // La dernière tuile annonce ce qui ne tient pas à l'écran, au lieu de le taire.
        const int more = i == kTiles - 1 ? int(list.size()) - kTiles : 0;
        std::string name = gold ? number(r.count) + "\u00A0or" : item.name + (r.count > 1 ? "\u00A0×\u00A0" + number(r.count) : "");
        if (more > 0) name += ", et " + number(more) + " de plus";
        view_.text(w + "_Nom", name);
        const bool lit = focus_.on("Butin", i) || hover_.compare(0, w.size(), w) == 0;
        view_.style(w, lit ? "Vif" : "Normal");
        if (lit && !gold) open = i;
    }
    view_.shown("Bulle", open >= 0);
    if (open < 0) return;
    const ItemInfo& item = catalog_.item(list[size_t(open)].item);
    view_.place("Bulle", 200 + 98 * (open - (std::min(int(list.size()), kTiles) - 1) / 2.0), 110);   // les tuiles sont centrées sur la page
    view_.text("Bulle_Nom", item.name);
    std::string kind = catalog_.rarity(item.rarity);
    if (item.min_level > 1) kind += " · niveau " + number(item.min_level);
    view_.text("Bulle_Genre", kind);
    view_.style("Bulle_Genre", item.rarity);
}

void Journal::draw_map(const QuestRow* q) {
    const auto found = q ? catalog_.maps.find(q->zone) : catalog_.maps.end();
    const MapInfo* map = found == catalog_.maps.end() ? nullptr : &found->second;
    const std::string zone = q ? catalog_.zone(q->zone) : "";
    view_.shown("Carte", map != nullptr);
    view_.shown("Carte_Vide", q && !map);
    view_.shown("Cartouche", !zone.empty());
    if (!zone.empty()) view_.text("Cartouche_Texte", zone);
    if (q && !map) view_.text("Carte_Vide", "Personne n’a encore dressé la carte de ce lieu.");
    if (map) view_.image("Carte", map->image);
    view_.style("CadreCarte", focus_.on("Carte") || hover_ == "Carte" ? "Vif" : "Normal");

    const bool known = map && map->known;
    auto at = [&](double x, double y) {
        return std::make_pair((map->m[0] * x + map->m[1] * y + map->m[2]) * kMapW, (map->m[3] * x + map->m[4] * y + map->m[5]) * kMapH);
    };
    auto inside = [](const std::pair<double, double>& p, double edge) { return p.first >= edge && p.first <= kMapW - edge && p.second >= edge && p.second <= kMapH - edge; };

    const bool goal = known && q->located && q->state != QuestState::Done && inside(at(q->x, q->y), 0);
    view_.shown("Repere", goal);
    if (goal) { const auto p = at(q->x, q->y); view_.place("Repere", p.first, p.second); }

    const bool here = known && hero_zone_ == q->zone && inside(at(hero_x_, hero_y_), 0);
    view_.shown("Cap", here);
    if (here) {
        const auto p = at(hero_x_, hero_y_), f = at(hero_x_ + std::cos(hero_yaw_), hero_y_ + std::sin(hero_yaw_));
        view_.place("Cap", p.first, p.second);
        const double turn = std::atan2(f.first - p.first, p.second - f.second) / 6.283185307179586;   // 0 vers le haut de la carte
        view_.value("Cap", turn < 0 ? turn + 1 : turn);
    }

    // Le chemin : des points à pas régulier, jamais plus de kTrail, quelle que soit la distance.
    std::vector<std::pair<double, double>> line;
    if (goal && here && tracked_ == q->id) for (auto& p : trail_) line.push_back(at(p.first, p.second));
    double length = 0;
    for (size_t i = 1; i < line.size(); ++i) length += std::hypot(line[i].first - line[i - 1].first, line[i].second - line[i - 1].second);
    const double step = std::max(9.0, length / (kTrail + 1));
    int used = 0;
    double next = step * 1.6, walked = 0;                     // on laisse respirer la flèche du joueur et le repère
    for (size_t i = 1; i < line.size(); ++i) {
        const double dx = line[i].first - line[i - 1].first, dy = line[i].second - line[i - 1].second, l = std::hypot(dx, dy);
        while (used < kTrail && l > 0 && next <= walked + l && next < length - step * 1.6) {
            const double t = (next - walked) / l;
            const std::pair<double, double> p{line[i - 1].first + dx * t, line[i - 1].second + dy * t};
            const std::string w = Focus::name("Trace", used);
            view_.shown(w, inside(p, 0));
            view_.place(w, p.first, p.second);
            ++used;
            next += step;
        }
        walked += l;
    }
    for (int i = used; i < kTrail; ++i) view_.shown(Focus::name("Trace", i), false);

    view_.shown("Echelle", known);
    if (!known) return;
    static const int kNice[] = {1000, 500, 200, 100, 50, 25, 10, 5, 2, 1};
    const double point = kMapW / map->meters;                  // points de maquette par mètre
    int half = 1;
    for (int n : kNice) if (2 * n * point <= kRuler) { half = n; break; }
    const double w = half * point;
    view_.value("Echelle_Trait", 2 * w / kRuler);
    view_.place("Echelle_Milieu", w, 0);
    view_.place("Echelle_Fin", 2 * w, 0);
    view_.text("Echelle_Milieu_Texte", number(half));
    view_.text("Echelle_Fin_Texte", number(2 * half) + "\u00A0m");
}

bool Journal::feed(const std::string& what, const Json& data) {
    if (what == "quetes" || what == "changement") {
        std::vector<QuestRow> rows(data.items.size());
        for (size_t i = 0; i < rows.size(); ++i) if (!read_quest(data.items[i], rows[i])) return false;
        if (what == "quetes") quests(std::move(rows)); else patch(rows);
    } else if (what == "heros") {
        hero(data["zone"].str(), data["x"].num(), data["y"].num(), data["yaw"].num());
    } else if (what == "chemin") {
        std::vector<std::pair<double, double>> points;
        for (auto& p : data.items) if (p.items.size() == 2) points.push_back({p.items[0].num(), p.items[1].num()});
        trail(std::move(points));
    } else if (what == "suivie") track(data.str());
    else if (what == "montrer") return show(data.str());
    else if (what == "abri") { shelter(data.truthy()); }
    else return false;
    return true;
}

bool read_quest(const Json& row, QuestRow& out) {
    static const char* const tabs[] = {"main", "side", "exploration"};
    static const char* const states[] = {"done", "active", "open", "paused", "refused"};
    int tab = -1, state = -1;
    for (int i = 0; i < 3; ++i) if (row["tab"].str() == tabs[i]) tab = i;
    for (int i = 0; i < 5; ++i) if (row["state"].str() == states[i]) state = i;
    if (tab < 0 || state < 0 || row["id"].str().empty() || row["title"].str().empty()) return false;
    out = QuestRow();
    out.id = row["id"].str(); out.title = row["title"].str(); out.text = row["text"].str(); out.reason = row["reason"].str();
    out.zone = row["zone"].str(); out.npc = row["npc"].str();
    out.tab = QuestTab(tab); out.state = QuestState(state);
    for (auto& s : row["steps"].items) out.steps.push_back({s["text"].str(), int(s["count"].num()), int(s["goal"].num(1)), s["done"].truthy()});
    for (auto& r : row["rewards"].items) out.rewards.push_back({r["item"].str(), int(r["count"].num(1))});
    out.gold = static_cast<long long>(row["gold"].num());
    out.level = int(row["level"].num(1)); out.group = int(row["group"].num(1)); out.order = int(row["order"].num());
    out.risk = row["risk"].truthy(); out.unsure = row["unsure"].truthy();
    const Json& at = row["at"];
    out.located = at.items.size() == 2;
    if (out.located) { out.x = at.items[0].num(); out.y = at.items[1].num(); }
    return true;
}

}  // namespace aelyra::ui
