// Lire sans rien deviner ce qu'envoie l'hôte : un nombre hors bornes ou un nom vide fait tout refuser.
// Et deux tournures partagées par les écrans qui comptent les secondes et répètent les mots du serveur.
#pragma once
#include <algorithm>
#include <cmath>

#include "pieces.h"

namespace aelyra::ui {

struct Strict {
    static constexpr long long kNever = 9000000000000000LL;
    bool ok = true;
    long long whole(const Json& j, long long low = 0, long long high = kNever) {
        const double v = j.num(-1e18);
        if (!(v >= double(low) && v <= double(high)) || v != std::floor(v)) { ok = false; return 0; }
        return static_cast<long long>(v);
    }
    int small(const Json& j, int low = 0, int high = 1000000) { return int(whole(j, low, high)); }
    bool flag(const Json& j) { if (j.kind != Json::Bool) ok = false; return j.truthy(); }
    std::string word(const Json& j) { if (j.str().empty()) ok = false; return j.str(); }
    std::string maybe(const Json& j) { if (j.kind != Json::String) ok = false; return j.str(); }
    const Json& list(const Json& j) { if (j.kind != Json::Array) ok = false; return j; }
    const Json& table(const Json& j) { if (j.kind != Json::Object) ok = false; return j; }
    std::vector<std::string> words(const Json& j) { std::vector<std::string> out; for (auto& x : list(j).items) out.push_back(word(x)); return out; }
};

inline std::string sentence(const std::string& text) { return text.empty() || text.back() == '.' ? text : text + "."; }
inline std::string remaining(long long until, long long now) { return until - now < 60 ? number(std::max(0LL, until - now)) + "\u00A0s" : duration(until - now); }   // la dernière minute se compte en secondes

}  // namespace aelyra::ui
