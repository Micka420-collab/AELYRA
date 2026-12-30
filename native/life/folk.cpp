#include "folk.h"

#include <algorithm>

#include "../world/dmath.h"

namespace aelyra::life {

using world::key;
using world::unit;

namespace {

int index_in(const std::vector<std::string>& all, const std::string& id) {
    for (size_t i = 0; i < all.size(); ++i) if (all[i] == id) return int(i);
    return -1;
}

// Lecture stricte : une faute dans les tables se dit au chargement, avec son endroit, jamais au milieu d'une journée.
struct Reader {
    Trades& t;
    std::string where;
    bool refuse(const std::string& what) { if (t.error.empty()) t.error = where + " : " + what; return false; }
    bool gesture(const Json& j, int16_t& out) { out = int16_t(t.gesture(j.str())); return out >= 0 || refuse("geste inconnu « " + j.str() + " »"); }
    bool prop(const Json& j, int16_t& out) { if (j.kind == Json::Null) return true; out = int16_t(t.prop(j.str())); return out >= 0 || refuse("objet inconnu « " + j.str() + " »"); }
    bool span(const Json& j, int32_t& lo, int32_t& hi) {
        if (j.kind != Json::Array || j.items.size() != 2 || !(j.items[0].number >= 1 && j.items[1].number >= j.items[0].number && j.items[1].number <= 600)) return refuse("durée refusée");
        lo = int32_t(j.items[0].number * 1000); hi = int32_t(j.items[1].number * 1000);
        return true;
    }
    bool where_of(const std::string& text, const std::string& tag, Where& out) {
        out.counter = text == "counter";
        const int k = kind_of(out.counter ? "shop" : text);
        if (k < 0) return refuse("endroit inconnu « " + text + " »");
        out.kind = Kind(k);
        for (size_t a = 0; a < tag.size();) { const size_t b = std::min(tag.find('|', a), tag.size()); out.tags.push_back(tag.substr(a, b - a)); a = b + 1; }
        return true;
    }
    bool split(const std::string& text, Where& out) {          // « shop:tavern »
        const size_t c = text.find(':');
        return where_of(text.substr(0, c), c == std::string::npos ? "" : text.substr(c + 1), out);
    }
    bool role(const Json& j, int8_t& out) {
        if (j.kind == Json::Null) return true;
        static const char* const names[] = {"any", "keep", "front", "door"};
        for (int r = 0; r < 4; ++r) if (j.str() == names[r]) { out = int8_t(r); return true; }
        return refuse("place inconnue « " + j.str() + " »");
    }
    bool step(const Json& j, Step& s) {
        static const char* const picks[] = {"post", "near", "next", "any", "site"};
        int pick = -1;
        for (int p = 0; p < 5; ++p) if (j["pick"].str() == picks[p]) pick = p;
        if (pick < 0) return refuse("choix inconnu « " + j["pick"].str() + " »");
        s.pick = Pick(pick);
        return where_of(j["at"].str(), j["tag"].str(), s.at) && role(j["role"], s.role) && gesture(j["do"], s.act) && prop(j["then"], s.then) && prop(j["hold"], s.hold) && span(j["for"], s.lo, s.hi);
    }
    bool clock(const std::string& text, Ms& out) {
        const size_t c = text.find(':');
        if (c == std::string::npos || c < 1 || c > 2 || text.size() != c + 3) return refuse("heure illisible « " + text + " »");
        const int h = std::atoi(text.c_str()), m = std::atoi(text.c_str() + c + 1);
        if (h < 0 || h > 26 || m < 0 || m > 59) return refuse("heure refusée « " + text + " »");
        out = h * kHour + m * kMinute;
        return true;
    }
    bool block(const std::string& text, Hour& h) {
        static const std::pair<const char*, Block> names[] = {{"sleep", Block::Sleep}, {"home", Block::Home}, {"meal", Block::Meal}, {"free", Block::Free}, {"away", Block::Away}, {"school", Block::School}, {"play", Block::Play}, {"work", Block::Work}, {"prowl", Block::Prowl}};
        std::string name = text;
        if (!name.empty() && name.back() >= '0' && name.back() <= '9') { h.cycle = name.back() - '0'; name.pop_back(); }
        for (auto& n : names) if (name == n.first) { h.act = n.second; return true; }
        return refuse("moment inconnu « " + text + " »");
    }
};

}  // namespace

int Trades::trade(const std::string& id) const { for (size_t i = 0; i < trades.size(); ++i) if (trades[i].id == id) return int(i); return -1; }
int Trades::gesture(const std::string& id) const { return index_in(gestures, id); }
int Trades::prop(const std::string& id) const { return index_in(props, id); }

bool Trades::load(const Json& j, const Json& people_table) {
    *this = Trades();
    Reader r{*this, "life_trades.json"};
    for (auto& g : j["gestures"].items) gestures.push_back(g["id"].str());
    for (auto& p : j["props"].items) props.push_back(p.str());
    for (auto& t : j["tempers"].items) tempers.push_back(t["id"].str());
    for (auto& a : j["accessories"].items) accessories.push_back(a["id"].str());
    if (gestures.empty() || gestures.size() > 250 || props.empty() || props.size() > 250 || tempers.empty() || accessories.empty()) return r.refuse("gestes, objets, caractères ou accessoires manquent");
    const std::pair<const char*, int*> own[] = {{"idle", &idle}, {"sleep", &sleep}, {"rest", &rest}, {"cook", &cook}, {"eat", &eat}, {"hide", &hide}, {"stand", &stand}, {"shelter", &shelter}, {"talk", &talk}, {"listen", &listen}, {"sit", &sit}, {"learn", &learn}, {"light", &light}, {"snuff", &snuff}, {"lean", &lean}, {"hammer", &hammer}};
    for (auto& o : own) if ((*o.second = gesture(o.first)) < 0) return r.refuse(std::string("le geste « ") + o.first + " » manque");
    lance = prop("lance"); bread = prop("bread"); mug = prop("mug");
    if (lance < 0 || bread < 0 || mug < 0) return r.refuse("la lance, le pain ou la chope manquent");

    for (auto& f : j["leisure"].items) {
        Fun v;
        v.id = f["id"].str();
        r.where = "life_trades.json, loisir " + v.id;
        if (!r.where_of(f["at"].str(), f["tag"].str(), v.at) || !r.role(f["role"], v.role) || !r.gesture(f["do"], v.act) || !r.prop(f["hold"], v.hold) || !r.prop(f["then"], v.then) || !r.span(f["for"], v.lo, v.hi)) return false;
        v.base = int(f["base"].num()); v.elder = int(f["elder"].num());
        const Json& h = f["hours"];
        if (h.items.size() != 2) return r.refuse("deux heures sont attendues");
        v.from = int(h.items[0].num()); v.until = int(h.items[1].num());
        v.like.assign(tempers.size(), 0);
        for (auto& l : f["like"].fields) { const int k = index_in(tempers, l.first); if (k < 0) return r.refuse("caractère inconnu « " + l.first + " »"); v.like[size_t(k)] = int(l.second.num()); }
        v.dry = f["dry"].truthy(); v.friends = f["friends"].truthy(); v.adult = f["adult"].truthy(); v.child = f["child"].truthy(); v.open = f["open"].truthy(); v.inside = f["inside"].truthy();
        v.friend_home = f["friend_home"].truthy(); v.own_home = f["own_home"].truthy(); v.feast = f["feast"].truthy();
        fun.push_back(v);
    }
    for (auto& row : j["records"].items) {
        Trade t;
        t.id = row["id"].str();
        r.where = "life_trades.json, métier " + t.id;
        if (t.id.empty() || trade(t.id) >= 0) return r.refuse("identifiant vide ou en double");
        t.m = row["m"].str(); t.f = row["f"].str(); t.wear = row["wear"].str(); t.hat = row["hat"].str(); t.tint = row["tint"].str();
        for (auto& w : row["want"].fields) {
            Want v;
            v.kind = w.first;
            if (w.second.items.size() != 3) return r.refuse("trois valeurs sont attendues par sorte de lieu");
            const std::string& per = w.second.items[0].str();
            v.counted = !per.empty(); v.each = w.second.items[1].num(); v.top = int(w.second.items[2].num());
            if (v.counted && !r.split(per, v.per)) return false;
            if (!(v.each > 0 && v.each <= 100) || v.top < 1 || v.top > 100) return r.refuse("effectif refusé");
            t.want.push_back(v);
        }
        for (auto& f : row["filler"].items) if (f.items.size() == 2) t.filler.push_back({f.items[0].str(), int(f.items[1].num())});
        if (!r.split(row["post"].str(), t.post)) return false;
        t.keep = row["slot"].str() == "keep";
        t.goods = row["goods"].truthy(); t.night = row["night"].truthy(); t.brave = row["brave"].truthy(); t.crew = row["crew"].truthy(); t.child = row["child"].truthy(); t.elder = row["elder"].truthy();
        t.animal = row["animal"].truthy(); t.stout = row["stout"].truthy(); t.prompt = row["prompt"].truthy(); t.guest = row["guest"].truthy();
        for (auto& c : row["cycles"].items) {
            std::vector<Step> steps;
            for (auto& s : c.items) { Step v; if (!r.step(s, v)) return false; steps.push_back(v); }
            if (steps.empty()) return r.refuse("un travail sans étape");
            t.cycles.push_back(steps);
        }
        Ms last = -1;
        for (auto& d : row["day"].items) {
            Hour h;
            if (d.items.size() != 2 || !r.clock(d.items[0].str(), h.at) || !r.block(d.items[1].str(), h)) return r.refuse("moment illisible");
            if (h.at < kDawn || h.at <= last) return r.refuse("les moments vont de 3 h à 3 h, dans l'ordre");
            if ((h.act == Block::Work || h.act == Block::Prowl) && size_t(h.cycle) >= t.cycles.size()) return r.refuse("un moment renvoie à un travail absent");
            last = h.at;
            t.day.push_back(h);
        }
        if (t.day.empty()) return r.refuse("aucune journée");
        trades.push_back(t);
    }
    if (trades.empty()) return r.refuse("aucun métier");
    for (auto& row : people_table["records"].items) {
        Named n;
        n.who = row["npc"].str(); n.place = row["place"].str(); n.trade = row["trade"].str(); n.temper = row["temper"].str(); n.fixed = row["fixed"].truthy(); n.fem = row["fem"].truthy();
        r.where = "life_people.json, " + n.who;
        n.age = row["age"].str() == "child" ? 0 : row["age"].str() == "elder" ? 2 : 1;
        if (n.who.empty() || trade(n.trade) < 0 || index_in(tempers, n.temper) < 0) return r.refuse("métier ou caractère inconnu");
        for (auto& h : row["habits"].items) {
            Habit v;
            if (!r.clock(h["from"].str(), v.from) || !r.clock(h["until"].str(), v.until) || !r.step(h["step"], v.step)) return false;
            if (v.until <= v.from) return r.refuse("une habitude finit avant de commencer");
            v.text = h["text"].str();
            n.habits.push_back(v);
        }
        named.push_back(n);
    }
    return true;
}

bool matches(const Plan& plan, int spot, const Where& w) {
    const Spot& s = plan.spots[size_t(spot)];
    if (s.kind != w.kind) return false;
    if (s.kind == Kind::Shop && (s.piece < 0) != w.counter) return false;
    if (w.tags.empty()) return true;
    for (auto& t : w.tags) if (t == s.tag) return true;
    return false;
}

namespace {

class Settler {
public:
    Settler(const Plan& p, const Trades& t, const PlaceRow& r, uint64_t s, const std::vector<int32_t>& b, Folk& o) : plan(p), table(t), place(r), seed(s), built(b), out(o) {}

