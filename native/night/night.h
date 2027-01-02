// La nuit d'AELYRA : quand elle tombe, quelle humeur prend chaque zone, quelles meutes sortent et où elles passent.
//
// Tout est une fonction pure de l'heure du serveur, de la graine du monde et de la zone. Le serveur, les habitants, la carte et
// l'affichage posent la même question et obtiennent la même réponse, sans rien s'envoyer. Aucune valeur n'est écrite ici : elles
// viennent de design/data/night.json. Aucun tirage du combat n'est touché : ce fichier a son propre hachage, qui ne cache rien.
// Jumeau en Python : tools/night/rules.py. Les deux rejouent tests/night/traces.json.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <utility>
#include <vector>

#include "../combat/json.h"
#include "../life/clock.h"

namespace aelyra::night {

using life::Ms;

constexpr int kMost = 3;                                    // niveaux de nuit : 0 le jour, puis une, deux ou trois lunes

enum class Watch { Day, Dusk, First, Heart, Last, Dawn };   // même ordre que « watches » dans night.json
constexpr int kWatches = 6;

// Ce que la nuit change chez une bête. `pause` raccourcit l'attente entre deux attaques ; l'annonce d'un coup ne change jamais.
struct Vigor { double hp = 1, power = 1, pause = 1, senses = 1, loot = 1; };

struct Hour { std::string id, name, line; int from = 0; };
struct Mood { std::string id, name, line; uint64_t weight = 0; int levels[3] = {0, 0, 0}; };   // première veille, cœur, dernière veille
struct Level { Vigor vigor; int packs = 0, beasts = 0; };   // part des meutes dehors, en centièmes, et bêtes par meute
struct Den { double ahead = 0, aside = 0; };                // place d'une bête dans la meute, derrière celle qui la mène

// `pack` : espèces dans l'ordre où elles rejoignent la meute. Vide : la nuit durcit la zone sans y mettre de meute.
struct Wild { std::string id; int most = kMost, always = -1; std::vector<std::string> pack; };

struct Point { double x = 0, y = 0, z = 0; };
struct Step { Point at; double dx = 1, dy = 0; };           // un point de la boucle, et le sens de la marche
struct Way { double start = 0; int turn = 1; };             // d'où part une meute sur sa boucle, et dans quel sens, pour une nuit
constexpr double kStride = 1.5;                             // de quoi lire le sens de la marche : la corde de ce pas-là, devant et derrière

// ---- Hasard : une fonction de ses paramètres, jamais un état. Entiers seulement, donc les mêmes valeurs partout. ----
inline uint64_t mix(uint64_t z) {
    z += 0x9E3779B97F4A7C15ull;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}
inline uint64_t draw(uint64_t seed, int64_t night, const char* what, const std::string& who) {
    uint64_t h = 0xCBF29CE484222325ull;
    for (const char* c = what; *c; ++c) h = (h ^ uint8_t(*c)) * 0x100000001B3ull;
    h *= 0x100000001B3ull;                                  // sépare les deux mots : « ab » + « c » n'est pas « a » + « bc »
    for (char c : who) h = (h ^ uint8_t(c)) * 0x100000001B3ull;
    return mix(mix(h ^ mix(seed)) ^ uint64_t(night));
}

// Un chemin fermé, lu à n'importe quelle distance. Deux points confondus n'y font pas de pas nul.
class Loop {
public:
    Loop() = default;
    explicit Loop(const std::vector<Point>& points) {
        for (auto& p : points) if (points_.empty() || apart(points_.back(), p) > 1e-6) points_.push_back(p);
        while (points_.size() > 1 && apart(points_.back(), points_.front()) <= 1e-6) points_.pop_back();
        double sum = 0;
        if (points_.size() > 1) for (size_t i = 0; i < points_.size(); ++i) reach_.push_back(sum += apart(points_[i], points_[(i + 1) % points_.size()]));
    }
    double length() const { return reach_.empty() ? 0 : reach_.back(); }
    bool empty() const { return points_.empty(); }
    Step at(double metres) const {
        Step out;
        if (points_.empty()) return out;
        if (reach_.empty()) { out.at = points_[0]; return out; }
        metres -= std::floor(metres / length()) * length();
        if (!(metres >= 0 && metres < length())) metres = 0;   // un arrondi peut rendre la longueur elle-même
        const size_t i = size_t(std::upper_bound(reach_.begin(), reach_.end(), metres) - reach_.begin());
        const Point &a = points_[i], &b = points_[(i + 1) % points_.size()];
        const double start = i ? reach_[i - 1] : 0, side = reach_[i] - start, t = (metres - start) / side;
        out.at = {a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t};
        out.dx = (b.x - a.x) / side;
        out.dy = (b.y - a.y) / side;
        return out;
    }

private:
    static double apart(const Point& a, const Point& b) { return std::sqrt((b.x - a.x) * (b.x - a.x) + (b.y - a.y) * (b.y - a.y)); }
    std::vector<Point> points_;
    std::vector<double> reach_;                             // distance parcourue à la fin de chaque côté
};

class Night {
public:
    uint64_t seed = 0;                                      // graine du monde : celle de la carte
    Hour hours[kWatches];
    std::vector<Mood> moods;
    Level levels[kMost + 1];                                // 0 : le jour, où rien ne change
    std::vector<Wild> zones;                                // zones à ciel ouvert où la nuit est dangereuse
    std::vector<std::string> sheltered;                     // zones dangereuses mais couvertes : la nuit n'y entre pas
    std::vector<Den> formation;
    double power_max = 1, loot_max = 1, pace = 0, wait = 0, call = 0, call_after = 0, shy = 0, seen = 0, leash_keep = 0;

