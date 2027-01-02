// La vraie carte d'Oréa tenue par le vrai serveur de zone : le terrain où les corps marchent, les bêtes que la carte pose, et des joueurs
// artificiels. Banc commun des essais de la nuit ; le jeu, lui, mène les corps avec le moteur.
#pragma once
#include <algorithm>
#include <chrono>

#include "world/export.h"
#include "zone/table_test.h"
#include "zone/wilds.h"

namespace aw = aelyra::world;

constexpr double kDt = .05;
constexpr int64_t kToday = 1249000;                                // une nuit de janvier 2027, comptée depuis 1970
inline double flat(const Spot& a, const Spot& b) { return std::hypot(a.x - b.x, a.y - b.y); }
inline double stopwatch() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

// ---------------------------------------------------------------- le terrain

// Le sol et les murs, mesurés comme pour les chemins de la carte (World::stumbles) : même corps, même marche, même chute.
class Ground {
public:
    explicit Ground(const aw::World& w) : world(w), walls(w.solids()), decks(w.floors()), wet(w.recipe.tide_low + .05), wall_at(kTiles * kTiles), deck_at(kTiles * kTiles) {
        for (size_t i = 0; i < walls.size(); ++i) file(wall_at, int(i), walls[i].p, (walls[i].w > 0 ? .5 * std::hypot(walls[i].w, walls[i].d) : walls[i].r) + 1);
        for (size_t i = 0; i < decks.size(); ++i) file(deck_at, int(i), decks[i].p, .5 * std::hypot(decks[i].w, decks[i].d) + 1);
    }
    // Ce que touchent des pieds posés à `feet` : le sol, ou le plancher le plus haut qu'une marche atteint.
    double floor(double x, double y, double feet) const {
        double z = world.height(x, y);
        for (int id : deck_at[tile(x, y)]) {
            const aw::Floor& f = decks[size_t(id)];
            const double c = std::cos(f.yaw), s = std::sin(f.yaw), dx = x - f.p.x, dy = y - f.p.y, u = dx * c + dy * s, v = dy * c - dx * s;
            const double top = f.z0 + (f.z1 - f.z0) * (u / f.w + .5);
            if (std::fabs(u) <= f.w / 2 && std::fabs(v) <= f.d / 2 && top > z && top < feet + kStep) z = top;
        }
        return z;
    }
    bool fits(double x, double y, double z) const {
        for (int id : wall_at[tile(x, y)]) { const aw::Solid& w = walls[size_t(id)]; if (w.z0 < z + 1.6 && w.z1 > z + .5 && gap_to(w, {x, y}) < kBody) return false; }
        return true;
    }
    // L'endroit le plus proche où un corps tient debout.
    Spot stand(const Spot& want) const {
        for (double r = 0; r <= 8; r += .8) for (int k = 0; k < (r > 0 ? 12 : 1); ++k) {
            const double x = want.x + r * std::cos(k * .5236), y = want.y + r * std::sin(k * .5236), z = floor(x, y, want.z + 1);
            if (z > wet && std::fabs(z - want.z) < 4 && fits(x, y, z)) return {x, y, z};
        }
        return {want.x, want.y, floor(want.x, want.y, want.z + 1)};
    }
    // Avance de `len`. Devant un mur, une marche trop haute, un vide ou l'eau, glisse de biais, d'abord du côté où il glissait déjà.
    Spot stride(const Spot& at, double dx, double dy, double len, int& lean) const {
        const bool free = fits(at.x, at.y, at.z);
        for (int k = 0; k < 13; ++k) {
            const double turn = .26 * ((k + 1) / 2) * (k % 2 ? lean : -lean), c = std::cos(turn), s = std::sin(turn), ux = dx * c - dy * s, uy = dx * s + dy * c;
            const double look = std::max(len, .5), x = at.x + ux * look, y = at.y + uy * look, ahead = floor(x, y, at.z);
            if (ahead < wet || ahead - at.z >= kStep || at.z - ahead >= kDrop || (free && !fits(x, y, ahead))) continue;
            Spot to{at.x + ux * len, at.y + uy * len, 0};
            to.z = floor(to.x, to.y, at.z);
            if (free && !fits(to.x, to.y, to.z)) continue;
            if (k && k % 2 == 0) lean = -lean;
            return to;
        }
        return at;
    }
    // D'une épaule à l'autre, rien de solide.
    bool clear(const Spot& a, const Spot& b) const {
        const double far = flat(a, b);
        const int n = std::max(1, int(far / .8));
        for (int k = 1; k < n; ++k) {
            const double f = double(k) / n, x = a.x + (b.x - a.x) * f, y = a.y + (b.y - a.y) * f, z = a.z + (b.z - a.z) * f + 1.3;
            if (world.height(x, y) > z) return false;
            for (int id : wall_at[tile(x, y)]) { const aw::Solid& w = walls[size_t(id)]; if (w.z0 < z && w.z1 > z && gap_to(w, {x, y}) <= 0) return false; }
        }
        return true;
    }
    const aw::World& world;

private:
    static constexpr int kTiles = 127;
    static constexpr double kBody = .42, kStep = .62, kDrop = 1.3;
    static size_t tile(double x, double y) { const auto at = [](double v) { return size_t(std::max(0, std::min(kTiles - 1, int((v + 2016) / 32)))); }; return at(y) * kTiles + at(x); }
    void file(std::vector<std::vector<int>>& map, int id, aw::V2 p, double r) {
        for (double y = p.y - r; y < p.y + r + 32; y += 32) for (double x = p.x - r; x < p.x + r + 32; x += 32) {
            std::vector<int>& t = map[tile(std::min(x, p.x + r), std::min(y, p.y + r))];
            if (t.empty() || t.back() != id) t.push_back(id);
        }
    }
    std::vector<aw::Solid> walls;
    std::vector<aw::Floor> decks;
    double wet;
    std::vector<std::vector<int>> wall_at, deck_at;
};

