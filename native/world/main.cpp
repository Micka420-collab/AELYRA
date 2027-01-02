// Générateur en ligne de commande : lit les tables du dépôt, écrit la carte, refuse une graine dont une preuve échoue.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>

#include "export.h"
#include "fields.h"
#include "land.h"

using namespace aelyra;
using namespace aelyra::world;

namespace {

bool slurp(const std::string& path, std::string& out) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) return false;
    char buffer[65536];
    size_t n;
    while ((n = std::fread(buffer, 1, sizeof buffer, f)) > 0) out.append(buffer, n);
    std::fclose(f);
    return true;
}
bool spill(const std::string& path, const void* data, size_t bytes) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) { std::fprintf(stderr, "écriture impossible : %s\n", path.c_str()); return false; }
    const bool ok = std::fwrite(data, 1, bytes, f) == bytes;
    return std::fclose(f) == 0 && ok;
}
bool spill(const std::string& path, const std::string& s) { return spill(path, s.data(), s.size()); }

int usage() {
    std::fprintf(stderr,
        "aelyra-world TABLES.json [options]\n"
        "  --seed N          graine (par défaut celle de la recette)\n"
        "  --face LIEU=NOM   visage d'un lieu, par exemple sluice_square=drowned\n"
        "  --search N        essaie jusqu'à N graines à partir de --seed et garde la première dont toutes les preuves passent\n"
        "  --out DOSSIER     écrit world.json, budgets.json, relief, calques, points, peau du Titan et sol posé dessus\n"
        "  --step M          pas des grilles exportées en mètres (1 par défaut)\n"
        "  --kit DOSSIER     écrit les modules, arbres et mannequins en GLB\n"
        "  --dungeons N      prouve N donjons supplémentaires\n"
        "  --ronde-trace N   écrit N positions de chaque Titan, à comparer avec tools/world/ronde.py, et s'arrête\n"
        "  --nuit-trace N    écrit les bêtes de meute dehors à N instants, à comparer avec tools/night/rules.py\n"
        "  --tables          lit et contrôle toutes les tables, sans rien construire\n"
        "  --titans          ne vérifie que les tables, la Ronde et les villes, sans construire l'île ni les terres\n"
        "  --quiet           n'affiche que l'empreinte\n");
    return 2;
}

