// Patron de la Trame : combien de points, quels étages, et ce qui manque encore pour ouvrir un point.
//
// Le serveur et l'écran lisent ce même fichier. L'écran peut donc dire d'avance pourquoi un point reste fermé, avec les mots
// du serveur ; le serveur, lui, relit tout patron reçu et ne croit jamais l'écran. Ni effet, ni combat ici : seulement json.h.
#pragma once
#include <algorithm>
#include <array>
#include <string>
#include <vector>

#include "json.h"

namespace aelyra {

enum class Knot { Stitch, Motif, Seam, Master };

class Pattern {
public:
    struct Node {
        Knot kind = Knot::Stitch;
        int branch = -1, stratum = 0, left = -1, right = -1;  // une couture relie deux branches et n'est dans aucune
    };
    struct Gate { int level = 0, spent = 0; };
    // Points posés dans chaque branche, étage par étage. Les coutures ne comptent dans aucune.
    struct Held {
        std::vector<std::vector<int>> rows;
        std::vector<int> spent;
        int total = 0, masters = 0;
    };

    bool load(const Json& rules, std::string& error) {
        constexpr std::array<const char*, 4> kinds = {"stitch", "motif", "seam", "master"};
        per_level_ = int(rules["points_per_level"].num());
        masters_ = int(rules["masters_max"].num());
        strata_.clear();
        for (auto& s : rules["strata"].items) strata_.push_back({int(s["level"].num()), int(s["spent"].num())});
        seam_ = {int(rules["seam"]["level"].num()), int(rules["seam"]["spent"].num())};
        for (size_t k = 0; k < kinds.size(); ++k) ranks_[k] = int(rules["ranks"][kinds[k]].num());
        if (per_level_ < 1 || masters_ < 1 || strata_.empty() || seam_.level < 1) { error = "règles absentes"; return false; }
        for (int r : ranks_) if (r < 1 || r > 9) { error = "un rang tient en un chiffre"; return false; }
        return true;
    }

    // Points gagnés à ce niveau. Le niveau suffit à les recompter : rien d'autre ne les donne ni ne les reprend.
    int points(int level) const { return per_level_ * (level - 1); }
    int most(Knot kind) const { return ranks_[size_t(kind)]; }
    int masters() const { return masters_; }
    int strata() const { return int(strata_.size()); }
    const Gate& gate(const Node& n) const { return n.kind == Knot::Seam ? seam_ : strata_[size_t(n.stratum - 1)]; }
    // Un point dont la branche ou l'étage n'existe pas ferait lire à côté des tables : à vérifier au chargement.
    bool fits(const Node& n, int branches) const {
        if (n.kind == Knot::Seam) return n.left >= 0 && n.left < branches && n.right >= 0 && n.right < branches;
        return n.branch >= 0 && n.branch < branches && n.stratum >= 1 && n.stratum <= strata();
    }

    // Patron écrit vers un rang par point. Refuse tout ce qui n'est pas un chiffre simple.
    template <class Nodes>
    bool decode(const Nodes& nodes, const std::string& code, std::vector<int>& ranks, std::string& error) const {
        bool plain = code.size() <= nodes.size();
        for (char c : code) plain = plain && c >= '0' && c <= '9';
        if (!plain) { error = "Patron illisible"; return false; }
        ranks.assign(nodes.size(), 0);
        for (size_t i = 0; i < code.size(); ++i) {
            ranks[i] = code[i] - '0';
            if (ranks[i] > most(nodes[i].kind)) { error = "Rang trop haut"; return false; }
        }
        return true;
    }

    template <class Nodes>
    Held hold(const Nodes& nodes, int branches, const std::vector<int>& ranks) const {
        Held h;
        h.rows.assign(size_t(branches), std::vector<int>(strata_.size() + 1, 0));
        h.spent.assign(size_t(branches), 0);
        for (size_t i = 0; i < ranks.size(); ++i) {
            const Node& n = nodes[i];
            h.total += ranks[i];
            if (n.kind == Knot::Master) h.masters += ranks[i];
            if (n.kind == Knot::Seam) continue;
            h.rows[size_t(n.branch)][size_t(n.stratum)] += ranks[i];
            h.spent[size_t(n.branch)] += ranks[i];
        }
        return h;
    }

    // Ce point s'ouvre-t-il ? `why` dit ce qui manque : un niveau, ou des points plus bas dans la branche.
    bool opens(const Held& held, const Node& n, int level, std::string& why) const {
        const Gate& g = gate(n);
        if (level < g.level) { why = "Ce point s’ouvre au niveau " + std::to_string(g.level); return false; }
        const bool seam = n.kind == Knot::Seam;
        int have = 0;
        if (seam) have = std::min(held.spent[size_t(n.left)], held.spent[size_t(n.right)]);
        else for (int s = 1; s < n.stratum; ++s) have += held.rows[size_t(n.branch)][size_t(s)];  // un étage ne s'ouvre jamais lui-même
        if (have < g.spent) { why = "Il faut d’abord " + std::to_string(g.spent) + " points dans " + (seam ? "chacune des deux branches" : "cette branche"); return false; }
        return true;
    }

    template <class Nodes>
    bool check(const Nodes& nodes, int branches, int level, const std::vector<int>& ranks, std::string& error) const {
        const Held held = hold(nodes, branches, ranks);
        if (held.total > points(level)) { error = "Points insuffisants"; return false; }
        if (held.masters > masters_) { error = "Un seul maître-point à la fois"; return false; }
        for (size_t i = 0; i < ranks.size(); ++i) if (ranks[i] && !opens(held, nodes[i], level, error)) return false;
        return true;
    }

    // Le même patron sans les zéros de la fin : deux écritures du même arbre se gardent pareil.
    static std::string tidy(std::string code) {
        while (!code.empty() && code.back() == '0') code.pop_back();
        return code;
    }
    static std::string encode(const std::vector<int>& ranks) {
        std::string code;
        for (int r : ranks) code += char('0' + r);
        return tidy(std::move(code));
    }

private:
    std::vector<Gate> strata_;
    Gate seam_;
    int per_level_ = 0, masters_ = 0;
    std::array<int, 4> ranks_{};  // rangs permis par sorte de point
};

}  // namespace aelyra
