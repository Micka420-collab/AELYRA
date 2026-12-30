// Le contrôle d'une journée : relit chaque étape de chaque habitant et refuse ce qui casserait l'illusion ou le jeu.
#pragma once
#include <map>

#include "day.h"

namespace aelyra::life {

struct Audit {
    std::vector<std::string> faults;                       // vide si la journée tient debout
    int64_t legs = 0, walks = 0, metres = 0;               // de quoi juger si la ville vit
    double fastest = 0, jump = 0;                          // m/s, et le plus grand saut entre deux images
    double brushing = 0;                                   // part du temps dehors passée à moins de 30 cm de quelqu'un
    double outdoors[24] = {};                              // part des gens dehors, heure par heure
    std::map<std::string, int64_t> where;                  // qui frôle qui : deux passants, un passant et un banc…
    int64_t acts[256] = {};                                // secondes passées à chaque geste
};
// `step` : pas des images, en millisecondes. Plus il est fin, plus un saut bref a de chances d'être vu.
Audit audit(Town& town, int64_t day, Ms step = 500);

}  // namespace aelyra::life