bool layers(const World& w, const std::string& out, double step) {
    const int n = int(4032 / step + 0.5) + 1;
    std::vector<uint16_t> height(size_t(n) * size_t(n));
    std::vector<uint8_t> mat(size_t(n) * size_t(n) * World::kLayers);
    double lo = 1e9, hi = -1e9;
    std::vector<float> h(height.size());
    for (int j = 0; j < n; ++j) for (int i = 0; i < n; ++i) {
        const double v = w.height(-2016 + i * step, -2016 + j * step);
        h[size_t(j) * size_t(n) + size_t(i)] = float(v);
        lo = dmin(lo, v); hi = dmax(hi, v);
    }
    // Échelle Z d'un Landscape : 100 couvre ± 256 m. On prend le plus petit multiple de 50 qui contient le relief.
    double scale = 100;
    while (scale / 100 * 255.9 < dmax(-lo, hi)) scale += 50;
    for (int j = 0; j < n; ++j) for (int i = 0; i < n; ++i) {
        const size_t k = size_t(j) * size_t(n) + size_t(i);
        height[k] = uint16_t(clamp(std::floor(32768 + double(h[k]) * 128 * 100 / scale + 0.5), 0, 65535));
        const double dx = (h[k + (i + 1 < n ? 1 : 0)] - h[k - (i ? 1 : 0)]) / ((i + 1 < n ? 1 : 0) + (i ? 1 : 0)) / step;
        const double dy = (h[k + (j + 1 < n ? size_t(n) : 0)] - h[k - (j ? size_t(n) : 0)]) / ((j + 1 < n ? 1 : 0) + (j ? 1 : 0)) / step;
        w.surface(-2016 + i * step, -2016 + j * step, hypot2(dx, dy), &mat[k * World::kLayers]);
    }
    bool ok = spill(out + "/height.r16", height.data(), height.size() * 2) && spill(out + "/surface.rgba8x2", mat.data(), mat.size());
    // La nappe du dessous : le relief à importer dans un moteur, car la peau de la tête et le rebord se posent par-dessus.
    for (int j = 0; j < n; ++j) for (int i = 0; i < n; ++i) {
        const size_t k = size_t(j) * size_t(n) + size_t(i);
        const double x = -2016 + i * step, y = -2016 + j * step, z = w.under(x, y);
        height[k] = uint16_t(clamp(std::floor(32768 + z * 128 * 100 / scale + 0.5), 0, 65535));
        if (w.hangs(x, y) && double(h[k]) - z > 0.5) w.shaded(z, &mat[k * World::kLayers]);   // une terrasse taillée jusqu'au sol garde son dallage
    }
    std::vector<uint8_t> hung(w.base.v.size(), 0);
    if (!w.low.v.empty()) for (size_t k = 0; k < hung.size(); ++k) hung[k] = w.base.v[k] - w.low.v[k] > 2 ? 255 : 0;
    ok = ok && spill(out + "/height_low.r16", height.data(), height.size() * 2) && spill(out + "/surface_low.rgba8x2", mat.data(), mat.size()) && spill(out + "/hung.r8", hung.data(), hung.size());
    ok = ok && spill(out + "/zones.r8", w.zone.v.data(), w.zone.v.size()) && spill(out + "/walk.r8", w.walk.v.data(), w.walk.v.size());
    char meta[512];
    std::snprintf(meta, sizeof meta, "{\"size\":%d,\"step_m\":%g,\"z_scale\":%g,\"min_m\":%.2f,\"max_m\":%.2f,\"layers\":[\"grass\",\"earth\",\"rock\",\"shell\",\"sand\",\"mud\",\"ash\",\"paving\"],\"zone_grid\":{\"size\":%d,\"cell_m\":8},\"walk_grid\":{\"size\":%d,\"cell_m\":4},\"low\":\"height_low.r16\",\"low_surface\":\"surface_low.rgba8x2\",\"hung_grid\":{\"size\":%d,\"cell_m\":4}}\n", n, step, scale, lo, hi, World::kZ, World::kN, World::kN);
    return ok && spill(out + "/layers.json", meta);
}

// Affiche les contrôles et dit si tous passent. Un refus va toujours sur la sortie d'erreur.
bool report(const std::vector<Check>& checks, bool quiet) {
    bool good = true;
    for (auto& c : checks) {
        good = good && c.ok;
        if (!quiet || !c.ok) std::fprintf(c.ok ? stdout : stderr, "%s %-24s %8.2f  %s\n", c.ok ? "ok    " : "REFUS ", c.id.c_str(), c.value, c.text.c_str());
    }
    return good;
}

// Ce qu'une nappe ne sait pas porter : la peau de la tête, du cou et du rebord, le sol fin posé dessus, et les mousses qui y pendent.
bool skin(const World& w, const std::string& out, double step) {
    const World::Peel peel = w.peel(World::kCell);
    if (peel.net.idx.empty()) return true;
    // Un pli laisserait des facettes tournées vers l'intérieur, donc des trous à l'écran : rien ne part avec un seul.
    if (!report({{"skin_smooth", "La peau du Titan se tisse sans un pli", peel.net.folds == 0, double(peel.net.folds)}}, true)) return false;
    std::string csv = "---,X,Y,Z,Yaw,Length,Width\n";
    char line[160];
    int row = 0;
    for (auto& b : beards(peel.net, w.recipe.hull.seed)) {
        std::snprintf(line, sizeof line, "%d,%.0f,%.0f,%.0f,%.1f,%.0f,%.0f\n", ++row, b.p.x * 100, b.p.y * 100, b.p.z * 100, datan2(b.out.y, b.out.x) * 180 / kPi, b.length * 100, b.width * 100);
        csv += line;
    }
    return spill(out + "/SM_titan_skin.glb", gltf_skin(peel, "SM_titan_skin")) && spill(out + "/SM_titan_ground.glb", gltf_crust(w.crust(dmin(step, 2)), "SM_titan_ground")) && spill(out + "/beards.csv", csv);
}

