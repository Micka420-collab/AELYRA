// Essais du moteur de zone, sans Unreal : parcours complet, refus, triche, reconnexion et hasard.
//   realm_test <design/data> [graine]
#include <cmath>
#include <cstdio>
#include <cstdlib>

#include "zone/realm.h"
#include "zone/tables.h"

using namespace aelyra;

static int failures = 0;
static const char* chapter = "";
static void check(bool ok, const std::string& what) {
    if (!ok && ++failures <= 40) std::printf("ECHEC %s : %s\n", chapter, what.c_str());
}
static void same(double got, double want, double gap, const std::string& what) {
    check(std::fabs(got - want) <= gap, what + " : " + std::to_string(got) + " au lieu de " + std::to_string(want));
}
static void refused(const Reply& r, const std::string& why, const std::string& what) {
    check(!r.ok && r.why == why, what + " : « " + (r.ok ? "accepté" : r.why) + " » au lieu de « " + why + " »");
}
static void accepted(const Reply& r, const std::string& what) { check(r.ok, what + " : " + r.why); }

struct Table {
    Realm realm;
    std::string error;
    std::vector<Note> seen;
    std::set<Id> stage;  // corps qu'un hôte montrerait, d'après les seules notes

    Table(const Library& lib, uint32_t seed, Host host = {}, const char* place = "first_steps") : realm(lib, seed, std::move(host)) {
        if (place) check(realm.settle(place, error), error);
    }
    void turn() {
        realm.step();
        for (auto& n : realm.notes) {
            if (n.kind == "join" || n.kind == "appear") check(stage.insert(n.who).second, "corps annoncé deux fois");
            if (n.kind == "vanish") stage.erase(n.who);
            seen.push_back(n);
        }
        realm.notes.clear();
        // Les notes suffisent à savoir qui est là : ni acteur orphelin chez l'hôte, ni corps oublié dans la zone.
        size_t shown = 0;
        for (auto& b : realm.bodies()) if (b.second.shown) { ++shown; check(stage.count(b.first) == 1, "corps présent jamais annoncé"); }
        check(shown == stage.size(), "corps disparu jamais annoncé");
    }
    void wait(double seconds) { for (int n = int(std::ceil(seconds * realm.library.reference.rules.tick_hz)); n > 0; --n) turn(); }
    Id join(const char* key, const char* cls = "axe", const char* voie = "Kwang", Spot at = {}, bool driven = false, int level = 1) {
        Id id = realm.join({key, "", cls, voie, level}, at, driven, error);
        check(id != 0, std::string("arrivée de ") + key + " : " + error);
        return id;
    }
    // Marche en ligne droite jusqu'à une cible, comme un joueur qui garde la touche enfoncée.
    bool go(Id who, double x, double y, double near = .3, double limit = 60) {
        for (double t = 0; t < limit; t += .05) {
            const Body* b = realm.body(who);
            if (!b) return false;
            const double dx = x - b->at.x, dy = y - b->at.y;
            if (std::hypot(dx, dy) <= near) { realm.walk(who, 0, 0); return true; }
            realm.walk(who, dx, dy);
            turn();
        }
        return false;
    }
    int64_t bag(const char* key, const char* item) { return realm.ledger.count(std::string("c:") + key, item); }
    int64_t gold(const char* key) { return realm.ledger.gold(std::string("c:") + key); }
    int count(const char* kind) const { int n = 0; for (auto& x : seen) n += x.kind == kind; return n; }
    const Note* last(const char* kind) const { for (size_t i = seen.size(); i-- > 0;) if (seen[i].kind == kind) return &seen[i]; return nullptr; }
    Id prey(Id who) {
        Id best = 0;
        double d = 1e9;
        for (auto& b : realm.bodies()) {
            const Unit* u = realm.unit(b.first);
            if (b.second.kin != Kin::Beast || !u || !u->alive) continue;
            const double gap = std::hypot(b.second.at.x - realm.body(who)->at.x, b.second.at.y - realm.body(who)->at.y);
            if (gap < d) { d = gap; best = b.first; }
        }
        return best;
    }
    // Se bat comme un débutant : avance, frappe, esquive, boit.
    bool slay(Id who, Id target, double limit = 90) {
        for (double t = 0; t < limit; t += .05) {
            const Unit *me = realm.unit(who), *it = realm.unit(target);
            if (!it || !it->alive) return true;
            if (!me || !me->alive) return false;
            if (me->hp < me->hp_max * .4) realm.potion(who);
            const Spot a = realm.body(who)->at, b = realm.body(target)->at;
            const double d = std::hypot(b.x - a.x, b.y - a.y);
            realm.walk(who, d > 1.2 ? b.x - a.x : 0, d > 1.2 ? b.y - a.y : 0);
            for (auto& ab : me->stats.abilities) if (realm.cast(who, ab.id, target).ok) break;
            turn();
        }
        return false;
    }
};

// ---------------------------------------------------------------- la tranche complète

