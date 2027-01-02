#include "formula.h"

#include <cmath>

namespace aelyra {
namespace vfx {
namespace {

const char* const VAR_NAMES[VAR_COUNT] = {"t", "a", "u", "f", "i", "n", "h1", "h2", "h3", "h4", "D", "R", "L", "W", "ang", "P", "S", "SC", "dist", "V", "ca", "co", "cr", "cc", "ct", "q"};

enum Code : uint8_t {
    PUSH, LOAD, NEG, ADD, SUB, MUL, DIV, MOD, POW, LT, GT, LE, GE,
    F_SIN, F_COS, F_EXP, F_SQRT, F_ABS, F_FLOOR, F_FRACT, F_SAT, F_SIGN, F_EASE_OUT, F_EASE_IN, F_HASH, F_NOISE,
    F_MIN, F_MAX, F_STEP, F_ATAN2, F_RAMP, F_SMOOTH, F_MIX, F_IF, F_WINDOW
};
struct Function { const char* name; uint8_t code; uint8_t arity; };
const Function FUNCTIONS[] = {
    {"sin", F_SIN, 1}, {"cos", F_COS, 1}, {"exp", F_EXP, 1}, {"racine", F_SQRT, 1}, {"abs", F_ABS, 1}, {"ent", F_FLOOR, 1}, {"frac", F_FRACT, 1},
    {"sat", F_SAT, 1}, {"signe", F_SIGN, 1}, {"sortir", F_EASE_OUT, 1}, {"entrer", F_EASE_IN, 1}, {"alea", F_HASH, 1}, {"bruit", F_NOISE, 1},
    {"min", F_MIN, 2}, {"max", F_MAX, 2}, {"pas", F_STEP, 2}, {"atan2", F_ATAN2, 2}, {"rampe", F_RAMP, 3}, {"lisse", F_SMOOTH, 3}, {"mix", F_MIX, 3},
    {"si", F_IF, 3}, {"fenetre", F_WINDOW, 5}};

const int MAX_OPS = 400;    // par formule
const int MAX_STACK = 24;
const int MAX_NEST = 24;    // parenthèses

float finite(float x) { return std::isfinite(x) ? x : 0.f; }
float bounded(float x) { return std::fabs(x) <= FAR_OUT ? x : std::isfinite(x) ? std::copysign(FAR_OUT, x) : 0.f; }
float fract(float x) { return x - std::floor(x); }

int arity(uint8_t code) {
    if (code <= LOAD) return 0;
    if (code == NEG) return 1;
    if (code <= GE) return 2;
    for (const Function& f : FUNCTIONS) if (f.code == code) return f.arity;
    return 0;
}

float apply(uint8_t code, const float* x) {
    switch (code) {
        case NEG: return -x[0];
        case ADD: return x[0] + x[1];
        case SUB: return x[0] - x[1];
        case MUL: return x[0] * x[1];
        case DIV: return x[1] == 0 ? 0 : x[0] / x[1];
        case MOD: return x[1] == 0 ? 0 : x[0] - x[1] * std::floor(x[0] / x[1]);
        case POW: return x[0] <= 0 ? (x[1] == 0 ? 1.f : (x[1] == std::floor(x[1]) ? std::pow(x[0], x[1]) : 0.f)) : std::pow(x[0], x[1]);
        case LT: return x[0] < x[1];
        case GT: return x[0] > x[1];
        case LE: return x[0] <= x[1];
        case GE: return x[0] >= x[1];
        case F_SIN: return std::sin(x[0]);
        case F_COS: return std::cos(x[0]);
        case F_EXP: return std::exp(x[0] > 40 ? 40.f : x[0]);
        case F_SQRT: return x[0] > 0 ? std::sqrt(x[0]) : 0.f;
        case F_ABS: return std::fabs(x[0]);
        case F_FLOOR: return std::floor(x[0]);
        case F_FRACT: return fract(x[0]);
        case F_SAT: return x[0] < 0 ? 0.f : x[0] > 1 ? 1.f : x[0];
        case F_SIGN: return x[0] < 0 ? -1.f : 1.f;
        case F_EASE_OUT: { float v = 1 - (x[0] < 0 ? 0 : x[0] > 1 ? 1 : x[0]); return 1 - v * v * v; }
        case F_EASE_IN: { float v = x[0] < 0 ? 0 : x[0] > 1 ? 1 : x[0]; return v * v * v; }
        case F_HASH: return hash01(x[0]);
        case F_NOISE: { float k = std::floor(x[0]), v = x[0] - k; v = v * v * (3 - 2 * v); return hash01(k) * (1 - v) + hash01(k + 1) * v; }
        case F_MIN: return x[0] < x[1] ? x[0] : x[1];
        case F_MAX: return x[0] > x[1] ? x[0] : x[1];
        case F_STEP: return x[1] >= x[0];
        case F_ATAN2: return std::atan2(x[0], x[1]);
        case F_RAMP: return ramp(x[0], x[1], x[2]);
        case F_SMOOTH: return smooth(x[0], x[1], x[2]);
        case F_MIX: return x[0] + (x[1] - x[0]) * x[2];
        case F_IF: return x[0] > 0 ? x[1] : x[2];
        case F_WINDOW: return smooth(x[0], x[1], x[4]) * (1 - smooth(x[2], x[3], x[4]));
        default: return 0;
    }
}

// Analyse descendante : comparaison, somme, produit, puissance, atome.
class Compiler {
public:
    Compiler(const std::string& text, const Macros& macros, const std::vector<Op>& book) : p_(text.c_str()), start_(p_), macros_(macros), book_(book) {}

