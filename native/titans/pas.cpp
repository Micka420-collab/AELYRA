// Où sont les pattes d'un Titan, d'après la Ronde elle-même : le modèle ne devine rien, il demande au moteur du jeu.
//
//     pas tables.json titan_ostrelle 360 361.5 ...      une ligne JSON par instant, en secondes du serveur
//
// Tout est rendu deux fois : dans le monde (x est, y sud, z haut) et dans le repère du corps, x vers la tête, y vers tribord.
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <string>

#include "../world/ronde.h"

using namespace aelyra;
using namespace aelyra::world;

namespace {

void point(const char* nom, V3 p, const char* fin) { std::printf("\"%s\":[%.5f,%.5f,%.5f]%s", nom, p.x, p.y, p.z, fin); }

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) { std::fprintf(stderr, "usage : pas tables.json titan heure...\n"); return 2; }
    std::ifstream f(argv[1], std::ios::binary);
    const std::string texte((std::istreambuf_iterator<char>(f)), {});
    Json tables;
    if (!JsonReader::parse(texte, tables)) { std::fprintf(stderr, "JSON invalide : %s\n", argv[1]); return 2; }
    Ronde r;
    if (!r.load(tables["ronde"], tables["zones"])) { std::fprintf(stderr, "%s\n", r.error.c_str()); return 2; }
    const int w = r.find(argv[2]);
    if (w < 0) { std::fprintf(stderr, "Titan inconnu : %s\n", argv[2]); return 2; }
    std::vector<Foot> pattes;
    for (int a = 3; a < argc; ++a) {
        const double t = std::atof(argv[a]);
        const Pose p = r.pose(w, t);
        r.feet(w, t, pattes);
        const Call& c = r.walkers[size_t(w)].calls[size_t(p.call)];
        std::printf("{\"t\":%.4f,\"s\":%.5f,\"foulee\":%.6f,\"vitesse\":%.6f,\"arret\":%s,\"lieu\":\"%s\",\"cap\":%.9f,\"tangage\":%.9f,\"roulis\":%.9f,", t, p.s, r.walkers[size_t(w)].stride, p.speed,
                    p.halted ? "true" : "false", r.stops[size_t(c.stop)].id.c_str(), p.yaw, p.pitch, p.roll);
        point("corps", p.p, ",\"pattes\":[");
        for (size_t i = 0; i < pattes.size(); ++i) {
            const Foot& x = pattes[i];
            std::printf("%s{\"pose\":%s,\"pas\":%.6f,\"cap\":%.9f,\"tangage\":%.9f,", i ? "," : "", x.down ? "true" : "false", x.swing, x.yaw - p.yaw, x.pitch);
            point("hanche", Ronde::to_local(p, x.hip), ","); point("genou", Ronde::to_local(p, x.knee), ",");
            point("cheville", Ronde::to_local(p, x.ankle), ","); point("sole", Ronde::to_local(p, x.sole), ","); point("sole_monde", x.sole, "}");
        }
        std::printf("]}\n");
    }
    return 0;
}
