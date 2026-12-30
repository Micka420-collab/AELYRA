// Guilde, équipe et voix : qui est là, qui peut quoi, l'or partagé, les victoires, et qui s'entend.
//
// Les rangs, leurs droits et les limites viennent des données (design/data/estate.json, economy.json, voice.json). L'écran s'en sert
// pour expliquer d'avance un refus ; le serveur (tools/estate/guild.py, truce.py, voice.py) décide seul.
#pragma once
#include <array>
#include <optional>
#include <set>

#include "pieces.h"

namespace aelyra::ui {

struct Rank { std::string id, name; std::set<std::string> rights; long long per_day = 0; bool unlimited = false; };   // per_day : or retiré par jour
struct GuildRules {
    std::vector<Rank> ranks;                                      // du plus haut au plus bas
    long long price = 0, two_keys = 0;                            // fonder ; or par jour au-delà duquel il faut deux personnes
    int seats = 0, name_min = 0, name_max = 0, truce_delay = 0;   // places sans quartier général ; lettres d'un nom ; secondes avant que la protection tombe
    double share = 0;                                             // part du groupe qui donne une victoire à la guilde
    long long season = 0;                                         // secondes avant qu'un rang neuf signe
    int piles = 0;                                                // piles qu'une personne sort du coffre par jour ; 0 : inconnu
    std::string truce_text, voice_text;
    int voice_level = 1, voice_window = 0, voice_reports = 0;     // niveau, secondes pour signaler une voix entendue, signalements par jour
    std::map<std::string, std::string> bosses;
};
struct GuildMember {
    std::string id, rank;
    int level = 0;                                                // 0 : inconnu
    long long since = 0;
    int online = -1;                                              // −1 : inconnu
    std::string class_id;
    long long signs = 0;                                          // heure à partir de laquelle ce rang signe et retire une grosse somme ; 0 : depuis toujours, ou inconnue
    bool twin = false;                                            // un autre de mes personnages : une seule personne ne signe pas deux fois
};
struct GuildGuest { std::string id; long long until = 0; };
struct GuildRequest { std::string id, who; long long gold = 0, until = 0; };
struct GuildMove { long long at = 0, amount = 0; std::string who, item, why, with; };   // item vide : de l'or. with : qui a signé
struct Victory { std::string boss; long long first = 0, count = 0; double best = 0; std::vector<std::string> party; };
struct GuildState {
    std::string id, name, quarters;                               // quarters : nom du quartier général, vide s'il n'y en a pas
    long long gold = 0, custody = 0, coming = 0;                  // custody : frais de garde de la semaine. coming : or d'une vente, encore en route
    long long taken_day = 0, taken = 0, built = 0;                // or sorti par moi ce jour-là, dans ma bourse ou pour bâtir
    long long piles_day = 0, piles = 0;                           // piles que j'ai sorties du coffre ce jour-là
    long long watched = 0;                                        // qui signait vient de partir : au-delà de deux clés, rien ne sort seul avant cette heure
    bool locked = false;                                          // mon compte est verrouillé, jusqu'à `opens` ; 0 : tant que je ne demande rien
    long long opens = 0;
    int seats = 0, plinths = 0, estates = 0, animals = 0, coffers = 0;
    std::vector<GuildMember> members;
    std::vector<GuildGuest> guests;
    std::vector<GuildRequest> requests;
    std::map<std::string, long long> chest;
    std::vector<GuildMove> moves;                                 // du plus récent au plus ancien
    std::vector<Victory> victories;
    std::vector<std::string> shown;                               // victoires exposées, dans l'ordre des socles
};
struct GuildInvite { std::string id, name; int members = 0, seats = 0; long long until = 0; };
struct Mate { std::string id; int level = 0; bool hurts = false; std::string class_id; };   // hurts : Truces.may_hurt entre elle et moi, en ce moment
struct Truce { std::array<long long, 2> open = {0, 0}; long long fighting_until = 0; std::string zone; bool allowed = false; long long shield = 0; };   // équipe, guilde : 0 protégé. shield : fin de la protection d'arrivée
struct VoiceMode { std::string id, name; double metres = 0; bool allowed = true; };
struct Speaker { std::string id, mode; int level = 0; double gain = 0; long long heard = 0; };   // mode vide : ne parle pas en ce moment
struct VoiceState {
    bool on = false, foes = false;
    std::string talking;                                          // ma voix en ce moment
    long long silenced_until = 0;
    std::vector<VoiceMode> modes;
    std::vector<Speaker> speakers;
    std::set<std::string> muted, blocked, reported;
};

class Guild final : public Board {
public:
    enum Tab : int { Team, Members, Treasury, Trophies, Voices, kTabs };
    static constexpr int kRows = 9, kPeople = 8, kActions = 4, kTills = 3, kRequests = 3, kCols = 5, kLines = 4, kMoves = 9, kModes = 3;

