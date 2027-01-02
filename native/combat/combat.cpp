// Pas de simulation et règles du combat. Suit tools/combat/engine.py fonction par fonction.
#include "combat.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

// Avec les calculs rapides, le compilateur suppose qu'un nombre invalide n'existe pas et retire les contrôles qui le refusent.
// Dans Unreal : « FPSemantics = FPSemanticsMode.Precise » dans le fichier Build.cs du module.
#if defined(__FAST_MATH__) || defined(_M_FP_FAST) || (defined(__FINITE_MATH_ONLY__) && __FINITE_MATH_ONLY__ > 0)
#error "Le moteur de combat se compile avec des calculs flottants stricts."
#endif

namespace aelyra {
namespace {

constexpr int kMaxIntents = 8;
constexpr double kFar = 1e6;
constexpr double kRadian = 3.14159265358979323846 / 180;
constexpr int kBite = 10;  // en pas : un mal continu de la salle mord deux fois par seconde
using Vec = std::pair<double, double>;

Vec unit_vector(double dx, double dy) {
    double n = std::sqrt(dx * dx + dy * dy);
    return n > 1e-9 ? Vec(dx / n, dy / n) : Vec(0, 0);
}
double distance(double ax, double ay, double bx, double by) { return std::sqrt((ax - bx) * (ax - bx) + (ay - by) * (ay - by)); }
double gap(const Unit& a, const Unit& b) { return distance(a.x, a.y, b.x, b.y); }
// Lu sur les bits : l'infini et les nombres invalides y sont plus grands que tout nombre permis, quelles que soient les options du compilateur.
bool sane(double v) {
    uint64_t bits = 0, far = 0;
    std::memcpy(&bits, &v, sizeof bits);
    std::memcpy(&far, &kFar, sizeof far);
    return (bits & ~(uint64_t(1) << 63)) < far;
}
bool is_dot(St k) { return k == St::Bleed || k == St::Rot || k == St::Burn; }
double lookup(const std::map<std::string, double>& m, const std::string& k, double fallback) {
    auto it = m.find(k);
    return it == m.end() ? fallback : it->second;
}

}  // namespace

double Rng::next() {
    uint32_t x = state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    state = x;
    return x / 4294967296.0;
}

const StatusRow* Unit::status(St k) const {
    for (auto& s : statuses) if (s.kind == k) return &s;
    return nullptr;
}
void Unit::clear(St k) {
    statuses.erase(std::remove_if(statuses.begin(), statuses.end(), [k](const StatusRow& s) { return s.kind == k; }), statuses.end());
}

Combat::Combat(const Reference& ref, uint32_t seed, double arena_radius)
    : rng(seed), ref_(ref), c_(ref.rules), dt_(1.0 / ref.rules.tick_hz), arena_(arena_radius) {}

Event& Combat::emit(const char* kind, int uid) {
    events.emplace_back();
    Event& e = events.back();
    e.kind = kind;
    e.t = now();
    e.uid = uid;
    return e;
}

Unit& Combat::add(int team, Role role, const Stats& stats, double x, double y) {
    auto u = std::make_unique<Unit>();
    u->uid = free_.empty() ? int(units.size()) + 1 : *free_.begin();
    u->team = team;
    u->role = role;
    u->stats = stats;
    u->x = u->hx = x;
    u->y = u->hy = y;
    u->fx = team == 0 ? 1 : -1;
    u->hp = u->hp_max = stats.hp;
    u->power = stats.power;
    u->links = stats.links;
    if (free_.empty()) {
        units.push_back(std::move(u));
        return *units.back();
    }
    size_t place = size_t(u->uid - 1);
    free_.erase(free_.begin());
    units[place] = std::move(u);
    return *units[place];
}

void Combat::withdraw(int uid) {
    Unit* gone = find(uid);
    if (!gone || gone->gone) return;
    gone->gone = true;
    if (!gone->alive) return;  // tombée avant de sortir : plus personne ne la relève
    gone->alive = gone->acting = gone->dashing = gone->landing = false;
    gone->statuses.clear();
    gone->echoes.clear();
    gone->wounds.clear();
    gone->threat.clear();
    gone->shield = 0;
    gone->focus = 0;
    for (auto& o : units) {
        o->threat.erase(uid);
        if (o->focus == uid) o->focus = 0;
    }
    emit("leave", uid);
    for (size_t i = 0; i < units.size(); ++i) if (units[i]->alive && units[i]->owner == uid) withdraw(units[i]->uid);
}

bool Combat::release(int uid) {
    Unit* gone = find(uid);
    if (!gone || gone->alive || free_.count(uid) || (room_ && (room_->carrier == uid || room_->named == uid))) return false;
    for (auto& z : zones) if (z.source == uid) return false;
    for (auto& o : units) {
        if (!o->alive) continue;
        if (o->owner == uid || ((o->acting || o->landing) && o->action.target == uid)) return false;
        for (auto& s : o->statuses) if (s.source == uid) return false;
        for (auto& r : o->echoes) if (r.uid == uid) return false;
        for (auto& w : o->wounds) if (w.source == uid) return false;
    }
    for (auto& o : units) {
        o->threat.erase(uid);
        o->last_hit.erase(uid);
        if (o->caller == uid) o->caller = 0;
        if (o->focus == uid) o->focus = 0;
    }
    if (room_) {
        room_->was.erase(uid);
        room_->last.erase(uid);
        if (room_->runner == uid) room_->runner = 0;
    }
    gone->gone = true;  // sa place peut resservir à tout moment : personne ne la rappelle plus
    free_.insert(uid);
    return true;
}

Unit& Combat::add_player(const Stats& stats, double x, double y, int potions, const std::string& flask, const std::string& remedy) {
    Unit& u = add(0, Role::Player, stats, x, y);
    u.potions = potions;
    u.flask = flask.empty() ? c_.potion_item : flask;
    u.remedy = remedy;
    u.remedies = remedy.empty() ? 0 : c_.remedies;
    return u;
}
Unit& Combat::add_creature(const Stats& stats, double x, double y, int team) {
    Unit& u = add(team, Role::Creature, stats, x, y);
    for (auto& a : stats.abilities) if (a.priority > 1) u.cooldowns[a.id] = now() + .4 * a.cooldown;
    emit("spawn", u.uid).id = stats.key;
    return u;
}

bool Combat::players(const Unit& a, const Unit& b, int& ra, int& rb) {
    const Unit *pa = find(a.owner), *pb = find(b.owner);
    if (!pa) pa = &a;
    if (!pb) pb = &b;
    ra = pa->uid;
    rb = pb->uid;
    return pa->role == Role::Player && pb->role == Role::Player;
}
bool Combat::hurts(const Unit& a, const Unit& b) {
    int ra = 0, rb = 0;
    if (!versus || !players(a, b, ra, rb)) return a.team != b.team;
    return ra != rb && versus(ra, rb);
}
std::vector<Unit*> Combat::foes(const Unit& u) {
    std::vector<Unit*> out;
    for (auto& o : units) if (o->alive && hurts(u, *o)) out.push_back(o.get());
    return out;
}
// Vrai si `a` peut soigner `b`. Un adversaire n'est jamais soigné, même s'il est joueur comme `a`.
bool Combat::friendly(const Unit& a, const Unit& b) {
    if (a.team != b.team) return false;
    int ra = 0, rb = 0;
    if (players(a, b, ra, rb) && (ra == rb || (friends && friends(ra, rb)))) return true;
    return !hurts(a, b);
}
std::vector<Unit*> Combat::allies(const Unit& u) {
    std::vector<Unit*> out;
    for (auto& o : units) if (o->alive && friendly(u, *o)) out.push_back(o.get());
    return out;
}

// ---------------------------------------------------------------- intentions

Unit* Combat::accept(int uid) {
    Unit* u = find(uid);
    if (!u || u->role != Role::Player || !u->alive) return nullptr;
    if (u->intents >= kMaxIntents) return nullptr;
    ++u->intents;
    return u;
}

Result Combat::move(int uid, double dx, double dy) {
    Unit* u = accept(uid);
    if (!u || !sane(dx) || !sane(dy)) return {false, "refusé"};
    double n = std::sqrt(dx * dx + dy * dy);
    u->wx = n > 1 ? dx / n : dx;
    u->wy = n > 1 ? dy / n : dy;
    return {true, "ok"};
}

Result Combat::dodge(int uid, double dx, double dy) {
    Unit* u = accept(uid);
    if (!u || !sane(dx) || !sane(dy)) return {false, "refusé"};
    if (u->has(St::Stun) || u->has(St::Root) || u->dashing) return {false, "entravé"};
    if (now() < lookup(u->cooldowns, "dodge", 0)) return {false, "recharge"};
    if (u->endurance < c_.dodge_cost) return {false, "endurance"};
    Vec d = unit_vector(dx, dy);
    if (d == Vec(0, 0)) d = {-u->fx, -u->fy};
    cancel(*u, false);
    spend(*u, c_.dodge_cost);
    u->cooldowns["dodge"] = now() + c_.dodge_cooldown;
    dash(*u, d.first, d.second, c_.dodge_distance, c_.dodge_duration);
    add_status(*u, *u, St::Invulnerable, 1, c_.dodge_invulnerable);
    emit("dodge", u->uid);
    ran(*u);
    return {true, "ok"};
}

Result Combat::potion(int uid, const std::string& named, int target) {
    Unit* u = accept(uid);
    if (!u) return {false, "refusé"};
    const std::string& item = named.empty() ? u->flask : named;
    const Flask* row = nullptr;
    for (auto& f : c_.belt) if (f.id == item && (item == u->flask || item == u->remedy)) row = &f;
    if (!row) return {false, "pas à la ceinture"};
    const bool remedy = item == u->remedy;
    if ((remedy ? u->remedies : u->potions) < 1 || now() < (remedy ? u->remedy_ready : u->potion_ready)) return {false, "recharge"};
    Unit* who = find(target);
    const char* why = nullptr;
    for (auto& g : row->effects) if (!(why = useless(*u, g, who))) break;
    if (why) return {false, why};
    --(remedy ? u->remedies : u->potions);
    (remedy ? u->remedy_ready : u->potion_ready) = now() + c_.potion_cooldown;
    emit("drink", u->uid).id = row->id;
    for (auto& g : row->effects) drink(*u, g, who);
    return {true, "ok"};
}

std::vector<St> Combat::ills(const Unit& u, const Gulp& g) const {
    std::vector<St> out;
    for (St k : g.cures) if (u.has(k)) out.push_back(k);
    return out;
}

// Équipier blessé le plus proche, à portée de la seconde moitié.
Unit* Combat::sharer(Unit& u, const Gulp& g) {
    Unit* best = nullptr;
    for (Unit* o : allies(u))
        if (o != &u && o->role == Role::Player && o->hp < o->hp_max && gap(u, *o) <= g.radius && (!best || gap(u, *o) < gap(u, *best))) best = o;
    return best;
}

// Raison pour laquelle cet effet ne servirait à rien, ou nullptr.
const char* Combat::useless(Unit& u, const Gulp& g, const Unit* who) {
    switch (g.type) {
        case Sip::Cleanse: return ills(u, g).empty() ? "rien à soigner" : nullptr;
        case Sip::Revive:
            if (!who || who->role != Role::Player || who->alive || who->gone || !friendly(u, *who)) return "cible invalide";
            return gap(u, *who) > g.range ? "hors de portée" : nullptr;
        case Sip::Heal: return u.hp >= u.hp_max ? "vitalité au maximum" : nullptr;
        case Sip::Share: return u.hp >= u.hp_max && !sharer(u, g) ? "vitalité au maximum" : nullptr;
        default: return nullptr;
    }
}

void Combat::drink(Unit& u, const Gulp& g, Unit* who) {
    switch (g.type) {
        case Sip::Heal: heal(u, u, u.hp_max * g.ratio); break;
        case Sip::Regen: add_status(u, u, St::Regen, 100 * u.hp_max * g.ratio / g.duration / u.power, g.duration); break;
        case Sip::Share: {
            Unit* other = sharer(u, g);
            heal(u, u, u.hp_max * (other ? g.ratio : g.alone));
            if (other) heal(u, *other, other->hp_max * g.ratio);
            break;
        }
        case Sip::Shield:
            u.shield = std::max(u.shield_until > now() ? u.shield : 0, u.hp_max * g.ratio * recovery(u));
            u.shield_until = now() + g.duration;
            break;
        case Sip::Status: add_status(u, u, g.status, g.value, g.duration); break;
        case Sip::Cleanse: for (St k : ills(u, g)) u.clear(k); break;
        case Sip::Revive: stand(u, *who, g.ratio); break;
    }
}

void Combat::stand(Unit& u, Unit& t, double ratio) {
    t.alive = true;
    t.hp = t.hp_max * ratio;
    t.statuses.clear();
    t.acting = t.dashing = t.landing = false;
    t.busy_until = now();
    emit("revive", t.uid).by = u.uid;
}

Result Combat::salute(int uid, int target) {
    Unit* u = accept(uid);
    Unit* foe = find(target);
    const bool person = foe && foe->role == Role::Player && room_ && room_->rule.type == RoomRule::Call;
    if (!u || !foe || !foe->alive || !(foe->role == Role::Creature || person)) return {false, "refusé"};
    if (u->has(St::Stun) || now() < u->staggered_until) return {false, "entravé"};
    if (u->acting || now() < u->busy_until || u->dashing) return {false, "occupé"};
    if (now() < lookup(u->cooldowns, "salute", 0)) return {false, "recharge"};
    if (gap(*u, *foe) - foe->stats.radius > c_.salute_range) return {false, "hors de portée"};
    u->cooldowns["salute"] = now() + c_.salute_cooldown;
    u->busy_until = now() + c_.salute_busy;
    face(*u, foe->x - u->x, foe->y - u->y);
    const char* answer = person ? hailed(*u, *foe) : returned(*u, *foe);
    Event& e = emit("salute", foe->uid);
    e.by = u->uid;
    e.id = answer;
    return {true, answer};
}

// Ce que le salut change au geste en cours de `foe`.
const char* Combat::returned(Unit& u, Unit& foe) {
    if (!foe.acting) return "none";
    const Ability& ab = *foe.action.ability;
    if (ab.salute_beside >= 0) {  // à son côté, comme pour la relève : ni devant, ni dans son dos
        double vx = u.x - foe.x, vy = u.y - foe.y, dist = std::sqrt(vx * vx + vy * vy);
        if (dist - foe.stats.radius - u.stats.radius > ab.salute_beside || std::fabs(vx * foe.action.dx + vy * foe.action.dy) > .5 * dist) return "none";
        cancel(foe, true);
        return "relieved";
    }
    if (ab.salute_window < 0 || foe.action.held || now() - foe.action.start > ab.salute_window + 1e-9) return "none";
    foe.action.held = true;
    foe.action.end += ab.salute_hold;
    return "held";
}

Result Combat::carry(int uid, bool on) {
    Unit* u = accept(uid);
    if (!u) return {false, "refusé"};
    if (!room_ || room_->rule.type != RoomRule::Lamp) return {false, "rien à prendre"};
    Room& r = *room_;
    if (!on) {
        if (r.carrier != uid) return {false, "mains vides"};
        drop_lamp("dropped");
        return {true, "ok"};
    }
    if (r.carrier) return {false, "déjà prise"};
    if (r.left <= 0) return {false, "éteinte"};
    if (u->has(St::Stun) || u->acting || u->dashing) return {false, "occupé"};
    if (distance(u->x, u->y, r.x, r.y) > r.rule.reach) return {false, "hors de portée"};
    r.carrier = uid;
    Event& e = emit("lamp", uid);
    e.id = "taken";
    e.amount = r.left;
    return {true, "ok"};
}

Result Combat::cast(int uid, const std::string& ability, int target, const Vec* point) {
    Unit* u = accept(uid);
    if (!u || (point && (!sane(point->first) || !sane(point->second)))) return {false, "refusé"};
    return begin(*u, ability, target, point);
}

// ---------------------------------------------------------------- lancement

const char* Combat::ready(const Unit& u, const std::string& id) const {
    const Ability* ab = u.stats.ability(id);
    if (!ab) return "technique inconnue";
    if (u.has(St::Stun) || now() < u.staggered_until) return "entravé";
    if (u.acting || now() < u.busy_until || u.dashing) return "occupé";
    if (now() < lookup(u.cooldowns, id, 0)) return "recharge";
    if (u.endurance < ab->cost) return "endurance";
    if (u.gauge < ab->gauge_cost) return "jauge";
    if (ab->needs_guard && now() - u.guarded_at > c_.guard_recent) return "garde nécessaire";
    if (ab->needs_echo && echoes(u).empty()) return "aucun écho";
    if (u.has(St::Root)) for (auto& e : ab->effects) if (e.type == Fx::Dash || e.type == Fx::Leap) return "entravé";
    if (room_ && room_->rule.type == RoomRule::Lamp && room_->carrier == u.uid && ab->shape != Shape::Ally && ab->shape != Shape::AlliesAround && ab->shape != Shape::Self) return "mains prises";
    return nullptr;
}

Result Combat::begin(Unit& u, const std::string& id, int target_uid, const Vec* point) {
    if (const char* why = ready(u, id)) return {false, why};
    const Ability* base = u.stats.ability(id);
    std::shared_ptr<const Ability> ab(std::shared_ptr<const Ability>(), base);  // vit autant que l'unité
    bool chained = false;
    if (base->combo)
        for (auto& k : base->combo_after)
            if (now() - lookup(u.history, k, -99) <= base->combo_window) chained = true;
    if (chained) ab = base->combo;

    Unit* target = target_uid ? find(target_uid) : nullptr;
    if (target_uid && !target) return {false, "cible invalide"};
    if (ab->shape == Shape::Ally) {
        if (!target) target = &u;
        bool revives = false;
        for (auto& e : ab->effects) revives |= e.type == Fx::Revive;
        if (!friendly(u, *target) || !(target->alive || (revives && target->role == Role::Player && !target->gone))) return {false, "cible invalide"};
    } else if (ab->shape == Shape::Target) {
        if (!target || !target->alive || !hurts(u, *target)) return {false, "cible invalide"};
    } else if (target && !target->alive) {
        return {false, "cible invalide"};
    }
    Action a;
    if (point) { a.has_point = true; a.px = point->first; a.py = point->second; }
    if (target && target != &u) {
        if (ab->shape == Shape::Target || ab->shape == Shape::Ally || ab->shape == Shape::Circle) {
            if (gap(u, *target) - target->stats.radius > ab->range) return {false, "hors de portée"};
            if (line_of_sight && !line_of_sight(u, *target)) return {false, "cible masquée"};
        }
        face(u, target->x - u.x, target->y - u.y);
        if (!a.has_point || ab->shape == Shape::Line) {  // une ligne vise la cible choisie, d'où que soit venu le lieu
            a.has_point = true;
            a.px = target->x;
            a.py = target->y;
        }
    } else if (a.has_point) {
        face(u, a.px - u.x, a.py - u.y);
    }
    if (ab->shape == Shape::Circle) {
        if (!a.has_point) return {false, "cible invalide"};
        if (distance(a.px, a.py, u.x, u.y) > ab->range + 1) return {false, "hors de portée"};
    }
    if (ab->shape == Shape::CircleEach)
        for (Unit* f : foes(u)) if (gap(u, *f) <= ab->range) a.marks.emplace_back(f->x, f->y);
    double cast_s = ab->cast / (1 + haste(u));
    a.ability = ab;
    a.target = target ? target->uid : 0;
    a.dx = u.fx;
    a.dy = u.fy;
    a.start = now();
    a.end = now() + cast_s;
    a.chained = chained;
    if (cast_s <= 0) {
        resolve(u, a);
    } else {
        u.action = a;
        u.acting = true;
        if (ab->ward > 0) {  // un rempart à briser avant la fin du geste
            u.shield = u.hp_max * ab->ward;
            u.shield_until = HUGE_VAL;
            emit("ward", u.uid).amount = u.shield;
        }
        Event& e = emit("cast", u.uid);
        e.id = id;
        e.amount = cast_s;
    }
    return {true, "ok"};
}

void Combat::face(Unit& u, double dx, double dy) {
    Vec d = unit_vector(dx, dy);
    if (d != Vec(0, 0)) { u.fx = d.first; u.fy = d.second; }
}
double Combat::haste(const Unit& u) const { return std::min(c_.cap_haste, u.haste + u.value(St::Haste)); }
void Combat::spend(Unit& u, double cost) {
    if (cost != 0) { u.endurance -= cost; u.spent_at = now(); }
}
void Combat::cancel(Unit& u, bool lock) {
    if (u.acting && u.action.ability->ward > 0) u.shield = 0;  // un rempart tombe avec le geste qu'il couvrait
    if (u.acting && lock) {
        double wait = std::max(c_.interrupt_lock, u.role != Role::Player ? u.action.ability->cooldown : 0.0);
        double& cd = u.cooldowns[u.action.ability->id];
        cd = std::max(cd, now() + wait);
    }
    u.acting = false;
    u.landing = false;  // étourdi, ébranlé ou projeté en l'air : on retombe sans frapper
}

// ---------------------------------------------------------------- résolution

std::vector<Unit*> Combat::echoes(const Unit& u) const {
    std::vector<Unit*> out;
    for (auto& o : units) if (o->alive && o->owner == u.uid) out.push_back(o.get());
    return out;
}

// La ligne d'un joueur part de là où il est, vers le lieu choisi au début du geste. Celle d'une créature est une marque au
// sol : elle ne tourne jamais après l'annonce.
void Combat::aim(const Unit& u, Action& a) const {
    if (u.role != Role::Player || a.ability->shape != Shape::Line || !a.has_point) return;
    const double vx = a.px - u.x, vy = a.py - u.y;
    if (std::sqrt(vx * vx + vy * vy) <= u.stats.radius) return;  // arrivé sur le lieu visé, il garde la direction du départ
    const Vec d = unit_vector(vx, vy);
    a.dx = d.first;
    a.dy = d.second;
}

std::vector<Unit*> Combat::reach(Unit& u, const Action& a) {
    const Ability& ab = *a.ability;
    Unit* target = find(a.target);
    std::vector<Unit*> hit;
    switch (ab.shape) {
        case Shape::Self: return {&u};
        case Shape::Ally: return {target ? target : &u};
        case Shape::AlliesAround:
            for (Unit* o : allies(u)) if (gap(u, *o) <= ab.radius) hit.push_back(o);
            return hit;
        case Shape::Target: {
            double slack = u.role != Role::Player ? 1.0 : std::max(1.0, ab.range * .15);
            if (target && target->alive && gap(u, *target) - target->stats.radius <= ab.range + slack) hit.push_back(target);
            return hit;
        }
        case Shape::Farthest:  // la personne la plus loin du boss, donc rarement celle qui le retient
            for (Unit* f : foes(u))
                if (f->role == Role::Player && (hit.empty() || gap(u, *f) > gap(u, *hit[0]))) hit.assign(1, f);
            return hit;
        case Shape::Brunt:
            if (target && target->alive) hit.push_back(target);
            return hit;
        case Shape::Share:
            if (target && target->alive)
                for (Unit* f : foes(u)) if (f->role == Role::Player && gap(*target, *f) <= ab.radius) hit.push_back(f);
            return hit;
        default: break;
    }
    for (Unit* f : foes(u)) {
        double r = f->stats.radius, dist = gap(u, *f);
        bool in = false;
        switch (ab.shape) {
            case Shape::Everyone: in = dist <= ab.range; break;
            case Shape::Around: in = dist - r <= ab.radius && clear(u.x, u.y, u, *f); break;
            case Shape::Circle: in = distance(f->x, f->y, a.px, a.py) - r <= ab.radius && clear(a.px, a.py, u, *f); break;
            case Shape::CircleEach:
                for (auto& m : a.marks) in |= distance(f->x, f->y, m.first, m.second) <= ab.radius && clear(m.first, m.second, u, *f);
                break;
            default: {
                double vx = f->x - u.x, vy = f->y - u.y, along = vx * a.dx + vy * a.dy, d = std::sqrt(vx * vx + vy * vy);
                if (ab.shape == Shape::Cone) in = d - r <= ab.range && (d <= r + u.stats.radius || along >= ab.cos_half * d);
                else in = -r <= along && along <= ab.range + r && std::fabs(vx * a.dy - vy * a.dx) <= ab.width / 2 + r;
                in = in && clear(u.x, u.y, u, *f);
            }
        }
        if (in) hit.push_back(f);
    }
    return hit;
}

bool Combat::would_touch(Unit& u, const Ability& ab, double dx, double dy, double slack) {
    Ability wide = ab;
    wide.range += slack;
    wide.radius += slack;
    Action a;
    a.ability = std::shared_ptr<const Ability>(std::shared_ptr<const Ability>(), &wide);
    const Vec way = unit_vector(dx, dy);
    a.dx = way.first;
    a.dy = way.second;
    return !reach(u, a).empty();
}

void Combat::resolve(Unit& u, Action a) {
    const Ability& ab = *a.ability;
    aim(u, a);
    const Effect* leap = nullptr;
    for (auto& e : ab.effects) if (e.lands && !leap) leap = &e;
    std::vector<Unit*> targets;
    if (!leap) targets = reach(u, a);
    const bool idle = (ab.shape == Shape::Target && targets.empty()) || (ab.needs_echo && echoes(u).empty());
    if (idle && u.role == Role::Player) {
        u.busy_until = now() + .2;
        emit("fizzle", u.uid).id = ab.id;
        return;
    }
    spend(u, ab.cost);
    u.cooldowns[ab.id] = now() + ab.cooldown;
    u.busy_until = now() + ab.recover / (1 + haste(u));
    u.gauge += ab.gauge_refund - ab.gauge_cost;
    Event& ev = emit("ability", u.uid);
    ev.id = ab.id;
    ev.amount = double(targets.size());
    ev.flag = a.chained;
    u.history[ab.id] = now();
    if (!leap) return blow(u, a, targets);
    effect(u, a, *leap, targets, 0, true);  // le coup attend la fin du bond
    u.action = std::move(a);
    u.landing = true;
}

// Le bond est fini : le coup part de là où il finit vraiment, même raccourci par un mur ou le bord de l'arène.
void Combat::land(Unit& u) {
    u.landing = u.dashing = false;
    Action a = u.action;
    a.px = u.x;
    a.py = u.y;
    std::vector<Unit*> targets = reach(u, a);
    Event& ev = emit("land", u.uid);
    ev.id = a.ability->id;
    ev.amount = double(targets.size());
    blow(u, a, targets);
}

void Combat::blow(Unit& u, const Action& a, const std::vector<Unit*>& targets) {
    const Ability& ab = *a.ability;
    bool hostile = ab.shape != Shape::Ally && ab.shape != Shape::AlliesAround && ab.shape != Shape::Self;
    double dealt = 0;
    if (hostile) {
        double boost = 1;
        if (ab.power != 0 && u.has(St::Empower)) {
            boost += u.value(St::Empower);
            u.clear(St::Empower);
        }
        if (ab.shape == Shape::Share && !targets.empty()) {
            // Le coup vaut `power` par personne debout : tous réunis, chacun en prend sa part ; seul, on prend tout.
            int people = 0;
            for (Unit* f : foes(u)) people += f->role == Role::Player;
            boost *= double(std::max(1, people)) / double(targets.size());
        }
        if (ab.ward > 0) u.shield = 0;
        for (Unit* t : targets) {
            double amount = 0;
            bool landed = strike(u, *t, ab, boost, amount);
            dealt += amount;
            if (landed) on_hit(u, *t, ab);
        }
        if (!targets.empty()) u.gauge += ab.gauge_gain;
    } else {
        u.gauge += ab.gauge_gain;
    }
    u.gauge = std::min(u.stats.gauge_max, u.gauge);
    for (auto& e : ab.effects) if (!e.lands) effect(u, a, e, targets, dealt, hostile);
}

void Combat::effect(Unit& u, const Action& a, const Effect& e, const std::vector<Unit*>& targets, double dealt, bool hostile) {
    switch (e.type) {
        case Fx::Status:
            if (e.on == On::Self) add_status(u, u, e.status, e.value, e.duration);
            else if (e.on == On::Ally && !hostile) for (Unit* t : targets) add_status(u, *t, e.status, e.value, e.duration);
            break;
        case Fx::Shield: {
            std::vector<Unit*> who = hostile ? std::vector<Unit*>{&u} : targets;
            for (Unit* t : who) {
                t->shield = std::max(t->shield_until > now() ? t->shield : 0, u.power * e.pct / 100 * recovery(*t));
                t->shield_until = now() + e.duration;
            }
            break;
        }
        case Fx::Heal: for (Unit* t : targets) heal(u, *t, u.power * e.pct / 100); break;
        case Fx::HealMaxHp: heal(u, u, u.hp_max * e.ratio); break;
        case Fx::GroupHeal: for (Unit* t : allies(u)) if (gap(u, *t) <= e.radius) heal(u, *t, u.power * e.pct / 100); break;
        case Fx::Drain: heal(u, u, dealt * e.ratio); break;
        case Fx::Revive:
            for (Unit* t : targets) {
                if (t->alive || t->gone || t->role != Role::Player) continue;
                stand(u, *t, e.ratio);
            }
            break;
        case Fx::Dash: {
            double dist = e.distance;
            Vec d = dist > 0 ? Vec(a.dx, a.dy) : Vec(-u.fx, -u.fy);
            if (!hostile && dist > 0 && (u.wx != 0 || u.wy != 0)) d = unit_vector(u.wx, u.wy);
            Unit* target = find(a.target);
            if (u.role != Role::Player && target) dist = std::min(dist, std::max(0.0, gap(u, *target) - u.stats.radius - target->stats.radius - .3));
            dash(u, d.first, d.second, std::fabs(dist), .25);
            ran(u);
            break;
        }
        case Fx::Leap: {
            // Sur une cible, on retombe à son contact, jamais dedans. Sur un lieu, on retombe dessus.
            const Vec d = unit_vector(a.px - u.x, a.py - u.y);
            const Unit* target = find(a.target);
            const double stop = target ? u.stats.radius + target->stats.radius + .3 : 0;
            dash(u, d.first, d.second, std::max(0.0, distance(a.px, a.py, u.x, u.y) - stop), kLeap, e.lands);
            ran(u);
            break;
        }
        case Fx::Zone: {
            bool there = e.on == On::Target;
            zones.push_back({there ? a.px : u.x, there ? a.py : u.y, now() + e.duration, now() + e.tick, u.uid, e.on == On::Follow, e, a.ability->affinity});
            break;
        }
        case Fx::Summon: summon(u, e); break;
        case Fx::Detonate: {
            for (Unit* echo : echoes(u)) {
                emit("burst", echo->uid).amount = e.radius;
                for (Unit* f : foes(u)) if (gap(*echo, *f) - f->stats.radius <= e.radius && clear(echo->x, echo->y, *echo, *f)) damage(u, *f, u.power * e.pct / 100, "echo", false, a.ability->id);
                die(*echo, nullptr);
            }
            break;
        }
        case Fx::Interrupt: case Fx::Knockback: case Fx::Wound: break;  // traités au contact
    }
}

void Combat::summon(Unit& u, const Effect& e) {
    std::vector<Unit*> mine = echoes(u);
    if (int(mine.size()) >= e.max && !mine.empty())  // le plus près de sa fin s'en va ; à égalité, le plus ancien
        die(**std::min_element(mine.begin(), mine.end(), [](const Unit* a, const Unit* b) { return a->expires < b->expires; }), nullptr);
    double bonus = 1;
    for (size_t i = 0; i < corpses_.size(); ++i) {
        if (distance(corpses_[i].x, corpses_[i].y, u.x, u.y) <= e.corpse_range) {
            bonus += e.corpse_bonus;
            corpses_.erase(corpses_.begin() + long(i));
            break;
        }
    }
    Stats stats;
    std::string error;
    if (!ref_.creature(e.creature, "base", u.stats.level, 1, 1, stats, error)) return;
    stats.hp = u.hp_max * .5 * bonus;
    stats.power = u.power * .8;
    double side = mine.size() % 2 ? 1 : -1;
    Unit& echo = add_creature(stats, u.x + u.fx - side * u.fy, u.y + u.fy + side * u.fx, u.team);
    echo.role = Role::Summon;
    echo.owner = u.uid;
    echo.expires = now() + e.duration;
}

bool Combat::strike(Unit& u, Unit& t, const Ability& ab, double boost, double& amount) {
    // Un coup d'équipe ne s'esquive pas ; un coup de rempart se pare.
    bool unavoidable = ab.shape == Shape::Everyone || ab.shape == Shape::Share || ab.shape == Shape::Farthest;
    if (!unavoidable && ab.shape != Shape::Brunt && (t.has(St::Invulnerable) || (t.has(St::Airborne) && ab.ground))) {
        emit("evade", t.uid).by = u.uid;
        return false;
    }
    double soften = 1;
    const StatusRow* guard = t.status(St::Guard);
    if (guard && !unavoidable) {
        Vec v = unit_vector(u.x - t.x, u.y - t.y);
        if (v.first * t.fx + v.second * t.fy >= c_.guard_cos) {
            t.guarded_at = now();
            bool perfect = now() - guard->start <= c_.guard_perfect + 1e-9;
            Event& e = emit("guard", t.uid);
            e.by = u.uid;
            e.flag = perfect;
            if (perfect) {
                add_poise(u, c_.guard_poise);
                return false;
            }
            soften = 1 - guard->value;
        }
    }
    if (ab.shape == Shape::Brunt && t.stats.sturdy) soften *= ab.hold;
    if (ab.power == 0) return true;
    amount = damage(u, t, u.power * ab.power / 100 * boost * soften, ab.affinity, false, ab.id);
    add_poise(t, ab.poise);
    react(u, t, ab, amount);
    if (t.role == Role::Creature) landed(u, ab.id, amount);
    return true;
}

void Combat::react(Unit& u, Unit& t, const Ability& ab, double amount) {
    if (u.stats.trait == "canon" && t.role == Role::Player && amount > 0)
        for (int n = 1; n <= 2; ++n) u.echoes.push_back({now() + n * u.stats.canon_delay, t.uid, amount * u.stats.canon_repeat});
    if (t.stats.trait.empty() || u.role != Role::Player) return;
    if (t.stats.trait == "canon") {
        t.sung_at = now();
    } else if (t.stats.trait == "echo") {
        auto found = t.last_hit.find(u.uid);
        // Plusieurs coups d'un même geste ne comptent pas comme une répétition.
        bool again = found != t.last_hit.end() && found->second.first == ab.id && now() - found->second.second > t.stats.echo_window && amount > 0;
        t.last_hit[u.uid] = {ab.id, now()};
        if (!again) return;
        Event& e = emit("echo", t.uid);
        e.by = u.uid;
        e.id = ab.id;
        damage(t, u, amount * t.stats.echo_ratio, "", false, "echo");
    } else if (t.stats.trait == "door" && t.anger < t.stats.anger_max) {
        t.anger *= t.stats.anger_step;
        t.power *= t.stats.anger_step;
    }
}

void Combat::canon(Unit& u) {
    if (u.stats.trait != "canon") return;
    if (u.sung_at >= 0 && now() - u.sung_at >= u.stats.silence) {
        u.echoes.clear();
        u.sung_at = -1;  // il faut chanter de nouveau avant de pouvoir se taire
        if (now() >= u.hush_ready) {
            u.hush_ready = now() + u.stats.hush_every;
            emit("hush", u.uid);
            add_poise(u, u.stats.poise_max);
        }
    }
    std::vector<Unit::Reprise> due, later;
    for (auto& r : u.echoes) (now() >= r.at - 1e-9 ? due : later).push_back(r);
    u.echoes.swap(later);
    for (auto& r : due) {
        Unit& t = *find(r.uid);
        if (t.alive && !t.has(St::Invulnerable)) damage(u, t, r.amount, "", false, "canon");
    }
}

bool Combat::answer(Unit& u, Unit& t) {
    t.power /= t.anger;
    t.anger = 1;
    t.hp = std::max(0.0, t.hp - t.hp_max / t.stats.answers);
    emit("answer", t.uid).by = u.uid;
    heal(u, u, u.hp_max * t.stats.answer_heal);  // répondre rend son souffle
    if (t.hp > 1e-6 * t.hp_max) return false;
    die(t, &u);
    return true;
}

void Combat::on_hit(Unit& u, Unit& t, const Ability& ab) {
    if (!t.alive) return;
    for (auto& e : ab.effects) {
        if (e.type == Fx::Status && e.on == On::Hit) {
            add_status(u, t, e.status, e.value, e.duration);
        } else if (e.type == Fx::Wound) {
            t.wounds.push_back({now() + e.duration, e.value, u.power * e.pct / 100, u.uid});
            Event& ev = emit("wound", t.uid);
            ev.by = u.uid;
            ev.amount = e.duration;
        } else if (e.type == Fx::Interrupt) {
            if (t.acting && (t.role == Role::Player || t.action.ability->interruptible)) {
                std::string id = t.action.ability->id;
                cancel(t, true);
                Event& ev = emit("interrupt", t.uid);
                ev.by = u.uid;
                ev.id = id;
                if (t.stats.trait == "door") {
                    if (answer(u, t)) return;
                    continue;
                }
                if (t.links > 0) {  // un prénom reconnu : la chaîne perd un maillon
                    --t.links;
                    Event& link = emit("link", t.uid);
                    link.by = u.uid;
                    link.amount = t.links;
                }
                add_poise(t, 15);
            }
        } else if (e.type == Fx::Knockback) {
            if (t.stats.boss) {
                add_poise(t, c_.boss_poise);
            } else {
                cancel(t, false);
                Vec d = unit_vector(t.x - u.x, t.y - u.y);
                dash(t, d.first, d.second, e.distance, .2);
                t.shoved_until = now() + .25;
            }
        }
    }
    accord(u, t, ab);
}

void Combat::accord(Unit& u, Unit& t, const Ability& ab) {
    if (ab.affinity.empty() || u.role != Role::Player) return;
    for (auto& rule : ref_.accords) {
        const StatusRow* state = t.status(rule.status);
        if (rule.affinity != ab.affinity || !state || state->source == u.uid || !t.alive) continue;
        if (now() < lookup(t.accords, rule.id, 0)) continue;
        t.accords[rule.id] = now() + rule.cooldown;
        Event& e = emit("accord", t.uid);
        e.by = u.uid;
        e.id = rule.id;
        double amount = u.power * rule.value / 100;
        if (rule.effect == "bonus_damage") {
            damage(u, t, amount, ab.affinity, false, rule.id);
        } else if (rule.effect == "poise") {
            add_poise(t, rule.value);
        } else if (rule.effect == "heal_weakest") {
            Unit* weakest = nullptr;
            for (Unit* o : allies(u)) if (!weakest || o->hp / o->hp_max < weakest->hp / weakest->hp_max) weakest = o;
            if (weakest) heal(u, *weakest, amount);
        } else if (rule.effect == "chain") {
            std::vector<Unit*> near;
            for (Unit* f : foes(u)) if (f != &t && gap(*f, t) <= 6) near.push_back(f);
            std::stable_sort(near.begin(), near.end(), [&](Unit* x, Unit* y) { return gap(*x, t) < gap(*y, t); });
            for (size_t i = 0; i < near.size() && i < 2; ++i) damage(u, *near[i], amount, ab.affinity, false, rule.id);
        }
    }
}

double Combat::damage(Unit& u, Unit& t, double raw, const std::string& affinity, bool dot, const std::string& via) {
    if (!t.alive || raw <= 0 || t.stats.trait == "door") return 0;
    double amount = raw;
    bool crit = false;
    if (!dot) {
        amount *= 1 + c_.variance * (2 * rng.next() - 1);
        crit = u.role == Role::Player && rng.next() < c_.crit_chance;
        if (crit) amount *= c_.crit_mult;
    }
    amount *= 1 - std::min(c_.cap_weaken, u.value(St::Weaken));
    if (room_ && room_->lit(u)) amount *= 1 - room_->rule.soften;
    double armor = t.stats.armor * (1 - std::min(1.0, t.value(St::Fracture)));
    amount *= std::max(1 - c_.cap_reduction, 100 / (100 + armor));
    amount *= 1 + std::min(c_.cap_vulnerable, t.value(St::Vulnerable));
    if (now() < t.staggered_until) amount *= 1 + c_.stagger_damage;
    if (!affinity.empty()) amount *= lookup(t.stats.affinity_taken, affinity, 1);
    if (t.links) amount *= 1 - t.stats.link_guard * t.links;
    int ra = 0, rb = 0;
    if (players(u, t, ra, rb)) {
        amount *= c_.versus_damage * find(ra)->stats.versus_dealt * find(rb)->stats.versus_taken;
        for (int uid : {ra, rb}) {
            Unit& p = *find(uid);
            if (now() - p.duel_last > c_.duel_forget) p.duel_since = now();
            p.duel_last = now();
        }
    }
    double absorbed = 0;
    if (t.shield > 0 && t.shield_until > now()) {
        absorbed = std::min(t.shield, amount);
        t.shield -= absorbed;
        if (t.shield <= 1e-9 && t.acting && t.action.ability->ward > 0) {
            emit("ward_broken", t.uid).by = u.uid;
            cancel(t, true);
            add_poise(t, t.stats.poise_max);
        }
    }
    double lost = std::min(t.hp, amount - absorbed);
    t.hp -= lost;
    t.taken += lost;
    t.hurt_at = now();
    Unit* owner = find(u.owner);
    (owner ? *owner : u).dealt += lost + absorbed;
    Event& e = emit("damage", t.uid);
    e.by = u.uid;
    e.id = via;
    e.amount = amount;
    e.absorbed = absorbed;
    e.flag = crit;
    if (t.role == Role::Creature) t.threat[u.uid] += (lost + absorbed) * (u.stats.protection ? c_.threat_protection : c_.threat_damage);
    if (!dot && u.has(St::Lifesteal)) heal(u, u, lost * u.value(St::Lifesteal));
    if (t.hp <= 1e-9) die(t, &u);
    return lost + absorbed;
}

// Part des soins et boucliers reçus : elle baisse quand un affrontement entre joueurs dure. Toujours 1 contre les créatures.
double Combat::recovery(const Unit& t) const {
    if (now() - t.duel_last > c_.duel_forget) return 1;
    return std::max(c_.duel_recovery_min, 1 - c_.duel_recovery_loss * std::max(0.0, now() - t.duel_since - c_.duel_recovery_after));
}

void Combat::heal(Unit& u, Unit& t, double amount) {
    if (!t.alive) return;
    amount *= recovery(t);
    double gain = std::min(t.hp_max - t.hp, amount);
    t.hp += gain;
    u.healed += gain;
    if (gain <= 0) return;
    Event& e = emit("heal", t.uid);
    e.by = u.uid;
    e.amount = gain;
    for (Unit* f : foes(u)) if (f->role == Role::Creature && !f->threat.empty()) f->threat[u.uid] += gain * c_.threat_heal;
}

void Combat::add_poise(Unit& t, double amount) {
    double limit = t.stats.poise_max;
    if (limit <= 0 || !t.alive || now() < t.staggered_until || amount <= 0) return;
    t.poise += amount;
    t.poise_hit = now();
    if (t.poise < limit) return;
    t.poise = 0;
    t.staggered_until = now() + c_.stagger_duration;
    cancel(t, true);
    t.dashing = false;
    emit("stagger", t.uid);
}

void Combat::add_status(Unit& u, Unit& t, St kind, double value, double duration) {
    if (!t.alive || kind == St::None || (kind == St::Taunt && t.role != Role::Creature)) return;
    if ((kind == St::Stun || kind == St::Root) && hurts(u, t)) {
        if (t.stats.boss) {
            add_poise(t, c_.boss_poise);
            return;
        }
        auto it = t.controls.find(kind);
        int count = it == t.controls.end() || now() - it->second.second > c_.diminish_window ? 0 : it->second.first;
        duration *= c_.diminish[std::min(size_t(count), c_.diminish.size() - 1)];
        int ra = 0, rb = 0;
        if (players(u, t, ra, rb)) duration *= c_.versus_control;
        t.controls[kind] = {count + 1, now()};
        if (duration <= 0) {
            emit("immune", t.uid);
            return;
        }
        if (kind == St::Stun) cancel(t, true);
    }
    StatusRow row{kind, value, now() + duration, u.uid, now(), now() + 1.0};
    for (auto& old : t.statuses) {
        if (old.kind != kind) continue;
        if (old.value > value && old.until > now()) return;
        if (kind == St::Stun || kind == St::Root) row.until = std::max(row.until, old.until);  // un second, plus court, ne libère jamais plus tôt
        row.next_tick = std::min(row.next_tick, old.next_tick);
        old = row;
        return;
    }
    t.statuses.push_back(row);
}

// `still` : un bond de longueur nulle dure autant qu'un autre.
void Combat::dash(Unit& u, double dx, double dy, double dist, double duration, bool still) {
    if (!still && (dist <= 0 || (dx == 0 && dy == 0))) return;
    u.dashing = true;
    u.dash_x = dx * dist / duration;
    u.dash_y = dy * dist / duration;
    u.dash_until = now() + duration;
    u.dash_left = duration;
}

void Combat::die(Unit& t, Unit* killer) {
    if (!t.alive) return;
    t.alive = false;
    t.hp = 0;
    t.acting = t.dashing = t.landing = false;
    t.statuses.clear();
    t.wounds.clear();
    t.shield = 0;
    if (t.role == Role::Creature) corpses_.push_back({t.x, t.y, now()});
    for (auto& o : units) o->threat.erase(t.uid);
    emit("death", t.uid).by = killer ? killer->uid : 0;
}

// ---------------------------------------------------------------- créatures

Unit* Combat::choose_target(Unit& u) {
    if (const StatusRow* taunt = u.status(St::Taunt)) {
        Unit* t = find(taunt->source);
        if (t && t->alive) return t;
    }
    Unit* best = nullptr;
    double most = 0;
    for (auto& row : u.threat) {
        Unit* t = find(row.first);
        if (t && t->alive && (!best || row.second > most)) { best = t; most = row.second; }
    }
    if (best) return best;
    if (u.stats.neutral && u.role == Role::Creature) return nullptr;
    for (Unit* f : foes(u)) {
        double d = gap(u, *f);
        if (f->team != u.team && d <= u.stats.aggro && (!best || d < most)) { best = f; most = d; }
    }
    if (best && u.role == Role::Creature) u.threat[best->uid] = 1.0;
    return best;
}

void Combat::think(Unit& u) {
    if (now() < u.staggered_until || u.has(St::Stun) || u.acting || u.dashing) {
        u.wx = u.wy = 0;
        return;
    }
    for (auto& ph : u.stats.phases) {
        if (std::find(u.phases.begin(), u.phases.end(), ph.id) != u.phases.end() || u.hp > u.hp_max * ph.hp_below) continue;
        u.phases.push_back(ph.id);
        u.power *= ph.power_mult;
        u.haste += ph.haste;
        emit("phase", u.uid).id = ph.text;
        int n = 0;
        for (auto& s : ph.summon) {
            for (int i = 0; i < s.second; ++i) {
                ++n;
                double side = n % 2 ? 1 : -1;
                Stats stats;
                std::string error;
                if (ref_.creature(s.first, "base", 0, 1, 1, stats, error)) add_creature(stats, u.x, u.y + side * (2 + n / 2), u.team).caller = u.uid;
            }
        }
    }
    if (!u.threat.empty() && u.engaged < 0) u.engaged = now();
    if (u.stats.rage_after >= 0 && u.engaged >= 0 && now() - u.engaged >= u.stats.rage_after + u.rages * u.stats.rage_every) {
        ++u.rages;
        u.power *= u.stats.rage_mult;
        Event& e = emit("enrage", u.uid);
        e.id = u.stats.rage_text;
        e.amount = u.rages;
    }
    if (arena_ <= 0 && u.role == Role::Creature && distance(u.x, u.y, u.hx, u.hy) > u.stats.leash) {
        u.x = u.hx;
        u.y = u.hy;
        u.hp = u.hp_max;
        u.poise = 0;
        u.power = u.stats.power;
        u.haste = 0;
        u.phases.clear();
        u.last_hit.clear();
        u.anger = 1;
        u.engaged = -1;
        u.rages = 0;
        u.threat.clear();
        u.statuses.clear();
        u.focus = 0;
        emit("reset", u.uid);
        for (size_t i = 0; i < units.size(); ++i) if (units[i]->alive && units[i]->caller == u.uid) withdraw(units[i]->uid);
        return;
    }
    Unit* target = choose_target(u);
    if (target && room_ && room_->lit(u) && now() - u.hurt_at >= room_->rule.wake) {  // calmée : aucun geste, aucun pas
        u.wx = u.wy = 0;
        u.focus = target->uid;
        return;
    }
    if (!target) {
        Unit* owner = find(u.owner);
        u.wx = u.wy = 0;
        u.focus = 0;
        if (owner && gap(u, *owner) > 3) {
            u.focus = owner->uid;
            Vec d = unit_vector(owner->x - u.x, owner->y - u.y);
            u.wx = d.first;
            u.wy = d.second;
        }
        return;
    }
    u.focus = target->uid;
    double dist = gap(u, *target), basic = 0;
    for (auto& ab : u.stats.abilities) {
        double limit = ab.shape == Shape::Around ? ab.radius : ab.range;
        if (ab.priority == 1) basic = limit;
        if (ready(u, ab.id) || (ab.team_min && ab.team_min > party(u))) continue;
        Unit* goal = target;
        if (ab.shape == Shape::Ally) {
            goal = nullptr;
            for (Unit* o : allies(u))
                if (o->role == Role::Creature && o->hp < .7 * o->hp_max && gap(*o, u) <= limit && (!goal || o->hp / o->hp_max < goal->hp / goal->hp_max)) goal = o;
            if (!goal) continue;
        } else if (dist - target->stats.radius > limit * (ab.shape != Shape::Target ? .9 : 1)) {
            continue;
        }
        if (begin(u, ab.id, goal->uid, nullptr).ok) {
            u.wx = u.wy = 0;
            return;
        }
    }
    face(u, target->x - u.x, target->y - u.y);
    double near = std::max(u.stats.radius + target->stats.radius + .2, (basic != 0 ? basic : 2) * .75);
    u.wx = dist > near ? u.fx : 0;
    u.wy = dist > near ? u.fy : 0;
}

// ---------------------------------------------------------------- pas de simulation

void Combat::advance(Unit& u) {
    // On compte le trajet, pas l'heure : un élan demandé entre deux pas dure autant qu'un élan né pendant un pas.
    const bool rushing = u.dashing;
    if (rushing) {
        if (u.dash_left > 1e-9) {
            if (!u.driven) {
                u.x += u.dash_x * dt_;
                u.y += u.dash_y * dt_;
            }
            u.dash_left -= dt_;
        }
        if (u.dash_left <= 1e-9 && !u.landing) u.dashing = false;
    }
    if (u.driven) return;
    if (!rushing && !(u.has(St::Stun) || u.has(St::Root) || now() < u.staggered_until)) {
        double speed = u.stats.speed * (1 - std::min(c_.cap_slow, u.value(St::Slow))) * (1 + u.value(St::Speed));
        if (u.acting) speed *= c_.cast_move;
        if (u.wx != 0 || u.wy != 0) {
            u.x += u.wx * speed * dt_;
            u.y += u.wy * speed * dt_;
            if (!u.acting) face(u, u.wx, u.wy);
        }
    }
    keep(u);
}

// Personne ne sort de l'arène, ni de ce qu'il en reste. Une unité conduite par l'hôte ne bouge pas : il applique lui-même `radius`.
void Combat::keep(Unit& u) {
    const double edge = room_ && room_->rule.type == RoomRule::Shrink ? room_->radius : arena_;
    if (edge <= 0 || u.driven) return;
    double n = std::sqrt(u.x * u.x + u.y * u.y);
    if (n > edge) { u.x = u.x * edge / n; u.y = u.y * edge / n; }
}

void Combat::separate() {
    std::vector<Unit*> crowd;
    for (auto& o : units) if (o->alive && o->role != Role::Player) crowd.push_back(o.get());
    for (size_t i = 0; i < crowd.size(); ++i) {
        for (size_t j = i + 1; j < crowd.size(); ++j) {
            Unit &a = *crowd[i], &b = *crowd[j];
            double room = a.stats.radius + b.stats.radius, d = gap(a, b);
            if (d >= room) continue;
            Vec v = unit_vector(b.x - a.x, b.y - a.y);
            if (v == Vec(0, 0)) v = {0, 1};
            double push = (room - d) * .25;
            if (!a.stats.boss && !a.driven) { a.x -= v.first * push; a.y -= v.second * push; }
            if (!b.stats.boss && !b.driven) { b.x += v.first * push; b.y += v.second * push; }
        }
    }
}

int Combat::party(const Unit& u) const {
    int n = 0;
    for (auto& o : units) n += o->role == Role::Player && o->team != u.team && !o->gone;
    return n;
}

void Combat::mend(Unit& u) {
    for (size_t i = 0; i < u.wounds.size();) {
        Unit::Wound w = u.wounds[i];
        bool sewn = u.hp >= w.close_at * u.hp_max - 1e-9;
        if (!sewn && now() < w.until - 1e-9) { ++i; continue; }
        u.wounds.erase(u.wounds.begin() + long(i));
        if (sewn) { emit("sewn", u.uid); continue; }
        damage(*find(w.source), u, w.raw, "", true, "wound");
        if (!u.alive) return;
    }
}

void Combat::upkeep(Unit& u) {
    std::vector<St> kinds;
    for (auto& s : u.statuses) kinds.push_back(s.kind);
    for (St kind : kinds) {
        StatusRow* row = nullptr;
        for (auto& s : u.statuses) if (s.kind == kind) row = &s;
        if (!row) continue;
        double until = row->until;
        if ((is_dot(kind) || kind == St::Regen) && now() >= row->next_tick - 1e-9 && row->next_tick <= until + 1e-9) {
            row->next_tick += 1.0;
            Unit* found = find(row->source);
            Unit& source = found ? *found : u;
            double amount = source.power * row->value / 100;
            if (kind == St::Regen) heal(source, u, amount);
            else damage(source, u, amount, "", true, "");
            if (!u.alive) return;
        }
        if (now() >= until - 1e-9) u.clear(kind);
    }
    if (u.role == Role::Player && now() - u.spent_at >= c_.endurance_delay) u.endurance = std::min(c_.endurance_max, u.endurance + c_.endurance_regen * dt_);
    if (u.poise != 0 && now() - u.poise_hit >= c_.stagger_delay) u.poise = std::max(0.0, u.poise - c_.stagger_regen * dt_);
    if (u.expires >= 0 && now() >= u.expires) die(u, nullptr);
}

void Combat::tick_zones() {
    for (size_t i = 0; i < zones.size();) {
        Zone& z = zones[i];
        Unit& source = *find(z.source);
        if (z.follow) {
            if (!source.alive) { zones.erase(zones.begin() + long(i)); continue; }
            z.x = source.x;
            z.y = source.y;
        }
        const Effect& e = z.effect;
        if (now() >= z.next - 1e-9) {
            z.next += e.tick;
            for (auto& o : units) {
                Unit& u = *o;
                if (!u.alive || distance(u.x, u.y, z.x, z.y) - u.stats.radius > e.radius || !clear(z.x, z.y, source, u)) continue;
                if (friendly(source, u) && (e.heal_pct != 0 || !hurts(source, u))) {
                    // Un sol qui soigne les siens ne les blesse jamais, même dégâts alliés activés.
                    if (e.heal_pct != 0 && u.role == Role::Player) heal(source, u, source.power * e.heal_pct / 100);
                } else if (hurts(source, u) && !u.has(St::Invulnerable) && !u.has(St::Airborne)) {
                    if (e.damage_pct != 0) damage(source, u, source.power * e.damage_pct / 100, z.affinity, false, "zone");
                    if (e.status != St::None) add_status(source, u, e.status, e.status_value, e.status_duration);
                }
            }
        }
        if (now() >= z.until - 1e-9) zones.erase(zones.begin() + long(i));
        else ++i;
    }
}

// ---------------------------------------------------------------- règle de la salle, voir tools/combat/room.py

bool Room::lit(const Unit& u) const {
    if (rule.type != RoomRule::Lamp || !carrier || u.role != Role::Creature || u.stats.boss) return false;
    return distance(u.x, u.y, x, y) - u.stats.radius <= rule.calm;
}
bool Room::inside(const Unit& u) const {
    double a = angle * kRadian;
    return std::fabs(u.x * std::sin(a) - u.y * std::cos(a)) <= rule.width / 2 + u.stats.radius;
}

bool Combat::set_room(const RoomRule& rule, double hp, double power, double hall) {
    room_.reset();
    if (hall <= 0) hall = arena_;
    if (rule.type == RoomRule::None) return true;
    if (hall <= 0 && (rule.type == RoomRule::Tide || rule.type == RoomRule::Shrink)) return false;
    room_ = std::make_unique<Room>();
    room_->rule = rule;
    room_->hp = hp;
    room_->power = power;
    room_->x = rule.x;
    room_->y = rule.y;
    room_->left = rule.burn;
    room_->place.team = -1;
    room_->place.role = Role::Place;
    room_->hall = room_->radius = hall;
    return true;
}

void Combat::drop_lamp(const char* state) {
    Event& e = emit("lamp", room_->carrier);
    e.id = state;
    e.amount = room_->left;
    room_->carrier = 0;
}

void Combat::step_room() {
    switch (room_->rule.type) {
        case RoomRule::Hush: return step_hush();
        case RoomRule::Lamp: return step_lamp();
        case RoomRule::Sweep: return step_sweep();
        case RoomRule::Haven: return step_haven();
        case RoomRule::Gather: return step_gather();
        case RoomRule::Posts: return step_posts();
        case RoomRule::Call: return step_call();
        case RoomRule::Replay: return step_replay();
        case RoomRule::Tide: return step_tide();
        case RoomRule::Shrink: return step_shrink();
        case RoomRule::Tremor: return step_tremor();
        case RoomRule::Chase: return step_chase();
        case RoomRule::Refrain:  // tout se joue dans landed
        case RoomRule::None: return;
    }
}

void Combat::step_hush() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    double turn = rule.loud + rule.quiet, into = now() - turn * std::floor(now() / turn + 1e-9);
    bool quiet = into >= rule.loud - 1e-9;
    if (quiet != r.quiet) {
        r.quiet = quiet;
        r.told = false;
        r.steps.clear();
        emit(quiet ? "hush" : "loud", 0).amount = quiet ? rule.quiet : rule.loud;
    }
    bool listening = quiet && into >= rule.loud + rule.grace - 1e-9;
    const size_t n = units.size();
    for (size_t i = 0; i < n; ++i) {
        Unit& u = *units[i];
        if (!u.alive || u.role != Role::Player) continue;
        auto old = r.was.find(u.uid);
        bool known = old != r.was.end();
        Vec from = known ? old->second : Vec(u.x, u.y);
        r.was[u.uid] = {u.x, u.y};
        if (!listening || r.told || !known || now() < u.shoved_until) continue;  // être projeté ne compte pas comme un pas
        double& walked = r.steps[u.uid];
        walked += distance(u.x, u.y, from.first, from.second);
        if (walked <= rule.steps) continue;
        r.told = true;
        emit("heard", u.uid);
        if (r.calls >= rule.calls_max) continue;
        ++r.calls;
        Stats stats;
        std::string error;
        if (ref_.creature(rule.calls, "base", 0, r.hp, r.power, stats, error)) {
            const int who = u.uid;  // l'ajout peut déplacer la liste des unités
            add_creature(stats, rule.x, rule.y).threat[who] = 1;
        }
    }
}

