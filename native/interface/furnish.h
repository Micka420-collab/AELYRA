// Aménagement d'une salle : les règles de Estates.check_layout (tools/estate/housing.py), et de quoi viser une place permise.
//
// Repère d'une salle : mètres, origine au centre ; en entrant, x va vers la droite et z vers le fond. La porte est au milieu
// du mur z = −profondeur / 2. Le cap est en degrés, de x vers z. Le devant d'un meuble regarde son propre +z.
#pragma once
#include <map>
#include <string>
#include <vector>

#include "catalog.h"

namespace aelyra::ui {

struct Piece { double w = 0, d = 0; bool rug = false; };                    // emprise au sol ; un tapis passe sous les autres
struct Placed {
    std::string item;
    double x = 0, z = 0, yaw = 0;
    bool operator==(const Placed& o) const { return item == o.item && x == o.x && z == o.z && yaw == o.yaw; }
    bool operator!=(const Placed& o) const { return !(*this == o); }
};
using Layout = std::vector<Placed>;

struct Finish { std::string id, name, image; long long price = 0; };
struct Fixed { std::string name; double x = 0, z = 0, w = 0, d = 0; };      // ce que les murs tiennent : cheminée, escalier ; son nom vient avec son article
struct Room { std::string id, name; double w = 0, d = 0; int most = 0; long long price = 0; std::vector<Fixed> fixed{}; };
struct HomeRules {
    std::map<std::string, Piece> furniture;
    std::vector<Finish> walls, floors;                                      // la première de chaque liste est celle d'une salle neuve
    double door_w = 0, door_clear = 0;
    int most = 0;                                                           // LAYOUT_MAX
};

struct Point { double x = 0, z = 0; };
struct Box { Point at[4]; };
Box corners(double x, double z, double w, double d, double yaw);
bool overlap(const Box& p, const Box& q);

struct Verdict { std::string reason; int row = -1; Layout layout; bool ok() const { return reason.empty(); } };
// Même ordre, mêmes phrases et mêmes arrondis que le serveur. Une ligne illisible porte un nombre non fini.
Verdict check_layout(const HomeRules& rules, const Catalog& catalog, const Room& room, const Layout& layout);
// Deux personnes sont parties de `base` : `mine` est ici, `theirs` est ce que garde le serveur. Le tout garde le travail des deux, l'ordre de
// `mine`, puis ce que l'autre a posé. Un même meuble changé des deux côtés garde la place de `mine`, et son nom est dans `torn`.
struct Blend { Layout layout; std::vector<int> to; std::vector<std::string> torn; };   // to : nouveau rang de chaque ligne de `mine`, −1 si l'autre l'a ôtée
Blend blend(const Layout& base, const Layout& mine, const Layout& theirs);
Layout read_layout(const Json& rows);                                       // [[objet, x, z, cap], …]
std::string write_layout(const Layout& layout);
std::string decimal(double v);                                              // trois décimales au plus, sans zéros inutiles

double round3(double v);                                                    // round(v, 3) de Python
double turned(double yaw);                                                  // ramené entre 0 et 360, au millième
Point reach(const HomeRules& rules, const Room& room, const Placed& p);     // plus grands |x| et |z| permis à ce cap, au contact des murs
// Où une personne peut se tenir, sur le même quadrillage que way_in du serveur. Les meubles restent ; on en essaie un de plus à la fois.
class Floor {
public:
    Floor(const HomeRules& rules, const Room& room, const Layout& layout);
    bool open(const Box* more = nullptr) const;                             // passée la porte, on atteint au moins la moitié du sol libre
private:
    void stand(std::vector<char>& free, const Box& piece) const;            // ôte le sol que prend ce meuble, élargi d'une demi-personne
    double half_w_, half_d_, door_w_, door_clear_;
    int nx_ = 0, nz_ = 0;                                                   // zéro : salle démesurée, le serveur jugera seul
    std::vector<char> free_;
};
std::string blocker(const HomeRules& rules, const Room& room, const Layout& others, const Placed& p, std::vector<int>* touched = nullptr);
                                                                            // « mur », « bâti », « meuble », « porte », vide si la place est libre
}  // namespace aelyra::ui
