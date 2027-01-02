// Joue les effets : donne, pour un instant, la liste des couches, lampes, sons et secousses à montrer.
#include "effects.h"

#include <algorithm>
#include <cmath>

namespace aelyra {
namespace vfx {
namespace {

struct Vec { float x, y, z; };
Vec operator+(Vec a, Vec b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
Vec operator-(Vec a, Vec b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
Vec operator*(Vec a, float k) { return {a.x * k, a.y * k, a.z * k}; }
float dot(Vec a, Vec b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
Vec cross(Vec a, Vec b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
float length(Vec a) { return std::sqrt(dot(a, a)); }
Vec unit(Vec a, Vec fallback) { float n = length(a); return n > 1e-6f ? a * (1 / n) : fallback; }
Vec load(const float* p) { return {p[0], p[1], p[2]}; }
void store(Vec v, float* p) { p[0] = v.x; p[1] = v.y; p[2] = v.z; }

struct Quat { float x, y, z, w; };
Quat operator*(Quat a, Quat b) {
    return {a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x, a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z};
}
Vec turn(Quat q, Vec v) { Vec u = {q.x, q.y, q.z}, t = cross(u, v) * 2; return v + t * q.w + cross(u, t); }
Quat about(Vec axis, float angle) { float s = std::sin(angle / 2); return {axis.x * s, axis.y * s, axis.z * s, std::cos(angle / 2)}; }
// X le long de d, Z au plus près du haut.
Quat toward(Vec d) {
    Vec x = unit(d, {1, 0, 0}), y = unit(cross(std::fabs(x.z) > .9f ? Vec{0, 1, 0} : Vec{0, 0, 1}, x), {0, 1, 0}), z = cross(x, y);
    float t = x.x + y.y + z.z;
    if (t > 0) { float s = std::sqrt(t + 1) * 2; return {(y.z - z.y) / s, (z.x - x.z) / s, (x.y - y.x) / s, s / 4}; }
    if (x.x > y.y && x.x > z.z) { float s = std::sqrt(1 + x.x - y.y - z.z) * 2; return {s / 4, (y.x + x.y) / s, (z.x + x.z) / s, (y.z - z.y) / s}; }
    if (y.y > z.z) { float s = std::sqrt(1 + y.y - x.x - z.z) * 2; return {(y.x + x.y) / s, s / 4, (z.y + y.z) / s, (z.x - x.z) / s}; }
    float s = std::sqrt(1 + z.z - x.x - y.y) * 2;
    return {(z.x + x.z) / s, (z.y + y.z) / s, s / 4, (x.y - y.x) / s};
}

const Budget BUDGETS[5] = {{70, 0, .35f, 34}, {120, 2, .6f, 45}, {190, 4, 1, 60}, {280, 6, 1.25f, 75}, {420, 6, 1.6f, 120}};
const float ROLE_SCORE[] = {5000, 4000, 600, 420, 220, 90};
const float RELATION_SCORE[] = {300, 280, 0, 120};
const float FAR_STEP = 6, FAR_COST = 4;  // la distance compte par paliers : deux attaques voisines n'échangent pas leurs couches à chaque pas de l'œil
const size_t MAX_PLAYS = 512;     // ornements joués en même temps ; un danger passe toujours
const size_t MAX_DANGERS = 4096;
const float MAX_AGE = 30;         // aucune phase sans durée ne dépasse trente secondes
const double LATE = .15;          // un son plus en retard que cela ne part plus
const double FLASH_SAME = .05, FLASH_WINDOW = 1;
const size_t FLASH_MOST = 3, FLASH_OTHERS = 2;  // par seconde ; le troisième est gardé pour les coups que le joueur donne ou reçoit
const int SHOCK_STEPS = 300;      // l'image de choc est cherchée sur trois secondes, au centième

float clamp(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
template <size_t N> bool finite(const float (&v)[N]) { for (float x : v) if (!std::isfinite(x)) return false; return true; }
bool readable(const Anchors& a) {
    for (const auto& p : a.place) if (!finite(p)) return false;
    return finite(a.way) && finite(a.weapon);
}
bool readable(const Request& r) {
    const float v[] = {r.cast, r.radius, r.range, r.width, r.angle, r.power, r.size, r.target_size, r.duration};
    return std::isfinite(r.at) && finite(v) && r.element < ELEMENT_COUNT && r.relation <= REL_ENEMY && readable(r.anchors);
}
bool mine(const Request& r) { return r.relation == REL_SELF || r.relation == REL_ON_ME; }
bool stretched(const Request& r) { return (r.phase == PHASE_GESTURE || r.phase == PHASE_MARK) && r.effect->cast > 0 && r.cast > 0 && r.cast != r.effect->cast; }

// Temps des fiches : l'incantation est étirée ou raccourcie si le jeu en change la durée.
float sheet_time(const Request& r, double now) {
    const float t = static_cast<float>(now - r.at), cast = r.effect->cast;
    return !stretched(r) ? t : t < r.cast ? t * cast / r.cast : cast + (t - r.cast);
}
// Instant du jeu où tombe une seconde de la fiche.
double game_time(const Request& r, float t) {
    const float cast = r.effect->cast;
    return r.at + (!stretched(r) ? t : t < cast ? t * r.cast / cast : r.cast + (t - cast));
}

// Le temps du corps se fige un instant au contact, puis se rattrape : le coup paraît lourd.
float body_clock(float t, const std::vector<StopDef>& stops, bool hit) {
    if (hit) for (const StopDef& s : stops) {
        float x = t - s.at;
        if (x < 0) return t;
        if (x < s.hold) return s.at + x * .06f;
        if (x < s.hold + s.catch_up) { float u = (x - s.hold) / s.catch_up; return s.at + s.hold * .06f + (x - s.hold) + s.hold * .94f * u * u * (3 - 2 * u); }
    }
    return t;
}

// Valeurs que le lancement connaît déjà, les mêmes pour toutes les couches d'une attaque.
void known_values(const Request& r, float* v) {
    v[VAR_D] = r.effect->cast > 0 ? r.effect->cast : r.cast;
    v[VAR_R] = r.radius; v[VAR_L] = r.range; v[VAR_W] = r.width; v[VAR_ANG] = r.angle; v[VAR_P] = r.power; v[VAR_S] = r.size; v[VAR_SC] = r.target_size; v[VAR_V] = r.duration;
    Vec d = load(r.anchors.place[PLACE_TARGET_FEET]) - load(r.anchors.place[PLACE_GROUND]);
    d.z = 0;
    v[VAR_DIST] = length(d);
}
void draw_luck(float* v, uint32_t seed, int copy, int layer) {
    const float key = seed % 997 * .731f + copy * 7.13f + layer * 3.37f;
    v[VAR_H1] = hash01(key); v[VAR_H2] = hash01(key + 11.7f); v[VAR_H3] = hash01(key + 23.1f); v[VAR_H4] = hash01(key + 41.9f);
}

// Une attaque à l'instant demandé : ses valeurs, et la même façon de placer une couche, une lampe ou un son.
struct Moment {
    const FormulaBook& book;
    const Request& r;
    const Anchors& live;
    float v[VAR_COUNT] = {};
    Vec way;
    Quat way_turn;
    float cut_time;

    Moment(const FormulaBook& b, const Request& request, const Anchors& now, float t, float since_end, int quality) : book(b), r(request), live(now) {
        known_values(r, v);
        v[VAR_T] = t; v[VAR_F] = since_end; v[VAR_Q] = static_cast<float>(quality);
        way = unit({r.anchors.way[0], r.anchors.way[1], 0}, {1, 0, 0});
        way_turn = toward(way);
        cut_time = body_clock(r.phase == PHASE_GESTURE ? t : t + r.effect->cast, r.effect->phase[PHASE_GESTURE].stops, r.hit);
    }
    void cut(uint8_t k) {
        if (k >= r.effect->cuts.size()) return;
        const Cut& c = r.effect->cuts[k];
        v[VAR_CA] = c.angle; v[VAR_CO] = c.opening; v[VAR_CR] = c.radius; v[VAR_CC] = c.hollow; v[VAR_CT] = c.progress(cut_time);
    }
    void copy_of(const LayerDef& d, int layer, int copy) {
        v[VAR_N] = d.copies; v[VAR_I] = static_cast<float>(copy);
        draw_luck(v, r.seed, copy, layer);
        cut(d.spot.cut);
    }
    void alone() {  // lampes, sons, secousses et corps : une seule copie
        v[VAR_I] = 0; v[VAR_N] = 1; v[VAR_A] = 0; v[VAR_U] = 0;
        draw_luck(v, r.seed, 0, 0);
        cut(0);
    }
    // Endroit et orientation. flat : le repère sans le « tour » propre à la couche.
    void locate(const Spot& s, Vec& place, Quat& q, Quat& flat) const {
        const Anchors& a = s.live ? live : r.anchors;
        Vec base = load(a.place[s.place == PLACE_CUT ? static_cast<uint8_t>(PLACE_GROUND) : s.place]);
        if (s.has_mix) { Vec b = load(a.place[s.place2]); base = base + (b - base) * book.eval(s.mix, v); }
        Quat f = way_turn;
        if (s.frame == FRAME_WORLD) f = {0, 0, 0, 1};
        else if (s.frame == FRAME_WEAPON) f = {a.weapon[0], a.weapon[1], a.weapon[2], a.weapon[3]};
        else if (s.frame == FRAME_TOWARD) f = toward(load(a.place[s.toward]) - base);
        else if (s.frame == FRAME_UP) f = toward({way.x * .02f, way.y * .02f, 1});
        else if (s.frame == FRAME_CUT && s.cut < r.effect->cuts.size()) {
            const Cut& c = r.effect->cuts[s.cut];
            if (s.place == PLACE_CUT) base = base + turn(way_turn, load(c.centre) * r.size);
            f = way_turn * Quat{c.turn[0], c.turn[1], c.turn[2], c.turn[3]};
        }
        flat = f;
        Vec offset = {book.eval(s.offset[0], v), book.eval(s.offset[1], v), book.eval(s.offset[2], v)};
        place = base + turn(f, offset);
        if (s.grounded) place.z = a.place[s.place >= PLACE_TARGET && s.place <= PLACE_TARGET_HEAD ? PLACE_TARGET_FEET : s.place == PLACE_ZONE ? PLACE_ZONE : PLACE_GROUND][2] + offset.z;
        float yaw = book.eval(s.turn[0], v), pitch = book.eval(s.turn[1], v), roll = book.eval(s.turn[2], v);
        const float rad = 3.14159265f / 180;
        if (yaw != 0) f = f * about({0, 0, 1}, yaw * rad);
        if (pitch != 0) f = f * about({0, 1, 0}, pitch * rad);
        if (roll != 0) f = f * about({1, 0, 0}, roll * rad);
        q = f;
    }
    // Distance de l'attaque, et non de chaque couche : ses morceaux paraissent et disparaissent ensemble.
    float away(Vec eye) const {
        const bool spot = r.phase == PHASE_MARK || r.phase == PHASE_ZONE;
        const Anchors& a = r.phase == PHASE_GESTURE || r.phase == PHASE_STATE ? live : r.anchors;
        const uint8_t heart = spot ? PLACE_ZONE : r.phase == PHASE_HIT || r.phase == PHASE_STATE ? PLACE_TARGET_FEET : PLACE_GROUND;
        return std::max(length(load(a.place[heart]) - eye) - (spot ? r.radius : 0.f), 0.f);
    }
};

}  // namespace

const Budget& budget(int quality) { return BUDGETS[quality < 0 ? 0 : quality > 4 ? 4 : quality]; }

Scene::Scene(const Library& library) : library_(library) {
    plays_.reserve(64);
    pool_.reserve(1024);
    lamps_.reserve(64);
}

const Scene::Play* Scene::find(int id) const {
    for (const Play& p : plays_) if (p.id == id) return &p;
    return nullptr;
}

int flash_times(const FormulaBook& book, const Request& request, Flash* out) {
    const PhaseDef& def = request.effect->phase[request.phase];
    if (!def.flashes && !def.has_screen) return 0;
    float v[VAR_COUNT] = {};
    known_values(request, v);
    int n = 0, rank = 0;
    for (const LayerDef& d : def.layers) if (d.role == ROLE_FLASH) {
        v[VAR_N] = d.copies;
        for (int copy = 0; copy < d.copies && rank < MAX_FLASHES; ++copy, ++rank) {
            v[VAR_I] = static_cast<float>(copy);
            draw_luck(v, request.seed, copy, static_cast<int>(&d - def.layers.data()));
            if (book.eval(d.life, v) > 0) out[n++] = {game_time(request, book.eval(d.start, v)), rank};
        }
    }
    if (def.has_screen && mine(request) && !(def.shock.constant() && def.shock.value <= 0)) {  // chaque montée de l'image de choc est un éclat
        v[VAR_I] = 0; v[VAR_N] = 1;
        draw_luck(v, request.seed, 0, 0);
        bool on = false;
        for (int k = 0, found = 0; k < SHOCK_STEPS && found < 8; ++k) {
            v[VAR_T] = k * .01f;
            const bool now = book.eval(def.shock, v) > .02f;
            if (now && !on) { out[n++] = {game_time(request, v[VAR_T]), -1}; ++found; }
            on = now;
        }
    }
    std::sort(out, out + n, [](const Flash& a, const Flash& b) { return a.at != b.at ? a.at < b.at : a.rank < b.rank; });
    return n;
}

bool admit_flash(std::vector<double>& kept, double at, size_t most) {
    const auto where = std::lower_bound(kept.begin(), kept.end(), at);
    if (where != kept.end() && *where - at < FLASH_SAME) return true;
    if (where != kept.begin() && at - *(where - 1) < FLASH_SAME) return true;
    const size_t rank = static_cast<size_t>(where - kept.begin());
    for (size_t first = rank > most ? rank - most : 0; first <= rank && first + most <= kept.size(); ++first)  // « most » voisins et lui dans la même seconde ?
        if (std::max(kept[first + most - 1], at) - std::min(kept[first], at) < FLASH_WINDOW) return false;
    kept.insert(where, at);
    return true;
}

// Chaque éclat est compté, toutes attaques confondues. Un éclat de trop est presque éteint, avec les lampes qui l'accompagnent.
void Scene::plan_flashes(Play& p) {
    const Request& r = p.request;
    const PhaseDef& def = r.effect->phase[r.phase];
    Flash list[MAX_FLASHES + 8];
    const int n = flash_times(library_.book(), r, list);
    if (!n) return;
    flashes_.erase(std::remove_if(flashes_.begin(), flashes_.end(), [&](double f) { return f < now_ - 2 && f < r.at - 2; }), flashes_.end());
    if (flashes_.size() > 512) flashes_.erase(flashes_.begin(), flashes_.end() - 512);
    double refused[MAX_FLASHES + 8];
    int lost = 0;
    for (int k = 0; k < n; ++k) {
        if (admit_flash(flashes_, list[k].at, mine(r) ? FLASH_MOST : FLASH_OTHERS)) continue;
        refused[lost++] = list[k].at;
        if (list[k].rank < 0) p.shock_off = true;
        else p.dim[list[k].rank / 64] |= uint64_t{1} << list[k].rank % 64;
    }
    if (!lost) return;
    float v[VAR_COUNT] = {};
    known_values(r, v);
    v[VAR_N] = 1;
    draw_luck(v, r.seed, 0, 0);
    for (size_t k = 0; k < def.lights.size() && k < 32; ++k) {
        const double at = game_time(r, library_.book().eval(def.lights[k].start, v));
        for (int i = 0; i < lost; ++i) if (std::fabs(at - refused[i]) < .08) p.dark |= 1u << k;
    }
}

int Scene::play(const Request& request) {
    if (!request.effect || request.phase >= PHASE_COUNT || !request.effect->phase[request.phase].used || !readable(request)) return 0;
    auto vital = [](const Request& r) { return r.phase == PHASE_MARK || r.phase == PHASE_ZONE || r.effect->phase[r.phase].vital; };
    if (plays_.size() >= MAX_PLAYS) {  // le plus ancien ornement cède sa place, jamais un danger
        auto old = plays_.end();
        for (auto p = plays_.begin(); p != plays_.end(); ++p) if (!vital(p->request) && (old == plays_.end() || p->request.at < old->request.at)) old = p;
        if (old != plays_.end()) plays_.erase(old);
        else if (!vital(request) || plays_.size() >= MAX_DANGERS) return 0;
    }
    Play p = {};
    p.id = next_++;
    if (next_ < 0) next_ = 1;
    p.request = request;
    p.live = request.anchors;
    p.stopped = -1;
    p.heard = request.at - 1e-6;
    plan_flashes(p);
    plays_.push_back(p);
    return p.id;
}

void Scene::follow(int id, const Anchors& now) {  // un corps pas encore chargé rend des nombres illisibles : la dernière bonne place reste
    if (readable(now)) for (Play& p : plays_) if (p.id == id) p.live = now;
}
void Scene::hit(int id) { for (Play& p : plays_) if (p.id == id) p.request.hit = true; }
void Scene::stop(int id, double now) { if (std::isfinite(now)) for (Play& p : plays_) if (p.id == id && p.stopped < 0) p.stopped = std::max(now, p.request.at); }
void Scene::clear() { plays_.clear(); flashes_.clear(); }

float Scene::gesture_time(int id, double now) const {
    const Play* p = find(id);
    if (!p) return -1;
    float t = sheet_time(p->request, now);
    return body_clock(t, p->request.effect->phase[p->request.phase].stops, p->request.hit);
}

void Scene::collect(const Frame3& frame, const Settings& settings, Output& out) {
    out.layers.clear(); out.lights.clear(); out.sounds.clear(); out.bodies.clear();
    out.screen = Screen(); out.shake = Shake(); out.dropped = 0;
    pool_.clear(); lamps_.clear();
    if (!std::isfinite(frame.now) || !finite(frame.eye)) return;
    now_ = std::max(now_, frame.now);
    const Budget& limit = budget(settings.quality);
    const FormulaBook& book = library_.book();
    const Vec eye = load(frame.eye);
    float shock = 0;

    // 1. Ce qui vit à cet instant. Une couche n'est pas encore calculée : seulement son âge et sa force, de quoi la classer.
    for (size_t index = 0; index < plays_.size();) {
        Play& play = plays_[index];
        const Request& r = play.request;
        const PhaseDef& def = r.effect->phase[r.phase];
        const float t = sheet_time(r, frame.now);
        if (t < 0) { ++index; continue; }

        // Fin : demandée par le jeu, ou durée de la zone écoulée.
        float since_end = play.stopped >= 0 ? static_cast<float>(frame.now - play.stopped) : 0;
        if (r.duration > 0 && t > r.duration) since_end = std::max(since_end, t - r.duration);
        bool lasting = r.phase == PHASE_ZONE || r.phase == PHASE_STATE;
        if (since_end > def.fade + .02f || (!lasting && t > MAX_AGE)) { plays_.erase(plays_.begin() + index); continue; }
        const float leaving = 1 - ramp(0, def.fade, since_end);

        Moment m(book, r, play.live, t, since_end, settings.quality);
        float* v = m.v;
        const bool ally = r.relation == REL_ALLY;
        const float quiet = ally && settings.allies == 1 ? .55f : 1.f;
        const float away = m.away(eye), step = std::min(std::floor(away / FAR_STEP) * FAR_STEP, 150.f) * FAR_COST;
        float latest = 0;  // dernière seconde utile de la phase
        for (const StopDef& s : def.stops) latest = std::max(latest, s.at + s.hold + s.catch_up);  // l'horloge du corps sert jusqu'à la fin du rattrapage
        int flash = 0;
        for (size_t number = 0; number < def.layers.size(); ++number) {
            const LayerDef& d = def.layers[number];
            const int first_flash = flash;
            if (d.role == ROLE_FLASH) flash += d.copies;
            const bool hidden = d.quality > settings.quality || (ally && settings.allies == 2 && d.role > ROLE_USEFUL) || (ally && settings.allies == 1 && d.role > ROLE_SHAPE);
            const float reach = limit.far * (d.role == ROLE_SHAPE ? 1.f : d.role == ROLE_FLASH ? .8f : d.role == ROLE_DETAIL ? .45f : .3f);
            const float seen = d.role <= ROLE_USEFUL ? 1.f : 1 - ramp(reach * .85f, reach, away);  // s'efface avant de disparaître
            const bool heavy = library_.matters()[d.matter].dark || library_.shapes()[d.shape].solid;
            for (int copy = 0; copy < d.copies; ++copy) {
                m.copy_of(d, static_cast<int>(number), copy);
                const float start = book.eval(d.start, v), life = book.eval(d.life, v);
                latest = std::max(latest, start + life);
                const float age = t - start;
                if (age < 0 || life <= 0 || age >= life || hidden || seen <= 0) continue;
                v[VAR_A] = age;
                v[VAR_U] = age / life;
                float gain = book.eval(d.gain, v);
                const float opacity = book.eval(d.opacity, v) * leaving * quiet * seen;
                if (d.role == ROLE_FLASH) {
                    const int rank = first_flash + copy;
                    if (rank < MAX_FLASHES && play.dim[rank / 64] >> rank % 64 & 1) gain *= .2f;
                    if (settings.fewer_flashes) gain = std::min(gain * .35f, 3.f);
                }
                if (opacity <= .002f || (gain <= .002f && !heavy)) continue;
                pool_.push_back({ROLE_SCORE[d.role] + RELATION_SCORE[r.relation] - step, d.order, age, life, gain, opacity, static_cast<uint32_t>(index), static_cast<uint16_t>(number), static_cast<uint8_t>(copy), d.role});
            }
        }
        m.alone();
        const float glare = settings.fewer_flashes ? .45f : 1.f;
        for (size_t number = 0; number < def.lights.size(); ++number) {
            const LightDef& d = def.lights[number];
            m.cut(d.spot.cut);
            const float start = book.eval(d.start, v), life = book.eval(d.life, v), age = t - start;
            latest = std::max(latest, start + life);
            if (age < 0 || age >= life || d.quality > settings.quality || (ally && settings.allies)) continue;
            v[VAR_A] = age; v[VAR_U] = age / life;
            const float power = book.eval(d.power, v) * leaving * (number < 32 && play.dark >> number & 1 ? .2f : 1.f) * glare;
            if (power <= .02f) continue;
            Vec place; Quat q, flat;
            m.locate(d.spot, place, q, flat);
            const Color c = library_.color(d.color, r.effect->palette, r.element);
            Light l;
            store(place, l.place);
            l.radius = clamp(book.eval(d.radius, v), .1f, 20);
            l.color[0] = c.r * power; l.color[1] = c.g * power; l.color[2] = c.b * power;
            l.score = power * (ally ? .5f : 1.f) / (1 + length(place - eye) * .08f);
            lamps_.push_back(l);
        }
        m.alone();
        for (const SoundDef& d : def.sounds) {
            const float start = book.eval(d.start, v);
            const double at = game_time(r, start);
            latest = std::max(latest, start + .05f);
            if (at <= play.heard || at > frame.now || frame.now - at > LATE || since_end > 0) continue;
            m.cut(d.spot.cut);
            Sound s;
            Vec place; Quat q, flat;
            m.locate(d.spot, place, q, flat);
            store(place, s.place);
            s.name = d.name; s.at = at; s.volume = clamp(book.eval(d.volume, v), 0, 2) * (ally ? .5f : 1.f);
            if (s.volume > .01f) out.sounds.push_back(s);
        }
        play.heard = std::max(play.heard, frame.now);  // l'horloge peut reculer quand le jeu se recale sur le serveur : un son ne part qu'une fois
        m.alone();
        const float near = 1 - ramp(6, 30, length(load(r.anchors.place[r.phase == PHASE_GESTURE ? PLACE_GROUND : r.phase == PHASE_HIT || r.phase == PHASE_STATE ? PLACE_TARGET_FEET : PLACE_ZONE]) - eye));
        for (const ShakeDef& d : def.shakes) {
            const float age = t - book.eval(d.start, v);
            v[VAR_A] = std::max(age, 0.f);
            const float decay = std::max(book.eval(d.decay, v), 1.f);
            latest = std::max(latest, t - age + 4 / decay);
            if (age < 0 || settings.shake <= 0 || (ally && settings.allies)) continue;
            const float felt = std::exp(-age * decay) * near * clamp(settings.shake, 0, 1), e = book.eval(d.force, v) * felt * (mine(r) ? 1.f : .45f), o = age * 60;
            if (mine(r)) {  // le resserrement et l'élan accompagnent ses propres coups et ceux qu'on reçoit, jamais ceux des autres
                out.shake.narrow += clamp(book.eval(d.narrow, v), 0, .15f) * felt * ramp(0, .035f, age);
                const float swing = felt * std::cos(age * 21), x = clamp(book.eval(d.push[0], v), -.3f, .3f) * swing, y = clamp(book.eval(d.push[1], v), -.3f, .3f) * swing;
                const float kick[3] = {r.anchors.way[0] * x - r.anchors.way[1] * y, r.anchors.way[1] * x + r.anchors.way[0] * y, clamp(book.eval(d.push[2], v), -.3f, .3f) * swing};
                for (int i = 0; i < 3; ++i) { out.shake.move[i] += kick[i]; out.shake.aim[i] += kick[i]; }
            }
            out.shake.move[0] += e * std::sin(o * 1.1f + .4f) * .5f;
            out.shake.move[1] += e * std::sin(o * .83f + 2) * .5f;
            out.shake.move[2] += e * std::sin(o * 1.27f);
            out.shake.aim[0] += e * std::sin(o * .9f) * .7f;
            out.shake.aim[1] += e * std::sin(o * 1.21f + 1) * .7f;
            out.shake.aim[2] += e * std::sin(o * 1.03f + 2.2f);
            out.shake.roll += e * .09f * std::sin(o * .7f + 1);
        }
        for (const BodyDef& d : def.bodies) {
            const float start = book.eval(d.start, v), life = book.eval(d.life, v), age = t - start;
            latest = std::max(latest, start + life);
            if (age < 0 || age >= life) continue;
            v[VAR_A] = age; v[VAR_U] = age / life;
            const float force = book.eval(d.force, v) * leaving * (settings.fewer_flashes ? .6f : 1.f);
            if (force > .004f) out.bodies.push_back({play.id, d.effect, d.target, clamp(force, 0, 40), age, library_.color(d.core, r.effect->palette, r.element), library_.color(d.tint, r.effect->palette, r.element), library_.color(d.ink, r.effect->palette, r.element)});
        }
        if (def.has_screen && mine(r)) {  // l'écran d'un joueur ne réagit qu'à ses coups et à ceux qu'il reçoit
            m.alone();
            const float night = clamp(book.eval(def.night, v), 0, .8f) * leaving;
            out.screen.night = std::max(out.screen.night, settings.fewer_flashes ? night * .5f : night);
            if (!settings.fewer_flashes) {
                const float s = play.shock_off ? 0.f : clamp(book.eval(def.shock, v), 0, 1), blur = clamp(book.eval(def.radial, v), 0, .12f);
                out.screen.aberration = std::max(out.screen.aberration, clamp(book.eval(def.aberration, v), 0, .004f));  // deux à trois pixels au bord
                out.screen.shock = std::max(out.screen.shock, s);
                if (blur + s > shock) {
                    shock = blur + s;
                    out.screen.radial = blur;
                    ColorRef ref;
                    ref.kind = ColorRef::CLASS; ref.part = 2; out.screen.ink = library_.color(ref, r.effect->palette, r.element);
                    ref.part = 1; out.screen.tint = library_.color(ref, r.effect->palette, r.element);
                    ref.part = 0; out.screen.core = library_.color(ref, r.effect->palette, r.element);
                }
            }
            m.cut(def.screen_spot.cut);
            Vec place; Quat q, flat;
            m.locate(def.screen_spot, place, q, flat);
            if (night > 0 || shock > 0) store(place, out.screen.centre);
        }
        if (!lasting && t > latest + .02f) { plays_.erase(plays_.begin() + index); continue; }
        ++index;
    }

    out.shake.narrow = std::min(out.shake.narrow, .15f);  // dix coups d'un seul instant ne collent pas le nez au sol
    for (float* v : {out.shake.move, out.shake.aim}) for (int i = 0; i < 3; ++i) v[i] = clamp(v[i], -.6f, .6f);

    // 2. Budget : d'abord les dangers, puis ses propres coups, puis ce qui est proche. À égalité, la plus ancienne garde sa place :
    // deux couches n'échangent jamais leur rang d'une image à l'autre.
    order_.resize(pool_.size());
    for (size_t i = 0; i < order_.size(); ++i) order_[i] = static_cast<uint32_t>(i);
    const size_t most = static_cast<size_t>(limit.layers);
    if (pool_.size() > most) {
        auto before = [&](uint32_t a, uint32_t b) { return pool_[a].score != pool_[b].score ? pool_[a].score > pool_[b].score : a < b; };
        std::nth_element(order_.begin(), order_.begin() + limit.layers, order_.end(), before);
        // Les dernières gardées s'effacent peu à peu : une couche qui sort du budget est déjà presque invisible.
        const size_t faint = std::min(pool_.size() - most, most / 8);
        std::nth_element(order_.begin(), order_.begin() + (most - faint), order_.begin() + limit.layers, before);
        std::sort(order_.begin() + (most - faint), order_.begin() + limit.layers, before);
        for (size_t i = 0; i < faint; ++i) {
            Candidate& c = pool_[order_[most - faint + i]];
            if (c.role > ROLE_USEFUL) c.opacity *= static_cast<float>(faint - i) / static_cast<float>(faint + 1);
        }
        size_t keep = most;
        for (size_t i = keep; i < order_.size(); ++i) if (pool_[order_[i]].role <= ROLE_USEFUL) std::swap(order_[keep++], order_[i]);
        out.dropped = static_cast<int>(order_.size() - keep);
        order_.resize(keep);
    }
    std::sort(order_.begin(), order_.end(), [&](uint32_t a, uint32_t b) { return pool_[a].order != pool_[b].order ? pool_[a].order < pool_[b].order : a < b; });

    // 3. Les couches gardées, calculées en entier et posées dans l'ordre du dessin.
    auto build = [&](Moment& m, const Candidate& c, Layer& x) {
        const Request& r = m.r;
        const LayerDef& d = r.effect->phase[r.phase].layers[c.layer];
        const ShapeDef& shape = library_.shapes()[d.shape];
        float* v = m.v;
        m.copy_of(d, c.layer, c.copy);
        v[VAR_A] = c.age;
        v[VAR_U] = c.age / c.life;
        Vec place; Quat q, flat;
        m.locate(d.spot, place, q, flat);
        for (int k = 0; k < 16; ++k) x.slot[k] = book.eval(d.slot[k], v);
        if (d.segment) {  // un fil est écrit dans le repère du monde
            Vec reach = {book.eval(d.reach[0], v), book.eval(d.reach[1], v), book.eval(d.reach[2], v)};
            const Anchors& a = d.spot.live || d.spot.live_end ? m.live : r.anchors;
            Vec end = d.spot.toward < PLACE_COUNT ? load(a.place[d.spot.toward]) + turn(flat, reach) : place + turn(q, reach);
            store(end - place, x.slot);
            store(turn(flat, load(x.slot + 4)), x.slot + 4);
            q = {0, 0, 0, 1};
        }
        store(place, x.place);
        x.turn[0] = q.x; x.turn[1] = q.y; x.turn[2] = q.z; x.turn[3] = q.w;
        x.age = c.age;
        x.gain = clamp(c.gain, 0, 60);
        x.opacity = clamp(c.opacity, 0, 1);
        const Color core = library_.color(d.core, r.effect->palette, r.element), tint = library_.color(d.tint, r.effect->palette, r.element), ink = library_.color(d.ink, r.effect->palette, r.element);
        x.core[0] = core.r; x.core[1] = core.g; x.core[2] = core.b;
        x.tint[0] = tint.r; x.tint[1] = tint.g; x.tint[2] = tint.b;
        x.ink[0] = ink.r; x.ink[1] = ink.g; x.ink[2] = ink.b;
        const float seed = book.eval(d.seed, v) + (r.seed % 97) * .0103f + (d.seed.constant() ? c.copy * .137f : 0);  // une graine écrite en formule fait foi ; une graine fixe se décale toute seule d'une copie à l'autre
        x.seed = seed - std::floor(seed);
        x.soft = std::max(book.eval(d.soft, v), .001f);
        x.grains = shape.swarm ? clamp(std::floor(clamp(book.eval(d.grains, v), 0, 256) * (d.role <= ROLE_USEFUL ? 1.f : limit.grains) + .5f), 1, 256) : 0;
        if (library_.matters()[d.matter].danger) {  // jamais décidé par une fiche : dépend de qui frappe et du réglage du joueur
            if (library_.ally_slot() >= 0) x.slot[library_.ally_slot()] = r.relation == REL_ENEMY || r.relation == REL_ON_ME ? 0.f : 1.f;
            if (library_.contrast_slot() >= 0) x.slot[library_.contrast_slot()] = settings.contrast && r.relation != REL_ALLY && r.relation != REL_SELF ? 1.f : 0.f;
        }
        x.order = d.order;
        x.score = c.score;
        x.shape = d.shape; x.matter = d.matter; x.role = d.role; x.relation = r.relation;
    };
    out.layers.resize(order_.size());
    rank_.assign(pool_.size(), 0);
    for (size_t i = 0; i < order_.size(); ++i) rank_[order_[i]] = static_cast<uint32_t>(i) + 1;
    for (size_t i = 0; i < pool_.size();) {
        const Play& play = plays_[pool_[i].play];
        const Request& r = play.request;
        const float t = sheet_time(r, frame.now);
        float since_end = play.stopped >= 0 ? static_cast<float>(frame.now - play.stopped) : 0;
        if (r.duration > 0 && t > r.duration) since_end = std::max(since_end, t - r.duration);
        Moment m(book, r, play.live, t, since_end, settings.quality);
        for (const uint32_t which = pool_[i].play; i < pool_.size() && pool_[i].play == which; ++i) if (rank_[i]) build(m, pool_[i], out.layers[rank_[i] - 1]);
    }

    order_.resize(lamps_.size());
    for (size_t i = 0; i < order_.size(); ++i) order_[i] = static_cast<uint32_t>(i);
    std::sort(order_.begin(), order_.end(), [&](uint32_t a, uint32_t b) { return lamps_[a].score != lamps_[b].score ? lamps_[a].score > lamps_[b].score : a < b; });
    if (order_.size() > static_cast<size_t>(limit.lights)) order_.resize(static_cast<size_t>(limit.lights));
    for (uint32_t i : order_) out.lights.push_back(lamps_[i]);
}

}  // namespace vfx
}  // namespace aelyra
