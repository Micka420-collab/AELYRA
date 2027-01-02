// Essai du moteur d'effets : charge toutes les fiches de design/vfx, joue chaque effet du début à la fin à toutes les
// qualités et vérifie chaque nombre rendu. Une fiche refusée, une valeur infinie ou un effet qui ne finit pas fait échouer l'essai.
//
//   g++ -std=c++17 -Wall -Wextra -Werror -fno-exceptions -fno-rtti -ffp-contract=off -O2 native/vfx/{check,formula,library,scene}.cpp -o essai
//   ./essai design/vfx fiche.json…          joue ces fiches (dans cet ordre)
//   ./essai design/vfx --abime 400 fiche.json…   abîme les fiches au hasard : elles peuvent être refusées, jamais planter
#include "effects.h"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <map>

using namespace aelyra;
using namespace aelyra::vfx;

namespace {

int faults = 0;
long images = 0, drawn = 0;
const char* const PHASES[] = {"geste", "marque", "coup", "impact", "zone", "etat"};

bool check(bool ok, const std::string& where, const char* what) {
    if (!ok && ++faults <= 40) std::printf("FAUTE %s : %s\n", where.c_str(), what);
    return ok;
}
bool read(const std::string& path, std::string& out) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) return false;
    char buffer[65536];
    out.clear();
    for (size_t n; (n = std::fread(buffer, 1, sizeof buffer, f)) > 0;) out.append(buffer, n);
    std::fclose(f);
    return true;
}
template <size_t N> bool finite(const float (&v)[N]) {
    for (float x : v) if (!std::isfinite(x) || std::fabs(x) > 1e6f) return false;
    return true;
}
bool colour(const Color& c) { return c.r >= 0 && c.g >= 0 && c.b >= 0 && c.r <= 1 && c.g <= 1 && c.b <= 1; }

struct Random {
    uint32_t s;
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float unit() { return static_cast<float>(next() >> 8) / 16777216.f; }
};

Anchors anchors(float t, float size, bool same_place) {
    Anchors a;
    const float reach = same_place ? 0.f : 2.f;
    const float base[PLACE_COUNT][3] = {{0, 0, 0}, {0, 0, 1.3f}, {0, 0, 1.7f}, {.5f, .2f, 1.1f}, {.3f, -.3f, 1.1f}, {.6f, .2f, 1.2f}, {1.3f, .3f, 1.6f}, {reach, 0, 1.3f}, {reach, 0, 0}, {reach, 0, 1.7f}, {reach, .5f, 0}};
    for (int k = 0; k < PLACE_COUNT; ++k) for (int i = 0; i < 3; ++i) a.place[k][i] = base[k][i] * size;
    a.place[PLACE_TIP][0] += std::sin(t * 9); a.place[PLACE_TIP][2] += std::cos(t * 7) * .8f;
    a.way[0] = std::cos(.7f); a.way[1] = std::sin(.7f);
    a.weapon[0] = std::sin(t * 3); a.weapon[3] = std::cos(t * 3);
    return a;
}

