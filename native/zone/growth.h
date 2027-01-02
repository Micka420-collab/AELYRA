// Ce qu'une personne a appris en faisant ce qu'elle n'avait pas encore fait : ses points, et le niveau qu'ils donnent.
// Tout vient d'experience.json, comme tools/evolution/rules.py et tools/estate/evolution.py ; tests/zone rejoue ici leurs réponses.
// Rien ne redescend : ni tomber, ni changer de zone ne retire un point.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <set>
#include <string>

#include "combat/json.h"

namespace aelyra {

struct Growth {
    struct Tally { int64_t period = INT64_MIN, used = 0; std::set<std::string> ids; };  // jour ou semaine, fois payées, et pour quoi
    int64_t points = 0;
    std::map<std::string, Tally> paid;
    std::set<std::string> deeds;            // « recipe:potion » : une première fois ne se vit qu'une fois
};

class GrowthBook {
public:
    struct Gain { int64_t points = 0, again = 0, limit = 0; bool weekly = false, gap = false, distinct = false; };

    bool load(const Json& data, int level_max, std::string& error) {
        *this = GrowthBook();              // relire les tables dans le même livre ne garde rien des précédentes
        const Json& rules = data["rules"];
        square_ = int64_t(rules["square"].num());
        cap_ = int(rules["cap_level"].num());
        gap_ = int(rules["gap_levels"].num(-1));
        if (square_ < 1 || cap_ < 1 || cap_ > level_max || gap_ < 0) { error = "experience : réglage absent ou incohérent"; return false; }
        for (auto& row : data["gains"].items) {
            Gain g;
            g.points = int64_t(row["points"].num(-1));
            g.again = int64_t(row["again"].num());
            g.weekly = row["per_week"].kind == Json::Number;
            g.limit = int64_t(row[g.weekly ? "per_week" : "per_day"].num());
            g.gap = row["gap"].truthy();
            g.distinct = row["once"].kind == Json::String;
            if (g.points < 0 || g.again < 0 || g.limit < 0 || !gains_.emplace(row["id"].str(), g).second) { error = "experience : gain invalide, " + row["id"].str(); return false; }
        }
        for (const char* kind : {"main", "side", "creature", "recipe"}) if (!gains_.count(kind)) { error = std::string("experience : gain absent, ") + kind; return false; }
        for (auto& row : data["lift"].items) lift_[row["quest_id"].str()] = int64_t(row["points"].num());
        return true;
    }

    bool knows(const std::string& kind) const { return gains_.count(kind) > 0; }
    int cap() const { return cap_; }
    int64_t needed(int level) const { return square_ * (level - 1) * (level - 1); }
    int level_of(int64_t points) const {
        int64_t steps = int64_t(std::sqrt(double(points / square_)));
        while (steps * steps > points / square_) --steps;
        while ((steps + 1) * (steps + 1) <= points / square_) ++steps;
        return int(std::min<int64_t>(cap_, 1 + steps));
    }
    // Au moins ce que demande le niveau que le serveur tient déjà.
    int64_t held(const Growth& g, int level) const { return std::max(g.points, std::min(needed(cap_), needed(level))); }

    // Un fait constaté par le serveur. `against` : niveau de ce qui vient d'être vaincu. Rend le niveau atteint, jamais moins que `level`.
    int earn(Growth& g, int level, const std::string& kind, const std::string& what, int against, double clock) const {
        const bool quest = kind == "main" || kind == "side";
        const auto floor = lift_.find(what);
        const int64_t won = worth(g, level, kind, what, against, clock);
        g.points = std::min(needed(cap_), std::max(held(g, level) + won, quest && floor != lift_.end() ? floor->second : 0));
        return std::max(level, level_of(g.points));
    }

private:
    int64_t square_ = 1;
    int cap_ = 1, gap_ = 0;
    std::map<std::string, Gain> gains_;
    std::map<std::string, int64_t> lift_;   // quête principale -> points que sa fin garantit

    int64_t worth(Growth& g, int level, const std::string& kind, const std::string& what, int against, double clock) const {
        const auto row = gains_.find(kind);
        if (row == gains_.end()) return 0;
        const Gain& gain = row->second;
        // Une créature se recroise toujours ; un raid est aussi un donjon ; un donjon déjà fini en entier ne se raconte plus.
        const bool fresh = kind != "creature" && g.deeds.insert((kind == "raid" ? "dungeon" : kind) + ":" + what).second;
        if (kind == "recited" && g.deeds.count("dungeon:" + what)) return 0;
        if (gain.gap && !fresh && level - against > gap_) return 0;
        const int64_t points = fresh ? gain.points : gain.again;
        if (!gain.limit) return points;
        const int64_t period = int64_t(gain.weekly ? std::floor((clock + 3 * 86400) / 604800) : std::floor(clock / 86400));  // la semaine commence le lundi
        Growth::Tally& t = g.paid[kind];
        if (t.period != period) t = {period, 0, {}};
        if (t.ids.count(what) || (t.used >= gain.limit && !(fresh && gain.gap))) return 0;  // une première victoire compte toujours
        ++t.used;
        if (gain.distinct) t.ids.insert(what);
        return points;
    }
};

}  // namespace aelyra
