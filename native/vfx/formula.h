// Petites formules des fiches d'effets, par exemple « 7.5*(1-.55*rampe(.09,.4,t)) ».
// Elles sont vérifiées puis traduites une fois au chargement : aucune mémoire n'est demandée pendant le jeu,
// une formule ne peut ni boucler ni lire ailleurs que dans ses variables, et ne rend jamais qu'un nombre fini, entre -FAR_OUT et FAR_OUT.
// C++17, sans exception ni RTTI.
#pragma once
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace aelyra {
namespace vfx {

// Variables lues par les fiches. L'ordre suit VAR_NAMES dans formula.cpp.
enum Var : uint8_t {
    VAR_T,       // t     : secondes depuis le début de la phase
    VAR_A,       // a     : secondes depuis l'apparition de la couche
    VAR_U,       // u     : part de vie de la couche, 0 à 1
    VAR_F,       // f     : secondes depuis la fin demandée (zone fermée, incantation coupée), 0 avant
    VAR_I,       // i     : numéro de la copie
    VAR_N,       // n     : nombre de copies
    VAR_H1, VAR_H2, VAR_H3, VAR_H4,  // h1 à h4 : hasard propre à la copie, 0 à 1
    VAR_D,       // D     : durée de l'incantation
    VAR_R,       // R     : rayon, en mètres
    VAR_L,       // L     : portée ou longueur
    VAR_W,       // W     : largeur
    VAR_ANG,     // ang   : ouverture d'un cône, en radians
    VAR_P,       // P     : puissance, 1 pour un coup ordinaire
    VAR_S,       // S     : taille du corps qui frappe, 1 pour un humain
    VAR_SC,      // SC    : taille du corps touché
    VAR_DIST,    // dist  : distance entre celui qui frappe et la cible
    VAR_V,       // V     : durée d'une zone ou d'un état
    VAR_CA, VAR_CO, VAR_CR, VAR_CC, VAR_CT,  // coupe de l'arme : ca angle de départ, co ouverture, cr rayon, cc creux, ct avancée de la tête
    VAR_Q,       // q     : niveau de détail, 0 à 4
    VAR_COUNT
};
const char* var_name(int v);
const float FAR_OUT = 1e5f;  // aucune valeur d'une fiche ne sort de là : cent kilomètres, ou mille fois la plus vive des lumières

struct Op {
    uint8_t code;
    uint8_t arg;
    float value;
};

// Une constante n'a pas d'instructions : count vaut 0 et value la donne.
struct Formula {
    uint32_t first = 0;
    uint16_t count = 0;
    float value = 0;
    bool constant() const { return count == 0; }
};

using Macros = std::vector<std::pair<std::string, Formula>>;

class FormulaBook {
public:
    // Rend false et explique dans error si le texte est refusé. Les noms de macros passent avant les variables.
    bool compile(const std::string& text, const Macros& macros, Formula& out, std::string& error);
    float eval(const Formula& f, const float* vars) const;
    uint32_t uses(const Formula& f) const;  // un bit par variable lue : 1 << VAR_T, …
    size_t size() const { return ops_.size(); }

private:
    std::vector<Op> ops_;
};

// Fonctions communes aux formules et au moteur.
float hash01(float p);
float ramp(float a, float b, float x);
float smooth(float a, float b, float x);

}  // namespace vfx
}  // namespace aelyra