    bool run(std::vector<Op>& out, std::string& error) {
        ok_ = compare(0);
        space();
        if (ok_ && *p_) fail("texte en trop");
        if (!ok_) { error = error_ + " (caractère " + std::to_string(p_ - start_ + 1) + ")"; return false; }
        out.swap(ops_);
        return true;
    }

private:
    const char* p_;
    const char* start_;
    const Macros& macros_;
    const std::vector<Op>& book_;
    std::vector<Op> ops_;
    std::string error_;
    bool ok_ = true;

    void space() { while (*p_ == ' ' || *p_ == '\t') ++p_; }
    bool fail(const std::string& why) { if (error_.empty()) error_ = why; ok_ = false; return false; }
    bool push(Op op) {
        if (static_cast<int>(ops_.size()) >= MAX_OPS) return fail("formule trop longue");
        ops_.push_back(op);
        return true;
    }
    bool emit(uint8_t code) {  // une opération entre constantes est calculée tout de suite
        int n = arity(code);
        size_t k = ops_.size();
        bool fixed = static_cast<int>(k) >= n;
        float x[5] = {0, 0, 0, 0, 0};
        for (int j = 0; j < n && fixed; ++j) { const Op& o = ops_[k - n + j]; fixed = o.code == PUSH; x[j] = o.value; }
        if (!fixed) return push({code, 0, 0});
        ops_.resize(k - n);
        return push({PUSH, 0, finite(apply(code, x))});
    }
    bool compare(int depth) {
        if (depth > MAX_NEST) return fail("trop de parenthèses");
        if (!sum(depth)) return false;
        space();
        if (*p_ != '<' && *p_ != '>') return true;
        bool less = *p_++ == '<', equal = *p_ == '=';
        if (equal) ++p_;
        return sum(depth) && emit(less ? (equal ? LE : LT) : (equal ? GE : GT));
    }
    bool sum(int depth) {
        if (!product(depth)) return false;
        for (space(); *p_ == '+' || *p_ == '-'; space()) { char c = *p_++; if (!product(depth) || !emit(c == '+' ? ADD : SUB)) return false; }
        return true;
    }
    bool product(int depth) {
        if (!unary(depth)) return false;
        for (space(); *p_ == '*' || *p_ == '/' || *p_ == '%'; space()) { char c = *p_++; if (!unary(depth) || !emit(c == '*' ? MUL : c == '/' ? DIV : MOD)) return false; }
        return true;
    }
    bool unary(int depth) {
        space();
        if (*p_ == '-') { ++p_; return depth < MAX_NEST ? unary(depth + 1) && emit(NEG) : fail("trop de signes"); }
        if (!atom(depth)) return false;
        space();
        if (*p_ != '^') return true;
        ++p_;
        return depth < MAX_NEST ? unary(depth + 1) && emit(POW) : fail("trop de puissances");
    }
    static bool letter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }
    static bool digit(char c) { return c >= '0' && c <= '9'; }