// Un chemin que l'on suit à l'allure qu'on veut.
struct Line {
    std::vector<Spot> pts;
    std::vector<double> at;
    explicit Line(const std::vector<aw::V3>& from, bool back = false) {
        for (auto& p : from) pts.push_back({p.x, p.y, p.z});
        if (back) std::reverse(pts.begin(), pts.end());
        for (size_t i = 0; i < pts.size(); ++i) at.push_back(i ? at.back() + flat(pts[i - 1], pts[i]) : 0);
    }
    double length() const { return at.back(); }
    Spot on(double s) const {
        s = std::max(0.0, std::min(length(), s));
        size_t i = size_t(std::upper_bound(at.begin(), at.end(), s) - at.begin());
        i = std::min(std::max<size_t>(i, 1), at.size() - 1);
        const double f = at[i] > at[i - 1] ? (s - at[i - 1]) / (at[i] - at[i - 1]) : 0;
        const Spot &a = pts[i - 1], &b = pts[i];
        return {a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f, a.z + (b.z - a.z) * f};
    }
};

// ---------------------------------------------------------------- la scène

struct Orea {
    aw::World world;
    Library lib;
    Json map, heroes;
    std::vector<Camp> wilds;                                       // les camps et les meutes, tels que le serveur les lit

    life::Ms hour(int64_t night, double h) const { return night * life::kDay + life::Ms((h < 12 ? h + 24 : h) * life::kHour); }
    const aw::Zone* zone(const Spot& p) const { return world.zone_of(p.x, p.y); }
    bool safe(const Spot& p) const { const aw::Zone* z = zone(p); return z && z->risk == aw::Risk::Safe; }
    bool build(const std::string& cls, int level, Stats& out, std::string& error) const {
        const Json& row = heroes[cls][std::to_string(level)];
        if (row.kind != Json::Object) { error = "pas de joueur prêt : " + cls + ", niveau " + std::to_string(level); return false; }
        Build b;
        b.class_id = cls;
        b.voie = row["voie"].str();
        b.level = level;
        for (auto& g : row["gear"].fields) b.gear[g.first] = g.second.str();
        for (auto& r : row["ranks"].fields) b.ranks[r.first] = int(r.second.num());
        for (auto& m : row["mutations"].fields) b.mutations[m.first] = m.second.str();
        return lib.reference.character(b, out, error);
    }
};