void Combat::step_lamp() {
    Room& r = *room_;
    Unit* u = find(r.carrier);
    if (!u) return;
    if (!u->alive || u->has(St::Stun)) return drop_lamp("dropped");
    r.x = u->x;
    r.y = u->y;
    r.left -= dt_;
    if (r.left <= 1e-9) {
        r.left = 0;
        drop_lamp("out");
    }
}

void Combat::step_sweep() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    int turn = 0;
    double at = 0;
    const Hour hour = appointment(turn, at);
    if (hour == Hour::Announce) {
        r.angle = rule.angles[size_t(turn) % rule.angles.size()];
        announce("chain", r.angle, at);  // `amount` : l'axe en degrés
    }
    if (hour != Hour::Strike) return;
    std::vector<int> hit;
    for (auto& u : units) if (u->alive && r.inside(*u) && !u->has(St::Invulnerable)) hit.push_back(u->uid);
    Event& e = emit("sweep", 0);
    e.amount = r.angle;
    e.absorbed = double(hit.size());
    for (int uid : hit) {
        Unit& u = *find(uid);
        if (u.stats.boss) {  // trop lourd pour tomber : il perd l'équilibre, et le geste qu'il préparait
            add_poise(u, rule.boss_poise);
            continue;
        }
        damage(r.place, u, (u.role == Role::Player ? rule.player_hp * r.power : rule.creature_hp) * u.hp_max, {}, true, "room");
        u.threat.erase(0);
    }
}

