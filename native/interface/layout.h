// Fiche d'écran lue une fois : l'arbre de widgets d'un fichier design/interface/<Ecran>.json, vérifié et prêt à construire.
//
// Unreal construit ses widgets à partir de cet arbre (UAelyraEcran). Tout ce qui peut se vérifier sans moteur l'est ici.
#pragma once
#include <cstdint>
#include <map>
#include <string>
#include <vector>

#include "../combat/json.h"

namespace aelyra::ui {

struct Paint { float r = 1, g = 1, b = 1, a = 1; };                 // sRGB, entre 0 et 1 ; l'hôte convertit en linéaire

enum class Kind : uint8_t { Canvas, Overlay, Row, Column, Size, Scroll, Scale, Image, Text, Bar, Field };
enum class Side : uint8_t { Fill, Start, Center, End };

struct Font { float size = 17; bool bold = false, italic = false; Paint color; };

// Un état nommé. Seuls les champs présents changent.
struct Look {
    bool has_image = false, has_color = false, has_opacity = false, has_tint = false, has_scale = false;
    std::string image;
    Paint color, tint;
    float opacity = 1, scale = 1;
};

struct Slot {
    float x = 0, y = 0, w = 0, h = 0, pivot_x = 0, pivot_y = 0, grow = 0;
    bool sized_w = false, sized_h = false;                          // sinon la taille vient du contenu
    float pad[4] = {0, 0, 0, 0};                                    // gauche, haut, droite, bas
    Side across = Side::Fill, down = Side::Fill;
    int z = 0;
};

// Entrée en scène et battement d'un widget, joués par l'hôte chaque fois qu'il paraît. Temps en millisecondes, distances en points.
struct Motion {
    float after = 0, ms = 0, x = 0, y = 0, scale = 1;               // l'entrée : ms à 0 s'il n'y en a pas
    float beat = 0, low = 1;                                        // le battement : beat à 0 s'il n'y en a pas
    bool moves() const { return ms > 0 || beat > 0; }
};
struct Pose { float x = 0, y = 0, scale = 1, opacity = 1; bool done = true; };   // done : plus rien ne bougera
Pose pose(const Motion& motion, double since);                      // `since` : millisecondes depuis que le widget est visible

struct Node {
    Kind kind = Kind::Canvas;
    std::string name, image, text, font, hint, start;               // start : état de départ
    Slot slot;
    float w = 0, h = 0, wrap = 0, opacity = 1;
    int lines = 0, max = 0, parent = -1;
    Side justify = Side::Start;
    bool shown = true, hit = false, turns = false, slider = false, stick = false, clip = false, explore = false, shadow = false, ellipsis = false, has_color = false, has_tint = false;
    Paint color, tint;
    Motion motion;
    std::map<std::string, Look> looks;
    std::vector<int> children;
};

struct Layout {
    std::string screen;
    float width = 0, height = 0;
    bool floats = false;                                            // se pose sur le jeu sans prendre la main
    std::map<std::string, Font> fonts;
    std::map<std::string, int> pools;
    std::vector<Node> nodes;                                        // nodes[0] est la racine ; un parent précède toujours ses enfants
    std::map<std::string, int> named;
    std::vector<int> hits;                                          // widgets qui reçoivent la souris, du dessous vers le dessus

    // Faux, avec la raison, si la fiche ne peut pas être construite. Rien n'est gardé dans ce cas.
    bool load(const Json& data, std::string& error);
};

// Images, d'après design/interface/images.json. Tailles en points de maquette, marges en fraction : gauche, haut, droite, bas.
// `bleed` : ce que l'ombre et la lueur débordent de la case du widget, en points, pour une image à sa taille normale.
// `uv` : part utile d'un fichier dont les dimensions sont des puissances de deux, du coin haut gauche au coin bas droit.
struct Picture { float w = 0, h = 0, uv[4] = {0, 0, 1, 1}; bool sliced = false; float slice[4] = {0, 0, 0, 0}, bleed[4] = {0, 0, 0, 0}; };

// Où dessiner une image pour que sa partie visible remplisse une case de w × h points. Plus petite que sa taille normale,
// une image étirable réduit ses bords d'un seul facteur : ils ne se croisent jamais et gardent leur forme.
struct Frame { float x[4] = {0, 0, 0, 0}, y[4] = {0, 0, 0, 0}, u[4] = {0, 0, 0, 0}, v[4] = {0, 0, 0, 0}; int cells = 1; };   // cells : 1 ou 3 par côté
Frame frame(const Picture& picture, float w, float h);

bool load_pictures(const Json& data, std::map<std::string, Picture>& out, std::string& error);

bool parse_color(const std::string& text, Paint& out);              // « #F5DCAE » ou « #F5DCAE80 »

}  // namespace aelyra::ui
