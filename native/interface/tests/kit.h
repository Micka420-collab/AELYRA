// Outils communs aux essais des écrans : fiche lue, changements vérifiés, gestes au hasard.
#pragma once
#include <functional>
#include <random>
#include <set>
#include <string>

#include "../catalog.h"
#include "../ui.h"

namespace aelyra::ui::test {

void check(bool ok, const std::string& what);

struct Node { std::string type; bool hit = false, turns = false; std::set<std::string> styles; };
using Sheet = std::map<std::string, Node>;

// Ce qu'un essai d'écran reçoit : le catalogue, sa fiche et ses données d'essai.
struct Case {
    const Catalog& catalog;
    const Json& data;
    const Sheet& sheet;
    const Json& pools;                 // nombre de cases de chaque groupe dans la fiche
    unsigned seed;
    int pool(const std::string& name) const { return int(pools[name].num(-1)); }
};

// Applique les changements comme le ferait l'hôte, et refuse ce que la fiche ne sait pas montrer.
void verify(Screen& screen, const Sheet& sheet, const std::string& when);
bool on(Screen& screen, const std::string& widget);                          // visible
std::string text(Screen& screen, const std::string& widget);
std::string style(Screen& screen, const std::string& widget);
// `count` gestes au hasard, clavier et souris, sur les widgets de la fiche. `each` est appelé après chacun.
void shake(Screen& screen, const Case& c, std::mt19937& dice, int count, const std::string& when, const std::vector<std::string>& words = {""},
           const std::function<void()>& each = nullptr);

}  // namespace aelyra::ui::test
