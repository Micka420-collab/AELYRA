#include "zone/loot.h"

#include <algorithm>

namespace aelyra {

bool LootBook::load(const std::map<std::string, Json>& source, std::string& error) {
    auto fail = [&](const std::string& why) { error = "loot_tables : " + why; return false; };
    for (const char* name : {"loot_tables", "equipment", "classes", "creature_combat", "creatures", "items"})
        if (!source.count(name)) return fail(std::string(name) + " absent");
    tables.clear(); variants.clear(); classes.clear(); ages.clear(); kin.clear();
    std::map<std::string, std::string> owner;
    std::map<std::string, bool> known;
    for (auto& r : source.at("items")["records"].items) known[r["id"].str()] = true;
    for (auto& r : source.at("equipment")["records"].items) owner[r["id"].str()] = r["class_id"].str();
    for (auto& r : source.at("classes")["records"].items) classes[r["id"].str()] = true;
    for (auto& r : source.at("creature_combat")["records"].items) {
        auto& rows = variants[r["id"].str()];
        for (auto& v : r["variants"].items) rows.push_back({v["id"].str(), v["weight"].num(), v["loot_mult"].num(1)});
    }
    for (auto& r : source.at("creatures")["records"].items) {
        const std::string& mood = r["disposition"].str();
        kin[r["id"].str()] = {mood == "boss", mood == "hostile", int(r["level"].num(1))};
    }
    for (auto& r : source.at("creature_combat")["records"].items) if (r["boss"].truthy()) kin[r["id"].str()].boss = true;
    for (auto& r : source.at("creature_combat")["ages"]["records"].items)
        ages.push_back({r["id"].str(), r["weight"].num(), r["power_mult"].num(1), r["loot_mult"].num(1), r["gold_mult"].num(1), int(r["hostile_from_level"].num(1)), int(r["level"].num())});
    if (!age("adult")) return fail("âge adulte absent");
    const Json& loot = source.at("loot_tables");
    smart = loot["rules"]["smart_loot_own_class"].num();
    for (auto& r : loot["records"].items) {
        Table t;
        t.id = r["id"].str();
        t.gold_min = int64_t(r["gold_min"].num());
        t.gold_max = int64_t(r["gold_max"].num());
        if (t.gold_min < 0 || t.gold_max < t.gold_min) return fail(t.id + ", or invalide");
        if (r["pity"].kind == Json::Object) {
            t.pity_roll = r["pity"]["roll_id"].str();
            t.pity_after = int(r["pity"]["after_failures"].num());
        }
        for (auto& row : r["rolls"].items) {
            Roll roll;
            roll.id = row["id"].str();
            roll.chance = row["chance"].num();
            for (auto& e : row["entries"].items) {
                Entry entry;
                entry.item = e["item_id"].str();
                if (!known.count(entry.item)) return fail(t.id + ", objet inconnu : " + entry.item);
                auto cls = owner.find(entry.item);
                if (cls != owner.end()) entry.class_id = cls->second;
                entry.weight = e["weight"].num();
                entry.min = int64_t(e["min_qty"].num());
                entry.max = int64_t(e["max_qty"].num());
                if (entry.weight <= 0 || entry.min < 1 || entry.max < entry.min) return fail(t.id + ", ligne invalide");
                roll.entries.push_back(entry);
            }
            if (roll.entries.empty()) return fail(t.id + ", tirage vide");
            t.rolls.push_back(roll);
        }
        if (!tables.emplace(r["creature_id"].str(), t).second) return fail("deux tables pour une créature");
    }
    return true;
}

std::string LootBook::pick_variant(Rng& rng, const std::string& creature) const {
    auto found = variants.find(creature);
    if (found == variants.end() || found->second.empty()) return "base";
    double total = 0;
    for (auto& v : found->second) total += v.weight;
    double mark = rng.next() * total;
    for (auto& v : found->second) {
        mark -= v.weight;
        if (mark < 0) return v.id;
    }
    return found->second[0].id;
}

std::string LootBook::pick_age(Rng& rng, const std::string& creature, int level, const std::map<std::string, double>& weights) const {
    auto found = kin.find(creature);
    if (found == kin.end() || found->second.boss) return "adult";
    const Kin& k = found->second;
    const int lv = level > 0 ? level : k.level;
    auto fits = [&](const Age& a) { return !k.hostile || lv >= a.hostile_from; };
    auto part = [&](const Age& a) { auto w = weights.find(a.id); return w == weights.end() ? a.weight : w->second; };
    double total = 0;
    for (auto& a : ages) if (fits(a)) total += part(a);
    double mark = rng.next() * total;
    for (auto& a : ages) {
        if (!fits(a)) continue;
        mark -= part(a);
        if (mark < 0) return a.id;
    }
    return "adult";
}

const Age* LootBook::age(const std::string& id) const {
    for (auto& a : ages) if (a.id == id) return &a;
    return nullptr;
}

const Variant* LootBook::variant(const std::string& creature, const std::string& id) const {
    auto found = variants.find(creature);
    if (found != variants.end()) for (auto& v : found->second) if (v.id == id) return &v;
    return nullptr;
}

bool LootLedger::claim(const std::string& instance, const std::string& who, const std::string& creature, const std::string& class_id,
                       double loot_mult, Loot& out, std::string& error, double gold_mult) {
    if (!book_.classes.count(class_id)) { error = "Classe inconnue"; return false; }
    auto found = book_.tables.find(creature);
    if (found == book_.tables.end()) { error = "Créature sans butin"; return false; }
    const LootBook::Table& table = found->second;
    auto seen = claims_.find(Key(instance, who));
    if (seen != claims_.end()) {
        if (seen->second.first != creature) { error = "Instance déjà réclamée pour une autre créature"; return false; }
        out = seen->second.second;
        return true;
    }
    auto between = [&](int64_t low, int64_t high) { return low + int64_t(rng_.next() * double(high - low + 1)); };
    Loot loot;
    loot.gold = int64_t(double(between(table.gold_min, table.gold_max)) * gold_mult + .5);
    for (auto& roll : table.rolls) {
        const bool guarded = table.pity_after >= 0 && table.pity_roll == roll.id;
        const Key counter(who, table.id);
        auto failed = failures_.find(counter);
        const int missed = failed == failures_.end() ? 0 : failed->second;
        // La variante rare change les chances, jamais au-delà d'un tirage par ligne.
        const bool lucky = rng_.next() < std::min(1.0, roll.chance * loot_mult);
        const bool hit = lucky || (guarded && missed >= table.pity_after);
        if (guarded) failures_[counter] = hit ? 0 : missed + 1;
        if (!hit) continue;
        std::vector<const LootBook::Entry*> entries;
        if (rng_.next() < book_.smart)
            for (auto& e : roll.entries) if (e.class_id.empty() || e.class_id == class_id) entries.push_back(&e);
        if (entries.empty()) for (auto& e : roll.entries) entries.push_back(&e);
        double total = 0;
        for (auto* e : entries) total += e->weight;
        double mark = rng_.next() * total;
        const LootBook::Entry* chosen = entries.back();
        for (auto* e : entries) {
            mark -= e->weight;
            if (mark < 0) { chosen = e; break; }
        }
        loot.items.emplace_back(chosen->item, between(chosen->min, chosen->max));
    }
    claims_[Key(instance, who)] = {creature, loot};
    out = loot;
    return true;
}

void LootLedger::forget(const std::string& instance) {
    auto it = claims_.lower_bound(Key(instance, ""));
    while (it != claims_.end() && it->first.first == instance) it = claims_.erase(it);
}

}  // namespace aelyra
