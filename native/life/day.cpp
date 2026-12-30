#include "day.h"

#include <algorithm>
#include <queue>

#include "../world/dmath.h"

namespace aelyra::life {

using world::key;

const char* const kWhatNames[] = {"rain", "alarm", "feast", "caravan", "site", "shut", "built"};
int what_of(const std::string& name) {
    for (int i = 0; i < int(What::Count); ++i) if (name == kWhatNames[i]) return i;
    return -1;
}

namespace {

constexpr double kPi = world::kPi, kTurn = 2 * world::kPi / 65536;

// Pour choisir le plus commode sans calculer de trajet : la distance à plat, et trois fois la montée.
int64_t estimate(P3 a, P3 b) { const int64_t z = int64_t(a.z) - b.z; return span(a, b) + 3 * (z < 0 ? -z : z); }
int moving_slots(const Spot& s) { int n = 0; while (size_t(n) < s.slots.size() && s.slots[size_t(n)].role == Role::Any) ++n; return n; }
// Une ronde tourne d'une place à la suivante en ce temps-là : on n'y entre et on n'en sort qu'à ces instants, sans sauter.
Ms ring_beat(const Spot& s) {
    const int n = moving_slots(s);
    if (n < 3) return 0;
    const int64_t arc = int64_t(s.radius) * 710 / 113 / n;                  // millimètres d'arc entre deux places
    return arc * 1000 / (s.tag == "play" ? 2300 : 1050);
}
P3 ring_point(const Spot& s, int slot, Ms t) {
    const int n = moving_slots(s);
    const Ms beat = ring_beat(s), lap = beat * n;
    const Slot& a = s.slots[0];
    const double start = world::datan2(double(a.p.y - s.p.y), double(a.p.x - s.p.x));
    const double angle = start + 2 * kPi * (double(slot) / n + double(floor_mod(t, lap)) / double(lap));
    double sn, cs;
    world::sincos(angle, sn, cs);
    const Ms turned = floor_mod(t, lap);
    const int k = int((slot + turned / beat) % n), l = (k + 1) % n;
    const double part = double(turned % beat) / double(beat);
    const double z = s.slots[size_t(k)].p.z + (s.slots[size_t(l)].p.z - s.slots[size_t(k)].p.z) * part;
    return {int32_t(std::floor(s.p.x + s.radius * cs + 0.5)), int32_t(std::floor(s.p.y + s.radius * sn + 0.5)), int32_t(std::floor(z + 0.5))};
}
bool heavy(int prop, const Trades& t) {
    static const char* const names[] = {"crate", "sack", "barrel", "plank", "stone", "log", "bucket"};
    for (const char* n : names) if (t.props[size_t(prop)] == n) return true;
    return false;
}

struct Moment { Ms at = 0; Block act = Block::Sleep; int16_t cycle = 0, habit = -1; };
struct Stay {
    int act = 0, hold = -1, then = -1;
    Ms lo = 0, hi = 0;
    Why why = Why::Life;
    bool inside = false, run = false, whole = false;       // whole : jusqu'à la fin de ce moment de la journée
    int habit = -1;
};
struct Mind {
    P3 p;
    int32_t node = 0, spot = -1, slot = -1, side = -1;     // où il se tient ; la place retenue
    uint32_t serial = 0, draws = 0;
    int32_t moment = 0, step = 0, turn = 0, visit = -1;
    int16_t fun = -1, fun_before = -1;
    int carry = 0;
    bool inside = true, gone = false, eaten = false, sheltered = false, cheer = false, asleep = true, brave = false;
    std::vector<Moment> day;
    std::vector<Leg> legs;
};
struct Event {
    Ms at;
    int32_t who;
    uint32_t serial;
    int32_t fact;                                          // -1 : la fin d'une activité ; sinon un fait qui commence ou finit
    bool begins;
    bool operator<(const Event& o) const {                 // la file rend le plus grand : tout est donc à l'envers
        if (at != o.at) return at > o.at;
        if (who != o.who) return who > o.who;
        if (fact != o.fact) return fact > o.fact;
        return serial > o.serial;
    }
};

class Sim {
public:
    Sim(const Town& town, Routes& routes, const Folk& folk, const std::vector<Fact>& facts, Day& day)
        : plan(town.plan), table(town.trades()), place(town.place), named(town.named), routes_(routes), facts_(facts), out(day), seed_(town.seed), base_(folk.people),
          start_(day_start(day.number)), end_(day_start(day.number + 1)) {}

    void run() {
        out.people = base_;
        guests();
        minds_.assign(out.people.size(), Mind());
        offset_.assign(plan.spots.size() + 1, 0);
        for (size_t s = 0; s < plan.spots.size(); ++s) offset_[s + 1] = offset_[s] + int32_t(plan.spots[s].slots.size());
        owner_.assign(size_t(offset_.back()), -1);
        post_.assign(size_t(offset_.back()), -1);
        door_.assign(plan.spots.size(), 0);
        for (size_t p = 0; p < out.people.size(); ++p) {
            const Person& me = out.people[p];
            if (me.post >= 0 && me.post_slot >= 0 && me.twin < 0) post_[size_t(offset_[size_t(me.post)] + me.post_slot)] = int32_t(p);
        }
        for (size_t p = 0; p < out.people.size(); ++p) wake(int(p));
        for (size_t f = 0; f < facts_.size(); ++f) for (size_t p = 0; p < out.people.size(); ++p) ring_bell(int(f), int(p));
        while (!queue_.empty()) {
            const Event e = queue_.top();
            queue_.pop();
            if (e.fact >= 0) hear(e);
            else if (e.serial == minds_[size_t(e.who)].serial) decide(e.who, e.at);
        }
        write();
    }

private:
    const Plan& plan;
    const Trades& table;
    const PlaceRow& place;
    const std::vector<Named>& named;
    Routes& routes_;
    const std::vector<Fact>& facts_;
    Day& out;
    const uint64_t seed_;
    const std::vector<Person>& base_;
    const Ms start_, end_;
    Ms limit_ = 0;                                         // fin du moment en cours, pour celui qui décide
    bool rush_ = false;                                    // l'alerte sonne : s'il faut rentrer, ce sera en courant
    std::vector<Mind> minds_;
    std::vector<int32_t> offset_, owner_, post_;           // places : à qui, et réservées à quel métier
    std::vector<Ms> door_;                                 // quand chaque porte se libère
    std::priority_queue<Event> queue_;
    std::vector<Way> way_;
    std::vector<int32_t> nodes_, edges_;
    struct Tour { const Where* where; std::vector<int32_t> spots; };
    std::vector<Tour> tours_;

    uint64_t dice(int p, int64_t a, int64_t b = 0) const { return key(seed_ + uint64_t(out.number) * 0x9E3779B97F4A7C15ull, 9300 + int(a), int64_t(out.people[size_t(p)].key), b); }
    uint32_t roll(int p, uint32_t n) { return uint32_t(dice(p, 0, int64_t(minds_[size_t(p)].draws++)) % n); }
    Ms between(int p, Ms lo, Ms hi) { return lo + (hi > lo ? Ms(roll(p, uint32_t(hi - lo + 1))) : 0); }
    const Trade& job(int p) const { return table.trades[size_t(out.people[size_t(p)].trade)]; }

    // ---- Ce que le serveur a annoncé -------------------------------------------------------------------------------------
    const Fact* active(What what, Ms t, int spot = -1) const {
        for (auto& f : facts_) if (f.what == what && f.from <= t && t < f.until && (spot < 0 || f.spot == spot)) return &f;
        return nullptr;
    }
    int rain(Ms t) const { const Fact* f = active(What::Rain, t); return f ? f->amount : 0; }
    bool usable(int spot, Ms t) const {
        const Spot& s = plan.spots[size_t(spot)];
        return (s.needs < 0 || active(What::Built, t, s.needs)) && !active(What::Shut, t, spot);
    }

    void guests() {
        const int trade = [&] { for (size_t i = 0; i < table.trades.size(); ++i) if (table.trades[i].guest) return int(i); return -1; }();
        if (trade < 0) return;
        for (auto& f : facts_) {
            if (f.what != What::Caravan || f.spot < 0 || f.from >= end_ || f.until <= start_) continue;
            for (int k = 0; k < f.amount && k < 12; ++k) {
                Person p;
                p.key = uint32_t(1000000 + f.id * 16 + k);
                p.trade = int16_t(trade);
                p.guest = f.id; p.post = f.spot; p.rank = int16_t(k); p.ranks = int16_t(f.amount);
                p.look = key(seed_, 9202, p.key);
                p.fem = (p.look & 1) != 0;
                p.temper = int16_t((p.look >> 8) % table.tempers.size());
                p.accessory = int16_t((p.look >> 20) % table.accessories.size());
                p.pace = 1200 + int32_t((p.look >> 32) % 200);
                p.home = f.spot;
                for (int32_t s : plan.of[size_t(Kind::Shop)]) if (plan.spots[size_t(s)].tag == "tavern" && plan.spots[size_t(s)].piece >= 0) { p.home = s; break; }
                out.people.push_back(p);
            }
        }
    }
    const Fact* own_caravan(int p) const { for (auto& f : facts_) if (f.id == out.people[size_t(p)].guest && f.what == What::Caravan) return &f; return nullptr; }

