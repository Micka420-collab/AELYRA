// Le monde d'un Titan, construit étape par étape à partir d'une recette et d'une graine.
// Même recette + même graine = même monde au centimètre près, sur le serveur, dans l'éditeur et dans le navigateur.
#pragma once
#include <string>
#include <vector>

#include "../night/night.h"
#include "anatomy.h"
#include "dungeon.h"
#include "hull.h"
#include "quarter.h"
#include "terrain.h"

namespace aelyra::world {

enum class Risk : uint8_t { Safe, Frontier, Pvp, Arena };
constexpr uint8_t kNoZone = 255;

struct Anchor { V2 p; double lead = 0; };
struct Zone {
    std::string id, name, biome, border;
    Risk risk = Risk::Safe;
    int lo = 1, hi = 1, danger = 0;
    bool warning = false, consent = false, tidal = false, outdoor = false;
    std::vector<Anchor> anchors;
    double reach = 1e9, alt_lo = -1e9, alt_hi = 1e9;
    // Mesuré par le générateur.
    double area = 0, walkable = 0, threat = 0, retreat = 0;
};
// Sol aplani : disque (w = 0) ou rectangle orienté.
struct Pad { V2 p; double r = 0, w = 0, d = 0, yaw = 0, z = 0, blend = 18, tilt = 0; };  // tilt : pente selon y local, hors d'Oréa seulement
struct Place {
    std::string id, zone, kind, name;
    V2 p;
    double r = 0, z = 0, yaw = 0;
    std::string dungeon;
};
struct Gate {
    std::string id, zone, to, kind;  // kind : bridge ou ford
    V2 a, b;                         // a dehors, b dans la zone de combat entre joueurs
    double za = 0, zb = 0;
    std::vector<V2> path;            // banc de sable pour un gué
    V2 neck;                         // le seuil lui-même : l'endroit où l'on ne peut plus contourner
    V2 sill;                         // où se dresse l'arche d'avertissement, tournée selon `yaw`
    double zs = 0, yaw = 0;
};
struct Path {
    std::string id, from, to;
    bool main = false;       // grande route, sûre
    bool migrates = false;   // peut se fermer une semaine sur plusieurs
    bool inside = false;     // relie deux seuils à l'intérieur d'une zone entre joueurs
    bool stone = false;      // rue de pierre : elle franchit le vide en viaduc au lieu de remblayer
    double width = 5, length = 0, climb = 0;
    std::vector<V3> pts;
};
// beneath : 1 là où elle passe sous un surplomb ; vide sur la carapace. dug : au plus profond, de combien elle entaille le sol qu'elle trouve.
struct River { std::vector<V3> pts; std::vector<float> width; bool lake_fed = false; std::vector<uint8_t> beneath; double dug = 0; };
// Une chute : l'eau quitte `top` vers `dir`, tombe en parabole, glisse sur une paroi trop raide et s'arrête à l'altitude `foot`.
// `path` : son chemin, du bord au bassin.
struct Fall { std::string id, name; V3 top; V2 dir; double width = 10, foot = 0; bool sea = false; std::vector<V3> path; };
// Ce qui cloche dans le ruisseau `i`, ou nullptr. `chasm` : il finit dans un gouffre. `above` reçoit vrai s'il finit en cascade.
const char* stream_fault(size_t i, const std::vector<River>& rivers, const std::vector<Fall>& falls, bool chasm, bool* above = nullptr);
struct Lake { V2 p; double z = 0, area = 0; std::string id; };
struct Rail { double from = 0, to = 0; int side = 1; };  // garde-corps : un tronçon, en mètres depuis a
// Passerelle : tablier de a à b, au-dessus de l'eau ou du vide. En pierre, elle porte des arches ; `piers` donne le pied de chaque pile.
struct Crossing { V3 a, b; double width = 4; std::vector<Rail> rails; bool stone = false; std::vector<V3> piers; };
struct Stumble { V3 p; const char* why; };       // là où un corps ne peut plus suivre un chemin
constexpr double kRiftHalf = 17;                 // demi-largeur moyenne d'un gouffre
constexpr double kGateLanding = 5.5;             // du chemin au tablier d'un pont de seuil, sur le palier plat

struct Arch { std::string id, quest; int zone_a = 0, zone_b = 0; V2 a, b; double za = 0, zb = 0, yaw_a = 0, yaw_b = 0; };
struct Plot { std::string id, type; int zone = 0; V2 p; double w = 0, d = 0, yaw = 0, z = 0; };
// Un module bâti : `kind` choisit le modèle, le reste le pose. sx, sy, sz sont des mètres.
// variant : bit 0 = brisé, les autres choisissent une forme. lean_a et lean_b sont les appuis d'une arche ou d'une dalle.
enum class Part : uint8_t {
    Pier, Arch, Wall, Slab, Stair, Hoop, Rubble, Lintel, Altar, Brazier, Basin, Kiln, Shelf, Channel, Rib, Cache,
    House, Stall, Boat, Dock, Lamp, Fence, Tent, Mast, Well, Crate, Bench, Anchor, Sign, Walkway,
    // La ville haute.
    Hall, Townhouse, Spire, Palace, Belfry, Rampart, Steps, Parapet, Banner, Pennant, Garland, Junk, Stage, Pavilion, BrokenBridge
};
struct Piece { uint8_t kind = 0, variant = 0; int16_t lean_a = -1, lean_b = -1; float x = 0, y = 0, z = 0, yaw = 0, sx = 1, sy = 1, sz = 1; };
struct Ruin {
    std::string id, kind, name;
    int zone = 0;
    V2 p;
    double yaw = 0, r = 0, z = 0;
    std::vector<Piece> pieces;
    V3 entrance, core, inscription;
    std::vector<V3> caches;
    bool open = false;       // entrée, cœur, inscription et caches accessibles à un corps de 0,9 m
};
struct Species {
    std::string id, name, home, disposition;
    int level = 1, group_min = 1, group_target = 1;
    double length = 1, speed = 3, aggro = 0;
    struct Variant { std::string id, name; double weight = 0; };
    std::vector<Variant> variants;
    struct Strain { std::string id, name, color; double weight = 0; };
    std::vector<Strain> strains;  // robes sauvages, vide si l'espèce n'est pas élevable
};
struct Beast { V2 p; int species = 0; uint8_t variant = 0; int8_t strain_a = -1, strain_b = -1; float yaw = 0; };
struct Herd { std::string id; int zone = 0, species = 0; V2 graze, drink, rest; double r = 20; std::vector<Beast> beasts; };
struct Camp { std::string id, kind, ruin; int zone = 0; V2 p; double r = 12; std::vector<Beast> beasts; std::vector<V2> loop; };
// Une meute de nuit, et le chemin fermé qu'elle suit au sol, en file. `level` : celui du lieu. `beside` : le lieu-dit le plus proche.
struct Pack { std::string id, beside; int zone = 0, level = 1; double length = 0; std::vector<V3> loop; };
// Une bête de meute dehors à un instant : sa meute, sa place dans la file, et la dureté de la nuit, d'une à trois lunes.
struct Prowler { int pack = 0, den = 0, moons = 0; night::Step step; };
// Un lieu habité : maisons, étals, lampes, pontons. `variant` distingue les quatre visages des Vannes-Basses.
struct Town { std::string id, variant; int zone = 0; V2 p; double r = 0; std::vector<Piece> pieces; };
// Entrée d'un donjon : `p` est le seuil, le corps du portail s'enfonce dans la direction `yaw`.
struct Door { std::string id, theme; int zone = 0; V2 p; double yaw = 0, z = 0; bool open = false; };
// Ce qui arrête un corps, de z0 à z1 : disque si w est nul, sinon rectangle orienté.
struct Solid { V2 p; double r = 0, w = 0, d = 0, yaw = 0, z0 = 0, z1 = 0; };
// Ce qui porte un corps au-dessus du sol : rectangle orienté, de hauteur z0 à un bout et z1 à l'autre.
struct Floor { V2 p; double w = 0, d = 0, yaw = 0, z0 = 0, z1 = 0; };
bool solid_of(const Piece& p, Solid& out);                   // un seul volume, pour les modules simples
void solids_of(const Piece& p, std::vector<Solid>& out);      // tous les volumes d'un module
struct Planted { std::string plant; V3 p; double yaw = 0, scale = 1; };  // un arbre posé à la main
double gap_to(const Solid& s, V2 q);
struct Find { std::string id, tier, item, ruin; int zone = 0; V3 p; double hint = 0; };
struct Node { std::string id, item, kind; int zone = 0; V3 p; float yaw = 0; };
struct Subarea { std::string id, name, feature; int zone = 0; V2 p; double r = 0; };
struct Check { std::string id, text; bool ok = false; double value = 0; };

// Drapeaux de circulation, par nœud de 4 m.
enum Walk : uint8_t { kWalkLand = 1, kWalkTidal = 2, kWalkDeck = 4, kVoid = 8, kDeep = 16, kSteep = 32, kLake = 64 };

// Un endroit d'où l'on voit quelque chose, et ce que la carte promet d'y montrer. La preuve tire un rayon vers chaque promesse.
struct Vista {
    enum Kind : uint8_t { None, Eye, Quarter, Fall, Place };
    struct Target { Kind kind = None; int index = 0; std::string id; };
    std::string id, name;
    V3 eye, look;
    double hfov = 1.5;
    std::vector<Target> sees;
    std::vector<std::pair<V2, V2>> fine;  // ce que l'affichage garde détaillé vu d'ici
};

struct Recipe {
    std::string id, name;
    uint64_t seed = 1;
    double size = 4032, tide_low = -2.6, tide_high = 1.2;
    Anatomy anatomy;
    Hull hull;                    // tête, cou, épaules et bord de la carapace : ce qui surplombe
    std::vector<Zone> zones;
    std::vector<Place> places;
    std::vector<Pad> place_pads;  // même ordre que places
    std::vector<Gate> gates;      // positions souhaitées
    struct Link { std::string id, from, to; bool main = false, migrates = false; double width = 4; bool stone = false; std::vector<V3> via; };  // via : tracé voulu ; z vaut -1e9 quand le sol décide
    std::vector<Link> links;
    // Une moitié d'arche se pose seule près de son lieu, ou à la main quand la vue compte : `set`, avec sa place et son cap.
    struct ArchSide { int zone = 0, near = 0; bool set = false; V2 at; double yaw = 0, z = 0; };
    struct ArchWish { std::string id, quest; ArchSide side[2]; };
    std::vector<ArchWish> arches;
    double arch_gate_distance = 250;
    std::vector<Ruin> ruins;
    std::vector<Plot> plots;
    std::vector<Species> species;
    struct Life { double herds = 0, camps = 0; std::vector<int> passive, hostile; };
    std::vector<Life> life;                         // même ordre que zones
    std::vector<std::pair<int, int>> herd_size;     // même ordre que species
    std::vector<std::string> habitat, role;         // même ordre que species
    struct Roamer { int species = 0, zone = 0; double loop = 400; };
    std::vector<Roamer> roamers;
    double walk_speed = 5.5, safe_margin = 45, road_margin = 16, arch_margin = 40, guard_share = 0.8;
    struct Tier { std::string id, name, where; double sites = 0, share = 0, hint = 30; std::vector<std::string> items; std::vector<std::pair<int, std::vector<std::string>>> by_zone; };
    night::Night nights;                            // les règles de la nuit : les mêmes que sur le serveur
    struct Prowl { bool packs = false; double sight = 0, leash = 0; };   // jusqu'où la meute d'une zone flaire et poursuit, au pire
    std::vector<Prowl> prowls;                      // même ordre que zones
    struct Trails { double per_km2 = 0, loop_lo = 220, loop_hi = 560, camp_gap = 12, rift_gap = 30, wall_gap = 1.5; int least = 0; } trails;
    std::vector<Tier> tiers;
    struct Ore { std::string id, name, kind, habitat; double per_km2 = 0; std::vector<int> zones; };
    std::vector<Ore> ores;
    double rotation_h = 6, pvp_bonus = 1;
    std::vector<DungeonRules> dungeons;
    // Banque de mots pour nommer les lieux-dits.
    struct Head { std::string text; bool feminine = false; };
    std::vector<std::pair<std::string, std::vector<Head>>> heads;                     // par forme de terrain
    std::vector<std::pair<std::string, std::vector<std::string>>> tails;              // par biome
    struct Adjective { std::string m, f; };
    std::vector<Adjective> adjectives;
    struct TownVariants { std::string place; std::vector<std::string> ids; std::vector<double> z; };
    std::vector<TownVariants> town_variants;
    UpperCity upper;
    std::vector<Vista> vistas;

