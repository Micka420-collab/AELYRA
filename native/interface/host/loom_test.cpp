// L'écran des compétences face au vrai serveur de zone : des gestes au hasard d'un côté, Realm::weave de l'autre, et un réseau entre les deux.
//   loom_test <design/data> <design/interface/catalogue.json> [graine] [vies]
//
// L'écran dit d'avance ce que le serveur permettra. Ici, chaque demande qui en part arrive à une vraie zone, plus ou moins tard, pendant que la
// personne gagne des niveaux, se bat, tombe, change d'école, entre dans un donjon ou perd la connexion :
//  - au calme, tout ce que l'écran laisse valider est accepté ;
//  - un refus vient toujours du moment, jamais de l'arbre, et il ne défait pas le brouillon ;
//  - rien d'autre qu'une demande acceptée ne change un arbre, et l'écran finit toujours par montrer ce que la zone garde.
#include <deque>
#include <memory>
#include <numeric>
#include <random>

#include "../loom.h"
#include "combat/talents.h"
#include "zone/table_test.h"

static constexpr auto expect = check;          // « check » est une macro d'Unreal, et aucun fichier de ce dossier n'en porte le nom
static int gestures = 0, sent = 0, sewn = 0, turned = 0, lost = 0;

// Ce que le serveur envoie : une nouvelle de la personne, ou la réponse à sa demande. L'ordre entre les deux n'est pas promis par Unreal.
struct Word {
    bool news = true, ok = false;
    ui::Weave state;
    std::string verb, why;
};

struct Journey {
    const Library& lib;
    const ui::Catalog& catalog;
    std::mt19937 dice;
    Table t;
    std::vector<std::string> schools;
    std::map<std::string, std::string> trees;      // ce que l'essai a vu accepter, école par école
    std::unique_ptr<ui::Loom> s;
    std::deque<ui::Request> up;
    std::deque<Word> down;
    uint32_t told = 0;
    Id me = 0;

    Journey(const Library& l, const ui::Catalog& c, uint32_t seed) : lib(l), catalog(c), dice(seed), t(l, seed, {}, nullptr) {
        for (auto& kit : lib.starters) schools.push_back(kit.first);
        const int level = 1 + pick(24), school = pick(int(schools.size()));
        me = t.join("lune", schools[size_t(school)].c_str(), "Yin", {}, false, level);
        give(t, "lune", "", 100000);
        for (auto& kit : lib.starters) give(t, "lune", kit.second.at("weapon"), 2);
        open();
    }

    int pick(int n) { return int(dice() % unsigned(n)); }
    const Record& record() const { return *t.realm.record("lune"); }
    ui::Weave state() const { return {record().class_id, record().level, record().talents}; }
    bool calm() { const Unit& u = raw(t, me); return u.alive && !t.realm.sealed && !t.realm.fighting(me) && !u.acting && !u.dashing && t.realm.now() >= u.busy_until; }

    void open() {
        s = std::make_unique<ui::Loom>(catalog);
        s->verbs({"weave"});
        s->device(ui::Device(pick(3)));
        s->opened();
        up.clear();
        down.clear();
        told = 0;
        tell();
    }
    void tell() {                                  // la zone ne parle que si quelque chose a changé
        if (told == record().revision * 1000 + uint32_t(record().level)) return;
        told = record().revision * 1000 + uint32_t(record().level);
        Word w;
        w.state = state();
        down.push_back(w);
    }

    // Un geste à l'écran : surtout des points, souvent la validation, parfois une autre école, un conseil ou une touche.
    void gesture() {
        ++gestures;
        const int what = pick(100);
        const auto touch = [&](const char* zone, int n, ui::Mouse how = ui::Mouse::Click) { s->mouse(how, ui::Focus::name(zone, pick(n))); };
        if (s->dialog().open && pick(2)) s->mouse(ui::Mouse::Click, pick(2) ? "Dialogue_Oui" : "Dialogue_Non");
        else if (what < 46) touch("Point", ui::Loom::kPoints);
        else if (what < 56) touch("Point", ui::Loom::kPoints, ui::Mouse::Second);
        else if (what < 62) touch("Conseil", ui::Loom::kAdvices);
        else if (what < 66) touch("Geste", 2);
        else if (what < 80) touch("Valider", 1);
        else if (what < 83) touch("Pied", 2);
        else if (what < 88) touch("Ecole", ui::Loom::kSchools);
        else s->act(ui::Act(pick(int(ui::Act::Count))));
        if (s->closing()) s->opened();
        for (auto& r : s->requests()) { up.push_back(r); ++sent; }
    }