    bool run(std::string& error) {
        raise_families();
        if (out.people.empty()) { error = plan.id + " : personne n'habite ici"; return false; }
        named();
        for (size_t t = 0; t < table.trades.size(); ++t) for (auto& w : table.trades[t].want) if (w.kind == place.kind) hire(int(t), w);
        fill();
        ranks();
        out.base = int32_t(out.people.size());
        newcomers();
        for (size_t i = 0; i < out.people.size(); ++i) finish(out.people[i], int(i));
        befriend();
        if (place.custom == "pairs") pair_up();
        return true;
    }

private:
    const Plan& plan;
    const Trades& table;
    const PlaceRow& place;
    const uint64_t seed;
    const std::vector<int32_t>& built;
    Folk& out;
    std::vector<int32_t> free_;                            // adultes encore sans métier
    std::vector<uint8_t> held_;                            // postes tenus, par endroit
    std::vector<std::string> names_;

    uint64_t dice(int64_t a, int64_t b = 0, int64_t c = 0) const { return key(seed, 9200, a, b, c); }
    bool done(int32_t lot) const { return lot < 0 || std::find(built.begin(), built.end(), lot) != built.end(); }
    bool ready(int spot) const { return done(plan.spots[size_t(spot)].needs); }

    void add(int home, int family, Age age, uint32_t who) {
        Person p;
        p.key = who; p.home = home; p.family = family; p.age = age;
        p.fem = (dice(who, 1) & 1) != 0;
        out.people.push_back(p);
    }
    // Une famille : deux adultes, des enfants, parfois un ancien ; ou une personne seule ; ou des colocataires.
    void family(int home, uint32_t who) {
        const uint32_t sort = uint32_t(dice(who, 2) % 100), kids = uint32_t(dice(who, 3) % 3);
        const int f = out.families++;
        uint32_t n = 0;
        const auto one = [&](Age a) { add(home, f, a, who * 8 + n++); };
        if (sort < 42) { one(Age::Adult); one(Age::Adult); for (uint32_t k = 0; k <= kids && k < 2; ++k) one(Age::Child); if (sort < 9) one(Age::Elder); }
        else if (sort < 62) { one(Age::Adult); one(Age::Adult); }
        else if (sort < 76) one(Age::Adult);
        else if (sort < 90) { one(Age::Elder); if (sort < 84) one(Age::Elder); else one(Age::Adult); }
        else { one(Age::Adult); one(Age::Adult); one(Age::Adult); }
    }
    void raise_families() {
        std::vector<int32_t> homes;
        for (int32_t h : plan.of[size_t(Kind::Home)]) if (plan.spots[size_t(h)].needs < 0) homes.push_back(h);
        std::sort(homes.begin(), homes.end(), [&](int32_t a, int32_t b) { return dice(a, 10) < dice(b, 10); });
        // Un étage de familles à la fois : s'il n'y a pas assez de monde pour toutes les maisons, elles sont clairsemées, pas vides d'un côté.
        for (int level = 0; level < place.dense; ++level) for (int32_t h : homes) {
            if (level > plan.spots[size_t(h)].size || int(out.people.size()) >= place.people_max) continue;
            family(h, uint32_t(h * 4 + level + 1));
        }
        for (size_t i = 0; i < out.people.size(); ++i) if (out.people[i].age == Age::Adult) free_.push_back(int32_t(i));
        held_.assign(plan.spots.size(), 0);
    }
    P3 at_home(const Person& p) const { return plan.spots[size_t(p.home)].slots[0].p; }

