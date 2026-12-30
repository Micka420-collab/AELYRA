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
const size_t MAX_PLAYS = 512;
const float MAX_AGE = 30;  // aucune phase sans durée ne dépasse trente secondes

float clamp(float x, float a, float b) { return x < a ? a : x > b ? b : x; }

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

int Scene::play(const Request& request) {
    if (!request.effect || request.phase >= PHASE_COUNT || !request.effect->phase[request.phase].used || !std::isfinite(request.at)) return 0;
    if (plays_.size() >= MAX_PLAYS) {  // le plus ancien ornement cède sa place, jamais un danger
        auto old = plays_.end();
        for (auto p = plays_.begin(); p != plays_.end(); ++p) if (p->request.phase != PHASE_MARK && (old == plays_.end() || p->request.at < old->request.at)) old = p;
        if (old == plays_.end()) return 0;
        plays_.erase(old);
    }
    Play p;
    p.id = next_++;
    if (next_ < 0) next_ = 1;
    p.request = request;
    p.live = request.anchors;
    p.stopped = -1;
    p.heard = request.at - 1e-6;
    p.flash = 1;
    p.cut_count = static_cast<uint8_t>(request.effect->cuts.size());
    if (request.effect->phase[request.phase].flashes) {
        // Éclats rapprochés : au-delà de trois par seconde, les suivants sont presque éteints. Deux coups au même instant comptent pour un.
        size_t recent = 0;
        bool same = false;
        for (size_t i = 0; i < flashes_.size();) {
            if (request.at - flashes_[i] > 1.5) { flashes_[i] = flashes_.back(); flashes_.pop_back(); continue; }
            if (std::fabs(request.at - flashes_[i]) < .05) same = true;
            else if (std::fabs(request.at - flashes_[i]) < 1) ++recent;
            ++i;
        }
        if (!same && recent >= 3) p.flash = .2f;
        else if (!same) flashes_.push_back(request.at);
    }
    plays_.push_back(p);
    return p.id;
}

void Scene::follow(int id, const Anchors& now) { for (Play& p : plays_) if (p.id == id) p.live = now; }
void Scene::hit(int id) { for (Play& p : plays_) if (p.id == id) p.request.hit = true; }
void Scene::stop(int id, double now) { for (Play& p : plays_) if (p.id == id && p.stopped < 0) p.stopped = std::max(now, p.request.at); }
void Scene::clear() { plays_.clear(); flashes_.clear(); }