    explicit Guild(const Catalog& catalog);
    const char* id() const override { return "Guilde"; }
    bool feed(const std::string& what, const Json& data) override;

    // Après ces fonctions, refresh() montre le résultat.
    void rules(const GuildRules& rules) { rules_ = rules; }
    void hero(const std::string& id, const std::string& name, const std::string& class_id, int level);
    void names(const std::map<std::string, std::string>& names) { names_ = names; }   // identifiant → nom affiché ; à défaut, ce qui suit « c: »
    void purse(long long gold, const std::map<std::string, long long>& bag);
    void guild(const GuildState& state);                          // id vide : sans guilde
    void invites(const std::vector<GuildInvite>& list) { offers_ = list; list_all(); }
    void team(const std::vector<Mate>& mates) { mates_ = mates; list_all(); }
    void truce(const Truce& truce) { truce_ = truce; }
    void voice(const VoiceState& voice) { voice_ = voice; list_all(); }
    void voice_mode(const std::string& mode) { mode_ = mode; }    // celui que la touche « parler » emploie

    void show(int tab);
    bool show_person(const std::string& id);                      // sa fiche dans la guilde, sinon dans la voix ; faux pour soi-même
    int tab() const { return tab_; }
    std::string chosen() const;                                   // personne, victoire ou invitation dont on lit la fiche

    // Mêmes calculs que tools/estate/guild.py, comparés à lui sur des centaines de guildes (tests/guild.cpp).
    std::vector<std::string> signers(const std::string& who, bool later = false) const;   // qui peut signer pour elle ; later : qui ne le peut pas encore, le plus proche d'abord
    long long drawable() const;                                   // or que je peux retirer seul, tout de suite
    long long takeable(const std::string& item) const;            // exemplaires que je peux encore prendre au coffre aujourd'hui

protected:
    void answered(const Demand& sent, bool ok, const std::string& reason) override;
    void settle() override;
    void draw() override;
    bool press(const std::string& zone, int index) override;
    bool second(const std::string& zone, int index) override;
    bool key(Act action) override;
    void wrote(const std::string& field, const std::string& text) override;
    void confirmed(const std::string& tag, long long value) override;
    std::string dialog_note(const std::string& tag, long long value) override;
    void tick() override;

private:
    // Un bouton et, s'il est impossible, la raison : courte à côté de lui, entière quand on appuie quand même.
    struct Deed { std::string text, why; bool shown = true; std::string full{}; };