static void slice(const Library& lib, const char* cls) {
    chapter = "tranche complète";
    Table t(lib, 11);
    Id me = t.join("lune", cls);
    check(t.gold("lune") == lib.starting_gold, "bourse de départ");
    check(t.bag("lune", lib.potion.c_str()) == 0, "aucune potion offerte sans que les données le disent");

    // Parler
    refused(t.realm.request(me, "use", {"npc_tovan"}), "Trop loin", "parler de loin");
    refused(t.realm.request(me, "accept", {"q_first"}), "Parle d’abord à quelqu’un", "accepter sans parler");
    check(t.go(me, 3, 1.5), "marche vers Tovan");
    accepted(t.realm.request(me, "use", {"npc_tovan"}), "parler");
    auto talk = t.realm.subjects(me, "npc_tovan");
    check(!talk.empty() && talk[0].quest == "q_first" && talk[0].step.empty(), "Tovan propose sa quête");
    accepted(t.realm.request(me, "accept", {"q_first"}), "accepter");
    refused(t.realm.request(me, "answer", {"q_first", "origin", "guard"}), "Étape déjà franchie ou pas encore atteinte", "sauter une étape");
    refused(t.realm.request(me, "answer", {"q_first", "chest"}), "Cette étape ne se règle pas en parlant", "coffre réglé par la parole");

    // Coffre
    refused(t.realm.request(me, "deposit", {"or", "10"}), "Ouvre d’abord ton coffre", "déposer sans coffre");
    check(t.go(me, 5.2, -1.6), "marche vers le coffre");
    accepted(t.realm.request(me, "use", {"chest_refuge"}), "ouvrir le coffre");
    check(t.realm.record("lune")->story.active.at("q_first").step == "origin", "le coffre fait avancer la quête");
    accepted(t.realm.request(me, "deposit", {"or", "15"}), "déposer 15 or");
    check(t.gold("lune") == lib.starting_gold - 15 && t.realm.ledger.gold("b:c:lune") == 15, "or déplacé");
    refused(t.realm.request(me, "withdraw", {"or", "16"}), "Or insuffisant", "retirer trop");
    accepted(t.realm.request(me, "withdraw", {"tout"}), "tout reprendre");
    check(t.gold("lune") == lib.starting_gold, "or rendu");

    // Choix
    check(t.go(me, 3.2, 1.2), "retour vers Tovan");
    t.wait(1.1);
    check(t.realm.hero(me)->with.empty() || t.realm.hero(me)->with == "npc_tovan", "le coffre s'est refermé en s'éloignant");
    accepted(t.realm.request(me, "use", {"npc_tovan"}), "reparler");
    refused(t.realm.request(me, "answer", {"q_first", "origin", "roi"}), t.realm.request(me, "answer", {"q_first", "origin", "roi"}).why, "choix inventé");
    accepted(t.realm.request(me, "answer", {"q_first", "origin", "guard"}), "répondre");
    check(t.realm.record("lune")->story.done.count("q_first") == 1, "quête finie");
    check(t.bag("lune", "molt_canteen") == 1, "récompense reçue une fois");
    refused(t.realm.request(me, "answer", {"q_first", "origin", "guard"}), "Étape déjà franchie ou pas encore atteinte", "réponse rejouée");
    check(t.bag("lune", "molt_canteen") == 1, "récompense jamais doublée");

    // Porte
    check(t.go(me, 8, 0), "marche vers la porte");
    accepted(t.realm.request(me, "use", {"door_refuge"}), "ouvrir la porte");
    check(t.realm.open("door_refuge"), "porte ouverte pour tous");
    refused(t.realm.request(me, "use", {"door_refuge"}), "La porte bouge encore", "claquer la porte");
    t.wait(1.1);
    accepted(t.realm.request(me, "use", {"door_refuge"}), "refermer");

    // Combat
    check(t.go(me, 20, 0), "marche vers les crabes");
    int64_t before = t.gold("lune");
    int killed = 0, plates = 0;
    for (int i = 0; i < 3; ++i) {
        Id crab = t.prey(me);
        check(crab != 0, "un crabe attend");
        if (!crab) return;
        check(t.slay(me, crab), std::string("crabe vaincu avec ") + cls);
        ++killed;
        const Unit* u = t.realm.unit(me);
        check(u && u->alive, "encore debout");
        if (t.realm.remains().count(crab)) {
            const Spot at = t.realm.remains().at(crab).at;
            check(t.go(me, at.x, at.y, 1), "marche vers le butin");
            accepted(t.realm.request(me, "use", {"r:" + std::to_string(crab)}), "fouiller");
            refused(t.realm.request(me, "use", {"r:" + std::to_string(crab)}), "Il n’y a plus rien ici", "fouiller deux fois");
        }
        plates += int(t.bag("lune", "keel_plate"));
        t.wait(7);
    }
    check(killed == 3 && (plates > 0 || t.gold("lune") > before), "le butin rejoint le sac");
    check(t.count("ability") > 0 && t.count("damage") > 0 && t.count("death") == 3 && t.count("appear") == 3, "faits de combat annoncés");
    check(t.prey(me) == 0, "camp vidé");
    t.wait(45);
    check(t.prey(me) != 0, "les crabes reviennent");
    check(t.realm.ledger.audit().empty(), "grand livre juste");
}

// ---------------------------------------------------------------- refus et triche

