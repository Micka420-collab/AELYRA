// Le moteur d'effets vu depuis une page web. Tout passe par des tableaux de nombres : aucune mémoire n'est demandée par image.
#include "../effects.h"

#include <cstring>

using namespace aelyra;
using namespace aelyra::vfx;

namespace {

Library* library = nullptr;
Scene* scene = nullptr;
Output output;
std::string text;
double request[64];  // effet, phase, instant, incantation, rayon, portée, largeur, angle, puissance, taille, taille de la cible, durée, touché, élément, lien, graine, puis les ancres
float sounds[64 * 6], bodies[128 * 14], lights[16 * 8], screen[24];
int counts[5];
FormulaBook camera;  // formules des plans de caméra d'une scène : même langage que les fiches
Macros camera_names;
std::vector<Formula> camera_values;

Anchors anchors(const double* p) {
    Anchors a;
    for (int k = 0; k < PLACE_COUNT; ++k) for (int i = 0; i < 3; ++i) a.place[k][i] = static_cast<float>(p[k * 3 + i]);
    p += PLACE_COUNT * 3;
    a.way[0] = static_cast<float>(p[0]); a.way[1] = static_cast<float>(p[1]);
    for (int i = 0; i < 4; ++i) a.weapon[i] = static_cast<float>(p[2 + i]);
    return a;
}
template <class T> void names(const std::vector<T>& list, const char* key) {
    text += std::string(text.size() > 1 ? "," : "") + "\"" + key + "\":[";
    for (size_t i = 0; i < list.size(); ++i) text += std::string(i ? "," : "") + "\"" + list[i] + "\"";
    text += "]";
}

}  // namespace