    // ---- L'aube : chacun à sa place, et sa journée devant lui ----------------------------------------------------------------
    bool night_post(int p) const { return job(p).night && job(p).keep && out.people[size_t(p)].post >= 0 && out.people[size_t(p)].post_slot >= 0; }
    int door(int spot) const { const auto& s = plan.spots[size_t(spot)].slots; for (size_t i = 0; i < s.size(); ++i) if (s[i].role == Role::Door) return int(i); return 0; }
    void anchor_of(int p, int& spot, int& slot) const {
        const Person& me = out.people[size_t(p)];
        if (night_post(p)) { spot = me.post; slot = me.post_slot; } else { spot = me.home; slot = door(me.home); }
    }
    void wake(int p) {
        Mind& m = minds_[size_t(p)];
        const Person& me = out.people[size_t(p)];
        const Trade& t = job(p);
        int spot, slot;
        anchor_of(p, spot, slot);
        m.spot = spot; m.slot = slot;
        m.p = plan.spots[size_t(spot)].slots[size_t(slot)].p; m.node = plan.spots[size_t(spot)].slots[size_t(slot)].node;
        m.inside = !night_post(p); m.asleep = m.inside;
        m.brave = t.brave;
        const bool clockwork = t.prompt || place.custom == "on_time";
        const Ms late_riser = me.temper < int(table.tempers.size()) && table.tempers[size_t(me.temper)] == "nightowl" ? 14000 : table.tempers[size_t(me.temper)] == "early" ? -14000 : 0;
        for (size_t i = 0; i < t.day.size(); ++i) {
            Ms at = t.day[i].at;
            if (place.custom == "on_time") at = (at + kHour / 2) / kHour * kHour;
            at = at_clock(out.number, 0) - kDay + at + (clockwork ? Ms(dice(p, 1, int64_t(i)) % 1500) : Ms(dice(p, 1, int64_t(i)) % 34000) - 14000 + (i == 0 || i + 1 == t.day.size() ? late_riser : 0));
            at = std::max(start_, std::min(end_ - 60000, at));
            if (!m.day.empty() && at <= m.day.back().at) at = m.day.back().at + 1000;
            Moment v;
            v.at = at; v.act = t.day[i].act; v.cycle = int16_t(t.day[i].cycle);
            m.day.push_back(v);
        }
        for (auto& n : named) if (n.who == me.who && !me.who.empty()) for (size_t h = 0; h < n.habits.size(); ++h) insert(m.day, n.habits[h], int(h), p);
        if (m.day.empty() || m.day.front().at > start_) { Moment v; v.at = start_; v.act = night_post(p) ? Block::Work : Block::Sleep; m.day.insert(m.day.begin(), v); }
        if (me.twin >= 0) return;                          // il suit quelqu'un : sa journée est la même
        if (me.fixed) { gone(p, start_, end_, Why::Life); return; }
        if (me.guest >= 0) {
            const Fact* f = own_caravan(p);
            if (f->from > start_) { m.gone = true; const Ms at = f->from + me.rank * 2600; const Spot& g = plan.spots[size_t(f->spot)]; m.p = g.slots[0].p; m.node = g.slots[0].node; m.inside = false; m.asleep = false; gone(p, start_, std::min(at, end_), Why::Life); return; }
        }
        decide(p, start_);
    }
    // Une habitude prend la place de ce qui était prévu, puis la journée reprend où elle en serait.
    void insert(std::vector<Moment>& day, const Habit& h, int index, int p) const {
        const Ms zero = at_clock(out.number, 0) - kDay, shift = Ms(dice(p, 2, index) % 9000);
        const Ms from = std::max(start_ + 1000, zero + h.from + shift), until = std::min(end_ - 60000, zero + h.until + shift);
        if (until <= from) return;
        Moment before;
        before.at = from;
        std::vector<Moment> next;
        for (auto& d : day) if (d.at <= until) before = d;
        for (auto& d : day) if (d.at < from) next.push_back(d);
        Moment v;
        v.at = from; v.act = Block::Work; v.habit = int16_t(index);
        next.push_back(v);
        before.at = until;
        next.push_back(before);
        for (auto& d : day) if (d.at > until) next.push_back(d);
        day = next;
    }

    // ---- Les gestes de base ----------------------------------------------------------------------------------------------
    void push(int p, const Leg& l) { if (l.until > l.from) minds_[size_t(p)].legs.push_back(l); }
    void next_at(int p, Ms t) { if (t < end_) queue_.push({t, p, ++minds_[size_t(p)].serial, -1, false}); else ++minds_[size_t(p)].serial; }
    void gone(int p, Ms from, Ms until, Why why) {
        Leg l;
        l.from = from; l.until = std::min(until, end_); l.flags = kGone; l.why = why; l.spot = out.people[size_t(p)].post;
        push(p, l);
        minds_[size_t(p)].gone = true;
        next_at(p, until);
    }
    void release(int p) {
        Mind& m = minds_[size_t(p)];
        for (int s : {m.slot, m.side}) if (m.spot >= 0 && s >= 0 && !m.inside) { int32_t& o = owner_[size_t(offset_[size_t(m.spot)] + s)]; if (o == p) o = -1; }
        m.side = -1;
    }
    bool open_slot(int spot, int slot, int p) const {
        const size_t i = size_t(offset_[size_t(spot)] + slot);
        return owner_[i] < 0 && (post_[i] < 0 || post_[i] == p);
    }
    // Une place libre de cet endroit : à qui veut s'asseoir, la plus proche ; à qui marche à deux, une place à deux si possible.
    int free_slot(int spot, int role, int p) const {
        const auto& slots = plan.spots[size_t(spot)].slots;
        const bool ring = plan.spots[size_t(spot)].kind == Kind::Ring;
        int best = -1;
        int64_t cost = INT64_MAX;
        for (size_t i = 0; i < slots.size(); ++i) {
            const Role r = slots[i].role;
            if (role >= 0 ? r != Role(role) : (r == Role::Keep || r == Role::Door || (ring && r == Role::Any))) continue;
            if (!open_slot(spot, int(i), p)) continue;
            int64_t c = span(minds_[size_t(p)].p, slots[i].p);
            if (twin_of(p) && !beside(spot, int(i), p)) c += 100000;
            if (c < cost) { cost = c; best = int(i); }
        }
        return best;
    }
    bool twin_of(int p) const { return size_t(p) < base_.size() && twin_[size_t(p)] >= 0; }
    // La place d'à côté pour l'autre, quand elle est libre : zéro si aucune, sinon son rang plus un.
    int beside(int spot, int slot, int p) const {
        const auto& slots = plan.spots[size_t(spot)].slots;
        int best = -1;
        int64_t cost = 1500;
        for (size_t i = 0; i < slots.size(); ++i) {
            if (int(i) == slot || slots[i].role != slots[size_t(slot)].role || !open_slot(spot, int(i), p)) continue;
            const int64_t d = span(slots[i].p, slots[size_t(slot)].p);
            if (d < cost) { cost = d; best = int(i); }
        }
        return best + 1;
    }