// -- rendez-vous : annoncés `warn` secondes avant, tenus à l'heure. Un tour sans personne pour le tenir n'est pas annoncé.

Combat::Hour Combat::appointment(int& turn, double& at) {
    Room& r = *room_;
    if (!r.taut) {
        at = r.rule.first + r.round * r.rule.period;
        if (now() < at - r.rule.warn - 1e-9) return Hour::Wait;
        turn = r.round++;
        return Hour::Announce;
    }
    if (now() < r.at - 1e-9) return Hour::Wait;
    r.taut = false;
    return Hour::Strike;
}

void Combat::announce(const char* kind, double amount, double at) {
    room_->taut = true;
    room_->at = at;
    Event& e = emit(kind, 0);
    e.amount = amount;
    e.absorbed = at;
}

std::vector<Unit*> Combat::present() const {
    std::vector<Unit*> out;
    for (auto& u : units) if (u->alive && u->role == Role::Player) out.push_back(u.get());
    return out;
}

// Le lieu touche cette personne d'une part de sa vie, sans jamais devenir une cible.
void Combat::harm(Unit& u, double part) {
    if (u.alive && !u.has(St::Invulnerable)) damage(room_->place, u, part * room_->power * u.hp_max, {}, true, "room");
}

void Combat::out(const std::vector<Unit*>& hit) {
    emit("struck", 0).amount = double(hit.size());
    for (Unit* u : hit) harm(*u, room_->rule.player_hp);
}

