// L'artisanat vu par l'écran « Atelier » : le livre des règles, ses textes, et ce que le serveur dit de la personne.
//
// Le livre est celui du serveur, le même fichier (native/zone/craft.cpp) : un prix, une matière qui manque ou ce que donnera un
// geste s'annoncent donc avant de payer, et la réponse ne surprend pas. Rien ne se décide ici. `why` dit dans quel ordre, et avec
// quels mots, le serveur refuserait ; ce qui dépend du lieu, de la ville ou du groupe arrive déjà écrit dans l'état.
#pragma once
#include <map>
#include <set>
#include <string>
#include <vector>

#include "../zone/craft.h"
#include "catalog.h"

namespace aelyra::ui::craft {

using Pile = CraftBook::Pile;
using Recipe = CraftBook::Recipe;

struct Words { std::string name, text; };
struct Step { std::string name, text, seam, component, city, npc; };             // une des cinq trempes, racontée. `seam` : sa couture ; `npc` : qui la pose
struct Process {                                                                // un procédé perdu, et le composant qu'il rend plus généreux
    std::string id, name, text, item, recipe, city;
    int tier = 0;
    long long fee = 0;
    std::vector<std::string> among;
};

// Ce que le serveur dit. Un refus vide veut dire « possible ici ».
struct Deal { int bps = 10000; std::string shut; };                             // une trempe : part du prix demandée, et refus dû au lieu
struct Try { std::vector<std::string> order; int placed = 0, strayed = 0; };
struct Quest { std::string shut; bool known = false, taught = false; std::vector<Try> tries; };   // un procédé, pour cette personne
struct First { std::string who; long long at = 0; bool mine = false; };         // premier nom gravé dans ce monde

struct Bench {
    long long gold = 0;
    int level = 1, left = 0, tries = 0;                                         // ouvrages et essais encore permis aujourd'hui
    std::map<std::string, long long> bag;
    std::vector<std::string> worn;                                              // pièces portées ; vide si le serveur n'en dit rien
    ::aelyra::Craft hands;                                                      // métiers, chefs-d'œuvre et ouvrage en cours
    std::map<std::string, int> holds;                                           // gestes que l'on aurait ici, par métier
    std::map<std::string, std::string> shut;                                    // demande -> refus dû au lieu
    std::vector<Deal> deals;
    std::map<std::string, Quest> quests;
    std::set<std::string> done;                                                 // recettes déjà réussies
    std::map<std::string, First> firsts;                                        // « master:recette », « temper:pièce », « lost:procédé »
};

// Ce que rend un ouvrage posé tel quel.
struct Outcome { std::string recipe, grade, item; long long qty = 0; std::vector<Pile> back; };

class CraftDesk {
public:
    explicit CraftDesk(const Catalog& catalog) : catalog_(&catalog) {}

    // {tables: {recipes, crafts, equipment, estate, npcs}, gardees: [pièces du premier jour], premiere: points d'une recette inédite}
    bool load(const Json& data, std::string& error);
    bool read(const Json& data);                                                // l'état ; faux, sans rien changer, si une valeur est fausse
    bool ready() const { return ready_; }
    const CraftBook& book() const { return book_; }
    const Bench& bench() const { return bench_; }
    const Work* work() const { return bench_.hands.work.recipe.empty() ? nullptr : &bench_.hands.work; }

    // -- les mots
    const std::string& text(const std::string& key) const { return look(texts_, key); }              // temper, undo, work, lost
    const Words& mood(const std::string& id) const { return look(moods_, id); }
    const Words& act(const std::string& id, const std::string& trade) const { return id == "sign" ? look(signs_, trade) : look(acts_, id); }
    const Words& grade(const std::string& id) const { return look(grades_, id); }
    const std::vector<Step>& steps() const { return steps_; }
    const std::vector<Process>& processes() const { return processes_; }
    const Process* process(const std::string& id) const;
    int first_points() const { return first_points_; }

    // -- ce que l'on a, et ce que l'on sait faire
    long long held(const std::string& item) const;
    bool wears(const std::string& item) const;
    int skill(const std::string& trade) const { return CraftBook::skill(bench_.hands, trade); }
    long long made(const std::string& trade) const;
    static long long gate(int level) { return 5LL * level * level; }             // recettes qui ouvrent le niveau suivant
    std::string missing(const std::string& item) const { return "Il manque : " + catalog_->item(item).name; }
    int times(const Recipe& r, long long most) const;                            // fournées que le sac et la bourse permettent, sans dépasser `most`
    long long yields(const Recipe& r) const;                                     // pièces par fournée, procédé retrouvé compris
    const Recipe* maker(const std::string& item) const;                          // la recette qui donne cet objet
    bool gear(const std::string& item) const;                                    // se trempe ou se démonte
    bool step(const std::string& item, Tempering& out, std::string& error) const;     // au prix demandé ici à cette personne
    bool stage(const std::string& item, int tier, Tempering& out) const;         // n'importe quel palier de cette pièce, pour voir loin
    int most(const std::string& item) const;                                     // trempes que cette pièce supporte
    const First* first(const std::string& feat) const;
    int slots() const { return slots_; }
    int lost_skill(const Process& p) const;                                      // niveau qu'il faut pour essayer
    int tries_kept() const { return kept_; }
    int teach_days() const { return teach_; }                                    // jours avant qu'un maître enseigne un procédé retrouvé
    int again() const { return again_; }                                         // ce que perd un geste fait deux fois de suite
    int extra() const { return extra_; }                                         // pièces de plus par fournée pour qui connaît le procédé

    Outcome outcome(const Work& work) const;
    // Plus haut rang encore possible si chaque humeur à venir est la bonne. Un espoir, pas une promesse.
    int hope(const Work& work) const;
    int rank(const Work& work) const;

    // Raison du refus, ou vide : mêmes règles, même ordre et mêmes mots que le serveur.
    std::string why(const std::string& verb, const std::vector<std::string>& args) const;

private:
    template <class T> static const T& look(const std::map<std::string, T>& table, const std::string& id) {
        static const T none{};
        const auto it = table.find(id);
        return it == table.end() ? none : it->second;
    }
    std::string spend(const Recipe& r, long long count) const;
    std::string able(const Recipe* r, const std::string& count, long long most, long long& n) const;

    const Catalog* catalog_;
    CraftBook book_;
    Bench bench_;
    bool ready_ = false;
    int first_points_ = 0, slots_ = 0, min_skill_ = 0, extra_ = 0, kept_ = 0, teach_ = 0, again_ = 0;
    std::map<std::string, std::string> texts_;
    std::map<std::string, Words> moods_, acts_, signs_, grades_;
    std::vector<Step> steps_;
    std::vector<Process> processes_;
    std::map<std::string, std::string> maker_;                                   // objet -> recette
};

std::string one_argument(const std::vector<std::string>& list);                  // une liste dans un seul argument : ["a","b"]

}  // namespace aelyra::ui::craft