void inspect(const Output& out, const Settings& s, const std::string& where, double now) {
    const Budget& limit = budget(s.quality);
    int free = 0;
    float order = -1e9f;
    for (const Layer& l : out.layers) {
        check(finite(l.place) && finite(l.turn) && finite(l.slot) && finite(l.core) && finite(l.tint) && finite(l.ink), where, "nombre infini dans une couche");
        check(std::isfinite(l.age) && l.age >= 0 && l.gain >= 0 && l.gain <= 60 && l.opacity > 0 && l.opacity <= 1 && l.seed >= 0 && l.seed < 1 && l.soft > 0 && l.grains >= 0 && l.grains <= 256, where, "couche hors limites");
        const float n = l.turn[0] * l.turn[0] + l.turn[1] * l.turn[1] + l.turn[2] * l.turn[2] + l.turn[3] * l.turn[3];
        check(std::fabs(n - 1) < 1e-2f, where, "rotation qui déforme");
        check(l.order >= order, where, "ordre de dessin faux");
        order = l.order;
        free += l.role > ROLE_USEFUL;
    }
    check(free <= limit.layers, where, "budget de couches dépassé");
    check(static_cast<int>(out.lights.size()) <= limit.lights, where, "budget de lampes dépassé");
    for (const Light& l : out.lights) check(finite(l.place) && finite(l.color) && l.radius >= .1f && l.radius <= 20, where, "lampe hors limites");
    for (const Sound& q : out.sounds) check(finite(q.place) && q.volume > 0 && q.volume <= 2 && q.at <= now, where, "son hors limites");
    for (const Body& b : out.bodies) check(std::isfinite(b.force) && b.force > 0 && b.force <= 40 && b.age >= 0 && colour(b.core) && colour(b.tint) && colour(b.ink), where, "état de corps hors limites");
    const Screen& c = out.screen;
    check(c.shock >= 0 && c.shock <= 1 && c.radial >= 0 && c.radial <= .12f && c.aberration >= 0 && c.aberration <= .004f && c.night >= 0 && c.night <= .8f && finite(c.centre), where, "écran hors limites");
    check(finite(out.shake.move) && finite(out.shake.aim) && std::fabs(out.shake.move[2]) < 1 && std::fabs(out.shake.roll) < .3f && out.shake.narrow >= 0 && out.shake.narrow <= .2f, where, "secousse hors limites");
    if (s.fewer_flashes) {
        check(c.shock == 0 && c.radial == 0 && c.aberration == 0, where, "image de choc malgré « flashs réduits »");
        for (const Layer& l : out.layers) check(l.role != ROLE_FLASH || l.gain <= 3, where, "éclat trop fort malgré « flashs réduits »");
    }
    if (s.shake <= 0) check(out.shake.move[0] == 0 && out.shake.move[1] == 0 && out.shake.move[2] == 0 && out.shake.aim[2] == 0 && out.shake.roll == 0 && out.shake.narrow == 0, where, "secousse malgré le réglage à zéro");
}

// Joue une phase d'un bout à l'autre. Rend le nombre de sons entendus.
int run(const Library& library, const Effect& effect, int phase, const Settings& settings, int variant, float step) {
    Scene scene(library);
    Request r;
    r.effect = &effect;
    r.phase = static_cast<Phase>(phase);
    r.at = variant == 3 ? 86400.0 : 10.0;  // une horloge de serveur qui tourne depuis un jour garde sa précision
    r.cast = variant == 1 ? effect.cast * .5f : effect.cast;
    r.size = variant == 2 ? 6.f : 1.f;
    r.radius = variant == 2 ? 14.f : 3.f; r.range = r.radius; r.width = 2; r.power = variant == 2 ? 6.f : 1.5f; r.target_size = variant == 1 ? .3f : 1.f;
    r.seed = 97u * static_cast<uint32_t>(variant + 1) + 13u * static_cast<uint32_t>(phase);
    r.element = static_cast<uint8_t>(variant % ELEMENT_COUNT);
    r.relation = static_cast<Relation>(variant % 4);
    const bool lasting = phase == PHASE_ZONE || phase == PHASE_STATE;
    r.duration = lasting && variant != 1 ? 1.5f : 0;
    r.anchors = anchors(0, r.size, variant == 1);
    const std::string where = effect.id + "." + PHASES[phase] + " qualité " + std::to_string(settings.quality) + " cas " + std::to_string(variant);
    const int id = scene.play(r);
    if (!check(id > 0, where, "refuse de jouer")) return 0;
    scene.hit(id);
    Output out;
    Frame3 frame;
    frame.eye[0] = -3; frame.eye[1] = 4; frame.eye[2] = 2;
    int heard = 0;
    float before = -1;
    for (int k = 0; k < 40000; ++k) {
        const double now = r.at + k * static_cast<double>(step);
        frame.now = now;
        if (lasting && r.duration == 0 && now > r.at + 2) scene.stop(id, now);
        scene.follow(id, anchors(static_cast<float>(now - r.at), r.size, variant == 1));
        scene.collect(frame, settings, out);
        inspect(out, settings, where + " à " + std::to_string(now - r.at) + " s", now);
        heard += static_cast<int>(out.sounds.size());
        ++images; drawn += static_cast<long>(out.layers.size());
        const float g = scene.gesture_time(id, now);
        if (scene.active() == 0) { check(g == -1, where, "le geste d'un effet fini devrait valoir −1"); return heard; }
        check(std::isfinite(g) && g >= before - 1e-4f, where, "le temps du geste recule");
        before = g;
    }
    check(false, where, "ne finit jamais");
    return heard;
}