void Combat::step_haven() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    int turn = 0;
    double at = 0;
    const Hour hour = appointment(turn, at);
    if (hour == Hour::Announce) {
        r.marks.clear();
        for (int i = 0; i < rule.open; ++i) r.marks.push_back(rule.spots[size_t(turn + i) % rule.spots.size()]);
        announce("haven", rule.open, at);
    }
    if (hour != Hour::Strike) return;
    std::vector<Unit*> people = present(), outside;
    std::set<int> safe;
    for (const Vec& m : r.marks) {
        std::vector<std::pair<double, int>> near;
        for (Unit* u : people) if (!safe.count(u->uid)) near.emplace_back(distance(u->x, u->y, m.first, m.second), u->uid);
        std::sort(near.begin(), near.end());
        for (size_t i = 0; i < near.size() && i < size_t(rule.holds); ++i) if (near[i].first <= rule.radius) safe.insert(near[i].second);
    }
    r.marks.clear();
    for (Unit* u : people) if (!safe.count(u->uid)) outside.push_back(u);
    out(outside);
}

void Combat::step_gather() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    int turn = 0;
    double at = 0;
    const Hour hour = appointment(turn, at);
    if (hour == Hour::Announce) {
        int entered = 0;
        for (auto& u : units) entered += u->role == Role::Player && !u->gone;
        if (entered < 2) return;  // entrée seule : rien à rejoindre, personne à fuir
        r.near = rule.near[size_t(turn) % rule.near.size()];
        announce("gather", r.near ? 1 : 0, at);
    }
    if (hour != Hour::Strike) return;
    std::vector<Unit*> hit;
    for (Unit* u : present()) {
        bool close = false;
        // Rester près d'une personne tombée compte : on ne punit pas qui a perdu les siens.
        for (auto& o : units) close |= o.get() != u && o->role == Role::Player && (r.near ? !o->gone : o->alive) && gap(*u, *o) <= rule.radius;
        if (close != r.near) hit.push_back(u);
    }
    out(hit);
}

