// Quêtes, dialogues et choix du serveur d'AELYRA, sans dépendance à Unreal.
//
// Portage C++17 de tools/story/engine.py et de la lecture stricte de
// tools/story/data.py. Les deux versions lisent les mêmes données et doivent
// rendre les mêmes réponses : native/story/story_test.cpp rejoue
// tests/story/traces.json. Sans exception, sans RTTI et sans état global. Un
// StoryBook chargé ne change plus : plusieurs fils peuvent le lire ensemble.
#pragma once
#include <cstdint>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "combat/json.h"  // racine d'inclusion : native/

namespace aelyra {

// Toutes les clés doivent passer. Dans une clé, une seule valeur suffit, sauf `not_flag` (aucun marqueur
// présent), `not_outcome` (aucune de ces issues connue) et `undecided` (aucun choix encore tranché).
struct StoryWhen {
    bool any = false;  // faux : aucune condition, toujours vrai
    std::map<std::string, std::vector<std::string>> keys;
};

struct StoryWorld {
    int week = 52;
    std::map<std::string, std::string> outcomes;  // choix du serveur vers issue
};

struct StoryProgress {
    std::string step;
    int count = 0;
    bool operator==(const StoryProgress& o) const { return step == o.step && count == o.count; }
};

struct StoryState {
    std::string voie, lean = "none";
    int level = 1;
    std::set<std::string> flags, done;
    std::map<std::string, StoryProgress> active;
    std::map<std::string, int64_t> contributions;
    std::vector<std::string> items;  // récompenses reçues, dans l'ordre
    int64_t gold = 0;
};

// `text`, `label` et `objective` gardent leurs jetons : passer par fill_tokens avant de les afficher.
// Les lignes de journal(), elles, sont déjà prêtes.
struct StoryLine { std::string id, speaker, text; StoryWhen when; };

struct StoryOption {
    std::string id, label, lean;  // lean vide : la conviction ne change pas
    StoryWhen when;
    std::vector<std::string> sets;
    std::map<std::string, int64_t> world;
    std::vector<StoryLine> reply;
};

struct StoryStep {
    std::string id, kind, zone, npc, foe, dungeon, objective, scene_moment;  // vide : rien
    int count = 1;
    bool journal_hidden = false, risk_notice = false;
    StoryWhen when;
    std::vector<StoryLine> dialogue;
    std::vector<StoryOption> options;
};

struct StoryVariant { StoryWhen when; std::vector<std::string> items; };
struct StoryNote { std::string text; StoryWhen when; };

struct StoryQuest {
    // design/data/quests.json
    std::string id, title, zone, npc, kind, objective, special_reward;
    std::vector<std::string> needs;  // « requires » dans le JSON, mot réservé en C++20
    int min_level = 1, group_min = 1;
    std::vector<std::string> reward_items;
    int64_t reward_gold = 0;
    bool mandatory = false, repeatable = false;
    // design/data/quest_scripts
    std::string journal, chapter, summary, fallback, failure;  // journal : main, side ou exploration
    int opens_week = 1, group_target = 1, spawn_budget = 0;
    std::vector<StoryNote> summary_after;
    StoryWhen when;
    std::vector<std::string> requires_choice, sets;
    std::map<std::string, int64_t> world;
    std::vector<StoryVariant> reward_variants;
    std::vector<StoryStep> steps;
    // Calculés à la lecture
    std::vector<std::string> rivals;  // quêtes qui l'excluent : même semaine, même sorte de réserve
    std::vector<std::string> polls;   // choix du serveur dont une étape porte le bulletin : elle se ferme avec le vote
};

enum class StoryStatus { Done, Active, Open, Paused, Refused };

// Une quête telle que l'écran peut la montrer. Aucun champ ne révèle une étape à venir.
struct StoryRow {
    std::string quest_id, title, chapter, journal;
    StoryStatus status = StoryStatus::Refused;
    std::string reason;               // Refused et Paused : pourquoi ; Open et Active : vide, sauf si la quête ne paie plus
    std::string text;                 // texte du journal
    std::vector<std::string> passed;  // objectifs des étapes franchies, sauf ceux qui dépendaient de la voie ou de la conviction : l'état ne garde pas le trajet
    std::string step, objective;      // étape courante, vide si la quête n'est pas en cours
    int count = 0, total = 0;
    std::string zone, npc;            // ceux de l'étape courante, sinon ceux de la quête
    bool risk_notice = false;
    std::vector<std::string> reward_items, bonus_items;  // bonus : variantes qui s'appliqueraient maintenant ; une quête finie tait celles qui dépendaient de la voie
    int64_t reward_gold = 0;
};

class StoryBook {
public:
    // `tables` : nom de fichier sans extension vers contenu JSON. Il faut « quests »,
    // « lexicon » et chaque « quest_scripts/<chapitre> ». Les autres tables sont ignorées.
    // En cas d'erreur, le contenu précédent reste en place.
    bool load(const std::map<std::string, std::string>& tables, std::string& error);