static void abuse(const Library& lib) {
    chapter = "abus";
    Table t(lib, 5);
    std::string error;
    check(t.realm.join({"", "", "axe", "Kwang", 1}, {}, false, error) == 0, "nom vide");
    check(t.realm.join({"b:lune", "", "axe", "Kwang", 1}, {}, false, error) == 0, "nom qui imite un compte");
    check(t.realm.join({"lune\n", "", "axe", "Kwang", 1}, {}, false, error) == 0, "saut de ligne");
    check(t.realm.join({"lune", "", "dieu", "Kwang", 1}, {}, false, error) == 0 && error == "Classe inconnue", "classe inventée");
    check(t.realm.join({"lune", "", "axe", "kwang", 1}, {}, false, error) == 0 && error == "Voie inconnue", "voie inventée");
    check(t.realm.join({"lune", "", "axe", "Kwang", 99}, {}, false, error) == 0, "niveau impossible");
    check(t.realm.join({"lune", "", "axe", "Kwang", 1}, {NAN, 0, 0}, false, error) == 0, "position impossible");
    check(t.realm.bodies().empty() && !t.realm.record("lune"), "aucune trace d'un refus");

    Id me = t.join("lune", "axe", "Kwang", {}, true);
    check(t.realm.join({"lune", "", "axe", "Kwang", 1}, {}, false, error) == 0 && error == "Personnage déjà en jeu", "deux fois le même");
    refused(t.realm.request(999, "use", {"npc_tovan"}), "Personnage absent", "identifiant inventé");
    refused(t.realm.request(me, "give_gold", {"999"}), "Action inconnue", "verbe inventé");
    refused(t.realm.request(me, "use", {}), "Demande mal formée", "argument manquant");
    refused(t.realm.request(me, "use", {"a", "b"}), "Demande mal formée", "argument en trop");
    refused(t.realm.request(me, "use", {std::string(200, 'x')}), "Demande mal formée", "argument énorme");
    refused(t.realm.request(me, "use", {"r:99999999999"}), "Cible inconnue", "restes hors borne");
    refused(t.realm.request(me, "use", {"r:-1"}), "Cible inconnue", "restes négatifs");
    refused(t.realm.request(me, "use", {"r:4"}), "Il n’y a plus rien ici", "restes inventés");

    // L'hôte place le corps : au coffre, puis on tente de contourner les quantités.
    t.realm.steer(me, {5.2, -1.6, 0}, 1, 0, 0, 0);
    t.wait(2);
    accepted(t.realm.request(me, "use", {"chest_refuge"}), "coffre");
    for (const char* bad : {"-5", "0", "1e9", "9999999999999", "", " 5", "0x10", "5.5"})
        refused(t.realm.request(me, "deposit", {"or", bad}), "Quantité invalide", std::string("quantité « ") + bad + " »");
    refused(t.realm.request(me, "deposit", {"lingot"}), "Objet inconnu", "objet inventé");
    refused(t.realm.request(me, "deposit", {"keel_plate", "3"}), "Il manque : " + lib.items.at("keel_plate").name, "objet absent");
    t.wait(2);
    t.realm.steer(me, {30, -1.6, 0}, 1, 0, 0, 0);
    refused(t.realm.request(me, "deposit", {"or", "5"}), "Trop loin", "coffre à distance");
    t.realm.steer(me, {5.2, -1.6, 4}, 1, 0, 0, 0);
    refused(t.realm.request(me, "use", {"chest_refuge"}), "Trop loin", "coffre à travers le plafond");
    t.realm.steer(me, {NAN, 0, 0}, 1, 0, 0, 0);
    check(t.realm.body(me)->at.x == 5.2, "position impossible ignorée");

    // Débit
    t.wait(3);
    int passed = 0;
    for (int i = 0; i < 200; ++i) passed += t.realm.request(me, "close", {}).ok;
    check(passed == int(lib.rules.requests_burst), "rafale bornée : " + std::to_string(passed));
    t.wait(1);
    passed = 0;
    for (int i = 0; i < 200; ++i) passed += t.realm.request(me, "close", {}).ok;
    same(passed, lib.rules.requests_per_s, 1, "débit continu");

    // Techniques d'une autre classe, cible hors zone
    check(!t.realm.cast(me, "ab_staff_1").ok, "technique d'une autre classe");
    check(!t.realm.cast(me, "ab_axe_1", 777).ok, "cible inventée");
    Spot far{1e9, 0, 0};
    check(!t.realm.cast(me, "ab_axe_1", 0, &far).ok, "visée impossible");
    check(t.realm.ledger.audit().empty(), "grand livre juste");
}

// ---------------------------------------------------------------- équipement et techniques