bool points(const World& w, const Flora& f, const std::string& out) {
    std::string csv = "---,Species,Variant,X,Y,Z,Yaw,Scale,Rank\n";
    char line[160];
    int row = 0;
    std::vector<Plant> plants;
    for (Layer layer : {Layer::Tree, Layer::Rock, Layer::Shrub}) for (int j = 0; j < Flora::kCells; ++j) for (int i = 0; i < Flora::kCells; ++i) {
        plants.clear();
        f.cell(w, i, j, layer, plants);
        for (auto& p : plants) {
            // Unreal compte en centimètres et en degrés.
            std::snprintf(line, sizeof line, "%d,%s,%d,%.0f,%.0f,%.0f,%.1f,%.3f,%.3f\n", ++row, f.species[p.species].id.c_str(), p.variant, p.x * 100.0, p.y * 100.0, p.z * 100.0, p.yaw * 180 / kPi, double(p.scale), double(p.rank));
            csv += line;
        }
    }
    std::vector<uint8_t> litter;  // couche « feuilles mortes » : 1009 x 1009, un texel tous les 4 m
    plants.clear();
    f.forest(w, Layer::Tree, plants);
    f.litter(w, plants, litter);
    return spill(out + "/plants.csv", csv) && spill(out + "/litter.rgba8", litter.data(), litter.size());
}

bool kit(const World& w, const Flora& f, const std::vector<Mannequin>& beasts, const std::string& out) {
    bool ok = true;
    auto save = [&](const std::string& name, const Mesh& m) { ok = ok && (m.idx.empty() || spill(out + "/" + name + ".glb", gltf_binary(m, name))); };
    for (size_t s = 0; s < f.species.size(); ++s) for (int v = 0; v < 4; ++v) {
        const Layer layer = f.species[s].layer;
        const std::string base = "SM_" + f.species[s].id + "_" + std::to_string(v);
        for (int l = 0; l < (layer == Layer::Tree || layer == Layer::Rock ? 3 : 2); ++l) save(base + "_LOD" + std::to_string(l), f.plant(int(s), v, l, false, w.seed));
        if (layer == Layer::Tree) save(base + "_Nanite", f.tree(int(s), v, 0, true, w.seed));
    }
    for (int s = 0; s < 2; ++s) save(s ? "SM_sister_arch_b" : "SM_sister_arch_a", arch_mesh(s, 0));
    save("SM_pvp_gate_bridge", gate_mesh(false, 0)); save("SM_pvp_gate_ford", gate_mesh(true, 0));
    for (auto& r : w.ruins) save("SM_ruin_" + r.id, pieces_mesh(r.pieces, {r.p.x, r.p.y, r.z}, 0));
    for (auto& t : w.towns) save("SM_town_" + t.id, pieces_mesh(t.pieces, {t.p.x, t.p.y, t.pieces.empty() ? 0 : double(t.pieces[0].z)}, 0));
    for (size_t i = 0; i < w.crossings.size(); ++i) save("SM_crossing_" + std::to_string(i), crossing_mesh(w.crossings[i], w.crossings[i].a, 0));
    for (auto& d : w.dungeons) save("SM_dungeon_" + d.id + (d.variant.empty() ? "" : "_" + d.variant), dungeon_mesh(d, 0));
    for (auto& s : w.recipe.species) for (auto& b : beasts) if (b.id == s.id) save("SM_stand_in_" + s.id, beast_mesh(b, s.length, 0));
    return ok;
}

// Une ligne par Titan et par instant : la même suite que tools/world/ronde.py --compare.
void trace(const Ronde& r, int count) {
    for (int i = 0; i < count; ++i) for (size_t w = 0; w < r.walkers.size(); ++w) {
        const double t = 1798650000.0 + i * 37.25;
        const Pose p = r.pose(int(w), t);
        std::printf("%s %.3f %.6f %.6f %.9f %.9f %s %d\n", r.walkers[w].id.c_str(), t, p.p.x, p.p.y, p.yaw, p.speed, r.stops[size_t(r.walkers[w].calls[size_t(p.call)].stop)].id.c_str(), int(p.halted));
    }
}

