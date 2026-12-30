// Sorties des terres de la Ronde : la description JSON lue par Unreal et par l'aperçu, et l'empreinte qui prouve que deux
// machines ont bâti le même pays.
#include "land.h"

#include "text.h"

namespace aelyra::world {

std::string describe(const Land& l) {
    std::string o = "{\"rivers\":[";
    for (size_t i = 0; i < l.rivers.size(); ++i) {
        const River& r = l.rivers[i];
        o += i ? ",\n[" : "\n[";
        for (size_t k = 0; k < r.pts.size(); ++k) put(o, "%s[%.1f,%.1f,%.2f,%.1f]", k ? "," : "", r.pts[k].x, r.pts[k].y, r.pts[k].z, double(r.width[k]));
        o += ']';
    }
    o += "],\n\"trails\":[";
    for (size_t i = 0; i < l.trails.size(); ++i) {
        const Trail& t = l.trails[i];
        o += i ? ",\n{\"id\":" : "\n{\"id\":"; quote(o, t.id); o += ",\"name\":"; quote(o, t.name); put(o, ",\"width_m\":%g,\"points\":[", t.width);
        for (size_t k = 0; k < t.pts.size(); ++k) put(o, "%s[%.1f,%.1f,%.2f]", k ? "," : "", t.pts[k].x, t.pts[k].y, t.pts[k].z);
        o += "]}";
    }
    o += "],\n\"footprints\":[";
    for (size_t i = 0; i < l.prints.size(); ++i) {
        const Footprint& f = l.prints[i];
        put(o, "%s[%.1f,%.1f,%.2f,%.1f,%.1f]", i ? "," : "", f.p.x, f.p.y, f.z, f.r, f.depth);
    }
    o += "],\n\"landings\":[";
    for (size_t i = 0; i < l.landings.size(); ++i) {
        const Landing& k = l.landings[i];
        put(o, "%s{\"stop\":%d,\"walker\":%d,\"p\":[%.2f,%.2f,%.2f],\"yaw_deg\":%.1f}", i ? "," : "", k.stop, k.walker, k.p.x, k.p.y, k.z, degrees(k.yaw));
    }
    o += "],\n\"arches\":[";
    for (size_t i = 0; i < l.arches.size(); ++i) {
        const Arch& a = l.arches[i];
        o += i ? ",{\"id\":" : "{\"id\":"; quote(o, a.id);
        put(o, ",\"stop_a\":%d,\"stop_b\":%d,\"a\":[%.2f,%.2f,%.2f,%.4f],\"b\":[%.2f,%.2f,%.2f,%.4f]}", a.zone_a, a.zone_b, a.a.x, a.a.y, a.za, a.yaw_a, a.b.x, a.b.y, a.zb, a.yaw_b);
    }
    o += "],\n\"countries\":[";
    for (size_t i = 0; i < l.countries.size(); ++i) {
        const Country& c = l.countries[i];
        o += i ? ",{\"id\":" : "{\"id\":"; quote(o, c.id); o += ",\"name\":"; quote(o, c.name); o += ",\"biome\":"; quote(o, c.biome); o += ",\"zone\":"; quote(o, c.zone);
        put(o, ",\"side\":\"%s\",\"from\":%g,\"to\":%g}", c.side < 0 ? "inner" : "outer", c.from, c.to);
    }
    o += "],\n\"outposts\":[";
    for (size_t i = 0; i < l.outposts.size(); ++i) {
        const Outpost& p = l.outposts[i];
        o += i ? ",\n{\"id\":" : "\n{\"id\":"; quote(o, p.id); o += ",\"name\":"; quote(o, p.name); o += ",\"kind\":"; quote(o, p.kind);
        put(o, ",\"stop\":%d,\"p\":[%.2f,%.2f,%.2f],\"yaw_deg\":%.1f,\"r_m\":%.0f,\"pieces\":", p.stop, p.p.x, p.p.y, p.z, degrees(p.yaw), p.r);
        put_pieces(o, p.pieces);
        o += '}';
    }
    put(o, "],\n\"lauze\":{\"p\":[%.1f,%.1f,%.2f],\"yaw_deg\":%.1f,\"plan\":", l.lauze_p.x, l.lauze_p.y, l.lauze_z, degrees(l.lauze_yaw));
    return o + describe(std::vector<City>{l.lauze}) + "}}\n";
}

uint64_t Land::fingerprint() const {
    Print p;
    p.u64(seed);
    const auto at = [&](V3 q) { p.cm(q.x); p.cm(q.y); p.cm(q.z); };
    const auto parts = [&](const std::vector<Piece>& l) { for (auto& q : l) { p.byte(q.kind); p.byte(q.variant); for (float f : {q.x, q.y, q.z, q.yaw, q.sx, q.sy, q.sz}) p.cm(double(f)); } };
    for (float h : base_.v) p.cm(double(h));
    for (auto& r : rivers) for (auto& q : r.pts) at(q);
    for (auto& t : trails) { p.text(t.id.c_str()); for (auto& q : t.pts) at(q); }
    for (auto& k : landings) { p.i(k.stop); p.i(k.walker); at({k.p.x, k.p.y, k.z}); p.cm(k.yaw); }
    for (auto& a : arches) { p.text(a.id.c_str()); at({a.a.x, a.a.y, a.za}); at({a.b.x, a.b.y, a.zb}); }
    for (auto& o : outposts) { p.text(o.id.c_str()); at({o.p.x, o.p.y, o.z}); parts(o.pieces); }
    parts(lauze.pieces);
    for (auto& t : lauze.grove) at(t.p);
    return p.h;
}

}  // namespace aelyra::world