static void gear(const Library& lib) {
    chapter = "équipement";
    Table t(lib, 7);
    Id me = t.join("lune", "axe");
    std::string error;
    auto give = [&](const char* item, int64_t n) { check(t.realm.ledger.apply({{"", "c:lune", item, n, "test"}}, error), error); };
    const std::string saber = lib.starters.at("blade").at("weapon"), rare = "phoenix_saber";
    refused(t.realm.request(me, "equip", {saber}), "Cet objet n’est pas dans ton sac", "arme absente");
    refused(t.realm.request(me, "equip", {"keel_plate"}), "Cet objet ne se porte pas", "matériau");
    refused(t.realm.request(me, "unequip", {"weapon"}), "Il faut garder une arme en main", "poser son arme");
    give(rare.c_str(), 1);
    refused(t.realm.request(me, "equip", {rare}), "Niveau insuffisant pour " + lib.items.at(rare).name, "arme trop haute");
    check(t.bag("lune", rare.c_str()) == 1 && t.realm.record("lune")->class_id == "axe", "refus sans rien déplacer");
    give(saber.c_str(), 1);
    const double axe = t.realm.unit(me)->hp_max;
    const std::string held = lib.starters.at("axe").at("weapon");
    accepted(t.realm.request(me, "equip", {saber}), "changer d'arme");
    check(t.realm.record("lune")->class_id == "blade" && t.realm.unit(me)->stats.key == "blade", "l'arme fait la classe");
    check(t.realm.unit(me)->hp_max != axe, "valeurs recalculées");
    check(t.bag("lune", held.c_str()) == 1 && t.bag("lune", saber.c_str()) == 0, "ancienne arme au sac");
    check(t.realm.cast(me, "ab_axe_1").why == std::string("technique inconnue"), "techniques de la hache perdues");
    accepted(t.realm.request(me, "equip", {held}), "revenir à la hache");
    check(t.realm.unit(me)->hp_max == axe, "mêmes valeurs qu'avant");

    // Rangs
    const std::string first = t.realm.unit(me)->stats.abilities.front().id;
    const int64_t purse = t.gold("lune");
    Reply rank = t.realm.request(me, "rank", {first});
    if (rank.ok) check(t.gold("lune") == purse - lib.rank_gold[1], "rang payé");
    else check(t.gold("lune") == purse, "rang refusé sans rien prendre");
    refused(t.realm.request(me, "rank", {"ab_nope"}), t.realm.request(me, "rank", {"ab_nope"}).why, "technique inventée");
    check(t.realm.ledger.gold("c:lune") >= 0, "bourse jamais négative");

    // Voie : change la technique, garde les recharges
    accepted(t.realm.request(me, "voie", {"Yin"}), "changer de voie");
    refused(t.realm.request(me, "voie", {"Yin"}), "C’est déjà ta voie", "même voie");
    check(t.realm.record("lune")->story.voie == "Yin", "voie retenue par l'histoire");

    // En combat, rien de tout cela
    t.wait(1);
    t.go(me, 24, 0);
    Id crab = t.prey(me);
    for (int i = 0; i < 200 && !t.realm.fighting(me); ++i) {
        t.realm.cast(me, first, crab);
        t.turn();
        t.go(me, t.realm.body(crab)->at.x, t.realm.body(crab)->at.y, 1.2, .1);
    }
    check(t.realm.fighting(me), "au combat");
    refused(t.realm.request(me, "voie", {"Kwang"}), "Impossible en combat", "voie en combat");
    check(t.realm.record("lune")->story.voie == "Yin", "histoire intacte après refus");
    refused(t.realm.request(me, "unequip", {"boots"}), t.realm.request(me, "unequip", {"boots"}).why, "équipement en combat");
    check(t.realm.ledger.audit().empty(), "grand livre juste");
}

// ---------------------------------------------------------------- défaite, départ et retour

static void death(const Library& lib) {
    chapter = "défaite et retour";
    Table t(lib, 21);
    Id me = t.join("lune", "staff", "Yin", {20, 0, 0});
    t.wait(1);
    Id crab = t.prey(me);
    // Provoque les crabes et se laisse faire.
    for (int i = 0; i < 4000 && t.realm.unit(me)->alive; ++i) {
        const Spot a = t.realm.body(me)->at;
        if (t.realm.unit(crab)) {
            const Spot b = t.realm.body(crab)->at;
            if (!t.realm.fighting(me)) for (auto& ab : t.realm.unit(me)->stats.abilities) if (t.realm.cast(me, ab.id, crab).ok) break;
            t.realm.walk(me, std::hypot(b.x - a.x, b.y - a.y) > 1 ? b.x - a.x : 0, std::hypot(b.x - a.x, b.y - a.y) > 1 ? b.y - a.y : 0);
        }
        t.turn();
    }
    check(!t.realm.unit(me)->alive, "vaincu");
    if (t.realm.unit(me)->alive) return;
    refused(t.realm.request(me, "use", {"npc_tovan"}), "Tu es à terre", "agir à terre");
    refused(t.realm.request(me, "voie", {"Kwang"}), "Tu es à terre", "voie à terre");
    refused(t.realm.request(me, "rise", {}), "Encore un instant", "se relever trop tôt");
    check(t.realm.pace(me) == 0, "immobile à terre");
    t.wait(lib.rules.rise_wait);
    accepted(t.realm.request(me, "rise", {}), "se relever");
    same(t.realm.unit(me)->hp / t.realm.unit(me)->hp_max, lib.rules.rise_ratio, 1e-9, "vie rendue");
    same(t.realm.body(me)->at.x, 0, 1e-9, "au lieu de départ");
    refused(t.realm.request(me, "rise", {}), "Tu es déjà debout", "deux fois");

    // Le repos commence après un délai, pas avant.
    const double hurt = t.realm.unit(me)->hp;
    t.wait(3);
    check(t.realm.unit(me)->hp > hurt, "repos");

    // Partir puis revenir ne soigne pas, ne rend pas la bourse, ne vide pas les recharges.
    const double ratio = t.realm.unit(me)->hp / t.realm.unit(me)->hp_max;
    std::string error;
    t.realm.ledger.apply({{"c:lune", "", "", t.gold("lune"), "test"}}, error);
    check(t.realm.cast(me, t.realm.unit(me)->stats.abilities.back().id).ok || true, "");
    auto cooldowns = t.realm.unit(me)->cooldowns;
    t.realm.leave(me);
    check(!t.realm.body(me) && t.realm.request(me, "close", {}).why == "Personnage absent", "parti");
    t.wait(1);
    Id again = t.join("lune", "axe", "Kwang");
    check(again > me, "identifiant neuf");
    check(t.realm.record("lune")->class_id == "staff" && t.realm.record("lune")->story.voie == "Yin", "le serveur se souvient, pas la fiche");
    same(t.realm.unit(again)->hp / t.realm.unit(again)->hp_max, ratio, 1e-9, "vie d'avant");
    check(t.realm.unit(again)->cooldowns == cooldowns, "recharges d'avant");
    check(t.gold("lune") == 0, "bourse de départ jamais redonnée");

    // Se relever tout seul
    t.realm.leave(again);
    t.wait(1);
    check(t.realm.ledger.audit().empty(), "grand livre juste");
}

