#include "catalog.h"

#include "../combat/temper.h"

namespace aelyra::ui {

namespace {

// Un point sans nom, sans phrase ou sans étage ferait lire l'écran à côté des tables : tout est vérifié ici, une fois.
bool read_tree(const Json& j, const Pattern& pattern, TalentTree& tree, std::string& error) {
    constexpr const char* kinds[] = {"stitch", "motif", "seam", "master"};
    for (auto& b : j["branches"].items) tree.branches.push_back({b["name"].str(), b["text"].str()});
    const int branches = int(tree.branches.size());
    for (auto& row : j["nodes"].items) {
        TalentNode n;
        int k = 0;
        while (k < 4 && row["kind"].str() != kinds[k]) ++k;
        n.name = row["name"].str(); n.sign = row["sign"].str();
        for (auto& r : row["ranks"].items) n.ranks.push_back(r.str());
        if (k < 4) n.kind = Knot(k);
        const auto& ends = row["between"].items;
        if (n.kind == Knot::Seam && ends.size() == 2) { n.left = int(ends[0].num(-1)); n.right = int(ends[1].num(-1)); }
        else if (n.kind != Knot::Seam) { n.branch = int(row["branch"].num(-1)); n.stratum = int(row["stratum"].num()); }
        if (k == 4 || n.name.empty() || n.sign.empty() || !pattern.fits(n, branches) || int(n.ranks.size()) != pattern.most(n.kind)) { error = "point mal écrit : " + tree.class_id + " " + n.name; return false; }
        tree.nodes.push_back(std::move(n));
    }
    for (auto& row : j["patterns"].items) {
        TalentTree::Advice a{row["name"].str(), row["text"].str(), {}};
        for (auto& i : row["path"].items) {
            a.path.push_back(int(i.num(-1)));
            if (a.path.back() < 0 || a.path.back() >= int(tree.nodes.size())) { error = "arbre conseillé mal écrit : " + a.name; return false; }
        }
        tree.advices.push_back(std::move(a));
    }
    if (branches != TalentTree::kBranches || tree.nodes.size() != size_t(TalentTree::kPoints) || tree.advices.size() != size_t(TalentTree::kAdvices)) { error = "arbre d'une autre forme : " + tree.class_id; return false; }
    return true;
}

}  // namespace

const ItemInfo& Catalog::item(const std::string& id) const {
    static const ItemInfo none;
    auto it = items.find(id);
    return it == items.end() ? none : it->second;
}

bool Catalog::load(const Json& data, std::string& error) {
    items.clear(); zones.clear(); npcs.clear(); rarities.clear(); categories.clear(); classes.clear(); maps.clear(); talents.clear();
    for (auto& row : data["items"].items) {
        ItemInfo i;
        i.id = row["id"].str(); i.name = row["name"].str(); i.category = row["category"].str(); i.rarity = row["rarity"].str();
        i.slot = row["slot"].str(); i.class_id = row["class"].str(); i.item_level = int(row["item_level"].num());
        for (auto& f : row["facts"].items) if (f.items.size() == 2) i.facts.push_back({f.items[0].str(), f.items[1].str()});
        i.min_level = int(row["min_level"].num(1)); i.stack = int(row["stack"].num(1));
        i.price = static_cast<long long>(row["price"].num()); i.tempered = static_cast<long long>(row["tempered_gold"].num()); i.tradable = row["tradable"].truthy(); i.at_risk = row["at_risk"].truthy(); i.meal = row["meal"].truthy();
        if (i.id.empty() || i.name.empty()) { error = "objet sans nom : " + i.id; return false; }
        if (!items.emplace(i.id, i).second) { error = "objet en double : " + i.id; return false; }
    }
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
    if (!pattern.load(data["talents"]["rules"], error)) return false;
    for (auto& f : data["talents"]["trees"].fields) {
        TalentTree tree;
        tree.class_id = f.first;
        if (!read_tree(f.second, pattern, tree, error)) return false;
        talents.push_back(std::move(tree));
    }
    if (talents.empty()) { error = "aucun arbre de compétences"; return false; }
    return true;
}

std::string icon(const std::string& item) { return item.empty() ? "" : "Icones/" + untemper(item).first; }      // trempée ou non, la pièce a la même image

}  // namespace aelyra::ui
