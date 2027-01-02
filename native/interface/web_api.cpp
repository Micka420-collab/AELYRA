// Pont entre les écrans portables et une page de navigateur (WebAssembly).
//
// Un seul jeu d'écrans, dans le navigateur de la personne. Il sert à essayer les interfaces avant Unreal ;
// il n'y a ni serveur ni sauvegarde. Dans le jeu, UAelyraEcran remplace cette page et appelle les mêmes classes.
#include <cmath>
#include <cstdlib>
#include <memory>

#include "screens.h"

using namespace aelyra;
using namespace aelyra::ui;

namespace {

Catalog catalog;
std::map<std::string, std::unique_ptr<Screen>> screens;
Screen* now = nullptr;
std::string in, out, error, scene;

void num(double v) {
    if (!std::isfinite(v)) v = 0;
    long long n = std::llround(v * 1000);
    if (n < 0) { out += '-'; n = -n; }
    out += std::to_string(n / 1000);
    if (n % 1000) { std::string f = std::to_string(1000 + n % 1000); f[0] = '.'; out += f; }
}
void str(const std::string& s) {
    static const char* const hex = "0123456789abcdef";
    out += '"';
    for (char ch : s) {
        const unsigned char c = static_cast<unsigned char>(ch);
        if (c == '"' || c == '\\') { out += '\\'; out += ch; }
        else if (c < 0x20) { out += "\\u00"; out += hex[c >> 4]; out += hex[c & 15]; }
        else out += ch;
    }
    out += '"';
}
void sep(char open) { if (out.back() != open) out += ','; }

}  // namespace

extern "C" {

char* aw_alloc(uint32_t n) { return static_cast<char*>(std::malloc(n)); }
void aw_free(char* p) { std::free(p); }
// La page écrit son texte ici, une ou plusieurs fois, avant d'appeler une fonction qui le lit.
void ui_text(const char* p, uint32_t n) { in.assign(p, n); }
const char* ui_error() { return error.c_str(); }

int ui_load() {
    Json data;
    if (!JsonReader::parse(in, data)) { error = "données illisibles"; return 0; }
    if (!catalog.load(data, error)) return 0;
    screens.clear();
    now = nullptr;
    for (const std::string& id : screen_ids()) screens[id] = make_screen(id, catalog);
    return 1;
}
int ui_open() {
    auto it = screens.find(in);
    if (it == screens.end()) { error = "écran inconnu : " + in; return 0; }
    now = it->second.get();
    now->opened();
    now->reopen();
    scene.clear();
    return 1;
}
// Le texte vaut « quoi\n{json} ».
int ui_feed() {
    const size_t cut = in.find('\n');
    Json data;
    if (!now || cut == std::string::npos || !JsonReader::parse(in.substr(cut + 1), data)) { error = "donnée illisible"; return 0; }
    if (!now->feed(in.substr(0, cut), data)) { error = "donnée refusée : " + in.substr(0, cut); return 0; }
    return 1;
}
int ui_act(int a) { return now && a >= 0 && a < int(Act::Count) && now->act(Act(a)); }
int ui_mouse(int e) { return now && e >= 0 && e < int(Mouse::Count) && now->mouse(Mouse(e), in); }
void ui_type() {                      // « champ\ntexte »
    const size_t cut = in.find('\n');
    if (now && cut != std::string::npos) now->type(in.substr(0, cut), in.substr(cut + 1));
}
int ui_slide(double f) { return now && f >= 0 && f <= 1 && now->slide(in, f); }
int ui_explore(double x, double y, double dx, double dy, double zoom) { return now && now->explore(in, x, y, dx, dy, zoom); }
const char* ui_grab() { out = now ? now->grab(in) : ""; return out.c_str(); }
int ui_drop() {                       // « départ\narrivée »
    const size_t cut = in.find('\n');
    return now && cut != std::string::npos && now->drop(in.substr(0, cut), in.substr(cut + 1));
}
void ui_clock(double seconds) { if (now && seconds >= 0 && seconds < 1e15) now->clock(static_cast<long long>(seconds)); }
void ui_device(int d) { if (now && d >= 0 && d < 3) now->device(Device(d)); }
void ui_answer(int ok) {              // « verbe\nraison »
    const size_t cut = in.find('\n');
    if (now) now->answer(in.substr(0, cut), ok != 0, cut == std::string::npos ? "" : in.substr(cut + 1));
}

const char* ui_poll() {
    out = "{\"changes\":[";
    if (now) {
        for (const Change& c : now->view().take()) {
            sep('[');
            out += '['; str(c.widget); out += ','; num(double(int(c.prop))); out += ',';
            if (c.prop == Prop::Text || c.prop == Prop::Style || c.prop == Prop::Image || c.prop == Prop::Tint || c.prop == Prop::About) str(c.text);
            else { num(c.a); if (c.prop == Prop::Place || c.prop == Prop::Size) { out += ','; num(c.b); } }
            out += ']';
        }
        out += "],\"requests\":[";
        for (const Request& r : now->requests()) {
            sep('[');
            out += '['; str(r.verb);
            for (auto& a : r.args) { out += ','; str(a); }
            out += ']';
        }
        out += "],\"cues\":[";
        for (auto& q : now->cues()) { sep('['); str(q); }
        out += "],\"edit\":";
        str(now->editing());
        const std::string world = now->scene();
        if (world != scene) { scene = world; out += ",\"scene\":" + (world.empty() ? "null" : world); }
        out += ",\"closing\":";
        out += now->closing() ? "true}" : "false}";
    } else out += "],\"requests\":[],\"cues\":[],\"edit\":\"\",\"closing\":false}";
    return out.c_str();
}

}  // extern "C"
