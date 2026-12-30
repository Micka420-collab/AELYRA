// Ce que le jeu calcule pour nourrir les écrans, à partir des règles communes de native/zone et native/story.
//
// Rien n'est décidé ici : on met en forme ce que le serveur a déjà dit, pour les fonctions typées de chaque écran.
// Compilé dans Unreal, et comparé aux données d'essai de tools/interface par host_test.cpp.
#pragma once
#include "../inventory.h"
#include "../journal.h"
#include "zone/library.h"

namespace aelyra::ui {

// Toutes les quêtes, dans l'ordre de l'histoire. Une étape à venir n'y figure jamais.
std::vector<QuestRow> quest_rows(const Library& rules, const StoryState& state, const StoryWorld& world);

// Chiffres du personnage tel qu'il est équipé, et ce que chaque pièce qu'il peut porter apporte dans son emplacement.
bool gear_figures(const Library& rules, const Build& build, Figures& now, std::map<std::string, Boost>& boosts, std::string& error);

bool safe_zone(const Library& rules, const std::string& zone);
// Zone de l'objet posé le plus proche, en mètres ; vide si le lieu est inconnu.
std::string zone_at(const Place* place, double x, double y);

}  // namespace aelyra::ui