    struct Trip { Ms arrive = 0; int64_t length = 0; int way = 0, steps = 0; bool ok = false; };
    int pace(int p, bool run, Ms t) const {
        const Person& me = out.people[size_t(p)];
        int64_t v = me.pace;
        if (run) v = v * (me.age == Age::Elder ? 14 : twin_of(p) ? 15 : 19) / 10;   // à deux, on court au pas du plus lent
        else if (rain(t) >= 2) v = v * 118 / 100;
        if (heavy(minds_[size_t(p)].carry, table)) v = v * 88 / 100;
        return int(v);
    }
    Trip trip(int p, Ms t, P3 to, int node, int speed) {
        const Mind& m = minds_[size_t(p)];
        Trip r;
        r.way = int(way_.size());
        const int64_t straight = span(m.p, to);
        if (straight <= 300 && m.node == node) { r.arrive = t; r.ok = true; return r; }
        int64_t inner;
        if (!routes_.path(m.node, node, nodes_, edges_, inner)) return r;
        int64_t far = span(m.p, plan.nodes[size_t(nodes_[0])].p);
        for (size_t i = 0; i < nodes_.size(); ++i) {
            Way w;
            w.node = nodes_[i];
            if (i) far += plan.edges[size_t(edges_[i - 1])].length;
            w.far = int32_t(far);
            w.half = plan.nodes[size_t(w.node)].half;
            if (i) w.half = std::min(w.half, plan.edges[size_t(edges_[i - 1])].half);
            if (i + 1 < nodes_.size()) w.half = std::min(w.half, plan.edges[size_t(edges_[i])].half);
            way_.push_back(w);
        }
        r.length = far + span(plan.nodes[size_t(nodes_.back())].p, to);
        r.steps = int(nodes_.size());
        r.arrive = t + r.length * 1000 / speed + 260;
        r.ok = true;
        return r;
    }
    // Le temps de rentrer pour l'aube, au pas ordinaire et avec de la marge.
    Ms homeward(int p, int node) {
        int spot, slot;
        anchor_of(p, spot, slot);
        const int to = plan.spots[size_t(spot)].slots[size_t(slot)].node;
        const int64_t d = routes_.distance(node, to);
        return d * 1000 / (int64_t(rush_ ? pace(p, true, start_) : out.people[size_t(p)].pace) * 86 / 100) + 5200;
    }
    // Une porte laisse sortir une personne à la fois : la classe sort en file, pas en paquet.
    Ms outside(int p, Ms t, int spot, int slot) const {
        const Mind& m = minds_[size_t(p)];
        if (!m.inside || m.spot < 0 || (m.spot == spot && plan.spots[size_t(spot)].slots[size_t(slot)].role == Role::Door)) return t;
        return std::max(t, door_[size_t(m.spot)]);
    }
    void through(int p, Ms asked, Ms t) {
        const Mind& m = minds_[size_t(p)];
        if (!m.inside || m.spot < 0) return;
        if (t > asked) { Leg l; l.from = asked; l.until = t; l.spot = m.spot; l.slot = int16_t(door(m.spot)); l.act = uint8_t(table.idle); l.flags = kInside; push(p, l); }
        door_[size_t(m.spot)] = t + (twin_of(p) ? 1100 : 750);
    }
    void walk(int p, Ms t, const Trip& w, int spot, int slot, int side, const Stay& s) {
        if (!w.length) return;
        Leg l;
        l.from = t; l.until = w.arrive; l.at = minds_[size_t(p)].p;
        l.spot = spot; l.slot = int16_t(slot); l.side = int16_t(side);
        l.way = w.way; l.steps = w.steps; l.length = int32_t(w.length); l.full = int32_t(w.arrive - t);
        l.flags = uint8_t(kWalk | (s.run ? kRun : 0));
        l.act = uint8_t(s.act);
        const int carried = minds_[size_t(p)].carry;
        l.prop = uint8_t(carried ? carried : s.hold >= 0 && s.hold != table.mug && s.hold != table.bread ? s.hold : 0);
        l.why = s.why; l.habit = int16_t(s.habit);
        push(p, l);
    }
    // Va à une place et s'y tient. Faux si l'on n'y arrive pas, ou si l'on ne pourrait plus rentrer avant l'aube.
    bool go(int p, Ms t, int spot, int slot, const Stay& s) {
        Mind& m = minds_[size_t(p)];
        const Slot& target = plan.spots[size_t(spot)].slots[size_t(slot)];
        const size_t mark = way_.size();
        const Ms asked = t;
        t = outside(p, t, spot, slot);
        const Trip w = trip(p, t, target.p, target.node, pace(p, s.run, t));
        if (!w.ok) { way_.resize(mark); return false; }
        int aspot, aslot;
        anchor_of(p, aspot, aslot);
        const bool home = spot == aspot && (s.inside ? !night_post(p) : slot == aslot);
        Ms leave = s.whole ? limit_ : w.arrive + between(p, s.lo, s.hi);
        if (leave > limit_) leave = limit_ + (place.custom == "on_time" ? Ms(roll(p, 600)) : Ms(roll(p, 4000)));
        leave = std::max(leave, w.arrive + 1200);
        if (!home && leave > end_ - 10 * kHour) {
            const Ms back = homeward(p, target.node);
            if (w.arrive + 1200 + back > end_) { way_.resize(mark); return false; }
            leave = std::min(leave, end_ - back);
        }
        if (home && w.arrive > end_) { way_.resize(mark); return false; }
        const int side = twin_of(p) && !s.inside ? beside(spot, slot, p) - 1 : -1;
        through(p, asked, t);
        walk(p, t, w, spot, slot, side, s);
        Leg l;
        l.from = w.arrive; l.until = std::min(leave, end_); l.spot = spot; l.slot = int16_t(slot); l.side = int16_t(side);
        l.act = uint8_t(s.act); l.flags = uint8_t(s.inside ? kInside : 0); l.why = s.why; l.habit = int16_t(s.habit);
        l.prop = uint8_t(s.hold >= 0 ? s.hold : m.carry);
        push(p, l);
        m.p = target.p; m.node = target.node; m.spot = spot; m.slot = slot; m.side = side; m.inside = s.inside; m.gone = false;
        m.asleep = s.inside && s.act == table.sleep;
        m.carry = std::max(0, s.then);
        if (!s.inside) { owner_[size_t(offset_[size_t(spot)] + slot)] = p; if (side >= 0) owner_[size_t(offset_[size_t(spot)] + side)] = p; }
        next_at(p, leave);
        return true;
    }
    bool enter(int p, Ms t, int spot, const Stay& s) { Stay i = s; i.inside = true; return go(p, t, spot, door(spot), i); }
    // Quand il n'est plus temps de rien : chez soi, ou à son poste, jusqu'à l'aube.
    void anchor(int p, Ms t) {
        int spot, slot;
        anchor_of(p, spot, slot);
        limit_ = end_;
        Stay s;
        s.whole = true;
        s.inside = !night_post(p);
        s.act = s.inside ? table.sleep : table.stand;
        s.hold = s.inside ? -1 : table.lance;
        s.why = s.inside ? Why::Life : Why::Work;
        s.run = rush_;
        if (go(p, t, spot, slot, s)) return;
        s.run = true;
        ++out.hurried;
        if (go(p, t, spot, slot, s)) return;
        // Ne devrait jamais arriver : on le compte, et on finit la journée où l'on est.
        ++out.stranded;
        Leg l;
        l.from = t; l.until = end_; l.spot = minds_[size_t(p)].spot; l.slot = int16_t(minds_[size_t(p)].slot); l.act = uint8_t(table.idle);
        push(p, l);
        next_at(p, end_);
    }
    // Entre dans une ronde qui tourne : on attend sa place au bord, on repart quand elle repasse devant une sortie.
    bool join_ring(int p, Ms t, int spot, const Stay& s) {
        Mind& m = minds_[size_t(p)];
        const Spot& r = plan.spots[size_t(spot)];
        const int n = moving_slots(r);
        const Ms beat = ring_beat(r);
        if (n < 3 || beat <= 0) return false;
        int k = 0;
        int64_t cost = INT64_MAX;
        for (int i = 0; i < n; ++i) { const int64_t c = span(m.p, r.slots[size_t(i)].p); if (c < cost) { cost = c; k = i; } }
        const size_t mark = way_.size();
        const Slot& in = r.slots[size_t(k)];
        const Ms asked = t;
        t = outside(p, t, spot, k);
        const Trip w = trip(p, t, in.p, in.node, pace(p, s.run, t));
        if (!w.ok) { way_.resize(mark); return false; }
        Ms e = (w.arrive + beat - 1) / beat;
        int v = -1, tries = 0;
        for (; tries < 6; ++tries, ++e) {
            v = int(floor_mod(k - e, n));
            if (open_slot(spot, v, p) && (!twin_of(p) || open_slot(spot, (v + 1) % n, p))) break;
        }
        if (tries == 6) { way_.resize(mark); return false; }
        const Ms join = e * beat;
        Ms last = std::max(join + 2 * beat, std::min(join + between(p, s.lo, s.hi), limit_) / beat * beat);
        if (last > end_ - 10 * kHour) {
            const Ms back = homeward(p, in.node) + int64_t(r.radius) * 3;
            if (join + 2 * beat + back > end_) { way_.resize(mark); return false; }
            last = std::min(last, (end_ - back) / beat * beat);
        }
        const int side = twin_of(p) ? (v + 1) % n : -1;
        const int rim = twin_of(p) ? (k + 1) % n : -1;     // à deux, l'autre entre par la place voisine
        through(p, asked, t);
        walk(p, t, w, spot, k, rim, s);
        Leg l;
        l.from = w.arrive; l.until = join; l.spot = spot; l.slot = int16_t(k); l.side = int16_t(rim); l.act = uint8_t(table.gesture("cheer")); l.why = s.why; l.habit = int16_t(s.habit);
        push(p, l);
        l.from = join; l.until = last; l.slot = int16_t(v); l.side = int16_t(side); l.act = uint8_t(s.act); l.flags = kRing;
        push(p, l);
        const int leave = int(floor_mod(v + last / beat, n));
        m.p = r.slots[size_t(leave)].p; m.node = r.slots[size_t(leave)].node;
        m.spot = spot; m.slot = v; m.side = side; m.inside = false; m.gone = false; m.asleep = false; m.carry = 0;
        owner_[size_t(offset_[size_t(spot)] + v)] = p;
        if (side >= 0) owner_[size_t(offset_[size_t(spot)] + side)] = p;
        next_at(p, last);
        return true;
    }