// L'image ne dépend que de l'instant : rejouer d'un coup jusqu'à t donne exactement les couches d'une lecture continue.
void replay(const Library& library, const Effect& effect, int phase) {
    if (phase == PHASE_ZONE || phase == PHASE_STATE) return;
    Settings s;
    Scene played(library);
    Request r;
    r.effect = &effect; r.phase = static_cast<Phase>(phase); r.at = 5; r.cast = effect.cast; r.seed = 11; r.anchors = anchors(0, 1, false);
    const int id = played.play(r);
    Output a, b;
    for (int k = 0; k < 90; ++k) {
        Frame3 f;
        f.now = r.at + k / 30.0;
        const Anchors here = anchors(static_cast<float>(f.now - r.at), 1, false);
        played.follow(id, here);
        played.collect(f, s, a);
        Scene fresh(library);
        fresh.follow(fresh.play(r), here);
        fresh.collect(f, s, b);
        bool same = a.layers.size() == b.layers.size();
        for (size_t i = 0; same && i < a.layers.size(); ++i) same = std::memcmp(a.layers[i].place, b.layers[i].place, sizeof a.layers[i].place) == 0 && std::memcmp(a.layers[i].slot, b.layers[i].slot, sizeof a.layers[i].slot) == 0 && a.layers[i].gain == b.layers[i].gain;
        if (!check(same, effect.id + "." + PHASES[phase], "l'image dépend de ce qui a été affiché avant")) return;
    }
}

// ---- ce que le moteur promet en foule, sur une horloge qui saute ou avec des nombres illisibles

const char* const TRIAL = R"({"palette": "blade", "effets": {
  "eclat": {"impact": {"couches": [{"forme": "panneau", "matiere": "lueur", "role": "eclat", "ou": "cible", "vie": 0.06, "gain": 16}]}},
  "danger": {"zone": {"couches": [{"forme": "plaque", "matiere": "danger", "role": "danger", "ou": "zone", "vie": 90, "demi_x": 4, "demi_y": 4}]}},
  "foule": {"coup": {"couches": [
    {"forme": "panneau", "matiere": "lueur", "ou": "buste", "vie": "1+h1", "copies": 24, "ordre": 5, "decale": ["i*.1", 0, "a"], "graine": "i/64"},
    {"forme": "panneau", "matiere": "lueur", "ou": "buste", "vie": 2, "copies": 24, "ordre": 5, "role": "detail", "decale": ["-i*.1", 0, "a*2"], "graine": ".5+i/64"}]}},
  "sons": {"geste": {"sons": [{"son": "a"}, {"son": "b", "de": 0.1}, {"son": "c", "de": 0.2}, {"son": "d", "de": 0.35}, {"son": "e", "de": 0.5}]}}
}})";

Request ask(const Library& library, const char* id, Phase phase, double at, Relation relation) {
    Request r;
    r.effect = library.find(id); r.phase = phase; r.at = at; r.relation = relation; r.anchors = anchors(0, 1, false);
    return r;
}