    // Le monde n'attend pas que la personne ait fini de coudre.
    void world() {
        const int what = pick(100);
        if (what < 3) {
            expect(t.realm.raise("lune", std::min(lib.reference.rules.level_max, record().level + 1 + pick(2)), t.error) || record().level == lib.reference.rules.level_max, t.error);
        } else if (what < 5) {
            hero(t, me).fought = t.realm.now() - lib.rules.combat + .1 + .05 * pick(20);      // un combat qui finit bientôt
        } else if (what < 7) {
            raw(t, me).alive = false;
        } else if (what < 14) {
            raw(t, me).alive = true;
        } else if (what < 16) {
            t.realm.sealed = true;
        } else if (what < 26) {
            t.realm.sealed = false;
        } else if (what < 29) {
            const std::string& other = schools[size_t(pick(int(schools.size())))];
            if (other != record().class_id) t.realm.request(me, "equip", {lib.starters.at(other).at("weapon")});
        } else if (what < 30 && raw(t, me).alive && calm()) {       // coupure : ce qui était en route se perd, le brouillon aussi
            t.realm.leave(me);
            t.turn();
            me = t.join("lune", record().class_id.c_str(), "Yin", {}, false, 1);
            open();
            ++lost;
        }
    }

    // La zone lit une demande. Au calme, et si l'école n'a pas changé en route, elle accepte tout ce que l'écran a laissé partir.
    void serve() {
        const ui::Request r = up.front();
        up.pop_front();
        expect(r.verb == "weave" && r.args.size() == 2, "une seule demande existe");
        const bool quiet = calm(), same = r.args[0] == record().class_id;
        const Reply got = t.realm.request(me, r.verb, r.args);
        const std::string when = r.args[0] + " « " + r.args[1] + " » au niveau " + std::to_string(record().level) + " : ";
        if (got.ok) { trees[r.args[0]] = Trame::tidy(r.args[1]); ++sewn; }
        else {
            ++turned;
            expect(!quiet || !same, when + "l'écran l'a laissé partir, le serveur répond « " + got.why + " »");
            expect(got.why == "Cet arbre est celui d’une autre école" || got.why == "La Trame ne se recoud pas ici" || got.why == "Tu es à terre" || got.why == "Impossible en combat", when + got.why);
        }
        Word w;
        w.news = false; w.ok = got.ok; w.verb = r.verb; w.why = got.why;
        down.push_back(w);
        tell();
        if (got.ok && down.size() > 1 && pick(2)) std::swap(down[down.size() - 1], down[down.size() - 2]);      // la nouvelle peut doubler la réponse
    }

    void hear() {
        const Word w = down.front();
        down.pop_front();
        const std::vector<int> draft = s->ranks();
        if (w.news) { expect(s->woven(w.state), "l'écran refuse l'état de la zone"); s->refresh(); return; }
        s->answer(w.verb, w.ok, w.why);
        expect(s->ranks() == draft, "une réponse ne touche pas au brouillon");
    }

    // L'écran rouvert sur l'école portée, sans question en suspens. Le brouillon, lui, ne bouge pas.
    static void home(ui::Loom& loom) {
        loom.opened();
        for (int k = 0; !loom.mine() && k < ui::Loom::kSchools; ++k) loom.show(loom.shown() + 1);
        loom.refresh();
    }

    // Ce que la zone garde, et ce que l'écran en montre une fois tout arrivé.
    void settled() {
        while (!up.empty() || !down.empty()) { if (!up.empty()) serve(); while (!down.empty()) hear(); }
        ui::Loom copy = *s;
        home(copy);
        if (copy.changed()) copy.mouse(ui::Mouse::Click, "Pied_00");
        expect(!copy.changed(), "annuler rend l'arbre cousu");
        for (size_t i = 0; i < catalog.talents.size(); ++i) {
            copy.show(int(i));
            const auto it = record().talents.find(catalog.talents[i].class_id);
            expect(Pattern::encode(copy.ranks()) == (it == record().talents.end() ? "" : it->second), catalog.talents[i].class_id + " : l'écran ne montre pas ce que la zone garde");
        }
    }

