// Le jeu de construction d'Oréa : chaque module d'une ruine ou d'un village devient un maillage.
#pragma once
#include "mesh.h"
#include "world.h"

namespace aelyra::world {

// Un module, dans le repère du chantier. detail 0 : complet ; 1 : silhouette, pour les lointains.
void build_piece(Builder& b, const Piece& p, V3 origin, int detail);

bool city_piece(Builder& b, const Piece& p, Rng& r, int detail);  // les modules de la ville haute ; faux si la pièce n'en est pas une
void stone_span(Builder& b, const Crossing& c, V3 reach, int detail);  // viaduc : `reach` va d'un bout à l'autre, dans son repère

Mesh pieces_mesh(const std::vector<Piece>& pieces, V3 origin, int detail);
Mesh crossing_mesh(const Crossing& c, V3 origin, int detail);  // passerelle sur le vide ou sur l'eau
Mesh arch_mesh(bool second, int detail);                       // une moitié d'Arche-sœur, passage selon x
Mesh gate_mesh(bool ford, int detail);                         // seuil d'une zone entre joueurs, passage selon x
Mesh door_mesh(const std::string& theme, int detail);          // entrée de donjon, ouverte vers -x
Mesh fence_mesh(const Plot& p, int detail);                    // limites d'un terrain, portail côté +y
Mesh find_mesh(const std::string& tier);                       // trouvaille
Mesh node_mesh(const std::string& kind, int variant);          // ressource à récolter
Mesh dungeon_mesh(const Dungeon& d, int detail);               // toutes les salles d'un donjon, origine à l'entrée
V3 dungeon_origin(const Dungeon& d);

}  // namespace aelyra::world