    int species_index(const std::string& id) const;
    int zone_index(const std::string& id) const;
    // `bundle` réunit la recette et les tables du dépôt (zones, creatures, items…).
    bool load(const Json& bundle, std::string& error);

private:
    bool load_content(const Json& bundle, std::string& error);
    bool load_vistas(const Json& rows, std::string& error);
};

class World {
public:
    static constexpr int kN = 1009;       // nœuds de 4 m : 4 032 m
    static constexpr double kCell = 4;
    static constexpr int kZ = 505;        // nœuds de 8 m pour les zones et les chemins

    Recipe recipe;
    uint64_t seed = 0;
    std::string error;

    std::vector<int> variant;             // visage choisi pour chaque lieu de recipe.town_variants

    bool begin(const Json& bundle, uint64_t seed_or_zero);
    int stage_count() const;
    const char* stage_name(int stage) const;
    void run_stage(int stage);
    void run() { for (int i = 0; i < stage_count(); ++i) run_stage(i); }

    // Surface exacte où l'on marche, à n'importe quel point : là où un volume surplombe, c'est la nappe du dessus.
    double height(double x, double y) const;
    double under(double x, double y) const;    // la nappe du dessous ; égale à height() partout ailleurs
    bool hangs(double x, double y) const;      // vrai là où deux nappes se superposent
    bool on_skin(double x, double y) const;    // vrai sur la tête et le cou : la nappe du haut y est de la peau, pas de la carapace
    double beyond(double x, double y) const;   // mètres jusqu'au bord de la rue, du lieu ou du ruisseau le plus proche ; négatif dedans
    // De combien le sol dessiné plonge sous la peau du Titan : à l'approche du bord d'un surplomb, et sur la tête loin des rues.
    // Leur rencontre trace une ligne douce. On marche toujours à height().
    static constexpr double kSunk = 1.6;
    double sunk(double x, double y) const;
    static constexpr double kSame = 0.02;      // sous cet écart, les deux nappes sont confondues
    // Près d'une rupture de la nappe, un triangle dont la normale monte moins que cela est le rideau qui pendrait dans le vide.
    double curtain(double step) const;
    double slope(double x, double y) const;  // tangente de la pente, mesurée sur 2 m
    // La peau finie : la maille des volumes, posée juste sous les rues et les terrasses qui entaillent le rebord.
    // walk : 255 là où l'on marche dessus, et où le sol fin peut la remplacer. foot : 255 là où elle entre dans le sol, d'où la mousse monte.
    struct Peel { Net net; std::vector<uint8_t> walk, foot; };
    Peel peel(double cell) const;
    // Le sol fin posé sur les volumes : rues, terrasses, dos de la carapace. Une nappe ne porte qu'une altitude par point : quand celle
    // du dessous sert de relief, celle du dessus se livre à part, sur la même grille, pour que leurs bords se touchent.
    struct Crust { std::vector<V3> p, n; std::vector<uint8_t> matter; std::vector<uint32_t> idx; };   // matter : `kLayers` poids par sommet
    Crust crust(double step) const;
    uint8_t zone_at(double x, double y) const;
    // Matière du sol : herbe, terre, roche, carapace, sable, vase, cendre, pavage. La somme des poids fait 255.
    static constexpr int kLayers = 8;
    void surface(double x, double y, double slope_here, uint8_t out[kLayers]) const;
    static void shaded(double z, uint8_t out[kLayers]);   // la même, sous un surplomb : rien n'y pousse
    const Zone* zone_of(double x, double y) const { const uint8_t z = zone_at(x, y); return z == kNoZone ? nullptr : &recipe.zones[z]; }

