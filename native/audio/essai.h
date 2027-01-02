// Ce que les essais du son partagent : les contrôles, les tables du jeu, un joueur simulé, et les parties écrites.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <string>

#include "../life/clock.h"
#include "chef.h"

namespace aelyra::audio {

using world::clamp;
using world::dabs;
using world::dmax;
using world::dmin;

constexpr double kNan = std::numeric_limits<double>::quiet_NaN(), kInf = std::numeric_limits<double>::infinity();
constexpr double kBeat = 1.0 / 30;             // trente battements par seconde

inline int g_checks = 0, g_failed = 0;
inline const char* g_about = "";
inline thread_local long long g_asked = 0;     // la mémoire demandée par ce fil : aucune pendant le jeu
inline void check(bool ok, const char* what, double value = 0) {
    ++g_checks;
    if (!ok && ++g_failed <= 40) std::printf("RATÉ : %s, %s (%.6f)\n", g_about, what, value);
}

inline bool slurp(const std::string& path, Json& out) {
    std::string text;
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) { std::printf("%s ne s'ouvre pas\n", path.c_str()); return false; }
    char buffer[65536];
    for (size_t n; (n = std::fread(buffer, 1, sizeof buffer, f)) > 0;) text.append(buffer, n);
    std::fclose(f);
    if (!JsonReader::parse(text, out)) { std::printf("%s n'est pas du JSON\n", path.c_str()); return false; }
    return true;
}

struct Data {
    Json pieces, rules;
    world::Ronde ronde;
    bool load(const std::string& root) {
        Json ronde_table, zones;
        if (!slurp(root + "/audio/musiques.json", pieces) || !slurp(root + "/audio/chef.json", rules) || !slurp(root + "/data/world/ronde.json", ronde_table) || !slurp(root + "/data/zones.json", zones)) return false;
        if (!ronde.load(ronde_table, zones)) { std::printf("%s\n", ronde.error.c_str()); return false; }
        return true;
    }
};

inline double hour_at(double now) { return double(life::clock_of(life::Ms(now * 1000))) / double(life::kHour); }

// Un joueur et son chef. Chaque battement passe par les mêmes contrôles, quel que soit l'essai.
struct Player {
    const Data& data;
    Director chef;
    Situation s;
    Score before;
    double both = 0, twice = 0;                // depuis quand deux musiques, ou deux gestes, sonnent ensemble
    bool fixed_hour = false;
    double ticked = 0;
    double beat = kBeat;                       // les longues parties battent dix fois par seconde

    Player(const Data& d, double now, const char* zone = nullptr) : data(d) {
        if (!chef.load(d.pieces, d.rules, &d.ronde)) { check(false, chef.error.c_str()); std::exit(1); }
        s.now = now;
        s.level = 10;
        if (zone) s.place = chef.place(zone);
    }
    const Piece& piece(const Voice& v) const { return chef.pieces()[size_t(v.piece)]; }
    double gain(int deck, const char* layer) const {
        const Voice& v = chef.score().decks[deck];
        const int l = v.piece < 0 ? -1 : piece(v).layer(layer);
        return l < 0 ? 0 : double(v.gain[l]);
    }
    double loud(int deck) const {
        const Voice& v = chef.score().decks[deck];
        double top = 0;
        if (v.piece >= 0 && s.now >= v.from) for (float g : v.gain) top = dmax(top, double(g));
        return top;
    }
    double loud() const { double top = 0; for (int d = 0; d < kDecks; ++d) top = dmax(top, loud(d)); return top; }

    const Score& step(double dt = 0) {
        if (dt <= 0) dt = beat;
        before = chef.score();
        const bool jumped = dabs(s.now - ticked) > 1;
        ticked = s.now += dt;
        if (!fixed_hour) s.hour = hour_at(s.now);
        const Score& score = chef.tick(s);
        for (int d = 0; d < kDecks; ++d) {
            const Voice& v = score.decks[d];
            check(v.piece >= -1 && v.piece < int(chef.pieces().size()), "une pièce qui n'existe pas", v.piece);
            for (int l = 0; l < kLayers; ++l) {
                const double g = double(v.gain[l]);
                check(g >= 0 && g <= 1, "gain hors de 0 à 1", g);
                if (v.piece < 0 || l >= int(piece(v).layers.size())) check(v.piece >= 0 || g == 0, "une platine vide qui sonne", g);
                if (d == kPlace && s.stage == Stage::World && v.serial == before.decks[d].serial && !jumped && s.now < v.until)
                    check(dabs(g - double(before.decks[d].gain[l])) <= 4 * dt + 0.02, "le calme saute", g - double(before.decks[d].gain[l]));
            }
        }
        both = loud(kPlace) > 0.35 && loud(kFight) > 0.35 ? both + dt : 0;
        twice = loud(kGestureA) > 0.35 && loud(kGestureB) > 0.35 ? twice + dt : 0;
        check(both < 2, "le calme et le combat jouent ensemble", both);
        check(twice < 1.2, "deux gestes jouent ensemble", twice);
        return score;
    }
    template <typename F> void run(double seconds, F each) { for (double end = s.now + seconds; s.now < end;) { step(); each(); } }
    void run(double seconds) { run(seconds, [] {}); }
    void foe(double distance, bool fighting, int level = 10, Rank rank = Rank::Common) { s.foes[s.foes_seen++] = {distance, level, rank, fighting}; }
};

