#include "catalog.h"

#include "../combat/temper.h"

namespace aelyra::ui {

const ItemInfo& Catalog::item(const std::string& id) const {
    static const ItemInfo none;
    auto it = items.find(id);
    return it == items.end() ? none : it->second;
}

bool Catalog::load(const Json& data, std::string& error) {
    items.clear(); zones.clear(); npcs.clear(); rarities.clear(); categories.clear(); classes.clear(); maps.clear();
    for (auto& row : data["items"].items) {
        ItemInfo i;
        i.id = row["id"].str(); i.name = row["name"].str(); i.category = row["category"].str(); i.rarity = row["rarity"].str();
        i.slot = row["slot"].str(); i.class_id = row["class"].str(); i.item_level = int(row["item_level"].num());
        for (auto& f : row["facts"].items) if (f.items.size() == 2) i.facts.push_back({f.items[0].str(), f.items[1].str()});
        i.text = row["text"].str(); i.origin = row["origin"].str(); i.made = row["made"].str();
        for (auto& id : row["serves"].items) i.serves.push_back(id.str());
        i.min_level = int(row["min_level"].num(1)); i.stack = int(row["stack"].num(1));
        i.price = static_cast<long long>(row["price"].num()); i.tempered = static_cast<long long>(row["tempered_gold"].num()); i.tradable = row["tradable"].truthy(); i.at_risk = row["at_risk"].truthy(); i.meal = row["meal"].truthy();
        if (i.id.empty() || i.name.empty()) { error = "objet sans nom : " + i.id; return false; }
        if (!items.emplace(i.id, i).second) { error = "objet en double : " + i.id; return false; }
    }
    for (auto& [id, i] : items) for (auto& other : i.serves) if (!items.count(other)) { error = "objet inconnu fabriqué avec " + id + " : " + other; return false; }
    for (auto [table, name] : {std::make_pair(&zones, "zones"), std::make_pair(&npcs, "npcs"), std::make_pair(&rarities, "rarities"),
                               std::make_pair(&categories, "categories"), std::make_pair(&classes, "classes")})
        for (auto& f : data[name].fields) (*table)[f.first] = f.second.str();
    for (auto& f : data["maps"].fields) {
        MapInfo m;
        m.image = f.second["image"].str();
        m.meters = f.second["meters"].num();
        const Json& k = f.second["m"];
        m.known = k.items.size() == 6 && m.meters > 0;
        for (size_t i = 0; m.known && i < 6; ++i) m.m[i] = k.items[i].num();
        maps[f.first] = m;
    }
    if (items.empty()) { error = "catalogue vide"; return false; }
    return true;
}

std::string icon(const std::string& item) { return item.empty() ? "" : "Icones/" + untemper(item).first; }      // trempée ou non, la pièce a la même image

std::string told(const ItemInfo& item) { return item.text + (item.text.empty() || item.origin.empty() ? "" : "\n") + item.origin; }

}  // namespace aelyra::ui
