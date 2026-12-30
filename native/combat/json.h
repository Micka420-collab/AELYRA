// Lecteur JSON minimal pour les données d'AELYRA. C++17, sans exception ni RTTI.
#pragma once
#include <cstdlib>
#include <string>
#include <utility>
#include <vector>

namespace aelyra {

struct Json {
    enum Kind { Null, Bool, Number, String, Array, Object } kind = Null;
    bool flag = false;
    double number = 0;
    std::string text;
    std::vector<Json> items;                           // Array
    std::vector<std::pair<std::string, Json>> fields;  // Object, ordre du fichier conservé

    // Définis après la classe : en C++20, Clang veut un type complet pour détruire `fields`.
    Json();
    Json(const Json&);
    Json(Json&&) noexcept;
    Json& operator=(const Json&);
    Json& operator=(Json&&) noexcept;
    ~Json();

    const Json* find(const std::string& key) const {
        for (auto& f : fields) if (f.first == key) return &f.second;
        return nullptr;
    }
    Json* find(const std::string& key) { return const_cast<Json*>(static_cast<const Json*>(this)->find(key)); }
    const Json& operator[](const std::string& key) const {
        static const Json none;
        const Json* f = find(key);
        return f ? *f : none;
    }
    void set(const std::string& key, const Json& value) {
        if (Json* f = find(key)) *f = value;
        else fields.emplace_back(key, value);
    }
    double num(double fallback = 0) const { return kind == Number ? number : fallback; }
    const std::string& str() const { return text; }
    bool truthy() const { return kind == Bool && flag; }
};

inline Json::Json() = default;
inline Json::Json(const Json&) = default;
inline Json::Json(Json&&) noexcept = default;
inline Json& Json::operator=(const Json&) = default;
inline Json& Json::operator=(Json&&) noexcept = default;
inline Json::~Json() = default;

class JsonReader {
public:
    // Rend false si le texte est invalide. Profondeur bornée contre les données hostiles.
    static bool parse(const std::string& source, Json& out) {
        JsonReader r(source);
        if (!r.value(out, 0)) return false;
        r.space();
        return r.p == r.end;
    }

private:
    explicit JsonReader(const std::string& s) : p(s.c_str()), end(s.c_str() + s.size()) {}
    const char* p;
    const char* end;

    void space() { while (p < end && (*p == ' ' || *p == '\n' || *p == '\r' || *p == '\t')) ++p; }
    bool word(const char* w) {
        const char* q = p;
        for (; *w; ++w, ++q) if (q >= end || *q != *w) return false;
        p = q;
        return true;
    }
    static int hex(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    }
    bool string(std::string& out) {
        if (p >= end || *p != '"') return false;
        for (++p; p < end && *p != '"'; ++p) {
            if (*p != '\\') { out += *p; continue; }
            if (++p >= end) return false;
            switch (*p) {
                case 'n': out += '\n'; break;
                case 't': out += '\t'; break;
                case 'r': out += '\r'; break;
                case 'b': out += '\b'; break;
                case 'f': out += '\f'; break;
                case 'u': {
                    if (end - p < 5) return false;
                    unsigned code = 0;
                    for (int i = 1; i <= 4; ++i) {
                        int h = hex(p[i]);
                        if (h < 0) return false;
                        code = code * 16 + unsigned(h);
                    }
                    p += 4;
                    if (code >= 0xD800 && code <= 0xDFFF) return false;  // données écrites en UTF-8 direct
                    if (code < 0x80) out += char(code);
                    else if (code < 0x800) { out += char(0xC0 | code >> 6); out += char(0x80 | (code & 63)); }
                    else { out += char(0xE0 | code >> 12); out += char(0x80 | (code >> 6 & 63)); out += char(0x80 | (code & 63)); }
                    break;
                }
                case '"': case '\\': case '/': out += *p; break;
                default: return false;
            }
        }
        if (p >= end) return false;
        ++p;
        return true;
    }
    bool value(Json& out, int depth) {
        if (depth > 64) return false;
        space();
        if (p >= end) return false;
        if (*p == '{') {
            out.kind = Json::Object;
            ++p; space();
            if (p < end && *p == '}') { ++p; return true; }
            while (true) {
                space();
                std::string key;
                if (!string(key)) return false;
                space();
                if (p >= end || *p++ != ':') return false;
                out.fields.emplace_back(std::move(key), Json());
                if (!value(out.fields.back().second, depth + 1)) return false;
                space();
                if (p >= end) return false;
                if (*p == ',') { ++p; continue; }
                return *p++ == '}';
            }
        }
        if (*p == '[') {
            out.kind = Json::Array;
            ++p; space();
            if (p < end && *p == ']') { ++p; return true; }
            while (true) {
                out.items.emplace_back();
                if (!value(out.items.back(), depth + 1)) return false;
                space();
                if (p >= end) return false;
                if (*p == ',') { ++p; continue; }
                return *p++ == ']';
            }
        }
        if (*p == '"') { out.kind = Json::String; return string(out.text); }
        if (word("true")) { out.kind = Json::Bool; out.flag = true; return true; }
        if (word("false")) { out.kind = Json::Bool; return true; }
        if (word("null")) return true;
        if (*p != '-' && (*p < '0' || *p > '9')) return false;
        char* stop = nullptr;
        out.number = std::strtod(p, &stop);  // la chaîne source se termine par un zéro
        if (stop == p || stop > end) return false;
        p = stop;
        out.kind = Json::Number;
        return true;
    }
};

}  // namespace aelyra