    // Résultats.
    Grid<float> base, hard, shell, ground;   // relief érodé, dureté, carapace nue, sol fini à 4 m
    Grid<float> low;                         // la nappe du dessous : le fond de la mer sous la tête, la peau sous le rebord
    Grid<uint8_t> torn;                      // 1 là où la nappe du haut se rompt, au bord d'un surplomb
    Grid<float> hide;                        // 0 à 1 : la nappe du haut est de la peau, pas de la carapace
    Grid<float> polish;                      // 0 à 1 : peau et grandes côtes lisses, que le détail de roche n'abîme pas
    Field field;                             // les volumes, échantillonnés à 4 m
    Grid<float> coast;                       // distance à la côte, négative à terre
    Grid<uint8_t> zone;                      // 8 m
    Grid<float> rift;                        // distance à l'axe du gouffre le plus proche, 4 m
    Grid<float> road_d, road_z, river_d, river_z, river_w;
    Grid<float> wet;                         // humidité, 0 à 1
    Grid<uint8_t> walk;                      // drapeaux Walk
    Flow flow;
    std::vector<Pad> pads;
    std::vector<Place> places;
    std::vector<Gate> gates;
    std::vector<Path> paths;
    std::vector<River> rivers;
    std::vector<Fall> falls;                 // les chutes du rebord
    std::vector<Lake> lakes;
    std::vector<Crossing> crossings;
    Grid<float> travel;                      // secondes de marche depuis l'abri le plus proche, 8 m
    std::vector<Arch> arches;
    std::vector<Plot> plots;
    std::vector<Ruin> ruins;
    std::vector<Town> towns;
    std::vector<Door> doors;
    std::vector<Dungeon> dungeons;
    std::vector<Herd> herds;
    std::vector<Camp> camps;
    std::vector<Pack> packs;                 // meutes de nuit
    std::vector<Find> finds;
    std::vector<Node> nodes;
    std::vector<Subarea> subareas;
    std::vector<std::vector<V3>> lanes;      // voies des terrasses et escaliers de la ville haute, parcourues par la preuve
    std::vector<Planted> planted;
    std::vector<Check> checks;

