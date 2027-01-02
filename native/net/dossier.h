// Le dossier d'une personne : ce qu'un serveur de zone confie au suivant, par le Royaume. C++17, sans exception, sans Unreal.
//
// Le moteur de zone dit quoi emporter (`Passage`, dans native/zone/realm.h) ; ici, on l'écrit en octets et on le relit. Le Royaume ne
// lit jamais ces octets : il garde les plus récents et les donne au serveur suivant.
//
//   en jeu, toutes les 30 s    copy(realm, nom, trip.passage)                                 puis  lien.keep(..., write(trip))
//   au départ                  realm.leave(corps), realm.depart(nom, trip.passage, erreur)    puis  lien.left(..., write(trip))
//   à l'arrivée                read(octets, nom, trip), choisir l'endroit                     puis  arrive(realm, nom, fiche, &trip.passage, ...)
//
// Le nom, le corps, l'apparence et le niveau n'y sont pas : la fiche du grand livre les dit, et aucune zone ne se les passe à une autre.
#pragma once
#include <string>
#include <string_view>

#include "contract.h"
#include "zone/realm.h"

namespace aelyra::net {

struct Trip {
    Passage passage;
    std::string region;    // où la personne se tenait, dans quelle région. Vide : aucun endroit à retrouver, comme dans un donjon
    Spot at;
    std::string extra;     // à l'hôte : ce qu'il veut retrouver et que le moteur ne connaît pas. 4096 octets au plus
};

// Copie d'une personne, en jeu ou non, sans y toucher : ce que `leave` puis `depart` rendraient en ce moment.
bool copy(const Realm& realm, const std::string& key, Passage& out);

// Vide si le dossier dépasse ce qu'un message peut porter (16 Ko). Une année de jeu entière en demande dix. Le lien ne remplace jamais
// un dossier par un vide : la dernière copie reste.
std::string write(const Trip& trip);

// Faux si les octets sont abîmés ou viennent d'une version plus récente du jeu ; `out` est alors intact. Ne pas faire entrer la
// personne sans son dossier, qu'elle perdrait : la renvoyer, il repart comme il est venu. `key` : la personne qui arrive. Un dossier
// ne dit pas de qui il est, et ne peut donc rien donner à quelqu'un d'autre.
bool read(std::string_view bytes, const std::string& key, Trip& out);

// Fait entrer quelqu'un avec son dossier, ou sans (`passage` nul : il commence, avec sa tenue de départ). Rend son corps, ou 0.
//
// L'école et la voie viennent du dossier, qui sait ce qu'il tenait en main ; à défaut, de la fiche. Ce que cette zone gardait d'un
// passage plus ancien est oublié. D'une version du jeu à la suivante, un objet, une étape ou une recette peut disparaître : ce que
// ces règles ne connaissent plus est retiré, dit dans `lost` pour le journal, et tout le reste est gardé.
Id arrive(Realm& realm, const std::string& key, const Hero& card, const Passage* passage, const Spot& at, bool driven,
          std::vector<std::string>& lost, std::string& error);

}  // namespace aelyra::net