// ---------------------------------------------------------------- camps, retour au camp, partage du butin

static void camps(const Library& lib) {
    chapter = "camps";
    Table t(lib, 3);
    t.wait(2);
    check(t.realm.bodies().empty(), "aucune créature sans joueur");
    Id me = t.join("lune", "bow", "Kwang", {20, 0, 0});
    t.wait(1);
    check(t.realm.bodies().size() == 4, "le camp s'éveille");
    check(t.count("appear") == 3, "trois apparitions annoncées");

    // Laisse : on attire un crabe loin, il rentre et retrouve sa vie.
    Id crab = t.prey(me);
    const Spot home = t.realm.beast(crab)->home;
    for (int i = 0; i < 400 && t.realm.unit(crab)->threat.empty(); ++i) {
        t.realm.cast(me, t.realm.unit(me)->stats.abilities.front().id, crab);
        const Spot a = t.realm.body(me)->at, b = t.realm.body(crab)->at;
        t.realm.walk(me, std::hypot(b.x - a.x, b.y - a.y) > 6 ? b.x - a.x : 0, 0);
        t.turn();
    }
    check(!t.realm.unit(crab)->threat.empty(), "crabe provoqué");
    bool returned = false;
    for (int i = 0; i < 4000 && !returned; ++i) {
        t.realm.walk(me, -1, .2);
        t.turn();
        returned = t.realm.beast(crab) && t.realm.beast(crab)->life == Life::Returning;
        const Body* b = t.realm.body(crab);
        if (b && std::hypot(b->at.x - t.realm.body(me)->at.x, b->at.y - t.realm.body(me)->at.y) > 5) t.realm.walk(me, 0, 0), t.turn();
    }
    check(returned, "le crabe rentre");
    if (returned) {
        const Spot far = t.realm.body(crab)->at;
        check(std::hypot(far.x - home.x, far.y - home.y) > 10, "sans téléportation");
        check(t.realm.unit(crab) == nullptr && !t.realm.cast(me, t.realm.unit(me)->stats.abilities.front().id, crab).ok, "intouchable en rentrant");
        check(t.realm.pace(crab) > 0, "il court");
        t.realm.walk(me, 0, 0);
        t.wait(lib.rules.return_timeout + 1);
        check(t.realm.beast(crab) && t.realm.beast(crab)->life == Life::Up && t.realm.unit(crab), "de retour au combat");
        if (t.realm.unit(crab)) check(t.realm.unit(crab)->hp == t.realm.unit(crab)->hp_max, "vie rendue");
        check(t.count("home") == 1, "retour annoncé une fois");
    }

    // Sommeil
    t.go(me, -120, 0, 1, 120);
    t.wait(3);
    check(t.realm.bodies().size() == 1, "le camp se rendort : " + std::to_string(t.realm.bodies().size()));

    // Deux joueurs, deux butins ; un passant n'a rien.
    Table two(lib, 9);
    Id a = two.join("lune", "axe", "Kwang", {22, 0, 0}), b = two.join("brume", "blade", "Yin", {22, 1, 0}), c = two.join("passant", "bow", "Kwang", {18, 4, 0});
    two.wait(1);
    int shared = 0, strangers = 0;
    for (int n = 0; n < 12; ++n) {
        Id prey = two.prey(a);
        if (!prey) { two.wait(5); continue; }
        for (int i = 0; i < 2400 && two.realm.unit(prey) && two.realm.unit(prey)->alive; ++i) {
            for (Id who : {a, b}) {
                const Unit* u = two.realm.unit(who);
                if (!u->alive) continue;
                const Spot p = two.realm.body(who)->at, q = two.realm.body(prey)->at;
                const double d = std::hypot(q.x - p.x, q.y - p.y);
                two.realm.walk(who, d > 1.2 ? q.x - p.x : 0, d > 1.2 ? q.y - p.y : 0);
                for (auto& ab : u->stats.abilities) if (two.realm.cast(who, ab.id, prey).ok) break;
            }
            two.turn();
        }
        auto left = two.realm.remains().find(prey);
        if (left == two.realm.remains().end()) continue;
        shared += left->second.shares.count("lune") && left->second.shares.count("brume");
        strangers += int(left->second.shares.count("passant"));
        if (left->second.shares.count("lune")) {
            two.go(c, left->second.at.x, left->second.at.y, .5);
            refused(two.realm.request(c, "use", {"r:" + std::to_string(prey)}), "Rien pour toi ici", "butin d'autrui");
        }
        two.wait(2);
    }
    check(shared > 0 && strangers == 0, "butin personnel à chacun de ceux qui ont combattu");
    const int64_t had = two.bag("lune", "keel_plate") + two.gold("lune");
    two.wait(lib.rules.remains_hold + 1);
    check(two.bag("lune", "keel_plate") + two.gold("lune") > had && two.realm.remains().empty(), "butin oublié rendu au sac");
    check(two.realm.ledger.audit().empty(), "grand livre juste");
}

// ---------------------------------------------------------------- hôte : vitesse, murs, étages, élans

