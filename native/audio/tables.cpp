// Lecture stricte des deux tables du chef : une clé inconnue, un nombre hors de ses bornes ou une pièce absente est refusé, et le
// refus nomme le fichier, le lieu et le champ. Le jeu sans musique vaut mieux qu'un jeu dont la musique se tromperait de lieu.
#include "../world/fields.h"
#include "chef.h"

namespace aelyra::audio {
namespace {

using world::Fields;

constexpr const char* kPartNames[kParts] = {"fond", "vie", "chant", "nuit", "ombre", "tierce"};
constexpr const char* kFightNames[] = {"pouls", "combat", "chant", "peril"};
constexpr const char* kBossNames[] = {"phase1", "phase2", "phase3", "chant"};
constexpr const char* kHeroNames[kHeroes] = {"blade", "axe", "staff", "necromancer", "bow"};

// La place de chaque couche dans les listes ci-dessus ; -1 pour une couche que le chef ne règle pas.
template <size_t N> void assign(Piece& p, const char* const (&names)[N]) {
    for (size_t l = 0; l < p.layers.size(); ++l)
        for (size_t n = 0; n < N; ++n) if (p.layers[l] == names[n]) p.roles[l] = int(n);
}

template <typename T, typename F> int index(const std::vector<T>& all, const std::string& id, F name) {
    for (size_t i = 0; i < all.size(); ++i) if (name(all[i]) == id) return int(i);
    return -1;
}

}  // namespace

int Piece::layer(const std::string& name) const { return index(layers, name, [](const std::string& s) { return s; }); }
int Director::piece(const std::string& id) const { return index(pieces_, id, [](const Piece& p) { return p.id; }); }
int Director::place(const std::string& zone) const { return index(places_, zone, [](const Place& p) { return p.id; }); }
int Director::dungeon(const std::string& id) const { return index(dungeons_, id, [](const Dungeon& d) { return d.id; }); }
int Director::ward(const std::string& creature) const { return index(wards_, creature, [](const Ward& w) { return w.creature; }); }
int Director::news(const std::string& id) const { return index(news_, id, [](const News& n) { return n.id; }); }

bool Director::name(const Json& from, const char* key, const std::string& where, int& out, bool needed, int parts) {
    const Fields f{where, error};
    const Json* j = from.find(key);
    if (!j) return !needed || f.refuse(std::string(key) + " manque");
    out = piece(j->str());
    if (out < 0) return f.refuse(std::string(key) + " : pièce inconnue ou à refaire : " + j->str());
    if (parts > 0 && pieces_[size_t(out)].bar <= 0) return f.refuse(std::string(key) + " : " + j->str() + " doit tourner, avec ses temps et ses mesures");
    for (int role = 0; role < parts; ++role) if (!pieces_[size_t(out)].has(role)) return f.refuse(std::string(key) + " : il manque une couche à " + j->str());
    return true;
}

bool Director::load(const Json& pieces, const Json& rules, const world::Ronde* ronde) {
    *this = Director();
    if (!world::all_finite(pieces, "musiques.json", error) || !world::all_finite(rules, "chef.json", error)) return false;
    if (!load_pieces(pieces) || !load_rules(rules) || !load_places(rules)) return false;
    if (ronde) steps_.emplace_back(*ronde);
    heard_.assign(places_.size(), -kNever);
    crossed_ = met_ = heard_;
    tired_.assign(places_.size() * size_t(r_.weary), -kNever);
    told_.assign(news_.size(), -kNever);
    return true;
}

bool Director::load_pieces(const Json& j) {
    const Fields top{"musiques.json", error};
    double rate = 48000;
    if (!top.only(j, {"schema_version", "note", "echantillons_par_seconde", "marge", "pieces"}) || !top.number(j, "echantillons_par_seconde", 8000, 192000, rate) ||
        !top.whole(j, "marge", 2048, 48000, margin_) || !top.list(j, "pieces", 1, 500)) return false;
    for (const Json& line : j["pieces"].items) {
        Piece p;
        p.id = line["id"].str();
        const Fields f{"musiques.json : " + p.id, error};
        if (p.id.empty() || piece(p.id) >= 0) return f.refuse("identifiant vide ou répété");
        if (!f.only(line, {"id", "genre", "duree_s", "echantillons", "temps", "temps_par_mesure", "coup_s", "couches"}) ||
            !f.word(line, "genre", {"theme", "exploration", "passage", "ville", "combat", "boss", "fete", "choix", "scene", "signal", "ambiance"}, p.genre) ||
            !f.number(line, "duree_s", 0.5, 3600, p.length) || !f.number(line, "coup_s", 0, 3600, p.hit, false)) return false;
        if (line.find("echantillons")) {                 // une boucle : sa durée exacte, pour qu'elle reste juste après mille tours
            double samples = 0, beats = 0, per_bar = 0;
            if (!f.number(line, "echantillons", rate, rate * 3600, samples) || !f.number(line, "temps", 1, 4096, beats) || !f.number(line, "temps_par_mesure", 1, 16, per_bar)) return false;
            p.length = samples / rate;
            p.beat = p.length / beats;
            p.bar = p.beat * per_bar;
        }
        const Json& layers = line["couches"];
        if (layers.kind != Json::Object || layers.fields.empty()) return f.refuse("couches attendues");
        if (layers.fields.size() > size_t(kLayers)) continue;      // une scène animée mène elle-même ses pistes
        for (auto& l : layers.fields) { p.layers.push_back(l.first); p.files.push_back(l.second.str()); }
        for (int& role : p.roles) role = -1;
        if (p.genre == "combat") assign(p, kFightNames);
        else if (p.genre == "boss") assign(p, kBossNames);
        else if (p.genre == "choix") { assign(p, kHeroNames); for (size_t l = 0; l < p.layers.size(); ++l) p.roles[l] = p.layers[l] == "fond" ? kHeroes : p.layers[l] == "tierce" ? kHeroes + 1 : p.roles[l]; }
        else assign(p, kPartNames);
        pieces_.push_back(p);
    }
    return true;
}

bool Director::load_forms(const Json& j) {
    const Fields f{"chef.json : calme", error};
    if (!f.list(j, "formes", 1, 12) || !f.list(j, "arrivee", 0, size_t(kParts))) return false;
    for (const Json& line : j["formes"].items) {
        Form form;
        form.name = line["nom"].str();
        const Fields g{"chef.json : calme, " + form.name, error};
        if (!g.only(line, {"nom", "poids", "couches"}) || !g.whole(line, "poids", 1, 6, form.weight)) return false;
        for (auto& c : line["couches"].fields) {
            const int part = part_of(c.first);
            if (part < 0) return g.refuse("couche inconnue : " + c.first);
            if (!g.range(line["couches"], c.first.c_str(), 0, 8, form.spans[part].from, form.spans[part].to)) return false;
        }
        for (int i = 0; i < form.weight; ++i) r_.bag.push_back(int(r_.forms.size()));
        r_.forms.push_back(form);
    }
    for (const Json& layer : j["arrivee"].items) {
        const int part = part_of(layer.str());
        if (part < 0) return f.refuse("arrivee : couche inconnue : " + layer.str());
        r_.welcome[part] = true;
    }
    return true;
}

int Director::part_of(const std::string& layer) {
    for (int p = 0; p < kParts; ++p) if (layer == kPartNames[p]) return p;
    return -1;
}

bool Director::load_rules(const Json& j) {
    const Fields top{"chef.json", error};
    if (!top.only(j, {"schema_version", "statut", "note", "calme", "nuit", "danger", "passage", "combat", "boss", "cohesion", "choix", "titre", "fete", "signaux", "lieux", "combat_ailleurs", "donjons"})) return false;
    {
        const Json& c = j["calme"];
        const Fields f{"chef.json : calme", error};
        if (!f.only(c, {"note", "tours", "silences", "entre_s", "ouvre_s", "ferme_s", "resout_s", "fin_s", "change_de_lieu_s", "lieu_stable_s", "rejoindre_min_s", "lasse_apres", "lasse_sur_s", "retour_s", "interieur", "arrivee", "formes"}) ||
            !f.whole(c, "tours", 1, 8, r_.rounds) || !f.whole(c, "silences", 1, 8, r_.rests) || !f.number(c, "entre_s", 0.05, 10, r_.enter) || !f.number(c, "ouvre_s", 0.05, 10, r_.open) ||
            !f.number(c, "ferme_s", 0.05, 10, r_.close) || !f.number(c, "resout_s", 0, 5, r_.settle) || !f.number(c, "fin_s", 0.05, 20, r_.fade) || !f.number(c, "change_de_lieu_s", 0.05, 20, r_.move) ||
            !f.number(c, "lieu_stable_s", 0, 30, r_.steady) || !f.number(c, "rejoindre_min_s", 0, 120, r_.join) || !f.whole(c, "lasse_apres", 1, 50, r_.weary) || !f.number(c, "lasse_sur_s", 0, 86400, r_.weary_over) ||
            !f.number(c, "retour_s", 0, 86400, r_.back) || !f.number(c, "interieur", 0, 1, r_.indoors) || !load_forms(c)) return false;
    }
    {
        const Json& n = j["nuit"];
        const Fields f{"chef.json : nuit", error};
        if (!f.only(n, {"note", "commence_h", "pleine_h", "finit_h", "partie_h"}) || !f.number(n, "commence_h", 12, 24, r_.dusk) || !f.number(n, "pleine_h", 12, 24, r_.night) ||
            !f.number(n, "finit_h", 0, 12, r_.dawn) || !f.number(n, "partie_h", 0, 12, r_.day)) return false;
        if (r_.night <= r_.dusk || r_.day <= r_.dawn) return f.refuse("les heures ne se suivent pas");
    }
    {
        const Json& d = j["danger"];
        const Fields f{"chef.json : danger", error};
        if (!f.only(d, {"note", "pres_m", "loin_m", "monte_s", "descend_s", "sans_peur_niveaux", "vie", "chant"}) || !f.number(d, "pres_m", 0, 200, r_.close_m) || !f.number(d, "loin_m", 1, 400, r_.far_m) ||
            !f.number(d, "monte_s", 0.05, 30, r_.fear_up) || !f.number(d, "descend_s", 0.05, 60, r_.fear_down) || !f.number(d, "sans_peur_niveaux", 0, 100, r_.fearless) ||
            !f.number(d, "vie", 0, 1, r_.fear_stir) || !f.number(d, "chant", 0, 1, r_.fear_song)) return false;
        if (r_.far_m <= r_.close_m) return f.refuse("loin_m doit dépasser pres_m");
    }
    {
        const Json& p = j["passage"];
        const Fields f{"chef.json : passage", error};
        if (!f.only(p, {"note", "repos_s", "repos_apres_un_lointain_s", "silence_avant_s", "silence_apres_s", "au_calme_depuis_s", "au_loin_apres_s", "attendre_mieux_s"}) || !f.number(p, "repos_s", 0, 86400, r_.passage_rest) ||
            !f.number(p, "repos_apres_un_lointain_s", 0, 86400, r_.passage_gap) || !f.number(p, "silence_avant_s", 0, 20, r_.hush_before) || !f.number(p, "silence_apres_s", 0, 600, r_.hush_after) || !f.number(p, "au_calme_depuis_s", 0, 600, r_.calm_since) ||
            !f.number(p, "au_loin_apres_s", 0, 3600, r_.far_after) || !f.number(p, "attendre_mieux_s", 0, 7200, r_.better)) return false;
    }
    {
        const Json& c = j["combat"];
        const Fields f{"chef.json : combat", error};
        if (!f.only(c, {"note", "poids", "par_niveau", "moitie", "par_compagnon", "attente_max_s", "calme_tombe_s", "tenue_s", "sortie_s", "reprise_s", "entrees", "silence_apres_s", "pouls", "combat", "chant", "marge", "chant_apres_s", "peril_vie", "peril_passe_vie"}) ||
            !f.row(c["poids"], "poids : trois nombres", {{0, 20}, {0, 20}, {0, 20}}, r_.weight) || !f.number(c, "par_niveau", 0, 1, r_.per_level) || !f.number(c, "moitie", 0.01, 100, r_.half) || !f.number(c, "par_compagnon", 0, 5, r_.per_ally) ||
            !f.number(c, "attente_max_s", 0, 5, r_.wait) || !f.number(c, "calme_tombe_s", 0.05, 10, r_.drop) || !f.number(c, "tenue_s", 0, 30, r_.hold) || !f.number(c, "sortie_s", 0.05, 20, r_.exit) ||
            !f.number(c, "reprise_s", 0, 60, r_.resume) || !f.whole(c, "entrees", 1, 16, r_.doors) || !f.number(c, "silence_apres_s", 0, 300, r_.after_fight) || !f.number(c, "pouls", 0, 1, r_.pulse) ||
            !f.number(c, "combat", 0, 1, r_.fight) || !f.number(c, "chant", 0, 1, r_.song) || !f.number(c, "marge", 0, 0.5, r_.margin) || !f.number(c, "chant_apres_s", 0, 600, r_.song_after) ||
            !f.number(c, "peril_vie", 0, 1, r_.peril) || !f.number(c, "peril_passe_vie", 0, 1, r_.safe)) return false;
        if (r_.safe < r_.peril) return f.refuse("peril_passe_vie doit atteindre peril_vie");
    }
    {
        const Json& b = j["boss"];
        const Fields f{"chef.json : boss", error};
        if (!f.only(b, {"note", "vie_une_phase", "vie_deux_phases", "creux_s", "deja_commence_vie", "chant", "chant_tombe", "cohesion_demi_vie_s", "abandon_s", "sortie_s", "silence_apres_s"}) ||
            !f.pair(b, "vie_une_phase", 0, 1, r_.one_phase[0], r_.one_phase[1]) || !f.number(b, "vie_deux_phases", 0, 1, r_.two_phases) || !f.number(b, "creux_s", 0, 2, r_.dip) || !f.number(b, "deja_commence_vie", 0, 1, r_.late) ||
            !f.number(b, "chant", 0, 1, r_.bond) || !f.number(b, "chant_tombe", 0, 1, r_.unbond) || !f.number(b, "cohesion_demi_vie_s", 0.1, 600, r_.bond_half) || !f.number(b, "abandon_s", 0, 60, r_.give_up) ||
            !f.number(b, "sortie_s", 0.05, 20, r_.boss_exit) || !f.number(b, "silence_apres_s", 0, 300, r_.after_boss)) return false;
    }
    {
        const Json& c = j["choix"];
        const std::string where = "chef.json : choix";
        const Fields f{where, error};
        if (!f.only(c, {"note", "piece", "entree", "halte", "salut", "regard_s", "adieu_s", "pied_s", "pas_s"}) || !name(c, "piece", where, r_.choice) || !name(c, "entree", where, r_.entry) ||
            !f.number(c, "regard_s", 0.05, 5, r_.look) || !f.number(c, "adieu_s", 0.05, 5, r_.farewell) || !f.number(c, "pied_s", 0, 60, r_.tread) || !f.number(c, "pas_s", 1, 60, r_.stride)) return false;
        if (pieces_[size_t(r_.choice)].bar <= 0) return f.refuse("la musique du choix doit tourner");
        for (int h = 0; h < kHeroes; ++h) {
            r_.halts[h] = piece(c["halte"].str() + kHeroNames[h]);
            r_.greets[h] = piece(c["salut"].str() + kHeroNames[h] + "_salut");
            r_.leaves[h] = piece(c["salut"].str() + kHeroNames[h] + "_depart");
            if (r_.halts[h] < 0 || r_.greets[h] < 0 || r_.leaves[h] < 0) return f.refuse(std::string("il manque un son à ") + kHeroNames[h]);
            const Piece& leave = pieces_[size_t(r_.leaves[h])];
            if (leave.layer("appel") != 0 || leave.layer("suite") != 1) return f.refuse(leave.id + " : l'appel, puis la suite");
        }
    }
    {
        const Json& t = j["titre"];
        const std::string where = "chef.json : titre";
        const Fields f{where, error};
        if (!f.only(t, {"note", "piece", "silence_s"}) || !name(t, "piece", where, r_.theme) || !f.number(t, "silence_s", 0, 600, r_.theme_rest)) return false;
    }
    {
        const Json& t = j["fete"];
        const std::string where = "chef.json : fete";
        const Fields f{where, error};
        if (!f.only(t, {"note", "piece", "ordre"}) || !name(t, "piece", where, r_.feast) || !f.list(t, "ordre", 1, size_t(kLayers))) return false;
        if (pieces_[size_t(r_.feast)].bar <= 0) return f.refuse("la musique de la fête doit tourner");
        for (const Json& l : t["ordre"].items) {
            r_.feast_order.push_back(pieces_[size_t(r_.feast)].layer(l.str()));
            if (r_.feast_order.back() < 0) return f.refuse("couche inconnue : " + l.str());
        }
    }
    {
        const Json& g = j["signaux"];
        const Fields f{"chef.json : signaux", error};
        double patience = 4;
        if (!f.only(g, {"note", "ecart_s", "attente_s", "efface", "calage_max_s", "faits"}) || !f.number(g, "ecart_s", 0, 30, r_.shot_gap) || !f.number(g, "attente_s", 0, 60, patience) ||
            !f.number(g, "efface", 0, 1, r_.duck) || !f.number(g, "calage_max_s", 0, 5, r_.snap) || !f.list(g, "faits", 0, 64)) return false;
        for (const Json& line : g["faits"].items) {
            News n;
            n.id = line["fait"].str();
            n.patience = patience;
            const std::string where = "chef.json : signaux, " + n.id;
            const Fields h{where, error};
            if (n.id.empty() || news(n.id) >= 0) return h.refuse("fait vide ou répété");
            if (!h.only(line, {"fait", "piece", "rang", "en_combat", "attend_s"}) || !name(line, "piece", where, n.piece) || !h.whole(line, "rang", 0, 20, n.rank) ||
                !h.flag(line, "en_combat", n.in_fight) || !h.number(line, "attend_s", 0, 120, n.patience, false)) return false;
            news_.push_back(n);
        }
        const Fields c{"chef.json : cohesion", error};
        for (auto& b : j["cohesion"].fields) {
            News n;
            n.id = b.first;
            if (news(n.id) >= 0) return c.refuse("fait répété : " + n.id);
            if (!c.value(b.second, b.first, 0, 1, n.bond)) return false;
            news_.push_back(n);
        }
    }
    return true;
}

bool Director::load_places(const Json& j) {
    const Fields top{"chef.json", error};
    if (!top.list(j, "lieux", 0, 200) || !top.list(j, "donjons", 0, 50) || !name(j, "combat_ailleurs", "chef.json", r_.elsewhere, true, 4)) return false;
    for (const Json& line : j["lieux"].items) {
        Place p;
        p.id = line["zone"].str();
        const std::string where = "chef.json : " + p.id;
        const Fields f{where, error};
        if (p.id.empty() || place(p.id) >= 0) return f.refuse("zone vide ou répétée");
        if (!f.only(line, {"zone", "calme", "combat", "passage"}) || !name(line, "calme", where, p.calm) || !name(line, "combat", where, p.fight, false, 4)) return false;
        if (pieces_[size_t(p.calm)].bar <= 0 || pieces_[size_t(p.calm)].layer("fond") < 0) return f.refuse("calme : une boucle avec un fond est attendue");
        for (double& g : p.distant) g = 1;
        if (const Json* t = line.find("passage")) {
            std::string when;
            if (!f.only(*t, {"piece", "instant", "pres_m", "loin_m", "au_loin"}) || !name(*t, "piece", where, p.passage) || !f.word(*t, "instant", {"au_plus_pres", "arret"}, when) ||
                !f.number(*t, "pres_m", 1, 20000, p.near) || !f.number(*t, "loin_m", 1, 20000, p.far, false)) return false;
            p.halt = when == "arret";
            for (auto& g : (*t)["au_loin"].fields) {
                const int l = pieces_[size_t(p.passage)].layer(g.first);
                if (l < 0) return f.refuse("au_loin : couche inconnue : " + g.first);
                if (!f.value(g.second, g.first, 0, 1, p.distant[l])) return false;
            }
        }
        places_.push_back(p);
    }
    for (const Json& line : j["donjons"].items) {
        Dungeon d;
        d.id = line["donjon"].str();
        const std::string where = "chef.json : " + d.id;
        const Fields f{where, error};
        if (d.id.empty() || dungeon(d.id) >= 0) return f.refuse("donjon vide ou répété");
        if (!f.only(line, {"donjon", "entree", "combat", "gardiens"}) || !name(line, "entree", where, d.entry, false) || !name(line, "combat", where, d.fight, false, 4) || !f.list(line, "gardiens", 0, 12)) return false;
        for (const Json& g : line["gardiens"].items) {
            Ward w;
            w.creature = g["creature"].str();
            const std::string here = where + ", " + w.creature;
            const Fields h{here, error};
            if (w.creature.empty() || ward(w.creature) >= 0) return h.refuse("gardien vide ou répété");
            if (!h.only(g, {"creature", "boucle", "leve", "mue", "fin"}) || !name(g, "boucle", here, w.loop, true, 4) || !name(g, "leve", here, w.rise, false) || !name(g, "mue", here, w.turn, false) || !name(g, "fin", here, w.fall, false)) return false;
            wards_.push_back(w);
        }
        dungeons_.push_back(d);
    }
    return true;
}

}  // namespace aelyra::audio
