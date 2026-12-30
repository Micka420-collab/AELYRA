#include "zone/realm.h"

#include <algorithm>
#include <cmath>

namespace aelyra {
namespace {

constexpr double kFar = 1e6;
constexpr double kPi = 3.14159265358979323846;
constexpr double kMasked = .25;  // une créature dont la cible se cache revérifie quatre fois par seconde

bool sane(double v) { return std::isfinite(v) && std::fabs(v) < kFar; }
bool sane(const Spot& s) { return sane(s.x) && sane(s.y) && sane(s.z); }
double flat(const Spot& a, const Spot& b) { return std::hypot(a.x - b.x, a.y - b.y); }

// Un nom de personnage finit dans des clés du grand livre : ni séparateur, ni caractère de contrôle.
bool sound_key(const std::string& key) {
    if (key.empty() || key.size() > 64) return false;
    for (char c : key) if (static_cast<unsigned char>(c) <= ' ' || c == ':' || c == 127) return false;
    return true;
}

// « r:12 » désigne ce qui reste de la créature 12.
Id remains_id(const std::string& target) {
    if (target.size() < 3 || target.size() > 11 || target.compare(0, 2, "r:") != 0) return 0;
    uint64_t id = 0;
    for (size_t i = 2; i < target.size(); ++i) {
        if (target[i] < '0' || target[i] > '9') return 0;
        id = id * 10 + uint64_t(target[i] - '0');
    }
    return id > 0xFFFFFFFFu ? 0 : Id(id);
}

bool number(const std::string& text, int64_t& out) {
    if (text.empty() || text.size() > 10) return false;
    out = 0;
    for (char c : text) {
        if (c < '0' || c > '9') return false;
        out = out * 10 + (c - '0');
    }
    return out >= 1 && out <= Ledger::kMaxAmount;
}

bool is_in(const std::string& word, std::initializer_list<const char*> list) {
    for (const char* w : list) if (word == w) return true;
    return false;
}

Reply no(const std::string& why) { return {false, why, ""}; }
Reply yes(const std::string& what = "") { return {true, "", what}; }

}  // namespace

// ---------------------------------------------------------------- table des demandes

const std::vector<Realm::Verb>& Realm::verbs() {
    static const std::vector<Verb> table = {
        {"use", 1, 1, &Realm::use},            // objet ou « r:<id> »
        {"accept", 1, 1, &Realm::accept},      // quête proposée par la personne à qui l'on parle
        {"answer", 2, 3, &Realm::answer},      // quête, étape, option
        {"deposit", 1, 2, &Realm::deposit},    // tout | objets | or | <objet>, quantité
        {"withdraw", 1, 2, &Realm::withdraw},
        {"equip", 1, 1, &Realm::equip},
        {"unequip", 1, 1, &Realm::unequip},    // emplacement
        {"voie", 1, 1, &Realm::voie},          // Kwang, Yin ou Voyageur
        {"rank", 1, 1, &Realm::rank},          // technique
        {"mutate", 1, 2, &Realm::mutate},      // technique, mutation ; sans mutation : la retire
        {"respec", 0, 0, &Realm::respec},
        {"rise", 0, 0, &Realm::rise},
        {"close", 0, 0, &Realm::close},
    };
    return table;
}

Reply Realm::request(Id id, const std::string& verb, const std::vector<std::string>& args) {
    auto found = heroes_.find(id);
    if (found == heroes_.end()) return no("Personnage absent");
    Hero& hero = found->second;
    hero.tokens = std::min(rules_.requests_burst, hero.tokens + (now() - hero.refilled) * rules_.requests_per_s);
    hero.refilled = now();
    if (hero.tokens < 1) return no("Trop de demandes");
    hero.tokens -= 1;
    if (int(args.size()) > rules_.args_max) return no("Demande mal formée");
    for (auto& a : args) if (int(a.size()) > rules_.arg_bytes_max) return no("Demande mal formée");
    for (auto& v : verbs()) {
        if (verb != v.name) continue;
        if (int(args.size()) < v.low || int(args.size()) > v.high) return no("Demande mal formée");
        Reply out = (this->*v.run)(hero, args);
        if (out.ok) pockets(hero);
        return out;
    }
    return no("Action inconnue");
}

// ---------------------------------------------------------------- mise en place

Realm::Realm(const Library& lib, uint32_t seed, Host host)
    : ledger(lib.items), library(lib), rules_(lib.rules), host_(std::move(host)), fight_(lib.reference, seed), rng_(seed ^ 0x5EED1E55u), loot_(lib.loot, rng_),
      dt_(1.0 / lib.reference.rules.tick_hz) {
    fight_.line_of_sight = [this](const Unit& from, const Unit& to) {
        const Body *a = body(id_of(from.uid)), *b = body(id_of(to.uid));
        if (!a || !b) return true;
        if (from.role == Role::Player) return level(a->at, b->at) && across(a->at, b->at);
        // Une créature retente sa technique à chaque pas : un refus vaut un court instant, sans relancer de rayon.
        auto known = masked_.find({from.uid, to.uid});
        if (known != masked_.end() && now() < known->second) return false;
        if (level(a->at, b->at) && across(a->at, b->at)) return true;
        masked_[{from.uid, to.uid}] = now() + kMasked;
        return false;
    };
    fight_.reaches = [this](double x, double y, const Unit& source, const Unit& target) {
        const Body* to = body(id_of(target.uid));
        if (!to) return true;
        // Un sol offensif ne fait rien aux siens, et Combat ignore alors la réponse : aucun rayon à lancer.
        if (!fight_.hurts(source, target) && !mends(source.uid, x, y)) return true;
        // Un cercle sous chaque joueur : dès qu'un cercle touche quelqu'un, les suivants ne changent rien pour lui.
        const Action& a = source.action;
        const bool each = a.ability && a.ability->shape == Shape::CircleEach && std::find(a.marks.begin(), a.marks.end(), std::make_pair(x, y)) != a.marks.end();
        if (each && struck_.source == source.uid && struck_.target == target.uid && struck_.t == now()) return true;
        const Spot from{x, y, height(x, y, source)};
        const bool hit = level(from, to->at) && across(from, to->at);
        if (each && hit) struck_ = {source.uid, target.uid, now()};
        return hit;
    };
}

bool Realm::mends(int uid, double x, double y) const {
    for (auto& z : fight_.zones) if (z.source == uid && z.x == x && z.y == y && z.effect.heal_pct != 0) return true;
    return false;
}

std::vector<Pool> Realm::pools() const {
    std::vector<Pool> out;
    for (auto& z : fight_.zones) {
        const Body* caster = body(id_of(z.source));
        auto known = grounds_.find({z.source, {z.x, z.y}});
        const double height = known != grounds_.end() ? known->second.z : caster ? caster->at.z : 0;
        out.push_back({caster ? caster->id : 0, {z.x, z.y, height}, z.effect.radius, z.until, z.follow, z.effect.heal_pct != 0, z.affinity});
    }
    return out;
}

bool Realm::level(const Spot& a, const Spot& b) const { return std::fabs(a.z - b.z) <= rules_.reach_height + .5 * flat(a, b); }

// Combat raisonne à plat. La hauteur d'un point visé ou d'un sol posé est retenue ici, au moment où il apparaît.
double Realm::height(double x, double y, const Unit& source) {
    const Body* caster = body(id_of(source.uid));
    if (caster && x == source.x && y == source.y) return caster->at.z;
    auto known = grounds_.find({source.uid, {x, y}});
    if (known != grounds_.end()) {
        known->second.seen = now();
        return known->second.z;
    }
    const Body* aimed = body(id_of(source.focus));
    const double z = aimed && flat(aimed->at, {x, y, 0}) < 1 ? aimed->at.z : caster ? caster->at.z : 0;
    mark(source.uid, x, y, z);
    return z;
}

bool Realm::add(const Fixture& f, std::string& error) {
    if (!library.valid(f, error)) return false;
    if (fixtures_.count(f.key)) { error = "Objet « " + f.key + " » : déjà posé"; return false; }
    fixtures_[f.key] = f;
    for (auto& s : f.steps) placed_.insert(s);
    return true;
}

void Realm::remove(const std::string& key) {
    if (!fixtures_.erase(key)) return;
    doors_.erase(key);
    for (auto& h : heroes_) if (h.second.with == key) close(h.second);
    placed_.clear();
    for (auto& f : fixtures_) placed_.insert(f.second.steps.begin(), f.second.steps.end());
}

bool Realm::add(const Camp& c, std::string& error) {
    if (!library.valid(c, error)) return false;
    for (auto& l : lairs_) if (l.camp.key == c.key) { error = "Camp « " + c.key + " » : déjà posé"; return false; }
    Lair lair;
    lair.camp = c;
    if (lair.camp.respawn <= 0) lair.camp.respawn = rules_.respawn;
    lair.dens.resize(size_t(c.count));
    lairs_.push_back(lair);
    return true;
}

bool Realm::settle(const std::string& id, std::string& error) {
    const Place* place = library.place(id);
    if (!place) { error = "Lieu inconnu : " + id; return false; }
    for (auto& f : place->fixtures) if (!add(f, error)) return false;
    for (auto& c : place->camps) if (!add(c, error)) return false;
    shrine = {place->x, place->y, place->z};
    return true;
}

Note& Realm::note(const char* kind, const Body& b) {
    notes.emplace_back();
    Note& n = notes.back();
    n.kind = kind;
    n.t = now();
    n.who = b.id;
    n.at = b.at;
    return n;
}

// ---------------------------------------------------------------- corps

Body& Realm::embody(Id id, Kin kin, Unit& unit, const Spot& at, bool driven) {
    Body& b = bodies_[id];
    b.id = id;
    b.uid = unit.uid;
    b.kin = kin;
    b.driven = unit.driven = driven;
    b.at = at;
    b.fx = unit.fx;
    b.fy = unit.fy;
    b.lunge = -1;
    if (ids_.size() <= size_t(unit.uid)) ids_.resize(size_t(unit.uid) + 1, 0);
    ids_[size_t(unit.uid)] = id;
    return b;
}

// La place reste réservée tant qu'un poison, un sol ou une invocation s'y réfère.
void Realm::retire(int uid) {
    if (uid) leaving_.push_back(uid);
}

// Combat retire les invocations avec leur maître, sans événement : leurs corps doivent partir aussi.
void Realm::dismiss(int uid) {
    std::vector<Id> echoes;
    for (auto& row : bodies_) {
        const Unit* u = fighter(row.second);
        if (uid && u && u->owner == uid) echoes.push_back(row.first);
    }
    for (Id echo : echoes) {
        drop(echo);
        beasts_.erase(echo);
    }
}

void Realm::drop(Id id) {
    auto it = bodies_.find(id);
    if (it == bodies_.end()) return;
    dismiss(it->second.uid);
    note("vanish", it->second);
    if (it->second.uid) {
        fight_.withdraw(it->second.uid);
        retire(it->second.uid);
    }
    bodies_.erase(it);
}

void Realm::push(Body& b) {
    Unit* u = fighter(b);
    if (!u || !b.driven) return;
    u->x = b.at.x;
    u->y = b.at.y;
    u->fx = b.fx;
    u->fy = b.fy;
    if (b.kin != Kin::Hero) return;  // wx et wy d'une créature sont la réponse de think(), pas une demande
    const double v = std::hypot(b.vx, b.vy);
    u->wx = v > .1 ? b.vx / v : 0;
    u->wy = v > .1 ? b.vy / v : 0;
}

void Realm::lunge(Body& b, const char* what) {
    const Unit* u = fighter(b);
    if (!u || !u->dashing || (u->dash_until == b.lunge && u->dash_x == b.lunge_x && u->dash_y == b.lunge_y)) return;
    b.lunge = u->dash_until;
    b.lunge_x = u->dash_x;  // une projection peut remplacer un élan et finir au même instant
    b.lunge_y = u->dash_y;
    Note& n = note("lunge", b);
    n.what = what;
    n.amount = u->dash_until - now();
    n.at = {u->dash_x, u->dash_y, 0};
}

void Realm::steer(Id id, const Spot& at, double fx, double fy, double vx, double vy) {
    auto it = bodies_.find(id);
    if (it == bodies_.end() || !it->second.driven || !sane(at) || !sane(fx) || !sane(fy) || !sane(vx) || !sane(vy)) return;
    Body& b = it->second;
    b.at = at;
    b.vx = vx;
    b.vy = vy;
    const double n = std::hypot(fx, fy);
    if (n > 1e-6) { b.fx = fx / n; b.fy = fy / n; }
}

void Realm::walk(Id id, double dx, double dy) {
    const Body* b = body(id);
    if (b && b->kin == Kin::Hero && !b->driven) fight_.move(b->uid, dx, dy);
}

// Même calcul que Combat::advance pour une unité que l'hôte déplace ; la course s'y ajoute hors incantation.
double Realm::pace(Id id, bool sprint) const {
    const Body* b = body(id);
    if (!b) return 0;
    auto beast = beasts_.find(id);
    const Unit* u = fighter(*b);
    if (!u) return beast != beasts_.end() && beast->second.life == Life::Returning ? beast->second.speed * rules_.return_mult : 0;
    if (!u->alive || u->has(St::Stun) || u->has(St::Root) || now() < u->staggered_until) return 0;
    double speed = u->stats.speed * (1 - std::min(library.reference.rules.cap_slow, u->value(St::Slow))) * (1 + u->value(St::Speed));
    if (u->acting) return speed * library.reference.rules.cast_move;
    auto hero = heroes_.find(id);
    if (sprint && hero != heroes_.end()) speed *= fighting(id) ? rules_.sprint_combat : rules_.sprint_of(hero->second.record->class_id);
    return speed;
}

// ---------------------------------------------------------------- personnages

Build Realm::build(const Record& r) const {
    Build b;
    b.class_id = r.class_id;
    auto voie = library.voies.find(r.story.voie);
    b.voie = voie == library.voies.end() ? "" : voie->second;
    b.level = r.level;
    for (auto& piece : ledger.content(r.worn())) b.gear[library.slots.at(piece.first)] = piece.first;
    auto ranks = r.ranks.find(r.class_id);
    if (ranks != r.ranks.end()) b.ranks = ranks->second;
    auto mutations = r.mutations.find(r.class_id);
    if (mutations != r.mutations.end()) b.mutations = mutations->second;
    return b;
}

void Realm::pockets(Hero& hero) {
    const Body* b = body(hero.id);
    if (Unit* u = b ? fight_.find(b->uid) : nullptr) u->potions = int(std::min<int64_t>(ledger.count(hero.record->bag(), library.potion), 9999));
}

Id Realm::join(const Sheet& s, const Spot& at, bool driven, std::string& error) {
    if (!sound_key(s.key)) { error = "Nom de personnage invalide"; return 0; }
    if (!sane(at)) { error = "Position invalide"; return 0; }
    auto known = records_.find(s.key);
    if (known != records_.end() && known->second.online) { error = "Personnage déjà en jeu"; return 0; }
    if (known == records_.end()) {
        auto kit = library.starters.find(s.class_id);
        if (kit == library.starters.end()) { error = "Classe inconnue"; return 0; }
        if (!library.voies.count(s.voie)) { error = "Voie inconnue"; return 0; }
        Record r;
        r.key = s.key;
        r.name = s.name.empty() ? s.key : s.name;
        r.class_id = s.class_id;
        r.level = r.story.level = s.level;
        r.story.voie = s.voie;
        Build first = build(r);
        Stats probe;
        if (!library.reference.character(first, probe, error)) return 0;
        // Un personnage ne reçoit sa bourse et son équipement de départ qu'une fois, même s'il part et revient.
        std::vector<Transfer> gifts = {{"", r.bag(), "", library.starting_gold, "start"}};
        for (auto& piece : kit->second) gifts.push_back({"", r.worn(), piece.second, 1, "start"});
        if (!ledger.apply(gifts, error)) return 0;
        known = records_.emplace(s.key, r).first;
    }
    Record& r = known->second;
    Stats stats;
    if (!library.reference.character(build(r), stats, error)) return 0;
    const Id id = ++last_;
    Unit& u = fight_.add_player(stats, at.x, at.y, 0);
    Body& b = embody(id, Kin::Hero, u, at, driven);
    b.shown = true;
    Hero h;
    h.id = id;
    h.record = &r;
    u.hp = std::max(1.0, u.hp_max * r.health);
    if (r.endurance >= 0) u.endurance = std::min(r.endurance, u.endurance);
    u.cooldowns = r.cooldowns;
    u.potion_ready = r.potion_ready;
    h.tokens = rules_.requests_burst;
    h.refilled = now();
    r.online = id;
    pockets(heroes_[id] = h);
    note("join", b).what = r.class_id;
    next_scan_ = 0;  // les camps voisins se réveillent dès ce pas
    return id;
}

void Realm::leave(Id id) {
    auto it = heroes_.find(id);
    if (it == heroes_.end()) return;
    Record& r = *it->second.record;
    r.online = 0;
    if (const Unit* u = unit(id)) {
        r.health = u->alive ? u->hp / u->hp_max : rules_.rise_ratio;
        r.endurance = u->endurance;
        r.cooldowns = u->cooldowns;
        r.potion_ready = u->potion_ready;
    }
    heroes_.erase(it);
    drop(id);
}

const Body* Realm::body(Id id) const { auto it = bodies_.find(id); return it == bodies_.end() ? nullptr : &it->second; }
const Hero* Realm::hero(Id id) const { auto it = heroes_.find(id); return it == heroes_.end() ? nullptr : &it->second; }
const Beast* Realm::beast(Id id) const { auto it = beasts_.find(id); return it == beasts_.end() ? nullptr : &it->second; }
const Record* Realm::record(const std::string& key) const { auto it = records_.find(key); return it == records_.end() ? nullptr : &it->second; }
const Unit* Realm::unit(Id id) const { const Body* b = body(id); return b ? fighter(*b) : nullptr; }
bool Realm::open(const std::string& door) const { auto it = doors_.find(door); return it != doors_.end() && it->second.open; }
bool Realm::fighting(Id id) const { const Hero* h = hero(id); return h && now() - h->fought < rules_.combat; }

// ---------------------------------------------------------------- combat

Reply Realm::cast(Id id, const std::string& ability, Id target, const Spot* point) {
    auto it = bodies_.find(id);
    if (it == bodies_.end() || !heroes_.count(id)) return no("Personnage absent");
    int uid = 0;
    if (target) {
        const Body* goal = body(target);
        if (!goal || !goal->uid) return no("cible invalide");
        uid = goal->uid;
    }
    push(it->second);
    if (point && !sane(*point)) return no("refusé");
    const Unit* u = fighter(it->second);
    const Ability* ab = u && u->alive ? u->stats.ability(ability) : nullptr;
    // Seul un cercle se pose quelque part ; pour les autres formes, le point ne donne qu'une direction.
    const bool placed = ab && (ab->shape == Shape::Circle || (ab->combo && ab->combo->shape == Shape::Circle));
    // Un rayon coûte cher : tout ce qui se refuse sans lui passe d'abord, et un personnage n'en obtient qu'un par pas.
    if (placed && !fight_.ready(*u, ability)) {
        if (point) {
            Hero& hero = heroes_.at(id);
            if (flat(it->second.at, *point) > std::max(ab->range, ab->combo ? ab->combo->range : 0) + 1) return no("hors de portée");
            if (hero.aimed == now()) return no("refusé");
            hero.aimed = now();
            if (!level(it->second.at, *point) || !across(it->second.at, *point)) return no("cible masquée");
            mark(it->second.uid, point->x, point->y, point->z);
        } else if (const Unit* goal = uid ? fight_.find(uid) : nullptr) {
            mark(it->second.uid, goal->x, goal->y, bodies_[target].at.z);
        }
    }
    std::pair<double, double> aim;
    if (point) aim = {point->x, point->y};
    Result r = fight_.cast(it->second.uid, ability, uid, point ? &aim : nullptr);
    if (r.ok && placed) {
        Note& n = note("aim", it->second);  // où tombera ce qui se pose, pour l'afficher dès l'incantation
        n.what = ability;
        if (point) n.at = *point;
        else if (target) n.at = bodies_[target].at;
    }
    lunge(it->second, "ability");
    return {r.ok, r.ok ? "" : r.why, ability};
}

Reply Realm::dodge(Id id, double dx, double dy) {
    auto it = bodies_.find(id);
    if (it == bodies_.end() || !heroes_.count(id)) return no("Personnage absent");
    push(it->second);
    Result r = fight_.dodge(it->second.uid, dx, dy);
    lunge(it->second, "dodge");
    return {r.ok, r.ok ? "" : r.why, "dodge"};
}

Reply Realm::potion(Id id) {
    auto it = heroes_.find(id);
    const Body* b = body(id);
    if (it == heroes_.end() || !b) return no("Personnage absent");
    pockets(it->second);
    Result r = fight_.potion(b->uid);
    if (!r.ok) return no(r.why);
    std::string error;
    ledger.apply({{it->second.record->bag(), "", library.potion, 1, "potion"}}, error);
    ++it->second.record->revision;
    pockets(it->second);
    return yes("potion");
}

// ---------------------------------------------------------------- créatures

bool Realm::enlist(Beast& beast, Body& b) {
    Stats stats;
    std::string error;
    const int level = beast.camp >= 0 ? lairs_[size_t(beast.camp)].camp.level : 0;
    if (!library.reference.creature(beast.creature, beast.variant, level, 1, 1, stats, error)) return false;
    Unit& u = fight_.add_creature(stats, beast.home.x, beast.home.y);
    const bool shown = b.shown;
    embody(beast.id, Kin::Beast, u, beast.home, host_.drives).shown = shown;
    beast.life = Life::Up;
    beast.speed = stats.speed;
    beast.helpers.clear();
    return true;
}

bool Realm::spawn(size_t at, Den& den) {
    const Camp& c = lairs_[at].camp;
    Beast beast;
    beast.id = ++last_;
    beast.camp = int(at);
    beast.creature = c.creature;
    beast.zone = c.zone;
    beast.variant = library.loot.pick_variant(rng_, c.creature);
    if (const Variant* v = library.loot.variant(c.creature, beast.variant)) beast.loot_mult = v->loot_mult;
    // Répartition régulière sur le disque : la racine évite l'amas au centre.
    const double angle = rng_.next() * 2 * kPi, reach = std::sqrt(rng_.next()) * c.radius;
    beast.home = {c.x + reach * std::cos(angle), c.y + reach * std::sin(angle), c.z};
    if (host_.ground) {
        Spot found = host_.ground(beast.home);
        if (sane(found)) beast.home = found;
    }
    beasts_[beast.id] = beast;
    if (!enlist(beasts_[beast.id], bodies_[beast.id])) {
        beasts_.erase(beast.id);
        bodies_.erase(beast.id);
        return false;
    }
    den.beast = beast.id;
    return true;
}

// Trop loin de son camp, une créature quitte le combat et rentre. Sans ce retrait elle resterait une cible offerte.
void Realm::go_home(Beast& beast, Body& b) {
    if (beast.life != Life::Up) return;
    dismiss(b.uid);
    fight_.withdraw(b.uid);
    retire(b.uid);
    b.uid = 0;
    b.vx = b.vy = 0;
    beast.life = Life::Returning;
    beast.until = now() + rules_.return_timeout;
    beast.helpers.clear();
    note("return", b).at = beast.home;
}

// Une unité que le Realm n'a pas créée : invocation d'un joueur ou renfort d'une créature.
void Realm::adopt(int uid) {
    Unit* u = fight_.find(uid);
    if (!u || !u->alive) return;
    const Body* near_one = body(id_of(u->owner));
    if (!near_one) {
        double best = kFar;
        for (auto& b : bodies_) {
            const double d = std::hypot(b.second.at.x - u->x, b.second.at.y - u->y);
            if (b.second.uid && d < best) { best = d; near_one = &b.second; }
        }
    }
    Spot at{u->x, u->y, near_one ? near_one->at.z : 0};
    if (host_.ground) {
        Spot found = host_.ground(at);
        if (sane(found)) at = found;
    }
    const Id id = ++last_;
    embody(id, u->owner ? Kin::Summon : Kin::Beast, *u, at, host_.drives);
    if (u->owner) return;
    Beast beast;
    beast.id = id;
    beast.creature = u->stats.key;
    beast.variant = u->stats.variant;
    auto species = library.creatures.find(beast.creature);
    if (species != library.creatures.end()) beast.zone = species->second.zone;
    beast.home = at;
    beast.until = now();
    beasts_[id] = beast;
}

void Realm::fallen(int uid) {
    const Id id = id_of(uid);
    auto found = bodies_.find(id);
    if (found == bodies_.end()) return;
    Body& b = found->second;
    auto h = heroes_.find(id);
    if (h != heroes_.end()) {
        h->second.fell = now();
        close(h->second);
        return;
    }
    retire(uid);
    b.uid = 0;
    b.vx = b.vy = 0;
    auto it = beasts_.find(id);
    if (it == beasts_.end()) {  // une invocation ne laisse rien
        note("vanish", b);
        bodies_.erase(found);
        return;
    }
    Beast& beast = it->second;
    beast.life = Life::Down;
    beast.until = now() + rules_.corpse;
    if (beast.camp < 0) return;
    Lair& lair = lairs_[size_t(beast.camp)];
    for (auto& den : lair.dens) if (den.beast == id) den = {0, now() + lair.camp.respawn};
    // Qui a soigné ceux qui se battaient a sa part : la menace de la créature s'en souvient.
    if (const Unit* u = fight_.find(uid)) for (auto& row : u->threat) {
        const Unit* source = fight_.find(row.first);
        const Hero* helper = source ? hero(id_of(source->owner ? source->owner : source->uid)) : nullptr;
        if (helper) beast.helpers.insert(helper->record->key);
    }
    Remains left;
    left.at = b.at;
    left.until = now() + rules_.remains_hold;
    for (auto& key : beast.helpers) {
        Record& record = records_[key];
        auto online = heroes_.find(record.online);
        const Body* who = body(record.online);
        if (online == heroes_.end() || !who || flat(who->at, b.at) > rules_.share) continue;
        Loot loot;
        std::string error;
        if (loot_.claim("w:" + std::to_string(id), record.bag(), beast.creature, record.class_id, beast.loot_mult, loot, error) && (loot.gold > 0 || !loot.items.empty())) {
            left.shares[key] = loot;
            ++record.revision;
            Note& n = note("loot", *who);
            n.by = id;
            n.what = "r:" + std::to_string(id);
        }
        // Un combat compte pour chaque quête qui l'attendait dans cette zone.
        std::vector<std::pair<std::string, std::string>> steps;
        for (auto& q : record.story.active) {
            const StoryStep* s = library.story.step(record.story, q.first);
            if (s && is_in(s->kind, {"fight", "defend"}) && s->zone == beast.zone && (s->foe.empty() || s->foe == beast.creature)) steps.emplace_back(q.first, s->id);
        }
        for (auto& s : steps) progress(record, s.first, s.second, "", error);
    }
    if (!left.shares.empty()) remains_[id] = left;
}

// ---------------------------------------------------------------- pas de temps

void Realm::translate() {
    std::vector<Event> events;
    events.swap(fight_.events);
    for (auto& e : events) {
        if (e.kind == "spawn" && !id_of(e.uid)) adopt(e.uid);
        const Id who = id_of(e.uid), by = id_of(e.by);
        auto found = bodies_.find(who);
        if (found == bodies_.end()) continue;
        Body& b = found->second;
        if (e.kind == "spawn") {
            if (b.shown) continue;
            b.shown = true;
        }
        Note& n = note(e.kind == "spawn" ? "appear" : e.kind.c_str(), b);
        n.t = e.t;
        n.by = by;
        n.what = e.id;
        n.amount = e.amount;
        n.absorbed = e.absorbed;
        n.flag = e.flag;
        if (e.kind == "damage") {
            const Unit* source = fight_.find(e.by);
            const Id root = source && source->owner ? id_of(source->owner) : by;
            auto striker = heroes_.find(root), struck = heroes_.find(who);
            if (striker != heroes_.end()) striker->second.fought = now();
            if (struck != heroes_.end()) struck->second.fought = now();
            auto beast = beasts_.find(who);
            if (beast != beasts_.end() && striker != heroes_.end()) beast->second.helpers.insert(striker->second.record->key);
        } else if (e.kind == "cast") {
            const Unit* u = fight_.find(e.uid);
            if (b.kin != Kin::Hero && u && u->acting) {  // un personnage a déjà donné sa visée dans cast()
                const Body* goal = body(id_of(u->action.target));
                if (goal && u->action.has_point) mark(e.uid, u->action.px, u->action.py, goal->at.z);
                for (auto& m : u->action.marks) {
                    const Body* under = nullptr;
                    for (auto& o : bodies_) if (o.second.uid && (!under || flat(o.second.at, {m.first, m.second, 0}) < flat(under->at, {m.first, m.second, 0}))) under = &o.second;
                    if (under) mark(e.uid, m.first, m.second, under->at.z);
                }
            }
        } else if (e.kind == "ability") {
            // Un sol laissé derrière soi reste à la hauteur où il est né.
            const Unit* u = fight_.find(e.uid);
            const Ability* ab = u ? u->stats.ability(e.id) : nullptr;
            if (ab) for (auto& fx : ab->effects) if (fx.type == Fx::Zone && fx.on != On::Target && fx.on != On::Follow) mark(e.uid, u->x, u->y, b.at.z);
        } else if (e.kind == "death") {
            fallen(e.uid);
        } else if (e.kind == "revive") {
            auto h = heroes_.find(who);
            if (h != heroes_.end()) h->second.fell = -1;
        } else if (e.kind == "reset") {
            auto beast = beasts_.find(who);
            if (beast != beasts_.end()) go_home(beast->second, b);
        }
    }
}

// Une fois par seconde : sommeil des camps, lieux traversés, conversations quittées.
void Realm::scan() {
    for (size_t i = 0; i < lairs_.size(); ++i) {
        Lair& lair = lairs_[i];
        const Spot center{lair.camp.x, lair.camp.y, lair.camp.z};
        const double range = (lair.awake ? rules_.sleep : rules_.wake) + lair.camp.radius;
        bool close_by = false;
        for (auto& h : heroes_) {
            const Body* b = body(h.first);
            if (b && flat(b->at, center) <= range) { close_by = true; break; }
        }
        if (close_by) {
            lair.awake = true;
            for (auto& den : lair.dens) if (!den.beast && now() >= den.ready) spawn(i, den);
            continue;
        }
        if (!lair.awake) continue;
        bool busy = false;
        for (auto& den : lair.dens) {
            auto beast = beasts_.find(den.beast);
            const Unit* u = unit(den.beast);
            busy |= beast != beasts_.end() && u && !u->threat.empty();
        }
        if (busy) continue;
        // Personne à portée : le camp ne coûte plus rien jusqu'au prochain passage.
        for (auto& den : lair.dens) {
            if (!den.beast) continue;
            drop(den.beast);
            beasts_.erase(den.beast);
            den.beast = 0;
        }
        lair.awake = false;
    }
    // Un renfort dont tous les adversaires sont partis ou tombés s'en va.
    std::vector<Id> idle_ones;
    for (auto& row : beasts_) {
        const Unit* u = unit(row.first);
        if (row.second.camp < 0 && row.second.life == Life::Up && u && u->threat.empty() && now() - row.second.until > rules_.combat) idle_ones.push_back(row.first);
        else if (u && !u->threat.empty()) row.second.until = now();
    }
    for (Id id : idle_ones) {
        drop(id);
        beasts_.erase(id);
    }
    for (auto& f : fixtures_) {
        if (f.second.kind != "area") continue;
        const Spot at{f.second.x, f.second.y, f.second.z};
        for (auto& h : heroes_) {
            const Body* b = body(h.first);
            const Unit* u = b ? fighter(*b) : nullptr;
            if (u && u->alive && within(*b, at, library.radius(f.second))) advance(h.second, f.second);
        }
    }
    for (auto& h : heroes_) if (!h.second.with.empty() && !reachable(h.first, h.second.with)) close(h.second);
    for (auto it = grounds_.begin(); it != grounds_.end();) it = now() - it->second.seen > 5 ? grounds_.erase(it) : std::next(it);
    for (auto it = masked_.begin(); it != masked_.end();) it = now() >= it->second ? masked_.erase(it) : std::next(it);
}

void Realm::lives() {
    // Créatures qui rentrent, corps qui s'effacent.
    std::vector<Id> gone;
    for (auto& row : beasts_) {
        Beast& beast = row.second;
        if (beast.life == Life::Up) continue;
        Body& b = bodies_[row.first];
        if (beast.life == Life::Down) {
            auto left = remains_.find(row.first);
            const bool held = left != remains_.end();
            if (now() < (held ? left->second.until : beast.until)) continue;
            if (held) {
                // Rien ne se perd : ce que personne n'a ramassé rejoint le sac de son propriétaire, même absent.
                auto& shares = left->second.shares;
                for (auto share = shares.begin(); share != shares.end();) {
                    Record& record = records_[share->first];
                    std::string error;
                    if (!deliver(record, share->second, "wild", error)) { ++share; continue; }
                    if (const Body* owner = body(record.online)) note("taken", *owner).what = "r:" + std::to_string(row.first);
                    share = shares.erase(share);
                }
                if (!shares.empty()) { left->second.until = now() + rules_.remains_hold; continue; }
                remains_.erase(left);
            }
            gone.push_back(row.first);
            continue;
        }
        if (!b.driven) {
            const double dx = beast.home.x - b.at.x, dy = beast.home.y - b.at.y, left = std::hypot(dx, dy), stride = std::min(left, pace(row.first) * dt_);
            b.vx = b.vy = 0;
            if (left > 1e-9) {
                b.fx = dx / left;
                b.fy = dy / left;
                b.at.x += b.fx * stride;
                b.at.y += b.fy * stride;
                b.vx = b.fx * stride / dt_;
                b.vy = b.fy * stride / dt_;
            }
        }
        const bool late = now() >= beast.until;
        if (!late && flat(b.at, beast.home) > .8) continue;
        if (beast.camp < 0) { gone.push_back(row.first); continue; }  // un renfort s'en va avec son combat
        if (!enlist(beast, b)) { gone.push_back(row.first); continue; }
        Note& n = note("home", bodies_[row.first]);
        n.flag = late;  // l'hôte n'a pas su la ramener : la poser chez elle
    }
    for (Id id : gone) {
        const int camp = beasts_[id].camp;
        if (camp >= 0) for (auto& den : lairs_[size_t(camp)].dens) if (den.beast == id) den.beast = 0;
        drop(id);
        beasts_.erase(id);
        loot_.forget("w:" + std::to_string(id));
    }
    // Une créature qui poursuit quelqu'un le garde en combat, même sans le toucher.
    for (auto& row : beasts_) {
        const Unit* u = unit(row.first);
        if (u) for (auto& t : u->threat) {
            auto h = heroes_.find(id_of(t.first));
            if (h != heroes_.end()) h->second.fought = now();
        }
    }
    for (auto& row : heroes_) {
        Unit* u = fight_.find(bodies_[row.first].uid);
        if (!u) continue;
        if (!u->alive) {
            if (row.second.fell >= 0 && now() - row.second.fell >= rules_.rise_auto) rise(row.second);
        } else if (now() - row.second.fought >= rules_.rest_after && u->hp < u->hp_max) {
            u->hp = std::min(u->hp_max, u->hp + u->hp_max * rules_.rest_ratio * dt_);
        }
    }
    leaving_.erase(std::remove_if(leaving_.begin(), leaving_.end(), [&](int uid) {
        const Unit* u = fight_.find(uid);
        if (u && !u->alive && !fight_.release(uid)) return false;
        if (size_t(uid) < ids_.size()) ids_[size_t(uid)] = 0;
        return true;
    }), leaving_.end());
}

void Realm::step() {
    for (auto& row : bodies_) push(row.second);
    if (now() >= next_scan_) {
        scan();
        next_scan_ = now() + rules_.scan;
    }
    fight_.step();
    translate();
    for (auto& row : bodies_) {
        Body& b = row.second;
        const Unit* u = fighter(b);
        if (!u) continue;
        lunge(b, "ability");
        if (b.driven) continue;
        b.vx = (u->x - b.at.x) / dt_;
        b.vy = (u->y - b.at.y) / dt_;
        b.at.x = u->x;
        b.at.y = u->y;
        b.fx = u->fx;
        b.fy = u->fy;
    }
    lives();
}

void Realm::rise(Hero& hero) {
    Body& b = bodies_[hero.id];
    Unit* u = fighter(b);
    if (!u) return;
    u->alive = true;
    u->hp = u->hp_max * rules_.rise_ratio;
    u->endurance = library.reference.rules.endurance_max;
    u->statuses.clear();
    u->acting = u->dashing = false;
    u->busy_until = u->staggered_until = now();
    u->poise = u->shield = 0;
    u->gauge = 0;
    b.at = shrine;
    b.vx = b.vy = 0;
    u->x = b.at.x;
    u->y = b.at.y;
    hero.fell = -1;
    hero.fought = -99;
    note("rise", b);
}

// ---------------------------------------------------------------- objets, personnes et quêtes

bool Realm::within(const Body& b, const Spot& at, double radius) const {
    return flat(b.at, at) <= radius && std::fabs(b.at.z - at.z) <= rules_.height;
}

bool Realm::reachable(Id id, const std::string& target, std::string* why) const {
    auto fail = [&](const char* text) { if (why) *why = text; return false; };
    const Body* b = body(id);
    const Unit* u = b ? fighter(*b) : nullptr;
    if (!u || !heroes_.count(id)) return fail("Personnage absent");
    if (!u->alive) return fail("Tu es à terre");
    Spot at;
    double radius = 0;
    const Fixture* thing = nullptr;
    if (Id corpse = remains_id(target)) {
        auto it = remains_.find(corpse);
        if (it == remains_.end()) return fail("Il n’y a plus rien ici");
        at = it->second.at;
        radius = rules_.kinds.at("remains").radius;
    } else {
        auto it = fixtures_.find(target);
        if (it == fixtures_.end() || it->second.kind == "area") return fail("Cible inconnue");
        at = {it->second.x, it->second.y, it->second.z};
        radius = library.radius(it->second);
        thing = &it->second;
    }
    if (!within(*b, at, radius + rules_.slack)) return fail("Trop loin");
    return (thing && host_.sees ? host_.sees(b->at, *thing) : across(b->at, at)) || fail("Quelque chose bloque le passage");
}

void Realm::close(Hero& hero) {
    if (hero.with.empty()) return;
    note("close", bodies_[hero.id]).what = hero.with;
    hero.with.clear();
}

bool Realm::deliver(Record& record, const Loot& loot, const char* why, std::string& error) {
    std::vector<Transfer> moves = {{"", record.bag(), "", loot.gold, why}};
    for (auto& i : loot.items) moves.push_back({"", record.bag(), i.first, i.second, why});
    if (!ledger.apply(moves, error)) return false;
    ++record.revision;
    auto h = heroes_.find(record.online);
    if (h != heroes_.end()) pockets(h->second);
    return true;
}

// L'étape et sa récompense passent ensemble ou pas du tout.
bool Realm::progress(Record& record, const std::string& quest, const std::string& step, const std::string& option, std::string& error) {
    StoryState next = record.story;
    if (!library.story.report(next, quest, step, option, world, error)) return false;
    Loot gain;
    gain.gold = next.gold - record.story.gold;
    for (size_t i = record.story.items.size(); i < next.items.size(); ++i) gain.items.emplace_back(next.items[i], 1);
    if (!deliver(record, gain, "quest", error)) return false;
    const bool moved = !next.active.count(quest) || next.active[quest].step != step;
    record.story = next;
    if (moved) record.touched.erase(quest + "." + step);
    if (const Body* b = body(record.online)) {
        Note& n = note(next.done.count(quest) ? "quest_done" : "quest_step", *b);
        n.what = quest;
        n.flag = moved;
    }
    return true;
}

// Fait avancer les étapes attachées à un lieu. Un même lieu ne compte qu'une fois par étape.
bool Realm::advance(Hero& hero, const Fixture& f) {
    bool any = false;
    Record& r = *hero.record;
    for (auto& tag : f.steps) {
        const size_t dot = tag.find('.');
        const std::string quest = tag.substr(0, dot), id = tag.substr(dot + 1);
        const StoryStep* s = library.story.step(r.story, quest);
        if (!s || s->id != id || !s->options.empty() || r.touched[tag].count(f.key)) continue;
        std::string error;
        r.touched[tag].insert(f.key);
        if (progress(r, quest, id, "", error)) any = true;
        else r.touched[tag].erase(f.key);
    }
    return any;
}

// Une étape se règle en parlant, sauf si la carte lui a donné un lieu, ou si elle demande une vraie action.
bool Realm::at_person(const std::string& quest, const StoryStep& s) const {
    if (is_in(s.kind, {"talk", "listen", "return", "choice"})) return true;
    return s.count == 1 && is_in(s.kind, {"interact", "observe", "decipher", "search", "collect"}) && !placed_.count(quest + "." + s.id);
}

std::vector<Subject> Realm::subjects(Id id, const std::string& key) const {
    std::vector<Subject> out;
    const Hero* h = hero(id);
    auto f = fixtures_.find(key);
    if (!h || f == fixtures_.end() || f->second.kind != "npc") return out;
    const StoryState& state = h->record->story;
    for (auto& q : library.story.quests()) {
        const StoryStep* s = library.story.step(state, q.id);
        if (s && s->npc == f->second.npc && s->zone == f->second.zone) out.push_back({q.id, s->id, at_person(q.id, *s)});
    }
    std::stable_sort(out.begin(), out.end(), [](const Subject& a, const Subject& b) { return a.completes > b.completes; });
    for (auto& q : library.story.quests())
        if (q.npc == f->second.npc && q.zone == f->second.zone && !state.active.count(q.id) && !library.story.refusal(state, q.id, world)) out.push_back({q.id, "", false});
    return out;
}

Reply Realm::use(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    if (!reachable(hero.id, args[0], &why)) return no(why);
    Record& r = *hero.record;
    if (Id corpse = remains_id(args[0])) {
        auto it = remains_.find(corpse);
        auto share = it->second.shares.find(r.key);
        if (share == it->second.shares.end()) return no("Rien pour toi ici");
        if (!deliver(r, share->second, "wild", why)) return no(why);
        it->second.shares.erase(share);
        if (it->second.shares.empty()) remains_.erase(it);
        return yes("remains");
    }
    const Fixture& f = fixtures_.at(args[0]);
    const Body& b = bodies_[hero.id];
    if (f.kind == "npc" || f.kind == "chest") {
        if (hero.with != f.key) {
            close(hero);
            hero.with = f.key;
            note("open", b).what = f.key;
        }
        if (f.kind == "chest") advance(hero, f);
        return yes(f.kind);
    }
    if (f.kind == "door") {
        Door& d = doors_[f.key];
        if (now() < d.until) return no("La porte bouge encore");
        d.open = !d.open;
        d.until = now() + rules_.door_swing;
        Note& n = note("door", b);
        n.what = f.key;
        n.flag = d.open;
        advance(hero, f);
        return yes("door");
    }
    if (f.kind == "loot") {
        if (r.taken.count(f.key)) return no("Butin déjà ramassé");
        if (!deliver(r, {f.gold, f.items}, "found", why)) return no(why);
        r.taken.insert(f.key);
        advance(hero, f);
        note("taken", b).what = f.key;
        return yes("loot");
    }
    return advance(hero, f) ? yes("clue") : no("Rien de plus à voir ici");
}

Reply Realm::accept(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    if (hero.with.empty() || !reachable(hero.id, hero.with, &why)) return no(why.empty() ? "Parle d’abord à quelqu’un" : why);
    for (auto& s : subjects(hero.id, hero.with)) {
        if (s.quest != args[0] || !s.step.empty()) continue;
        if (!library.story.start(hero.record->story, s.quest, world, why)) return no(why);
        ++hero.record->revision;
        note("quest_step", bodies_[hero.id]).what = s.quest;
        return yes(s.quest);
    }
    const char* refusal = library.story.refusal(hero.record->story, args[0], world);
    return no(refusal ? refusal : "Cette personne n’a pas cette quête");
}

Reply Realm::answer(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    if (hero.with.empty() || !reachable(hero.id, hero.with, &why)) return no(why.empty() ? "Parle d’abord à quelqu’un" : why);
    const std::string tag = args[0] + "." + args[1];
    for (auto& s : subjects(hero.id, hero.with)) {
        if (s.quest != args[0] || s.step != args[1]) continue;
        if (!s.completes) return no("Cette étape ne se règle pas en parlant");
        Record& r = *hero.record;
        if (r.touched[tag].count(hero.with)) return no("Cette personne t’a déjà tout dit");
        r.touched[tag].insert(hero.with);
        if (progress(r, args[0], args[1], args.size() > 2 ? args[2] : "", why)) return yes(tag);
        r.touched[tag].erase(hero.with);
        return no(why);
    }
    return no("Étape déjà franchie ou pas encore atteinte");
}

Reply Realm::witness(Id id, const std::string& quest, const std::string& step) {
    auto it = heroes_.find(id);
    if (it == heroes_.end()) return no("Personnage absent");
    std::string why;
    return progress(*it->second.record, quest, step, "", why) ? yes(quest) : no(why);
}

// ---------------------------------------------------------------- coffre

Reply Realm::deposit(Hero& hero, const std::vector<std::string>& args) { return transfer(hero, args, true); }
Reply Realm::withdraw(Hero& hero, const std::vector<std::string>& args) { return transfer(hero, args, false); }

Reply Realm::transfer(Hero& hero, const std::vector<std::string>& args, bool in) {
    std::string why;
    auto f = fixtures_.find(hero.with);
    if (f == fixtures_.end() || f->second.kind != "chest") return no("Ouvre d’abord ton coffre");
    if (!reachable(hero.id, hero.with, &why)) return no(why);
    Record& r = *hero.record;
    int64_t qty = 0;
    if (args.size() > 1 && !number(args[1], qty)) return no("Quantité invalide");
    const std::string& what = args[0];
    const bool all = what == "tout" || what == "objets";
    if (all && qty) return no("Demande mal formée");
    std::vector<Transfer> moves;
    const char* reason = in ? "chest_put" : "chest_take";
    const std::string from = in ? r.bag() : r.vault(), to = in ? r.vault() : r.bag();
    if (what == "tout" || what == "or") {
        const std::string purse = in ? r.bag() : r.account(), other = in ? r.account() : r.bag();
        const int64_t gold = qty ? qty : ledger.gold(purse);
        if (gold > 0) moves.push_back({purse, other, "", gold, reason});
    }
    if (all) {
        for (auto& i : ledger.content(from)) moves.push_back({from, to, i.first, i.second, reason});
    } else if (what != "or") {
        const int64_t held = ledger.count(from, what);
        if (!library.items.count(what)) return no("Objet inconnu");
        if (qty || held) moves.push_back({from, to, what, qty ? qty : held, reason});
    }
    if (moves.empty()) return no("Rien à transférer");
    if (in) {
        auto after = ledger.content(r.vault());
        for (auto& m : moves) if (!m.item.empty()) after[m.item] += m.amount;
        int64_t piles = 0;
        for (auto& i : after) piles += (i.second + library.items.at(i.first).stack - 1) / library.items.at(i.first).stack;
        if (piles > rules_.chest_stacks) return no("Ce coffre est plein");
    }
    if (!ledger.apply(moves, why)) return no(why);
    ++r.revision;
    return yes(what);
}

// ---------------------------------------------------------------- équipement, voie et techniques

Reply Realm::idle(Hero& hero) const {
    const Unit* u = unit(hero.id);
    if (!u || !u->alive) return no("Tu es à terre");
    if (fighting(hero.id) || u->acting || u->dashing) return no("Impossible en combat");
    return yes();
}

// Vérifie la construction, paie, puis change les valeurs du combattant. Rien ne bouge si une règle refuse.
Reply Realm::refit(Hero& hero, const Build& next, const std::vector<Transfer>& moves, const char* what) {
    if (Reply r = idle(hero); !r.ok) return r;
    Stats stats;
    std::string error;
    if (!library.reference.character(next, stats, error)) return no(error);
    if (!ledger.apply(moves, error)) return no(error);
    Unit* u = fight_.find(bodies_[hero.id].uid);
    const double ratio = u->hp / u->hp_max;
    if (next.class_id != u->stats.key) u->gauge = 0;
    u->stats = stats;
    u->hp_max = stats.hp;
    u->hp = std::max(1.0, stats.hp * ratio);
    u->power = stats.power;
    u->gauge = std::min(u->gauge, stats.gauge_max);
    Record& r = *hero.record;
    r.class_id = next.class_id;
    r.ranks[r.class_id] = next.ranks;
    r.mutations[r.class_id] = next.mutations;
    ++r.revision;
    note("refit", bodies_[hero.id]).what = r.class_id;
    return yes(what);
}

Reply Realm::equip(Hero& hero, const std::vector<std::string>& args) {
    Record& r = *hero.record;
    auto slot = library.slots.find(args[0]);
    if (slot == library.slots.end()) return no("Cet objet ne se porte pas");
    if (!ledger.count(r.bag(), args[0])) return no("Cet objet n’est pas dans ton sac");
    Build next = build(r);
    std::vector<Transfer> moves = {{r.bag(), r.worn(), args[0], 1, "equip"}};
    auto shed = [&](const std::string& at) {
        moves.push_back({r.worn(), r.bag(), next.gear[at], 1, "equip"});
        next.gear.erase(at);
    };
    if (next.gear.count(slot->second)) {
        if (next.gear[slot->second] == args[0]) return no("Arme déjà équipée");
        shed(slot->second);
    }
    const std::string& owner = library.wearer.at(args[0]);
    if (slot->second == "weapon" && owner != r.class_id) {
        // L'arme fait la classe : les pièces de l'ancienne école retournent au sac.
        next.class_id = owner;
        auto ranks = r.ranks.find(owner);
        auto mutations = r.mutations.find(owner);
        next.ranks = ranks == r.ranks.end() ? std::map<std::string, int>() : ranks->second;
        next.mutations = mutations == r.mutations.end() ? std::map<std::string, std::string>() : mutations->second;
        std::vector<std::string> foreign;
        for (auto& piece : next.gear) {
            const std::string& cls = library.wearer.at(piece.second);
            if (!cls.empty() && cls != owner) foreign.push_back(piece.first);
        }
        for (auto& at : foreign) shed(at);
    }
    next.gear[slot->second] = args[0];
    return refit(hero, next, moves, "equip");
}

Reply Realm::unequip(Hero& hero, const std::vector<std::string>& args) {
    Record& r = *hero.record;
    if (args[0] == "weapon") return no("Il faut garder une arme en main");
    Build next = build(r);
    auto piece = next.gear.find(args[0]);
    if (piece == next.gear.end()) return no("Cet emplacement est vide");
    const std::string item = piece->second;
    next.gear.erase(piece);
    return refit(hero, next, {{r.worn(), r.bag(), item, 1, "equip"}}, "unequip");
}

Reply Realm::voie(Hero& hero, const std::vector<std::string>& args) {
    Record& r = *hero.record;
    if (!library.voies.count(args[0])) return no("Voie inconnue");
    if (r.story.voie == args[0]) return no("C’est déjà ta voie");
    StoryState story = r.story;
    std::string error;
    if (!library.story.change_voie(story, args[0], world, error)) return no(error);
    Build next = build(r);
    next.voie = library.voies.at(args[0]);
    Reply out = refit(hero, next, {}, "voie");
    // Les recharges restent dans Combat : changer de voie ne les remet pas à zéro.
    if (out.ok) r.story = story;
    return out;
}

Reply Realm::rank(Hero& hero, const std::vector<std::string>& args) {
    Record& r = *hero.record;
    Build next = build(r);
    auto it = next.ranks.find(args[0]);
    const int rank = (it == next.ranks.end() ? 1 : it->second) + 1;
    if (rank > library.reference.rules.rank_max) return no("Rang maximal atteint");
    next.ranks[args[0]] = rank;
    return refit(hero, next, {{r.bag(), "", "", library.rank_gold[size_t(rank - 1)], "rank"}}, "rank");
}

Reply Realm::mutate(Hero& hero, const std::vector<std::string>& args) {
    Build next = build(*hero.record);
    if (args.size() > 1) next.mutations[args[0]] = args[1];
    else if (!next.mutations.erase(args[0])) return no("Aucune mutation à retirer");
    return refit(hero, next, {}, "mutate");
}

Reply Realm::respec(Hero& hero, const std::vector<std::string>&) {
    Record& r = *hero.record;
    Build next = build(r);
    if (next.ranks.empty() && next.mutations.empty()) return no("Rien à reprendre");
    next.ranks.clear();
    next.mutations.clear();
    return refit(hero, next, {{r.bag(), "", "", library.respec_gold * r.level, "respec"}}, "respec");
}

Reply Realm::rise(Hero& hero, const std::vector<std::string>&) {
    const Unit* u = unit(hero.id);
    if (!u || u->alive) return no("Tu es déjà debout");
    if (now() - hero.fell < rules_.rise_wait) return no("Encore un instant");
    rise(hero);
    return yes("rise");
}

Reply Realm::close(Hero& hero, const std::vector<std::string>&) {
    close(hero);
    return yes("close");
}

}  // namespace aelyra