void Combat::step_posts() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    int turn = 0;
    double at = 0;
    const Hour hour = appointment(turn, at);
    if (hour == Hour::Announce) {
        size_t n = std::max(size_t(1), std::min(rule.spots.size(), present().size()));
        r.marks.assign(rule.spots.begin(), rule.spots.begin() + long(n));
        announce("posts", double(n), at);
    }
    if (hour != Hour::Strike) return;
    std::vector<Unit*> people = present();
    size_t kept = 0;
    for (const Vec& m : r.marks) kept += std::any_of(people.begin(), people.end(), [&](Unit* u) { return distance(u->x, u->y, m.first, m.second) <= rule.radius; });
    const bool done = kept == r.marks.size();
    r.marks.clear();
    if (!done) return out(people);
    emit("kept", 0);
    for (size_t i = 0, n = units.size(); i < n; ++i) {
        Unit& u = *units[i];
        if (u.alive && u.role == Role::Creature) add_poise(u, u.stats.boss ? rule.boss_poise : u.stats.poise_max);
    }
}

void Combat::step_call() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    int turn = 0;
    double at = 0;
    const Hour hour = appointment(turn, at);
    if (hour == Hour::Announce) {
        std::vector<Unit*> people = present();
        if (people.size() < (rule.self ? 1u : 2u)) return;  // sans personne pour répondre, aucun nom n'est appelé
        Unit& u = *people[size_t(turn) % people.size()];
        r.named = u.uid;
        r.answered = false;
        announce("named", 0, at);
        events.back().uid = u.uid;
        if (rule.sleep) {
            cancel(u, false);
            add_status(r.place, u, St::Stun, 1, rule.warn);
        }
    }
    if (hour != Hour::Strike) return;
    Unit* u = find(r.named);
    r.named = 0;
    if (u && u->alive && !r.answered) out({u});
}