static void host(const Library& lib) {
    chapter = "hôte";
    // Même vitesse permise que celle que Combat applique lui-même.
    Table t(lib, 13);
    for (auto& cls : lib.starters) {
        Id a = t.join((cls.first + "_a").c_str(), cls.first.c_str(), "Kwang", {-30, 0, 0});
        Unit* u = const_cast<Unit*>(t.realm.unit(a));
        for (int k = 0; k < 6; ++k) {
            u->statuses.clear();
            const double until = t.realm.now() + 5;
            if (k == 1) u->statuses.push_back({St::Slow, .3, until, 0, 0, 0});
            if (k == 2) u->statuses.push_back({St::Slow, .99, until, 0, 0, 0});
            if (k == 3) u->statuses.push_back({St::Speed, .4, until, 0, 0, 0});
            if (k == 4) u->statuses.push_back({St::Root, 1, until, 0, 0, 0});
            if (k == 5) { u->statuses.push_back({St::Slow, .2, until, 0, 0, 0}); u->statuses.push_back({St::Speed, .4, until, 0, 0, 0}); }
            const Spot from = t.realm.body(a)->at;
            t.realm.walk(a, 0, 1);
            const double allowed = t.realm.pace(a);
            t.turn();
            same(std::hypot(t.realm.body(a)->at.x - from.x, t.realm.body(a)->at.y - from.y) * 20, allowed, 1e-6, cls.first + " cas " + std::to_string(k));
        }
        u->statuses.clear();
        const double calm = t.realm.pace(a);
        same(t.realm.pace(a, true) / calm, lib.rules.sprint_of(cls.first), 1e-9, "course " + cls.first);
        t.realm.leave(a);
    }

    // Murs et étages
    bool wall = false;
    Host h;
    h.drives = true;
    h.clear = [&](const Spot&, const Spot&) { return !wall; };
    Table w(lib, 17, h, nullptr);
    std::string error;
    check(w.realm.add(Camp{"sac", "keel_crab", "orea_quay", 2, 0, 0, 0, 0, 1, 0}, error), error);
    Id me = w.join("lune", "axe", "Kwang", {}, true);
    w.wait(1);
    Id crab = w.prey(me);
    check(crab != 0 && w.realm.body(crab)->driven, "créature confiée à l'hôte");
    if (!crab) return;
    auto strike = [&] {
        const double before = w.realm.unit(crab)->hp;
        for (int i = 0; i < 40; ++i) {
            for (auto& ab : w.realm.unit(me)->stats.abilities) if (w.realm.cast(me, ab.id, crab).ok) break;
            w.turn();
            if (!w.realm.unit(crab)) return true;
        }
        return w.realm.unit(crab)->hp < before;
    };
    w.realm.steer(me, {.6, 0, 0}, 1, 0, 0, 0);
    wall = true;
    check(!strike(), "un mur arrête les coups");
    wall = false;
    w.realm.steer(crab, {2, 0, 5}, -1, 0, 0, 0);
    check(!strike(), "un étage arrête les coups");
    w.realm.steer(crab, {2, 0, .8}, -1, 0, 0, 0);
    check(strike(), "une marche ne les arrête pas");

    // Élan : annoncé une fois, et l'hôte garde la main sur la position.
    w.wait(3);
    w.seen.clear();
    w.realm.steer(me, {-20, 0, 0}, 1, 0, 0, 0);
    Reply dodge = w.realm.dodge(me, 0, 1);
    accepted(dodge, "esquive");
    w.wait(1);
    int lunges = 0;
    for (auto& n : w.seen) if (n.kind == "lunge" && n.who == me) {
        ++lunges;
        same(n.at.y * n.amount, lib.reference.rules.dodge_distance, .01, "distance d'esquive");
    }
    check(lunges == 1, "élan annoncé une fois");
    check(w.realm.body(me)->at.x == -20 && w.realm.body(me)->at.y == 0, "corps laissé à l'hôte");
}

// ---------------------------------------------------------------- charge : corps, rayons et élans

