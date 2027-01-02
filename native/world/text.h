// Écriture JSON des sorties du générateur : nombres formatés de la même façon sur toutes les machines, textes échappés.
#pragma once
#include <cstdarg>
#include <cstdio>
#include <string>

#include "world.h"

namespace aelyra::world {

// Noms des modules bâtis, dans l'ordre de `Part`. Les tables et les sorties les écrivent en toutes lettres.
inline constexpr const char* kPartNames[] = {"pier", "arch", "wall", "slab", "stair", "hoop", "rubble", "lintel", "altar", "brazier", "basin", "kiln", "shelf", "channel", "rib", "cache",
    "house", "stall", "boat", "dock", "lamp", "fence", "tent", "mast", "well", "crate", "bench", "anchor", "sign", "walkway",
    "hall", "townhouse", "spire", "palace", "belfry", "rampart", "steps", "parapet", "banner", "pennant", "garland", "junk", "stage", "pavilion", "broken_bridge"};
inline constexpr size_t kPartCount = sizeof kPartNames / sizeof *kPartNames;
static_assert(kPartCount == size_t(Part::BrokenBridge) + 1, "un nom par module");

inline void put(std::string& o, const char* format, ...) __attribute__((format(printf, 2, 3)));
inline void put(std::string& o, const char* format, ...) {
    char line[512];
    va_list args;
    va_start(args, format);
    std::vsnprintf(line, sizeof line, format, args);
    va_end(args);
    o += line;
}
inline void quote(std::string& o, const std::string& s) {
    static const char* const hex = "0123456789abcdef";
    o += '"';
    for (char ch : s) {
        const unsigned char u = static_cast<unsigned char>(ch);
        if (ch == '"' || ch == '\\') { o += '\\'; o += ch; }
        else if (u < 0x20) { o += "\\u00"; o += hex[u >> 4]; o += hex[u & 15]; }
        else o += ch;
    }
    o += '"';
}
inline double degrees(double yaw) { double a = yaw * 180 / kPi; a -= std::floor(a / 360) * 360; return a; }
inline void put_pieces(std::string& o, const std::vector<Piece>& pieces) {
    o += '[';
    for (size_t i = 0; i < pieces.size(); ++i) {
        const Piece& p = pieces[i];
        put(o, "%s{\"part\":\"%s\",\"variant\":%d,\"p\":[%.2f,%.2f,%.2f],\"yaw_deg\":%.1f,\"size_m\":[%.2f,%.2f,%.2f]}", i ? ",\n" : "", p.kind < kPartCount ? kPartNames[p.kind] : "?", p.variant,
            double(p.x), double(p.y), double(p.z), degrees(double(p.yaw)), double(p.sx), double(p.sy), double(p.sz));
    }
    o += ']';
}

}  // namespace aelyra::world