const char* Combat::hailed(Unit& u, Unit& target) {
    Room& r = *room_;
    if (r.named != target.uid || r.answered || (&u == &target) != r.rule.self) return "none";
    r.answered = true;
    target.clear(St::Stun);
    heal(u, target, r.rule.heal * target.hp_max);
    return "answered";
}

void Combat::step_replay() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    if (tick % kBite == 0) {  // le lieu regarde deux fois par seconde
        r.seen.erase(std::remove_if(r.seen.begin(), r.seen.end(), [&](const auto& row) { return !(row.first > now() - rule.ago - 1); }), r.seen.end());
        std::vector<Vec> spots;
        for (Unit* u : present()) spots.emplace_back(u->x, u->y);
        r.seen.emplace_back(now(), std::move(spots));
    }
    int turn = 0;
    double at = 0;
    const Hour hour = appointment(turn, at);
    if (hour == Hour::Announce) {
        r.marks.clear();
        for (auto row = r.seen.rbegin(); row != r.seen.rend(); ++row)
            if (row->first <= now() - rule.ago + 1e-9) { r.marks = row->second; break; }
        if (r.marks.empty()) return;
        announce("replay", double(r.marks.size()), at);
    }
    if (hour != Hour::Strike) return;
    std::vector<Unit*> hit;
    for (Unit* u : present())
        if (std::any_of(r.marks.begin(), r.marks.end(), [&](const Vec& m) { return distance(u->x, u->y, m.first, m.second) <= rule.radius; })) hit.push_back(u);
    r.marks.clear();
    out(hit);
}