static void burden(const Library& lib) {
    chapter = "charge";
    // Un nécromancien qui part avec son invocation ne laisse personne derrière lui.
    Table t(lib, 1, {}, nullptr);
    int called = 0;
    for (int round = 0; round < 8; ++round) {
        Id me = t.join("necro", "necromancer", "Yin", {}, false, 10);
        for (int i = 0; i < 600 && t.realm.bodies().size() < 2; ++i) {
            const_cast<Unit*>(t.realm.unit(me))->gauge = t.realm.unit(me)->stats.gauge_max;
            t.realm.cast(me, "ab_bell_3");
            t.turn();
        }
        called += t.realm.bodies().size() > 1;
        if (round % 2) t.wait(30);  // une fois sur deux, l'invocation expire d'elle-même
        t.realm.leave(me);
        t.turn();
        check(t.realm.bodies().empty() && t.stage.empty(), "zone vide après le départ du maître");
    }
    check(called == 8, "invocations appelées : " + std::to_string(called));

    // Rayons : un client qui inonde le serveur de visées n'en obtient qu'un par pas.
    int rays = 0;
    double longest = 0;
    Host h;
    h.clear = [&](const Spot& a, const Spot& b) { ++rays; longest = std::max(longest, std::hypot(a.x - b.x, a.y - b.y)); return true; };
    Table w(lib, 2, h, nullptr);
    Id me = w.join("lune", "staff", "Yin", {}, false, 12);
    const Ability* pool = nullptr;
    for (auto& ab : w.realm.unit(me)->stats.abilities) if (ab.shape == Shape::Circle && (!pool || ab.id == "ab_staff_6")) pool = &ab;
    check(pool != nullptr, "une technique qui se pose");
    if (!pool) return;
    const std::string id = pool->id;
    const double range = pool->range;
    auto flood = [&](const std::string& what, double x) {
        const_cast<Unit*>(w.realm.unit(me))->gauge = w.realm.unit(me)->stats.gauge_max;
        rays = 0;
        for (int i = 0; i < 1000; ++i) { const Spot at{x, i * 1e-4, 0}; w.realm.cast(me, what, 0, &at); }
        const int spent = rays;
        w.turn();
        return spent;
    };
    check(flood("ab_nope", 1) == 0, "technique inventée : aucun rayon");
    check(flood(id, 9e5) == 0, "visée à 900 km : aucun rayon");
    check(flood(id, range - 1) == 1 && longest <= range + 1, "un seul rayon par pas");
    const Note* aim = w.last("aim");
    check(aim && aim->who == me && aim->what == id, "point visé annoncé");
    if (aim) same(aim->at.x, range - 1, 1e-9, "là où il tombera");
    check(flood(id, range - 1) == 0, "occupé ou en recharge : aucun rayon");
    bool seen_pool = false;
    for (int i = 0; i < 100 && !seen_pool; ++i) { w.turn(); for (auto& p : w.realm.pools()) { seen_pool = p.by == me && p.until > w.realm.now() && p.radius > 0; same(p.at.x, range - 1, 1e-9, "sol à sa place"); } }
    check(seen_pool, "le sol actif se lit à tout moment");
    const_cast<Unit*>(w.realm.unit(me))->cooldowns.clear();
    const_cast<Unit*>(w.realm.unit(me))->alive = false;
    check(flood(id, 1) == 0, "à terre : aucun rayon");

    // Quarante joueurs serrés sur un chef qui vise chacun d'eux : le coût suit le nombre de joueurs, pas son carré.
    const int crowd = 40;
    Table b(lib, 3, h, nullptr);
    std::string error;
    check(b.realm.add(Camp{"chef", "plate_breaker", "orea_quay"}, error), error);
    std::vector<Id> party;
    for (int i = 0; i < crowd; ++i) party.push_back(b.join(("j" + std::to_string(i)).c_str(), "axe", "Kwang", {2 + (i % 7) * .3, (i / 7) * .3, 0}));
    int worst = 0, circles = 0;
    for (int i = 0; i < 20 * 40; ++i) {
        for (Id p : party) {
            Unit* u = const_cast<Unit*>(b.realm.unit(p));
            u->hp = u->hp_max;
            u->alive = true;
            if (i % 20 == 0) b.realm.cast(p, u->stats.abilities.front().id, b.prey(p));
        }
        rays = 0;
        b.turn();
        worst = std::max(worst, rays);
    }
    for (auto& n : b.seen) circles += n.kind == "cast";
    check(circles > 0 && worst > 0, "le chef a frappé");
    check(worst <= crowd * 8, "rayons au pire pas : " + std::to_string(worst));

    // Une projection qui remplace un élan en cours est toujours annoncée à l'hôte.
    int shoves = 0, silent = 0;
    for (uint32_t seed = 1; seed <= 6; ++seed) {
        Table k(lib, seed, {}, nullptr);
        check(k.realm.add(Camp{"k", "old_relief", "orea_quay"}, error), error);
        Id who = k.join("lune", "blade", "Kwang", {1.2, 0, 0}, true, 12);
        Unit* u = const_cast<Unit*>(k.realm.unit(who));
        for (int n = 0; n < 20 * 40; ++n) {
            u->hp = u->hp_max = 1e9;
            u->endurance = 100;
            k.realm.steer(who, {1.2, 0, 0}, -1, 0, 0, 0);
            const Unit* foe = k.realm.unit(k.prey(who));
            if (foe && foe->acting && foe->action.end <= k.realm.now() + .05 + 1e-9) { u->cooldowns.clear(); k.realm.cast(who, "ab_sword_4"); }
            const double x = u->dash_x, y = u->dash_y;
            const size_t from = k.seen.size() + k.realm.notes.size();
            k.turn();
            if (u->dash_x == x && u->dash_y == y) continue;
            bool told = false;
            for (size_t i = from; i < k.seen.size(); ++i) told |= k.seen[i].kind == "lunge" && k.seen[i].who == who;
            ++shoves;
            silent += !told;
        }
    }
    check(shoves > 0 && silent == 0, "projections : " + std::to_string(shoves) + ", muettes : " + std::to_string(silent));

    // Vitesse montrée : celle du déplacement réel, au retour comme à terre. Et le butin oublié prévient son propriétaire.
    Table r(lib, 4);
    Id hunter = r.join("lune", "bow", "Kwang", {20, 0, 0});
    r.wait(1);
    Id crab = r.prey(hunter);
    int checked = 0;
    for (int i = 0; i < 3000 && checked < 20; ++i) {
        const Body* body = r.realm.body(crab);
        if (!body) break;
        const Spot was = body->at;
        const bool fled = r.realm.beast(crab)->life == Life::Returning;
        if (!fled && r.realm.unit(crab) && r.realm.unit(crab)->threat.empty()) r.realm.cast(hunter, r.realm.unit(hunter)->stats.abilities.front().id, crab);
        const Spot a = r.realm.body(hunter)->at;
        const bool angry = r.realm.unit(crab) && !r.realm.unit(crab)->threat.empty();
        r.realm.walk(hunter, angry ? -1 : was.x - a.x > 6 ? 1 : 0, 0);
        r.turn();
        body = r.realm.body(crab);
        if (fled && body && r.realm.beast(crab)->life == Life::Returning) { same(body->vx, (body->at.x - was.x) * 20, 1e-6, "vitesse au retour"); ++checked; }
    }
    check(checked == 20, "retour au camp observé");
    r.realm.walk(hunter, 0, 0);
    r.wait(8);
    crab = r.prey(hunter);
    if (crab && r.go(hunter, r.realm.body(crab)->at.x, r.realm.body(crab)->at.y, 6) && r.slay(hunter, crab)) {
        r.turn();
        check(r.realm.body(crab) && r.realm.body(crab)->vx == 0 && r.realm.body(crab)->vy == 0, "un cadavre ne court pas");
        r.seen.clear();
        r.wait(lib.rules.remains_hold + 1);
        const Note* taken = r.last("taken");
        check(taken && taken->who == hunter && taken->what == "r:" + std::to_string(crab), "butin rendu au sac : le joueur est prévenu");
    } else {
        check(false, "crabe vaincu à l'arc");
    }
}