    // ---- Choisir un endroit ----------------------------------------------------------------------------------------------
    const std::vector<int32_t>& tour(const Where& w) {
        for (auto& t : tours_) if (t.where->kind == w.kind && t.where->tags == w.tags && t.where->counter == w.counter) return t.spots;
        Tour t;
        t.where = &w;
        std::vector<int32_t> left;
        for (int32_t s : plan.of[size_t(w.kind)]) if (matches(plan, s, w)) left.push_back(s);
        P3 at = plan.nodes[0].p;
        while (!left.empty()) {                            // toujours le plus proche voisin : une tournée que l'on suit à pied
            size_t best = 0;
            int64_t cost = INT64_MAX;
            for (size_t i = 0; i < left.size(); ++i) { const int64_t c = estimate(at, plan.spots[size_t(left[i])].p); if (c < cost) { cost = c; best = i; } }
            t.spots.push_back(left[best]);
            at = plan.spots[size_t(left[best])].p;
            left.erase(left.begin() + int64_t(best));
        }
        tours_.push_back(t);
        return tours_.back().spots;
    }
    bool pick(int p, Ms t, const Step& s, int& spot, int& slot) {
        Mind& m = minds_[size_t(p)];
        const Person& me = out.people[size_t(p)];
        const auto fits = [&](int c, int& chosen) {
            if (!usable(c, t)) return false;
            chosen = free_slot(c, s.role, p);
            return chosen >= 0;
        };
        const auto& all = plan.of[size_t(s.at.kind)];
        if (s.pick == Pick::Post) {
            if (me.post < 0 || !matches(plan, me.post, s.at)) { Step near = s; near.pick = Pick::Near; return pick(p, t, near, spot, slot); }
            spot = me.post;
            if (!usable(spot, t)) return false;
            if (me.post_slot >= 0 && (s.role < 0 || Role(s.role) == Role::Keep)) { slot = me.post_slot; return open_slot(spot, slot, p); }
            return fits(spot, slot) || (s.role == int(Role::Keep) && [&] { slot = free_slot(spot, int(Role::Front), p); return slot >= 0; }());
        }
        if (s.pick == Pick::Next) {
            const std::vector<int32_t>& list = tour(s.at);
            if (list.empty()) return false;
            const int64_t a = int64_t(me.rank) * int64_t(list.size()) / me.ranks, b = std::max(a + 1, (int64_t(me.rank) + 1) * int64_t(list.size()) / me.ranks);
            const bool once = s.act == table.light || s.act == table.snuff;
            for (int64_t tries = 0; tries < b - a; ++tries) {
                const int64_t turn = m.turn++;
                if (once && turn >= b - a) return false;
                spot = list[size_t((a + turn % (b - a)) % int64_t(list.size()))];
                if (fits(spot, slot)) return true;
            }
            return false;
        }
        if (s.pick == Pick::Any) {
            // N'importe lequel, mais pas à l'autre bout de la ville : le plus proche de quelques-uns tirés au hasard.
            if (all.empty()) return false;
            int64_t cost = INT64_MAX;
            spot = -1;
            const int draws = 3 + int(all.size() / 24);
            for (int k = 0; k < draws; ++k) {
                const int32_t c = all[roll(p, uint32_t(all.size()))];
                int chosen;
                if (!matches(plan, c, s.at)) continue;
                const int64_t v = estimate(m.p, plan.spots[size_t(c)].p);
                if (v < cost && fits(c, chosen)) { cost = v; spot = c; slot = chosen; }
            }
            if (spot >= 0) return true;
            const size_t first = roll(p, uint32_t(all.size()));
            for (size_t i = 0; i < all.size(); ++i) {
                spot = all[(first + i) % all.size()];
                if (matches(plan, spot, s.at) && fits(spot, slot)) return true;
            }
            return false;
        }
        if (s.pick == Pick::Site) {
            std::vector<int32_t> sites;
            for (auto& f : facts_) if (f.what == What::Site && f.from <= t && t < f.until && f.spot >= 0) sites.push_back(f.spot);
            for (size_t i = 0; i < sites.size(); ++i) { spot = sites[(size_t(me.rank) + i) % sites.size()]; slot = free_slot(spot, s.role, p); if (slot >= 0) return true; }
            // Pas de chantier : on entretient les maisons.
            const auto& homes = plan.of[size_t(Kind::Home)];
            if (homes.empty()) return false;
            const size_t first = roll(p, uint32_t(homes.size()));
            for (size_t i = 0; i < homes.size(); ++i) { spot = homes[(first + i) % homes.size()]; if (usable(spot, t) && (slot = free_slot(spot, int(Role::Any), p)) >= 0) return true; }
            return false;
        }
        int64_t cost = INT64_MAX;
        spot = -1;
        for (int32_t c : all) {
            if (!matches(plan, c, s.at)) continue;
            const int64_t v = estimate(m.p, plan.spots[size_t(c)].p) + int64_t(roll(p, 7000));
            int chosen;
            if (v < cost && fits(c, chosen)) { cost = v; spot = c; slot = chosen; }
        }
        return spot >= 0;
    }
    bool nearest_door(int p, Ms t, int& spot) const {
        const Mind& m = minds_[size_t(p)];
        const Person& me = out.people[size_t(p)];
        int64_t cost = INT64_MAX;
        spot = -1;
        for (Kind k : {Kind::Home, Kind::Shop}) for (int32_t c : plan.of[size_t(k)]) {
            const Spot& s = plan.spots[size_t(c)];
            if (s.slots[size_t(door(c))].role != Role::Door || !usable(c, t)) continue;
            const int64_t v = estimate(m.p, s.slots[size_t(door(c))].p) - (c == me.home ? 25000 : 0);
            if (v < cost) { cost = v; spot = c; }
        }
        return spot >= 0;
    }