// La zone, ses bêtes menées sur le vrai terrain, et ce qui doit rester vrai à chaque pas.
struct Stage : Table {
    const Orea& orea;
    const Ground& ground;
    std::map<Id, int> lean;
    std::vector<char> prowls;                                      // par camp, dans l'ordre où ils sont posés
    size_t told = 0;                                               // notes déjà lues
    double host_s = 0;

    static Host eyes(const Ground& g) {
        Host h;
        h.drives = true;
        h.clear = [&g](const Spot& a, const Spot& b) { return g.clear(a, b); };
        h.ground = [&g](const Spot& p) { return g.stand(p); };
        h.floor = [&g](const Spot& p) { return g.floor(p.x, p.y, p.z); };
        return h;
    }
    Stage(const Orea& o, const Ground& g, life::Ms from, uint32_t seed = 5) : Table(o.lib, seed, eyes(g), nullptr), orea(o), ground(g) {
        realm.epoch = double(from) / 1000;
        for (auto& c : o.wilds) { put(*this, c); prowls.push_back(c.prowls()); }
    }
    bool of_pack(Id id) const { const Beast* b = realm.beast(id); return b && b->camp >= 0 && prowls[size_t(b->camp)]; }
    const std::string& key(Id id) const { static const std::string none; const Beast* b = realm.beast(id); return b && b->camp >= 0 ? orea.wilds[size_t(b->camp)].key : none; }
    // La bête debout la plus proche de ce camp ou de cette meute ; zéro s'il n'en reste pas.
    Id closest(const std::string& camp, const Spot& from) const {
        Id best = 0;
        for (auto& b : realm.bodies()) {
            const Beast* beast = realm.beast(b.first);
            if (beast && beast->life != Life::Down && key(b.first) == camp && (!best || flat(from, b.second.at) < flat(from, realm.body(best)->at))) best = b.first;
        }
        return best;
    }