namespace {
// Temps des fiches : l'incantation est étirée ou raccourcie si le jeu en change la durée.
float sheet_time(const Request& r, double now) {
    float t = static_cast<float>(now - r.at), cast = r.effect->cast;
    if ((r.phase != PHASE_GESTURE && r.phase != PHASE_MARK) || cast <= 0 || r.cast <= 0 || r.cast == cast) return t;
    return t < r.cast ? t * cast / r.cast : cast + (t - r.cast);
}
}  // namespace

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
    const Budget& limit = budget(settings.quality);
    const FormulaBook& book = library_.book();
    const Vec eye = load(frame.eye);
    float shock = 0;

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

        float v[VAR_COUNT] = {};
        v[VAR_T] = t; v[VAR_F] = since_end; v[VAR_D] = r.effect->cast > 0 ? r.effect->cast : r.cast;
        v[VAR_R] = r.radius; v[VAR_L] = r.range; v[VAR_W] = r.width; v[VAR_ANG] = r.angle; v[VAR_P] = r.power; v[VAR_S] = r.size; v[VAR_SC] = r.target_size; v[VAR_V] = r.duration; v[VAR_Q] = static_cast<float>(settings.quality);
        { Vec d = load(r.anchors.place[PLACE_TARGET_FEET]) - load(r.anchors.place[PLACE_GROUND]); d.z = 0; v[VAR_DIST] = length(d); }
        const Vec way = unit({r.anchors.way[0], r.anchors.way[1], 0}, {1, 0, 0});
        const Quat way_turn = toward(way);
        const float cut_time = body_clock(r.phase == PHASE_GESTURE ? t : t + r.effect->cast, r.effect->phase[PHASE_GESTURE].stops, r.hit);

        auto cut_vars = [&](uint8_t k) {
            if (k >= r.effect->cuts.size()) return;
            const Cut& c = r.effect->cuts[k];
            v[VAR_CA] = c.angle; v[VAR_CO] = c.opening; v[VAR_CR] = c.radius; v[VAR_CC] = c.hollow; v[VAR_CT] = c.progress(cut_time);
        };
        // Endroit et orientation d'une couche, d'une lampe ou d'un son.
        auto locate = [&](const Spot& s, Vec& place, Quat& q, Quat& flat) {
            const Anchors& a = s.live ? play.live : r.anchors;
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
        };

        const bool ally = r.relation == REL_ALLY;
        const float quiet = ally && settings.allies == 1 ? .55f : 1.f;
        float latest = 0;  // dernière seconde utile de la phase
        for (const StopDef& s : def.stops) latest = std::max(latest, s.at + s.hold + s.catch_up);  // l'horloge du corps sert jusqu'à la fin du rattrapage
        for (const LayerDef& d : def.layers) {
            v[VAR_N] = d.copies;
            for (int copy = 0; copy < d.copies; ++copy) {
                v[VAR_I] = static_cast<float>(copy);
                const float key = r.seed % 997 * .731f + copy * 7.13f + (&d - def.layers.data()) * 3.37f;
                v[VAR_H1] = hash01(key); v[VAR_H2] = hash01(key + 11.7f); v[VAR_H3] = hash01(key + 23.1f); v[VAR_H4] = hash01(key + 41.9f);
                const float start = book.eval(d.start, v), life = book.eval(d.life, v);
                latest = std::max(latest, start + life);
                const float age = t - start;
                if (age < 0 || life <= 0 || age >= life) continue;
                if (d.quality > settings.quality) continue;
                if (ally && settings.allies == 2 && d.role > ROLE_USEFUL) continue;
                if (ally && settings.allies == 1 && d.role > ROLE_SHAPE) continue;
                v[VAR_A] = age;
                v[VAR_U] = age / life;
                if (d.spot.frame == FRAME_CUT) cut_vars(d.spot.cut);
                const ShapeDef& shape = library_.shapes()[d.shape];
                const MatterDef& matter = library_.matters()[d.matter];
                Layer x;
                float gain = book.eval(d.gain, v), opacity = book.eval(d.opacity, v) * leaving * quiet;
                if (d.role == ROLE_FLASH) { gain *= play.flash; if (settings.fewer_flashes) gain = std::min(gain * .35f, 3.f); }
                if (opacity <= .002f || (gain <= .002f && !matter.dark && !shape.solid)) continue;
                Vec place; Quat q, flat;
                locate(d.spot, place, q, flat);
                const float distance = length(place - eye);
                if (d.role >= ROLE_SHAPE && distance > limit.far * (d.role == ROLE_SHAPE ? 1.f : d.role == ROLE_FLASH ? .8f : d.role == ROLE_DETAIL ? .45f : .3f)) continue;
                for (int k = 0; k < 16; ++k) x.slot[k] = book.eval(d.slot[k], v);
                if (d.segment) {  // un fil est écrit dans le repère du monde
                    Vec reach = {book.eval(d.reach[0], v), book.eval(d.reach[1], v), book.eval(d.reach[2], v)};
                    const Anchors& a = d.spot.live || d.spot.live_end ? play.live : r.anchors;
                    Vec end = d.spot.toward < PLACE_COUNT ? load(a.place[d.spot.toward]) + turn(flat, reach) : place + turn(q, reach);
                    store(end - place, x.slot);
                    store(turn(flat, load(x.slot + 4)), x.slot + 4);
                    q = {0, 0, 0, 1};
                }
                store(place, x.place);
                x.turn[0] = q.x; x.turn[1] = q.y; x.turn[2] = q.z; x.turn[3] = q.w;
                x.age = age;
                x.gain = clamp(gain, 0, 60);
                x.opacity = clamp(opacity, 0, 1);
                const Color core = library_.color(d.core, r.effect->palette, r.element), tint = library_.color(d.tint, r.effect->palette, r.element), ink = library_.color(d.ink, r.effect->palette, r.element);
                x.core[0] = core.r; x.core[1] = core.g; x.core[2] = core.b;
                x.tint[0] = tint.r; x.tint[1] = tint.g; x.tint[2] = tint.b;
                x.ink[0] = ink.r; x.ink[1] = ink.g; x.ink[2] = ink.b;
                float seed = book.eval(d.seed, v) + (r.seed % 97) * .0103f + (d.seed.constant() ? copy * .137f : 0);  // une graine écrite en formule fait foi ; une graine fixe se décale toute seule d'une copie à l'autre
                x.seed = seed - std::floor(seed);
                x.soft = std::max(book.eval(d.soft, v), .001f);
                x.grains = shape.swarm ? clamp(std::floor(clamp(book.eval(d.grains, v), 0, 256) * (d.role <= ROLE_USEFUL ? 1.f : limit.grains) + .5f), 1, 256) : 0;
                if (matter.danger) {  // jamais décidé par une fiche : dépend de qui frappe et du réglage du joueur
                    if (library_.ally_slot() >= 0) x.slot[library_.ally_slot()] = r.relation == REL_ENEMY || r.relation == REL_ON_ME ? 0.f : 1.f;
                    if (library_.contrast_slot() >= 0) x.slot[library_.contrast_slot()] = settings.contrast && r.relation != REL_ALLY && r.relation != REL_SELF ? 1.f : 0.f;
                }
                x.order = d.order;
                x.score = ROLE_SCORE[d.role] + RELATION_SCORE[r.relation] - std::min(distance, 150.f) * 4;
                x.shape = d.shape; x.matter = d.matter; x.role = d.role; x.relation = r.relation;
                pool_.push_back(x);
            }
        }
        v[VAR_I] = 0; v[VAR_N] = 1;
        v[VAR_H1] = hash01(r.seed % 997 * .731f);
        cut_vars(0);
        const float glare = settings.fewer_flashes ? .45f : 1.f;
        for (const LightDef& d : def.lights) {
            const float start = book.eval(d.start, v), life = book.eval(d.life, v), age = t - start;
            latest = std::max(latest, start + life);
            if (age < 0 || age >= life || d.quality > settings.quality || (ally && settings.allies)) continue;
            v[VAR_A] = age; v[VAR_U] = age / life;
            if (d.spot.frame == FRAME_CUT) cut_vars(d.spot.cut);
            const float power = book.eval(d.power, v) * leaving * play.flash * glare;
            if (power <= .02f) continue;
            Vec place; Quat q, flat;
            locate(d.spot, place, q, flat);
            const Color c = library_.color(d.color, r.effect->palette, r.element);
            Light l;
            store(place, l.place);
            l.radius = clamp(book.eval(d.radius, v), .1f, 20);
            l.color[0] = c.r * power; l.color[1] = c.g * power; l.color[2] = c.b * power;
            l.score = power * (r.relation == REL_ALLY ? .5f : 1.f) / (1 + length(place - eye) * .08f);
            lamps_.push_back(l);
        }
        for (const SoundDef& d : def.sounds) {
            const double at = r.at + book.eval(d.start, v);
            latest = std::max(latest, book.eval(d.start, v) + .05f);
            if (at <= play.heard || at > frame.now || since_end > 0) continue;
            Sound s;
            Vec place; Quat q, flat;
            locate(d.spot, place, q, flat);
            store(place, s.place);
            s.name = d.name; s.at = at; s.volume = clamp(book.eval(d.volume, v), 0, 2) * (ally ? .5f : 1.f);
            if (s.volume > .01f) out.sounds.push_back(s);
        }
        play.heard = frame.now;
        const float near = 1 - ramp(6, 30, length(load(r.anchors.place[r.phase == PHASE_GESTURE ? PLACE_GROUND : r.phase == PHASE_HIT || r.phase == PHASE_STATE ? PLACE_TARGET_FEET : PLACE_ZONE]) - eye));
        for (const ShakeDef& d : def.shakes) {
            const float age = t - book.eval(d.start, v), decay = std::max(book.eval(d.decay, v), 1.f);
            latest = std::max(latest, book.eval(d.start, v) + 4 / decay);
            if (age < 0 || settings.shake <= 0 || (ally && settings.allies)) continue;
            const float e = book.eval(d.force, v) * std::exp(-age * decay) * near * clamp(settings.shake, 0, 1) * (r.relation == REL_SELF || r.relation == REL_ON_ME ? 1.f : .45f), o = age * 60;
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
        if (def.has_screen && (r.relation == REL_SELF || r.relation == REL_ON_ME)) {  // l'écran d'un joueur ne réagit qu'à ses coups et à ceux qu'il reçoit
            const float night = clamp(book.eval(def.night, v), 0, .8f) * leaving;
            out.screen.night = std::max(out.screen.night, settings.fewer_flashes ? night * .5f : night);
            if (!settings.fewer_flashes) {
                const float s = clamp(book.eval(def.shock, v), 0, 1) * (play.flash < 1 ? 0.f : 1.f), blur = clamp(book.eval(def.radial, v), 0, .5f);
                out.screen.aberration = std::max(out.screen.aberration, clamp(book.eval(def.aberration, v), 0, .03f));
                out.screen.shock = std::max(out.screen.shock, s);
                if (blur + s > shock) {
                    shock = blur + s;
                    out.screen.radial = blur;
                    ColorRef ref;
                    ref.kind = ColorRef::CLASS; ref.part = 2; out.screen.ink = library_.color(ref, r.effect->palette, r.element);
                    ref.part = 0; out.screen.core = library_.color(ref, r.effect->palette, r.element);
                }
            }
            Vec place; Quat q, flat;
            locate(def.screen_spot, place, q, flat);
            if (night > 0 || shock > 0) store(place, out.screen.centre);
        }
        if (!lasting && t > latest + .02f) { plays_.erase(plays_.begin() + index); continue; }
        ++index;
    }

    // Budget : on garde d'abord les dangers, puis ses propres coups, puis ce qui est proche.
    if (static_cast<int>(pool_.size()) > limit.layers) {
        std::nth_element(pool_.begin(), pool_.begin() + limit.layers, pool_.end(), [](const Layer& a, const Layer& b) { return a.score > b.score; });
        size_t keep = static_cast<size_t>(limit.layers);
        for (size_t i = keep; i < pool_.size(); ++i) if (pool_[i].role <= ROLE_USEFUL) std::swap(pool_[keep++], pool_[i]);
        out.dropped = static_cast<int>(pool_.size() - keep);
        pool_.resize(keep);
    }
    std::stable_sort(pool_.begin(), pool_.end(), [](const Layer& a, const Layer& b) { return a.order < b.order; });
    out.layers.assign(pool_.begin(), pool_.end());
    std::sort(lamps_.begin(), lamps_.end(), [](const Light& a, const Light& b) { return a.score > b.score; });
    if (static_cast<int>(lamps_.size()) > limit.lights) lamps_.resize(limit.lights);
    out.lights.assign(lamps_.begin(), lamps_.end());
}

}  // namespace vfx
}  // namespace aelyra
