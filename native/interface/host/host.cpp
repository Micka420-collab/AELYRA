#include "host.h"

#include <algorithm>
#include <limits>

namespace aelyra::ui {

namespace {

// Où se passe une étape : l'objet qui la fait avancer, sinon la personne à voir.
const Fixture* goal(const Library& rules, const std::string& step, const std::string& zone, const std::string& npc) {
    const Fixture* found = nullptr;
    for (auto& place : rules.places)
        for (auto& f : place.fixtures) {
            if (std::find(f.steps.begin(), f.steps.end(), step) != f.steps.end()) return &f;
            if (!found && !npc.empty() && f.npc == npc && f.zone == zone) found = &f;
        }
    return found;
}

// Zones où mourir coûte le sac et l'équipement porté : « full_loot » dans design/world_rules.json.
bool full_loot(const Library& rules, const std::string& zone) {
    const auto it = rules.zones.find(zone);
    return it != rules.zones.end() && (it->second.risk == "frontier_pve" || it->second.risk == "opt_in_pvp");
}

void add(std::vector<QuestReward>& to, const std::vector<std::string>& items) {
    for (auto& id : items) {
        auto same = std::find_if(to.begin(), to.end(), [&](const QuestReward& r) { return r.item == id; });
        if (same == to.end()) to.push_back({id, 1});
        else ++same->count;
    }
}

}  // namespace

std::vector<QuestRow> quest_rows(const Library& rules, const StoryState& state, const StoryWorld& world) {
    static_assert(int(StoryStatus::Done) == int(QuestState::Done) && int(StoryStatus::Active) == int(QuestState::Active) && int(StoryStatus::Open) == int(QuestState::Open)
                  && int(StoryStatus::Paused) == int(QuestState::Paused) && int(StoryStatus::Refused) == int(QuestState::Refused), "mêmes états que l'histoire");
    std::vector<QuestRow> out;
    int order = 0;
    for (StoryRow& r : rules.story.journal(state, world)) {
        const StoryQuest* quest = rules.story.quest(r.quest_id);
        if (!quest) continue;
        QuestRow q;
        q.id = r.quest_id; q.title = r.title; q.order = order++;
        q.tab = r.journal == "main" ? QuestTab::Main : r.journal == "exploration" ? QuestTab::Exploration : QuestTab::Side;
        q.state = QuestState(int(r.status));
        if (q.state != QuestState::Refused) {
            q.text = r.text; q.reason = r.reason; q.zone = r.zone; q.npc = r.npc.empty() ? quest->npc : r.npc;
            for (auto& passed : r.passed) q.steps.push_back({passed, 0, 1, true});
            std::string step = r.step, who = r.npc;
            int total = r.total;
            if (q.state == QuestState::Open)                        // à prendre : sa première étape dit ce qu'on y fera
                for (auto& s : quest->steps) {
                    if (!StoryBook::matches(s.when, state, world)) continue;
                    step = s.id; who = s.npc; total = s.count;
                    r.objective = rules.story.fill_tokens(s.objective); r.risk_notice = s.risk_notice;
                    q.zone = s.zone; q.npc = s.npc.empty() ? quest->npc : s.npc;
                    break;
                }
            else if (q.state == QuestState::Done)
                for (auto& s : quest->steps) if (StoryBook::matches(s.when, state, world)) { q.zone = s.zone; q.npc = quest->npc; }
            if (!r.objective.empty()) q.steps.push_back({r.objective, r.count, std::max(1, total), false});
            q.risk = q.state != QuestState::Done && (r.risk_notice || full_loot(rules, q.zone));
            q.unsure = q.state == QuestState::Done && std::any_of(quest->reward_variants.begin(), quest->reward_variants.end(), [](const StoryVariant& v) { return v.when.keys.count("voie"); });
            add(q.rewards, r.reward_items);
            add(q.rewards, r.bonus_items);
            q.gold = r.reward_gold;
            q.level = quest->min_level; q.group = quest->group_min;
            const Fixture* at = q.state == QuestState::Done ? nullptr : goal(rules, r.quest_id + "." + step, q.zone, who);
            if (at) { q.located = true; q.x = at->x; q.y = at->y; }
        }
        out.push_back(std::move(q));
    }
    return out;
}

bool gear_figures(const Library& rules, const Build& build, Figures& now, std::map<std::string, Boost>& boosts, std::string& error) {
    Stats stats;
    if (!rules.reference.character(build, stats, error)) return false;
    now = {stats.hp, stats.power, stats.armor, stats.speed};
    boosts.clear();
    // Vie et puissance s'additionnent pièce par pièce : une pièce vaut la différence avec le même corps sans elle.
    Build bare = build;
    const auto starter = rules.starters.find(build.class_id);
    if (starter == rules.starters.end() || !starter->second.count("weapon")) { error = "Classe inconnue"; return false; }
    bare.gear = {{"weapon", starter->second.at("weapon")}};
    Stats naked;
    if (!rules.reference.character(bare, naked, error)) return false;
    // Puissance propre au personnage : la même arme à deux niveaux ne diffère que par elle, qui croît en ligne droite.
    // Mesurée sans rien de ce qui s'apprend, qu'un autre niveau refuserait ; ce que l'arbre y ajoute se retrouve à la fin.
    Build plain = bare;
    plain.ranks.clear(); plain.mutations.clear(); plain.talents.clear();
    Build other = plain;
    other.level = build.level > 1 ? 1 : 2;
    Stats grown, young;
    if (!rules.reference.character(plain, grown, error) || !rules.reference.character(other, young, error)) return false;
    const double growth = rules.reference.rules.growth;
    const double power = (grown.power - young.power) / (growth * (build.level - other.level)) * (1 + growth * (build.level - 1)) * naked.power / grown.power;
    for (auto& [id, slot] : rules.slots) {
        const std::string& owner = rules.wearer.at(id);
        if (!owner.empty() && owner != build.class_id) continue;
        Build one = bare;
        one.gear[slot] = id;
        Stats with;
        std::string why;
        if (!rules.reference.character(one, with, why)) continue;   // niveau trop bas : l'écran dit pourquoi
        boosts[id] = slot == "weapon" ? Boost{0, with.power - power} : Boost{with.hp - naked.hp, 0};
    }
    return true;
}

bool safe_zone(const Library& rules, const std::string& zone) {
    auto it = rules.zones.find(zone);
    return it != rules.zones.end() && it->second.risk == "safe";
}

std::string zone_at(const Place* place, double x, double y) {
    std::string zone;
    double best = std::numeric_limits<double>::max();
    if (place)
        for (auto& f : place->fixtures) {
            const double d = (f.x - x) * (f.x - x) + (f.y - y) * (f.y - y);
            if (d < best && !f.zone.empty()) { best = d; zone = f.zone; }
        }
    return zone;
}

}  // namespace aelyra::ui
