// Messages entre services : le pendant C++ de server/wire.py. C++17, sans exception, sans RTTI, sans Unreal.
//
// Une donnée hostile est refusée, jamais réparée : la première erreur éteint `ok`, et plus rien n'est lu ensuite.
#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace aelyra::net {

constexpr size_t kDepth = 8, kNodes = 4096, kText = 4096, kKey = 64;  // bornes d'une valeur libre

// Argument ou résultat dont la forme dépend de la commande.
struct Value {
    enum Kind : uint8_t { Null, Bool, Int, Real, Text, List, Map } kind = Null;
    bool flag = false;
    int64_t integer = 0;
    double real = 0;
    std::string text;
    std::vector<Value> items;
    std::vector<std::pair<std::string, Value>> fields;

    Value() = default;
    static Value of(bool v) { Value x; x.kind = Bool; x.flag = v; return x; }
    static Value of(int64_t v) { Value x; x.kind = Int; x.integer = v; return x; }
    static Value of(int v) { return of(int64_t(v)); }
    static Value of(double v) { Value x; x.kind = Real; x.real = v; return x; }
    static Value of(std::string v) { Value x; x.kind = Text; x.text = std::move(v); return x; }
    static Value of(const char* v) { return of(std::string(v)); }
    static Value list(std::vector<Value> v) { Value x; x.kind = List; x.items = std::move(v); return x; }
    static Value map(std::vector<std::pair<std::string, Value>> v) { Value x; x.kind = Map; x.fields = std::move(v); return x; }
    const Value* find(std::string_view key) const {
        for (auto& f : fields) if (f.first == key) return &f.second;
        return nullptr;
    }
};

inline bool utf8(std::string_view s) {
    for (size_t i = 0; i < s.size();) {
        const uint8_t a = uint8_t(s[i]);
        size_t n = a < 0x80 ? 1 : a >= 0xC2 && a < 0xE0 ? 2 : a >= 0xE0 && a < 0xF0 ? 3 : a >= 0xF0 && a < 0xF5 ? 4 : 0;
        if (!n || i + n > s.size()) return false;
        for (size_t k = 1; k < n; ++k) if ((uint8_t(s[i + k]) & 0xC0) != 0x80) return false;
        const uint8_t b = n > 1 ? uint8_t(s[i + 1]) : 0;
        if ((a == 0xE0 && b < 0xA0) || (a == 0xED && b > 0x9F) || (a == 0xF0 && b < 0x90) || (a == 0xF4 && b > 0x8F)) return false;
        i += n;
    }
    return true;
}
// Ni infini, ni « pas un nombre ». Lu sur les bits : compilé en calcul rapide, comme l'est souvent Unreal, `std::isfinite` répond toujours oui.
inline bool finite(float v) { uint32_t u; std::memcpy(&u, &v, 4); return (u & 0x7F800000u) != 0x7F800000u; }
inline bool finite(double v) { uint64_t u; std::memcpy(&u, &v, 8); return (u >> 52 & 0x7FF) != 0x7FF; }

// Raccourcit un texte destiné à l'écran, sans couper un caractère.
inline std::string clip(std::string_view s, size_t limit) {
    size_t n = s.size() < limit ? s.size() : limit;
    while (n && n < s.size() && (uint8_t(s[n]) & 0xC0) == 0x80) --n;
    return std::string(s.substr(0, n));
}

class Writer {
public:
    std::string out;
    bool ok = true;

    void put(uint8_t v) { out += char(v); }
    void put(bool v) { out += char(v); }
    void put(uint16_t v) { little(v); }
    void put(uint32_t v) { little(v); }
    void put(uint64_t v) { little(v); }
    void put(int64_t v) { little(uint64_t(v)); }
    void put(float v) { uint32_t u; std::memcpy(&u, &v, 4); ok = ok && finite(v); little(u); }
    void put(double v) { uint64_t u; std::memcpy(&u, &v, 8); ok = ok && finite(v); little(u); }
    void count(size_t n, size_t limit) {
        if (n > limit) { ok = false; return; }
        if (limit < 256) put(uint8_t(n)); else put(uint16_t(n));
    }
    void bytes(std::string_view v, size_t limit) { count(v.size(), limit); if (ok) out.append(v); }
    void text(std::string_view v, size_t limit) { ok = ok && utf8(v); bytes(v, limit); }
    template <size_t N> void raw(const std::array<uint8_t, N>& v) { out.append(reinterpret_cast<const char*>(v.data()), N); }
    void put(const Value& v) { size_t left = kNodes; value(v, 0, left); }

private:
    template <class T> void little(T v) { for (size_t i = 0; i < sizeof(T); ++i) out += char(uint8_t(v >> (8 * i))); }
    void value(const Value& v, size_t depth, size_t& left) {
        if (!ok || !left || depth > kDepth) { ok = false; return; }
        --left;
        switch (v.kind) {
            case Value::Null: put(uint8_t(0)); return;
            case Value::Bool: put(uint8_t(v.flag ? 2 : 1)); return;
            case Value::Int: {
                put(uint8_t(3));
                uint64_t z = (uint64_t(v.integer) << 1) ^ (v.integer < 0 ? ~uint64_t(0) : 0);
                for (; z > 127; z >>= 7) put(uint8_t(z | 128));
                put(uint8_t(z));
                return;
            }
            case Value::Real: put(uint8_t(4)); put(v.real); return;
            case Value::Text: put(uint8_t(5)); text(v.text, kText); return;
            case Value::List:
                put(uint8_t(6)); count(v.items.size(), kNodes);
                for (auto& x : v.items) value(x, depth + 1, left);
                return;
            case Value::Map:
                put(uint8_t(7)); count(v.fields.size(), kNodes);
                for (size_t i = 0; i < v.fields.size(); ++i) {
                    for (size_t k = 0; k < i; ++k) ok = ok && v.fields[k].first != v.fields[i].first;
                    text(v.fields[i].first, kKey);
                    value(v.fields[i].second, depth + 1, left);
                }
                return;
        }
        ok = false;
    }
};

