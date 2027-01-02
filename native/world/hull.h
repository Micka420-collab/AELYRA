// Ce qu'un relief ne sait pas faire : surplomber. La tête, le cou, l'épaule et le rebord de la carapace sont des volumes.
// Un volume est une distance signée ; on en tire la nappe où l'on marche, et un maillage pour les flancs et le dessous.
#pragma once
#include <functional>
#include <string>
#include <vector>

#include "../combat/json.h"
#include "mesh.h"

namespace aelyra::world {

// Ce que la matière doit savoir d'un point de la peau, de 0 à 1.
struct Skin { double horn = 0, mineral = 0, moss = 0, crease = 0, scale = 0, shell = 0; };

// Un point vu depuis le bord avant de la carapace.
struct RimSpot {
    double s = 0;       // position le long du bord, en mètres
    double d = 0;       // distance au bord : positive sur la carapace, négative dehors
    double z = 0;       // altitude du bord
    double lip = 0;     // avancée du surplomb à cet endroit, en mètres
    double edge = 0;    // la même sans les côtes ni les sillons : elle s'éteint aux deux bouts du bord
    double groove = 0;  // 0 à 1 : sillon entre deux côtes, où l'eau descend
    double belly = 0;   // 0 à 1 : bombé de la côte
    double reach = 1;   // longueur de la côte, du bord à la crête : courte, elle est raide
    int rib = -1;       // côte : numéro du sillon qui la borde à gauche
};

// L'avant de la carapace : un dôme de grandes côtes lisses, bordé d'écailles qui débordent sur le vide.
class Rim {
public:
    struct Point { V2 p, out; double z = 0, lip = 0, reach = 1, s = 0; };
    bool load(const Json& j, std::string& error);
    bool empty() const { return line_.empty(); }
    RimSpot spot(V2 p, uint32_t seed) const;
    double weight(V2 p) const;                                             // 1 sur l'avant, 0 sur le dos érodé
    double shell(V2 p, const RimSpot& r, double body, uint32_t seed) const;  // relief de la carapace, hors surplomb
    double slab(V3 p, const RimSpot& r, uint32_t seed, Skin* skin) const;    // distance à l'écaille qui déborde
    V2 at(double s, double d) const;                                       // du repère du bord au monde
    V2 gully(int notch, double d, uint32_t seed) const;                    // le fond d'un sillon, à une distance donnée du bord
    double level(double s) const;                                          // altitude du bord
    double facing(double s) const;                                         // lacet qui regarde vers le large
    double length() const { return line_.back().s; }
    const std::vector<double>& notches() const { return notch_; }
    const std::vector<Point>& line() const { return line_; }
    double crown(V2 p) const;                                              // altitude de la crête, lue le long de l'axe
    double rise = 0;
    V2 lo, hi;
    // Une cascade voulue : l'eau naît sur la couronne, suit un sillon et saute du rebord.
    struct Stream { std::string id, name; int notch = 0; double from = 0, width = 10, fall = 20; };
    std::vector<Stream> streams;

private:
    size_t find(double s) const;
    std::vector<Point> line_;
    std::vector<double> notch_;
    std::vector<double> swell_;  // par côte : ce que l'écaille gagne en hauteur à mi-pente
    std::vector<V2> crest_;  // x : distance le long de l'axe, y : altitude
    double groove_ = 0, skirt_ = 0;
    V2 join_a_, join_b_, axis_o_, axis_;
};

class Hull {
public:
    struct Ring { double b = 0, top = 0, bottom = 0, width = 0, mid = 0; };      // coupe de la tête, du museau vers l'arrière
    struct Neck { V3 p; double width = 0, up = 0, down = 0, arc = 0; V3 dir; };  // coupe du cou, de la nuque vers la carapace
    struct Limb { std::vector<V3> at; std::vector<double> r; V3 lo, hi; };       // épaule ou patte
    struct Eye { V3 p, gaze, up; double r = 0; };
    struct Lid { std::vector<V3> at, out; double width = 0, thick = 0, span = 0; std::vector<double> arc; V3 lo, hi; };  // écaille basse, roulée comme une paupière

    Rim rim;
    bool load(const Json& j, std::string& error);
    bool empty() const { return rings_.empty() && rim.empty(); }
    double dist(V3 p, Skin* skin = nullptr) const;  // distance signée approchée, en mètres, négative dedans
    double body(V3 p, Skin* skin = nullptr) const;  // sans le bord de la carapace
    std::vector<Eye> eyes() const;
    V3 head(V3 q) const;                            // du repère de la tête (recul, droite, haut) au monde
    V3 lo{0, 0, 0}, hi{0, 0, 0};                    // boîte de la tête, du cou et des membres
    void box(V3& a, V3& z) const;                   // la même, rebord compris : ce que la grille doit couvrir
    uint32_t seed = 1;

private:
    double skull(double b, double y, double v, Skin* skin) const;
    double neck(V3 p, Skin* skin) const;
    double limb(const Limb& l, V3 p, Skin* skin) const;
    double lid(const Lid& l, V3 p, Skin* skin) const;
    Ring ring(double b) const;
    double mouth(double b, double a) const;

    std::vector<Ring> rings_;
    std::vector<Neck> necks_;
    std::vector<Limb> limbs_;
    std::vector<Lid> lids_;
    std::vector<V2> mouth_;                         // la ligne de la bouche : recul, haut
    V3 nose_, eye_, nostril_;
    double eye_r_ = 1, scale_ = 1, sn_ = 0, cs_ = 1, sp_ = 0, cp_ = 1;
};

// Le volume échantillonné sur une grille, calée sur les nœuds du relief.
class Field {
public:
    double cell = 4;
    int n[3] = {0, 0, 0};
    V3 lo;
    std::vector<float> d;  // 1e6 loin dehors, -1e6 loin dedans
    void sample(const Hull& hull, double spacing, double floor);
    double at(V3 p) const;                 // interpolé
    float top(int i, int j) const;         // altitude de la nappe du haut, ou -1e6
    double lift(double x, double y, double* bottom = nullptr) const; // la même, entre les nœuds : exacte jusqu'au bord du surplomb ; `bottom` : le dessous de cette même couche
    bool empty() const { return d.empty(); }
    V3 node(int i, int j, int k) const { return {lo.x + i * cell, lo.y + j * cell, lo.z + k * cell}; }
};

// Ce que le sol fin recouvre, une valeur par colonne de la grille : la nappe du haut (-1e6 : rien ne la recouvre), l'altitude
// que la peau ne dépasse pas, et ce dont elle monte pour rejoindre une terrasse au bord du vide.
struct Cover { std::vector<float> top, lid, rise; std::vector<uint8_t> sheet; };  // sheet : 1 là où le sol se dessine

struct NetVertex { V3 p, n; Skin skin; double ao = 1; };
struct Net { std::vector<NetVertex> v; std::vector<uint32_t> idx; size_t folds = 0; };   // folds : plis que le tissage n'a pas su défaire, zéro attendu
// Filets de surface : un sommet par case traversée, une facette par arête franchie. `buried` : 255 là où le sol passe dessus.
Net weave(const Hull& hull, Field field, const Cover& cover, std::vector<uint8_t>& buried);
// Une barbe de mousse : elle pend de `p`, contre la peau qui regarde vers `out`.
struct Beard { V3 p; V2 out; double length = 8, width = 2; };
std::vector<Beard> beards(const Net& net, uint32_t seed);

}  // namespace aelyra::world