    V2 nearest_road(V2 p) const;             // le point de chemin le plus proche
    // Niveau conseillé à cet endroit : il monte avec la distance à l'abri, dans la fourchette de la zone.
    int level_at(V2 p, int zone_index) const;
    // Chemins fermés la semaine donnée. Le réseau reste toujours d'un seul tenant.
    std::vector<int> closed_paths(int week) const;
    // Trouvailles actives à une rotation donnée. La clé reste sur le serveur.
    std::vector<int> active_finds(uint64_t k0, uint64_t k1, int64_t rotation) const;
    // Cases d'une zone entre joueurs qu'un marcheur atteint sans passer un seuil : il ne doit y en avoir aucune.
    size_t pvp_leaks(std::vector<V2>* where = nullptr) const;
    // Collisions du décor : les mêmes pour l'aperçu, le serveur et les tests.
    std::vector<Solid> solids() const;
    std::vector<Floor> floors() const;
    // Fait marcher un corps sur chaque chemin, chaque pont de seuil et chaque gué, sur les vrais sols et entre les vrais
    // murs. Rend le nombre d'endroits où il tombe, bute ou se noie : il ne doit y en avoir aucun.
    size_t stumbles(std::vector<Stumble>* where = nullptr) const;
    // Ce que la table de la ville haute promet et que la carte finie n'a pas : une rue sans maison, un quai isolé, un arbre oublié.
    std::vector<std::string> unbuilt() const;
    // Les promesses qu'un belvédère ne tient pas : hors du cadre, ou cachées par le relief, un volume ou un bâtiment.
    std::vector<std::string> hidden(const Vista& v) const;
    uint64_t fingerprint() const;            // le jour, sans les meutes
    uint64_t night_fingerprint() const;      // les meutes seules
    std::vector<Prowler> prowlers(night::Ms t) const;   // qui marche à cette heure du serveur, et où, avant tout combat
    bool all_checks_pass() const;

private:
    struct Taken { V2 p; double r = 0; };
    enum class Prefer : uint8_t { Any, Vantage, Hidden, Water, Remote };
    struct Wish { int zone = 0; double r = 10, rough = 3, road_lo = 0, road_hi = 1e9, road_cap = 1e9, floor = -1e9, near_r = 1e9, spread = 30, gate_away = 0; V2 near; Prefer prefer = Prefer::Any; };
    bool find_spot(const Wish& w, uint64_t salt, V2& out) const;
    void stage_sites();
    void stage_builds();
    void stage_life();
    void stage_finds();
    void stage_names();
    struct Tracks;                                       // night.cpp : où une meute peut passer, et le tour qu'elle y fait
    void stage_night();
    void prove_night();
    void stage_dungeons();
    void stage_proofs();
    void survey();                                       // cartes de distance et temps de marche
    void measure_ground();
    void measure_zones();
    double walk_step(int i, int j, int d) const;         // secondes, ou négatif si l'on ne passe pas
    void add_pad(Pad p, double min_blend, double max_blend);
    void refresh_pad(const Pad& p);
    void refresh_ground(int i0, int j0, int i1, int j1);
    V2 toward_road(V2 p) const;
    void build_ruin(Ruin& r);
    void build_town(const Place& place, const std::string& face);
    void build_lamps();
    void reserve_quarters();
    void build_quarters();
    void hang_banners();
    void place_doors();
    void prove_doors();
    std::vector<uint32_t> open_nodes(int zone, double road_margin, double safe_margin, double place_margin) const;