class Reader {
public:
    bool ok = true;

    explicit Reader(std::string_view bytes) : left_(bytes) {}
    void fail() { ok = false; }
    bool done() const { return ok && left_.empty(); }

    void get(uint8_t& v) { std::string_view b = cut(1); if (ok) v = uint8_t(b[0]); }
    void get(bool& v) { uint8_t b = 0; get(b); if (b > 1) ok = false; else v = b; }
    void get(uint16_t& v) { v = little<uint16_t>(); }
    void get(uint32_t& v) { v = little<uint32_t>(); }
    void get(uint64_t& v) { v = little<uint64_t>(); }
    void get(int64_t& v) { v = int64_t(little<uint64_t>()); }
    void get(float& v) { const uint32_t u = little<uint32_t>(); std::memcpy(&v, &u, 4); ok = ok && finite(v); }
    void get(double& v) { const uint64_t u = little<uint64_t>(); std::memcpy(&v, &u, 8); ok = ok && finite(v); }
    // Longueur d'une suite, vérifiée avant d'être crue. Zéro après une erreur.
    size_t count(size_t limit) {
        size_t n = 0;
        if (limit < 256) { uint8_t b = 0; get(b); n = b; } else { uint16_t b = 0; get(b); n = b; }
        if (n > limit) ok = false;
        return ok ? n : 0;
    }
    void bytes(std::string& v, size_t limit) { const size_t n = count(limit); v.assign(cut(n)); }
    void text(std::string& v, size_t limit) { bytes(v, limit); ok = ok && utf8(v); }
    template <size_t N> void raw(std::array<uint8_t, N>& v) { std::string_view b = cut(N); if (ok) std::memcpy(v.data(), b.data(), N); }
    void get(Value& v) { size_t left = kNodes; value(v, 0, left); }

private:
    std::string_view left_;
    std::string_view cut(size_t n) {
        if (!ok || n > left_.size()) { ok = false; return {}; }
        std::string_view head = left_.substr(0, n);
        left_.remove_prefix(n);
        return head;
    }
    template <class T> T little() {
        std::string_view b = cut(sizeof(T));
        T v = 0;
        if (ok) for (size_t i = 0; i < sizeof(T); ++i) v = T(v | T(T(uint8_t(b[i])) << (8 * i)));
        return v;
    }
    void value(Value& v, size_t depth, size_t& left) {
        if (!ok || !left || depth > kDepth) { ok = false; return; }
        --left;
        uint8_t tag = 0;
        get(tag);
        if (!ok) return;
        switch (tag) {
            case 0: return;
            case 1: case 2: v.kind = Value::Bool; v.flag = tag == 2; return;
            case 3: {
                uint64_t z = 0;
                for (unsigned shift = 0;; shift += 7) {
                    uint8_t b = 0;
                    get(b);
                    // Une seule écriture possible, et jamais plus de 64 bits.
                    if (!ok || (shift == 63 && b > 1) || (shift && !b)) { ok = false; return; }
                    z |= uint64_t(b & 127) << shift;
                    if (b < 128) break;
                }
                v.kind = Value::Int;
                v.integer = int64_t((z >> 1) ^ (z & 1 ? ~uint64_t(0) : 0));
                return;
            }
            case 4: v.kind = Value::Real; get(v.real); return;
            case 5: v.kind = Value::Text; text(v.text, kText); return;
            case 6: {
                v.kind = Value::List;
                size_t n = count(kNodes);
                if (n > left) { ok = false; return; }
                for (; n && ok; --n) { v.items.emplace_back(); value(v.items.back(), depth + 1, left); }
                return;
            }
            case 7: {
                v.kind = Value::Map;
                size_t n = count(kNodes);
                if (n > left) { ok = false; return; }
                for (; n && ok; --n) {
                    std::string key;
                    text(key, kKey);
                    if (!ok || v.find(key)) { ok = false; return; }
                    v.fields.emplace_back(std::move(key), Value());
                    value(v.fields.back().second, depth + 1, left);
                }
                return;
            }
            default: ok = false;
        }
    }
};

}  // namespace aelyra::net