    // Mène un corps comme le fait le jeu : la zone dit vers où et à quelle allure, le terrain décide du reste.
    void carry(const Body& b, const Unit* u, double dx, double dy, double len, double look_x, double look_y) {
        int& side = lean[b.id];
        if (!side) side = b.id % 2 ? 1 : -1;
        const double n = std::hypot(dx, dy);
        const Spot to = len > 0 && n > 1e-9 ? ground.stride(b.at, dx / n, dy / n, len, side) : b.at;
        const double vx = (to.x - b.at.x) / kDt, vy = (to.y - b.at.y) / kDt;
        if (u && u->acting) { look_x = u->action.dx; look_y = u->action.dy; }
        else if (look_x == 0 && look_y == 0) { look_x = vx; look_y = vy; }
        realm.steer(b.id, to, look_x, look_y, vx, vy);
    }
    void lead() {
        for (auto& row : realm.bodies()) {
            const Body& b = row.second;
            if (b.kin == Kin::Hero) continue;
            const Unit* u = realm.unit(b.id);
            const Beast* beast = realm.beast(b.id);
            if (beast && beast->life == Life::Returning) {
                const double left = flat(b.at, beast->home);
                carry(b, nullptr, beast->home.x - b.at.x, beast->home.y - b.at.y, std::min(left, realm.pace(b.id) * kDt), 0, 0);
            } else if (u && u->alive) {
                if (u->dashing) carry(b, u, u->dash_x, u->dash_y, std::hypot(u->dash_x, u->dash_y) * kDt, 0, 0);
                else if (u->wx != 0 || u->wy != 0) carry(b, u, u->wx, u->wy, realm.pace(b.id) * kDt, 0, 0);
                else if (const Body* prey = u->focus ? realm.body(realm.id_of(u->focus)) : nullptr) carry(b, u, 0, 0, 0, prey->at.x - b.at.x, prey->at.y - b.at.y);
            }
        }
    }
    // `cost` : ce que prend le pas du serveur, seul, sans les vérifications du banc d'essai.
    void play(std::vector<double>* cost = nullptr) {
        const double start = stopwatch();
        lead();
        host_s += stopwatch() - start;
        if (cost) {
            const double before = stopwatch();
            realm.step();
            cost->push_back(1000 * (stopwatch() - before));
            for (auto& n : realm.notes) seen.push_back(n);
            realm.notes.clear();
        } else {
            turn();
        }
        for (; told < seen.size(); ++told) {
            const Note& n = seen[told];
            if (n.kind != "appear" || !of_pack(n.who)) continue;
            for (auto& b : realm.bodies()) check(b.second.kin != Kin::Hero || flat(b.second.at, n.at) > orea.lib.nights.shy - 1, "une bête de nuit surgit à " + std::to_string(flat(b.second.at, n.at)) + " m de quelqu'un");
        }
        if (std::llround(realm.now() / kDt) % 20) return;
        for (auto& row : realm.bodies()) {
            const Body& b = row.second;
            if (b.kin != Kin::Beast) continue;
            check(!orea.safe(b.at), key(b.id) + " entre dans un lieu sûr");
            check(std::isfinite(b.at.x) && std::isfinite(b.at.y) && std::isfinite(b.at.z), "position perdue");
        }
    }
    // Quelqu'un qui regarde sans être là : son corps tient le monde éveillé autour de lui, mais rien ne le voit ni ne le touche.
    Id ghost(const std::string& name, const Spot& at) {
        const Id id = join(name.c_str(), "axe", "Kwang", at, true);
        raw(*this, id).alive = false;
        raw(*this, id).hp = 0;
        return id;
    }
};

// ---------------------------------------------------------------- des joueurs moyens

// Un groupe qui se bat dans l'esprit de tools/combat/bots.py : chacun lit une part des attaques annoncées, pare ou esquive, boit quand il le
// faut, soigne les siens, et enchaîne ses gestes dans le même ordre. Personne ne triche : tout passe par les demandes d'un vrai joueur.
struct Party {
    struct Fighter {
        Id id = 0;
        std::string cls;
        double ready = 0, dx = 0, dy = 0;                          // prochain choix, et où il veut aller
        std::map<std::pair<Id, long long>, bool> read = {};        // attaques déjà jugées : vue à temps, ou non
    };
    Stage& t;
    std::vector<Fighter> all;
    Rng dice;
    double skill;
    bool engaged = false;
    Spot field;                                                    // là où le combat a commencé

