// Une nuit entière sur la vraie carte d'Oréa, tenue par le vrai serveur de zone. La carte se génère, world.json se relit comme le serveur
// le recevra, et les bêtes marchent sur le vrai sol, entre les vrais murs.
//
//     orea_night design/data tables.json joueurs.json            les promesses de la nuit, pour les contrôles
//     orea_night design/data tables.json joueurs.json mesure     les tableaux de docs/production/NUIT.md
//
// `python -m tools.night.orea` prépare les deux fichiers et lance le programme. Les joueurs sont artificiels : ils suivent un sentier et se
// battent comme quelqu'un de moyen. Leurs chiffres comparent la nuit au jour, ils ne prédisent pas ce que vivra une vraie personne.
#include <fstream>
#include <sstream>
#include <thread>

#include "stage.h"

namespace {

std::string read_all(const char* path) { std::ifstream file(path, std::ios::binary); std::stringstream all; all << file.rdbuf(); return all.str(); }

// Répartit des parties entre les cœurs de la machine ; l'ordre des résultats ne dépend pas de celui des calculs.
template <class T, class F>
std::vector<T> spread(size_t count, F play) {
    std::vector<T> out(count);
    std::vector<std::thread> crew;
    const size_t cores = std::max(1u, std::thread::hardware_concurrency());
    for (size_t c = 0; c < cores; ++c) crew.emplace_back([&, c] { for (size_t i = c; i < count; i += cores) out[i] = play(i); });
    for (auto& one : crew) one.join();
    return out;
}

// ---------------------------------------------------------------- les scènes

// Où poster le guetteur d'une meute : assez près pour la tenir éveillée, assez loin pour n'empêcher aucune sortie, la sienne ou celle d'à côté.
Spot post(const Spot& pack, const std::vector<Spot>& packs) {
    Spot best = pack;
    double room = -1;
    for (double r : {58.0, 75.0, 95.0}) for (int k = 0; k < 16; ++k) {
        const Spot p{pack.x + r * std::cos(k * .3927), pack.y + r * std::sin(k * .3927), pack.z};
        double here = 1e9;
        for (auto& l : packs) here = std::min(here, flat(p, l));
        if (here > room + 1) { room = here; best = p; }
    }
    return best;
}

// Toute la nuit, sur toute la carte. Un guetteur par meute les garde éveillées ; des passants marchent sur les grandes routes et
// d'autres attendent aux haltes, aux portes et aux arches. Chaque bête doit être là où la carte l'annonce, et personne n'est touché.
std::string whole_night(const Orea& o, const Ground& g, int64_t night, double from, double until) {
    const night::Night& law = o.lib.nights;
    Stage t(o, g, o.hour(night, from));
    struct Scout { Id id; const Camp* pack; night::Loop loop; night::Way way; };
    std::vector<Scout> scouts;
    for (auto& c : o.wilds) if (c.prowls()) {
        const night::Loop loop(c.loop);
        scouts.push_back({0, &c, loop, night::Night::way(law.seed, night, c.key, loop.length())});
    }
    const auto lead = [&](const Scout& s) { const night::Point p = law.along(s.loop, s.way, double(t.realm.clock() - law.nightfall(night)) / 1000, 0, 0).at; return Spot{p.x, p.y, p.z}; };
    std::vector<Spot> leads;
    for (auto& s : scouts) leads.push_back(lead(s));
    for (auto& s : scouts) s.id = t.ghost("guetteur_" + s.pack->key, post(lead(s), leads));
    // Les passants.
    struct Passer { Id id; Line line; double s, turn; };
    std::vector<Passer> walkers;
    std::vector<Id> people;
    for (auto& p : o.world.paths) if (p.main) for (bool back : {false, true}) {
        const Line line(p.pts, back);
        const double s = line.length() * (back ? .3 : .6);
        walkers.push_back({t.join(("marcheur_" + p.id + (back ? "_retour" : "")).c_str(), "blade", "Kwang", line.on(s), true), line, s, 1});
        people.push_back(walkers.back().id);
    }
    const auto wait_at = [&](const std::string& name, aw::V2 p) { people.push_back(t.join(name.c_str(), "bow", "Kwang", g.stand({p.x, p.y, o.world.height(p.x, p.y)}), true)); };
    for (auto& p : o.world.places) wait_at("halte_" + p.id, p.p);
    for (auto& d : o.world.doors) wait_at("porte_" + d.id, d.p);
    for (auto& a : o.world.arches) { wait_at("arche_" + a.id + "_a", a.a); wait_at("arche_" + a.id + "_b", a.b); }
    for (auto& gate : o.world.gates) wait_at("seuil_" + gate.id, gate.a);

    std::map<Id, Spot> last;
    std::map<std::string, double> out_since;
    std::set<std::string> walked;
    std::set<int> moons;
    double slack = 0, metres = 0, late = 0;
    size_t most = 0;
    const int steps = int((until - from) * 60 / kDt);
    for (int n = 0; n < steps; ++n) {
        if (n % 20 == 0) {
            for (size_t i = 0; i < scouts.size(); ++i) leads[i] = lead(scouts[i]);
            for (size_t i = 0; i < scouts.size(); ++i) t.realm.steer(scouts[i].id, post(leads[i], leads), 1, 0, 0, 0);
        }
        for (auto& w : walkers) {
            w.s += w.turn * o.world.recipe.walk_speed * kDt;
            if (w.s > w.line.length() || w.s < 0) w.turn = -w.turn;
            const Spot to = w.line.on(w.s), at = t.realm.body(w.id)->at;
            t.realm.steer(w.id, {to.x, to.y, g.floor(to.x, to.y, to.z + .3)}, to.x - at.x, to.y - at.y, (to.x - at.x) / kDt, (to.y - at.y) / kDt);
        }
        t.play();
        if (n % 20) continue;
        // Une fois par seconde : chaque bête que la carte annonce est là, à sa place, et il n'y en a pas d'autre.
        std::map<std::string, std::vector<Spot>> here;
        for (auto& b : t.realm.bodies()) if (t.of_pack(b.first) && t.realm.unit(b.first)) {
            here[t.key(b.first)].push_back(b.second.at);
            if (last.count(b.first)) metres += flat(last[b.first], b.second.at);
            last[b.first] = b.second.at;
        }
        std::map<std::string, std::vector<aw::Prowler>> due;
        for (auto& p : o.world.prowlers(t.realm.clock())) { due[o.world.packs[size_t(p.pack)].id].push_back(p); moons.insert(p.moons); }
        size_t all = 0;
        for (auto& row : due) {
            if (!out_since.count(row.first + std::to_string(row.second.size()))) out_since[row.first + std::to_string(row.second.size())] = t.realm.now();
            const double since = t.realm.now() - out_since[row.first + std::to_string(row.second.size())];
            const std::vector<Spot>& pack = here[row.first];
            all += pack.size();
            if (pack.size() < row.second.size()) { late = std::max(late, since); check(since < 6, row.first + " : " + std::to_string(pack.size()) + " bêtes au lieu de " + std::to_string(row.second.size()) + " après " + std::to_string(since) + " s"); continue; }
            walked.insert(row.first);
            for (auto& p : row.second) {
                double off = 1e9;
                for (auto& at : pack) off = std::min(off, flat(at, {p.step.at.x, p.step.at.y, 0}));
                slack = std::max(slack, off);
                check(off < 3, row.first + " : une bête à " + std::to_string(off) + " m de sa place, " + std::to_string(since) + " s après sa sortie");
            }
        }
        most = std::max(most, all);
        if (t.realm.watch() == night::Watch::Day) check(all == 0 && here.empty(), "une meute dehors en plein jour");
        for (Id id : people) {
            const Unit* u = t.realm.unit(id);
            check(u && u->alive && u->hp == u->hp_max && !t.realm.fighting(id), t.realm.hero(id)->record->key + " est attaqué là où l'on doit être tranquille");
        }
    }
    check(!t.count("call") && !t.count("return") && !t.count("damage") && !t.count("death"), "personne ne s'est battu, et aucune bête ne s'est perdue : " + std::to_string(t.count("call")) + " cris, " + std::to_string(t.count("return")) + " retours");
    char line[240];
    std::snprintf(line, sizeof line, "nuit %lld : %zu meutes ont marché %.1f km, %zu bêtes à la fois au plus, jamais à plus de %.1f m de leur place, complètes en moins de %.0f s ; %zu passants tranquilles",
                  static_cast<long long>(night), walked.size(), metres / 1000, most, slack, late + 1, people.size());
    return line;
}

// Chaque meute fait le tour complet de son chemin, dans un sens puis dans l'autre : aucune bête ne bute, ne tombe ni ne décroche.
void tours(const Orea& o, const Ground& g) {
    chapter = "tour complet";
    const night::Night& law = o.lib.nights;
    std::vector<const Camp*> packs;
    for (auto& c : o.wilds) if (c.prowls()) packs.push_back(&c);
    const std::vector<double> worst = spread<double>(2 * packs.size(), [&](size_t i) {
        const night::Loop loop(packs[i / 2]->loop);
        const night::Way way{0, i % 2 ? 1 : -1};
        double off = 0;
        for (size_t den = 0; den < law.formation.size(); ++den) {
            const auto place = [&](double t) { const night::Point p = law.station(loop, way, t, den).at; return Spot{p.x, p.y, p.z}; };
            Spot at = g.stand(place(0));
            int lean = 1;
            for (double t = 0; t < loop.length() / law.pace + 5; t += .1) {
                const Spot to = place(t);
                const double left = flat(at, to);
                if (left > 1e-6) at = g.stride(at, (to.x - at.x) / left, (to.y - at.y) / left, std::min(left, 4.0) * .1, lean);
                off = std::max(off, left);
            }
        }
        return off;
    });
    for (size_t i = 0; i < worst.size(); ++i) check(worst[i] < 3, packs[i / 2]->key + (i % 2 ? ", dans un sens" : ", dans l'autre sens") + " : une bête décroche de " + std::to_string(worst[i]) + " m");
    std::printf("%zu chemins parcourus en entier dans les deux sens, jamais à plus de %.1f m de sa place\n", packs.size(), *std::max_element(worst.begin(), worst.end()));
}

// Une carte abîmée n'entre pas à moitié.
void refusals(const Orea& o) {
    chapter = "carte refusée";
    const auto number = [](double v) { Json j; j.kind = Json::Number; j.number = v; return j; };
    const auto text = [](const std::string& v) { Json j; j.kind = Json::String; j.text = v; return j; };
    std::vector<Camp> out;
    std::string error;
    const auto refuse = [&](const char* what, const char* why, const std::function<void(Json&)>& spoil, const std::string& zone = "") {
        Json bad = o.map;
        spoil(bad);
        out.assign(1, Camp());
        error.clear();
        check(!read_wilds(bad, o.lib, zone, out, error) && out.empty(), std::string(what) + " est entrée");
        check(error.find(why) != std::string::npos, std::string(what) + " : « " + error + " » ne dit pas « " + why + " »");
    };
    const auto camp = [](Json& j, size_t i) -> Json& { return j.find("camps")->items[i]; };
    const auto pack = [](Json& j, size_t i) -> Json& { return j.find("night")->find("packs")->items[i]; };
    refuse("une carte d'une autre graine", "graine", [&](Json& j) { j.set("seed", text("814")); });
    refuse("une carte sans graine", "graine", [&](Json& j) { j.set("seed", Json()); });
    refuse("une zone qui n'existe pas", "zone inconnue", [](Json&) {}, "nulle_part");
    refuse("un camp sans niveau", "niveau", [&](Json& j) { camp(j, 0).set("level", Json()); });
    refuse("un camp de niveau zéro", "niveau", [&](Json& j) { camp(j, 3).set("level", number(0)); });
    refuse("une meute trop forte pour les règles", "niveau", [&](Json& j) { pack(j, 2).set("level", number(o.lib.reference.rules.level_max + 1)); });
    refuse("un camp posé deux fois", "posé deux fois", [&](Json& j) { Json& list = *j.find("camps"); list.items.push_back(list.items[5]); });
    refuse("une meute au nom d'un camp", "posé deux fois", [&](Json& j) { pack(j, 0).set("id", camp(j, 0)["id"]); });
    refuse("une espèce inconnue", "espèce", [&](Json& j) { camp(j, 1).find("beasts")->items[0].items[0] = number(1e9); });
    refuse("une espèce négative", "espèce", [&](Json& j) { camp(j, 1).find("beasts")->items[0].items[0] = number(-1); });
    refuse("une espèce sans numéro", "espèce", [&](Json& j) { camp(j, 1).find("beasts")->items[0].items[0] = text("0"); });
    refuse("un camp vide", "camp vide", [&](Json& j) { camp(j, 4).find("beasts")->items.clear(); });
    refuse("un camp sans rayon", "", [&](Json& j) { camp(j, 4).set("r", Json()); });
    refuse("un camp sans place", "", [&](Json& j) { camp(j, 4).set("p", Json()); });
    refuse("un camp dans une zone inconnue", "", [&](Json& j) { camp(j, 4).set("zone", text("nulle_part")); });
    refuse("une meute sans chemin", "sans chemin", [&](Json& j) { pack(j, 0).find("loop")->items.clear(); });
    refuse("un chemin troué", "", [&](Json& j) { pack(j, 0).find("loop")->items[3].items.pop_back(); });
    refuse("une meute dans une ville", "", [&](Json& j) { pack(j, 0).set("zone", text(o.zone({o.world.places[0].p.x, o.world.places[0].p.y, 0})->id)); });
    // Une zone à la fois : les mêmes bêtes que sur la carte entière, et aucune d'ailleurs.
    size_t sum = 0;
    for (auto& z : o.lib.zones) {
        check(read_wilds(o.map, o.lib, z.first, out, error), z.first + " : " + error);
        for (auto& c : out) check(c.zone == z.first, c.key + " appartient à " + c.zone);
        sum += out.size();
    }
    check(sum == o.wilds.size() && sum == o.world.camps.size() + o.world.packs.size(), "des camps se perdent entre les zones");
}

// ---------------------------------------------------------------- quand sort une meute

// Le premier instant, à partir d'une nuit donnée, où cette meute est dehors avec tant de lunes. `f` choisit l'heure, de 0 à 1.
life::Ms when(const Orea& o, const Camp& pack, int moons, double f, int64_t from = kToday) {
    for (int64_t night = from; night < from + 400; ++night) for (int k = 0; k < 8; ++k) {
        const life::Ms t = o.hour(night, 21 + std::fmod(7.6 * f + .95 * k, 7.6));
        if (o.lib.nights.prowling(pack.zone, t) != moons) continue;
        for (auto& p : o.world.prowlers(t)) if (o.world.packs[size_t(p.pack)].id == pack.key) return t;
    }
    return 0;
}
// Sa marche de cette nuit-là : où elle passe, et où elle va passer.
struct March {
    const night::Night& law;
    night::Loop loop;
    night::Way way;
    life::Ms fall;
    March(const Orea& o, const Camp& pack, life::Ms at) : law(o.lib.nights), loop(pack.loop), way(night::Night::way(law.seed, night::Night::night_of(at), pack.key, loop.length())), fall(law.nightfall(night::Night::night_of(at))) {}
    Spot ahead(life::Ms now, double metres) const { const night::Point p = law.along(loop, way, double(now - fall) / 1000, metres, 0).at; return {p.x, p.y, p.z}; }
    // Le premier point de son chemin, devant elle, à cette distance à vol d'oiseau : beaucoup de chemins reviennent sur eux-mêmes.
    Spot across(life::Ms now, double away) const {
        const Spot here = ahead(now, 0);
        Spot best = here;
        for (double m = away; m < loop.length() && flat(best, here) < away; m += 3) if (const Spot p = ahead(now, m); flat(p, here) > flat(best, here)) best = p;
        return best;
    }
};
// Un regard au loin réveille les meutes ; elles sortent sans que personne ne les voie apparaître.
void rouse(Stage& t, const std::vector<March>& marches) {
    std::vector<Spot> leads;
    std::vector<Id> eyes;
    for (auto& m : marches) leads.push_back(m.ahead(t.realm.clock(), 0));
    for (size_t i = 0; i < marches.size(); ++i) eyes.push_back(t.ghost("guetteur_" + std::to_string(i), post(leads[i], leads)));
    for (int n = 0; n < 50; ++n) t.play();
    for (Id id : eyes) t.realm.leave(id);
}

const std::vector<std::vector<std::string>> kParties = {{}, {"blade", "staff"}, {"blade", "staff", "bow"}, {"blade", "axe", "staff", "bow"}};
std::vector<std::string> team(size_t size, uint32_t seed) { static const char* const all[] = {"blade", "axe", "staff", "necromancer", "bow"}; return size > 1 ? kParties[size - 1] : std::vector<std::string>{all[seed % 5]}; }

// Quelqu'un attire une meute et court vers l'abri le plus proche. Elle ne le suit jamais dedans, et elle retrouve ensuite son chemin.
void runaways(const Orea& o, const Ground& g) {
    chapter = "fuite vers un abri";
    struct Flight { const Camp* pack = nullptr; life::Ms at = 0; double away = 0; Spot from, to; };
    const auto entry = [](const Flight& f) { const double k = 30 / f.away; return Spot{f.from.x + k * (f.to.x - f.from.x), f.from.y + k * (f.to.y - f.from.y), f.from.z}; };
    std::vector<const Camp*> packs;
    for (auto& c : o.wilds) if (c.prowls()) packs.push_back(&c);
    const std::vector<std::vector<Flight>> plans = spread<std::vector<Flight>>(packs.size(), [&](size_t i) {
        const Camp& pack = *packs[i];
        int most = 3;
        while (most && !when(o, pack, most, .5)) --most;
        const life::Ms base = when(o, pack, most, .5);
        const March march(o, pack, base);
        std::vector<Flight> ways;                                               // d'où qu'elle passe cette nuit-là, l'abri le plus proche
        for (life::Ms at = base + 8000; at < base + 400000 && o.lib.nights.prowling(pack.zone, at) == most; at += 4000) {
            const Spot from = march.ahead(at, 0);
            for (int k = 0; k < 24; ++k) for (double r = 10; r < 400; r += 5) {
                const Spot to{from.x + r * std::cos(k * .2618), from.y + r * std::sin(k * .2618), from.z};
                if (o.safe(to)) { ways.push_back({&pack, at, r, from, to}); break; }
            }
        }
        std::stable_sort(ways.begin(), ways.end(), [](auto& a, auto& b) { return a.away < b.away; });
        // Il va tout droit, vers les bêtes puis vers l'abri : il ne faut ni falaise ni eau en travers.
        const auto walks = [&](const Spot& from, const Spot& to) {
            Spot at = g.stand(from);
            int lean = 1;
            for (double left = flat(from, to) * 1.3; left > 0 && flat(at, to) > 3; left -= .25) { const double d = flat(at, to); at = g.stride(at, (to.x - at.x) / d, (to.y - at.y) / d, .25, lean); }
            return flat(at, to) <= 3;
        };
        std::vector<Flight> kept;                                               // trois fois par meute, à une demi-minute d'écart au moins
        for (auto& way : ways) {
            const bool fresh = std::none_of(kept.begin(), kept.end(), [&](auto& k) { return std::abs(double(k.at - way.at)) < 30000; });
            if (fresh && walks(entry(way), way.from) && walks(way.from, way.to)) kept.push_back(way);
            if (kept.size() == 3) break;
        }
        return kept;
    });
    std::vector<Flight> all;
    size_t sheltered = 0;
    for (auto& plan : plans) { sheltered += !plan.empty(); all.insert(all.end(), plan.begin(), plan.end()); }
    check(sheltered >= 12, "trop peu de meutes ont un abri à portée de course : " + std::to_string(sheltered));
    struct End { double tightest = 1e9, back = -1; bool seen = false, sheltered = false; };
    const std::vector<End> ends = spread<End>(all.size(), [&](size_t i) {
        End out;
        const Flight& flight = all[i];
        const Camp& pack = *flight.pack;
        const March march(o, pack, flight.at);
        Stage t(o, g, flight.at - 8000);
        rouse(t, {march});
        const auto lookout = [&] { const Spot lead = march.ahead(t.realm.clock(), 0); return post(lead, {lead}); };
        const Id witness = t.ghost("témoin", lookout());                           // la garde éveillée quand le fuyard est loin
        const Id runner = t.join("fuyard", "blade", "Kwang", g.stand(entry(flight)), true);
        raw(t, runner).hp = raw(t, runner).hp_max = 1e9;                        // il court jusqu'au bout : c'est la meute que l'on essaie
        double reached = 0;
        for (int n = 0; n < 2400 && out.back < 0; ++n) {
            const Body& me = *t.realm.body(runner);
            out.seen = out.seen || t.count("call") > 0;
            if (!out.sheltered && out.seen && o.safe(me.at)) { out.sheltered = true; reached = t.realm.now(); }
            Spot goal = flight.to;
            if (!out.seen) { const Id beast = t.closest(pack.key, me.at); goal = beast ? t.realm.body(beast)->at : flight.from; }
            t.carry(me, t.realm.unit(runner), goal.x - me.at.x, goal.y - me.at.y, out.sheltered && flat(goal, me.at) < 1 ? 0 : t.realm.pace(runner) * kDt, 0, 0);
            t.realm.steer(witness, lookout(), 1, 0, 0, 0);
            t.play();
            size_t home = 0, up = 0;
            for (auto& b : t.realm.bodies()) if (t.key(b.first) == pack.key) {
                ++up;
                home += t.realm.beast(b.first)->life == Life::Up && !t.realm.unit(b.first)->focus && flat(b.second.at, t.realm.beast(b.first)->home) < 2;
                if (n % 5 == 0 && out.seen) for (double r = 0; r < out.tightest; r += 1) for (int k = 0; k < 16; ++k) if (o.safe({b.second.at.x + r * std::cos(k * .3927), b.second.at.y + r * std::sin(k * .3927), 0})) out.tightest = std::min(out.tightest, r);
            }
            // Plus aucune bête dehors : c'est bon si la veille n'en veut plus, et un défaut si la meute devrait marcher.
            const auto due = [&] { const auto out_now = t.realm.packs(); return std::any_of(out_now.begin(), out_now.end(), [&](auto& p) { return p.key == pack.key; }); };
            if (out.sheltered && (up ? home == up : !due())) out.back = t.realm.now() - reached;
        }
        return out;
    });
    double tightest = 1e9, longest = 0;
    for (size_t i = 0; i < ends.size(); ++i) {
        check(ends[i].seen, all[i].pack->key + " n'a pas vu le fuyard");
        check(ends[i].sheltered, all[i].pack->key + " : le fuyard n'atteint pas son abri, à " + std::to_string(all[i].away) + " m");
        check(ends[i].back >= 0, all[i].pack->key + " ne retrouve pas son chemin après la fuite");
        tightest = std::min(tightest, ends[i].tightest);
        longest = std::max(longest, ends[i].back);
    }
    std::printf("%zu fuites vers un abri, devant les %zu meutes qui en ont un à moins de 400 m : elles s'arrêtent à %.0f m de sa limite ou plus tôt, et ont repris leur chemin en %.0f s au plus\n", ends.size(), sheltered, tightest, longest);
}

// ---------------------------------------------------------------- les mesures

// Par où s'en aller : droit à l'opposé de ces bêtes, ou dans la direction la plus proche où le terrain laisse courir jusqu'à 70 m d'elles.
Spot way_out(const Ground& g, const Spot& from, const Spot& den) {
    const double away = std::max(.1, flat(from, den)), ux = (from.x - den.x) / away, uy = (from.y - den.y) / away;
    Spot best = from;
    for (int k = 0; k < 31 && flat(best, den) < 69; ++k) {
        const double turn = .2 * ((k + 1) / 2) * (k % 2 ? 1 : -1), c = std::cos(turn), s = std::sin(turn);
        Spot p = from;
        int lean = 1;
        for (int n = 0; n < 260 && flat(p, den) < 70; ++n) p = g.stride(p, ux * c - uy * s, ux * s + uy * c, .3, lean);
        if (flat(p, den) > flat(best, den) + 3) best = p;
    }
    return best;
}

// Un groupe va trouver des bêtes chez elles et se bat jusqu'au bout. `moons` à zéro : un camp, en plein jour. Avec `grit`, il s'enfuit dès
// que l'un d'eux n'a plus que cette part de sa vie ; il est sauvé quand plus rien ne le poursuit depuis trois secondes.
struct Bout { bool played = false, won = false, ended = false, missing = false, ran = false, safe = false; double seconds = 0, biggest = 0; int fallen = 0; std::string blow = {}; };
Bout assault(const Orea& o, const Ground& g, const Camp& camp, int moons, size_t size, uint32_t seed, double grit = -1) {
    Bout out;
    Rng dice(seed * 7919 + 1);
    dice.next();
    const double f = dice.next();
    const int64_t night = kToday + seed % 97;
    const life::Ms at = moons ? when(o, camp, moons, f, night) : night * life::kDay + life::Ms((8 + 8 * f) * double(life::kHour));
    if (!at) return out;
    out.played = true;
    Stage t(o, g, at, seed);
    Spot door;
    if (moons) {
        const March march(o, camp, at);
        rouse(t, {march});
        door = march.across(t.realm.clock(), 45);
        out.missing = !t.closest(camp.key, door);
    } else {
        // D'où l'on arrive au camp en marchant tout droit, ou presque.
        const Spot heart = g.stand({camp.x, camp.y, camp.z});
        for (int k = 0; k < 16; ++k) {
            const double turn = f * 6.2832 + k * .3927;
            const Spot start = g.stand({camp.x + (camp.radius + 35) * std::cos(turn), camp.y + (camp.radius + 35) * std::sin(turn), o.world.height(camp.x + (camp.radius + 35) * std::cos(turn), camp.y + (camp.radius + 35) * std::sin(turn))});
            Spot p = start;
            int lean = 1;
            for (int n = 0; n < 400 && flat(p, heart) > camp.radius; ++n) p = g.stride(p, (heart.x - p.x) / flat(p, heart), (heart.y - p.y) / flat(p, heart), .3, lean);
            if (flat(p, heart) <= camp.radius) { door = start; break; }
            if (k == 15) { out.played = false; return out; }
        }
    }
    Party party(t, "chasseur", team(size, seed), camp.level, door, seed);
    const double start = t.realm.now();
    double quiet = 0;
    Spot exit;
    while (!out.won && !out.safe && t.realm.now() - start < 240 && party.standing()) {
        std::vector<Id> foes = party.foes();
        if (!out.ran && !foes.empty() && party.health() <= grit) { out.ran = true; exit = way_out(g, party.middle(), t.realm.beast(foes[0])->home); }
        if (out.ran) {
            party.run(exit, foes);
            t.play();
            quiet = foes.empty() ? quiet + kDt : 0;
            out.safe = quiet > 3;
            continue;
        }
        // Une bête paisible ne vient pas : c'est au groupe de porter le premier coup.
        const Id prey = foes.empty() ? t.closest(camp.key, party.middle()) : 0;
        if (prey && t.realm.unit(prey) && flat(t.realm.body(prey)->at, party.middle()) < 8) foes.push_back(prey);
        if (!foes.empty()) party.fight(foes);
        else party.walk(prey ? t.realm.body(prey)->at : Spot{camp.x, camp.y, camp.z}, .5);
        t.play();
        out.won = moons ? t.last("pack") && t.last("pack")->what == camp.key : t.count("death") && !t.closest(camp.key, party.middle());
    }
    out.seconds = t.realm.now() - start;
    out.fallen = int(party.all.size() - party.standing());
    out.ended = out.won || !party.standing();
    for (auto& n : t.seen) if (n.kind == "damage") if (const Unit* u = t.realm.unit(n.who); u && u->role == Role::Player && n.amount / u->hp_max > out.biggest) {
        out.biggest = n.amount / u->hp_max;
        out.blow = n.what + " sur " + t.realm.hero(n.who)->record->class_id;
    }
    return out;
}

double middle_of(std::vector<double> v, double part = .5) { if (v.empty()) return 0; std::sort(v.begin(), v.end()); return v[std::min(v.size() - 1, size_t(part * double(v.size())))]; }

void assaults(const Orea& o, const Ground& g, int rounds) {
    chapter = "bêtes attaquées chez elles";
    int open[2] = {0, 0}, total = 0;                                            // contre des camps, contre des meutes
    std::printf("\n| bêtes attaquées chez elles | seul | à deux | à trois | plus gros coup |\n|---|---|---|---|---|\n");
    for (int moons = 0; moons <= 3; ++moons) {
        static const char* const names[] = {"de jour, un camp", "une lune, une meute de 4", "deux lunes, une meute de 5", "trois lunes, une meute de 6"};
        std::vector<const Camp*> prey;
        for (auto& c : o.wilds) if (moons ? c.prowls() : !c.prowls() && o.lib.nights.wild(c.zone)) prey.push_back(&c);
        std::string line = std::string("| ") + names[moons];
        double biggest = 0;
        for (size_t size = 1; size <= 3; ++size) {
            const std::vector<Bout> all = spread<Bout>(prey.size() * size_t(rounds), [&](size_t i) { return assault(o, g, *prey[i % prey.size()], moons, size, uint32_t(i + 1)); });
            int played = 0, won = 0;
            std::vector<double> took;
            for (size_t i = 0; i < all.size(); ++i) {
                const Bout& b = all[i];
                check(!b.missing, prey[i % prey.size()]->key + " n'est pas sortie");
                total += b.played;
                open[moons > 0] += b.played && !b.ended;
                played += b.ended;
                won += b.won;
                if (b.won) took.push_back(b.seconds);
                biggest = std::max(biggest, b.biggest);
            }
            char cell[80];
            std::snprintf(cell, sizeof cell, " | %.0f %%, %.0f s", played ? 100.0 * won / played : 0, middle_of(took));
            line += cell;
        }
        std::printf("%s | %.0f %% |\n", line.c_str(), 100 * biggest);
        std::fflush(stdout);
    }
    std::printf("%d combats sur %d n'ont pas fini en quatre minutes et ne comptent pas, %d contre des camps et %d contre des meutes : un mur entre la bête et un joueur artificiel, qui ne sait pas en faire le tour.\n", open[0] + open[1], total, open[0], open[1]);
}

// S'enfuir doit rester possible : quelle part des groupes s'en sort tout entière, selon le moment où ils se mettent à courir.
struct Escape { int ran = 0, safe = 0; double share() const { return ran ? 100.0 * safe / ran : 0; } };
Escape escape(const Orea& o, const Ground& g, int moons, size_t size, double grit, int rounds) {
    std::vector<const Camp*> prey;
    for (auto& c : o.wilds) if (c.prowls()) prey.push_back(&c);
    Escape out;
    for (auto& b : spread<Bout>(prey.size() * size_t(rounds), [&](size_t i) { return assault(o, g, *prey[i % prey.size()], moons, size, uint32_t(i + 1), grit); })) {
        out.ran += b.ran;
        out.safe += b.safe && !b.fallen;
    }
    return out;
}

void escapes(const Orea& o, const Ground& g, int rounds) {
    std::printf("\n| on s'enfuit | deux lunes, seul | deux lunes, à deux | trois lunes, seul | trois lunes, à deux |\n|---|---|---|---|---|\n");
    for (const double grit : {1.0, .7, .5, .3}) {
        if (grit < 1) std::printf("| à %.0f %% de sa vie", 100 * grit); else std::printf("| au premier cri");
        for (int moons = 2; moons <= 3; ++moons) for (size_t size = 1; size <= 2; ++size) { const Escape e = escape(o, g, moons, size, grit, rounds); std::printf(" | %.0f %% de %d", e.share(), e.ran); }
        std::printf(" |\n");
        std::fflush(stdout);
    }
}

// La promesse : qui court au premier cri s'en sort, même seul et même la pire nuit.
void way_out_stays_open(const Orea& o, const Ground& g) {
    chapter = "fuite";
    const Escape e = escape(o, g, 3, 1, 1, 1);
    check(e.ran > 30 && e.share() >= 90, "au premier cri, seul : " + std::to_string(e.safe) + " sauvés sur " + std::to_string(e.ran));
    std::printf("trois lunes, seul, %d départs en courant au premier cri : %.0f %% s'en sortent\n", e.ran, e.share());
}

// Quelqu'un suit un sentier à travers une zone dangereuse. Distrait, il ne s'arrête que pour se battre. Prudent, il regarde : il laisse
// passer une meute qu'il voit venir, recule si elle approche, et repart une minute plus tard quoi qu'il arrive.
struct Trail { Line line; std::string id, zone; int level = 1; };
struct Trip { bool arrived = false; int packs = 0, camps = 0, fallen = 0; double seconds = 0, waited = 0; };
Trip travel(const Orea& o, const Ground& g, const Trail& trail, life::Ms at, size_t size, bool careful, uint32_t seed) {
    Trip out;
    Stage t(o, g, at, seed);
    Party party(t, "marcheur", team(size, seed), trail.level, trail.line.on(0), seed);
    double s = 0, patience = 60, rest = 0, lost = 0;
    int way = 1;
    bool off = false;
    std::set<std::string> met;
    for (int n = 0; n < 24000 && party.standing() && s < trail.line.length(); ++n) {
        const std::vector<Id> foes = party.foes();
        if (!foes.empty()) {
            for (Id id : foes) if (met.insert(t.key(id)).second) ++(t.of_pack(id) ? out.packs : out.camps);
            party.fight(foes);
            off = true;
            rest = 40;
            lost = 15;
        } else if (off) {
            // Après un combat : reprendre son souffle, puis le sentier, là où il passe au plus près.
            if (rest > 0 && party.health() < .8) { rest -= kDt; party.walk(party.middle(), 1e9); }
            else {
                if (lost == 15) { const double was = s; for (double d = std::max(0.0, was - 80); d < was + 80; d += 2) if (flat(trail.line.on(d), party.middle()) < flat(trail.line.on(s), party.middle())) s = d; }
                lost -= kDt;
                off = !party.walk(trail.line.on(s), 1.5) && lost > 0;
            }
        } else {
            if (careful && n % 10 == 0) {
                const int was = way;
                way = 1;
                const Spot me = trail.line.on(s);
                for (auto& b : t.realm.bodies()) {
                    const double d = flat(me, b.second.at);
                    if (!t.of_pack(b.first) || d > o.lib.nights.seen || !t.realm.unit(b.first) || !g.clear({me.x, me.y, me.z}, b.second.at)) continue;
                    if (d < 40 && flat(trail.line.on(s - 4), b.second.at) > d) way = -1;
                    else for (double m = 0; m <= 45 && way > 0; m += 5) if (flat(trail.line.on(s + m), b.second.at) < 38) way = 0;
                }
                if (way < 1) patience -= .5; else if (was < 1) patience = std::max(patience, 20.0);
                if (patience <= 0) { way = 1; patience -= .5; if (patience < -15) patience = 60; }
            }
            if (way < 1) out.waited += kDt;
            s = std::max(0.0, s + way * t.realm.pace(party.all[0].id) * kDt);
            double back = 0;
            for (auto& f : party.all) if (party.stands(f)) {
                const Spot to = trail.line.on(s - back), was = party.at(f);
                back += 1.2;
                t.realm.steer(f.id, {to.x, to.y, g.floor(to.x, to.y, to.z + .5)}, to.x - was.x, to.y - was.y, (to.x - was.x) / kDt, (to.y - was.y) / kDt);
            }
        }
        t.play();
        out.seconds += kDt;
    }
    out.arrived = s >= trail.line.length() && party.standing();
    out.fallen = int(party.all.size() - party.standing());
    return out;
}

// Ce que risque un sentier : la part de sa longueur d'où la pire bête de l'endroit, la pire nuit, flaire quelqu'un.
void exposure(const Orea& o) {
    std::map<std::string, std::pair<double, double>> shares;
    for (auto& path : o.world.paths) if (!path.main) for (size_t i = 1; i < path.pts.size(); ++i) {
        const aw::V3 &a = path.pts[i - 1], &b = path.pts[i];
        const Spot p{(a.x + b.x) / 2, (a.y + b.y) / 2, 0};
        const aw::Zone* zone = o.zone(p);
        if (!zone || !o.lib.nights.wild(zone->id)) continue;
        const double metres = std::hypot(b.x - a.x, b.y - a.y);
        bool smelled = false;
        for (auto& pack : o.world.packs) {
            const double scent = o.world.recipe.prowls[size_t(pack.zone)].sight;
            for (size_t k = 0; k < pack.loop.size() && !smelled; ++k) {
                const aw::V3 &c = pack.loop[k], &d = pack.loop[(k + 1) % pack.loop.size()];
                const double wx = d.x - c.x, wy = d.y - c.y, t = std::max(0.0, std::min(1.0, ((p.x - c.x) * wx + (p.y - c.y) * wy) / std::max(1e-9, wx * wx + wy * wy)));
                smelled = std::hypot(c.x + wx * t - p.x, c.y + wy * t - p.y) <= scent;
            }
        }
        shares[zone->id].first += metres * smelled;
        shares[zone->id].second += metres;
    }
    std::printf("\npart des sentiers à portée de flair :");
    for (auto& row : shares) std::printf(" %s %.0f %%", row.first.c_str(), 100 * row.second.first / row.second.second);
    std::printf("\n");
}

void trips(const Orea& o, const Ground& g, int rounds) {
    chapter = "sentiers";
    exposure(o);
    std::vector<Trail> trails;
    for (auto& p : o.world.paths) if (!p.main) for (bool back : {false, true}) {
        Trail trail{Line(p.pts, back), p.id, "", 0};
        for (auto& q : p.pts) {
            const int z = o.world.recipe.zone_index(o.zone({q.x, q.y, q.z})->id), level = o.world.level_at({q.x, q.y}, z);
            const std::string& zone = o.world.recipe.zones[size_t(z)].id;
            if (level > trail.level && std::any_of(o.wilds.begin(), o.wilds.end(), [&](auto& c) { return c.prowls() && c.zone == zone; })) { trail.level = level; trail.zone = zone; }
        }
        if (trail.level) trails.push_back(trail);
    }
    std::printf("\n| sur un sentier | croise une meute | croise un camp | arrive, seul | arrive, à deux | arrive, à trois | attente |\n|---|---|---|---|---|---|---|\n");
    // Une zone où l'on chasse toutes les nuits a ses propres lignes : mêlée aux autres, elle fausserait la comparaison entre les nuits.
    struct Row { const char* name; bool always; int mood; bool careful; };
    for (const Row& row : {Row{"de jour", false, -1, false}, {"nuit calme, sans regarder", false, 0, false}, {"nuit calme, en regardant devant soi", false, 0, true}, {"nuit ordinaire, sans regarder", false, 1, false},
                           {"nuit ordinaire, en regardant devant soi", false, 1, true}, {"nuit de chasse, sans regarder", false, 2, false}, {"nuit de chasse, en regardant devant soi", false, 2, true},
                           {"zone toujours en chasse, de jour", true, -1, false}, {"la même, la nuit, sans regarder", true, 2, false}, {"la même, la nuit, en regardant devant soi", true, 2, true}}) {
        std::vector<const Trail*> roads;
        for (auto& trail : trails) if ((o.lib.nights.wild(trail.zone)->always >= 0) == row.always) roads.push_back(&trail);
        double arrived[3] = {0, 0, 0}, packs = 0, camps = 0, played = 0, waited = 0;
        for (size_t size = 1; size <= 3; ++size) {
            const std::vector<Trip> all = spread<Trip>(roads.size() * size_t(rounds), [&](size_t i) {
                const Trail& trail = *roads[i % roads.size()];
                Rng dice(uint32_t(i) * 7919 + 1);
                dice.next();
                const double f = dice.next(), lasts = trail.line.length() / 4 / 60;
                int64_t night = kToday + int64_t(i % 89);
                if (row.mood < 0) return travel(o, g, trail, night * life::kDay + life::Ms((7 + 6 * f) * double(life::kHour)), size, row.careful, uint32_t(i + 1));
                while (o.lib.nights.mood(o.lib.nights.seed, trail.zone, night) != row.mood) ++night;
                return travel(o, g, trail, o.hour(night, 21 + f * std::max(0.0, 8 - lasts)), size, row.careful, uint32_t(i + 1));
            });
            for (auto& trip : all) { arrived[size - 1] += trip.arrived; packs += trip.packs > 0; camps += trip.camps > 0; waited += trip.waited; }
            played += double(all.size());
            arrived[size - 1] /= double(std::max<size_t>(1, all.size()));
        }
        std::printf("| %s (%.0f) | %.0f %% | %.0f %% | %.0f %% | %.0f %% | %.0f %% | %.0f s |\n", row.name, played, 100 * packs / played, 100 * camps / played, 100 * arrived[0], 100 * arrived[1], 100 * arrived[2], waited / played);
        std::fflush(stdout);
    }
}

// Cent personnes contre toutes les meutes de la zone qui en a le plus, la pire nuit. Seul le pas du serveur est compté.
void crowd(const Orea& o, const Ground& g, int people, double minutes) {
    chapter = "foule";
    std::map<std::string, std::vector<const Camp*>> by_zone;
    for (auto& c : o.wilds) if (c.prowls()) by_zone[c.zone].push_back(&c);
    const auto most = std::max_element(by_zone.begin(), by_zone.end(), [](auto& a, auto& b) { return a.second.size() < b.second.size(); });
    const std::vector<const Camp*>& packs = most->second;
    const life::Ms at = when(o, *packs[0], 3, .3);
    Stage t(o, g, at);
    std::vector<March> marches;
    for (auto* p : packs) marches.emplace_back(o, *p, at);
    rouse(t, marches);
    struct Band { Party party; size_t prey; };
    std::vector<Band> bands;
    for (int i = 0; i < people / 4; ++i) { const size_t prey = size_t(i) % packs.size(); bands.push_back({Party(t, "bande_" + std::to_string(i), team(4, 0), packs[prey]->level, marches[prey].ahead(t.realm.clock(), 30 + 12.0 * double(size_t(i) / packs.size())), uint32_t(i + 1)), prey}); }
    std::vector<double> cost, heavy;                               // tous les pas, et ceux où dix groupes ou plus se battent
    size_t beasts = 0, fighting = 0;
    for (int n = 0; n < int(minutes * 60 / kDt); ++n) {
        size_t busy = 0;
        for (auto& b : bands) {
            const std::vector<Id> foes = b.party.foes();
            busy += !foes.empty();
            if (!foes.empty()) { b.party.fight(foes); continue; }
            if (!b.party.standing()) continue;
            Id prey = t.closest(packs[b.prey]->key, b.party.middle());
            for (size_t k = 0; !prey && k < packs.size(); ++k) { b.prey = (b.prey + 1) % packs.size(); prey = t.closest(packs[b.prey]->key, b.party.middle()); }
            if (prey) b.party.walk(t.realm.body(prey)->at, 1);
        }
        t.play(&cost);
        if (busy >= 10) heavy.push_back(cost.back());
        size_t up = 0;
        for (auto& b : t.realm.bodies()) up += b.second.kin == Kin::Beast && t.realm.unit(b.first);
        beasts = std::max(beasts, up);
        fighting = std::max(fighting, busy);
    }
    std::printf("\n%d personnes et %zu bêtes dans %s, trois lunes, jusqu'à %zu groupes au combat en même temps : tant que dix groupes se battent (%.0f s), un pas de serveur prend %.2f ms en général, %.2f ms au pire centième, %.2f ms au plus ; il en a 50\n",
                people, beasts, most->first.c_str(), fighting, double(heavy.size()) * kDt, middle_of(heavy), middle_of(heavy, .99), *std::max_element(cost.begin(), cost.end()));
    check(heavy.size() > 100, "la foule ne s'est pas vraiment battue");
    std::printf("la conduite des corps sur le terrain, que fera Unreal, a pris ici %.2f ms par pas\n", 1000 * t.host_s / double(cost.size()));
    check(middle_of(heavy, .95) < 35, "le pas du serveur dépasse 35 ms plus d'une fois sur vingt");
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) return 2;
    const double start = stopwatch();
    auto orea = std::make_unique<Orea>();
    std::string error;
    Json bundle;
    if (!JsonReader::parse(read_all(argv[2]), bundle) || !JsonReader::parse(read_all(argv[3]), orea->heroes)) { std::printf("fichiers illisibles\n"); return 2; }
    if (!orea->lib.load(read_tables(argv[1]), error)) { std::printf("données refusées : %s\n", error.c_str()); return 2; }
    if (!orea->world.begin(bundle, 0)) { std::printf("carte refusée : %s\n", orea->world.error.c_str()); return 2; }
    for (int i = 0; i + 1 < orea->world.stage_count(); ++i) orea->world.run_stage(i);   // les preuves de la carte ont leurs propres essais
    if (!JsonReader::parse(aw::describe(orea->world), orea->map) || !read_wilds(orea->map, orea->lib, "", orea->wilds, error)) { std::printf("carte illisible : %s\n", error.c_str()); return 2; }
    const Ground ground(orea->world);
    std::printf("carte prête : %zu camps et meutes, en %.1f s\n", orea->wilds.size(), stopwatch() - start);
    const std::string mode = argc > 4 ? argv[4] : "";
    const int rounds = argc > 5 ? std::atoi(argv[5]) : 1;
    if (mode == "assauts" || mode == "mesure") assaults(*orea, ground, rounds);
    if (mode == "fuites" || mode == "mesure") escapes(*orea, ground, rounds);
    if (mode == "sentiers" || mode == "mesure") trips(*orea, ground, rounds);
    if (mode == "foule" || mode == "mesure") crowd(*orea, ground, 100, 2);
    if (mode.empty()) {
        refusals(*orea);
        runaways(*orea, ground);
        way_out_stays_open(*orea, ground);
        tours(*orea, ground);
        // Les prochaines nuits les plus peuplées, jusqu'à ce que chaque meute de la carte ait marché au moins une fois.
        chapter = "nuit entière";
        std::vector<int64_t> nights;
        std::set<int> waiting;
        for (size_t i = 0; i < orea->world.packs.size(); ++i) waiting.insert(int(i));
        while (!waiting.empty()) {
            int64_t best = kToday;
            size_t most = 0;
            for (int64_t night = kToday; night < kToday + 60; ++night) {
                std::set<int> fresh;
                for (auto& q : orea->world.prowlers(orea->hour(night, 24))) if (waiting.count(q.pack)) fresh.insert(q.pack);
                if (fresh.size() > most) { most = fresh.size(); best = night; }
            }
            if (!most) { check(false, std::to_string(waiting.size()) + " meutes ne sortent jamais en soixante nuits"); break; }
            nights.push_back(best);
            for (auto& q : orea->world.prowlers(orea->hour(best, 24))) waiting.erase(q.pack);
        }
        for (auto& line : spread<std::string>(nights.size(), [&](size_t i) { return whole_night(*orea, ground, nights[i], 20.5, 30.2); })) std::printf("%s\n", line.c_str());
    }
    std::printf("\n%.0f s de calcul\n", stopwatch() - start);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    return 0;
}