    bool joined() const { return !guild_.id.empty(); }
    bool table() const { return joined() && (tab_ == Members || tab_ == Trophies); }
    bool list_of_people() const { return tab_ == Team || tab_ == Voices || (!joined() && tab_ != Team); }
    std::string name(const std::string& id) const;
    const GuildMember* member(const std::string& id) const;
    const Rank& rank(const std::string& id) const;
    const Rank& mine() const;
    int order(const std::string& rank) const;
    std::string need(const char* right) const;                    // vide si mon rang le permet, sinon le rang qu'il faut
    bool locked() const { return guild_.locked && (!guild_.opens || now_ < guild_.opens); }
    bool shut(Deed& deed) const;                                  // éteint par mon rang, ou par le verrou de mon compte
    long long spent() const { return guild_.taken_day == now_ / 86400 ? guild_.taken + guild_.built : 0; }
    long long drawn() const { return guild_.taken_day == now_ / 86400 ? guild_.taken : 0; }
    long long piles_left() const;                                 // −1 : je n'ai pas de limite
    std::string accord(const std::string& who) const;             // « Ondine peut signer maintenant, Halcyon demain vers 9 h. »
    std::string consequence(const std::string& who, const std::string& to) const;   // dite avant de changer un rang ; to vide : exclure
    std::string bounds() const;                                   // ce qui limite un retrait maintenant
    std::string when(long long at) const;                         // « demain vers 9 h »
    std::string rights(const Rank& rank, const std::string& lead = "") const;   // « Droits du rang Recrue : déposer… », ou ce début et la liste en bref
    const Victory* victory(const std::string& boss) const;
    int plinth(const std::string& boss) const;                    // −1 : pas exposée
    const std::vector<std::string>& wanted() const;               // les socles tels que je les ai demandés, même avant la réponse
    const Demand* pending(const std::string& verb) const;         // dernière demande de ce genre qui peut encore recevoir sa réponse
    const Speaker* speaker(const std::string& id) const;
    bool recent(const Speaker* s) const { return s && now_ - s->heard <= rules_.voice_window; }

    void list_all();
    bool seek(const std::string& id);                             // ouvre sa fiche de voix, même si elle ne parle pas
    void keep(const std::string& zone, std::vector<std::string>& rows, std::vector<std::string> next);
    std::vector<std::string> people() const;
    const std::string& at(const std::string& zone, const std::vector<std::string>& rows) const;
    const GuildRequest* request() const;
    std::string shelf_item() const;
    void question(const std::string& title, const std::string& text, const std::string& yes, std::vector<std::string> request, bool danger = false, long long high = 0, long long value = 1);
    bool refuse(const std::string& why);
    bool refuse(const Deed& deed) { return refuse(deed.full.empty() ? deed.why : deed.full); }
    bool here(const std::string& zone) const { return device_ == Device::Touch || focus_.on(zone); }   // au doigt, rien ne montre un autre groupe

    Deed deed(int index) const;                                   // les boutons de la fiche de droite
    Deed till(int index) const;
    Deed sign(int index) const;
    Deed nearest() const;                                         // inviter, ou chercher une personne
    Deed leaving() const;
    Deed shelf() const;
    Deed founding() const;
    bool act_deed(int index);
    bool act_till(int index);
    bool act_sign(int index);
    void set_rank(const std::string& who, const Rank& to);
    bool exhibit(const std::string& boss, int step);              // 0 : exposer ou ranger ; −1 : avancer d'un socle
    void depart();                                            // question avant de quitter la guilde

    void draw_deed(const std::string& widget, const Deed& deed, bool lit);
    void draw_table();
    void draw_people();
    void draw_truce();
    void draw_card();
    void draw_treasury();
    void draw_voice();
    void draw_clock();                                            // tout ce qui dépend de l'heure dans l'onglet ouvert
    std::string ago(long long at) const;
    std::string left(long long until) const;

    GuildRules rules_;
    GuildState guild_;
    std::vector<GuildInvite> offers_;
    std::vector<Mate> mates_;
    Truce truce_;
    VoiceState voice_;
    std::string me_, my_name_, my_class_, mode_, typed_, found_name_, sought_;   // sought_ : personne cherchée par son nom
    std::map<std::string, std::string> names_;
    std::map<std::string, long long> bag_;
    std::vector<std::string> rows_, people_, shelf_, asks_;       // contenu des listes : identifiants
    std::optional<std::vector<std::string>> placed_;              // socles acceptés par le serveur, dont l'état n'est pas encore arrivé
    long long gold_ = 0, next_ = 0;                               // next_ : prochaine heure qui change autre chose qu'une durée
    int level_ = 1, tab_ = Team;
    bool from_bag_ = false;                                       // la grille montre mon sac au lieu du coffre
    static constexpr double kTableRun = 346, kPeopleRun = 372, kRequestRun = 92, kShelfRun = 236, kMovesRun = 400;   // course des curseurs, comme dans la fiche
};

}  // namespace aelyra::ui