void promises(const Library& library) {
    Output out;
    Settings s;
    for (int late = 0; late < 2; ++late) {  // douze coups en 1,1 s : jamais plus de trois éclats forts dans une seconde, dont deux au plus pour les autres
        Scene scene(library);
        std::vector<double> strong;
        for (int k = 0; k < 12; ++k) if (!check(scene.play(ask(library, "eclat", PHASE_HIT, 10 + (late ? 11 - k : k) * .1, REL_ENEMY)) > 0, "éclats", "un coup refusé")) return;
        check(scene.play(ask(library, "eclat", PHASE_HIT, 10.45, REL_SELF)) > 0, "éclats", "le coup du joueur est refusé");
        bool own = false;
        double before = -1;
        for (int k = 0; k < 400; ++k) {
            Frame3 f;
            f.now = 10 + k * .005;
            scene.collect(f, s, out);
            bool on = false;
            for (const Layer& l : out.layers) if (l.gain > 8) { on = true; own = own || l.relation == REL_SELF; }
            if (on && f.now - before > .011) strong.push_back(f.now);
            if (on) before = f.now;
        }
        for (size_t i = 0; i + 3 < strong.size(); ++i) check(strong[i + 3] - strong[i] > .98, "éclats", "plus de trois éclats forts dans une seconde");
        check(own, "éclats", "les coups des autres éteignent celui du joueur");
    }
    {   // une zone active reste, quel que soit le nombre de coups autour d'elle
        Scene scene(library);
        Request zone = ask(library, "danger", PHASE_ZONE, 0, REL_ENEMY);
        zone.duration = 60;
        scene.play(zone);
        for (int k = 0; k < 1500; ++k) scene.play(ask(library, "eclat", PHASE_HIT, 1 + k * .0001, REL_ENEMY));
        for (int k = 0; k < 600; ++k) check(scene.play(zone) > 0, "danger", "une zone de danger est refusée quand tout est plein");
        Frame3 f;
        f.now = 1.1;
        scene.collect(f, s, out);
        int dangers = 0;
        for (const Layer& l : out.layers) dangers += l.role == ROLE_DANGER;
        check(dangers == 601, "danger", "une zone de danger a disparu");
    }
    {   // l'horloge recule de 40 ms toutes les neuf images : chaque son part une fois, et une seule
        Scene scene(library);
        std::map<int, int> heard;
        scene.play(ask(library, "sons", PHASE_GESTURE, 0, REL_SELF));
        double now = 0;
        for (int k = 0; k < 120; ++k) {
            Frame3 f;
            f.now = now;
            scene.collect(f, s, out);
            for (const Sound& q : out.sounds) ++heard[q.name];
            now += 1 / 60. - (k % 9 == 8 ? .04 : 0);
        }
        bool once = heard.size() == 5;
        for (const auto& h : heard) once = once && h.second == 1;
        check(once, "sons", "un son manque ou part deux fois quand l'horloge recule");
        Scene joined(library);  // quelqu'un arrive au milieu : seuls les sons du moment partent
        joined.play(ask(library, "sons", PHASE_GESTURE, 0, REL_ALLY));
        Frame3 f;
        f.now = .4;
        joined.collect(f, s, out);
        check(out.sounds.size() == 1 && f.now - out.sounds[0].at < .15, "sons", "de vieux sons partent à l'arrivée d'un joueur");
    }
    for (int quality = 0; quality < 5; ++quality) {  // plus de couches que le budget : deux couches gardées ne changent jamais d'ordre
        Scene scene(library);
        s.quality = quality;
        for (int k = 0; k < 24; ++k) {
            Request r = ask(library, "foule", PHASE_RELEASE, k * .03, k % 2 ? REL_ALLY : REL_ENEMY);
            for (auto& place : r.anchors.place) { place[0] += static_cast<float>(k % 6) * 1.7f; place[1] += static_cast<float>(k / 6) * 1.7f; }
            r.seed = static_cast<uint32_t>(k) * 97;  // la graine d'une copie ne dépend plus que de son rang
            r.power = static_cast<float>(k);
            scene.play(r);
        }
        using Name = std::pair<float, std::pair<float, float>>;  // graine de la copie et place au sol : une seule couche a les deux
        std::map<Name, size_t> before;
        for (int k = 50; k < 130; ++k) {
            Frame3 f;
            f.now = k / 60.;
            f.eye[0] = -8 + std::sin(k * .7f); f.eye[1] = std::cos(k * .9f); f.eye[2] = 2;
            scene.collect(f, s, out);
            check(out.dropped > 0, "foule", "l'essai devrait dépasser le budget");
            std::map<Name, size_t> now;
            size_t last = 0;
            bool flip = false;
            std::vector<std::pair<size_t, size_t>> both;  // rang d'avant, rang d'aujourd'hui
            for (size_t i = 0; i < out.layers.size(); ++i) {
                const Name name = {out.layers[i].seed, {out.layers[i].place[0], out.layers[i].place[1]}};
                now[name] = i;
                const auto old = before.find(name);
                if (old != before.end()) both.push_back({old->second, i});
            }
            for (const auto& pair : both) { flip = flip || pair.first < last; last = std::max(last, pair.first); }
            check(!flip, "foule qualité " + std::to_string(quality), "deux couches échangent leur ordre d'une image à l'autre");
            before.swap(now);
        }
    }
    {   // un corps pas encore chargé
        const float bad = std::numeric_limits<float>::quiet_NaN();
        Scene scene(library);
        Request r = ask(library, "eclat", PHASE_HIT, 1, REL_SELF);
        r.anchors.place[PLACE_TIP][1] = bad;
        check(scene.play(r) == 0, "nombres", "une ancre illisible est acceptée");
        r = ask(library, "eclat", PHASE_HIT, 1, REL_SELF);
        r.cast = bad;
        check(scene.play(r) == 0, "nombres", "une incantation illisible est acceptée");
        r = ask(library, "foule", PHASE_RELEASE, 1, REL_SELF);
        const int id = scene.play(r);
        r.anchors.place[PLACE_CHEST][0] = bad;
        scene.follow(id, r.anchors);
        scene.stop(id, std::numeric_limits<double>::quiet_NaN());
        Frame3 f;
        f.now = 1.2;
        scene.collect(f, s, out);
        check(!out.layers.empty(), "nombres", "une place illisible éteint l'effet au lieu de garder la dernière bonne");
        for (const Layer& l : out.layers) check(finite(l.place) && finite(l.slot), "nombres", "une couche illisible part à la carte graphique");
        f.now = std::numeric_limits<double>::quiet_NaN();
        scene.collect(f, s, out);
        check(out.layers.empty() && scene.active() == 1, "nombres", "un instant illisible devrait rendre une image vide");
    }
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) { std::printf("usage : essai design/vfx [--abime N] fiche.json…\n"); return 2; }
    const std::string root = argv[1];
    int first = 2, damage = 0;
    if (std::string(argv[2]) == "--abime" && argc > 4) { damage = std::atoi(argv[3]); first = 4; }
    std::string layers, style, cuts;
    if (!read(root + "/couches.json", layers) || !read(root + "/style.json", style) || !read(root + "/coupes.json", cuts)) { std::printf("fichiers introuvables dans %s\n", root.c_str()); return 2; }
    std::vector<std::string> sheets;
    for (int i = first; i < argc; ++i) { std::string s; if (!read(argv[i], s)) { std::printf("illisible : %s\n", argv[i]); return 2; } sheets.push_back(s); }

    if (damage > 0) {
        Random rnd = {20261230u};
        int refused = 0;
        for (int k = 0; k < damage; ++k) {
            Library library;
            library.load_layers(layers); library.load_style(style); library.load_cuts(cuts);
            bool ok = true;
            for (const std::string& sheet : sheets) {
                std::string s = sheet;
                const int hits = 1 + static_cast<int>(rnd.next() % 5);
                if (k % 2) {  // une fois sur deux, seuls des chiffres changent : la fiche reste souvent valable, avec des valeurs absurdes
                    for (int h = 0; h < 40; ++h) { const size_t at = rnd.next() % s.size(); if (s[at] >= '0' && s[at] <= '9') s[at] = static_cast<char>('0' + rnd.next() % 10); }
                } else for (int h = 0; h < hits && !s.empty(); ++h) {
                    const size_t at = rnd.next() % s.size();
                    static const char ALPHABET[] = "0123456789.-+*/^()[]{},:\"abct %\\";
                    if (rnd.next() % 9 == 0) s.resize(at);
                    else if (rnd.next() % 3 == 0) s.erase(at, 1 + rnd.next() % 12);
                    else s[at] = ALPHABET[rnd.next() % (sizeof ALPHABET - 1)];
                }
                ok = library.load_sheet(s) && ok;
            }
            refused += !ok;
            Settings settings;
            settings.quality = 4;
            for (const Effect& e : library.effects()) for (int p = 0; p < PHASE_COUNT; ++p) if (e.phase[p].used) {  // ce qui reste accepté doit rester jouable
                Scene scene(library);
                Request r;
                r.effect = &e; r.phase = static_cast<Phase>(p); r.duration = .5f; r.anchors = anchors(0, 1, false);
                scene.hit(scene.play(r));
                Output out;
                for (int i = 0; i < 24; ++i) { Frame3 f; f.now = i * .07; scene.collect(f, settings, out); for (const Layer& l : out.layers) check(finite(l.place) && finite(l.slot) && finite(l.turn), e.id, "nombre infini après une fiche abîmée"); }
            }
        }
        std::printf("%d fiches abîmées : %d refusées, %d fautes\n", damage, refused, faults);
        return faults ? 1 : 0;
    }

    Library library;
    bool loaded = library.load_layers(layers) && library.load_style(style) && library.load_cuts(cuts);
    for (const std::string& s : sheets) loaded = library.load_sheet(s) && loaded;
    for (const std::string& e : library.errors()) std::printf("REFUSÉ %s\n", e.c_str());
    if (!loaded) return 1;
    check(!library.effects().empty(), "fiches", "aucun effet chargé");
    int phases = 0;
    for (const Effect& e : library.effects()) for (int p = 0; p < PHASE_COUNT; ++p) if (e.phase[p].used) {
        ++phases;
        replay(library, e, p);
        for (int quality = 0; quality < 5; ++quality) for (int variant = 0; variant < 4; ++variant) {
            Settings s;
            s.quality = quality;
            const int normal = run(library, e, p, s, variant, 1.f / 60);
            s.fewer_flashes = true; s.shake = 0; s.contrast = true; s.allies = variant % 3;
            const int reduced = run(library, e, p, s, variant, .0237f);  // une cadence qui ne tombe jamais juste
            const std::string where = e.id + "." + PHASES[p];
            if (variant != 1) check(normal == static_cast<int>(e.phase[p].sounds.size()) && reduced == normal, where, "un son manque ou joue deux fois");
        }
    }
    Library trial;
    trial.load_layers(layers); trial.load_style(style); trial.load_cuts(cuts);
    if (check(trial.load_sheet(TRIAL), "essai", "la fiche des promesses est refusée")) promises(trial);
    for (const std::string& e : trial.errors()) std::printf("REFUSÉ %s\n", e.c_str());
    std::printf("%d effets, %d phases, %ld images, %ld couches, %d fautes\n", static_cast<int>(library.effects().size()), phases, images, drawn, faults);
    return faults ? 1 : 0;
}