    static bool matches(const StoryWhen& when, const StoryState& state, const StoryWorld& world);
    const StoryQuest* quest(const std::string& id) const;
    const std::vector<StoryQuest>& quests() const { return quests_; }
    const char* refusal(const StoryState& state, const std::string& quest, const StoryWorld& world) const;  // nullptr si la quête peut commencer
    const StoryStep* step(const StoryState& state, const std::string& quest) const;  // nullptr si non commencée ou inconnue des données
    std::vector<const StoryLine*> lines(const StoryState& state, const std::string& quest, const StoryWorld& world) const;
    std::vector<const StoryOption*> options(const StoryState& state, const std::string& quest, const StoryWorld& world) const;
    std::string summary(const StoryState& state, const std::string& quest, const StoryWorld& world) const;
    // Parmi les quêtes qui s'excluent, la première finie paie. Les autres se jouent, après un changement de voie ou de camp, pour leur histoire.
    static bool paid(const StoryState& state, const StoryQuest& quest);
    // Vrai quand la quête portait un bulletin et que le vote est clos : elle raconte ce que la ville a décidé, et ne pèse plus sur rien.
    static bool chronicle(const StoryQuest& quest, const StoryWorld& world);

    // Commandes : l'état reste intact en cas de refus.
    bool start(StoryState& state, const std::string& quest, const StoryWorld& world, std::string& error) const;
    // L'appelant nomme l'étape et le compteur qu'il a sous les yeux : un message rejoué ou en retard se fait refuser. `option` vide : aucun choix.
    // `party` est le nombre de personnes que le serveur a vues agir ensemble : il ne vient jamais de la demande d'un joueur.
    bool report(StoryState& state, const std::string& quest, const std::string& step, const std::string& option, const StoryWorld& world, int count, int party, std::string& error) const;
    bool change_voie(StoryState& state, const std::string& voie, const StoryWorld& world, std::string& error) const;
    // Remet sur une étape ouverte chaque quête dont l'étape vient de se refermer. À appeler quand la semaine avance ou qu'un choix est tranché.
    void refresh(StoryState& state, const StoryWorld& world) const;

    std::vector<StoryRow> journal(const StoryState& state, const StoryWorld& world) const;
    std::string fill_tokens(const std::string& text) const;  // {titan} et {titans} ; un jeton inconnu reste tel quel

private:
    std::vector<StoryQuest> quests_;
    std::map<std::string, size_t> index_;
    std::map<std::string, std::string> tokens_;

    void go_to(StoryState& state, const StoryQuest& quest, size_t at, const StoryWorld& world) const;
    StoryRow row(const StoryQuest& quest, const StoryState& state, const StoryWorld& world) const;
};

struct Ballot { std::string who, option; bool voted = false; int64_t points = 0; };  // who : le compte, jamais le personnage ; voted faux : abstention
struct Verdict {
    std::string outcome, reason;  // reason : empty, unready, tie ou majority
    std::map<std::string, int64_t> votes;
    int64_t prepared = 0, target = 0, participants = 0;  // participants : comptes qui ont préparé quelque chose
};

// Tranche un choix de server_choices.json. Mêmes bulletins, même résultat, quel que soit leur ordre.
// `expected` est le nombre de comptes actifs relevé à l'ouverture du vote. L'objectif en vient : un bulletin de plus ne rend jamais la ville moins prête.
bool resolve_choice(const Json& choice, const std::vector<Ballot>& ballots, int64_t expected, Verdict& out, std::string& error);

}  // namespace aelyra