extern "C" {

void* vx_alloc(int size) { return std::malloc(static_cast<size_t>(size)); }
void vx_free(void* p) { std::free(p); }
double* vx_request() { return request; }
int vx_places() { return PLACE_COUNT; }
int vx_layer_size() { return static_cast<int>(sizeof(Layer)); }

void vx_reset() {
    delete scene; delete library;
    library = new Library();
    scene = nullptr;
}
int vx_load(int kind, const char* data, int size) {
    if (!library) vx_reset();
    std::string s(data, static_cast<size_t>(size));
    bool ok = kind == 0 ? library->load_layers(s) : kind == 1 ? library->load_style(s) : kind == 2 ? library->load_cuts(s) : library->load_sheet(s);
    return ok ? 1 : 0;
}
const char* vx_errors() {
    text.clear();
    for (const std::string& e : library->errors()) text += e + "\n";
    return text.c_str();
}
const char* vx_ready() {  // la bibliothèque ne change plus : on peut jouer
    delete scene;
    scene = new Scene(*library);
    std::vector<std::string> effects, gestures, phases, shapes, matters;
    for (const Effect& e : library->effects()) {
        effects.push_back(e.id);
        gestures.push_back(e.gesture);
        std::string p;
        for (int i = 0; i < PHASE_COUNT; ++i) p += e.phase[i].used ? '1' : '0';
        phases.push_back(p + ":" + std::to_string(e.contact) + ":" + std::to_string(e.cast));
    }
    for (const ShapeDef& s : library->shapes()) shapes.push_back(s.name);
    for (const MatterDef& m : library->matters()) matters.push_back(m.name);
    text = "{";
    names(effects, "effets"); names(gestures, "gestes"); names(phases, "phases"); names(shapes, "formes"); names(matters, "matieres"); names(library->sounds(), "sons"); names(library->bodies(), "corps");
    text += "}";
    return text.c_str();
}

int vx_play() {
    if (!scene || request[0] < 0 || request[0] >= static_cast<double>(library->effects().size())) return 0;
    Request r;
    r.effect = &library->effects()[static_cast<size_t>(request[0])];
    r.phase = static_cast<Phase>(static_cast<int>(request[1]));
    r.at = request[2];
    r.cast = static_cast<float>(request[3]); r.radius = static_cast<float>(request[4]); r.range = static_cast<float>(request[5]); r.width = static_cast<float>(request[6]);
    r.angle = static_cast<float>(request[7]); r.power = static_cast<float>(request[8]); r.size = static_cast<float>(request[9]); r.target_size = static_cast<float>(request[10]);
    r.duration = static_cast<float>(request[11]); r.hit = request[12] != 0; r.element = static_cast<uint8_t>(request[13]); r.relation = static_cast<Relation>(static_cast<int>(request[14]));
    r.seed = static_cast<uint32_t>(request[15]);
    r.anchors = anchors(request + 16);
    return scene->play(r);
}
void vx_follow(int id) { if (scene) scene->follow(id, anchors(request + 16)); }
void vx_hit(int id) { if (scene) scene->hit(id); }
void vx_stop(int id, double now) { if (scene) scene->stop(id, now); }
void vx_clear() { if (scene) scene->clear(); }
float vx_gesture_time(int id, double now) { return scene ? scene->gesture_time(id, now) : 0; }

// quality 0 à 4 ; flags : 1 flashs réduits, 2 contraste. Rend le nombre de couches, sons, corps, lampes et couches laissées.
const int* vx_collect(double x, double y, double z, double now, int quality, int flags, double shake, int allies) {
    Frame3 f;
    f.eye[0] = static_cast<float>(x); f.eye[1] = static_cast<float>(y); f.eye[2] = static_cast<float>(z); f.now = now;
    Settings s;
    s.quality = quality; s.fewer_flashes = (flags & 1) != 0; s.contrast = (flags & 2) != 0; s.shake = static_cast<float>(shake); s.allies = allies;
    scene->collect(f, s, output);
    counts[0] = static_cast<int>(output.layers.size());
    int n = 0;
    for (const Sound& q : output.sounds) if (n < 64) { float* p = sounds + 6 * n++; p[0] = q.name; p[1] = q.volume; std::memcpy(p + 2, q.place, 12); p[5] = static_cast<float>(q.at); }
    counts[1] = n; n = 0;
    for (const Body& b : output.bodies) if (n < 128) {
        float* p = bodies + 14 * n++;
        p[0] = static_cast<float>(b.play); p[1] = b.effect; p[2] = b.target; p[3] = b.force; p[4] = b.age;
        const Color* c[3] = {&b.core, &b.tint, &b.ink};
        for (int i = 0; i < 3; ++i) { p[5 + i * 3] = c[i]->r; p[6 + i * 3] = c[i]->g; p[7 + i * 3] = c[i]->b; }
    }
    counts[2] = n; n = 0;
    for (const Light& l : output.lights) if (n < 16) { float* p = lights + 8 * n++; std::memcpy(p, l.place, 12); p[3] = l.radius; std::memcpy(p + 4, l.color, 12); p[7] = l.score; }
    counts[3] = n;
    counts[4] = output.dropped;
    const Screen& c = output.screen;
    float* p = screen;
    *p++ = c.shock; *p++ = c.radial; *p++ = c.aberration; *p++ = c.night;
    for (float v : c.centre) *p++ = v;
    *p++ = c.ink.r; *p++ = c.ink.g; *p++ = c.ink.b; *p++ = c.core.r; *p++ = c.core.g; *p++ = c.core.b;
    for (float v : output.shake.move) *p++ = v;
    for (float v : output.shake.aim) *p++ = v;
    *p++ = output.shake.roll; *p++ = output.shake.narrow;
    *p++ = c.tint.r; *p++ = c.tint.g; *p++ = c.tint.b;
    return counts;
}
// Plans de caméra : vx_formula rend le rang de la formule, ou −1 (vx_text dit pourquoi). Avec un nom, elle sert aux suivantes.
void vx_formula_names() { camera_names.clear(); }  // un nouveau plan : les noms du précédent sont oubliés
int vx_formula(const char* data, int size, const char* name, int name_size) {
    Formula f;
    if (!camera.compile(std::string(data, static_cast<size_t>(size)), camera_names, f, text)) return -1;
    if (name_size > 0) camera_names.emplace_back(std::string(name, static_cast<size_t>(name_size)), f);
    camera_values.push_back(f);
    return static_cast<int>(camera_values.size()) - 1;
}
float vx_value(int rank, double t) {
    float v[VAR_COUNT] = {};
    v[VAR_T] = static_cast<float>(t);
    return rank >= 0 && rank < static_cast<int>(camera_values.size()) ? camera.eval(camera_values[static_cast<size_t>(rank)], v) : 0;
}
const char* vx_text() { return text.c_str(); }

const Layer* vx_layers() { return output.layers.data(); }
const float* vx_sounds() { return sounds; }
const float* vx_bodies() { return bodies; }
const float* vx_lights() { return lights; }
const float* vx_screen() { return screen; }

}  // extern "C"
