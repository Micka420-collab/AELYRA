// Pont entre le moteur C++ et la page de l'arène (WebAssembly).
//
// Un seul combat à la fois, dans le navigateur de la personne : cet état global
// n'existe que pour la démonstration. Un serveur de jeu crée un Combat par
// instance et vérifie à qui appartient chaque unité avant de transmettre.
#include <cmath>
#include <cstdlib>
#include <cstring>

#include "../combat/combat.h"
#include "../combat/talents.h"

using namespace aelyra;

namespace {

std::map<std::string, std::string> tables;
Reference ref;
std::unique_ptr<Combat> fight;
std::string text, out;

const char* kShape[] = {"target", "self", "ally", "everyone", "cone", "line", "circle", "around", "allies_around", "circle_each", "share", "brunt", "farthest"};
static_assert(int(Shape::Farthest) + 1 == int(sizeof kShape / sizeof *kShape), "une forme sans nom");
const char* kRole[] = {"player", "creature", "summon"};
const char* kStatus[] = {"slow", "root", "stun", "bleed", "rot", "burn", "weaken", "vulnerable", "fracture", "guard", "invulnerable", "airborne", "haste", "speed", "regen", "taunt", "lifesteal", "empower", "none"};

void num(double v) {
    if (!std::isfinite(v)) v = 0;
    long long n = std::llround(v * 1000);
    if (n < 0) { out += '-'; n = -n; }
    out += std::to_string(n / 1000);
    if (n % 1000) {
        std::string f = std::to_string(1000 + n % 1000);
        f[0] = '.';
        out += f;
    }
}
void str(const std::string& s) {
    out += '"';
    for (char ch : s) {
        if (ch == '"' || ch == '\\') out += '\\';
        if (static_cast<unsigned char>(ch) >= 0x20) out += ch;
    }
    out += '"';
}
void key(const char* k) {
    if (out.back() != '{') out += ',';
    str(k);
    out += ':';
}
void field(const char* k, double v) { key(k); num(v); }
void field(const char* k, const std::string& v) { key(k); str(v); }
void sep(char open) { if (out.back() != open) out += ','; }

void ability(const Ability& a) {
    out += '{';
    field("id", a.id); field("name", a.name); field("shape", std::string(kShape[int(a.shape)]));
    field("range", a.range); field("radius", a.radius); field("width", a.width); field("cos", a.cos_half);
    field("cast", a.cast); field("cost", a.cost); field("cooldown", a.cooldown); field("power", a.power);
    field("gauge", a.gauge_cost); field("interruptible", a.interruptible);
    out += '}';
}

bool read_build(const char* json, int n, Build& b) {
    Json j;
    if (!JsonReader::parse(std::string(json, size_t(n)), j)) { text = "Demande illisible"; return false; }
    b.class_id = j["class_id"].str();
    b.voie = j["voie"].str();
    b.level = int(j["level"].num());
    for (auto& g : j["gear"].fields) b.gear[g.first] = g.second.str();
    for (auto& r : j["ranks"].fields) b.ranks[r.first] = int(r.second.num());
    for (auto& m : j["mutations"].fields) b.mutations[m.first] = m.second.str();
    b.talents = j["talents"].str();
    return true;
}

}  // namespace

