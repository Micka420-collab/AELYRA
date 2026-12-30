#include "zone/ledger.h"

namespace aelyra {
namespace {

template <class M, class K>
void add(M& table, const K& key, int64_t delta) {
    auto it = table.emplace(key, 0).first;
    it->second += delta;
    if (it->second == 0) table.erase(it);  // un porteur vide ne pèse rien
}

}  // namespace

void Ledger::shift(const Transfer& t, int64_t amount) {
    if (t.item.empty()) {
        if (t.from.empty()) minted_ += amount; else add(gold_, t.from, -amount);
        if (t.to.empty()) minted_ -= amount; else add(gold_, t.to, amount);
    } else {
        if (t.from.empty()) add(made_, t.item, amount); else add(held_, Key(t.from, t.item), -amount);
        if (t.to.empty()) add(made_, t.item, -amount); else add(held_, Key(t.to, t.item), amount);
    }
}

bool Ledger::one(const Transfer& t, std::string& error) {
    const Item* item = nullptr;
    if (!t.item.empty()) {
        auto found = items_.find(t.item);
        if (found == items_.end()) { error = "Objet inconnu"; return false; }
        item = &found->second;
    }
    // Zéro pièce d'or est une demande vide ; zéro objet est une erreur, comme dans la référence.
    if (t.amount < (item ? 1 : 0) || t.amount > kMaxAmount) { error = "Quantité invalide"; return false; }
    if (!t.from.empty()) {
        if (!item && gold(t.from) < t.amount && t.from != t.to) { error = "Or insuffisant"; return false; }
        if (item && count(t.from, t.item) < t.amount && t.from != t.to) { error = "Il manque : " + item->name; return false; }
    }
    return true;
}

bool Ledger::apply(const std::vector<Transfer>& moves, std::string& error) {
    size_t done = 0;
    for (; done < moves.size(); ++done) {
        if (!one(moves[done], error)) break;
        if (moves[done].from != moves[done].to) shift(moves[done], moves[done].amount);
    }
    if (done < moves.size()) {
        while (done-- > 0) if (moves[done].from != moves[done].to) shift(moves[done], -moves[done].amount);
        return false;
    }
    for (auto& t : moves) {
        if (t.from == t.to || t.amount == 0) continue;
        log.emplace_back(now, t);
        if (journal) journal(now, t);
    }
    while (log.size() > keep) log.pop_front();
    return true;
}

int64_t Ledger::gold(const std::string& holder) const {
    auto it = gold_.find(holder);
    return it == gold_.end() ? 0 : it->second;
}

int64_t Ledger::count(const std::string& holder, const std::string& item) const {
    auto it = held_.find(Key(holder, item));
    return it == held_.end() ? 0 : it->second;
}

std::map<std::string, int64_t> Ledger::content(const std::string& holder) const {
    std::map<std::string, int64_t> out;
    for (auto it = held_.lower_bound(Key(holder, "")); it != held_.end() && it->first.first == holder; ++it) out[it->first.second] = it->second;
    return out;
}

int64_t Ledger::piles(const std::string& holder) const {
    int64_t out = 0;
    for (auto& row : content(holder)) {
        int64_t stack = items_.at(row.first).stack;
        out += (row.second + stack - 1) / stack;
    }
    return out;
}

std::vector<std::string> Ledger::audit() const {
    std::vector<std::string> bad;
    int64_t total = 0;
    bool negative = false;
    for (auto& row : gold_) { total += row.second; negative |= row.second < 0; }
    if (total != minted_) bad.push_back("or créé ou perdu hors journal");
    std::map<std::string, int64_t> held;
    for (auto& row : held_) { held[row.first.second] += row.second; negative |= row.second < 0; }
    if (negative) bad.push_back("solde négatif");
    if (held != made_) bad.push_back("objet doublé ou perdu");
    return bad;
}

}  // namespace aelyra