// Une situation qui change au hasard ; `mad` : et des nombres que le jeu ne devrait jamais donner.
inline void stir(Player& p, world::Rng& rng, bool mad) {
    const Data& d = p.data;
    Situation& s = p.s;
    constexpr int places = 3, news = 23;
    if (rng.u() < 0.002) s.stage = rng.u() < 0.85 ? Stage::World : Stage(rng.below(6));
    if (rng.u() < 0.003) s.place = int(rng.below(uint32_t(places + 1))) - 1;
    if (rng.u() < 0.002) s.dungeon = rng.u() < 0.3 ? 0 : -1;
    // Un seul tirage par instruction : l'ordre des arguments d'un appel dépend du compilateur.
    if (rng.u() < 0.01) {
        s.foes_seen = 0;
        for (uint32_t i = rng.below(5); i > 0; --i) {
            const double far = rng.range(2, 60);
            const bool fighting = rng.u() < 0.5;
            const int level = int(rng.below(20));
            p.foe(far, fighting, level, Rank(rng.below(3)));
        }
    }
    if (rng.u() < 0.003) {
        s.guard.ward = rng.u() < 0.5 ? 0 : -1;
        s.guard.phase = 1 + int(rng.below(3));
        s.guard.phases = 1 + int(rng.below(3));
        s.guard.life = rng.u();
        s.guard.fighting = rng.u() < 0.6;
        s.guard.down = rng.u() < 0.2;
    }
    if (rng.u() < 0.02) { s.life = rng.u(); s.allies = int(rng.below(6)); s.closeness = rng.u(); }
    if (rng.u() < 0.01) { s.indoors = rng.u() < 0.3; s.dead = rng.u() < 0.1; s.third = rng.u() < 0.2; }
    if (rng.u() < 0.02) { s.watched = int(rng.below(6)) - 1; s.greeted += rng.u() < 0.3; s.entry = rng.u() < 0.5; s.leaving = rng.u() < 0.1; }
    if (rng.u() < 0.004) { s.x = d.ronde.orea.x + rng.range(-1500, 1500); s.y = d.ronde.orea.y + rng.range(-1500, 1500); }
    if (rng.u() < 0.01) p.chef.tell(int(rng.below(uint32_t(news + 3))) - 1);
    if (mad && rng.u() < 0.01) {
        const double odd[] = {kNan, kInf, -kInf, -1e300, 1e300, 0};
        double* const fields[] = {&s.x, &s.y, &s.life, &s.closeness, &s.zero, &s.guard.life, &s.foes[0].distance};
        *fields[rng.below(7)] = odd[rng.below(6)];
        s.place = int(rng.next() % 40) - 20;
        s.guard.ward = int(rng.next() % 9) - 4;
        s.foes_seen = int(rng.next() % 99) - 40;
        s.guard.phase = int(rng.next() % 2000000000u) - 1000000000;
        s.guard.phases = int(rng.next() % 9) - 4;
        s.allies = int(rng.next() % 2000000000u) - 1000000000;
        s.level = int(rng.next() % 2000000000u) - 1000000000;
    }
}

constexpr double kStart = 1798848000;           // un 1er janvier, le début d'une nuit du monde réel

// Une partie : des changements datés, lus dans un fichier de tools/audio/parties. Rien n'y dit quoi jouer.
struct Party {
    const Data& data;
    Json script;
    Player p;
    double start = 0, length = 0;
    size_t next = 0;

    explicit Party(const Data& d) : data(d), p(d, kStart) {}
    bool load(const char* path) {
        if (!slurp(path, script)) return false;
        start = p.s.now = p.ticked = script["depart"].num(kStart);
        length = script["duree"].num(60);
        p.fixed_hour = script.find("heure") != nullptr;
        p.s.hour = script["heure"].num(12);
        return true;
    }
    // Un battement de plus ; non quand la partie est finie.
    bool step() {
        Situation& s = p.s;
        if (s.now >= start + length) return false;
        for (; next < script["faits"].items.size() && script["faits"].items[next]["t"].num() <= s.now - start; ++next)
            for (auto& f : script["faits"].items[next].fields) {
                const Json& v = f.second;
                if (f.first == "zone") s.place = p.chef.place(v.str());
                if (f.first == "donjon") s.dungeon = p.chef.dungeon(v.str());
                if (f.first == "x") s.x = data.ronde.orea.x + v.num();
                if (f.first == "y") s.y = data.ronde.orea.y + v.num();
                if (f.first == "heure") s.hour = v.num();
                if (f.first == "vie") s.life = v.num();
                if (f.first == "allies") s.allies = int(v.num());
                if (f.first == "dedans") s.indoors = v.truthy();
                if (f.first == "fait") p.chef.tell(p.chef.news(v.str()));
                if (f.first == "ennemis") {          // [[distance, au combat, rang], …]
                    s.foes_seen = 0;
                    for (const Json& q : v.items) p.foe(q.items[0].num(), q.items[1].truthy(), s.level, Rank(int(q.items[2].num())));
                }
                if (f.first == "gardien") s.guard = {p.chef.ward(v["creature"].str()), int(v["phase"].num(1)), int(v["phases"].num(1)), v["vie"].num(1), v["combat"].truthy(), v["abattu"].truthy()};
            }
        p.step();
        return true;
    }
};

// essai_platines.cpp : les preuves du mélangeur, et une partie entière écrite en sons bruts.
void mixes(const Data& d);
int record(const Data& d, const char* party, const char* sound, const char* tapes);

}  // namespace aelyra::audio