    // L'adulte libre qui habite le plus près de ce poste, au hasard près.
    int nearest_free(P3 from, uint32_t salt) const {
        int best = -1;
        int64_t cost = INT64_MAX;
        for (int32_t i : free_) {
            const int64_t c = span(at_home(out.people[size_t(i)]), from) + int64_t(dice(i, 11, salt) % 40000);
            if (c < cost) { cost = c; best = i; }
        }
        return best;
    }
    void give(int who, int trade, int post, int slot) {
        Person& p = out.people[size_t(who)];
        p.trade = int16_t(trade); p.post = post; p.post_slot = int16_t(slot);
        free_.erase(std::remove(free_.begin(), free_.end(), who), free_.end());
    }
    // Les postes possibles d'un métier, dans un ordre tiré au sort une fois pour toutes.
    std::vector<int32_t> posts(const Trade& t) const {
        std::vector<int32_t> all;
        for (int32_t s : plan.of[size_t(t.post.kind)]) if (matches(plan, s, t.post) && plan.spots[size_t(s)].needs < 0) all.push_back(s);
        std::sort(all.begin(), all.end(), [&](int32_t a, int32_t b) { return dice(a, 12) < dice(b, 12); });
        return all;
    }
    // Un poste réservé : la première place `Keep` que personne ne tient.
    int keep_slot(int spot, int order) const {
        int n = 0;
        const auto& slots = plan.spots[size_t(spot)].slots;
        for (size_t s = 0; s < slots.size(); ++s) if (slots[s].role == Role::Keep && n++ == order) return int(s);
        return -1;
    }
    bool take_post(const Trade& t, int turn, int& post, int& slot) {
        const std::vector<int32_t> all = posts(t);
        post = -1; slot = -1;
        if (all.empty()) return !t.keep;
        if (!t.keep) { post = all[size_t(turn) % all.size()]; return true; }
        // Le tour de garde se partage entre toutes les portes avant d'en doubler une.
        for (int order = 0; order < 4; ++order) for (int32_t s : all) if (held_[size_t(s)] == order && (slot = keep_slot(s, order)) >= 0) { post = s; ++held_[size_t(s)]; return true; }
        return false;
    }
    void hire(int trade, const Want& w) {
        const Trade& t = table.trades[size_t(trade)];
        int places = 1;
        if (w.counted) { places = 0; for (int32_t s : plan.of[size_t(w.per.kind)]) places += matches(plan, s, w.per) && plan.spots[size_t(s)].needs < 0; }
        int n = std::min(w.top, int(std::floor(w.each * places + 0.5)));
        for (auto& p : out.people) if (p.trade == trade && !p.who.empty()) --n;
        for (int k = 0; k < n; ++k) {
            int post, slot;
            if (!take_post(t, k, post, slot)) return;
            if (t.animal) {                                // les chats choisissent leur maison, pas l'inverse
                std::vector<int32_t> homes;
                for (int32_t h : plan.of[size_t(Kind::Home)]) if (plan.spots[size_t(h)].needs < 0) homes.push_back(h);
                const int32_t h = homes[size_t(dice(k, 13) % homes.size())];
                add(h, -1, Age::Animal, uint32_t(900000 + k));
                out.people.back().trade = int16_t(trade); out.people.back().post = h;
                continue;
            }
            const int who = nearest_free(post >= 0 ? plan.spots[size_t(post)].slots[0].p : plan.nodes[0].p, uint32_t(trade * 64 + k));
            if (who < 0) { if (slot >= 0) --held_[size_t(post)]; return; }
            give(who, trade, post, slot);
        }
    }
    void named() {
        for (auto& n : table.named) {
            if (n.place != plan.id) continue;
            const int trade = table.trade(n.trade);
            const Trade& t = table.trades[size_t(trade)];
            int post, slot, who = -1;
            if (!take_post(t, 0, post, slot)) { post = -1; slot = -1; }
            if (n.age == 1) who = nearest_free(post >= 0 ? plan.spots[size_t(post)].slots[0].p : plan.nodes[0].p, 7000);
            else {                                         // un enfant ou un ancien déjà né dans le lieu
                const Age a = n.age ? Age::Elder : Age::Child;
                uint64_t best = UINT64_MAX;
                for (size_t i = 0; i < out.people.size(); ++i) if (out.people[i].age == a && out.people[i].who.empty() && dice(int64_t(i), 14) < best) { best = dice(int64_t(i), 14); who = int(i); }
            }
            if (who < 0) continue;
            give(who, trade, post, slot);
            Person& p = out.people[size_t(who)];
            p.who = n.who; p.fem = n.fem != 0; p.fixed = n.fixed; p.temper = int16_t(index_in(table.tempers, n.temper));
        }
    }
    void fill() {
        std::vector<std::pair<int, int>> jobs;             // métier, poids cumulé
        int total = 0;
        for (size_t t = 0; t < table.trades.size(); ++t) for (auto& f : table.trades[t].filler) if (f.first == place.kind) { total += f.second; jobs.push_back({int(t), total}); }
        const int pupil = table.trade("pupil"), elder = table.trade("elder");
        const std::vector<int32_t> left = free_;
        for (int32_t i : left) {
            const int pick = total ? int(dice(i, 15) % uint64_t(total)) : 0;
            int trade = elder;
            for (auto& j : jobs) if (pick < j.second) { trade = j.first; break; }
            int post, slot;
            take_post(table.trades[size_t(trade)], i, post, slot);
            give(i, trade, post, slot);
        }
        for (auto& p : out.people) if (p.who.empty() && (p.age == Age::Child || p.age == Age::Elder)) p.trade = int16_t(p.age == Age::Child ? pupil : elder);
    }
    void ranks() {
        std::vector<int16_t> count(table.trades.size(), 0);
        for (auto& p : out.people) p.rank = count[size_t(p.trade)]++;
        for (auto& p : out.people) p.ranks = count[size_t(p.trade)];
    }
    void newcomers() {
        for (int32_t lot : built) {
            for (size_t s = 0; s < plan.spots.size(); ++s) {
                if (plan.spots[s].needs != lot) continue;
                if (plan.spots[s].kind == Kind::Home) {
                    const size_t before = out.people.size();
                    family(int(s), uint32_t(500000 + s));
                    // Les nouveaux venus trouvent du travail : bâtir, cueillir, rétamer.
                    for (size_t i = before; i < out.people.size(); ++i) {
                        Person& p = out.people[i];
                        static const char* const jobs[] = {"gatherer", "mender", "weaver"};
                        p.trade = int16_t(table.trade(p.age == Age::Child ? "pupil" : p.age == Age::Elder ? "elder" : jobs[dice(int64_t(s), 16, int64_t(i - before)) % 3]));
                        if (p.trade < 0) p.trade = 0;
                    }
                } else if (plan.spots[s].kind == Kind::Stall) {
                    // Quelqu'un ouvre boutique : le premier habitant sans poste fixe, au tirage de ce terrain.
                    uint64_t best = UINT64_MAX;
                    int who = -1;
                    for (int32_t i = 0; i < out.base; ++i) {
                        const Person& p = out.people[size_t(i)];
                        const uint64_t d = dice(i, 17, lot);
                        if (p.age == Age::Adult && p.who.empty() && !table.trades[size_t(p.trade)].filler.empty() && d < best) { best = d; who = i; }
                    }
                    std::vector<int> sellers;
                    for (size_t t = 0; t < table.trades.size(); ++t) if (table.trades[t].goods) sellers.push_back(int(t));
                    if (who >= 0 && !sellers.empty()) { Person& p = out.people[size_t(who)]; p.trade = int16_t(sellers[size_t(dice(lot, 18) % sellers.size())]); p.post = int32_t(s); p.post_slot = int16_t(keep_slot(int(s), 0)); }
                }
            }
        }
    }
    void finish(Person& p, int index) {
        const Trade& t = table.trades[size_t(p.trade)];
        p.look = dice(p.key, 20);
        if (p.who.empty()) p.temper = int16_t(dice(p.key, 21) % table.tempers.size());
        p.pace = 1240 + int32_t(dice(p.key, 22) % 330);
        if (p.age == Age::Child) p.pace += 120;
        if (p.age == Age::Elder) p.pace = p.pace * 72 / 100;
        if (p.age == Age::Animal) p.pace = 1000 + int32_t(dice(p.key, 22) % 500);
        // Le surnom, « la cordière aux gants dépareillés », ne sert qu'une fois par ville.
        const size_t n = table.accessories.size();
        size_t a = size_t(dice(p.key, 23) % n);
        for (size_t k = 0; k < n; ++k, a = (a + 1) % n) {
            const std::string name = t.id + (p.fem ? "/f/" : "/m/") + table.accessories[a];
            if (std::find(names_.begin(), names_.end(), name) == names_.end()) { names_.push_back(name); break; }
        }
        p.accessory = int16_t(a);
        (void)index;
    }
    void befriend() {
        for (size_t i = 0; i < out.people.size(); ++i) {
            Person& p = out.people[i];
            if (p.age == Age::Animal) continue;
            std::pair<int64_t, int32_t> best[3] = {{INT64_MAX, -1}, {INT64_MAX, -1}, {INT64_MAX, -1}};
            for (size_t k = 0; k < out.people.size(); ++k) {
                const Person& q = out.people[k];
                if (k == i || (q.age == Age::Child) != (p.age == Age::Child) || q.age == Age::Animal || q.family == p.family) continue;
                int64_t c = span(at_home(p), at_home(q)) + int64_t(key(seed, 9201, int64_t(std::min(p.key, q.key)), int64_t(std::max(p.key, q.key))) % 60000);
                if (q.trade == p.trade) c -= 15000;
                for (int s = 0; s < 3; ++s) if (c < best[s].first) { for (int m = 2; m > s; --m) best[m] = best[m - 1]; best[s] = {c, int32_t(k)}; break; }
            }
            for (int s = 0; s < 3; ++s) p.friends[s] = best[s].second;
        }
    }
    // Aumelin : nul ne marche seul. Chacun suit la personne qui la précède, si elle a le même âge.
    void pair_up() {
        int32_t alone[3] = {-1, -1, -1};
        for (int32_t i = 0; i < out.base; ++i) {
            Person& p = out.people[size_t(i)];
            const Trade& t = table.trades[size_t(p.trade)];
            if (p.age == Age::Animal || t.keep || t.night || p.fixed || !p.who.empty() || t.guest) continue;
            int32_t& a = alone[size_t(p.age)];
            if (a >= 0) { p.twin = a; a = -1; } else a = i;
        }
    }
};

}  // namespace

bool settle(const Plan& plan, const Trades& trades, const PlaceRow& place, uint64_t seed, const std::vector<int32_t>& built, Folk& out, std::string& error) {
    out = Folk();
    return Settler(plan, trades, place, seed, built, out).run(error);
}

}  // namespace aelyra::life
