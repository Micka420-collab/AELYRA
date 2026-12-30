// Le monde vivant en ligne de commande : relève les villes, joue une journée, écrit les traces et mesure les temps.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "../world/export.h"
#include "audit.h"
#include "survey.h"

using namespace aelyra;
using namespace aelyra::life;

namespace {

bool slurp(const std::string& path, std::string& out) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) { std::fprintf(stderr, "lecture impossible : %s\n", path.c_str()); return false; }
    char buffer[65536];
    size_t n;
    while ((n = std::fread(buffer, 1, sizeof buffer, f)) > 0) out.append(buffer, n);
    std::fclose(f);
    return true;
}
bool spill(const std::string& path, const std::string& s) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) { std::fprintf(stderr, "écriture impossible : %s\n", path.c_str()); return false; }
    const bool ok = std::fwrite(s.data(), 1, s.size(), f) == s.size();
    return std::fclose(f) == 0 && ok;
}
bool read_json(const std::string& path, Json& out) {
    std::string text;
    if (!slurp(path, text)) return false;
    if (!JsonReader::parse(text, out)) { std::fprintf(stderr, "données illisibles : %s\n", path.c_str()); return false; }
    return true;
}
double now_ms() { return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

int usage() {
    std::fprintf(stderr,
        "aelyra-life survey TABLES.json DONNÉES DOSSIER [--seed N] [--no-cities]   relève les lieux habités et la géographie\n"
        "aelyra-life day DONNÉES PLAN.json [--seed N] [--day N] [--fact quoi:de:à:endroit:force]…   joue une journée et la contrôle\n");
    return 2;
}

bool place_row(const Json& places, const std::string& id, PlaceRow& out) {
    for (auto& r : places["records"].items) if (r["id"].str() == id) {
        out.id = id; out.kind = r["kind"].str(); out.custom = r["custom"].str(); out.dense = int(r["dense"].num(2)); out.people_max = int(r["people_max"].num(150));
        return true;
    }
    std::fprintf(stderr, "lieu inconnu : %s\n", id.c_str());
    return false;
}

// Ce que la chronique du serveur doit savoir de la carte : les lieux, leurs terrains, les routes et les nids qui les bordent.
std::string geography(const world::World& w, const std::vector<Surveyed>& all, const Trades& trades, const Json& places, uint64_t seed) {
    std::string o = "{\"schema_version\":\"0.3\",\"seed\":" + std::to_string(seed) + ",\"settlements\":[";
    char b[256];
    for (size_t i = 0; i < all.size(); ++i) {
        const Plan& p = all[i].plan;
        PlaceRow row;
        Town town;
        if (!place_row(places, p.id, row) || !town.open(p, trades, row, seed)) { std::fprintf(stderr, "%s\n", town.error.c_str()); return ""; }
        int people = 0, builders = 0, guards = 0;
        for (auto& q : town.day(0).people) { const Trade& t = trades.trades[size_t(q.trade)]; people += !t.animal; builders += t.crew; guards += t.brave; }
        std::snprintf(b, sizeof b, "%s\n{\"id\":\"%s\",\"zone\":\"%s\",\"people\":%d,\"builders\":%d,\"guards\":%d", i ? "," : "", p.id.c_str(), p.zone.c_str(), people, builders, guards);
        o += b;
        const auto list = [&](const char* name, Kind k, bool needs) {
            o += std::string(",\"") + name + "\":[";
            bool first = true;
            for (int32_t s : p.of[size_t(k)]) {
                if (needs != (p.spots[size_t(s)].needs >= 0)) continue;
                o += std::string(first ? "" : ",") + (k == Kind::Lot || k == Kind::Gate || k == Kind::Ring ? "[\"" + p.spots[size_t(s)].id + "\",\"" + p.spots[size_t(s)].tag + "\"]" : "\"" + p.spots[size_t(s)].id + "\"");
                first = false;
            }
            o += "]";
        };
        list("lots", Kind::Lot, false); list("gates", Kind::Gate, false); list("rings", Kind::Ring, false); list("stalls", Kind::Stall, false); list("lamps", Kind::Lamp, false);
        o += "}";
    }
    o += "\n],\"roads\":[";
    bool first = true;
    for (auto& r : w.paths) {
        const auto known = [&](const std::string& id) { for (auto& s : all) if (s.plan.id == id) return true; return false; };
        if (!known(r.from) || !known(r.to)) continue;
        std::snprintf(b, sizeof b, "%s\n{\"id\":\"%s\",\"a\":\"%s\",\"b\":\"%s\",\"length\":%d,\"main\":%s,\"camps\":[", first ? "" : ",", r.id.c_str(), r.from.c_str(), r.to.c_str(), int(r.length), r.main ? "true" : "false");
        o += b;
        first = false;
        // Les deux nids les plus proches de la route : ce sont eux qui la rendent sûre ou dangereuse.
        struct Near { double d; const world::Camp* c; double at; };
        std::vector<Near> near;
        for (auto& c : w.camps) {
            Near n{90, nullptr, 0};
            double along = 0;
            for (size_t k = 0; k < r.pts.size(); ++k) {
                const double d = world::hypot2(r.pts[k].x - c.p.x, r.pts[k].y - c.p.y);
                if (k) along += world::hypot2(r.pts[k].x - r.pts[k - 1].x, r.pts[k].y - r.pts[k - 1].y);
                if (d < n.d) n = {d, &c, along};
            }
            if (n.c) near.push_back(n);
        }
        std::sort(near.begin(), near.end(), [](const Near& x, const Near& y) { return x.d != y.d ? x.d < y.d : x.c->id < y.c->id; });
        for (size_t k = 0; k < near.size() && k < 2; ++k) { std::snprintf(b, sizeof b, "%s[\"%s\",%d,%d]", k ? "," : "", near[k].c->id.c_str(), int(near[k].at), int(near[k].d)); o += b; }
        o += "]}";
    }
    return o + "\n]}\n";
}

int run_survey(int argc, char** argv) {
    if (argc < 5) return usage();
    const std::string dir = argv[3];
    Json tables, places, trades_table, people;
    if (!read_json(argv[2], tables) || !read_json(dir + "/life_places.json", places) || !read_json(dir + "/life_trades.json", trades_table) || !read_json(dir + "/life_people.json", people)) return 1;
    Trades trades;
    if (!trades.load(trades_table, people)) { std::fprintf(stderr, "%s\n", trades.error.c_str()); return 1; }
    uint64_t seed = 0;
    bool cities = true;
    for (int i = 5; i < argc; ++i) {
        if (!std::strcmp(argv[i], "--seed") && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
        else if (!std::strcmp(argv[i], "--no-cities")) cities = false;
        else return usage();
    }
    world::World w;
    if (!w.begin(tables, seed)) { std::fprintf(stderr, "%s\n", w.error.c_str()); return 1; }
    w.run();
    std::vector<Surveyed> all;
    std::string error;
    double t = now_ms();
    if (!survey_world(w, places, all, error)) { std::fprintf(stderr, "%s\n", error.c_str()); return 1; }
    std::printf("Oréa : %zu lieux relevés en %.0f ms\n", all.size(), now_ms() - t);
    world::Land land;
    if (cities) {
        if (!land.begin(tables, w)) { std::fprintf(stderr, "%s\n", land.error.c_str()); return 1; }
        land.run();
        t = now_ms();
        const size_t before = all.size();
        if (!survey_cities(land.cities, &land.lauze, places, all, error)) { std::fprintf(stderr, "%s\n", error.c_str()); return 1; }
        std::printf("Villes : %zu lieux relevés en %.0f ms\n", all.size() - before, now_ms() - t);
    }
    for (auto& s : all) {
        std::printf("%-16s %5zu nœuds %6zu liens %4zu endroits  empreinte %016llx |", s.plan.id.c_str(), s.plan.nodes.size(), s.plan.edges.size(), s.plan.spots.size(), static_cast<unsigned long long>(s.plan.fingerprint()));
        for (int k = 0; k < int(Kind::Count); ++k) if (!s.plan.of[k].empty()) std::printf(" %s %zu", kKindNames[k], s.plan.of[k].size());
        std::printf("\n");
        const std::string text = s.plan.write();
        if (!spill(std::string(argv[4]) + "/" + s.plan.id + ".json", text)) return 1;
        Json again;
        Plan copy;
        if (!JsonReader::parse(text, again) || !copy.load(again) || copy.fingerprint() != s.plan.fingerprint()) { std::fprintf(stderr, "%s : le plan relu diffère. %s\n", s.plan.id.c_str(), copy.error.c_str()); return 1; }
    }
    return spill(std::string(argv[4]) + "/geography.json", geography(w, all, trades, places, seed)) ? 0 : 1;
}

Ms clock_arg(const std::string& s, int64_t day) {           // « 14h30 », dans la journée demandée
    const size_t h = s.find('h');
    const int hour = std::atoi(s.c_str()), minute = h == std::string::npos ? 0 : std::atoi(s.c_str() + h + 1);
    return at_clock(day, hour * kHour + minute * kMinute);
}

int run_day(int argc, char** argv) {
    if (argc < 4) return usage();
    const std::string dir = argv[2];
    Json trades_table, people, places, plan_json;
    if (!read_json(dir + "/life_trades.json", trades_table) || !read_json(dir + "/life_people.json", people) || !read_json(dir + "/life_places.json", places) || !read_json(argv[3], plan_json)) return 1;
    Trades trades;
    if (!trades.load(trades_table, people)) { std::fprintf(stderr, "%s\n", trades.error.c_str()); return 1; }
    Plan plan;
    if (!plan.load(plan_json)) { std::fprintf(stderr, "%s\n", plan.error.c_str()); return 1; }
    uint64_t seed = 813;
    int64_t day = 20800;
    std::vector<Fact> facts;
    for (int i = 4; i + 1 < argc; i += 2) if (!std::strcmp(argv[i], "--day")) day = std::atoll(argv[i + 1]); else if (!std::strcmp(argv[i], "--seed")) seed = std::strtoull(argv[i + 1], nullptr, 10);
    for (int i = 4; i + 1 < argc; i += 2) {
        if (std::strcmp(argv[i], "--fact")) continue;
        std::vector<std::string> part;
        std::string text = argv[i + 1];
        for (size_t a = 0; a <= text.size();) { const size_t b = std::min(text.find(':', a), text.size()); part.push_back(text.substr(a, b - a)); a = b + 1; }
        part.resize(5);
        Fact f;
        f.id = int32_t(facts.size() + 1);
        const int what = what_of(part[0]);
        if (what < 0) return usage();
        f.what = What(what); f.from = clock_arg(part[1], day); f.until = part[2].empty() ? kOpen : clock_arg(part[2], day); f.spot = part[3].empty() ? -1 : plan.find(part[3]); f.amount = part[4].empty() ? 1 : std::atoi(part[4].c_str());
        facts.push_back(f);
    }
    PlaceRow row;
    if (!place_row(places, plan.id, row)) return 1;
    Town town;
    if (!town.open(plan, trades, row, seed)) { std::fprintf(stderr, "%s\n", town.error.c_str()); return 1; }
    town.tell(facts);
    double t = now_ms();
    const size_t legs = town.day(day).legs.size();
    const double first = now_ms() - t;
    t = now_ms();
    for (int k = 1; k <= 5; ++k) town.day(day + k);
    const double next = (now_ms() - t) / 5;
    const Audit a = audit(town, day);
    const Day& d = town.day(day);
    std::printf("%s : %zu habitants, %zu étapes, premier jour %.1f ms, jours suivants %.2f ms, empreinte %016llx\n", plan.name.c_str(), d.people.size(), legs, first, next, static_cast<unsigned long long>(d.fingerprint()));
    std::printf("  %lld trajets, %lld m par personne, vitesse %.2f m/s, saut %.2f m, frôlements %.2f %%\n  dehors :", static_cast<long long>(a.walks), static_cast<long long>(a.metres / int64_t(d.people.size())), a.fastest, a.jump, a.brushing * 100);
    for (int h = 0; h < 24; ++h) std::printf(" %d", int(a.outdoors[h] * 100 + 0.5));
    std::printf("\n  frôlements :");
    for (auto& w : a.where) if (w.second > 12) std::printf(" %s %lld", w.first.c_str(), static_cast<long long>(w.second));
    std::printf("\n  gestes :");
    std::vector<std::pair<int64_t, int>> acts;
    for (int i = 0; i < 256; ++i) if (a.acts[i]) acts.push_back({a.acts[i], i});
    std::sort(acts.rbegin(), acts.rend());
    for (auto& x : acts) std::printf(" %s %lld", trades.gestures[size_t(x.second)].c_str(), static_cast<long long>(x.first / 60));
    std::printf("\n");
    for (int i = 4; i + 1 < argc; i += 2) if (!std::strcmp(argv[i], "--who")) {   // la journée d'une personne, étape par étape
        const int p = std::atoi(argv[i + 1]);
        for (int k = d.first[size_t(p)]; k < d.first[size_t(p) + 1]; ++k) {
            const Leg& l = d.legs[size_t(k)];
            const Ms c = clock_of(l.from);
            std::printf("  %02d:%02d %4llds %-8s %-12s %s%s%s%s%s %s\n", int(c / kHour), int(c % kHour / kMinute), static_cast<long long>((l.until - l.from) / 1000), trades.gestures[l.act].c_str(), l.spot >= 0 ? plan.spots[size_t(l.spot)].id.c_str() : "-",
                l.flags & kWalk ? "marche " : "", l.flags & kRun ? "vite " : "", l.flags & kInside ? "dedans " : "", l.flags & kGone ? "parti " : "", l.flags & kRing ? "ronde " : "", trades.props[l.prop].c_str());
        }
    }
    for (auto& f : a.faults) std::printf("  FAUTE %s\n", f.c_str());
    return a.faults.empty() ? 0 : 1;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc >= 2 && !std::strcmp(argv[1], "survey")) return run_survey(argc, argv);
    if (argc >= 2 && !std::strcmp(argv[1], "day")) return run_day(argc, argv);
    return usage();
}
