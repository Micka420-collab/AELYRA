// Préférences de cet appareil : ce que la table des réglages permet, ce qui est en vigueur et ce qui est gardé.
//
// Les mêmes règles que Hote, dans tools/interface/reglages.py ; host_test.cpp compare les deux. Rien n'est appliqué ici : le jeu
// lit live() et règle Unreal, puis écrit kept().
#pragma once
#include "../settings.h"

namespace aelyra::ui {

class Preferences {
public:
    using Values = std::map<std::string, std::string>;
    // Une touche de la table, en touches d'Unreal : la même place d'un clavier à l'autre, et le bouton à tenir avec.
    struct Keys { std::string held; std::vector<std::string> any; };

    bool load(const Json& table);
    // Ce que l'appareil permet, et peut changer en route. Une raison donnée à la valeur vide ferme tout le réglage : il prend sa
    // valeur de départ, et retrouve celle de la personne si le jeu le rouvre.
    void machine(const Machine& machine);
    const Machine& machine() const { return machine_; }
    Values defaults() const;
    // Au démarrage : une valeur absente, inconnue ou devenue impossible laisse celle de départ.
    void restore(const Values& saved) { saved_ = saved; settle(); }

    bool possible(const std::string& key, const std::string& value) const;
    bool closed(const std::string& key) const { return !refused(key, "").empty(); }
    // « regler » applique et garde, « essayer » applique seulement. Rend la raison d'un refus, vide si c'est fait.
    std::string request(const std::string& verb, const std::string& key, const std::string& value);
    bool abandon();                                               // fin d'un essai que personne n'a gardé ; vrai s'il y en avait un
    const Values& live() const { return live_; }
    const Values& kept() const { return kept_; }
    const std::string& value(const std::string& key) const;

    std::vector<std::string> settings() const;                    // clés de la table, sans les touches
    std::vector<std::string> actions() const;
    std::vector<std::string> names() const;                       // toutes les touches que la table nomme, pour retrouver leur écriture
    std::string read(const std::string& key) const;               // nom de la table pour une touche d'Unreal : « & » est le 1 d'un AZERTY
    Keys keys(const std::string& value) const;
    std::string label(const std::string& value) const;            // « Maj », « LT + X » ; vide si aucune touche n'est choisie
    std::string owner(const std::string& key) const;              // action dont c'est la touche de départ, vide sinon
    bool taken(const std::string& key) const;                     // une action du jeu a choisi cette touche
    bool leads(const std::string& key) const;                     // se tient avec une autre : seule, elle ne dit rien encore

private:
    std::string refused(const std::string& key, const std::string& value) const;
    bool allowed(const std::string& key, const std::string& value) const;
    const Json* row(const char* list, const char* id, const std::string& key) const;
    void settle();

    Json table_;
    Machine machine_;
    Values live_, kept_, saved_;                                  // saved_ : ce que la personne a choisi, même fermé aujourd'hui
};

}  // namespace aelyra::ui