// -- règles qui durent tout le combat

void Combat::step_tide() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    const double turn = rule.slack + rule.flow, n = std::floor(now() / turn + 1e-9);
    const bool flow = now() - turn * n >= rule.slack - 1e-9;
    if (flow != r.flowing) {
        r.flowing = flow;
        r.angle = rule.angles[size_t(n) % rule.angles.size()];
        Event& e = emit(flow ? "flow" : "slack", 0);  // `amount` la durée, `absorbed` le sens en degrés
        e.amount = flow ? rule.flow : rule.slack;
        e.absorbed = r.angle;
    }
    if (!flow) return;
    const double dx = std::cos(r.angle * kRadian), dy = std::sin(r.angle * kRadian);
    for (size_t i = 0, count = units.size(); i < count; ++i) {
        Unit& u = *units[i];
        if (!u.alive || u.stats.boss) continue;
        if (!u.driven) {  // qui ne marche pas s'ancre
            const bool still = u.role == Role::Player && u.wx == 0 && u.wy == 0 && !u.dashing;
            const double pull = rule.speed * (still ? rule.brace : 1) * dt_;
            u.x += dx * pull;
            u.y += dy * pull;
            keep(u);
        }
        if (u.role == Role::Player && tick % kBite == 0 && u.x * dx + u.y * dy >= r.hall - rule.edge) harm(u, rule.edge_hp / 2);
    }
}