    bool read(const Json& j, std::string& error);

    // ---- L'heure
    Watch watch(Ms t) const {
        int at = 0;
        for (int i = 1; i < kWatches; ++i) if (since(t, 0) >= life::floor_mod(hours[i].from - hours[0].from, 24) * life::kHour) at = i;
        return Watch(at);
    }
    const Hour& hour(Ms t) const { return hours[int(watch(t))]; }
    Ms next(Ms t) const {                                   // l'instant où la veille en cours s'achève
        const int after = (int(watch(t)) + 1) % kWatches;
        return t + life::kDay - since(t, after);
    }
    // Une nuit porte le numéro du jour où elle tombe, et le garde après minuit.
    static int64_t night_of(Ms t) { return life::floor_div(t - 12 * life::kHour, life::kDay); }
    Ms nightfall(int64_t night) const { return night * life::kDay + hours[int(Watch::First)].from * life::kHour; }

    // ---- Les zones
    const Wild* wild(const std::string& zone) const {
        for (auto& z : zones) if (z.id == zone) return &z;
        return nullptr;
    }
    int mood(uint64_t world, const std::string& zone, int64_t night) const {
        const Wild* z = wild(zone);
        if (z && z->always >= 0) return z->always;
        uint64_t total = 0;
        for (auto& m : moods) total += m.weight;
        uint64_t pick = draw(world, night, "mood", zone) % total;
        size_t i = 0;
        while (pick >= moods[i].weight) pick -= moods[i++].weight;
        return int(i);
    }
    // Ce qui rôde dans cette zone à cet instant : 0 rien, puis une, deux ou trois lunes. Les joueurs connectés n'y changent rien.
    int prowling(uint64_t world, const std::string& zone, Ms t) const {
        const int part = int(watch(t)) - int(Watch::First);
        const Wild* z = wild(zone);
        if (!z || part < 0 || part > 2) return 0;
        return std::min(z->most, moods[size_t(mood(world, zone, night_of(t)))].levels[part]);
    }
    int prowling(const std::string& zone, Ms t) const { return prowling(seed, zone, t); }

    // ---- Les meutes. Une meute se désigne par sa clé, la même sur la carte et sur le serveur.
    // Rang de chaque meute d'une zone pour cette nuit : les premières sortent d'abord, et restent dehors quand la nuit durcit.
    static std::vector<int> ranks(uint64_t world, int64_t night, const std::vector<std::string>& keys) {
        std::vector<std::pair<uint64_t, size_t>> order;
        for (size_t i = 0; i < keys.size(); ++i) order.emplace_back(draw(world, night, "pack", keys[i]), i);
        std::sort(order.begin(), order.end(), [&](auto& a, auto& b) { return a.first != b.first ? a.first < b.first : keys[a.second] < keys[b.second]; });
        std::vector<int> out(keys.size());
        for (size_t r = 0; r < order.size(); ++r) out[order[r].second] = int(r);
        return out;
    }
    // Dès qu'une zone est dangereuse, une meute au moins y marche : ce que disent les habitants est toujours vrai.
    bool out(int level, int rank, int packs) const { return level > 0 && rank * 100 < packs * levels[level].packs; }
    // Départ et sens de la marche changent chaque nuit.
    static Way way(uint64_t world, int64_t night, const std::string& key, double length) {
        const uint64_t h = draw(world, night, "way", key);
        return {double(h >> 11) * (1.0 / 9007199254740992.0) * length, h & 1 ? 1 : -1};
    }
    // Un point de la file, tant de secondes après la tombée de la nuit : `ahead` mètres devant celle qui mène, et décalé de côté.
    // Chacune lit sa place sur le chemin lui-même : dans un virage la file plie, elle ne coupe pas à travers le mur.
    Step along(const Loop& loop, const Way& w, double seconds, double ahead, double aside) const {
        const double metres = w.start + w.turn * (pace * seconds + ahead);
        Step s = loop.at(metres);
        const Point back = loop.at(metres - kStride).at, front = loop.at(metres + kStride).at;
        const double dx = front.x - back.x, dy = front.y - back.y, run = std::sqrt(dx * dx + dy * dy);
        if (run > 1e-6) { s.dx = dx / run; s.dy = dy / run; }
        s.dx *= w.turn;
        s.dy *= w.turn;
        s.at.x -= s.dy * aside;
        s.at.y += s.dx * aside;
        return s;
    }
    Step pack_at(uint64_t world, int64_t night, const std::string& key, const Loop& loop, double seconds) const { return along(loop, way(world, night, key, loop.length()), seconds, 0, 0); }
    Step station(const Loop& loop, const Way& w, double seconds, size_t den) const {
        const Den& d = formation[den % formation.size()];
        return along(loop, w, seconds, d.ahead, d.aside);
    }
    // Ce que la file prend de large de chaque côté du chemin.
    double breadth() const {
        double out = 0;
        for (auto& d : formation) out = std::max(out, std::fabs(d.aside));
        return out;
    }