    void live(int steps) {
        for (int n = 0; n < steps; ++n) {
            gesture();
            world();
            if (!up.empty() && pick(3)) serve();
            while (!down.empty() && pick(3)) hear();
            t.turn();
            tell();
            for (auto& tree : record().talents) expect(tree.second == trees[tree.first], tree.first + " : un arbre a changé sans qu'on le demande");
            for (auto& tree : trees) expect(tree.second.empty() || record().talents.count(tree.first), tree.first + " : un arbre a disparu");
            if (n % 40 == 39) settled();
        }
        // Le calme revient : ce qui est à l'écran se coud, tel quel.
        settled();
        t.realm.sealed = false;
        raw(t, me).alive = true;
        t.wait(lib.rules.combat + 1);
        home(*s);
        const std::string code = Pattern::encode(s->ranks());
        s->act(ui::Act::Alt2);
        for (auto& r : s->requests()) { up.push_back(r); ++sent; }
        settled();
        const auto mine = record().talents.find(record().class_id);
        expect(!s->changed() && (mine == record().talents.end() ? "" : mine->second) == code, "au calme, l'arbre de l'écran est celui de la zone : « " + code + " »");
    }
};

// Un catalogue abîmé ne s'ouvre pas. Ses nombres servent de places dans des tables : chacun est vérifié avant de servir.
static Json whole(double n) { Json j; j.kind = Json::Number; j.number = n; return j; }
static Json word(const char* text) { Json j; j.kind = Json::String; j.text = text; return j; }
static Json list(std::initializer_list<double> numbers) { Json j; j.kind = Json::Array; for (double n : numbers) j.items.push_back(whole(n)); return j; }
static void spoiled(const Json& sound) {
    chapter = "catalogue abîmé";
    struct Fault { const char* what; const char* why; void (*spoil)(Json& talents, Json& tree); };
    const auto refused = [&](const Fault& fault) {
        Json data = sound;
        Json& talents = *data.find("talents");
        fault.spoil(talents, *talents.find("trees")->find("blade"));
        ui::Catalog catalog;
        std::string why;
        const bool open = catalog.load(data, why);
        expect(!open && why.find(fault.why) == 0, std::string(fault.what) + " : « " + why + " »");
    };
#define NODE(i) tree.find("nodes")->items[i]
#define ADVICE(i) tree.find("patterns")->items[i]
    for (const Fault& fault : std::initializer_list<Fault>{
             {"une quatrième branche", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("branch", whole(3)); }},
             {"une branche d'avant la première", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("branch", whole(-1)); }},
             {"une branche qui n'est pas un nombre", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("branch", word("0")); }},
             {"un étage zéro", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("stratum", whole(0)); }},
             {"un septième étage", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("stratum", whole(7)); }},
             {"une couture vers une quatrième branche", "point mal écrit", [](Json&, Json& tree) { NODE(30).set("between", list({0, 3})); }},
             {"une couture qui part d'une quatrième branche", "point mal écrit", [](Json&, Json& tree) { NODE(30).set("between", list({3, 0})); }},
             {"une couture qui part d'avant la première", "point mal écrit", [](Json&, Json& tree) { NODE(30).set("between", list({-1, 0})); }},
             {"une couture vers avant la première", "point mal écrit", [](Json&, Json& tree) { NODE(30).set("between", list({0, -1})); }},
             {"une couture à un seul bout", "point mal écrit", [](Json&, Json& tree) { NODE(30).set("between", list({0})); }},
             {"une couture à trois bouts", "point mal écrit", [](Json&, Json& tree) { NODE(30).set("between", list({0, 1, 2})); }},
             {"une sorte inconnue", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("kind", word("thread")); }},
             {"un point sans nom", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("name", word("")); }},
             {"un point sans signe", "point mal écrit", [](Json&, Json& tree) { NODE(0).set("sign", word("")); }},
             {"un rang sans texte", "point mal écrit", [](Json&, Json& tree) { NODE(0).find("ranks")->items.pop_back(); }},
             {"un rang de trop", "point mal écrit", [](Json&, Json& tree) { NODE(0).find("ranks")->items.push_back(word("+8 %")); }},
             {"un conseil vers un point qui n'existe pas", "arbre conseillé mal écrit", [](Json&, Json& tree) { ADVICE(0).find("path")->items.back() = whole(33); }},
             {"un conseil vers un point d'avant le premier", "arbre conseillé mal écrit", [](Json&, Json& tree) { ADVICE(0).find("path")->items.back() = whole(-1); }},
             {"un conseil qui n'est pas un nombre", "arbre conseillé mal écrit", [](Json&, Json& tree) { ADVICE(0).find("path")->items.back() = word("3"); }},
             {"un point de moins", "arbre d'une autre forme", [](Json&, Json& tree) {
                  tree.find("nodes")->items.pop_back();
                  for (auto& a : tree.find("patterns")->items) for (auto& i : a.find("path")->items) if (i.number > 31) i = whole(31);
              }},
             {"un point de plus", "arbre d'une autre forme", [](Json&, Json& tree) { tree.find("nodes")->items.push_back(NODE(32)); }},
             {"un conseil de moins", "arbre d'une autre forme", [](Json&, Json& tree) { tree.find("patterns")->items.pop_back(); }},
             {"un conseil de plus", "arbre d'une autre forme", [](Json&, Json& tree) { tree.find("patterns")->items.push_back(ADVICE(5)); }},
             {"une branche de plus", "arbre d'une autre forme", [](Json&, Json& tree) { tree.find("branches")->items.push_back(tree.find("branches")->items[0]); }},
             {"aucun point par niveau", "règles absentes", [](Json& talents, Json&) { talents.find("rules")->set("points_per_level", whole(0)); }},
             {"aucun maître-point permis", "règles absentes", [](Json& talents, Json&) { talents.find("rules")->set("masters_max", whole(0)); }},
             {"aucun étage", "règles absentes", [](Json& talents, Json&) { talents.find("rules")->find("strata")->items.clear(); }},
             {"des coutures sans niveau", "règles absentes", [](Json& talents, Json&) { talents.find("rules")->find("seam")->set("level", whole(0)); }},
             {"un rang de deux chiffres", "un rang tient en un chiffre", [](Json& talents, Json&) { talents.find("rules")->find("ranks")->set("stitch", whole(10)); }},
             {"un point sans rang", "un rang tient en un chiffre", [](Json& talents, Json&) { talents.find("rules")->find("ranks")->set("master", whole(0)); }},
             {"aucun arbre", "aucun arbre de compétences", [](Json& talents, Json&) { talents.find("trees")->fields.clear(); }}})
        refused(fault);