    // ---- Décider ---------------------------------------------------------------------------------------------------------
    void decide(int p, Ms t) {
        if (t >= end_) return;
        Mind& m = minds_[size_t(p)];
        const Person& me = out.people[size_t(p)];
        release(p);
        const Fact* alarm = active(What::Alarm, t);
        rush_ = alarm != nullptr;
        while (size_t(m.moment) + 1 < m.day.size() && m.day[size_t(m.moment) + 1].at <= t + 1500) { ++m.moment; m.step = 0; m.turn = 0; m.eaten = false; m.sheltered = false; }
        limit_ = size_t(m.moment) + 1 < m.day.size() ? m.day[size_t(m.moment) + 1].at : end_;
        if (t > end_ - 10 * kHour && !m.gone && t + homeward(p, m.node) + 1500 >= end_) return anchor(p, t);
        if (me.guest >= 0) return visitor(p, t);
        if (alarm && alarmed(p, t, *alarm)) return;
        if (m.cheer) { m.cheer = false; if (hurrah(p, t)) return; }
        const Moment now = m.day[size_t(m.moment)];
        if (const Fact* f = active(What::Feast, t)) if (joins(p, *f, now, t) && festive(p, t, *f)) return;
        if (now.habit >= 0 && habit(p, t, now.habit)) return;
        switch (now.act) {
            case Block::Sleep: return bed(p, t);
            case Block::Home: return at_home(p, t);
            case Block::Meal: return meal(p, t);
            case Block::Free: return idle_time(p, t);
            case Block::Away: return away(p, t);
            case Block::School: return school(p, t);
            case Block::Play: return play(p, t);
            case Block::Work: case Block::Prowl: return work(p, t, now.cycle);
        }
    }
    void bed(int p, Ms t) {
        Stay s;
        s.act = table.sleep; s.whole = true;
        if (!enter(p, t, out.people[size_t(p)].home, s)) anchor(p, t);
    }
    void at_home(int p, Ms t) {
        const Person& me = out.people[size_t(p)];
        Stay s;
        if (roll(p, 100) < 72 || rain(t)) {
            s.act = roll(p, 2) ? table.cook : table.rest; s.lo = 30000; s.hi = 90000;
            if (enter(p, t, me.home, s)) return;
        } else {
            s.act = table.lean; s.lo = 18000; s.hi = 45000;
            const int slot = free_slot(me.home, int(Role::Any), p);
            if (slot >= 0 && go(p, t, me.home, slot, s)) return;
            s.act = table.rest;
            if (enter(p, t, me.home, s)) return;
        }
        anchor(p, t);
    }
    void meal(int p, Ms t) {
        Mind& m = minds_[size_t(p)];
        const Person& me = out.people[size_t(p)];
        Stay s;
        s.act = table.eat; s.why = Why::Meal; s.lo = 45000; s.hi = 95000;
        if (m.eaten) { if (roll(p, 100) < 45) return at_home(p, t); return idle_time(p, t); }
        m.eaten = true;
        const uint32_t r = roll(p, 100);
        const bool wet = rain(t) > 0, grown = me.age == Age::Adult;
        if (!wet && grown && r >= 45) {
            Step to;
            to.pick = Pick::Near;
            int spot, slot;
            if (r < 68) {
                to.at.kind = Kind::Shop; to.at.tags = {"tavern"}; to.role = int8_t(Role::Front); s.hold = table.mug;
                for (bool counter : {false, true}) { to.at.counter = counter; if (pick(p, t, to, spot, slot) && go(p, t, spot, slot, s)) return; }
            }
            to.at = Where(); to.at.kind = r % 2 ? Kind::Bench : Kind::View; to.role = -1; s.hold = table.bread; s.act = r % 2 ? table.sit : table.eat;
            if (pick(p, t, to, spot, slot) && go(p, t, spot, slot, s)) return;
            s.act = table.eat; s.hold = -1;
        }
        if (!enter(p, t, me.home, s)) anchor(p, t);
    }
    void away(int p, Ms t) {
        Mind& m = minds_[size_t(p)];
        const Person& me = out.people[size_t(p)];
        if (m.gone || (m.spot == me.post && !m.inside)) return gone(p, t, limit_, Why::Work);
        int gate = me.post;
        if (gate < 0 || plan.spots[size_t(gate)].kind != Kind::Gate) { if (plan.of[size_t(Kind::Gate)].empty()) return idle_time(p, t); gate = plan.of[size_t(Kind::Gate)][0]; }
        Stay s;
        s.act = table.stand; s.why = Why::Work; s.lo = s.hi = 1200; s.hold = table.prop(job(p).id == "gatherer" ? "basket" : "rod");
        if (limit_ - t < 40000 || !pass(p, t, gate, s)) idle_time(p, t);
    }
    // Rejoint une porte de la ville sans y retenir de place : on ne fait que passer.
    bool pass(int p, Ms t, int gate, const Stay& s) {
        if (!go(p, t, gate, 0, s)) return false;
        Mind& m = minds_[size_t(p)];
        release(p);
        m.legs.back().flags |= kPass;
        m.spot = gate; m.slot = -1;
        return true;
    }
    void visitor(int p, Ms t) {
        Mind& m = minds_[size_t(p)];
        const Fact* f = own_caravan(p);
        if (!f || t >= f->until) {
            if (m.gone || (m.spot == f->spot && m.slot < 0 && !m.inside)) return gone(p, t, end_, Why::Life);
            limit_ = end_;
            Stay s;
            s.act = table.gesture("wave"); s.lo = s.hi = 1200; s.why = Why::Work; s.hold = table.prop("sack");
            if (!pass(p, t, f->spot, s)) gone(p, t, end_, Why::Life);
            return;
        }
        m.gone = false;
        if (const Fact* a = active(What::Alarm, t)) if (alarmed(p, t, *a)) return;
        limit_ = end_;
        const Ms clock = t - at_clock(out.number, 0) + kDay;
        if (clock < 6 * kHour || clock > 23 * kHour) {
            Stay s;
            s.act = table.sleep; s.lo = 60000; s.hi = 120000;
            if (enter(p, t, out.people[size_t(p)].home, s)) return;
        }
        work(p, t, 0);
    }
    bool habit(int p, Ms t, int index) {
        for (auto& n : named) if (n.who == out.people[size_t(p)].who) {
            const Step& st = n.habits[size_t(index)].step;
            Stay s;
            s.act = st.act; s.hold = st.hold; s.then = st.then; s.lo = st.lo; s.hi = st.hi; s.why = Why::Habit; s.habit = index;
            int spot, slot;
            if (rain(t) >= 2 && !minds_[size_t(p)].brave) return false;
            if (st.at.kind == Kind::Ring && st.act == table.gesture("dance")) { const Fact none; (void)none; for (int32_t r : plan.of[size_t(Kind::Ring)]) if (matches(plan, r, st.at) && join_ring(p, t, r, s)) return true; return false; }
            return pick(p, t, st, spot, slot) && go(p, t, spot, slot, s);
        }
        return false;
    }
    void work(int p, Ms t, int cycle) {
        Mind& m = minds_[size_t(p)];
        const Trade& me = job(p);
        if (size_t(cycle) >= me.cycles.size()) return idle_time(p, t);
        const auto& steps = me.cycles[size_t(cycle)];
        const int wet = rain(t);
        for (size_t tries = 0; tries < steps.size(); ++tries) {
            const Step& st = steps[size_t(m.step) % steps.size()];
            ++m.step;
            Stay s;
            s.act = st.act; s.hold = st.hold; s.then = st.then; s.lo = st.lo; s.hi = st.hi;
            s.why = st.pick == Pick::Site && active(What::Site, t) ? Why::Site : Why::Work;
            const bool indoors = (st.at.kind == Kind::Shop && !st.at.counter && st.role < 0) || (st.at.kind == Kind::Home && st.role < 0);
            if (indoors) {
                int spot = out.people[size_t(p)].post;
                if (spot < 0 || !matches(plan, spot, st.at)) { int slot; Step d = st; d.role = int8_t(Role::Door); d.pick = Pick::Near; if (!pick(p, t, d, spot, slot)) continue; }
                if (usable(spot, t) && enter(p, t, spot, s)) return;
                continue;
            }
            int spot, slot;
            if (!pick(p, t, st, spot, slot)) continue;
            if (wet >= 2 && !m.brave && !plan.spots[size_t(spot)].roof && !me.prompt && roll(p, 100) < (wet >= 3 ? 92u : 62u)) { if (take_cover(p, t)) return; continue; }
            if (go(p, t, spot, slot, s)) return;
        }
        // Rien à faire de son métier ici et maintenant.
        if (me.animal) return bed(p, t);
        idle_time(p, t);
    }
    bool take_cover(int p, Ms t) {
        Mind& m = minds_[size_t(p)];
        if (m.inside) return false;
        Stay s;
        s.act = table.shelter; s.why = Why::Rain; s.lo = 22000; s.hi = 60000; s.run = true;
        Step to;
        to.at.kind = Kind::Shelter; to.pick = Pick::Near;
        int spot, slot;
        if (!m.sheltered && pick(p, t, to, spot, slot) && estimate(m.p, plan.spots[size_t(spot)].p) < 30000) { m.sheltered = true; if (go(p, t, spot, slot, s)) return true; }
        s.act = table.rest;
        return nearest_door(p, t, spot) && enter(p, t, spot, s);
    }
    bool alarmed(int p, Ms t, const Fact& f) {
        Mind& m = minds_[size_t(p)];
        if (job(p).animal) return false;
        Stay s;
        s.why = Why::Alarm; s.run = true;
        if (m.brave) {
            s.act = table.stand; s.hold = table.lance; s.lo = 30000; s.hi = 60000;
            const P3 at = plan.spots[size_t(std::max(0, f.spot))].p;
            const Person& me = out.people[size_t(p)];
            if (f.spot >= 0) {
                for (int role : {int(Role::Front), int(Role::Keep)}) { const int slot = free_slot(f.spot, role, p); if (slot >= 0 && go(p, t, f.spot, slot, s)) return true; }
                // La porte est tenue : on se poste tout autour.
                std::pair<int64_t, int32_t> best[6];
                for (auto& b : best) b = {INT64_MAX, -1};
                for (size_t c = 0; c < plan.spots.size(); ++c) {
                    const Kind k = plan.spots[c].kind;
                    if (k != Kind::Lamp && k != Kind::Sign && k != Kind::Circle && k != Kind::Crate && k != Kind::View && k != Kind::Bench) continue;
                    if (!usable(int(c), t) || free_slot(int(c), -1, p) < 0) continue;
                    const int64_t d = estimate(at, plan.spots[c].p);
                    for (int i = 0; i < 6; ++i) if (d < best[i].first) { for (int j = 5; j > i; --j) best[j] = best[j - 1]; best[i] = {d, int32_t(c)}; break; }
                }
                for (int i = 0; i < 6; ++i) { const int c = best[size_t((i + me.rank) % 6)].second; if (c >= 0 && go(p, t, c, free_slot(c, -1, p), s)) return true; }
            }
            return false;
        }
        s.act = table.hide; s.lo = 40000; s.hi = 90000;
        if (m.gone) return false;
        if (m.inside) { s.run = false; if (m.asleep) return false; return enter(p, t, m.spot, s); }
        int spot;
        return nearest_door(p, t, spot) && enter(p, t, spot, s);
    }
    bool hurrah(int p, Ms t) {
        Mind& m = minds_[size_t(p)];
        if (m.inside || m.spot < 0 || m.slot < 0 || plan.spots[size_t(m.spot)].kind == Kind::Ring || !open_slot(m.spot, m.slot, p)) return false;
        Stay s;
        s.act = table.gesture("cheer"); s.lo = 5000; s.hi = 9000; s.why = Why::Site;
        return go(p, t, m.spot, m.slot, s);
    }
    void school(int p, Ms t) {
        const Person& me = out.people[size_t(p)];
        int spot = -1;
        int64_t cost = INT64_MAX;
        for (int32_t c : plan.of[size_t(Kind::Shop)]) if (plan.spots[size_t(c)].tag == "school" && plan.spots[size_t(c)].piece >= 0 && usable(c, t)) {
            const int64_t v = estimate(plan.spots[size_t(me.home)].p, plan.spots[size_t(c)].p);
            if (v < cost) { cost = v; spot = c; }
        }
        Stay s;
        s.act = table.learn; s.why = Why::School; s.whole = true;
        if (spot >= 0 && enter(p, t, spot, s)) return;
        // Un village sans école : on aide au jardin, ou l'on joue.
        play(p, t);
    }
    void play(int p, Ms t) {
        if (rain(t)) { if (!minds_[size_t(p)].inside && take_cover(p, t)) return; return at_home(p, t); }
        Stay s;
        s.act = table.gesture("chase"); s.why = Why::Leisure; s.lo = 35000; s.hi = 80000; s.run = roll(p, 2) == 0 && !twin_of(p);
        if (roll(p, 100) < 62) for (int32_t r : plan.of[size_t(Kind::Ring)]) if (plan.spots[size_t(r)].tag == "play" && usable(r, t) && join_ring(p, t, r, s)) return;
        idle_time(p, t);
    }

