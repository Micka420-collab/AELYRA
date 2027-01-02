// Ce que la carte pose de vivant : les camps du jour et les meutes de la nuit, lus dans world.json comme le serveur les reçoit.
#pragma once
#include <cmath>

#include "zone/library.h"

namespace aelyra {

// Tout ou rien. Une carte tirée d'une autre graine, une espèce inconnue ou un chemin abîmé ne laisse rien entrer, et `error` dit
// pourquoi : une moitié de nuit se remarquerait bien plus tard, et personne ne saurait d'où elle vient. `zone` vide : toute la carte.
inline bool read_wilds(const Json& world, const Library& library, const std::string& zone, std::vector<Camp>& out, std::string& error) {
    out.clear();
    const auto fail = [&](const std::string& why) { error = "Carte : " + why; out.clear(); return false; };
    const auto number = [](const Json& list, size_t at) { return at < list.items.size() && list.items[at].kind == Json::Number ? list.items[at].number : HUGE_VAL; };
    const std::string seed = std::to_string(library.nights.seed);
    if (world["seed"].str() != seed) return fail("graine « " + world["seed"].str() + " » au lieu de " + seed + " : ses habitants et sa nuit ne seraient pas les mêmes");
    if (!zone.empty() && !library.zones.count(zone)) return fail("zone inconnue, " + zone);
    const auto enter = [&](Camp& camp, const Json& row) {
        camp.key = row["id"].str();
        camp.zone = row["zone"].str();
        const double level = row["level"].num(-1);
        if (!(level >= 1 && level <= library.reference.rules.level_max)) return fail(camp.key + ", niveau absent ou invalide");
        camp.level = int(level);
        for (auto& c : out) if (c.key == camp.key) return fail(camp.key + ", posé deux fois");
        if (!library.valid(camp, error)) return fail(error);
        out.push_back(camp);
        return true;
    };
    const std::vector<Json>& species = world["species"].items;
    for (const Json& row : world["camps"].items) {
        if (!zone.empty() && row["zone"].str() != zone) continue;
        Camp camp;
        camp.x = number(row["p"], 0);
        camp.y = number(row["p"], 1);
        camp.radius = row["r"].num(-1);
        for (const Json& beast : row["beasts"].items) {
            const double kind = number(beast, 0);
            if (!(kind >= 0 && kind < double(species.size()))) return fail(row["id"].str() + ", espèce inconnue");
            camp.members.push_back(species[size_t(kind)]["id"].str());
            camp.z += number(beast, 3) / double(row["beasts"].items.size());
        }
        if (camp.members.empty()) return fail(row["id"].str() + ", camp vide");
        if (!enter(camp, row)) return false;
    }
    for (const Json& row : world["night"]["packs"].items) {
        if (!zone.empty() && row["zone"].str() != zone) continue;
        Camp pack;
        for (const Json& p : row["loop"].items) pack.loop.push_back({number(p, 0), number(p, 1), number(p, 2)});
        if (pack.loop.empty()) return fail(row["id"].str() + ", meute sans chemin");
        if (!enter(pack, row)) return false;
    }
    return true;
}

}  // namespace aelyra