#undef NODE
#undef ADVICE
    ui::Catalog twice;                                                  // relu, il ne garde rien de la première lecture
    std::string why;
    const bool read = twice.load(sound, why) && twice.load(sound, why);
    expect(read && twice.talents.size() == size_t(ui::Loom::kSchools) && twice.pattern.strata() == ui::Loom::kStrata, "relu deux fois : " + why);
    chapter = "";
}

int main(int argc, char** argv) {
    if (argc < 3) { std::printf("loom_test <design/data> <catalogue.json> [graine] [vies]\n"); return 2; }
    Library lib;
    std::string error;
    if (!lib.load(read_tables(argv[1]), error)) { std::printf("%s\n", error.c_str()); return 2; }
    Json data;
    ui::Catalog catalog;
    if (!JsonReader::parse(slurp(argv[2]), data) || !catalog.load(data, error)) { std::printf("catalogue illisible : %s\n", error.c_str()); return 2; }
    spoiled(data);
    const uint32_t seed = argc > 3 ? uint32_t(std::strtoul(argv[3], nullptr, 10)) : 1;
    const int lives = argc > 4 ? std::atoi(argv[4]) : 40;
    for (int n = 0; n < lives; ++n) {
        const std::string name = "vie " + std::to_string(seed + uint32_t(n));
        chapter = name.c_str();
        Journey(lib, catalog, seed + uint32_t(n)).live(600);
        chapter = "";
    }
    expect(sewn > lives * 5 && turned > lives && lost > 0, "une partie qui n'essaie rien ne prouve rien");
    std::printf("%d vies, %d gestes, %d demandes, %d arbres cousus, %d refus, %d coupures : %d echec(s)\n", lives, gestures, sent, sewn, turned, lost, failures);
    return failures ? 1 : 0;
}