    Party(Stage& stage, const std::string& name, const std::vector<std::string>& classes, int level, const Spot& at, uint32_t seed, double adroit = .75) : t(stage), dice(seed), skill(adroit) {
        for (size_t i = 0; i < classes.size(); ++i) {
            const std::string key = name + "_" + std::to_string(i);
            const Id id = t.join(key.c_str(), classes[i].c_str(), "Kwang", t.ground.stand({at.x + 1.2 * double(i), at.y, at.z}), true, level);
            Stats stats;
            std::string error;
            check(t.orea.build(classes[i], level, stats, error), error);
            Unit& u = raw(t, id);
            u.stats = stats;
            u.hp = u.hp_max = stats.hp;
            u.power = stats.power;
            give(t, key.c_str(), t.realm.library.potion, 1);
            u.potions = 1;
            all.push_back({id, classes[i], 0, 0, 0});
        }
    }
    const Unit* unit(const Fighter& f) const { return t.realm.unit(f.id); }
    const Spot& at(const Fighter& f) const { return t.realm.body(f.id)->at; }
    bool stands(const Fighter& f) const { const Unit* u = unit(f); return u && u->alive; }
    size_t standing() const { return size_t(std::count_if(all.begin(), all.end(), [&](auto& f) { return stands(f); })); }
    double health() const { double low = 1; for (auto& f : all) if (stands(f)) low = std::min(low, unit(f)->hp / unit(f)->hp_max); return low; }
    Spot middle() const {
        Spot sum;
        const double n = double(std::max<size_t>(1, standing()));
        for (auto& f : all) if (stands(f)) { const Spot& p = at(f); sum = {sum.x + p.x / n, sum.y + p.y / n, sum.z + p.z / n}; }
        return sum;
    }
    // Qui en a après nous, tout de suite.
    std::vector<Id> foes() const {
        std::vector<Id> out;
        for (auto& b : t.realm.bodies()) {
            const Unit* u = b.second.kin == Kin::Beast ? t.realm.unit(b.first) : nullptr;
            if (!u || !u->alive || u->threat.empty()) continue;
            for (auto& f : all) if (const Unit* me = unit(f); me && u->threat.count(me->uid)) { out.push_back(b.first); break; }
        }
        return out;
    }