    bool atom(int depth) {
        space();
        if (*p_ == '(') { ++p_; if (!compare(depth + 1)) return false; space(); if (*p_ != ')') return fail("parenthèse non fermée"); ++p_; return true; }
        if (digit(*p_) || *p_ == '.') {
            double v = 0, unit = 1;
            const char* s = p_;
            while (digit(*p_)) v = v * 10 + (*p_++ - '0');
            if (*p_ == '.') for (++p_; digit(*p_);) v += (*p_++ - '0') * (unit *= .1);
            if (p_ - s < 2 && *s == '.') return fail("nombre illisible");
            if (v > 1e9) return fail("nombre trop grand");
            return push({PUSH, 0, static_cast<float>(v)});
        }
        if (!letter(*p_)) return fail(*p_ ? "caractère inattendu" : "formule incomplète");
        const char* s = p_;
        while (letter(*p_) || digit(*p_)) ++p_;
        std::string name(s, p_ - s);
        space();
        if (*p_ == '(') return call(name, depth);
        for (auto m = macros_.rbegin(); m != macros_.rend(); ++m) if (m->first == name) {
            if (m->second.constant()) return push({PUSH, 0, m->second.value});
            for (int j = 0; j < m->second.count; ++j) if (!push(book_[m->second.first + j])) return false;
            return true;
        }
        for (int v = 0; v < VAR_COUNT; ++v) if (name == VAR_NAMES[v]) return push({LOAD, static_cast<uint8_t>(v), 0});
        if (name == "pi") return push({PUSH, 0, 3.14159265f});
        return fail("nom inconnu « " + name + " »");
    }
    bool call(const std::string& name, int depth) {
        for (const Function& f : FUNCTIONS) if (name == f.name) {
            ++p_;
            for (int j = 0; j < f.arity; ++j) {
                if (!compare(depth + 1)) return false;
                space();
                if (*p_ != (j + 1 < f.arity ? ',' : ')')) return fail(name + " attend " + std::to_string(f.arity) + " valeur(s)");
                ++p_;
            }
            return emit(f.code);
        }
        return fail("fonction inconnue « " + name + " »");
    }
};

}  // namespace

const char* var_name(int v) { return v >= 0 && v < VAR_COUNT ? VAR_NAMES[v] : ""; }

float ramp(float a, float b, float x) {
    if (a == b) return x >= b ? 1.f : 0.f;
    float v = (x - a) / (b - a);
    return v < 0 ? 0.f : v > 1 ? 1.f : v;
}
float smooth(float a, float b, float x) { float v = ramp(a, b, x); return v * v * (3 - 2 * v); }
float hash01(float p) {
    float q = fract(p * .1031f);
    q *= q + 33.33f;
    q *= q + q;
    return fract(q);
}

bool FormulaBook::compile(const std::string& text, const Macros& macros, Formula& out, std::string& error) {
    std::vector<Op> code;
    if (!Compiler(text, macros, ops_).run(code, error)) return false;
    int depth = 0;
    for (const Op& o : code) {
        depth += 1 - arity(o.code);
        if (depth > MAX_STACK || depth < 1) { error = "formule trop profonde"; return false; }
    }
    if (code.size() == 1 && code[0].code == PUSH) {
        if (std::fabs(code[0].value) > FAR_OUT) { error = "est une valeur démesurée"; return false; }
        out = Formula(); out.value = code[0].value; return true;
    }
    out.first = static_cast<uint32_t>(ops_.size());
    out.count = static_cast<uint16_t>(code.size());
    out.value = 0;
    ops_.insert(ops_.end(), code.begin(), code.end());
    return true;
}

uint32_t FormulaBook::uses(const Formula& f) const {
    uint32_t bits = 0;
    for (uint32_t k = f.first; k < f.first + f.count; ++k) if (ops_[k].code == LOAD) bits |= 1u << ops_[k].arg;
    return bits;
}

float FormulaBook::eval(const Formula& f, const float* vars) const {
    if (f.constant()) return f.value;
    float stack[MAX_STACK + 1];
    int top = 0;
    const Op* op = ops_.data() + f.first;
    for (const Op* end = op + f.count; op < end; ++op) {
        if (op->code == PUSH) stack[top++] = op->value;
        else if (op->code == LOAD) stack[top++] = vars[op->arg];
        else { top -= arity(op->code); stack[top] = finite(apply(op->code, stack + top)); ++top; }
    }
    return bounded(stack[0]);
}

}  // namespace vfx
}  // namespace aelyra
