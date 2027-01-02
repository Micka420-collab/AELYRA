#include "zone/realm.h"

#include <algorithm>
#include <cmath>

// En calcul rapide, le compilateur suppose qu'une valeur n'est jamais NaN et retire les contrôles qui la cherchent.
#if defined(__FAST_MATH__) || defined(_M_FP_FAST)
#error "La zone se compile en calcul flottant précis : pas de -ffast-math ni de /fp:fast"
#endif

namespace aelyra {
namespace {

constexpr double kFar = 1e6;
constexpr double kPi = 3.14159265358979323846;
constexpr double kMasked = .25;  // une créature dont la cible se cache revérifie quatre fois par seconde
constexpr int kLooks = 4;       // coups jugés vains ou non, par personnage et par pas
constexpr double kNever = 1e18;  // une bête de meute vaincue ne revient pas de la nuit

bool sane(double v) { return std::isfinite(v) && std::fabs(v) < kFar; }
bool sane(const Spot& s) { return sane(s.x) && sane(s.y) && sane(s.z); }
double flat(const Spot& a, const Spot& b) { return std::hypot(a.x - b.x, a.y - b.y); }
Spot spot(const night::Point& p) { return {p.x, p.y, p.z}; }

// Seul un cercle se pose quelque part ; pour les autres formes, un point visé ne donne qu'une direction.
bool falls(const Ability& ab) { return ab.shape == Shape::Circle || (ab.combo && ab.combo->shape == Shape::Circle); }

// Les zones n'apprennent pas toutes au même instant qu'un vote est clos. La semaine, elle, ne referme aucune étape.
bool unaware(const StoryWorld& here, const StoryWorld& there) {
    return std::any_of(there.outcomes.begin(), there.outcomes.end(), [&](auto& choice) { return !here.outcomes.count(choice.first); });
}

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
        {"belt", 1, 2, &Realm::belt},          // flask ou remedy, objet ; sans objet : l'ordinaire, ou rien
        {"drink", 1, 1, &Realm::drink},        // une garde, hors combat
        {"close", 0, 0, &Realm::close},
        // L'atelier : les mêmes noms qu'au serveur de référence, pour qu'un seul écran parle aux deux.
        {"craft.make", 2, 2, &Realm::make},    // à l'établi : recette, fournées
        {"forge.undo", 2, 2, &Realm::undo},    // pièce du sac, combien
        {"forge.temper", 2, 3, &Realm::temper},  // devant qui trempe : pièce, prix annoncé, « worn » si on la porte
        {"work.start", 2, 2, &Realm::begin},   // ouvrage soigné : recette, fournées
        {"work.play", 1, 1, &Realm::gesture},  // shape, polish, rest ou sign
        {"work.finish", 0, 0, &Realm::finish},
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
    : world_seed(lib.nights.seed), ledger(lib.items), library(lib), rules_(lib.rules), host_(std::move(host)), fight_(lib.reference, seed), rng_(seed ^ 0x5EED1E55u), loot_(lib.loot, rng_),
      dt_(1.0 / lib.reference.rules.tick_hz) {
    fight_.line_of_sight = [this](const Unit& from, const Unit& to) {
        const Body *a = body(id_of(from.uid)), *b = body(id_of(to.uid));
        if (!a || !b) return true;
        // La règle de dénivelé arrête les coups de zone. Un tir ou un soin à portée monte sur un rempart : seul un obstacle l'arrête.
        if (from.role == Role::Player) {
            const bool near = shot_ > 0 && std::hypot(flat(a->at, b->at), a->at.z - b->at.z) - to.stats.radius <= shot_;
            return (near || level(a->at, b->at)) && across(a->at, b->at);
        }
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

std::vector<Spot> Realm::marks(Id id) const {
    const Unit* u = unit(id);
    std::vector<Spot> out;
    if (!u || !u->acting || !u->action.ability) return out;
    std::vector<std::pair<double, double>> aims = u->action.marks;
    if (u->action.ability->shape == Shape::Circle && u->action.has_point) aims.emplace_back(u->action.px, u->action.py);
    for (auto& a : aims) {
        auto known = grounds_.find({u->uid, a});
        out.push_back({a.first, a.second, known != grounds_.end() ? known->second.z : guess(a.first, a.second, *u)});
    }
    return out;
}

bool Realm::level(const Spot& a, const Spot& b) const { return rules_.level(a.z - b.z, flat(a, b)); }

// Combat raisonne à plat. La hauteur d'un point visé ou d'un sol posé est retenue ici, au moment où il apparaît.
double Realm::height(double x, double y, const Unit& source) {
    const Body* caster = body(id_of(source.uid));
    if (caster && x == source.x && y == source.y) return caster->at.z;
    auto known = grounds_.find({source.uid, {x, y}});
    if (known == grounds_.end()) {
        const double z = guess(x, y, source);
        mark(source.uid, x, y, z);
        return z;
    }
    known->second.seen = now();
    return known->second.z;
}

double Realm::guess(double x, double y, const Unit& source) const {
    const Body *caster = body(id_of(source.uid)), *aimed = body(id_of(source.focus));
    if (caster && flat(caster->at, {x, y, 0}) < .01) return caster->at.z;
    return aimed && flat(aimed->at, {x, y, 0}) < 1 ? aimed->at.z : caster ? caster->at.z : 0;
}

// Un point visé là où un sol agit déjà, mais à un autre étage, se décale d'un rien : le sol en place garde sa hauteur.
double Realm::claim(int uid, double x, double y, double z) {
    for (int tries = 0; tries < 64; ++tries, x += 1e-6) {
        auto known = grounds_.find({uid, {x, y}});
        if (known == grounds_.end() || std::fabs(known->second.z - z) < .01) break;
    }
    mark(uid, x, y, z);
    return x;
}

// Un sol qui vient de naître garde la hauteur où il est né, même si son auteur s'en va dans le même pas.
void Realm::plant(int uid) {
    const Unit* u = fight_.find(uid);
    if (u) for (auto& z : fight_.zones) if (z.source == uid && !z.follow && !grounds_.count({uid, {z.x, z.y}})) mark(uid, z.x, z.y, under({z.x, z.y, guess(z.x, z.y, *u)}));
}

// Un sol lancé en plein saut se pose par terre, pas à la hauteur des pieds.
double Realm::under(const Spot& at) const {
    const double z = host_.floor ? host_.floor(at) : at.z;
    return sane(z) ? z : at.z;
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
    lair.camp = library.whole(c);
    lair.loop = night::Loop(c.loop);
    lair.way = night::Night::way(world_seed, night_, c.key, lair.loop.length());
    lair.dens.resize(size_t(lair.camp.count));
    lairs_.push_back(lair);
    ranked_ = false;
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

Note& Realm::note(const char* kind, const Spot& at) {
    notes.emplace_back();
    Note& n = notes.back();
    n.kind = kind;
    n.t = now();
    n.at = at;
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
    if (uid && std::find(leaving_.begin(), leaving_.end(), uid) == leaving_.end()) leaving_.push_back(uid);
}

// Un maître qui part emmène ses invocations, un chef qui renonce ses renforts : leurs corps doivent partir aussi.
void Realm::dismiss(int uid) {
    std::vector<Id> echoes;
    for (auto& row : bodies_) {
        const Unit* u = fighter(row.second);
        if (uid && u && (u->owner == uid || u->caller == uid)) echoes.push_back(row.first);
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
        const int uid = it->second.uid;
        fight_.withdraw(uid);
        // Ses sols partent avec lui : sans corps pour les porter, ils blesseraient sans que personne ne les voie.
        fight_.zones.erase(std::remove_if(fight_.zones.begin(), fight_.zones.end(), [uid](const Zone& z) { return z.source == uid; }), fight_.zones.end());
        retire(uid);
    }
    bodies_.erase(it);
}

void Realm::push(Body& b) {
    Unit* u = fighter(b);
    if (!u || !b.driven) return;
    u->x = b.at.x;
    u->y = b.at.y;
    // Le coup, lui, a déjà sa direction : le corps met un instant à se tourner, et ne se retourne pas pendant qu'il prépare.
    const Gesture& g = b.gesture;
    if (g.beat == Beat::None || now() - g.strike >= rules_.turn) {
        u->fx = b.fx;
        u->fy = b.fy;
    }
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
    if (!b || b->kin != Kin::Hero || b->driven || !sane(dx) || !sane(dy)) return;
    fight_.move(b->uid, dx, dy);  // Combat ramène toute direction à un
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
    // Une meute va au pas ; qui s'est laissé distancer presse l'allure, sans dépasser la sienne.
    if (beast != beasts_.end() && beast->second.camp >= 0 && u->threat.empty() && lairs_[size_t(beast->second.camp)].camp.prowls()) return std::min(speed, flat(b->at, beast->second.home));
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

bool Realm::figure(const Record& r, const Build& b, Stats& out, std::string& error) const {
    if (!library.reference.character(b, out, error)) return false;
    if (!r.ward.empty() && epoch + now() < r.ward_until) out.affinity_taken.try_emplace(r.ward, 1).first->second *= library.belt.ward_taken;
    return true;
}

const char* Realm::withheld(const Record& r, const std::string& item) const {
    if (!ledger.count(r.bag(), item)) return "Tu n’en as plus";
    if (library.belt.dungeon.count(item)) return "À garder pour un donjon";
    auto last = r.drunk.find(item);
    auto every = library.belt.every.find(item);
    return last != r.drunk.end() && every != library.belt.every.end() && epoch + now() - last->second < every->second ? "Trop tôt pour en reboire" : nullptr;
}

// Met à la ceinture ce que le sac et les règles permettent. À rappeler dès que l'un des deux change.
void Realm::pockets(Hero& hero) {
    const Body* b = body(hero.id);
    Unit* u = b ? fight_.find(b->uid) : nullptr;
    if (!u) return;
    const Record& r = *hero.record;
    u->flask = r.flask.empty() || withheld(r, r.flask) ? library.potion : r.flask;
    u->remedy = r.remedy.empty() || withheld(r, r.remedy) ? "" : r.remedy;
    const auto left = [&](const std::string& item, int most, int drunk) { return item.empty() ? 0 : int(std::max<int64_t>(0, std::min<int64_t>(ledger.count(r.bag(), item), most - drunk))); };
    u->potions = left(u->flask, rules_.flasks, r.sips);
    u->remedies = left(u->remedy, library.reference.rules.remedies, r.doses);
}

Belt Realm::belt(Id id) const {
    Belt out;
    const Hero* h = hero(id);
    const Unit* u = unit(id);
    if (!h || !u) return out;
    const Record& r = *h->record;
    out.flask = u->flask;
    out.remedy = u->remedy;
    out.flasks = ledger.count(r.bag(), u->flask);
    out.remedies = u->remedy.empty() ? 0 : ledger.count(r.bag(), u->remedy);
    out.flask_left = u->potions > 0;
    out.remedy_left = u->remedies > 0;
    out.flask_ready = u->potion_ready;
    out.remedy_ready = u->remedy_ready;
    if (!r.ward.empty() && epoch + now() < r.ward_until) {
        out.ward = r.ward;
        out.ward_until = r.ward_until - epoch;
    }
    return out;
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
        if (!s.hero.empty() && !library.starters.count(s.hero)) { error = "Héros inconnu"; return 0; }
        if (s.look.size() > kLookBytes) { error = "Apparence invalide"; return 0; }
        Record r;
        r.key = s.key;
        r.name = s.name.empty() ? s.key : s.name;
        r.class_id = s.class_id;
        r.hero = s.hero.empty() ? s.class_id : s.hero;
        r.look = s.look;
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
    if (!figure(r, build(r), stats, error)) return 0;
    const Id id = ++last_;
    const Spot& from = r.down ? shrine : at;  // partir à terre ne fait pas revenir debout au milieu du combat
    r.down = false;
    Unit& u = fight_.add_player(stats, from.x, from.y, 0);
    Body& b = embody(id, Kin::Hero, u, from, driven);
    b.shown = true;
    Hero h;
    h.id = id;
    h.record = &r;
    u.hp = std::max(1.0, u.hp_max * r.health);
    if (r.endurance >= 0) u.endurance = std::min(r.endurance, u.endurance);
    u.cooldowns = r.cooldowns;
    u.potion_ready = r.potion_ready;
    u.remedy_ready = r.remedy_ready;
    h.fought = r.fought;
    h.tokens = r.tokens < 0 ? rules_.requests_burst : r.tokens;
    h.refilled = r.tokens < 0 ? now() : r.refilled;
    r.online = id;
    pockets(heroes_[id] = h);
    note("join", b).what = r.class_id;
    next_scan_ = 0;  // les camps voisins se réveillent dès ce pas
    return id;
}

void Realm::leave(Id id) {
    auto it = heroes_.find(id);
    if (it == heroes_.end()) {
        const Body* b = body(id);
        auto beast = beasts_.find(id);
        // Un corps à terre reste à lives(), qui tient encore le butin de chacun.
        if (!b || b->kin == Kin::Hero || (beast != beasts_.end() && beast->second.life == Life::Down)) return;
        if (beast != beasts_.end() && beast->second.camp >= 0) {
            Lair& lair = lairs_[size_t(beast->second.camp)];
            for (auto& den : lair.dens) if (den.beast == id) { den.beast = 0; den.ready = now() + lair.camp.respawn; }
        }
        drop(id);
        beasts_.erase(id);
        return;
    }
    Record& r = *it->second.record;
    r.online = 0;
    r.fought = it->second.fought;
    r.tokens = it->second.tokens;
    r.refilled = it->second.refilled;
    if (const Unit* u = unit(id)) {
        r.down = !u->alive;
        r.health = u->alive ? u->hp / u->hp_max : rules_.rise_ratio;
        r.endurance = u->endurance;
        r.cooldowns = u->cooldowns;
        r.potion_ready = u->potion_ready;
        r.remedy_ready = u->remedy_ready;
    }
    heroes_.erase(it);
    drop(id);
}

bool Realm::depart(const std::string& key, Passage& out, std::string& error) {
    auto it = records_.find(key);
    if (it == records_.end()) { error = "Personnage inconnu"; return false; }
    if (it->second.online) { error = "Personnage encore en jeu"; return false; }
    // Rien ne reste derrière : les parts qui l'attendent sur les bêtes tombées partent dans son sac, et celles encore debout l'oublient.
    for (auto row = remains_.begin(); row != remains_.end();) {
        auto& shares = row->second.shares;
        const auto share = shares.find(key);
        const bool mine = share != shares.end();
        if (mine) {
            if (!deliver(it->second, share->second, "wild", error)) return false;
            shares.erase(share);
        }
        row = mine && shares.empty() ? remains_.erase(row) : std::next(row);
    }
    for (auto& beast : beasts_) beast.second.helpers.erase(key);
    Passage going;
    going.world = world;
    Record& r = going.record = it->second;
    std::vector<Transfer> moves;
    for (const std::string& holder : r.holders()) {
        for (auto& i : ledger.content(holder)) {
            going.items[holder][i.first] = i.second;
            moves.push_back({holder, "", i.first, i.second, "depart"});
        }
        if (const int64_t gold = ledger.gold(holder)) {
            going.gold[holder] = gold;
            moves.push_back({holder, "", "", gold, "depart"});
        }
    }
    if (!moves.empty() && !ledger.apply(moves, error)) return false;
    shift(r, -now());
    records_.erase(it);
    out = std::move(going);
    return true;
}

bool Realm::settle(Passage& in, std::string& error) {
    Record r = in.record;
    if (!sound_key(r.key) || r.online) { error = "Passage invalide"; return false; }
    if (records_.count(r.key)) { error = "Personnage déjà dans cette zone"; return false; }
    const std::vector<std::string> mine = r.holders();
    const std::set<std::string> own(mine.begin(), mine.end());
    std::vector<Transfer> moves;
    for (auto& holder : in.items) if (!own.count(holder.first)) { error = "Passage invalide"; return false; }
    for (auto& purse : in.gold) if (!own.count(purse.first)) { error = "Passage invalide"; return false; }
    for (auto& holder : in.items) for (auto& i : holder.second) moves.push_back({"", holder.first, i.first, i.second, "settle"});
    for (auto& purse : in.gold) moves.push_back({"", purse.first, "", purse.second, "settle"});
    if (!moves.empty() && !ledger.apply(moves, error)) return false;
    shift(r, now());
    ++r.revision;
    Record& here = records_.emplace(r.key, std::move(r)).first->second;
    // La ville a pu trancher pendant le trajet. Une zone qui ne le sait pas encore ne touche à rien : turn() viendra le lui dire.
    if (!unaware(world, in.world)) reopen(here);
    in = {};
    return true;
}

// Les heures de la zone avancent ou reculent d'autant. Celles du calendrier sont les mêmes partout.
void Realm::shift(Record& r, double by) {
    for (double* at : {&r.potion_ready, &r.remedy_ready, &r.fought, &r.refilled}) *at += by;
    for (auto& c : r.cooldowns) c.second += by;
}

bool Realm::raise(const std::string& key, int level, std::string& error) {
    auto it = records_.find(key);
    if (it == records_.end()) { error = "Personnage inconnu"; return false; }
    Record& r = it->second;
    if (level < r.level || level > library.reference.rules.level_max) { error = "Niveau invalide"; return false; }
    Build next = build(r);
    next.level = level;
    Stats probe;
    if (!library.reference.character(next, probe, error)) return false;
    r.level = r.story.level = level;
    ++r.revision;
    auto h = heroes_.find(r.online);
    if (h != heroes_.end()) h->second.stale = true;
    return true;
}

bool Realm::learn(const std::string& key, const std::string& kind, const std::string& what, int against, std::string& error) {
    auto it = records_.find(key);
    if (it == records_.end()) { error = "Personnage inconnu"; return false; }
    if (!library.growth.knows(kind) || what.empty()) { error = "Fait inconnu"; return false; }
    grow(it->second, kind, what, against);
    return true;
}

// Le niveau suit les points. Un corps en plein geste garde ses forces d'avant jusqu'à la fin du geste.
void Realm::grow(Record& r, const std::string& kind, const std::string& what, int against) {
    const int64_t before = r.growth.points;
    const int reached = library.growth.earn(r.growth, r.level, kind, what, against, epoch + now());
    if (r.growth.points != before) ++r.revision;
    std::string error;
    if (reached <= r.level || !raise(r.key, reached, error)) return;
    const Body* b = body(r.online);
    if (!b) return;
    Note& n = note("level", *b);
    n.what = r.class_id;
    n.amount = reached;
}

const Body* Realm::body(Id id) const { auto it = bodies_.find(id); return it == bodies_.end() ? nullptr : &it->second; }
const Hero* Realm::hero(Id id) const { auto it = heroes_.find(id); return it == heroes_.end() ? nullptr : &it->second; }
const Beast* Realm::beast(Id id) const { auto it = beasts_.find(id); return it == beasts_.end() ? nullptr : &it->second; }
const Record* Realm::record(const std::string& key) const { auto it = records_.find(key); return it == records_.end() ? nullptr : &it->second; }
const Unit* Realm::unit(Id id) const { const Body* b = body(id); return b ? fighter(*b) : nullptr; }
bool Realm::open(const std::string& door) const { auto it = doors_.find(door); return it != doors_.end() && it->second.open; }
bool Realm::fighting(Id id) const { const Hero* h = hero(id); return h && now() - h->fought < rules_.combat; }

// ---------------------------------------------------------------- combat

double spread(const Ability& ab) {
    double out = ab.radius;
    for (auto& e : ab.effects) if (e.type == Fx::Zone) out = std::max(out, e.radius);
    return out;
}

double windup(const Ability& ab) {
    for (auto& e : ab.effects) if (e.lands) return ab.cast + kLeap;
    return ab.cast;
}

// Un cône, une ligne ou un tourbillon part même sans toucher : c'est voulu sans cible, et sans gravité pour un coup de base.
// Avec une cible choisie, perdre sa jauge et trente secondes dans le vide ne l'est pas.
const char* Realm::vain(Unit& u, const Ability& ab, const Unit& goal) {
    if (ab.cooldown < rules_.spare || (ab.shape != Shape::Cone && ab.shape != Shape::Line && ab.shape != Shape::Around)) return nullptr;
    for (auto& e : ab.effects) if (e.type == Fx::Dash || e.type == Fx::Leap || e.type == Fx::Shield) return nullptr;  // sert aussi à s'approcher ou à se couvrir
    const double far = (ab.shape == Shape::Around ? ab.radius : ab.range) + 1;  // un mètre de marge, comme pour un cercle : elle peut approcher
    if (fight_.would_touch(u, ab, goal.x - u.x, goal.y - u.y, 1)) return nullptr;
    return std::hypot(goal.x - u.x, goal.y - u.y) - goal.stats.radius > far ? "hors de portée" : "cible masquée";
}

Reply Realm::cast(Id id, const std::string& ability, Id target, const Spot* point) {
    auto it = bodies_.find(id);
    if (it == bodies_.end() || !heroes_.count(id)) return no("Personnage absent");
    if (target > last_) return no("cible invalide");  // jamais venue ici : une vraie cible, elle, peut être partie dans l'instant
    push(it->second);
    if (point && !sane(*point)) return no("refusé");
    Unit* u = fighter(it->second);
    if (!u || !u->alive) return no("Tu es à terre");
    const Ability* ab = u->stats.ability(ability);
    const bool placed = ab && falls(*ab);
    // Une cible partie ou tombée n'empêche que ce qui a besoin d'elle : garde, soin sur soi et coup devant soi partent quand même.
    const Unit* goal = target ? unit(target) : nullptr;
    if (target && (!goal || !goal->alive)) {
        if (!ab || ab->shape == Shape::Target || ab->shape == Shape::Ally || (placed && !point)) { if (!goal) return no("cible invalide"); }
        else target = 0, goal = nullptr;
    }
    const bool free = ab && !fight_.ready(*u, ability);
    // Savoir si un coup porterait demande un rayon par créature devant soi. Refusé, rien n'empêche de redemander aussitôt : on répond
    // quelques fois par pas, bien plus qu'une main n'en demande, puis on ne cherche plus.
    if (free && goal) {
        Hero& hero = heroes_.at(id);
        if (hero.looked != now()) hero.looks = 0;
        hero.looked = now();
        if (++hero.looks > kLooks) return no("refusé");
        if (const char* why = vain(*u, *ab, *goal)) return no(why);
    }
    // Un rayon coûte cher : tout ce qui se refuse sans lui passe d'abord, et un personnage n'en obtient qu'un par pas.
    Spot fall = point ? *point : target ? bodies_[target].at : it->second.at;
    std::pair<double, double> aim{fall.x, fall.y};
    bool fresh = false;
    if (placed && free && (point || target)) {
        if (point) {
            Hero& hero = heroes_.at(id);
            if (flat(it->second.at, fall) > std::max(ab->range, ab->combo ? ab->combo->range : 0) + 1) return no("hors de portée");
            if (hero.aimed == now()) return no("refusé");
            hero.aimed = now();
        }
        // Le client choisit un point, jamais sa hauteur : en visant en l'air, il verrait par-dessus un mur.
        fall.z = under(fall);
        if (point && (!level(it->second.at, fall) || !across(it->second.at, fall))) return no("cible masquée");
        const size_t before = grounds_.size();
        aim.first = claim(it->second.uid, aim.first, aim.second, fall.z);
        fresh = grounds_.size() > before;
    }
    const bool aimed = point || (placed && target);
    const size_t said = fight_.events.size();
    shot_ = ab ? ab->range : 0;
    Result r = fight_.cast(it->second.uid, ability, goal ? goal->uid : 0, aimed ? &aim : nullptr);
    shot_ = 0;
    if (!r.ok && fresh) grounds_.erase({it->second.uid, aim});
    if (!r.ok) return no(r.why);
    // Le geste sera raconté au prochain pas ; d'ici là, l'hôte peut avoir tourné le corps.
    heroes_.at(id).dx = u->fx;
    heroes_.at(id).dy = u->fy;
    plant(it->second.uid);
    if (placed) {
        Note& n = note("aim", it->second);  // où tombera ce qui se pose, pour l'afficher dès l'incantation
        n.what = ability;
        n.at = fall;
    }
    // Un geste sans préparation a déjà frappé ; un autre ne fait que commencer.
    const Event* struck = nullptr;
    for (size_t i = said; i < fight_.events.size(); ++i) if (const Event& e = fight_.events[i]; e.uid == u->uid && e.kind == "ability") struck = &e;
    const bool chained = struck ? struck->flag : u->action.chained;
    const Ability& done = chained && ab->combo ? *ab->combo : *ab;
    Gesture& g = begin(it->second, done, u->fx, u->fy, target);
    g.chained = chained;
    g.turned = point || (target && target != id);
    if ((g.placed = done.shape == Shape::Circle)) g.at = fall;
    if (struck && !u->landing) blow(it->second, int(struck->amount));
    if (u->landing) soar(g, *u, dt_);  // demandé entre deux pas : le corps retombe un pas plus tard
    lunge(it->second, "ability");
    return yes(ability);
}

// Le temps qu'il reste à ce qui l'occupe : geste, élan, retour en garde, recharge. Zéro ou moins : plus rien.
double Realm::wait(const Unit& u, const std::string& ability) const {
    auto ready = u.cooldowns.find(ability);
    double free = std::max(u.busy_until, ready == u.cooldowns.end() ? 0 : ready->second);
    if (u.dashing) free = std::max(free, u.dash_until + (u.landing ? dt_ : 0));
    if (u.acting) {
        const Ability& now_doing = *u.action.ability;
        const double speed = now_doing.cast > 0 ? (u.action.end - u.action.start) / now_doing.cast : 1;
        free = std::max(free, u.action.end + (now_doing.id == ability ? std::max(now_doing.cooldown, now_doing.recover * speed) : now_doing.recover * speed));
    }
    return free - now();
}

Reply Realm::ask(Id id, const std::string& ability, Id target, const Spot* point) {
    auto it = heroes_.find(id);
    if (it == heroes_.end()) return no("Personnage absent");
    Wish& wish = it->second.wish;
    wish.until = -1;
    const Body& b = bodies_.at(id);
    const Unit* u = fighter(b);
    const bool able = u && u->alive && !u->has(St::Stun) && now() >= u->staggered_until && u->stats.ability(ability) && (!point || sane(*point));
    const double left = able ? wait(*u, ability) : 0;
    if (!able || !(left > 0) || left > rules_.buffer) return cast(id, ability, target, point);
    wish.ability = ability;
    wish.target = target;
    wish.aimed = point != nullptr;
    if (point) wish.point = *point;
    wish.from = b.at;
    wish.until = now() + rules_.buffer;
    return yes("kept");
}

// Les techniques en attente partent ici, avant que les créatures n'agissent : au premier pas où leur joueur aurait pu les lancer.
void Realm::grant() {
    for (auto& row : heroes_) {
        Wish& wish = row.second.wish;
        if (wish.until < 0) continue;
        const Body& b = bodies_.at(row.first);
        const Unit* u = fighter(b);
        const Ability* ab = u ? u->stats.ability(wish.ability) : nullptr;
        const Unit* goal = wish.target ? unit(wish.target) : nullptr;
        // Tombé, étourdi, ou cible morte entre-temps : plus personne ne l'attend. Une aide peut viser quelqu'un à terre.
        const bool lost = wish.target && (!goal || (!goal->alive && ab && ab->shape != Shape::Ally));
        if (!ab || !u->alive || u->has(St::Stun) || now() < u->staggered_until || lost) { wish.until = -1; continue; }
        if (wait(*u, wish.ability) > 0) {
            if (now() >= wish.until) wish.until = -1;
            continue;
        }
        const Wish kept = wish;
        wish.until = -1;
        Spot point = kept.point;
        if (!falls(*ab)) {
            point.x += b.at.x - kept.from.x;
            point.y += b.at.y - kept.from.y;
            point.z += b.at.z - kept.from.z;
        }
        if (Reply r = cast(row.first, kept.ability, kept.target, kept.aimed ? &point : nullptr); !r.ok) {
            Note& n = note("denied", b);
            n.what = kept.ability;
            n.why = r.why;
        }
    }
}

// ---------------------------------------------------------------- gestes

Gesture& Realm::begin(Body& b, const Ability& ab, double dx, double dy, Id target) {
    const Unit& u = *fighter(b);
    Gesture g;
    g.serial = b.gesture.serial + 1;
    g.after = b.gesture.beat == Beat::Strike || b.gesture.beat == Beat::Done;
    g.beat = Beat::Ready;
    g.ability = ab.id;
    g.dx = dx;
    g.dy = dy;
    g.target = target;
    g.shape = ab.shape;
    g.range = ab.range;
    g.cos_half = ab.cos_half;
    g.width = ab.width;
    g.radius = spread(ab);
    g.start = now();
    // La hâte raccourcit la préparation et le retour dans la même proportion.
    const bool slow = u.acting && ab.cast > 0;
    g.strike = slow ? u.action.end : now();
    g.end = slow ? g.strike + ab.recover * (u.action.end - u.action.start) / ab.cast : u.busy_until;
    if (auto hero = heroes_.find(b.id); hero != heroes_.end()) {
        const Record& r = *hero->second.record;
        if (auto ranks = r.ranks.find(r.class_id); ranks != r.ranks.end()) if (auto one = ranks->second.find(ab.id); one != ranks->second.end()) g.rank = one->second;
        if (auto forms = r.mutations.find(r.class_id); forms != r.mutations.end()) if (auto one = forms->second.find(ab.id); one != forms->second.end()) g.mutation = one->second;
    }
    return b.gesture = g;
}

// Un bond qui frappe à l'arrivée se prépare en l'air : son coup est attendu quand le corps retombe.
void Realm::soar(Gesture& g, const Unit& u, double late) {
    g.strike = u.dash_until + late;
    g.end = std::max(g.strike, u.busy_until);
}

void Realm::blow(Body& b, int touched) {
    Gesture& g = b.gesture;
    g.beat = Beat::Strike;
    g.strike = now();
    g.end = std::max(now(), fighter(b)->busy_until);
    g.touched = touched;
}

// Un geste finit quand le corps est de nouveau libre. S'il s'arrête avant le coup, c'est qu'on l'a interrompu ou esquivé.
void Realm::settle(Body& b) {
    Gesture& g = b.gesture;
    const Unit* u = fighter(b);
    const bool gone = !u || !u->alive;
    if (g.beat == Beat::Ready && (gone || !(u->acting || u->landing))) {
        g.beat = Beat::Broken;
        g.strike = g.end = now();
    } else if (g.beat == Beat::Strike && (gone || now() >= g.end || u->has(St::Stun) || now() < u->staggered_until)) {
        g.beat = Beat::Done;
        g.end = std::min(g.end, now());
    }
}

Reply Realm::dodge(Id id, double dx, double dy) {
    auto it = bodies_.find(id);
    if (it == bodies_.end() || !heroes_.count(id)) return no("Personnage absent");
    if (const Unit* u = fighter(it->second); !u || !u->alive) return no("Tu es à terre");
    push(it->second);
    Result r = fight_.dodge(it->second.uid, dx, dy);
    if (r.ok) {
        heroes_.at(id).wish.until = -1;
        Gesture& g = it->second.gesture;
        settle(it->second);  // ce qui se préparait est abandonné ; un coup déjà parti n'a plus de retour à montrer
        if (g.beat == Beat::Strike) { g.beat = Beat::Done; g.end = now(); }
    }
    lunge(it->second, "dodge");
    return {r.ok, r.ok ? "" : r.why, "dodge"};
}

Reply Realm::potion(Id id, const std::string& item, Id target) {
    auto it = heroes_.find(id);
    const Body* b = body(id);
    if (it == heroes_.end() || !b) return no("Personnage absent");
    const Unit* u = fighter(*b);
    if (!u || !u->alive) return no("Tu es à terre");
    pockets(it->second);
    Record& r = *it->second.record;
    const std::string what = item.empty() ? u->flask : item;  // copié : boire peut changer la ceinture
    const bool remedy = what == u->remedy;
    if (!remedy && what != u->flask) {
        const char* why = what == r.flask || what == r.remedy ? withheld(r, what) : nullptr;
        return no(why ? why : "pas à la ceinture");
    }
    if (!ledger.count(r.bag(), what)) return no("Tu n’as plus de potion");
    if (now() >= (remedy ? u->remedy_ready : u->potion_ready) && !(remedy ? u->remedies : u->potions)) return no(remedy ? "Un seul remède par combat" : "Une seule fiole par combat");
    const Body* goal = target ? body(target) : nullptr;
    if (target && (!goal || !goal->uid || !level(b->at, goal->at) || !across(b->at, goal->at))) return no("cible invalide");
    Result drunk = fight_.potion(b->uid, what, goal ? goal->uid : 0);
    if (!drunk.ok) return no(drunk.why);
    std::string error;
    ledger.apply({{r.bag(), "", what, 1, "potion"}}, error);
    ++(remedy ? r.doses : r.sips);
    if (library.belt.every.count(what)) r.drunk[what] = epoch + now();
    ++r.revision;
    pockets(it->second);
    return yes("potion");
}

// ---------------------------------------------------------------- créatures

night::Vigor Realm::vigor(const Beast& beast) const {
    const Variant* rare = library.loot.variant(beast.creature, beast.variant);
    const Age* old = library.loot.age(beast.age);
    const double force = old ? old->power_mult : 1, top = library.nights.power_max;
    const double spoils = (rare ? rare->loot_mult : 1) * (old ? old->loot_mult : 1);
    // Une bête plus forte que la nuit la plus dure n'y gagne rien : elle serait plus longue à vaincre, sans rien rapporter de plus.
    const int level = force < top ? beast.moons : 0;
    night::Vigor v = library.nights.vigor(level);
    v.power = std::max(1.0, std::min(v.power, top / force));
    v.loot = library.nights.loot(spoils, level);
    return v;
}

bool Realm::mold(Beast& beast, Stats& stats) const {
    std::string error;
    const night::Vigor v = vigor(beast);
    const int level = beast.camp >= 0 ? lairs_[size_t(beast.camp)].camp.level : 0;
    if (!library.reference.creature(beast.creature, beast.variant, level, v.hp, v.power, stats, error, beast.age)) return false;
    // Elle flaire de plus loin, mais jamais si loin qu'elle renoncerait aussitôt. Elle attaque plus souvent, mais annonce autant ses coups.
    stats.aggro = library.nights.sight(stats.aggro, stats.leash, v);
    for (auto& a : stats.abilities) a.cooldown *= v.pause;
    beast.loot_mult = v.loot;
    if (const Age* old = library.loot.age(beast.age)) beast.gold_mult = old->gold_mult;
    beast.speed = stats.speed;
    return true;
}

bool Realm::enlist(Beast& beast, Body& b) {
    Stats stats;
    beast.moons = moons(beast);
    if (!mold(beast, stats)) return false;
    Unit& u = fight_.add_creature(stats, beast.home.x, beast.home.y);
    const bool shown = b.shown;
    embody(beast.id, Kin::Beast, u, beast.home, host_.drives).shown = shown;
    beast.life = Life::Up;
    beast.helpers.clear();
    beast.anchor = beast.home;
    beast.stirred = now();
    beast.strayed = -1;
    return true;
}

bool Realm::spawn(size_t at, Den& den) {
    const Camp& c = lairs_[at].camp;
    const size_t place = size_t(&den - lairs_[at].dens.data());
    Beast beast;
    beast.id = ++last_;
    beast.camp = int(at);
    beast.creature = c.member(place);
    beast.zone = c.zone;
    // Endormir puis réveiller un camp ne retire au sort ni l'apparence ni l'âge : seule une victoire le fait.
    if (den.variant.empty()) den.variant = library.loot.pick_variant(rng_, beast.creature);
    // Une meute de nuit sort adulte : c'est ainsi que sa force est mesurée.
    if (den.age.empty()) den.age = c.prowls() ? "adult" : library.loot.pick_age(rng_, beast.creature, c.level);
    beast.variant = den.variant;
    beast.age = den.age;
    if (c.prowls()) {
        beast.home = berth(lairs_[at], place);
    } else {
        // Répartition régulière sur le disque : la racine évite l'amas au centre.
        const double angle = rng_.next() * 2 * kPi, reach = std::sqrt(rng_.next()) * c.radius;
        beast.home = {c.x + reach * std::cos(angle), c.y + reach * std::sin(angle), c.z};
    }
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
    // Sa place dans la file a la hauteur du chemin ; à côté, en pente, le sol est plus haut ou plus bas.
    if (host_.ground && beast.camp >= 0 && lairs_[size_t(beast.camp)].camp.prowls()) {
        const Spot found = host_.ground(beast.home);
        if (sane(found)) beast.home = found;
    }
    dismiss(b.uid);
    fight_.withdraw(b.uid);
    retire(b.uid);
    b.uid = 0;
    b.vx = b.vy = 0;
    beast.life = Life::Returning;
    beast.gave_up = true;
    beast.until = now() + rules_.return_timeout;
    beast.helpers.clear();
    note("return", b).at = beast.home;
}

// Une unité que le Realm n'a pas créée : invocation d'un joueur ou renfort d'une créature.
void Realm::adopt(int uid) {
    Unit* u = fight_.find(uid);
    if (!u) return;
    if (!u->alive) return retire(uid);  // appelée et tuée dans le même pas : personne ne l'a vue, mais sa place est à rendre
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
    beast.age = u->stats.age;
    auto species = library.creatures.find(beast.creature);
    if (species != library.creatures.end()) beast.zone = species->second.zone;
    beast.home = beast.anchor = at;
    beast.until = beast.stirred = now();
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
    if (!b.uid) return;  // elle a rompu le combat dans ce même pas : déjà hors d'atteinte, elle rentre
    retire(b.uid);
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
    for (auto& den : lair.dens) if (den.beast == id) den = {0, lair.camp.prowls() ? kNever : now() + lair.camp.respawn, "", ""};
    if (lair.camp.prowls()) {
        // Une meute dont plus rien ne reste dehors a fini sa nuit. Les habitants peuvent l'apprendre : la zone respire.
        const size_t due = wanted(lair);
        lair.spent = true;
        for (size_t d = 0; d < lair.dens.size(); ++d) lair.spent &= !lair.dens[d].beast && (d >= due || lair.dens[d].ready >= kNever);
        if (lair.spent) note("pack", b.at).what = lair.camp.key;
    }
    Remains left;
    left.at = b.at;
    left.until = now() + rules_.remains_hold;
    auto present = [&](const std::string& key) -> const Body* {
        const auto known = records_.find(key);  // passée dans une autre zone : il n'y a personne à qui remettre une part
        const Body* who = known == records_.end() ? nullptr : body(known->second.online);
        return who && heroes_.count(who->id) && flat(who->at, b.at) <= rules_.share ? who : nullptr;
    };
    const int party = int(std::count_if(beast.helpers.begin(), beast.helpers.end(), present));  // une quête de raid demande d'avoir été assez nombreux
    for (auto& key : beast.helpers) {
        const Body* who = present(key);
        if (!who) continue;
        Record& record = records_.at(key);
        Loot loot;
        std::string error;
        const bool won = loot_.claim("w:" + std::to_string(id), record.bag(), beast.creature, record.class_id, beast.loot_mult, loot, error, beast.gold_mult);
        if (won) {
            hunted(record, loot);
            grow(record, "creature", beast.creature, lair.camp.level ? lair.camp.level : library.creatures.at(beast.creature).level);
        }
        if (won && (loot.gold > 0 || !loot.items.empty())) {
            left.shares[key] = loot;
            ++record.revision;
            Note& n = note("loot", *who);
            n.by = id;
            n.what = "r:" + std::to_string(id);
        }
        // Un combat compte pour chaque quête qui l'attendait dans cette zone. Un duel avec une personne ne se gagne pas sur une bête.
        std::vector<std::pair<std::string, std::string>> steps;
        for (auto& q : record.story.active) {
            const StoryStep* s = library.story.step(record.story, q.first);
            if (s && is_in(s->kind, {"fight", "defend"}) && s->zone == beast.zone && (s->foe.empty() ? s->npc.empty() : s->foe == beast.creature)) steps.emplace_back(q.first, s->id);
        }
        for (auto& s : steps) progress(record, s.first, s.second, "", error, party);
    }
    if (!left.shares.empty()) remains_[id] = left;
}

// Bourse de chasse d'economy.json, comme tools/estate/hunt.py : de l'or jusqu'à la limite du jour et de la semaine, puis des matières seules.
void Realm::hunted(Record& r, Loot& loot) {
    const HuntRules& h = library.hunt;
    const double clock = epoch + now();
    const int64_t day = int64_t(std::floor(clock / 86400)), week = int64_t(std::floor((clock + 3 * 86400) / 604800));  // le 1er janvier 1970 était un jeudi : la semaine commence le lundi
    Purse& p = r.purse;
    if (p.day != day) { p.day = day; p.gold = p.kills = 0; }
    if (p.week != week) { p.week = week; p.week_gold = 0; }
    const bool known = r.level < h.known_below || clock - r.served <= h.known_days * 86400;
    const int64_t size = int64_t((h.purse + h.per_level * r.level) * (known ? 1 : h.stranger));
    const int64_t room = std::max<int64_t>(0, std::min(size - p.gold, int64_t(double(size) * h.days) - p.week_gold)), full = std::min(loot.gold, room);
    const double crumb = p.crumb + double(loot.gold - full) * h.after;
    p.crumb = crumb - std::floor(crumb);
    loot.gold = full + int64_t(crumb);
    p.gold += loot.gold;
    p.week_gold += full;
    if (p.kills++ >= h.kills && rng_.next() >= h.tired) loot.items.clear();
}

// ---------------------------------------------------------------- pas de temps

Hero* Realm::behind(int uid) {
    const Unit* u = fight_.find(uid);
    auto h = heroes_.find(id_of(u && u->owner ? u->owner : uid));
    return h == heroes_.end() ? nullptr : &h->second;
}

void Realm::translate() {
    std::vector<Event> events;
    events.swap(fight_.events);
    for (auto& e : events) {
        if (e.kind == "spawn" && !id_of(e.uid)) adopt(e.uid);
        const Id who = id_of(e.uid), by = id_of(e.by);
        auto found = bodies_.find(who);
        if (found == bodies_.end()) continue;
        Body& b = found->second;
        if (e.kind == "leave") continue;  // les départs s'annoncent par « vanish » et « return », avec leur corps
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
        if (e.kind == "cast" || e.kind == "ability") {
            const Unit* u = fight_.find(e.uid);
            auto h = heroes_.find(who);
            const bool slow = u && u->action.ability && u->action.ability->id == e.id;
            if (h != heroes_.end()) { n.dx = h->second.dx; n.dy = h->second.dy; }
            else if (u) { n.dx = slow ? u->action.dx : u->fx; n.dy = slow ? u->action.dy : u->fy; }
        }
        if (e.kind == "damage") {
            Hero *striker = behind(e.by), *struck = behind(e.uid);
            if (striker) striker->fought = now();
            if (struck) struck->fought = now();
            auto beast = beasts_.find(who);
            if (beast != beasts_.end() && striker) beast->second.helpers.insert(striker->record->key);
        } else if (e.kind == "interrupt" || e.kind == "answer") {
            // Certaines créatures se combattent sans les blesser : leur couper la parole compte autant qu'un coup.
            Hero* striker = behind(e.by);
            auto beast = beasts_.find(who);
            if (striker) striker->fought = now();
            if (beast != beasts_.end() && striker) beast->second.helpers.insert(striker->record->key);
        } else if (e.kind == "heal") {
            // Soigner un combattant, c'est combattre avec lui. Se soigner soi-même ne donne droit à rien, et n'attire personne :
            // Combat, qui raisonne pour une arène, compte tout soin comme une menace, même à l'autre bout de la zone.
            Hero *giver = behind(e.by), *taker = behind(e.uid);
            if (giver) for (auto& row : beasts_) {
                Unit* beast = fight_.find(bodies_[row.first].uid);
                if (row.second.life != Life::Up || !beast || beast->threat.empty()) continue;
                auto& helpers = row.second.helpers;
                if (taker && giver != taker && helpers.count(taker->record->key)) {
                    helpers.insert(giver->record->key);
                    giver->fought = now();
                } else if (!helpers.count(giver->record->key) && (giver == taker || beast->focus != e.uid)) {
                    auto t = beast->threat.find(e.by);
                    if (t != beast->threat.end() && (t->second -= e.amount * library.reference.rules.threat_heal) < 1 - 1e-6) beast->threat.erase(t);
                }
            }
        } else if (e.kind == "cast") {
            if (auto beast = beasts_.find(who); beast != beasts_.end()) beast->second.stirred = now();
            const Unit* u = fight_.find(e.uid);
            if (b.kin != Kin::Hero && u && u->acting) {  // un personnage a déjà donné sa visée dans cast()
                const Body* goal = body(id_of(u->action.target));
                if (goal && u->action.has_point) mark(e.uid, u->action.px, u->action.py, goal->at.z);
                for (auto& m : u->action.marks) {
                    const Body* under = nullptr;
                    for (auto& o : bodies_) if (o.second.uid && (!under || flat(o.second.at, {m.first, m.second, 0}) < flat(under->at, {m.first, m.second, 0}))) under = &o.second;
                    if (under) mark(e.uid, m.first, m.second, under->at.z);
                }
                Gesture& g = begin(b, *u->action.ability, u->action.dx, u->action.dy, id_of(u->action.target));
                const std::vector<Spot> falling = marks(who);
                if ((g.placed = g.shape == Shape::Circle && !falling.empty())) g.at = falling.front();
            }
        } else if (e.kind == "ability") {
            if (auto beast = beasts_.find(who); beast != beasts_.end()) beast->second.stirred = now();
            plant(e.uid);
            Gesture& g = b.gesture;
            const Unit* u = fight_.find(e.uid);
            const Ability* ab = u ? u->stats.ability(e.id) : nullptr;
            bool told = g.beat == Beat::Ready && g.ability == e.id;
            if (!told && b.kin != Kin::Hero && ab) {  // une créature frappe parfois sans se préparer ; un personnage l'a déjà dit dans cast()
                begin(b, *ab, n.dx, n.dy, id_of(u->focus));
                told = true;
            }
            if (told && !u->landing) blow(b, int(e.amount));
            else if (told && b.kin != Kin::Hero) soar(g, *u, 0);
        } else if (e.kind == "land") {
            Gesture& g = b.gesture;
            const Unit* u = fight_.find(e.uid);
            plant(e.uid);
            if (u && g.beat == Beat::Ready && g.ability == e.id) {
                g.placed = true;
                g.at = n.at = {u->x, u->y, b.at.z};  // là où il retombe vraiment, pas là où il visait
                blow(b, int(e.amount));
            }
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

// ---------------------------------------------------------------- la nuit

int Realm::prowling(const std::string& zone) const { return epoch > 0 && sky ? library.nights.prowling(world_seed, zone, clock()) : 0; }

int Realm::moons(const Beast& beast) const {
    auto zone = moons_.find(beast.zone);
    auto species = library.creatures.find(beast.creature);
    return beast.camp >= 0 && zone != moons_.end() && species != library.creatures.end() && species->second.hunts() ? zone->second : 0;
}

size_t Realm::wanted(const Lair& lair) const {
    auto zone = moons_.find(lair.camp.zone);
    if (lair.spent || zone == moons_.end() || !library.nights.out(zone->second, lair.rank, lair.peers)) return 0;
    return std::min(lair.dens.size(), size_t(library.nights.levels[zone->second].beasts));
}

double Realm::strolled(const Lair& lair) const { return double(clock() - library.nights.nightfall(night_)) / 1000 - lair.lag; }
Spot Realm::lead(const Lair& lair) const { return spot(library.nights.along(lair.loop, lair.way, strolled(lair), 0, 0).at); }
Spot Realm::berth(const Lair& lair, size_t den) const { return spot(library.nights.station(lair.loop, lair.way, strolled(lair), den).at); }

bool Realm::alone(const Spot& at, double radius) const {
    for (auto& h : heroes_) if (const Body* b = body(h.first); b && flat(b->at, at) < radius) return false;
    return true;
}

std::vector<Pack> Realm::packs() const {
    std::vector<Pack> out;
    for (auto& lair : lairs_) {
        if (!lair.camp.prowls()) continue;
        const size_t due = wanted(lair);
        Pack p;
        for (size_t d = 0; d < lair.dens.size(); ++d) {
            const Unit* u = unit(lair.dens[d].beast);
            p.alive += lair.dens[d].beast || (d < due && lair.dens[d].ready < kNever);
            p.fighting |= u && !u->threat.empty();
        }
        if (!p.alive) continue;
        p.key = lair.camp.key;
        p.zone = lair.camp.zone;
        p.at = lead(lair);
        p.moons = due ? moons_.at(lair.camp.zone) : 0;
        out.push_back(p);
    }
    return out;
}

// La veille, l'humeur de chaque zone, le rang de chaque meute, et la force des bêtes au repos.
void Realm::vigil() {
    const night::Night& law = library.nights;
    if (const night::Watch hour = watch(); hour != watch_) {
        watch_ = hour;
        note("watch", shrine).what = law.hours[int(hour)].id;
    }
    if (const int64_t tonight = night::Night::night_of(clock()); tonight != night_) {
        night_ = tonight;
        ranked_ = false;
        for (auto& lair : lairs_) if (lair.camp.prowls()) {
            lair.way = night::Night::way(world_seed, night_, lair.camp.key, lair.loop.length());
            lair.lag = 0;
            lair.spent = false;
            for (auto& den : lair.dens) den.ready = 0;
        }
    }
    if (!ranked_) {
        ranked_ = true;
        std::map<std::string, std::pair<std::vector<std::string>, std::vector<size_t>>> zones;
        for (size_t i = 0; i < lairs_.size(); ++i) if (lairs_[i].camp.prowls()) {
            auto& z = zones[lairs_[i].camp.zone];
            z.first.push_back(lairs_[i].camp.key);
            z.second.push_back(i);
        }
        for (auto& z : zones) {
            const std::vector<int> ranks = night::Night::ranks(world_seed, night_, z.second.first);
            for (size_t k = 0; k < ranks.size(); ++k) {
                lairs_[z.second.second[k]].rank = ranks[k];
                lairs_[z.second.second[k]].peers = int(ranks.size());
            }
        }
    }
    moons_.clear();
    for (auto& z : law.zones) if (const int n = prowling(z.id)) moons_[z.id] = n;
    for (auto& row : beasts_) {
        Unit* u = fight_.find(bodies_[row.first].uid);
        if (!u || row.second.life != Life::Up || !u->threat.empty() || u->engaged >= 0 || u->acting || row.second.moons == moons(row.second)) continue;
        Stats stats;
        row.second.moons = moons(row.second);
        if (mold(row.second, stats)) dress(*u, stats);
    }
}

// Chaque bête au repos tient sa place autour du point qui suit la boucle. Un combat arrête la marche : ce qu'elle y perd s'ajoute
// à `lag`, et la meute repart d'où elle était.
void Realm::prowl() {
    const night::Night& law = library.nights;
    for (auto& lair : lairs_) {
        if (!lair.awake || !lair.camp.prowls()) continue;
        Id first = 0;
        bool held = false;
        for (auto& den : lair.dens) {
            auto it = beasts_.find(den.beast);
            if (it == beasts_.end()) continue;
            const Unit* u = unit(den.beast);
            const bool fights = u && !u->threat.empty();
            if (fights && !first && u->focus) first = den.beast;
            held |= !u || fights || flat(bodies_[den.beast].at, it->second.home) > law.wait;
        }
        // Un cri, puis les autres arrivent : on a le temps de comprendre qu'on ne se battra pas contre une seule bête.
        const int prey = first ? unit(first)->focus : 0;
        const Unit* quarry = prey ? fight_.find(prey) : nullptr;
        if (!first) lair.called = -1;
        else if (lair.called < 0) {
            lair.called = now();
            for (auto& den : lair.dens) if (auto it = beasts_.find(den.beast); it != beasts_.end()) it->second.gave_up = false;
            Note& n = note("call", bodies_[first]);
            n.by = id_of(prey);
            n.what = lair.camp.key;
        }
        const bool rally = first && now() - lair.called >= law.call_after;
        if (held) lair.lag += dt_;
        for (size_t d = 0; d < lair.dens.size(); ++d) {
            auto it = beasts_.find(lair.dens[d].beast);
            if (it == beasts_.end()) continue;
            Beast& beast = it->second;
            Body& b = bodies_[it->first];
            Unit* u = fight_.find(b.uid);
            if (!u || !u->threat.empty() || u->acting) continue;
            // Celle qui a renoncé ne revient au cri des autres que si la proie est à sa portée. Sinon elles se relaieraient sans fin devant
            // quelqu'un qu'aucune ne peut atteindre.
            const bool worth = !beast.gave_up || (quarry && flat({quarry->x, quarry->y, 0}, beast.home) <= u->stats.leash);
            if (rally && worth && flat(b.at, bodies_[first].at) <= law.call) { u->threat[prey] = 1; continue; }
            beast.home = berth(lair, d);
            u->hx = beast.home.x;
            u->hy = beast.home.y;
            const double gap = flat(b.at, beast.home);
            if (gap <= law.wait) beast.strayed = -1;
            else if (beast.strayed < 0) beast.strayed = now();
            else if (now() - beast.strayed > rules_.stuck) { go_home(beast, b); continue; }
            const double dx = gap > 1e-6 ? (beast.home.x - b.at.x) / gap : 0, dy = gap > 1e-6 ? (beast.home.y - b.at.y) / gap : 0;
            if (b.driven) {  // l'hôte la mène : il connaît les murs
                u->wx = gap > .3 ? dx : 0;
                u->wy = gap > .3 ? dy : 0;
                continue;
            }
            const double stride = std::min(gap, pace(it->first) * dt_);
            if (stride < 1e-9) continue;
            u->x = b.at.x += dx * stride;
            u->y = b.at.y += dy * stride;
            b.at.z += (beast.home.z - b.at.z) * stride / gap;
            b.vx = dx * stride / dt_;
            b.vy = dy * stride / dt_;
            u->fx = b.fx = dx;
            u->fy = b.fy = dy;
        }
    }
}

// Une fois par seconde : la nuit, le sommeil des camps, lieux traversés, conversations quittées.
void Realm::scan() {
    vigil();
    for (size_t i = 0; i < lairs_.size(); ++i) {
        Lair& lair = lairs_[i];
        const bool prowls = lair.camp.prowls();
        const size_t due = prowls ? wanted(lair) : lair.dens.size();
        if (!due && !lair.awake) continue;
        const Spot center = prowls ? lead(lair) : Spot{lair.camp.x, lair.camp.y, lair.camp.z};
        // Une meute se voit de loin dans le noir : elle s'éveille bien avant d'être dangereuse, pour qu'on ait le temps de choisir.
        const double range = std::max(rules_.wake, prowls ? library.nights.seen : 0) + (lair.awake ? rules_.sleep - rules_.wake : 0) + lair.camp.radius;
        bool close_by = false;
        for (auto& h : heroes_) {
            const Body* b = body(h.first);
            if (b && flat(b->at, center) <= range) { close_by = true; break; }
        }
        if (close_by) {
            lair.awake = true;
            for (size_t d = 0; d < lair.dens.size(); ++d) {
                Den& den = lair.dens[d];
                if (d < due) {
                    // Rien ne surgit sous les yeux de quelqu'un : une bête de meute attend d'être assez loin.
                    if (!den.beast && now() >= den.ready && (!prowls || alone(berth(lair, d), library.nights.shy))) spawn(i, den);
                    continue;
                }
                // La veille n'en veut plus : elle s'éclipse dès que personne n'est là pour la voir, et au grand jour quoi qu'il arrive.
                const Unit* u = unit(den.beast);
                if (!u || !u->threat.empty() || u->engaged >= 0 || (watch_ != night::Watch::Day && !alone(bodies_[den.beast].at, library.nights.shy))) continue;
                drop(den.beast);
                beasts_.erase(den.beast);
                den.beast = 0;
            }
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
    // Sans adversaire, un renfort s'en va et une créature de camp rentre se remettre : ni rage sans fin, ni vie entamée pour le suivant.
    // Une créature attaquée qui ne peut ni bouger ni frapper renonce aussi : personne ne la vide depuis un perchoir.
    std::vector<Id> idle_ones;
    for (auto& row : beasts_) {
        Beast& beast = row.second;
        const Unit* u = unit(row.first);
        if (beast.life != Life::Up || !u) continue;
        const Spot& at = bodies_[row.first].at;
        if (u->threat.empty() || u->acting || u->has(St::Stun) || u->has(St::Root) || flat(at, beast.anchor) > 1) {
            beast.anchor = at;
            beast.stirred = now();
        }
        const bool idle = u->threat.empty() && now() - beast.until > rules_.combat;
        if (!u->threat.empty()) beast.until = now();
        if (idle && beast.camp < 0) idle_ones.push_back(row.first);
        else if ((idle && u->engaged >= 0) || now() - beast.stirred > rules_.stuck) go_home(beast, bodies_[row.first]);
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
    for (auto& z : fight_.zones) if (auto it = grounds_.find({z.source, {z.x, z.y}}); it != grounds_.end()) it->second.seen = now();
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
                    const auto known = records_.find(share->first);
                    if (known == records_.end()) { share = shares.erase(share); continue; }
                    Record& record = known->second;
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
    // Une créature garde en combat celui qu'elle poursuit et ceux qui la combattent, mais oublie qui est parti loin.
    for (auto& row : beasts_) {
        Unit* u = fight_.find(bodies_[row.first].uid);
        if (u) for (auto t = u->threat.begin(); t != u->threat.end();) {
            const Body* who = body(id_of(t->first));
            if (who && flat(who->at, bodies_[row.first].at) > rules_.sleep) { t = u->threat.erase(t); continue; }
            auto h = heroes_.find(who ? who->id : 0);
            if (h != heroes_.end() && (u->focus == t->first || row.second.helpers.count(h->second.record->key))) h->second.fought = now();
            ++t;
        }
    }
    for (auto& row : heroes_) {
        Unit* u = fight_.find(bodies_[row.first].uid);
        if (!u) continue;
        Record& r = *row.second.record;
        // Le calme revenu, la ceinture se regarnit pour le combat suivant.
        if ((r.sips || r.doses) && !fighting(row.first)) {
            r.sips = r.doses = 0;
            pockets(row.second);
        }
        if (!r.ward.empty() && epoch + now() >= r.ward_until) {
            r.ward.clear();
            row.second.stale = true;
        }
        if (row.second.stale && !u->acting && !u->landing) {  // en plein bond aussi, le geste attend encore son coup
            Stats stats;
            std::string error;
            row.second.stale = false;
            if (figure(*row.second.record, build(*row.second.record), stats, error)) dress(*u, stats);
            note("refit", bodies_[row.first]).what = row.second.record->class_id;
        }
        if (!u->alive) {
            if (row.second.fell >= 0 && now() - row.second.fell >= rules_.rise_auto) rise(row.second);
        } else if (now() - row.second.fought >= rules_.rest_after && u->hp < u->hp_max) {
            u->hp = std::min(u->hp_max, u->hp + u->hp_max * rules_.rest_ratio * dt_);
        }
    }
    leaving_.erase(std::remove_if(leaving_.begin(), leaving_.end(), [&](int uid) {
        if (!fight_.release(uid)) return false;
        if (size_t(uid) < ids_.size()) ids_[size_t(uid)] = 0;
        return true;
    }), leaving_.end());
}

// Un tirage tiré du précédent se devine : qui a vu assez de coups critiques saurait quand vaincre pour tomber sur le bon butin.
void Realm::stir() {
    if (!host_.dice) return;
    fight_.rng = Rng(host_.dice());
    rng_ = Rng(host_.dice());
}

void Realm::step() {
    stir();
    for (auto& row : bodies_) push(row.second);
    if (now() >= next_scan_) {
        scan();
        next_scan_ = now() + rules_.scan;
    }
    grant();
    fight_.step();
    translate();
    for (auto& row : bodies_) {
        Body& b = row.second;
        settle(b);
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
    prowl();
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
    u->acting = u->dashing = u->landing = false;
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

// Les deux noms sont copiés : l'appelant peut les avoir lus dans la fiche que cette fonction remplace. Le compteur vient d'ici aussi :
// un lieu et une personne ne comptent qu'une fois par étape, donc une demande rejouée s'arrête avant d'arriver là.
bool Realm::progress(Record& record, const std::string quest, const std::string step, const std::string& option, std::string& error, int party) {
    StoryState next = record.story;
    auto running = next.active.find(quest);
    if (!library.story.report(next, quest, step, option, world, running == next.active.end() ? 0 : running->second.count, party, error)) return false;
    return retell(record, next, error);
}

// Remplace l'histoire d'une personne par sa suite. Les étapes et leurs récompenses passent ensemble ou pas du tout, et une étape quittée
// rend sa place, même quand c'est une autre quête qui l'a refermée.
bool Realm::retell(Record& record, const StoryState& next, std::string& error) {
    Loot gain;
    gain.gold = next.gold - record.story.gold;
    for (size_t i = record.story.items.size(); i < next.items.size(); ++i) gain.items.emplace_back(next.items[i], 1);
    if (!deliver(record, gain, "quest", error)) return false;
    const std::map<std::string, StoryProgress> before = record.story.active;
    std::vector<std::string> finished;
    std::set_difference(next.done.begin(), next.done.end(), record.story.done.begin(), record.story.done.end(), std::back_inserter(finished));
    record.story = next;
    const Body* b = body(record.online);
    for (auto& was : before) {
        auto is = record.story.active.find(was.first);
        const bool over = is == record.story.active.end(), moved = over || is->second.step != was.second.step;
        if (!moved && is->second == was.second) continue;
        if (moved) record.touched.erase(was.first + "." + was.second.step);
        if (over) record.served = epoch + now();
        if (!b) continue;
        Note& n = note(over ? "quest_done" : "quest_step", *b);
        n.what = was.first;
        n.flag = moved;
    }
    for (auto& quest : finished) grow(record, library.story.quest(quest)->mandatory ? "main" : "side", quest);
    return true;
}

void Realm::turn(const StoryWorld& next) {
    world = next;
    for (auto& row : records_) {
        reopen(row.second);
        ++row.second.revision;  // le journal de chacun raconte ce que la ville a décidé
    }
}

// Chaque quête arrêtée sur une étape refermée repart de la première étape ouverte. Un refus du livre la laisse où elle est : elle reste
// fermée, rien ne se perd.
void Realm::reopen(Record& record) {
    StoryState story = record.story;
    library.story.refresh(story, world);
    std::string error;
    if (!(story.active == record.story.active)) retell(record, story, error);
}

// Fait avancer les étapes attachées à un lieu. Un même lieu ne compte qu'une fois par étape.
bool Realm::advance(Hero& hero, const Fixture& f) {
    bool any = false;
    Record& r = *hero.record;
    for (auto& tag : f.steps) {
        const size_t dot = tag.find('.');
        const std::string quest = tag.substr(0, dot), id = tag.substr(dot + 1);
        const StoryStep* s = library.story.step(r.story, quest);
        if (!s || s->id != id || r.touched[tag].count(f.key)) continue;  // un choix sans réponse, l'histoire le refuse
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
    if (!h || f == fixtures_.end()) return out;
    const StoryState& state = h->record->story;
    const bool person = f->second.kind == "npc";
    for (auto& q : library.story.quests()) {
        const StoryStep* s = library.story.step(state, q.id);
        if (!s || s->zone != f->second.zone) continue;
        if (person && s->npc == f->second.npc) out.push_back({q.id, s->id, at_person(q.id, *s)});
        // Un choix sans personne en face se fait devant l'objet que la carte lui a donné.
        else if (!s->options.empty() && s->npc.empty() && std::count(f->second.steps.begin(), f->second.steps.end(), q.id + "." + s->id)) out.push_back({q.id, s->id, true});
    }
    if (!person) return out;
    std::stable_sort(out.begin(), out.end(), [](const Subject& a, const Subject& b) { return a.completes > b.completes; });
    // Une personne propose ses quêtes là où elle se tient : `q.zone` dit où l'aventure mène, pas où elle commence.
    for (auto& q : library.story.quests())
        if (q.npc == f->second.npc && !state.active.count(q.id) && !library.story.refusal(state, q.id, world)) out.push_back({q.id, "", false});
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
    if (f.kind == "npc" || f.kind == "chest" || f.kind == "bench" || (f.kind == "clue" && !subjects(hero.id, f.key).empty())) {
        if (hero.with != f.key) {
            close(hero);
            hero.with = f.key;
            note("open", b).what = f.key;
        }
        advance(hero, f);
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
        // Ramassé avant que la quête ne le demande : le lieu compte encore pour elle, le contenu ne revient pas.
        if (r.taken.count(f.key)) return advance(hero, f) ? yes("clue") : no("Butin déjà ramassé");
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
    const StoryStep* due = library.story.step(hero.record->story, args[0]);
    return no(due && due->id == args[1] ? "Ce n’est pas la bonne personne" : "Étape déjà franchie ou pas encore atteinte");
}

Reply Realm::witness(Id id, const std::string& quest, const std::string& step, int party) {
    auto it = heroes_.find(id);
    if (it == heroes_.end()) return no("Personnage absent");
    std::string why;
    return progress(*it->second.record, quest, step, "", why, party) ? yes(quest) : no(why);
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
    // Un coup instantané n'est annoncé qu'au pas suivant : la récupération qu'il impose le trahit déjà.
    if (fighting(hero.id) || u->acting || u->dashing || now() < u->busy_until) return no("Impossible en combat");
    return yes();
}

// Les deux appelants attendent la fin de tout geste : le dernier s'oublie ici, car il montre du doigt une technique du tableau remplacé.
void Realm::dress(Unit& u, const Stats& stats) {
    const double ratio = u.hp / u.hp_max;
    u.action = Action();
    u.stats = stats;
    u.hp_max = stats.hp;
    u.hp = u.alive ? std::max(1.0, stats.hp * ratio) : 0;
    u.power = stats.power;
    u.gauge = std::min(u.gauge, stats.gauge_max);
}

// Vérifie la construction, paie, puis change les valeurs du combattant. Rien ne bouge si une règle refuse.
Reply Realm::refit(Hero& hero, const Build& next, const std::vector<Transfer>& moves, const char* what) {
    if (Reply r = idle(hero); !r.ok) return r;
    Stats stats;
    std::string error;
    if (!figure(*hero.record, next, stats, error)) return no(error);
    if (!ledger.apply(moves, error)) return no(error);
    Unit* u = fight_.find(bodies_[hero.id].uid);
    if (next.class_id != u->stats.key) {
        // Rien de l'ancienne école ne passe à la nouvelle : ni jauge, ni bouclier, ni invocation, ni bienfait qu'on s'est donné.
        u->gauge = 0;
        u->shield = 0;
        u->statuses.erase(std::remove_if(u->statuses.begin(), u->statuses.end(), [&](const StatusRow& s) { return s.source == u->uid; }), u->statuses.end());
        dismiss(u->uid);
    }
    dress(*u, stats);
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
        if (next.gear[slot->second] == args[0]) return no("Cette pièce est déjà portée");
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
    if (out.ok) retell(r, story, error);
    return out;
}

Reply Realm::rank(Hero& hero, const std::vector<std::string>& args) {
    if (library.innate.count(args[0])) return no("Les techniques de voie n’ont pas de rang");
    Record& r = *hero.record;
    Build next = build(r);
    auto it = next.ranks.find(args[0]);
    const int rank = (it == next.ranks.end() ? 1 : it->second) + 1;
    if (rank > library.reference.rules.rank_max) return no("Rang maximal atteint");
    next.ranks[args[0]] = rank;
    return refit(hero, next, {{r.bag(), "", "", library.rank_gold[size_t(rank - 1)], "rank"}}, "rank");
}

Reply Realm::mutate(Hero& hero, const std::vector<std::string>& args) {
    if (library.innate.count(args[0])) return no("Les techniques de voie n’ont pas de mutation");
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

// ---------------------------------------------------------------- ceinture

// Se servir d'un objet demande son niveau : le serveur tient ce que l'écran du marché annonce avant l'achat.
Reply Realm::grown(const Record& r, const std::string& item) const {
    const int level = library.items.at(item).min_level;
    return r.level >= level ? yes("") : no("Il faut le niveau " + std::to_string(level) + " pour s’en servir");
}

Reply Realm::belt(Hero& hero, const std::vector<std::string>& args) {
    const bool remedy = args[0] == "remedy";
    if (!remedy && args[0] != "flask") return no("Emplacement inconnu");
    if (Reply r = idle(hero); !r.ok) return r;
    Record& r = *hero.record;
    const std::string item = args.size() > 1 ? args[1] : "";
    if (!item.empty()) {
        auto row = library.belt.remedy.find(item);
        if (row == library.belt.remedy.end() || row->second != remedy) return no("Cela ne va pas là");
        if (Reply small = grown(r, item); !small.ok) return small;
        if (item != library.potion && !ledger.count(r.bag(), item)) return no("Tu n’en as pas");
    }
    (remedy ? r.remedy : r.flask) = item == library.potion ? "" : item;
    ++r.revision;
    return yes("belt");
}

// Une seule garde à la fois : la nouvelle remplace l'ancienne, comme dans tools/estate/belt.py.
Reply Realm::drink(Hero& hero, const std::vector<std::string>& args) {
    auto ward = library.belt.wards.find(args[0]);
    if (ward == library.belt.wards.end()) return no("Cela ne s’utilise pas ainsi");
    Record& r = *hero.record;
    if (Reply small = grown(r, args[0]); !small.ok) return small;
    if (!ledger.count(r.bag(), args[0])) return no("Tu n’en as pas");
    const std::string before = r.ward;
    const double until = r.ward_until;
    r.ward = ward->second;
    r.ward_until = epoch + now() + library.belt.ward_s;
    Reply out = refit(hero, build(r), {{r.bag(), "", args[0], 1, "drink"}}, "drink");
    if (!out.ok) {
        r.ward = before;
        r.ward_until = until;
    }
    return out;
}

Reply Realm::rise(Hero& hero, const std::vector<std::string>&) {
    const Unit* u = unit(hero.id);
    if (!u || u->alive) return no("Tu es déjà debout");
    if (hero.fell < 0 || now() - hero.fell < rules_.rise_wait) return no("Encore un instant");  // tombé dans ce pas : pas encore constaté
    rise(hero);
    return yes("rise");
}

Reply Realm::close(Hero& hero, const std::vector<std::string>&) {
    close(hero);
    return yes("close");
}

}  // namespace aelyra