extern "C" {

char* aw_alloc(int n) { return static_cast<char*>(std::malloc(size_t(n > 0 ? n : 1))); }
void aw_free(char* p) { std::free(p); }
const char* aw_text() { return text.c_str(); }

void aw_table(const char* name, int n, const char* data, int size) { tables[std::string(name, size_t(n))].assign(data, size_t(size)); }
int aw_load() { return ref.load(tables, text); }
void aw_begin(uint32_t seed, double arena) { fight = std::make_unique<Combat>(ref, seed, arena); }

int aw_player(const char* json, int n, double x, double y) {
    Build b;
    Stats s;
    return fight && read_build(json, n, b) && ref.character(b, s, text) ? fight->add_player(s, x, y).uid : 0;
}

// La fiche d'un personnage, sans combat. Vide quand les règles refusent : aw_text dit alors pourquoi.
const char* aw_sheet(const char* json, int n) {
    Build b;
    Stats s;
    out.clear();
    if (!read_build(json, n, b) || !ref.character(b, s, text)) return out.c_str();
    const Woven none, &woven = s.talents ? *s.talents : none;
    out = "{";
    field("hp", s.hp); field("power", s.power); field("speed", s.speed); field("armor", s.armor); field("endurance", s.endurance_max);
    field("crit", ref.rules.crit_chance + woven.stat(Stat::CritChance)); field("dodge", ref.rules.dodge_cost + woven.stat(Stat::DodgeCost));
    field("talents", Trame::tidy(b.talents));
    key("abilities"); out += '[';
    for (auto& a : s.abilities) { sep('['); ability(a); }
    out += "]}";
    return out.c_str();
}

int aw_creature(const char* json, int n, double x, double y) {
    Json j;
    if (!fight || !JsonReader::parse(std::string(json, size_t(n)), j)) { text = "Demande illisible"; return 0; }
    Stats s;
    if (!ref.creature(j["id"].str(), j.find("variant") ? j["variant"].str() : "base", int(j["level"].num()), j["hp_mult"].num(1), j["power_mult"].num(1), s, text)) return 0;
    return fight->add_creature(s, x, y).uid;
}

static int answer(const Result& r) { text = r.why; return r.ok; }
int aw_move(int uid, double x, double y) { return fight ? answer(fight->move(uid, x, y)) : 0; }
int aw_dodge(int uid, double x, double y) { return fight ? answer(fight->dodge(uid, x, y)) : 0; }
int aw_potion(int uid) { return fight ? answer(fight->potion(uid)) : 0; }
int aw_cast(int uid, const char* id, int n, int target, int aimed, double x, double y) {
    std::pair<double, double> p(x, y);
    return fight ? answer(fight->cast(uid, std::string(id, size_t(n)), target, aimed ? &p : nullptr)) : 0;
}
void aw_step() {
    if (!fight) return;
    fight->events.clear();
    fight->step();
}

const char* aw_abilities(int uid) {
    out = "[";
    if (Unit* u = fight ? fight->find(uid) : nullptr)
        for (auto& a : u->stats.abilities) { sep('['); ability(a); }
    out += ']';
    return out.c_str();
}

const char* aw_state() {
    if (!fight) return "{}";
    const double now = fight->now();
    out = "{";
    field("t", now); field("outcome", fight->outcome());
    key("units"); out += '[';
    for (auto& p : fight->units) {
        const Unit& u = *p;
        sep('['); out += '{';
        field("uid", u.uid); field("team", u.team); field("role", std::string(kRole[int(u.role)]));
        field("key", u.stats.key); field("name", u.stats.name); field("variant", u.stats.variant); field("level", u.stats.level);
        field("x", u.x); field("y", u.y); field("fx", u.fx); field("fy", u.fy); field("r", u.stats.radius);
        field("hp", u.hp); field("max", u.hp_max); field("end", u.endurance); field("emax", u.stats.endurance_max); field("dodge", fight->dodge_cost(u)); field("gauge", u.gauge); field("gmax", u.stats.gauge_max);
        field("shield", u.shield_until > now ? u.shield : 0); field("alive", u.alive); field("boss", u.stats.boss);
        field("poise", u.poise); field("poise_max", u.stats.poise_max); field("stagger", std::max(0.0, u.staggered_until - now));
        field("potions", u.potions); field("potion_cd", std::max(0.0, u.potion_ready - now)); field("owner", u.owner);
        field("dealt", u.dealt); field("healed", u.healed); field("taken", u.taken); field("dash", u.dashing);
        field("links", u.links); field("sings", u.stats.trait == "canon" && u.sung_at >= 0 && now >= u.hush_ready);
        key("st"); out += '[';
        for (auto& s : u.statuses) { sep('['); out += '['; str(kStatus[int(s.kind)]); out += ','; num(s.until - now); out += ']'; }
        out += ']';
        key("act");
        if (u.acting) {
            out += '{';
            field("start", u.action.start); field("end", u.action.end); field("target", u.action.target);
            field("px", u.action.px); field("py", u.action.py); field("dx", u.action.dx); field("dy", u.action.dy);
            key("ab"); ability(*u.action.ability);
            key("marks"); out += '[';
            for (auto& m : u.action.marks) { sep('['); out += '['; num(m.first); out += ','; num(m.second); out += ']'; }
            out += "]}";
        } else {
            out += "null";
        }
        if (u.role == Role::Player) {
            key("cd"); out += '{';
            for (auto& c : u.cooldowns) if (c.second > now) field(c.first.c_str(), c.second - now);
            out += '}';
            key("no"); out += '{';
            for (auto& a : u.stats.abilities) if (const char* why = u.alive ? fight->ready(u, a.id) : "tombé") field(a.id.c_str(), std::string(why));
            out += '}';
        }
        out += '}';
    }
    out += ']';
    key("zones"); out += '[';
    for (auto& z : fight->zones) {
        Unit* s = fight->find(z.source);
        sep('['); out += '{';
        field("x", z.x); field("y", z.y); field("r", z.effect.radius); field("left", z.until - now); field("team", s ? s->team : 0);
        out += '}';
    }
    out += ']';
    key("events"); out += '[';
    for (auto& e : fight->events) {
        sep('['); out += '{';
        field("k", e.kind); field("uid", e.uid); field("by", e.by); field("id", e.id); field("n", e.amount); field("abs", e.absorbed); field("f", e.flag);
        out += '}';
    }
    out += "]}";
    return out.c_str();
}

}  // extern "C"