    // ---- Le temps libre --------------------------------------------------------------------------------------------------
    int hour(Ms t) const { return int((t - at_clock(out.number, 0) + kDay) / kHour); }       // 3 à 27
    bool someone_home(int spot, Ms t, int but) const {
        for (size_t q = 0; q < minds_.size(); ++q) {
            const Mind& m = minds_[q];
            if (int(q) == but || !m.inside || m.asleep || m.spot != spot || m.legs.empty()) continue;
            const Leg& l = m.legs.back();
            if ((l.flags & kInside) && l.from <= t && t < l.until) return true;
        }
        return false;
    }
    bool staffed(int spot, Ms t) const {
        const auto& slots = plan.spots[size_t(spot)].slots;
        for (size_t i = 0; i < slots.size(); ++i) {
            if (slots[i].role != Role::Keep) continue;
            const int32_t q = owner_[size_t(offset_[size_t(spot)]) + i];
            if (q >= 0 && !minds_[size_t(q)].legs.empty() && minds_[size_t(q)].legs.back().from <= t) return true;
        }
        return false;
    }
    void idle_time(int p, Ms t) { if (!leisure(p, t, nullptr)) at_home_or_anchor(p, t); }
    void at_home_or_anchor(int p, Ms t) {
        Stay s;
        s.act = table.rest; s.lo = 25000; s.hi = 60000;
        if (!enter(p, t, out.people[size_t(p)].home, s)) anchor(p, t);
    }
    bool leisure(int p, Ms t, const Fact* feast) {
        Mind& m = minds_[size_t(p)];
        const Person& me = out.people[size_t(p)];
        const int h = hour(t), wet = rain(t);
        if (m.visit >= 0) {                                // on a frappé : si quelqu'un est là, on entre un moment
            const int at = m.visit;
            m.visit = -1;
            Stay s;
            s.act = table.talk; s.lo = 40000; s.hi = 90000; s.why = Why::Leisure;
            if (someone_home(at, t, p) && enter(p, t, at, s)) return true;
        }
        if (wet && !m.inside && !m.sheltered && roll(p, 100) < 70 && take_cover(p, t)) return true;
        const P3 heart = feast && feast->spot >= 0 ? plan.spots[size_t(feast->spot)].p : m.p;
        struct Best { int64_t score; int fun, spot, slot; } best = {-100000, -1, -1, -1};
        for (size_t i = 0; i < table.fun.size(); ++i) {
            const Fun& f = table.fun[i];
            if (h < f.from || h >= f.until || (f.adult && me.age == Age::Child) || (f.child && me.age != Age::Child) || (f.feast && !feast) || (wet && f.dry)) continue;
            int64_t worth = f.base * 10 + f.like[size_t(me.temper)] * 10 + (me.age == Age::Elder ? f.elder * 10 : 0) + int64_t(roll(p, 64));
            if (int(i) == m.fun) worth -= 70;
            if (int(i) == m.fun_before) worth -= 30;
            if (feast) worth += f.feast ? 90 : f.id == "music" || f.id == "shopping" || f.id == "mug" ? 35 : -20;
            const auto weigh = [&](int c) {
                if (!usable(c, t) || (f.open && !staffed(c, t))) return;
                int slot;
                const bool ring = plan.spots[size_t(c)].kind == Kind::Ring && f.role < 0;
                if (f.inside || ring) slot = f.inside ? door(c) : 0;
                else if ((slot = free_slot(c, f.role, p)) < 0) return;
                int64_t v = worth - estimate(m.p, plan.spots[size_t(c)].p) / 480;
                if (feast) v -= estimate(heart, plan.spots[size_t(c)].p) / 260;
                if (f.friends) {
                    int there = 0;
                    const size_t from = size_t(offset_[size_t(c)]), until = size_t(offset_[size_t(c) + 1]);
                    for (size_t s = from; s < until; ++s) if (owner_[s] >= 0) { ++there; for (int32_t q : me.friends) if (q == owner_[s]) v += 26; }
                    v += plan.spots[size_t(c)].kind == Kind::Circle ? (there ? 16 : -26) : 0;
                }
                if (v > best.score) best = {v, int(i), c, slot};
            };
            if (f.own_home) weigh(me.home);
            else if (f.friend_home) { const int32_t q = me.friends[roll(p, 3)]; if (q >= 0 && out.people[size_t(q)].home != me.home) weigh(out.people[size_t(q)].home); }
            else {
                std::pair<int64_t, int32_t> near[3] = {{INT64_MAX, -1}, {INT64_MAX, -1}, {INT64_MAX, -1}};
                for (int32_t c : plan.of[size_t(f.at.kind)]) {
                    if (!matches(plan, c, f.at) || (f.inside && plan.spots[size_t(c)].slots[size_t(door(c))].role != Role::Door)) continue;
                    const int64_t d = estimate(feast ? heart : m.p, plan.spots[size_t(c)].p) + int64_t(roll(p, 16000));
                    for (int k = 0; k < 3; ++k) if (d < near[k].first) { for (int j = 2; j > k; --j) near[j] = near[j - 1]; near[k] = {d, c}; break; }
                }
                for (auto& n : near) if (n.second >= 0) weigh(n.second);
            }
        }
        if (best.fun < 0) return false;
        const Fun& f = table.fun[size_t(best.fun)];
        Stay s;
        s.act = f.act; s.hold = f.hold; s.then = f.then; s.lo = f.lo; s.hi = f.hi; s.why = feast ? Why::Feast : Why::Leisure;
        const bool ring = plan.spots[size_t(best.spot)].kind == Kind::Ring && f.role < 0;
        const bool went = f.inside ? enter(p, t, best.spot, s) : ring ? join_ring(p, t, best.spot, s) : go(p, t, best.spot, best.slot, s);
        m.fun_before = m.fun; m.fun = int16_t(best.fun);   // même manqué : on n'insiste pas deux fois de suite
        if (went && f.friend_home) m.visit = best.spot;
        return went;
    }
    bool joins(int p, const Fact& f, const Moment& now, Ms t) const {
        const Person& me = out.people[size_t(p)];
        const Trade& j = job(p);
        if (minds_[size_t(p)].brave || j.animal || j.night || j.id == "taverner" || j.id == "server" || j.id == "musician" || rain(t) >= 2) return false;
        if (now.act == Block::Away || now.act == Block::School) return false;
        const std::string& temper = table.tempers[size_t(me.temper)];
        const int keen = 78 + (temper == "sociable" || temper == "glutton" ? 15 : 0) - (temper == "loner" || temper == "grumpy" ? 34 : 0);
        if (int(key(seed_, 9203, f.id, me.key) % 100) >= keen) return false;
        if (now.act == Block::Sleep) return !minds_[size_t(p)].asleep && hour(t) < (me.age == Age::Child ? 22 : 26);
        return !(j.goods && now.act == Block::Work);       // les marchands ont mieux à faire : c'est leur meilleur jour
    }
    bool festive(int p, Ms t, const Fact& f) { return leisure(p, t, &f); }

    // ---- Ce qui interrompt ------------------------------------------------------------------------------------------------
    void ring_bell(int f, int p) {
        const Fact& a = facts_[size_t(f)];
        const Person& me = out.people[size_t(p)];
        if (me.twin >= 0 || me.fixed || a.what == What::Built) return;
        if (a.what == What::Caravan && me.guest != a.id) return;
        const Ms slow = a.what == What::Alarm ? 300 + Ms(dice(p, 3, a.id) % 2600) : a.what == What::Rain ? 800 + Ms(dice(p, 3, a.id) % 7000) : a.what == What::Caravan ? me.rank * 2100 : 600 + Ms(dice(p, 3, a.id) % 14000);
        if (a.from > start_ && a.from + slow < end_ && a.what != What::Caravan) queue_.push({a.from + slow, p, 0, f, true});
        if (a.until > start_ && a.until + slow < end_) queue_.push({a.until + slow, p, 0, f, false});
    }
    void hear(const Event& e) {
        const int p = e.who;
        Mind& m = minds_[size_t(p)];
        const Fact& f = facts_[size_t(e.fact)];
        if (m.legs.empty()) return;
        size_t i = m.legs.size();
        while (i > 0 && m.legs[i - 1].from > e.at) --i;
        if (!i) return;
        const Leg& now = m.legs[i - 1];
        const bool outdoors = !(now.flags & (kInside | kGone));
        bool cares = false;
        switch (f.what) {
            case What::Alarm: cares = e.begins ? (m.brave && !(now.flags & kGone)) || outdoors : now.why == Why::Alarm; break;
            case What::Rain: cares = e.begins ? outdoors && !m.brave && now.why != Why::Alarm && !(now.spot >= 0 && !(now.flags & kWalk) && plan.spots[size_t(now.spot)].roof) && (now.why != Why::Work || dice(p, 4, f.id) % 100 < 55) && !job(p).animal : now.why == Why::Rain; break;
            case What::Feast: cares = e.begins ? !m.asleep && !(now.flags & kGone) && joins(p, f, m.day[size_t(m.moment)], e.at) : now.why == Why::Feast; break;
            case What::Caravan: cares = !e.begins; break;
            case What::Site: cares = !e.begins && now.spot == f.spot && !(now.flags & kWalk); m.cheer = cares; break;
            case What::Shut: cares = e.begins && now.spot == f.spot; break;
            default: break;
        }
        if (!cares) return;
        cut(p, e.at, i);
        decide(p, e.at);
    }
    // Coupe court : les étapes d'après n'ont pas lieu, et l'on repart de l'endroit exact où l'on se trouve.
    void cut(int p, Ms t, size_t keep) {
        Mind& m = minds_[size_t(p)];
        release(p);
        m.legs.resize(keep);
        Leg& l = m.legs.back();
        l.until = t;
        m.inside = (l.flags & kInside) != 0;
        if (l.flags & kGone) return;
        const Spot& s = plan.spots[size_t(l.spot)];
        if (l.flags & kWalk) {
            const int64_t gone_by = l.length * (t - l.from) / std::max(1, l.full);
            int i = 0;
            while (i < l.steps && way_[size_t(l.way + i)].far <= gone_by) ++i;
            const Way* w = &way_[size_t(l.way)];
            const P3 a = i ? plan.nodes[size_t(w[i - 1].node)].p : l.at, b = i < l.steps ? plan.nodes[size_t(w[i].node)].p : s.slots[size_t(l.slot)].p;
            const int64_t fa = i ? w[i - 1].far : 0, fb = i < l.steps ? w[i].far : l.length, d = std::max<int64_t>(1, fb - fa), u = gone_by - fa;
            m.p = {int32_t(a.x + (int64_t(b.x) - a.x) * u / d), int32_t(a.y + (int64_t(b.y) - a.y) * u / d), int32_t(a.z + (int64_t(b.z) - a.z) * u / d)};
            m.node = i == 0 ? w[0].node : i == l.steps ? w[i - 1].node : (u * 2 < d ? w[i - 1].node : w[i].node);
            m.spot = l.spot; m.slot = -1; m.inside = false; m.asleep = false;
            m.carry = 0;
        } else if (l.flags & kRing) {
            m.p = ring_point(s, l.slot, t);
            const int n = moving_slots(s);
            m.node = s.slots[size_t(floor_mod(l.slot + t / ring_beat(s), n))].node;
            m.spot = l.spot; m.slot = -1;
        } else {
            m.p = s.slots[size_t(l.slot)].p; m.node = s.slots[size_t(l.slot)].node; m.spot = l.spot; m.slot = l.slot;
            m.asleep = m.inside && l.act == table.sleep;
            m.carry = 0;
        }
        if (l.until <= l.from) m.legs.pop_back();
    }