// Une ligne par bête de meute dehors, d'une nuit à l'autre et de 20 h 30 à 5 h 30 : tests/world/test_night.py rejoue la même suite.
void trace(const World& w, int count) {
    for (int i = 0; i < count; ++i) {
        const night::Ms t = (20000 + i) * life::kDay + 1230000 + night::Ms(i) * 7919 % 540 * 1000;
        for (auto& b : w.prowlers(t)) std::printf("%lld %s %d %d %.6f %.6f %.6f %.9f %.9f\n", (long long)t, w.packs[size_t(b.pack)].id.c_str(), b.den, b.moons, b.step.at.x, b.step.at.y, b.step.at.z, b.step.dx, b.step.dy);
    }
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2 || argv[1][0] == '-') return usage();
    std::string source, out, kit_dir, error;
    uint64_t seed = 0;
    int search = 1, extra = 0, instants = 0, evenings = 0;
    double step = 1;
    bool quiet = false, titans_only = false, tables_only = false;
    std::vector<std::pair<std::string, std::string>> faces;
    for (int i = 2; i < argc; ++i) {
        const std::string a = argv[i];
        if (a == "--quiet") { quiet = true; continue; }
        if (a == "--titans") { titans_only = true; continue; }
        if (a == "--tables") { tables_only = true; continue; }
        if (i + 1 >= argc) return usage();
        const std::string v = argv[++i];
        if (a == "--seed") seed = std::strtoull(v.c_str(), nullptr, 10);
        else if (a == "--search") search = std::atoi(v.c_str());
        else if (a == "--out") out = v;
        else if (a == "--kit") kit_dir = v;
        else if (a == "--step") step = std::atof(v.c_str());
        else if (a == "--dungeons") extra = std::atoi(v.c_str());
        else if (a == "--ronde-trace") instants = std::atoi(v.c_str());
        else if (a == "--nuit-trace") evenings = std::atoi(v.c_str());
        else if (a == "--face" && v.find('=') != std::string::npos) faces.push_back({v.substr(0, v.find('=')), v.substr(v.find('=') + 1)});
        else return usage();
    }
    if (search < 1 || step < 0.5 || step > 64 || extra < 0) return usage();
    if (!slurp(argv[1], source)) { std::fprintf(stderr, "illisible : %s\n", argv[1]); return 2; }
    Json tables;
    if (!JsonReader::parse(source, tables)) { std::fprintf(stderr, "JSON invalide : %s\n", argv[1]); return 2; }
    if (!all_finite(tables, "", error)) { std::fprintf(stderr, "tables refusées : %s\n", error.c_str()); return 2; }
    if (!seed) seed = uint64_t(tables["recipe"]["seed"].num(1));
    // Les Titans en marche et leurs villes ne dépendent pas de la graine cherchée : ce sont des lieux connus de tous.
    Ronde ronde;
    std::vector<City> cities;
    if (!ronde.load(tables["ronde"], tables["zones"])) { std::fprintf(stderr, "La Ronde refusée : %s\n", ronde.error.c_str()); return 2; }
    if (instants > 0) { trace(ronde, instants); return 0; }
    if (!load_cities(tables["cities"], tables["plots"], ronde, cities, error)) { std::fprintf(stderr, "%s\n", error.c_str()); return 2; }
    if (tables_only) {
        // Tout lire, ne rien bâtir : de quoi vérifier une table changée en quelques millisecondes.
        const std::unique_ptr<World> none(new World);
        const std::unique_ptr<Land> lands(new Land);
        Recipe recipe;
        Flora flora;
        std::vector<Mannequin> beasts;
        if (!recipe.load(tables, error) || !flora.load(tables["flora"], recipe, error) || !load_mannequins(tables["mannequins"], beasts, error)) { std::fprintf(stderr, "recette refusée : %s\n", error.c_str()); return 2; }
        if (!lands->begin(tables, *none)) { std::fprintf(stderr, "%s\n", lands->error.c_str()); return 2; }
        return 0;
    }
    std::vector<Check> known = ronde.prove();
    for (auto& c : cities) { c.build(uint64_t(tables["recipe"]["seed"].num(1))); for (auto& k : c.prove()) known.push_back(k); }
    if (!report(known, quiet)) return 1;
    if (titans_only) {
        const std::unique_ptr<World> none(new World);   // les terres sont seulement lues, pas construites
        const std::unique_ptr<Land> lands(new Land);
        if (lands->begin(tables, *none)) return 0;
        std::fprintf(stderr, "%s\n", lands->error.c_str());
        return 2;
    }

    for (int t = 0; t < search; ++t, ++seed) {
        const std::unique_ptr<World> w(new World);  // plusieurs dizaines de mégaoctets : pas sur la pile
        Recipe probe;
        if (!probe.load(tables, error)) { std::fprintf(stderr, "recette refusée : %s\n", error.c_str()); return 2; }
        w->variant.assign(probe.town_variants.size(), 0);
        for (auto& f : faces) {
            bool known = false;
            for (size_t i = 0; i < probe.town_variants.size(); ++i) if (probe.town_variants[i].place == f.first)
                for (size_t k = 0; k < probe.town_variants[i].ids.size(); ++k) if (probe.town_variants[i].ids[k] == f.second) { w->variant[i] = int(k); known = true; }
            if (!known) { std::fprintf(stderr, "visage inconnu : %s=%s\n", f.first.c_str(), f.second.c_str()); return 2; }
        }
        if (!w->begin(tables, seed)) { std::fprintf(stderr, "recette refusée : %s\n", w->error.c_str()); return 2; }
        w->run();
        const bool good = w->all_checks_pass() && w->error.empty();
        if (!quiet || !good) for (auto& c : w->checks) if (!quiet || !c.ok) std::fprintf(good ? stdout : stderr, "%s %-20s %8.2f  %s\n", c.ok ? "ok    " : "REFUS ", c.id.c_str(), c.value, c.text.c_str());
        if (!w->error.empty()) std::fprintf(stderr, "graine %llu : %s", (unsigned long long)seed, w->error.c_str());
        if (!good) {
            // Où un corps tombe-t-il ? Une ligne par endroit : c'est là qu'il faut corriger les règles.
            std::vector<Stumble> where;
            w->stumbles(&where);
            V3 last{1e9, 0, 0};
            for (auto& s : where) {
                if (hypot2(s.p.x - last.x, s.p.y - last.y) > 5) std::fprintf(stderr, "       %s en %.1f %.1f %.1f, sol %.2f\n", s.why, s.p.x, s.p.y, s.p.z, w->height(s.p.x, s.p.y));
                last = s.p;
            }
            std::fprintf(stderr, "graine %llu refusée\n", (unsigned long long)seed);
            continue;
        }
        trace(*w, evenings);
        std::printf("graine %llu empreinte %016llx\n", (unsigned long long)seed, (unsigned long long)w->fingerprint());
        std::printf("nuit empreinte %016llx\n", (unsigned long long)w->night_fingerprint());
        const std::unique_ptr<Land> land(new Land);
        if (!land->begin(tables, *w)) { std::fprintf(stderr, "%s\n", land->error.c_str()); return 2; }
        land->run();
        if (!land->error.empty()) std::fprintf(stderr, "terres, graine %llu : %s\n", (unsigned long long)seed, land->error.c_str());
        if (!report(land->prove(), quiet) || !land->error.empty()) { std::fprintf(stderr, "graine %llu refusée\n", (unsigned long long)seed); continue; }
        std::printf("terres empreinte %016llx\n", (unsigned long long)land->fingerprint());
        for (int i = 0; i < extra; ++i) {
            const Dungeon d = make_dungeon(w->recipe.dungeons[size_t(i) % w->recipe.dungeons.size()], key(seed, 999, i));
            if (!d.proof.ok()) { std::fprintf(stderr, "donjon refusé : %s graine %llu\n", d.id.c_str(), (unsigned long long)d.seed); return 1; }
        }
        Flora flora;
        std::vector<Mannequin> beasts;
        if (!flora.load(tables["flora"], w->recipe, error) || !load_mannequins(tables["mannequins"], beasts, error)) { std::fprintf(stderr, "%s\n", error.c_str()); return 2; }
        if (!out.empty() && !(spill(out + "/ronde.json", describe(ronde)) && spill(out + "/cities.json", describe(cities)) && spill(out + "/land.json", describe(*land)))) return 1;
        if (!out.empty() && !(spill(out + "/world.json", describe(*w)) && spill(out + "/budgets.json", describe(measure_budget(*w, flora))) && layers(*w, out, step) && points(*w, flora, out) && skin(*w, out, step))) return 1;
        if (!kit_dir.empty() && !kit(*w, flora, beasts, kit_dir)) return 1;
        return 0;
    }
    std::fprintf(stderr, "aucune graine acceptée\n");
    return 1;
}