    // ---- La force. Le butin d'une variante rare et celui de la nuit se multiplient, sans dépasser celui des plus vieilles bêtes.
    const Vigor& vigor(int level) const { return levels[std::max(0, std::min(level, kMost))].vigor; }
    double loot(double rare, int level) const { return std::max(rare, std::min(loot_max, rare * vigor(level).loot)); }
    // Elle flaire de plus loin, mais jamais si loin que sa laisse la ferait renoncer aussitôt partie.
    double sight(double aggro, double leash, const Vigor& v) const { return std::max(aggro, std::min(aggro * v.senses, leash - leash_keep)); }
    double sight(double aggro, double leash, int level) const { return sight(aggro, leash, vigor(level)); }

private:
    Ms since(Ms t, int i) const { return life::floor_mod(life::clock_of(t) - hours[i].from * life::kHour, life::kDay); }
};

// Lecture stricte. Un nombre absent, infini ou hors de ses bornes est refusé avec son nom : il rendrait la nuit absurde sans rien dire.
inline bool Night::read(const Json& j, std::string& error) {
    error.clear();
    auto refuse = [&](const std::string& where, const std::string& why) { if (error.empty()) error = "night : " + where + " " + why; return false; };
    auto number = [&](const Json& from, const std::string& where, const char* key, double lo, double hi) {
        const Json* v = from.find(key);
        if (v && v->kind == Json::Number && v->number >= lo && v->number <= hi) return v->number;
        char line[80];
        std::snprintf(line, sizeof line, "%s est attendu entre %g et %g", key, lo, hi);
        refuse(where, line);
        return lo;
    };
    auto whole = [&](const Json& from, const std::string& where, const char* key, int lo, int hi) {
        const double v = number(from, where, key, lo, hi);
        if (v != std::floor(v)) refuse(where, std::string(key) + " est attendu entier");
        return int(v);
    };
    auto named = [&](const Json& from, const std::string& where) {
        for (const char* key : {"id", "name", "line"}) if (from[key].str().empty()) refuse(where, std::string(key) + " manque");
    };
    *this = Night();
    if (j["schema_version"].num() != 1) return refuse("schema_version", "inconnu");
    seed = uint64_t(whole(j, "monde,", "world_seed", 1, 2000000000));

    static const char* const order[kWatches] = {"day", "dusk", "first", "heart", "last", "dawn"};
    const auto& watches = j["watches"].items;
    if (watches.size() != size_t(kWatches)) return refuse("watches", "compte six moments");
    for (size_t i = 0; i < watches.size(); ++i) {
        named(watches[i], "moment");
        hours[i] = {watches[i]["id"].str(), watches[i]["name"].str(), watches[i]["line"].str(), whole(watches[i], "moment", "from_h", 0, 23)};
        if (hours[i].id != order[i]) return refuse("watches", "se suivent ainsi : day, dusk, first, heart, last, dawn");
        if (i && life::floor_mod(hours[i].from - hours[0].from, 24) <= life::floor_mod(hours[i - 1].from - hours[0].from, 24)) refuse("watches", "ne se suivent pas dans le temps");
    }
    // Une nuit se compte de midi à midi : elle tombe après midi et s'achève avant.
    if (hours[int(Watch::First)].from <= 12 || hours[int(Watch::Dawn)].from >= 12) refuse("watches", "la nuit tombe après midi et finit avant midi");

    uint64_t total = 0;
    for (auto& m : j["moods"].items) {
        named(m, "humeur");
        Mood mood_row{m["id"].str(), m["name"].str(), m["line"].str(), uint64_t(whole(m, "humeur", "weight", 0, 10000)), {0, 0, 0}};
        const auto& three = m["levels"].items;
        if (three.size() != 3) return refuse("humeur " + mood_row.id, "donne trois niveaux");
        for (size_t i = 0; i < 3; ++i) {
            if (three[i].kind != Json::Number || !(three[i].number >= 0 && three[i].number <= kMost) || three[i].number != std::floor(three[i].number)) return refuse("humeur " + mood_row.id, "a un niveau hors de 0 à 3");
            mood_row.levels[i] = int(three[i].number);
        }
        total += mood_row.weight;
        moods.push_back(mood_row);
    }
    if (!total) return refuse("moods", "aucune humeur ne peut sortir");

    power_max = number(j["fair"], "équité,", "power_max", 1, 10);
    loot_max = number(j["fair"], "équité,", "loot_max", 1, 100);
    const auto& rows = j["levels"].items;
    if (rows.size() != size_t(kMost)) return refuse("levels", "compte trois niveaux");
    for (size_t i = 0; i < rows.size(); ++i) {
        const std::string where = "niveau " + std::to_string(i + 1) + ",";
        Level& l = levels[i + 1];
        l.vigor.hp = number(rows[i], where, "hp", 1, 20);
        l.vigor.power = number(rows[i], where, "power", 1, power_max);
        l.vigor.pause = number(rows[i], where, "pause", .3, 1);
        l.vigor.senses = number(rows[i], where, "senses", 1, 3);
        l.vigor.loot = number(rows[i], where, "loot", 1, loot_max);
        l.packs = whole(rows[i], where, "packs_pct", 1, 100);
        l.beasts = whole(rows[i], where, "beasts", 1, 12);
        const Level& p = levels[i];
        // Une meute sortie ne rentre pas quand la nuit durcit, et aucune bête n'y devient plus faible.
        if (l.vigor.hp < p.vigor.hp || l.vigor.power < p.vigor.power || l.vigor.pause > p.vigor.pause || l.vigor.senses < p.vigor.senses || l.vigor.loot < p.vigor.loot || l.packs < p.packs || l.beasts < p.beasts) refuse(where, "est plus doux que le niveau d'avant");
    }

    const Json& walk = j["pack"];
    pace = number(walk, "meute,", "pace_mps", .1, 10);
    wait = number(walk, "meute,", "wait_m", 1, 100);
    call = number(walk, "meute,", "call_m", 0, 100);
    call_after = number(walk, "meute,", "call_s", 0, 10);
    shy = number(walk, "meute,", "shy_m", 0, 200);
    seen = number(walk, "meute,", "seen_m", shy, 400);          // plus près, elle ne sortirait jamais : on y serait toujours trop près
    leash_keep = number(walk, "meute,", "leash_keep_m", 0, 50);
    for (auto& d : walk["formation_m"].items) {
        if (d.items.size() != 2 || d.items[0].kind != Json::Number || d.items[1].kind != Json::Number || !(std::fabs(d.items[0].number) <= 30 && std::fabs(d.items[1].number) <= 30)) return refuse("formation_m", "donne deux distances par bête");
        formation.push_back({d.items[0].number, d.items[1].number});
    }
    if (formation.size() < size_t(levels[kMost].beasts)) refuse("formation_m", "n'a pas une place par bête");

    for (auto& z : j["zones"].items) {
        Wild w;
        w.id = z["zone_id"].str();
        if (w.id.empty() || wild(w.id)) return refuse("zones", "identifiant vide ou en double");
        if (z.find("most")) w.most = whole(z, w.id + ",", "most", 1, kMost);
        if (const Json* always = z.find("always")) {
            for (size_t i = 0; i < moods.size(); ++i) if (moods[i].id == always->str()) w.always = int(i);
            if (w.always < 0) return refuse(w.id, "demande une humeur inconnue : " + always->str());
        }
        for (auto& c : z["pack"].items) w.pack.push_back(c.str());
        if (!w.pack.empty() && w.pack.size() < size_t(levels[w.most].beasts)) refuse(w.id, "n'a pas assez de bêtes pour sa meute");
        zones.push_back(w);
    }
    if (zones.empty()) return refuse("zones", "est vide");
    for (auto& s : j["sheltered"].items) {
        if (wild(s.str()) || std::count(sheltered.begin(), sheltered.end(), s.str())) return refuse("sheltered", "range deux fois " + s.str());
        sheltered.push_back(s.str());
    }
    return error.empty();
}

}  // namespace aelyra::night
