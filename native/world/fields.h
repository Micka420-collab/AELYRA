// Lecture stricte des tables de la carte. Un nombre absent, infini ou hors de ses bornes est refusé avant de construire quoi que
// ce soit, et le refus nomme le fichier, le lieu et le champ. Un pas nul ou négatif ferait tourner une boucle sans fin.
#pragma once
#include <cstdio>
#include <initializer_list>
#include <string>

#include "../combat/json.h"
#include "grid.h"

namespace aelyra::world {

struct Fields {
    std::string where;                       // « cities.json : city_ostrelle »
    std::string& error;

    bool refuse(const std::string& what) const { if (error.empty()) error = where + ", " + what; return false; }
    // Une clé mal écrite serait ignorée sans un mot, et ce qu'elle réglait avec elle.
    bool only(const Json& from, std::initializer_list<const char*> keys) const {
        for (auto& f : from.fields) {
            bool known = false;
            for (const char* k : keys) known = known || f.first == k;
            if (!known) return refuse("clé inconnue : " + f.first);
        }
        return true;
    }
    // `needed` faux : le champ peut manquer, et `out` garde sa valeur. Mais s'il est là, il doit être juste.
    bool number(const Json& from, const char* key, double lo, double hi, double& out, bool needed = true) const {
        const Json* f = from.find(key);
        if (!f) return !needed || refuse(std::string(key) + " manque");
        return value(*f, key, lo, hi, out);
    }
    bool whole(const Json& from, const char* key, int lo, int hi, int& out, bool needed = true) const {
        double v = out;
        if (!number(from, key, lo, hi, v, needed)) return false;
        if (v != std::floor(v)) return refuse(std::string(key) + " : un entier est attendu");
        out = int(v);
        return true;
    }
    bool pair(const Json& from, const char* key, double lo, double hi, double& a, double& b) const {
        const Json& v = from[key];
        if (v.kind != Json::Array || v.items.size() != 2) return refuse(std::string(key) + " : deux nombres sont attendus");
        return value(v.items[0], key, lo, hi, a) && value(v.items[1], key, lo, hi, b);
    }
    // Une plage : deux nombres dans l'ordre.
    bool range(const Json& from, const char* key, double lo, double hi, double& a, double& b) const {
        return pair(from, key, lo, hi, a, b) && (a <= b || refuse(std::string(key) + " : la plage est à l'envers"));
    }
    bool point(const Json& j, const char* key, double x, double y, V2& out) const {
        if (j.kind != Json::Array || j.items.size() != 2) return refuse(std::string(key) + " : deux nombres sont attendus");
        return value(j.items[0], key, -x, x, out.x) && value(j.items[1], key, -y, y, out.y);
    }
    bool yaw(const Json& from, const char* key, double& out) const {   // en degrés dans la table, en radians ici
        double deg = 0;
        if (!number(from, key, -360, 360, deg, false)) return false;
        out = deg * kPi / 180;
        return true;
    }
    // Une ligne de nombres, chacun dans ses bornes. `least` : combien il en faut au moins, tous si l'on ne dit rien.
    struct Span { double lo, hi; };
    bool row(const Json& j, const char* what, std::initializer_list<Span> spans, double* out, size_t least = 0) const {
        const size_t n = j.items.size();
        if (j.kind != Json::Array || n > spans.size() || n < (least ? least : spans.size())) return refuse(std::string(what) + " attendu");
        size_t i = 0;
        for (auto& s : spans) { if (i < n && !value(j.items[i], what, s.lo, s.hi, out[i])) return false; ++i; }
        return true;
    }
    // Une liste : présente, et jamais assez longue pour occuper la machine des heures.
    bool list(const Json& from, const char* key, size_t least, size_t most) const {
        const Json* f = from.find(key);
        if (!f) return least == 0 || refuse(std::string(key) + " manque");
        if (f->kind != Json::Array) return refuse(std::string(key) + " : une liste est attendue");
        if (f->items.size() < least || f->items.size() > most) return refuse(std::string(key) + " : de " + std::to_string(least) + " à " + std::to_string(most) + " lignes");
        return true;
    }
    bool flag(const Json& from, const char* key, bool& out) const {   // true ou false, sans guillemets
        const Json* f = from.find(key);
        if (!f) return true;
        if (f->kind != Json::Bool) return refuse(std::string(key) + " : true ou false est attendu");
        out = f->flag;
        return true;
    }
    bool word(const Json& from, const char* key, std::initializer_list<const char*> words, std::string& out, bool needed = true) const {
        const Json* f = from.find(key);
        if (!f) return !needed || refuse(std::string(key) + " manque");
        for (const char* w : words) if (f->kind == Json::String && f->str() == w) { out = w; return true; }
        return refuse(std::string(key) + " inconnu : " + f->str());
    }
    static bool color(const std::string& s) { return s.size() == 7 && s[0] == '#' && s.find_first_not_of("0123456789abcdefABCDEF", 1) == std::string::npos; }
    bool value(const Json& j, const std::string& key, double lo, double hi, double& out) const {
        if (j.kind != Json::Number) return refuse(key + " : un nombre est attendu");
        if (!(j.number >= lo && j.number <= hi)) {     // écrit ainsi, le test refuse aussi NaN
            char line[120];
            std::snprintf(line, sizeof line, " vaut %g, attendu entre %g et %g", j.number, lo, hi);
            return refuse(key + line);
        }
        out = j.number;
        return true;
    }
};

// Le premier nombre infini ou indéfini d'une table, avec son chemin. « 1e999 » est du JSON valide, mais aucun calcul n'y survit.
inline bool all_finite(const Json& j, const std::string& path, std::string& error) {
    if (j.kind == Json::Number && !(j.number - j.number == 0)) { error = path + " : le nombre n'est pas fini"; return false; }
    for (size_t i = 0; i < j.items.size(); ++i) if (!all_finite(j.items[i], path + "[" + std::to_string(i) + "]", error)) return false;
    for (auto& f : j.fields) if (!all_finite(f.second, path.empty() ? f.first : path + "." + f.first, error)) return false;
    return true;
}

}  // namespace aelyra::world