    void write() {
        out.first.assign(out.people.size() + 1, 0);
        for (size_t p = 0; p < minds_.size(); ++p) {
            out.first[p] = int32_t(out.legs.size());
            for (auto& l : minds_[p].legs) {
                Leg c = l;
                if (c.flags & kWalk) { c.way = int32_t(out.way.size()); for (int i = 0; i < l.steps; ++i) out.way.push_back(way_[size_t(l.way + i)]); }
                else if ((c.act == table.light || c.act == table.snuff) && plan.spots[size_t(c.spot)].kind == Kind::Lamp && c.until - c.from >= 1500) { Lamp v; v.at = c.from + 1500; v.spot = c.spot; v.on = c.act == table.light; out.lamps.push_back(v); }
                out.legs.push_back(c);
            }
        }
        out.first[out.people.size()] = int32_t(out.legs.size());
        std::sort(out.lamps.begin(), out.lamps.end(), [](const Lamp& a, const Lamp& b) { return a.at != b.at ? a.at < b.at : a.spot < b.spot; });
    }

public:
    std::vector<int32_t> twin_;                            // qui suit cette personne, -1 sinon
};

struct Mix {
    uint64_t h = 1469598103934665603ull;
    void i(int64_t v) { h = world::mix64(h ^ uint64_t(v)) * 1099511628211ull; }
};

}  // namespace

uint64_t Day::fingerprint() const {
    Mix m;
    m.i(number); m.i(int64_t(people.size())); m.i(hurried); m.i(stranded);
    for (auto& p : people) { m.i(p.key); m.i(p.trade); m.i(p.temper); m.i(p.accessory); m.i(p.home); m.i(p.post); m.i(p.post_slot); m.i(p.pace); m.i(p.twin); m.i(int64_t(p.look)); for (int32_t f : p.friends) m.i(f); }
    for (int32_t f : first) m.i(f);
    for (auto& l : legs) { m.i(l.from); m.i(l.until); m.i(l.spot); m.i(l.slot); m.i(l.side); m.i(l.act * 65536 + l.prop * 256 + l.flags); m.i(l.length); m.i(l.full); m.i(int(l.why)); m.i(l.at.x); m.i(l.at.y); m.i(l.at.z); }
    for (auto& w : way) { m.i(w.node); m.i(w.far); m.i(w.half); }
    for (auto& l : lamps) { m.i(l.at); m.i(l.spot * 2 + l.on); }
    return m.h;
}

bool Town::open(const Plan& p, const Trades& t, const PlaceRow& row, uint64_t world_seed) {
    *this = Town();
    plan = p; place = row; trades_ = &t;
    uint64_t h = world_seed;
    for (char c : row.id) h = world::mix64(h ^ uint64_t(uint8_t(c)));
    seed = h;
    for (auto& n : t.named) if (n.place == row.id) named.push_back(n);
    if (!plan.index()) { error = plan.error; return false; }
    routes_.reset(plan);
    Folk f;
    return settle(plan, t, place, seed, {}, f, error);
}

void Town::tell(const std::vector<Fact>& next) {
    // Une journée que rien de nouveau ne touche reste calculée.
    const auto same = [](const Fact& a, const Fact& b) { return a.id == b.id && a.what == b.what && a.from == b.from && a.until == b.until && a.spot == b.spot && a.amount == b.amount; };
    Ms from = kOpen;
    for (auto& a : next) { bool known = false; for (auto& b : facts_) known |= same(a, b); if (!known) from = std::min(from, a.from); }
    for (auto& b : facts_) { bool kept = false; for (auto& a : next) kept |= same(a, b); if (!kept) from = std::min(from, b.from); }
    facts_ = next;
    std::sort(facts_.begin(), facts_.end(), [](const Fact& a, const Fact& b) { return a.from != b.from ? a.from < b.from : a.id < b.id; });
    days_.erase(std::remove_if(days_.begin(), days_.end(), [&](const Day& d) { return day_start(d.number + 1) > from; }), days_.end());
}

const Folk& Town::folk(int64_t number) {
    std::vector<int32_t> built;
    for (auto& f : facts_) if (f.what == What::Built && f.from <= day_start(number) && day_start(number) < f.until) built.push_back(f.spot);
    std::sort(built.begin(), built.end());
    for (auto& f : folk_) if (f.first == built) return f.second;
    if (folk_.size() > 3) folk_.erase(folk_.begin());
    folk_.push_back({built, Folk()});
    std::string why;
    settle(plan, *trades_, place, seed, built, folk_.back().second, why);
    return folk_.back().second;
}

const Day& Town::day(int64_t number) {
    for (auto& d : days_) if (d.number == number) return d;
    if (days_.size() > 3) days_.erase(days_.begin());
    Day d;
    d.number = number;
    std::vector<Fact> near;                                // seuls comptent les faits qui touchent cette journée
    for (auto& f : facts_) if (f.from < day_start(number + 1) && f.until > day_start(number)) near.push_back(f);
    const Folk& f = folk(number);
    Sim sim(*this, routes_, f, near, d);
    sim.twin_.assign(f.people.size(), -1);
    for (size_t i = 0; i < f.people.size(); ++i) if (f.people[i].twin >= 0) sim.twin_[size_t(f.people[i].twin)] = int32_t(i);
    sim.run();
    ++computed_;
    days_.push_back(std::move(d));
    return days_.back();
}

const Fact* Town::active(What what, Ms t, int spot) const {
    for (auto& f : facts_) if (f.what == what && f.from <= t && t < f.until && (spot < 0 || f.spot == spot)) return &f;
    return nullptr;
}

int Town::leg_at(const Day& d, int person, Ms t) const {
    int lo = d.first[size_t(person)], hi = d.first[size_t(person) + 1];
    if (lo == hi || t < d.legs[size_t(lo)].from || t >= d.legs[size_t(hi) - 1].until) return -1;
    while (hi - lo > 1) { const int mid = (lo + hi) / 2; if (d.legs[size_t(mid)].from <= t) lo = mid; else hi = mid; }
    return lo;
}

namespace {

struct Pt { double x, y, z; };
Pt pt(P3 p) { return {p.x * 0.001, p.y * 0.001, p.z * 0.001}; }
Pt mixed(Pt a, Pt b, double t) { return {a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t}; }

// Le point à `s` millimètres du départ, et le jeu libre à cet endroit.
Pt along(const Plan& plan, const Day& d, const Leg& l, double s, double& half) {
    const Way* w = d.way.data() + l.way;
    int lo = 0, hi = l.steps;                              // premier nœud plus loin que s
    while (lo < hi) { const int mid = (lo + hi) / 2; if (w[mid].far <= s) lo = mid + 1; else hi = mid; }
    const Pt a = lo ? pt(plan.nodes[size_t(w[lo - 1].node)].p) : pt(l.at);
    const Pt b = lo < l.steps ? pt(plan.nodes[size_t(w[lo].node)].p) : pt(plan.spots[size_t(l.spot)].slots[size_t(l.slot)].p);
    const double fa = lo ? w[lo - 1].far : 0, fb = lo < l.steps ? w[lo].far : l.length;
    const double ha = lo ? w[lo - 1].half : 0, hb = lo < l.steps ? w[lo].half : 0;
    const double u = fb > fa ? world::sat((s - fa) / (fb - fa)) : 1;
    half = ha + (hb - ha) * u;
    return mixed(a, b, u);
}

}  // namespace

State Town::pose(const Day& d, int person, Ms t) const {
    State o;
    const Person& me = d.people[size_t(person)];
    const bool second = me.twin >= 0;
    const int who = second ? me.twin : person;
    o.leg = leg_at(d, who, t);
    if (o.leg < 0) { o.flags = kGone; return o; }
    const Leg& l = d.legs[size_t(o.leg)];
    o.spot = l.spot; o.act = l.act; o.prop = l.prop; o.flags = l.flags; o.why = l.why;
    if (l.flags & kGone) return o;
    const Spot& spot = plan.spots[size_t(l.spot)];
    // La place de celui qui suit : la voisine si elle est à lui, sinon à la gauche de l'autre.
    const auto beside_of = [&](const Leg& b, Ms when) {
        const Spot& s = plan.spots[size_t(b.spot)];
        if (b.side >= 0) return pt((b.flags & kRing) ? ring_point(s, b.side, when) : s.slots[size_t(b.side)].p);
        const Slot& q = s.slots[size_t(b.slot)];
        Pt e = pt(q.p);
        if (b.flags & kInside) return e;
        double sn, cs;
        world::sincos(q.yaw * kTurn, sn, cs);
        e.x += -sn * 0.62; e.y += cs * 0.62;
        return e;
    };
    // Vesperine : on y vit d'une main, l'autre tient toujours quelque chose.
    if (!o.prop && place.custom == "one_hand" && me.age == Age::Adult) { static const char* const own[] = {"lantern", "lance", "rope", "book", "basket"}; o.prop = uint8_t(std::max(0, trades_->prop(own[me.look % 5]))); }
    if (l.flags & kWalk) {
        // Départ et arrivée en douceur : un demi-seconde pour prendre son allure.
        const double full = l.full, ramp = world::dmin(500, full / 3), at = double(t - l.from), v = l.length / (full - ramp);
        double s = at < ramp ? v * at * at / (2 * ramp) : at > full - ramp ? l.length - v * (full - at) * (full - at) / (2 * ramp) : v * (at - ramp / 2);
        o.speed = at < ramp ? v * at / ramp : at > full - ramp ? v * (full - at) / ramp : v;
        if (o.speed < 0) o.speed = 0;
        double shift = place.custom == "on_time" ? -1 : 1; // on tient sa droite ; à Ostrelle, sa gauche
        double want = 220 + double(me.look >> 40 & 511);
        double half, h2, h3;
        if (second) { shift = -shift; want = 380; }
        else if (person < int(d.people.size()) && place.custom == "pairs") want = 380;
        if (second) { along(plan, d, l, s, half); s = world::dmax(0, s - 750 * (1 - world::sat(half / 380))); }
        const double w = world::dmin(650, world::dmin(s, l.length - s));
        const Pt a = along(plan, d, l, s - w, h2), b = along(plan, d, l, s + w, h3), c = along(plan, d, l, s, half);
        // Moyenne d'avant, de maintenant et d'après : les angles s'arrondissent sans quitter le passage libre.
        o.x = (a.x + b.x) * 0.25 + c.x * 0.5; o.y = (a.y + b.y) * 0.25 + c.y * 0.5; o.z = c.z;
        double dx = b.x - a.x, dy = b.y - a.y;
        const double n = world::hypot2(dx, dy);
        if (n > 1e-6) {
            dx /= n; dy /= n;
            const double room = world::dmin(half, world::dmin(h2, h3)), edge = world::dmin(s, l.length - s) * 0.45;
            const double lane = shift * world::dmin(want, world::dmin(room, edge)) * 0.001;
            o.x += -dy * lane; o.y += dx * lane;
            o.yaw = world::datan2(dy, dx);
        } else o.yaw = spot.slots[size_t(l.slot)].yaw * kTurn;
        if (second) {                                      // il quitte sa propre place, et s'écarte vers une autre en arrivant
            const double progress = at < 0 ? 0 : at / full * l.length;
            Pt e{o.x, o.y, o.z};
            if (o.leg > d.first[size_t(who)]) {
                const Leg& last = d.legs[size_t(o.leg) - 1];
                if (!(last.flags & (kWalk | kGone)) && last.spot >= 0) e = mixed(beside_of(last, l.from), e, world::smooth(0, 3600, progress));
            }
            e = mixed(e, beside_of(l, t), world::smooth(l.length - 3600, l.length, progress));
            o.x = e.x; o.y = e.y; o.z = e.z;
        }
        return o;
    }
    if (l.flags & kRing) {
        const int slot = second && l.side >= 0 ? l.side : l.slot;
        const Pt a = pt(ring_point(spot, slot, t)), b = pt(ring_point(spot, slot, t + 60));
        o.x = a.x; o.y = a.y; o.z = a.z;
        o.yaw = world::datan2(b.y - a.y, b.x - a.x);
        o.speed = world::hypot2(b.x - a.x, b.y - a.y) / 0.06;
        return o;
    }
    const Slot& slot = spot.slots[size_t(second && l.side >= 0 ? l.side : l.slot)];
    const Pt a = second ? beside_of(l, t) : pt(slot.p);
    o.x = a.x; o.y = a.y; o.z = a.z; o.yaw = slot.yaw * kTurn;
    // En arrivant, on se tourne vers ce que l'on vient faire.
    if (t - l.from < 450 && o.leg > d.first[size_t(who)]) {
        const Leg& b = d.legs[size_t(o.leg) - 1];
        if ((b.flags & kWalk) && b.length > 600) {
            double h;
            const Pt q = along(plan, d, b, b.length - 400, h), e = along(plan, d, b, b.length, h);
            const double from = world::datan2(e.y - q.y, e.x - q.x);
            double turn = o.yaw - from;
            turn -= 2 * kPi * std::floor(turn / (2 * kPi) + 0.5);
            o.yaw = from + turn * world::smooth(0, 450, double(t - l.from));
        }
    }
    return o;
}

void Town::snapshot(Ms t, std::vector<State>& o) {
    const Day& d = at(t);
    const size_t n = d.people.size();
    o.resize(n);
    std::vector<std::pair<int32_t, int32_t>> there;        // qui se tient où
    for (size_t p = 0; p < n; ++p) {
        o[p] = pose(d, int(p), t);
        if (!(o[p].flags & (kWalk | kInside | kGone | kRing)) && o[p].spot >= 0 && d.people[p].age != Age::Animal) there.push_back({o[p].spot, int32_t(p)});
    }
    std::sort(there.begin(), there.end());
    const Trades& tb = *trades_;
    for (size_t i = 0; i < there.size();) {
        size_t j = i;
        while (j < there.size() && there[j].first == there[i].first) ++j;
        const int spot = there[i].first;
        const Kind k = plan.spots[size_t(spot)].kind;
        const size_t count = j - i;
        const bool social = k == Kind::Circle || k == Kind::Bench || k == Kind::Hearth || k == Kind::Shelter || k == Kind::Stall || k == Kind::Shop || k == Kind::Well || k == Kind::View || k == Kind::Gate;
        if (count > 1 && social) {
            // On parle chacun son tour, trois ou quatre secondes, et l'on se regarde.
            const int64_t turn = floor_div(t + spot * 731, 3700);
            const size_t who = size_t(world::key(seed, 9400, spot, turn) % count);
            const int32_t speaker = there[i + who].second;
            for (size_t x = i; x < j; ++x) {
                State& s = o[size_t(there[x].second)];
                if (s.why == Why::Alarm) continue;
                s.talk = there[x].second == speaker ? Talk::Speaks : Talk::Listens;
                s.with = there[x].second == speaker ? there[i + (who + 1) % count].second : speaker;
                if (s.act == tb.talk || s.act == tb.listen) s.act = uint8_t(there[x].second == speaker ? tb.talk : tb.listen);
            }
        } else if (count == 1) {
            State& s = o[size_t(there[i].second)];
            if (s.act == tb.talk) s.act = uint8_t(tb.idle);
            if (k == Kind::Stall && s.act == tb.gesture("sell")) s.act = uint8_t(floor_mod(floor_div(t, 9000) + there[i].second, 3) == 0 ? tb.gesture("inspect") : tb.idle);
        }
        i = j;
    }
    // Deux amis qui se croisent se font signe.
    for (size_t p = 0; p < n; ++p) {
        if (o[p].talk != Talk::None || (o[p].flags & (kInside | kGone | kRing | kRun))) continue;
        for (int32_t q : d.people[p].friends) {
            if (q < 0 || (o[size_t(q)].flags & (kInside | kGone)) || (o[size_t(q)].spot == o[p].spot && !(o[p].flags & kWalk))) continue;
            const double dx = o[size_t(q)].x - o[p].x, dy = o[size_t(q)].y - o[p].y;
            if (dx * dx + dy * dy > 3.4 * 3.4) continue;
            o[p].talk = Talk::Waves; o[p].with = q;
            break;
        }
    }
}

bool Town::lit(int spot, Ms t) {
    // Les lampes que l'allumeur n'a pas eu le temps de faire, un voisin s'en charge à la fin de sa tournée.
    const Day& d = at(t);
    const Ms zero = at_clock(d.number, 0) - kDay, drift = Ms(world::key(seed, 9401, spot, d.number) % 24000);
    const Ms clock = t - zero;
    if (clock >= 21 * kHour + drift) return true;
    if (clock >= 6 * kHour + drift && clock < 17 * kHour) return false;
    bool on = clock < 12 * kHour;
    for (auto& l : d.lamps) { if (l.at > t) break; if (l.spot == spot) on = l.on; }
    return on;
}

}  // namespace aelyra::life