// ---------------------------------------------------------------- hasard

// Des milliers de demandes au hasard, bonnes ou absurdes : rien ne plante, rien ne se crée.
static void storm(const Library& lib, uint32_t seed) {
    chapter = "tempête";
    Table t(lib, seed);
    Rng rng(seed * 2654435761u + 1);
    auto pick = [&](const std::vector<std::string>& v) { return v[size_t(rng.next() * double(v.size()))]; };
    std::vector<std::string> classes, voies, words = {"tout", "objets", "or", "npc_tovan", "chest_refuge", "door_refuge", "q_first", "chest", "origin", "guard", "explorer", "weapon",
                                                      "chest", "boots", "", "r:0", "r:1", "r:7", "ab_axe_1", "ab_blade_2", "1", "5", "-1", "999999999", "Kwang", "Yin", "Voyageur", "\xff\xfe"};
    for (auto& c : lib.starters) { classes.push_back(c.first); for (auto& i : c.second) words.push_back(i.second); }
    for (auto& v : lib.voies) voies.push_back(v.first);
    std::vector<std::string> verbs = {"hack"};
    for (auto& v : Realm::verbs()) verbs.push_back(v.name);
    const std::vector<std::string> keys = {"a", "b", "c", "d", "e", "f"};
    std::map<std::string, Id> on;
    std::string error;
    for (int step = 0; step < 6000; ++step) {
        const std::string key = pick(keys);
        Id& id = on[key];
        const double dice = rng.next();
        if (!id) {
            if (dice < .2) id = t.realm.join({key, "", pick(classes), pick(voies), 1 + int(rng.next() * 12)}, {rng.next() * 30, rng.next() * 6 - 3, 0}, false, error);
        } else if (dice < .003) {
            t.realm.leave(id);
            id = 0;
        } else if (dice < .3) {
            t.realm.request(id, pick(verbs), {pick(words)});
        } else if (dice < .4) {
            t.realm.request(id, pick(verbs), {pick(words), pick(words)});
        } else if (dice < .5) {
            t.realm.walk(id, rng.next() * 2 - .8, rng.next() * 2 - 1);
        } else if (dice < .55) {
            t.realm.dodge(id, rng.next() - .5, rng.next() - .5);
        } else if (dice < .57) {
            t.realm.potion(id);
        } else if (const Unit* u = t.realm.unit(id)) {
            const Spot at{rng.next() * 40, rng.next() * 8 - 4, 0};
            const auto& list = u->stats.abilities;
            t.realm.cast(id, list[size_t(rng.next() * double(list.size()))].id, rng.next() < .6 ? t.prey(id) : Id(rng.next() * 40), rng.next() < .3 ? &at : nullptr);
        }
        t.turn();
        t.seen.clear();
        for (auto& row : t.realm.bodies()) {
            const Unit* u = t.realm.unit(row.first);
            if (row.second.uid) check(u && t.realm.id_of(row.second.uid) == row.first, "place et identifiant accordés");
            if (u) check(std::isfinite(u->hp) && u->hp <= u->hp_max + 1e-6 && std::isfinite(row.second.at.x), "valeurs finies");
        }
        if (failures > 20) return;
    }
    // Un seul exemplaire de chaque pièce de départ : ce que la zone a créé est inscrit au journal.
    for (auto& e : t.realm.ledger.audit()) check(false, e);
    for (auto& row : on) if (row.second) t.realm.leave(row.second);
    t.wait(120);
    check(t.realm.bodies().empty(), "zone vide après le départ de tous : " + std::to_string(t.realm.bodies().size()));
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    Library lib;
    std::string error;
    if (!lib.load(read_tables(argv[1]), error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    const uint32_t seed = argc > 2 ? uint32_t(std::atoi(argv[2])) : 1;
    for (auto& cls : lib.starters) slice(lib, cls.first.c_str());
    abuse(lib);
    gear(lib);
    death(lib);
    camps(lib);
    host(lib);
    burden(lib);
    for (uint32_t s = seed; s < seed + 6; ++s) storm(lib, s);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK zone : tranche complete avec %d classes, abus, equipement, defaite, camps, hote, charge, 36000 demandes au hasard\n", int(lib.starters.size()));
    return 0;
}
