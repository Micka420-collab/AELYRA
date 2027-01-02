// Journal de voyage : les quêtes à gauche, la quête choisie au centre, sa carte à droite.
//
// Les lignes viennent de la vue du journal calculée par native/story. Les étapes à venir n'y figurent jamais,
// pour ne pas dévoiler l'histoire. Suivre une quête est une préférence d'affichage : rien n'est demandé au serveur.
#pragma once
#include "catalog.h"
#include "ui.h"

namespace aelyra::ui {

enum class QuestTab : uint8_t { Main, Side, Exploration, Count };
enum class QuestState : uint8_t { Done, Active, Open, Paused, Refused };   // mêmes noms que StoryBook::journal

struct QuestStep { std::string text; int count = 0, goal = 1; bool done = false; };
struct QuestReward { std::string item; int count = 1; };

struct QuestRow {
    std::string id, title, text, reason, zone, npc;
    QuestTab tab = QuestTab::Side;
    QuestState state = QuestState::Open;
    std::vector<QuestStep> steps;            // franchies, puis la courante ; jamais les suivantes
    std::vector<QuestReward> rewards;
    long long gold = 0;
    int level = 1, group = 1, order = 0;     // order : rang dans l'histoire, puis ordre d'achèvement
    bool risk = false;                       // l'étape courante se passe ou mène là où le sac et l'équipement porté sont en jeu
    bool unsure = false;                     // finie : une récompense dépendait de la voie d'alors, ou d'une quête jumelle déjà payée, et l'état ne dit plus laquelle
    bool located = false;
    double x = 0, y = 0;                     // but de l'étape courante, en mètres
};

class Journal : public Screen {
public:
    static constexpr int kRows = 12, kSteps = 6, kTiles = 4, kTrail = 40;
    explicit Journal(const Catalog& catalog);
    const char* id() const override { return "Journal"; }

    void quests(std::vector<QuestRow> rows);                          // remplace tout
    void patch(const std::vector<QuestRow>& rows);                    // remplace ou ajoute par identifiant
    void hero(const std::string& zone, double x, double y, double yaw);
    void trail(std::vector<std::pair<double, double>> points);        // chemin calculé par le jeu jusqu'au but
    void track(const std::string& quest);                             // vide : aucune quête suivie
    const std::string& tracked() const { return tracked_; }
    const std::string& chosen() const { return chosen_; }
    bool show(const std::string& quest);                              // ouvre le journal sur une quête
    void shelter(bool safe);                                          // en zone sûre, la table cache le monde ; dehors, on le voit

    bool act(Act action) override;
    bool mouse(Mouse event, const std::string& widget) override;
    void type(const std::string& field, const std::string& text) override;
    void refresh() override;
    bool feed(const std::string& what, const Json& data) override;    // quetes, changement, heros, chemin, suivie, montrer, abri

private:
    struct Line { QuestTab tab; int quest; };                         // quest = -1 : titre de section
    const Catalog& catalog_;
    std::vector<QuestRow> rows_;
    std::vector<Line> lines_;
    Focus focus_;
    std::string chosen_, tracked_, search_, hover_;
    bool open_[size_t(QuestTab::Count)] = {true, true, true};
    bool safe_ = true, history_ = false;                                            // montrer toutes les quêtes finies
    std::string hero_zone_;
    double hero_x_ = 0, hero_y_ = 0, hero_yaw_ = 0;
    std::vector<std::pair<double, double>> trail_;

    void rest() override { Screen::rest(); hover_.clear(); }
    const QuestRow* find(const std::string& id) const;
    const QuestRow* chosen_row() const { return find(chosen_); }
    void search(const std::string& text);
    void rebuild();                                                   // liste visible, choix conservé
    void follow_focus();
    bool press();
    bool jump(int direction);                                         // section suivante ou précédente
    void draw_list();
    void draw_page(const QuestRow* q);
    void draw_steps(const QuestRow* q);
    void draw_rewards(const QuestRow* q);
    void draw_map(const QuestRow* q);
    std::vector<QuestReward> tiles(const QuestRow& q) const;          // l'or d'abord, puis les objets
};

// Lecture d'une ligne au format des essais et du navigateur. Rend faux si une valeur est inconnue.
bool read_quest(const Json& row, QuestRow& out);

}  // namespace aelyra::ui