    uint32_t s32(uint32_t salt) const { return uint32_t(mix64(seed ^ (uint64_t(salt) << 32))); }
    void stage_relief(int level);
    void raise_hull();
    void resurface(size_t k, double z);                  // change un nœud du relief ; les deux nappes bougent ensemble là où rien ne surplombe
    void stage_zones();
    void stage_rifts();
    void stage_pads();
    void stage_water();
    void stage_roads();
    void stage_ground();
    void span_crossings();
    void hang_rails();
    void sink_piers(Crossing& c) const;
    Cover ground_over(const Field& f) const;             // ce que le sol fin recouvre de la peau
    double shaped(double x, double y, bool with_roads) const;
    void index_pads();

    Grid<float> prev_, prev_target_;
    std::vector<uint8_t> keep_;
    StripIndex road_strips_, street_strips_, river_strips_;
    std::vector<std::vector<uint16_t>> pad_index_;  // par dalle de 64 m
    std::vector<Taken> taken_;
    std::vector<std::pair<float, float>> travel_span_;  // par zone : 5e et 95e centiles
    std::vector<std::vector<uint32_t>> zone_nodes_;     // cases de 8 m de chaque zone
    Grid<float> road8_, fresh8_, safe8_, pvp8_, prominence_;
};

}  // namespace aelyra::world