    // Personne à combattre : chacun va vers ce point, à son allure. Vrai quand tous y sont.
    bool walk(const Spot& goal, double close) {
        bool there = true;
        engaged = false;
        for (auto& f : all) if (stands(f)) {
            const double left = flat(goal, at(f));
            there = there && left <= close;
            t.carry(*t.realm.body(f.id), unit(f), goal.x - at(f).x, goal.y - at(f).y, left > close ? std::min(left, t.realm.pace(f.id) * kDt) : 0, 0, 0);
        }
        return there;
    }
    // Un pas de combat : les choix, puis les corps.
    void fight(const std::vector<Id>& foes) {
        if (!engaged) { engaged = true; field = middle(); }
        for (auto& f : all) {
            const Unit* me = unit(f);
            if (!me || !me->alive) continue;
            if (t.realm.now() >= f.ready) {
                f.ready = t.realm.now() + .1 + .15 * (1 - skill);
                choose(f, *me, foes);
            }
            move(f, foes);
        }
    }
    // Courir vers ce point sans plus frapper : esquiver ce qui arrive, et boire quand la vie baisse.
    void run(const Spot& goal, const std::vector<Id>& foes) {
        engaged = false;
        for (auto& f : all) if (stands(f)) {
            const Unit* me = unit(f);
            if (t.realm.now() >= f.ready) {
                f.ready = t.realm.now() + .1 + .15 * (1 - skill);
                if (!defend(f, *me, foes) && me->hp < .4 * me->hp_max) t.realm.potion(f.id);
            }
            const Body& b = *t.realm.body(f.id);
            const double left = flat(goal, b.at);
            if (me->dashing) t.carry(b, me, me->dash_x, me->dash_y, std::hypot(me->dash_x, me->dash_y) * kDt, 0, 0);
            else t.carry(b, me, goal.x - b.at.x, goal.y - b.at.y, left > .6 ? std::min(left, t.realm.pace(f.id) * kDt) : 0, 0, 0);
        }
    }
    void move(Fighter& f, const std::vector<Id>& foes) {
        const Unit* me = unit(f);
        const Body& b = *t.realm.body(f.id);
        const Body* prey = foes.empty() ? nullptr : t.realm.body(target(f, foes));
        const double lx = prey ? prey->at.x - b.at.x : 0, ly = prey ? prey->at.y - b.at.y : 0;
        if (me->dashing) t.carry(b, me, me->dash_x, me->dash_y, std::hypot(me->dash_x, me->dash_y) * kDt, lx, ly);
        else t.carry(b, me, f.dx, f.dy, std::hypot(f.dx, f.dy) > 0 ? t.realm.pace(f.id) * kDt : 0, lx, ly);
    }

private:
    Id target(const Fighter& f, const std::vector<Id>& foes) const {
        Id best = 0;
        double worth = 1e18;
        for (Id id : foes) if (const Unit* u = t.realm.unit(id)) {
            const double cost = u->hp + 25 * flat(at(f), t.realm.body(id)->at);
            if (cost < worth) { worth = cost; best = id; }
        }
        return best;
    }
    bool use(const Fighter& f, const char* ability, Id goal = 0, const Spot* point = nullptr) { return t.realm.cast(f.id, ability, goal, point).ok; }
    static bool aimed(const Unit& foe, const Unit& me) {
        const Ability& ab = *foe.action.ability;
        const double dx = me.x - foe.x, dy = me.y - foe.y, d = std::hypot(dx, dy), edge = d - me.stats.radius;
        const auto under = [&](double x, double y) { return std::hypot(me.x - x, me.y - y) <= ab.radius + me.stats.radius; };
        switch (ab.shape) {
            case Shape::Target: return foe.action.target == me.uid;
            case Shape::Around: return edge <= ab.radius;
            case Shape::Cone: case Shape::Line: return edge <= ab.range && dx * foe.action.dx + dy * foe.action.dy > .4 * d;
            case Shape::Circle: return foe.action.has_point && under(foe.action.px, foe.action.py);
            case Shape::CircleEach: for (auto& m : foe.action.marks) if (under(m.first, m.second)) return true; return false;
            default: return false;
        }
    }
    bool defend(Fighter& f, const Unit& me, const std::vector<Id>& foes) {
        static const std::map<std::string, const char*> kBreak = {{"blade", "ab_sword_5"}, {"axe", "ab_axe_5"}, {"staff", "ab_staff_5"}, {"necromancer", "ab_bell_5"}, {"bow", "ab_bow_5"}};
        const double now = t.realm.now();
        for (Id id : foes) {
            const Unit* foe = t.realm.unit(id);
            if (!foe || !foe->acting || !foe->action.ability) continue;
            const auto sign = std::make_pair(id, std::llround(foe->action.start * 1000));
            if (!f.read.count(sign)) f.read[sign] = dice.next() < skill * (1 - std::min(.35, .035 * double(foes.size() + all.size() - 2)));
            if (!f.read[sign]) continue;
            if (foe->action.ability->interruptible && now - foe->action.start >= .2 && use(f, kBreak.at(f.cls), id)) return true;
            if (foe->action.end - now > .3 || !aimed(*foe, me)) continue;
            const Spot from = t.realm.body(id)->at;
            if (f.cls == "blade" && use(f, "ab_sword_3", 0, &from)) return true;
            const double d = std::max(1e-6, std::hypot(me.x - foe->x, me.y - foe->y)), side = dice.next() < .5 ? 1 : -1;
            if (t.realm.dodge(f.id, -side * (me.y - foe->y) / d, side * (me.x - foe->x) / d).ok) return true;
        }
        return false;
    }
    bool mend(Fighter& f, const Unit& me, const std::vector<Id>& foes) {
        const double life = me.hp / me.hp_max;
        const auto close_by = [&](double r) { for (Id id : foes) if (flat(at(f), t.realm.body(id)->at) < r) return true; return false; };
        if (life < .4 && (t.realm.potion(f.id).ok || use(f, "ab_voie_kwang_x") || (f.cls == "axe" && (use(f, "ab_axe_7") || use(f, "ab_axe_3"))))) return true;
        if (f.cls == "blade") return close_by(7) && use(f, "ab_sword_7");
        if (f.cls == "axe") return life < .75 && use(f, "ab_axe_3");
        if (f.cls == "bow") return life < .9 && me.shield <= 0 && use(f, "ab_bow_4");
        if (f.cls != "staff") return false;
        const Fighter* low = &f;
        int hurt = 0;
        for (auto& o : all) {
            const Unit* u = unit(o);
            if (!u) continue;
            if (!u->alive) { if (use(f, "ab_staff_8", o.id)) return true; continue; }
            hurt += u->hp < .75 * u->hp_max;
            if (u->hp / u->hp_max < unit(*low)->hp / unit(*low)->hp_max) low = &o;
        }
        const double ratio = unit(*low)->hp / unit(*low)->hp_max;
        return (hurt > 1 && use(f, "ab_staff_7")) || (ratio < .7 && use(f, "ab_staff_2", low->id)) || (ratio < .85 && unit(*low)->shield <= 0 && use(f, "ab_staff_3", low->id)) ||
               (ratio < .5 && me.gauge >= 5 && use(f, "ab_staff_8", low->id));
    }
    void choose(Fighter& f, const Unit& me, const std::vector<Id>& foes) {
        static const std::map<std::string, std::vector<const char*>> kOrder = {
            {"blade", {"ab_sword_8", "ab_sword_2", "ab_voie_kwang_l", "ab_sword_4", "ab_sword_6", "ab_sword_1"}},
            {"axe", {"ab_axe_8", "ab_axe_2", "ab_voie_kwang_l", "ab_axe_4", "ab_axe_6", "ab_axe_1"}},
            {"staff", {"ab_voie_voyageur_l", "ab_staff_6", "ab_staff_1"}},
            {"necromancer", {"ab_bell_3", "ab_bell_8", "ab_bell_2", "ab_voie_yin_l", "ab_bell_7", "ab_bell_6", "ab_bell_1"}},
            {"bow", {"ab_bow_8", "ab_bow_6", "ab_voie_yin_l", "ab_bow_7", "ab_bow_2", "ab_bow_3", "ab_bow_1"}}};
        f.dx = f.dy = 0;
        if (foes.empty() || defend(f, me, foes) || mend(f, me, foes)) return;
        const Id prey = target(f, foes);
        const Unit* foe = t.realm.unit(prey);
        if (!foe) return;
        const double dx = foe->x - me.x, dy = foe->y - me.y, d = std::max(1e-6, std::hypot(dx, dy));
        if (f.cls == "blade" || f.cls == "axe") {
            if (d > me.stats.radius + foe->stats.radius + .9) { f.dx = dx / d; f.dy = dy / d; }
        } else {
            double nearest = 1e9, ax = 0, ay = 0;
            for (Id id : foes) { const Spot& p = t.realm.body(id)->at; const double r = flat(at(f), p); if (r < nearest) { nearest = r; ax = at(f).x - p.x; ay = at(f).y - p.y; } }
            if (nearest < 4 && !me.acting) {
                // Il recule sans quitter le lieu du combat : une bête menée trop loin de son chemin rentre, et tout est à refaire.
                const double out = flat(at(f), field), pull = out > 10 ? std::min(2.0, (out - 10) / 4) : 0, n = std::max(1e-6, nearest);
                f.dx = ax / n + pull * (field.x - at(f).x) / std::max(1e-6, out);
                f.dy = ay / n + pull * (field.y - at(f).y) / std::max(1e-6, out);
            } else if (d > 9.5) { f.dx = dx / d; f.dy = dy / d; }
        }
        int echoes = 0;
        for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Summon) if (const Unit* u = t.realm.unit(b.first)) echoes += u->owner == me.uid;
        for (const char* id : kOrder.at(f.cls)) {
            const Ability* ab = me.stats.ability(id);
            const std::string name = id;
            if (!ab || (name == "ab_bell_7" && echoes < 2) || (name == "ab_bell_3" && me.gauge < 5 && echoes >= 2) || (name == "ab_bell_2" && foe->has(St::Rot)) || (name == "ab_bell_8" && d > 5)) continue;
            if (ab->shape != Shape::Self && d - foe->stats.radius > (ab->shape == Shape::Around ? ab->radius : ab->range)) continue;
            if (use(f, id, ab->shape == Shape::Self ? 0 : prey)) return;
        }
    }
};