void Combat::step_shrink() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    bool writer = false, loose = false;
    for (auto& u : units) {
        if (!u->alive || u->role != Role::Creature || std::find(rule.feeders.begin(), rule.feeders.end(), u->stats.key) == rule.feeders.end()) continue;
        writer = true;
        loose |= now() - u->hurt_at >= rule.wake;
    }
    const char* wall = !writer ? "open" : loose ? "closing" : "held";
    if (r.wall != wall) {
        r.wall = wall;
        Event& e = emit("wall", 0);
        e.id = wall;
        e.amount = r.radius;
    }
    const bool closing = writer && loose;
    if (closing) r.radius = std::max(rule.to, r.radius - rule.rate * dt_);
    else if (!writer) r.radius = std::min(r.hall, r.radius + 2 * rule.rate * dt_);
    for (size_t i = 0, count = units.size(); i < count; ++i) {
        Unit& u = *units[i];
        if (!u.alive || std::sqrt(u.x * u.x + u.y * u.y) <= r.radius) continue;
        keep(u);
        if (u.role == Role::Player && closing && tick % kBite == 0) harm(u, rule.pinch / 2);
    }
}

// Coups que le lieu supporte pendant une respiration.
int Combat::most() const {
    int entered = 0;
    for (auto& u : units) entered += u->role == Role::Player && !u->gone;
    return room_->rule.blows * entered;
}

void Combat::step_tremor() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    const double turn = rule.calm_for + rule.breath;
    const bool deep = now() - turn * std::floor(now() / turn + 1e-9) >= rule.calm_for - 1e-9;
    if (deep == r.deep) return;
    r.deep = deep;
    r.shook = false;
    r.blows = 0;
    Event& e = emit(deep ? "breath" : "calm", 0);  // `amount` la durée, `absorbed` les coups permis
    e.amount = deep ? rule.breath : rule.calm_for;
    e.absorbed = most();
}

// Une personne vient de toucher une créature.
void Combat::landed(Unit& u, const std::string& ability, double amount) {
    if (!room_ || u.role != Role::Player || (room_->rule.type != RoomRule::Tremor && room_->rule.type != RoomRule::Refrain)) return;
    Room& r = *room_;
    Room::Last& last = r.last[u.uid];
    if (last.at == now()) return;  // un même geste peut toucher plusieurs cibles
    const int times = last.ability == ability && now() - last.at < r.rule.rest - 1e-9 ? last.times + 1 : 1;
    last = {ability, now(), times};
    if (r.rule.type == RoomRule::Refrain) {
        if (times < r.rule.times || amount <= 0) return;
        emit("refrain", u.uid).id = ability;
        damage(r.place, u, std::min(amount * r.rule.ratio, r.rule.most_hp * u.hp_max), {}, true, "room");
    } else if (r.deep && !r.shook && ++r.blows > most()) {
        r.shook = true;  // une seule secousse par respiration
        emit("quake", 0);
        out(present());
    }
}

// Une personne vient de courir ou de bondir : la coulée la suit.
void Combat::ran(const Unit& u) {
    if (!room_ || room_->rule.type != RoomRule::Chase || u.role != Role::Player || room_->runner == u.uid) return;
    room_->runner = u.uid;
    emit("chase", u.uid);
}

void Combat::step_chase() {
    Room& r = *room_;
    const RoomRule& rule = r.rule;
    Unit* prey = find(r.runner);
    if (prey && prey->alive) {
        const double far = distance(prey->x, prey->y, r.x, r.y), pace = std::min(far, rule.speed * dt_);
        if (far > 1e-9) {
            r.x += (prey->x - r.x) * pace / far;
            r.y += (prey->y - r.y) * pace / far;
        }
    }
    if (tick % kBite) return;
    for (size_t i = 0, count = units.size(); i < count; ++i) {
        Unit& u = *units[i];
        if (!u.alive || u.stats.boss || u.role == Role::Summon || distance(u.x, u.y, r.x, r.y) - u.stats.radius > rule.radius) continue;
        if (u.role == Role::Player) {
            harm(u, rule.player_hp / 2);
        } else {
            damage(r.place, u, rule.creature_hp / 2 * u.hp_max, {}, true, "room");
            u.threat.erase(0);
        }
    }
}

void Combat::step() {
    ++tick;
    size_t n = units.size();
    for (size_t i = 0; i < n; ++i) if (units[i]->landing && units[i]->dash_left <= 1e-9) land(*units[i]);  // avant que les créatures agissent
    for (size_t i = 0; i < n; ++i) if (units[i]->alive && units[i]->role != Role::Player) think(*units[i]);
    n = units.size();
    for (size_t i = 0; i < n; ++i) {
        Unit& u = *units[i];
        if (!u.alive) continue;
        if (u.acting && now() >= u.action.end - 1e-9) {
            Action a = u.action;
            u.acting = false;
            resolve(u, a);
        }
        if (u.alive) advance(u);
        if (u.alive) upkeep(u);
        if (u.alive) canon(u);
        if (u.alive && !u.wounds.empty()) mend(u);
    }
    separate();
    tick_zones();
    if (room_) step_room();
    for (auto& u : units) u->intents = 0;
    corpses_.erase(std::remove_if(corpses_.begin(), corpses_.end(), [&](const Corpse& c) { return now() - c.when >= 30; }), corpses_.end());
}

int Combat::outcome() const {
    bool players = false, creatures = false;
    for (auto& u : units) {
        players |= u->alive && u->role == Role::Player;
        creatures |= u->alive && u->role == Role::Creature;
    }
    return !players ? 2 : !creatures ? 1 : 0;
}

}  // namespace aelyra
