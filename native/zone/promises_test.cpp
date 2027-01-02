// Ce que la zone promet : au joueur (payé une fois, fiche à jour), à l'hôte (corps, sols, annonces) et aux données (refus clairs).
// Chaque vérification vient d'une faute glissée exprès que les autres essais laissaient passer.
//   promises_test <design/data>
#include "zone/table_test.h"

static const Camp kGuard{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 0};

static std::string num(double v) { return std::to_string(v); }
static bool knows(const Unit& u, const char* id) { return u.stats.ability(id) != nullptr; }
static StoryProgress step(const char* id) { return {id, 0}; }
// Un combattant adroit au contact d'un garde.
static Id hunter(Table& t) {
    put(t, kGuard);
    const Id me = t.join("lune", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
    t.turn();
    return me;
}
// Le garde vaincu d'un seul coup. La graine 1 laisse un butin.
static Id beaten(Table& t, Id me, double mult = 0) {
    const Id beast = only(t);
    if (mult) RealmProbe::beast(t.realm, beast).loot_mult = mult;
    finish(raw(t, beast));
    fresh(t, me);
    accepted(t.realm.cast(me, "ab_sword_1", beast), "un coup");
    t.turn();
    return beast;
}

// ---------------------------------------------------------------- expérience

// Le livre des gains, lu seul : ce qu'il refuse, où finit une semaine, où commence un niveau.
static void lessons(const std::map<std::string, std::string>& texts) {
    chapter = "le livre des gains";
    Json good;
    check(JsonReader::parse(texts.at("experience"), good), "experience.json se lit");
    GrowthBook book;
    std::string error;
    constexpr int kMost = 60;
    const auto row = [](Json& data, const char* id) -> Json& {
        for (auto& r : data.find("gains")->items) if (r["id"].str() == id) return r;
        std::abort();
    };
    const auto set = [](Json& where, const char* key, double value) { Json* v = where.find(key); check(v != nullptr, key); if (v) { v->kind = Json::Number; v->number = value; } };
    const auto reads = [&](const Json& data) { return book.load(data, kMost, error); };
    check(reads(good) && reads(good), "le même livre, lu deux fois : " + error);
    for (int level = 2; level <= book.cap(); ++level)
        check(book.level_of(book.needed(level)) == level && book.level_of(book.needed(level) - 1) == level - 1, "le niveau " + num(level) + " commence au point près");
    check(book.level_of(book.needed(book.cap()) * 50) == book.cap() && book.level_of(0) == 1, "ni sous le premier niveau, ni au-delà du dernier");

    const auto broken = [&](const char* says, const char* what, const std::function<void(Json&)>& spoil) {
        Json data = good;
        spoil(data);
        error.clear();
        check(!reads(data) && error.find(says) != std::string::npos, std::string(what) + " : « " + error + " »");
    };
    const auto rule = [&](const char* key, double value) { return [&set, key, value](Json& d) { set(*d.find("rules"), key, value); }; };
    for (const char* key : {"square", "cap_level"}) for (double v : {0., -4.}) broken("réglage", key, rule(key, v));
    broken("réglage", "plafond au-dessus des règles", rule("cap_level", kMost + 1));
    broken("réglage", "écart négatif", rule("gap_levels", -1));
    for (const char* key : {"points", "again", "per_day"}) broken("gain invalide, dungeon", key, [&, key](Json& d) { set(row(d, "dungeon"), key, -1); });
    broken("gain invalide, side", "gain répété", [&](Json& d) { d.find("gains")->items.push_back(row(d, "side")); });
    for (const char* id : {"main", "side", "creature", "recipe"}) broken((std::string("gain absent, ") + id).c_str(), "gain retiré", [&, id](Json& d) { row(d, id).find("id")->text = "autre"; });
    for (double v : {1., double(kMost)}) { Json data = good; set(*data.find("rules"), "cap_level", v); check(reads(data), "plafond permis : " + num(v)); }
    { Json data = good; set(*data.find("rules"), "gap_levels", 0); set(*data.find("rules"), "square", 1); set(row(data, "side"), "points", 0); check(reads(data), "réglages à leur borne : " + error); }

    // Trois services par semaine, tous différents. Le jour zéro d'Unix est un jeudi : la semaine tourne le lundi à minuit, au quatrième jour.
    check(reads(good), error);
    constexpr double kDay = 86400;
    Growth g;
    int level = 1;
    const auto serve = [&](const char* what, double clock) { const int64_t had = g.points; level = book.earn(g, level, "mission", what, 0, clock); return g.points - had; };
    const int64_t pay = serve("m_1", 4 * kDay - 3);
    check(pay > 0 && serve("m_1", 4 * kDay - 2) == 0, "le même service, deux fois dans la semaine");
    check(serve("m_2", 4 * kDay - 2) == pay && serve("m_3", 4 * kDay - 1) == pay && serve("m_4", 4 * kDay - 1) == 0, "trois par semaine");
    check(serve("m_1", 4 * kDay) == pay, "lundi à minuit, une nouvelle semaine");
    check(serve("m_2", 11 * kDay - 1) == pay && serve("m_1", 11 * kDay - 1) == 0, "et elle dure jusqu'au dimanche soir");
    check(serve("m_1", 11 * kDay) == pay, "puis recommence");
    const int64_t had = g.points;
    check(book.earn(g, level, "danse", "m_9", 0, 0) == level && g.points == had, "un fait que le livre ne connaît pas ne rapporte rien");
}

static void growth(const Library& lib) {
    chapter = "expérience";
    const int64_t side = lib.growth.needed(2) * 3 / 4;
    {   // Une bête vaincue rapporte à qui l'a combattue, et le premier niveau change le corps.
        Table t(lib, 1, {}, nullptr);
        put(t, {"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 0});
        const Id me = t.join("lune", "blade", "Kwang", {-1.5, 0, 0}), far = t.join("loin", "blade", "Kwang", {400, 0, 0});
        t.turn();
        RealmProbe::record(t.realm, "lune").growth.points = lib.growth.needed(2) - 1;
        const double hp = raw(t, me).hp_max;
        const uint32_t before = t.realm.record("lune")->revision;
        beaten(t, me);
        check(t.realm.record("lune")->level == 2 && story(t, "lune").level == 2 && t.realm.record("lune")->growth.points == lib.growth.needed(2), "niveau 2 au dernier point");
        check(t.realm.record("lune")->revision != before, "la fiche repart vers son joueur");
        check(t.realm.record("loin")->growth.points == 0 && raw(t, far).stats.level == 1, "rien pour qui n'a pas combattu");
        size_t told = 0;
        for (auto& n : t.seen) if (n.kind == "level") { ++told; check(n.who == me && n.amount == 2 && n.what == "blade", "annonce du niveau"); }
        check(told == 1, "annoncé une fois");
        t.wait(3);
        check(raw(t, me).stats.level == 2 && raw(t, me).hp_max > hp, "forces du niveau 2");
    }
    {   // Trop facile : plus rien au-delà de l'écart permis. Le niveau de la bête est celui de son camp.
        for (const int level : {0, 12}) {
            Table t(lib, 1, {}, nullptr);
            put(t, {"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, level});
            const Id me = t.join("lune", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
            t.turn();
            beaten(t, me);
            check((t.realm.record("lune")->growth.points > lib.growth.needed(12)) == (level == 12), "écart de niveau, camp " + num(level));
        }
    }
    {   // Une quête ne se paie qu'une fois, et l'histoire porte au niveau de la suite.
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune");
        for (int again = 0; again < 2; ++again) {
            story(t, "lune").active["q_late_caravan"] = step("escort");
            t.realm.witness(me, "q_late_caravan", "escort");
            check(t.realm.record("lune")->growth.points == side, "quête annexe : " + num(double(t.realm.record("lune")->growth.points)));
        }
    }
    {   // L'annonce dit si l'étape est finie, ou si l'on en a fait une part.
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune");
        story(t, "lune").active["q_bell"] = step("witnesses");
        for (const bool over : {false, true}) {
            check(t.realm.witness(me, "q_bell", "witnesses").ok, "témoin");
            t.turn();
            const Note* n = t.last("quest_step");
            check(n && n->what == "q_bell" && n->flag == over, over ? "étape finie" : "une part de l'étape");
        }
        check(story(t, "lune").active["q_bell"].step == "bell", "étape suivante");
    }
    {   // Un fait appris après le départ monte la fiche, sans corps à qui l'annoncer.
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune");
        std::string error;
        RealmProbe::record(t.realm, "lune").growth.points = lib.growth.needed(2) - 1;
        t.realm.leave(me);
        t.wait(20);
        check(t.realm.record("lune")->online == 0 && t.realm.learn("lune", "ruin", "r_1", 0, error) && t.realm.record("lune")->level == 2, "monté d'un niveau, loin de tout");
        t.turn();
        check(t.count("level") == 0, "personne à qui l'annoncer");
    }
    {   // Ce que l'hôte constate : seulement des faits connus, pour quelqu'un de connu, et une première fois ne se rejoue pas.
        Table t(lib, 1, {}, nullptr);
        t.join("lune");
        std::string error;
        check(!t.realm.learn("personne", "ruin", "r_1", 0, error) && error == "Personnage inconnu", "personne");
        check(!t.realm.learn("lune", "or", "r_1", 0, error) && !t.realm.learn("lune", "ruin", "", 0, error) && error == "Fait inconnu", "fait inventé");
        check(t.realm.learn("lune", "ruin", "r_1", 0, error) && t.realm.learn("lune", "ruin", "r_1", 0, error), error);
        const int64_t one = t.realm.record("lune")->growth.points;
        // La fiche ne repart vers son joueur que si elle a changé, et un niveau ne s'annonce que s'il est nouveau.
        const uint32_t sheet = t.realm.record("lune")->revision;
        check(t.realm.learn("lune", "ruin", "r_1", 0, error) && t.realm.record("lune")->revision == sheet, "rien d'appris, fiche inchangée");
        check(one > 0 && t.realm.learn("lune", "ruin", "r_2", 0, error) && t.realm.record("lune")->growth.points == 2 * one, "une stèle se lit une fois");
        check(t.realm.record("lune")->revision != sheet, "des points de plus, fiche renvoyée");
        t.turn();
        check(t.count("level") == 0, "pas de niveau, pas d'annonce");
        // Le dernier niveau ne déborde pas, et un niveau donné par le serveur ne se perd pas.
        check(t.realm.raise("lune", lib.growth.cap(), error), error);
        check(t.realm.learn("lune", "ruin", "r_3", 0, error) && t.realm.record("lune")->growth.points == lib.growth.needed(lib.growth.cap()) && t.realm.record("lune")->level == lib.growth.cap(), "plafond");
    }
    {   // En plein bond : le niveau attend que le coup soit tombé, et la zone continue.
        Table t(lib, 3, {}, nullptr);
        put(t, {"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 12});
        const Id me = t.join("lune", "axe", "Kwang", {-5, 0, 0}, false, 12);
        t.turn();
        const Id foe = only(t);
        fresh(t, me);
        accepted(t.realm.cast(me, "ab_axe_4", foe), "bond");
        for (int i = 0; i < 60 && !raw(t, me).landing; ++i) t.turn();
        check(raw(t, me).landing, "en l'air");
        check(t.realm.raise("lune", 13, t.error), t.error);
        t.turn();
        check(raw(t, me).stats.level == 12, "le bond garde ses forces");
        const double hp = raw(t, foe).hp;
        t.wait(2);
        check(raw(t, me).stats.level == 13 && raw(t, foe).hp < hp, "le coup est tombé, puis le niveau est monté : niveau " + num(raw(t, me).stats.level) + ", vie " + num(raw(t, foe).hp) + " après " + num(hp));
    }
}

// ---------------------------------------------------------------- quêtes

static void quests(const Library& lib) {
    chapter = "récompense de quête";
    {
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune");
        const int64_t purse = t.gold("lune");
        story(t, "lune").active["q_late_caravan"] = step("escort");
        accepted(t.realm.witness(me, "q_late_caravan", "escort"), "escorte");
        const int64_t paid = t.gold("lune");
        check(paid == purse + lib.story.quest("q_late_caravan")->reward_gold, "l'or de la quête : " + std::to_string(paid - purse));
        // La quête suivante ne repaie rien de ce qui est déjà gagné.
        const auto bag = t.realm.ledger.content("c:lune");
        story(t, "lune").active["q_quay_murmurs"] = step("cask");
        accepted(t.realm.witness(me, "q_quay_murmurs", "cask"), "étape sans récompense");
        check(t.gold("lune") == paid, "une étape repaie : " + std::to_string(t.gold("lune") - paid));
        check(t.realm.ledger.content("c:lune") == bag, "une étape redonne des objets");
        t.turn();
        check(t.count("quest_done") == 1 && t.count("quest_step") == 1, "une fin et une étape annoncées");
    }
    chapter = "étape à sa place";
    {   // La même personne, posée dans une autre zone, ne règle pas l'étape.
        Table t(lib, 1, {}, nullptr);
        put(t, thing("kael", "npc", "orea_refuge", {}, {}, "kael"));
        const Id me = t.join("lune");
        story(t, "lune").active["q_bell"] = step("witnesses");
        accepted(t.realm.request(me, "use", {"kael"}), "Kaël ailleurs");
        check(!t.realm.request(me, "answer", {"q_bell", "witnesses"}).ok && story(t, "lune").active.at("q_bell").count == 0, "réglée dans une autre zone");
    }
    {   // Vaincre une créature ne vaut pas une recherche.
        Table t(lib, 1, puppets(), nullptr);
        const Id me = hunter(t);
        story(t, "lune").active["q_under_orea"] = step("rubbing");
        beaten(t, me);
        check(story(t, "lune").active.at("q_under_orea").step == "rubbing", "relevé fait en tuant un garde");
    }
    // Un duel ne se gagne pas en parlant, une cueillette ne se compte pas en parlant.
    struct Row { const char *npc, *zone, *quest, *step; };
    for (const Row& w : {Row{"ondree", "suture_border", "q_border_rules", "bout"}, Row{"draven", "orea_refuge", "q_craft", "fibre"}}) {
        Table t(lib, 1, {}, nullptr);
        put(t, thing(w.npc, "npc", w.zone, {}, {}, w.npc));
        const Id me = t.join("lune", "axe", "Kwang", {}, false, 12);
        story(t, "lune").active[w.quest] = step(w.step);
        accepted(t.realm.request(me, "use", {w.npc}), w.npc);
        refused(t.realm.request(me, "answer", {w.quest, w.step}), "Cette étape ne se règle pas en parlant", w.step);
    }
    {   // Passer trois secondes à côté d'un coffre ne l'ouvre pas.
        Table t(lib, 1, {}, nullptr);
        put(t, thing("coffre", "chest", "orea_refuge", {}, {"q_first.chest"}));
        t.join("lune");
        story(t, "lune").active["q_first"] = step("chest");
        t.wait(3);
        check(story(t, "lune").active.at("q_first").step == "chest", "coffre jamais ouvert, étape franchie");
    }
    {   // S'éloigner ferme la bouche : ni accepter, ni répondre de loin.
        Table t(lib, 1, {}, nullptr);
        put(t, thing("tovan", "npc", "orea_refuge", {}, {}, "tovan"));
        const Id me = t.join("lune", "axe", "Kwang", {}, true);
        const auto far = [&] { t.realm.steer(me, {40, 0, 0}, 1, 0, 0, 0); };
        const auto back = [&] { t.realm.steer(me, {}, 1, 0, 0, 0); accepted(t.realm.request(me, "use", {"tovan"}), "Tovan"); };
        back();
        far();
        refused(t.realm.request(me, "accept", {"q_first"}), "Trop loin", "accepter à quarante mètres");
        back();
        accepted(t.realm.request(me, "accept", {"q_first"}), "accepter");
        t.turn();
        check(t.count("quest_step") == 1, "quête annoncée");
        story(t, "lune").active["q_first"] = step("origin");
        far();
        refused(t.realm.request(me, "answer", {"q_first", "origin", "guard"}), "Trop loin", "répondre à quarante mètres");
    }
    {   // Un témoin ne compte qu'une fois, même si une autre quête avance entre-temps.
        Table t(lib, 1, {}, nullptr);
        put(t, thing("kael", "npc", "orea_quay", {}, {}, "kael"));
        put(t, thing("coffre", "chest", "orea_refuge", {}, {"q_first.chest"}));
        const Id me = t.join("lune");
        story(t, "lune").active["q_bell"] = step("witnesses");
        story(t, "lune").active["q_first"] = step("chest");
        accepted(t.realm.request(me, "use", {"kael"}), "Kaël");
        accepted(t.realm.request(me, "answer", {"q_bell", "witnesses"}), "un témoin");
        accepted(t.realm.request(me, "use", {"coffre"}), "coffre");
        accepted(t.realm.request(me, "use", {"kael"}), "Kaël encore");
        refused(t.realm.request(me, "answer", {"q_bell", "witnesses"}), "Cette personne t’a déjà tout dit", "le même témoin");
    }
}

// ---------------------------------------------------------------- butin

static void spoils(const Library& lib) {
    chapter = "butin";
    {   // Une variante rare multiplie ses chances, et chacun reçoit des pièces de sa propre école.
        Library smart = lib;
        smart.loot.smart = 1;
        int odd = 0;
        for (uint32_t seed = 1; seed <= 20; ++seed) {
            Table t(smart, seed, puppets(), nullptr);
            const Id me = hunter(t);
            const uint32_t before = t.realm.record("lune")->revision;
            const Id beast = beaten(t, me, 1e6);
            const auto left = t.realm.remains().find(beast);
            check(left != t.realm.remains().end() && left->second.shares.at("lune").items.size() == lib.loot.tables.at("ash_guard").rolls.size(), "variante généreuse : tous les tirages gagnés");
            if (left == t.realm.remains().end()) continue;
            for (auto& i : left->second.shares.at("lune").items) {
                const auto w = lib.wearer.find(i.first);
                odd += w != lib.wearer.end() && !w->second.empty() && w->second != "blade";
            }
            const Note* n = t.last("loot");
            check(n && n->who == me && n->what == "r:" + std::to_string(beast), "butin annoncé à son joueur");
            check(t.realm.record("lune")->revision > before, "fiche à renvoyer après un butin");
        }
        check(odd == 0, "pièces d'une autre école : " + std::to_string(odd));
    }
    {   // On fouille à portée de main, sans mur entre les deux.
        bool wall = false;
        Host h = puppets();
        h.clear = [&wall](const Spot&, const Spot&) { return !wall; };
        Table t(lib, 1, h, nullptr);
        const Id me = hunter(t);
        const std::string left = "r:" + std::to_string(beaten(t, me));
        t.realm.steer(me, {-30, 0, 0}, 1, 0, 0, 0);
        refused(t.realm.request(me, "use", {left}), "Trop loin", "fouiller à trente mètres");
        t.realm.steer(me, {-1.5, 0, 0}, 1, 0, 0, 0);
        wall = true;
        refused(t.realm.request(me, "use", {left}), "Quelque chose bloque le passage", "fouiller à travers un mur");
    }
    {   // Si l'hôte retire le corps, le butin oublié est quand même remis.
        Table t(lib, 1, puppets(), nullptr);
        const Id me = hunter(t), beast = beaten(t, me);
        const int64_t purse = t.gold("lune");
        const auto bag = t.realm.ledger.content("c:lune");
        check(t.realm.remains().count(beast) == 1, "un butin attend");
        t.realm.leave(beast);
        t.wait(lib.rules.remains_hold + 1);
        check(t.gold("lune") > purse || t.realm.ledger.content("c:lune") != bag, "butin perdu avec le corps");
    }
    int empty = 0;
    for (uint32_t seed = 1; seed <= 60; ++seed) {
        Table t(lib, seed, puppets(), nullptr);
        put(t, Camp{"crabe", "keel_crab", "orea_quay", 0, 0, 0, 0, 500, 1, 0});
        const Id me = t.join("lune", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
        t.turn();
        beaten(t, me);
        for (auto& r : t.realm.remains()) for (auto& s : r.second.shares) empty += !s.second.gold && s.second.items.empty();
    }
    check(empty == 0, "restes vides à fouiller : " + std::to_string(empty));
    {   // Un butin posé garde son or et ses objets.
        Table t(lib, 1, {}, nullptr);
        Fixture f = thing("bourse", "loot", "orea_refuge", {});
        f.gold = 5;
        f.items = {{"keel_plate", 2}};
        put(t, f);
        const Id me = t.join("lune");
        const int64_t purse = t.gold("lune");
        accepted(t.realm.request(me, "use", {"bourse"}), "ramasser");
        check(t.gold("lune") == purse + 5 && t.bag("lune", "keel_plate") == 2, "or et objets ramassés");
    }
}

// ---------------------------------------------------------------- personnage

static void sheet(const Library& lib) {
    chapter = "école et niveau";
    {
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune", "axe", "Kwang", {}, false, 12);
        check(story(t, "lune").level == 12, "niveau connu des quêtes");
        check(t.realm.join({"k1", "Aelith", "axe", "Kwang", 1}, {}, false, t.error) != 0 && t.realm.record("k1")->name == "Aelith", "nom choisi");
        accepted(t.realm.request(me, "voie", {"Yin"}), "changer de voie");
        check(knows(raw(t, me), "ab_voie_yin_x") && !knows(raw(t, me), "ab_voie_kwang_x"), "techniques de la nouvelle voie");
        t.turn();
        check(t.count("refit") == 1, "tenue annoncée");
        const double weak = raw(t, me).power;
        check(t.realm.raise("lune", 13, t.error), t.error);
        t.turn();
        check(raw(t, me).power > weak && raw(t, me).power == raw(t, me).stats.power, "la puissance suit le niveau");
        check(t.count("refit") == 2, "niveau annoncé");
        // Les rangs restent à leur école.
        const std::string& staff = lib.starters.at("staff").at("weapon");
        give(t, "lune", "", 100);
        give(t, "lune", staff, 1);
        accepted(t.realm.request(me, "rank", {"ab_axe_1"}), "rang");
        accepted(t.realm.request(me, "equip", {staff}), "prendre un bâton");
        check(t.realm.record("lune")->ranks.at("staff").empty(), "rangs de la hache passés au bâton");
    }
    {
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune", "axe", "Kwang", {}, false, 12);
        const auto poise = [&] { return raw(t, me).stats.ability("ab_axe_1")->poise; };
        give(t, "lune", "", 1000);
        for (int i = 0; i < 2; ++i) accepted(t.realm.request(me, "rank", {"ab_axe_1"}), "rang");
        const double plain = poise();
        accepted(t.realm.request(me, "mutate", {"ab_axe_1", "ab_axe_1_a"}), "mutation");
        accepted(t.realm.request(me, "unequip", {"feet"}), "ôter ses bottes");
        check(poise() > plain && t.realm.record("lune")->mutations.at("axe").count("ab_axe_1") == 1, "mutation gardée en changeant de tenue");
        accepted(t.realm.request(me, "respec", {}), "tout oublier");
        check(t.realm.record("lune")->mutations.at("axe").empty() && poise() == plain, "mutation oubliée avec les rangs");
    }
    chapter = "potions";
    {   // La ceinture suit le sac, à l'aller comme au retour du coffre ; le combattant n'en porte qu'une par combat.
        Table t(lib, 1, {}, nullptr);
        put(t, thing("coffre", "chest", "orea_refuge", {}));
        const Id me = t.join("lune");
        give(t, "lune", lib.potion, 3);
        accepted(t.realm.request(me, "use", {"coffre"}), "coffre");
        accepted(t.realm.request(me, "deposit", {lib.potion, "2"}), "deux potions au coffre");
        check(t.realm.belt(me).flasks == 1 && raw(t, me).potions == 1, "potions après le dépôt : " + std::to_string(t.realm.belt(me).flasks));
        accepted(t.realm.request(me, "deposit", {lib.potion}), "la dernière aussi");
        check(t.realm.belt(me).flasks == 0 && raw(t, me).potions == 0 && !t.realm.belt(me).flask_left, "plus rien à boire");
        accepted(t.realm.request(me, "withdraw", {lib.potion, "1"}), "en reprendre une");
        accepted(t.realm.request(me, "withdraw", {lib.potion, "2"}), "les reprendre");
        check(t.realm.belt(me).flasks == 3 && raw(t, me).potions == lib.rules.flasks, "potions après le retrait : " + std::to_string(t.realm.belt(me).flasks));
    }
    chapter = "fiche à renvoyer";
    {   // L'hôte ne renvoie la fiche que si son numéro change : chaque geste qui la touche doit le changer.
        Table t(lib, 1, {}, nullptr);
        put(t, thing("coffre", "chest", "orea_refuge", {}));
        put(t, thing("tovan", "npc", "orea_refuge", {}, {}, "tovan"));
        Fixture coins = thing("bourse", "loot", "orea_refuge", {});
        coins.gold = 5;
        put(t, coins);
        const Id me = t.join("lune");
        give(t, "lune", lib.potion, 1);
        uint32_t seen = t.realm.record("lune")->revision;
        const auto moved = [&](const char* after) {
            const uint32_t now = t.realm.record("lune")->revision;
            check(now != seen, std::string("inchangée après ") + after);
            seen = now;
        };
        accepted(t.realm.request(me, "use", {"bourse"}), "bourse");
        moved("un gain");
        accepted(t.realm.request(me, "use", {"coffre"}), "coffre");
        t.turn();
        check(t.count("taken") == 1 && t.count("open") == 1, "ramassé et coffre annoncés");
        seen = t.realm.record("lune")->revision;
        accepted(t.realm.request(me, "deposit", {"or", "1"}), "dépôt");
        moved("un dépôt");
        accepted(t.realm.request(me, "unequip", {"feet"}), "bottes");
        moved("une pièce ôtée");
        raw(t, me).hp = 1;
        accepted(t.realm.potion(me), "potion");
        moved("une potion");
        accepted(t.realm.request(me, "use", {"tovan"}), "Tovan");
        t.turn();
        check(t.count("close") == 1 && t.last("close")->what == "coffre", "ouvrir autre chose referme le coffre");
        seen = t.realm.record("lune")->revision;
        accepted(t.realm.request(me, "accept", {"q_first"}), "accepter");
        moved("une quête");
        check(t.realm.raise("lune", 2, t.error), t.error);
        moved("un niveau");
    }
    chapter = "relevé";
    {
        Table t(lib, 8, {}, nullptr);
        const Id me = t.join("lune");
        Unit& u = raw(t, me);
        u.gauge = 4;
        u.endurance = u.hp = 0;
        u.alive = false;
        hero(t, me).fell = t.realm.now();
        t.wait(lib.rules.rise_wait + .1);
        accepted(t.realm.request(me, "rise", {}), "se relever");
        check(raw(t, me).gauge == 0 && raw(t, me).endurance == lib.reference.rules.endurance_max, "jauge vide et souffle rendu");
    }
}

// ---------------------------------------------------------------- corps, sols et objets de l'hôte

static void bodies(const Library& lib) {
    chapter = "nombres absurdes de l'hôte";
    {
        Table t(lib, 1, puppets(), nullptr);
        const Id me = t.join("lune", "axe", "Kwang", {}, true);
        t.realm.steer(me, {1, 0, 0}, kInf, 0, 0, 0);
        check(t.realm.body(me)->at.x == 0 && std::isfinite(t.realm.body(me)->fx), "regard infini");
        t.realm.steer(me, {1, 0, 0}, 1, 0, kInf, 0);
        t.turn();
        check(t.realm.body(me)->at.x == 0 && std::isfinite(raw(t, me).wx), "vitesse infinie");
    }
    const auto high = [](const Spot& s) { return Spot{s.x, s.y, s.z + 7}; };
    const auto broken = [](const Spot&) { return Spot{kNan, 0, 0}; };
    chapter = "sol de l'hôte";
    for (bool absurd : {false, true}) {
        Host h = puppets();
        if (absurd) h.ground = broken; else h.ground = high;
        Table t(lib, 1, h, nullptr);
        put(t, kGuard);
        t.join("lune", "axe", "Kwang", {5, 0, 0}, true);
        t.turn();
        const Spot at = t.realm.body(only(t))->at;
        check(absurd ? std::isfinite(at.x) : at.z == 7, "créature posée en x " + num(at.x) + ", z " + num(at.z));
    }
    for (int way = 0; way < 3; ++way) {  // sans sol donné, sur un sol plus haut, sur un sol absurde
        Host h = puppets();
        if (way == 1) h.ground = high;
        if (way == 2) h.ground = broken;
        Table t(lib, 1, h, nullptr);
        const Id me = t.join("lune", "necromancer", "Yin", {0, 0, 4}, true, 12);
        const auto echo = [&]() -> const Body* { for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Summon) return &b.second; return nullptr; };
        for (int i = 0; i < 200 && !echo(); ++i) { fresh(t, me); t.realm.cast(me, "ab_bell_3"); t.turn(); }
        const Body* b = echo();
        check(b != nullptr, "une invocation");
        if (!b) continue;
        check(b->driven, "invocation confiée à l'hôte");
        check(way == 0 ? b->at.z == 4 : way == 1 ? b->at.z == 11 : std::isfinite(b->at.x), "invocation posée en x " + num(b->at.x) + ", z " + num(b->at.z));
    }
    chapter = "créature qui rentre";
    {
        Table t(lib, 1, puppets(), nullptr);
        put(t, kGuard);
        const Id me = t.join("lune", "blade", "Kwang", {5, 0, 0}, true, 12);
        t.turn();
        const Id beast = only(t);
        t.realm.steer(beast, {30, 0, 0}, 1, 0, 0, 0);
        RealmProbe::send_home(t.realm, beast);
        fresh(t, me);
        refused(t.realm.cast(me, "ab_sword_5", beast), "cible invalide", "viser une créature qui rentre");
        t.wait(lib.rules.return_timeout + .1);
        check(t.last("home") && t.last("home")->flag, "coincée : l'hôte doit la replacer");
        RealmProbe::send_home(t.realm, beast);
        t.seen.clear();
        t.wait(.2);
        check(t.count("home") == 1 && !t.last("home")->flag, "déjà chez elle : prête aussitôt");
    }
    chapter = "objet retiré par l'hôte";
    {
        Table t(lib, 1, {}, nullptr);
        const Fixture door = thing("porte", "door", "orea_refuge", {});
        put(t, door);
        const Id me = t.join("lune");
        accepted(t.realm.request(me, "use", {"porte"}), "ouvrir");
        t.realm.remove("porte");
        put(t, door);
        check(!t.realm.open("porte"), "porte neuve, déjà ouverte");
        put(t, thing("tovan", "npc", "orea_refuge", {}, {}, "tovan"));
        accepted(t.realm.request(me, "use", {"tovan"}), "Tovan");
        t.realm.remove("tovan");
        check(t.realm.hero(me)->with.empty(), "conversation avec un absent");
        // Une étape qu'un lieu montre ne se règle pas en parlant ; le lieu retiré, la parole suffit de nouveau.
        put(t, thing("draven", "npc", "orea_refuge", {}, {}, "draven"));
        put(t, thing("mur", "clue", "orea_refuge", {20, 0, 0}, {"q_craft.wall"}));
        story(t, "lune").active["q_craft"] = step("wall");
        accepted(t.realm.request(me, "use", {"draven"}), "Draven");
        refused(t.realm.request(me, "answer", {"q_craft", "wall"}), "Cette étape ne se règle pas en parlant", "étape posée");
        t.realm.remove("mur");
        accepted(t.realm.request(me, "answer", {"q_craft", "wall"}), "lieu retiré");
    }
    chapter = "deux fois le même nom";
    {
        Table t(lib, 1, {}, nullptr);
        Camp c = kGuard;
        c.level = 15;
        put(t, c);
        check(!t.realm.add(c, t.error) && t.error.find("déjà posé") != std::string::npos, "camp");
        t.join("lune");
        t.turn();
        Stats fifteen;  // le niveau du camp, et ce que l'âge tiré y ajoute ou en retire
        check(lib.reference.creature(c.creature, "base", 15, 1, 1, fifteen, t.error, t.realm.beast(only(t))->age) && std::abs(fifteen.level - 15) <= 2, t.error);
        check(t.realm.unit(only(t))->stats.level == fifteen.level, "niveau écrit pour le camp : " + std::to_string(t.realm.unit(only(t))->stats.level));
        put(t, thing("porte", "door", "orea_refuge", {}));
        check(!t.realm.add(thing("porte", "door", "orea_refuge", {9, 0, 0}), t.error) && t.realm.fixtures().at("porte").x == 0, "objet");
    }
    chapter = "marge du réseau";
    {
        Table t(lib, 1, {}, nullptr);
        put(t, thing("coffre", "chest", "orea_refuge", {}));
        const Id me = t.join("lune", "axe", "Kwang", {lib.rules.kinds.at("chest").radius + lib.rules.slack - .05, 0, 0});
        accepted(t.realm.request(me, "use", {"coffre"}), "à la limite de la marge");
    }
}

// ---------------------------------------------------------------- étages, murs et colère

static void floors(const Library& lib) {
    Host h;
    h.floor = [](const Spot& s) { return s.z > 2 ? 4. : 0.; };
    chapter = "sol qui soigne";
    {
        Table t(lib, 3, h, nullptr);
        const Id me = t.join("lune", "staff", "Yin", {}, true, 12);
        const Id up = t.join("haut", "axe", "Kwang", {5, 0, 4}, true, 12), down = t.join("bas", "axe", "Kwang", {5, 1, 0}, true, 12);
        const Spot ground{5, 0, 0};
        fresh(t, me);
        accepted(t.realm.cast(me, "ab_staff_6", 0, &ground), "poser le sol");
        for (int i = 0; i < 100; ++i) { raw(t, up).hp = raw(t, down).hp = 10; t.turn(); }
        int above = 0, below = 0;
        for (auto& n : t.seen) if (n.kind == "heal") { above += n.who == up; below += n.who == down; }
        check(below > 0 && above == 0, "soigné en bas " + std::to_string(below) + " fois, à travers le plafond " + std::to_string(above));
    }
    {   // Le sol reste à son étage quand son auteur monte, et s'oublie une fois éteint.
        Table t(lib, 3, h, nullptr);
        const Id me = t.join("lune", "staff", "Yin", {}, true, 12);
        const Spot ground{6, 0, 0};
        fresh(t, me);
        accepted(t.realm.cast(me, "ab_staff_6", 0, &ground), "poser le sol");
        for (int i = 0; i < 100 && t.realm.pools().empty(); ++i) t.turn();
        t.realm.steer(me, {0, 0, 4}, 1, 0, 0, 0);
        double highest = 0;
        int steps = 0;
        for (; steps < 200 && !t.realm.pools().empty(); ++steps) { highest = std::max(highest, t.realm.pools()[0].at.z); t.turn(); }
        check(steps > 100 && highest == 0, "le sol change d'étage : " + num(highest));
        t.wait(8);
        check(RealmProbe::grounds(t.realm) == 0, "points visés encore gardés : " + std::to_string(RealmProbe::grounds(t.realm)));
    }
    chapter = "cercles d'un chef";
    {   // Chaque cercle est dessiné, et frappe, à l'étage de la personne visée.
        Table t(lib, 3, puppets(), nullptr);
        put(t, Camp{"chef", "thousand_faces", "orea_quay"});
        const Id low = t.join("bas", "axe", "Kwang", {4, 0, 0}, true), top = t.join("haut", "axe", "Kwang", {0, 7, 3}, true);
        t.turn();
        int pairs = 0, wrong = 0, hits = 0;
        for (int i = 0; i < 20 * 90; ++i) {
            const Id chief = only(t);
            for (Id p : {low, top}) raw(t, p).hp = raw(t, p).hp_max = 1e6;
            raw(t, chief).threat[raw(t, low).uid] += 5;
            RealmProbe::beast(t.realm, chief).stirred = t.realm.now();
            t.turn();
            const auto marks = t.realm.marks(chief);
            if (marks.size() != 2) continue;
            ++pairs;
            for (auto& s : marks) wrong += std::fabs(s.z - (s.y > 3 ? 3 : 0)) > .01;
        }
        for (auto& n : t.seen) hits += n.kind == "damage" && n.who == top && n.what == "ca_thousand_rain";
        check(pairs > 0 && wrong == 0, "dessinés au mauvais étage : " + std::to_string(wrong));
        check(hits > 0, "personne touché à l'étage");
    }
    chapter = "mur qui tombe";
    {
        bool wall = true;
        int rays = 0;
        Host w = puppets();
        w.clear = [&](const Spot&, const Spot&) { ++rays; return !wall; };
        Table t(lib, 5, w, nullptr);
        put(t, Camp{"mites", "suture_mite", "seed_fold", 0, 0, 0, 0, 5, 1, 0});
        const Id me = t.join("lune", "axe", "Kwang", {2.5, 0, 0}, true);
        t.wait(3);
        rays = 0;
        t.wait(2);
        check(rays <= 10, "rayons en deux secondes derrière un mur : " + std::to_string(rays));
        wall = false;
        t.seen.clear();
        for (int i = 0; i < 80; ++i) { raw(t, me).hp = raw(t, me).hp_max; t.turn(); }
        check(t.count("cast") + t.count("ability") > 0, "la créature frappe de nouveau");
    }
    chapter = "rayons inutiles";
    {   // Un sol qui ne touche que les ennemis ne cherche pas les murs vers quarante amis, une conversation à peine plus.
        int rays = 0, worst = 0;
        Host w = puppets();
        w.clear = [&rays](const Spot&, const Spot&) { ++rays; return true; };
        Table t(lib, 3, w, nullptr);
        const Id me = t.join("mage", "staff", "Yin", {}, true, 12);
        for (int i = 0; i < 40; ++i) t.join(("j" + std::to_string(i)).c_str(), "axe", "Kwang", {(i % 7) * .2, (i / 7) * .2, 0}, true);
        raw(t, me).gauge = 5;
        accepted(t.realm.cast(me, "ab_staff_4"), "sol qui ralentit");
        for (int i = 0; i < 60; ++i) { rays = 0; t.turn(); worst = std::max(worst, rays); }
        check(worst == 0, "vers des amis : " + std::to_string(worst));
        Table c(lib, 1, w, nullptr);
        put(c, thing("tovan", "npc", "orea_refuge", {}, {}, "tovan"));
        const Id you = c.join("lune");
        accepted(c.realm.request(you, "use", {"tovan"}), "Tovan");
        rays = 0;
        c.wait(2);
        check(rays <= 3, "pendant deux secondes de conversation : " + std::to_string(rays));
    }
    chapter = "colère d'un soin";
    {   // Soigner sa proie attire la créature ; soigner quelqu'un d'autre, au loin, ne la regarde pas.
        Table t(lib, 6, puppets(), nullptr);
        put(t, kGuard);
        const Id prey = t.join("proche", "axe", "Kwang", {3, 0, 0}, true, 12), far = t.join("loin", "axe", "Kwang", {0, 45, 0}, true, 12);
        const Id healer = t.join("soin", "staff", "Yin", {0, 40, 0}, true, 12);
        t.wait(1);
        const Id beast = only(t);
        raw(t, beast).power = 0;
        raw(t, beast).threat = {{raw(t, prey).uid, 5}};
        std::string mend;
        for (auto& ab : raw(t, healer).stats.abilities) if (ab.shape == Shape::Ally) for (auto& e : ab.effects) if (e.type == Fx::Heal) mend = ab.id;
        const auto heal = [&](Id who) {
            raw(t, who).hp *= .5;
            fresh(t, healer);
            accepted(t.realm.cast(healer, mend, who), "soigner");
            t.wait(1);
            return raw(t, beast).threat.count(raw(t, healer).uid) == 1;
        };
        check(!heal(far) && t.count("heal") > 0, "un soin au loin l'attire");
        t.realm.steer(healer, {8, 0, 0}, -1, 0, 0, 0);
        check(heal(prey), "un soin à sa proie la laisse froide");
    }
}

// ---------------------------------------------------------------- ce que l'hôte entend

static void news(const Library& lib) {
    chapter = "annonces";
    {
        Table t(lib, 1, puppets(), nullptr);
        put(t, thing("porte", "door", "orea_refuge", {}));
        const Id me = t.join("lune", "axe", "Kwang", {}, true);
        accepted(t.realm.request(me, "use", {"porte"}), "ouvrir");
        t.turn();
        check(t.last("door") && t.last("door")->flag, "porte ouverte");
        accepted(t.realm.dodge(me, 1, 0), "esquive");
        t.turn();
        check(t.last("lunge") && t.last("lunge")->what == "dodge", "élan d'esquive");
    }
    {
        Table t(lib, 1, puppets(), nullptr);
        const Id me = t.join("lune", "axe", "Kwang", {}, true), by = t.join("brume", "axe", "Kwang", {}, true);
        Event e;
        e.kind = "damage";
        e.t = t.realm.now();
        e.uid = raw(t, me).uid;
        e.by = raw(t, by).uid;
        e.amount = 12;
        e.absorbed = 5;
        e.flag = true;
        RealmProbe::fight(t.realm).events.push_back(e);
        t.turn();
        const Note* n = t.last("damage");
        check(n && n->who == me && n->by == by && n->amount == 12 && n->absorbed == 5 && n->flag, "un coup garde son auteur, son montant, sa part absorbée et sa force");
    }
}

// ---------------------------------------------------------------- données

static void tables(const Library& lib, const std::map<std::string, std::string>& texts) {
    std::string error;
    chapter = "objet refusé";
    const auto bad = [&](const Fixture& f, const char* says) { check(!lib.valid(f, error) && error.find(says) != std::string::npos, std::string(says) + " attendu : « " + error + " »"); };
    const Fixture good = thing("o", "door", "orea_refuge", {});
    for (double v : {kNan, kInf, 2e6, -1.}) {
        Fixture f = good;
        if (v != -1) { f.y = v; bad(f, "position"); }
        f = good;
        f.radius = v;
        bad(f, "position");
    }
    for (auto& items : std::vector<std::vector<std::pair<std::string, int64_t>>>{{{"nada", 1}}, {{"keel_plate", 0}}, {{"keel_plate", Ledger::kMaxAmount + 1}}}) {
        Fixture f = thing("o", "loot", "orea_refuge", {});
        f.items = items;
        bad(f, "contenu");
    }
    bad(thing(std::string(81, 'a').c_str(), "door", "orea_refuge", {}), "trop long");
    bad(thing("o", "door", "nulle_part", {}), "zone inconnue");
    for (const char* kind : {"levier", "remains"}) bad(thing("o", kind, "orea_refuge", {}), "genre");
    chapter = "camp refusé";
    const auto worse = [&](const Camp& c, const char* says) { check(!lib.valid(c, error) && error.find(says) != std::string::npos, std::string(says) + " attendu : « " + error + " »"); };
    { Camp c = kGuard; c.x = kNan; worse(c, "position ou délai"); }
    { Camp c = kGuard; c.z = kInf; worse(c, "position ou délai"); }
    { Camp c = kGuard; c.radius = -1; worse(c, "position ou délai"); }
    { Camp c = kGuard; c.respawn = -1; worse(c, "position ou délai"); }
    { Camp c = kGuard; c.zone = "nulle_part"; worse(c, "zone inconnue"); }
    chapter = "portée propre à un objet";
    {
        Table t(lib, 1, {}, nullptr);
        Fixture f = good;
        f.radius = 9;
        put(t, f);
        accepted(t.realm.request(t.join("lune", "axe", "Kwang", {8, 0, 0}), "use", {"o"}), "grand portail");
    }
    chapter = "table abîmée";
    const auto swap = [&](const char* table, const std::string& from, const std::string& to) {
        auto copy = texts;
        const size_t at = copy.at(table).find(from);
        check(at != std::string::npos, "texte absent : " + from);
        if (at != std::string::npos) copy.at(table).replace(at, from.size(), to);
        return copy;
    };
    struct Row { const char *table, *from, *to, *says; };
    for (const Row& w : {Row{"quests", "\"reward_gold\": 12", "\"reward_gold\": -12", "or invalide"},
                         Row{"realm", "\"burst\": 20", "\"burst\": 0", "incohérent"},
                         Row{"realm", "\"per_s\": 10", "\"per_s\": 0", "incohérent"},
                         Row{"places", "\"count\": 3", "\"count\": \"3\"", "mal écrit"},
                         Row{"loot_tables", "\"item_id\": \"keel_plate\"", "\"item_id\": \"keel_plat\"", "objet inconnu"},
                         Row{"loot_tables", "\"min_qty\": 1", "\"min_qty\": 0", "ligne invalide"}}) {
        Library l;
        error.clear();
        check(!l.load(swap(w.table, w.from, w.to), error) && error.find(w.says) != std::string::npos, std::string(w.to) + " : « " + error + " »");
    }
    chapter = "champs facultatifs de places.json";
    {
        auto copy = swap("places", "\"count\": 3}", "\"count\": 3, \"respawn_s\": 7, \"level\": 9}");
        std::string& p = copy.at("places");
        const std::string head = "\"fixtures\": [";
        p.insert(p.find(head) + head.size(), "{\"key\": \"bourse\", \"kind\": \"loot\", \"zone_id\": \"orea_refuge\", \"x\": 1, \"y\": 0, \"gold\": 5, \"items\": [{\"item_id\": \"keel_plate\", \"qty\": 2}]},");
        Library l;
        check(l.load(copy, error), error);
        const Place* one = l.place("first_steps");
        check(one && !one->camps.empty() && one->camps[0].respawn == 7 && one->camps[0].level == 9, "délai et niveau du camp");
        check(one && !one->fixtures.empty() && one->fixtures[0].gold == 5 && one->fixtures[0].items == std::vector<std::pair<std::string, int64_t>>{{"keel_plate", 2}}, "or et objets posés");
    }
}

// ---------------------------------------------------------------- d'une zone à l'autre

static void passage(const Library& lib) {
    chapter = "passage";
    Table a(lib, 5, {}, nullptr), b(lib, 6, {}, nullptr);
    a.realm.epoch = 1.8e9;
    std::string error;
    // Le corps est celui du fondateur : changer d'arme change l'école, pas lui.
    Id me = a.realm.join({"lune", "Lune", "blade", "Yin", 12, "bow", std::string("\x01\x00\x7f", 3)}, {}, true, error);
    check(me != 0, "arrivée : " + error);
    check(a.realm.record("lune")->hero == "bow" && a.realm.record("lune")->look.size() == 3 && a.realm.record("lune")->class_id == "blade", "fondateur, école et apparence gardés");
    const std::string axe = lib.starters.at("axe").at("weapon");
    a.realm.ledger.apply({{"", "c:lune", axe, 1, "essai"}}, error);
    accepted(a.realm.request(me, "equip", {axe}), "prendre la hache");
    check(a.realm.record("lune")->class_id == "axe" && a.realm.record("lune")->hero == "bow" && a.realm.record("lune")->look.size() == 3, "autre école, même corps");
    check(!a.realm.join({"ami", "Ami", "axe", "Yin", 1, "dragon"}, {}, true, error) && error == "Héros inconnu", "héros inventé");
    check(!a.realm.join({"ami", "Ami", "axe", "Yin", 1, "", std::string(kLookBytes + 1, 'x')}, {}, true, error) && error == "Apparence invalide", "apparence trop longue");
    check(!a.realm.record("ami"), "rien ne reste d'un refus");

    give(a, "lune", lib.potion, 4);
    a.realm.ledger.apply({{"", "b:c:lune", "", 321, "essai"}, {"", "v:lune", lib.potion, 2, "essai"}}, error);
    a.wait(50);
    raw(a, me).hp = raw(a, me).hp_max * .4;
    accepted(a.realm.potion(me), "une fiole");
    check(a.realm.learn("lune", "ruin", "r_1", 0, error), error);
    const int64_t learned = a.realm.record("lune")->growth.points;
    raw(a, me).hp = raw(a, me).hp_max * .4;
    raw(a, me).cooldowns["ab_axe_3"] = a.realm.now() + 17;
    raw(a, me).remedy_ready = a.realm.now() + 33;
    const double ready = a.realm.belt(me).flask_ready - a.realm.now(), fought = a.realm.now() - hero(a, me).fought, refilled = a.realm.now() - hero(a, me).refilled;
    Passage trip;
    check(!a.realm.depart("lune", trip, error) && error == "Personnage encore en jeu", "on sort d'abord");
    check(!a.realm.depart("personne", trip, error) && error == "Personnage inconnu", "ni quelqu'un d'inconnu");
    a.realm.leave(me);
    const int64_t gold = a.gold("lune"), flasks = a.bag("lune", lib.potion.c_str());
    const auto worn = a.realm.ledger.content("w:lune");
    check(a.realm.depart("lune", trip, error), "départ : " + error);
    check(!a.realm.record("lune") && !a.gold("lune") && !a.realm.ledger.gold("b:c:lune") && a.realm.ledger.content("c:lune").empty() && a.realm.ledger.content("v:lune").empty() && a.realm.ledger.content("w:lune").empty(), "plus rien de lui ici");
    check(a.realm.ledger.audit().empty(), "livre juste au départ");

    b.realm.epoch = a.realm.epoch + a.realm.now();
    b.wait(7);
    Passage twin = trip, thief = trip;
    thief.gold["c:voisin"] = 5;
    check(!b.realm.settle(thief, error) && error == "Passage invalide", "ni de l'or pour un autre");
    thief = trip;
    thief.items["v:voisin"][lib.potion] = 1;
    check(!b.realm.settle(thief, error) && error == "Passage invalide" && b.realm.ledger.audit().empty(), "ni un objet");
    check(b.realm.settle(trip, error), "arrivée : " + error);
    check(trip.record.key.empty() && !a.realm.settle(trip, error) && error == "Passage invalide", "un passage ne sert qu'une fois");
    check(!b.realm.settle(twin, error) && error == "Personnage déjà dans cette zone", "jamais deux fois ici");
    check(b.gold("lune") == gold && b.bag("lune", lib.potion.c_str()) == flasks && b.realm.ledger.gold("b:c:lune") == 321 && b.realm.ledger.count("v:lune", lib.potion) == 2 && b.realm.ledger.content("w:lune") == worn, "tout l'a suivi, en un seul exemplaire");
    check(b.realm.ledger.audit().empty(), "livre juste à l'arrivée");
    me = b.join("lune", "staff", "Kwang");
    const Record& r = *b.realm.record("lune");
    check(r.growth.points == learned && r.growth.deeds.count("ruin:r_1"), "l'expérience et les premières fois voyagent");
    check(r.class_id == "axe" && r.hero == "bow" && r.story.voie == "Yin" && r.level == 12 && r.look.size() == 3, "sa fiche l'emporte sur celle qu'on redonne");
    same(raw(b, me).hp / raw(b, me).hp_max, .4, 1e-9, "ni soigné ni blessé");
    same(raw(b, me).cooldowns["ab_axe_3"] - b.realm.now(), 17, 1e-9, "la recharge garde ce qu'il lui restait");
    same(b.realm.belt(me).flask_ready - b.realm.now(), ready, 1e-9, "celle de la fiole aussi");
    same(raw(b, me).remedy_ready - b.realm.now(), 33, 1e-9, "celle du remède");
    same(b.realm.now() - hero(b, me).fought, fought, 1e-9, "et le temps depuis son dernier combat");
    same(b.realm.now() - hero(b, me).refilled, refilled, 1e-9, "sans rester muet en attendant ses demandes");

    // Refusé là-bas, il revient d'où il vient.
    b.realm.leave(me);
    check(b.realm.depart("lune", trip, error), "repart : " + error);
    Passage wrong = trip;
    wrong.gold["c:lune"] = -5;
    check(!a.realm.settle(wrong, error) && !a.realm.record("lune") && a.realm.ledger.audit().empty() && wrong.record.key == "lune", "un passage faux ne laisse rien, et se garde");
    wrong = trip;
    wrong.record.key = "";
    check(!a.realm.settle(wrong, error) && error == "Passage invalide", "ni un passage sans nom");
    check(a.realm.settle(trip, error) && a.join("lune") != 0 && a.gold("lune") == gold, "rendu à sa première zone : " + error);
}

// Changer de zone pendant qu'une bête que l'on a combattue vit encore, ou gît avec sa part : rien ne se perd, et l'on peut revenir.
static void unfinished(const Library& lib) {
    chapter = "départ en plein combat";
    std::string error;
    for (const bool fallen : {false, true}) {
        Table t(lib, 5);
        const Id me = t.join("lune", "blade", "Yin", {24, 0, 0}, false, 12), friendly = t.join("ami", "axe", "Kwang", {24, 1, 0}, false, 12);
        t.wait(2);
        const Id beast = t.prey(friendly);
        check(beast != 0, "une créature attendue");
        if (!beast) return;
        RealmProbe::beast(t.realm, beast).helpers = {"ami", "lune"};
        Loot share;
        share.gold = 9;
        share.items = {{lib.potion, 2}};
        if (fallen) {
            check(t.slay(friendly, beast), "bête vaincue");
            RealmProbe::remains(t.realm, beast).shares["lune"] = share;
        }
        const int64_t gold = t.gold("lune"), flasks = t.bag("lune", lib.potion.c_str());
        t.realm.leave(me);
        Passage trip;
        check(t.realm.depart("lune", trip, error), "départ : " + error);
        check(trip.gold["c:lune"] == gold + (fallen ? 9 : 0) && (trip.items["c:lune"].count(lib.potion) ? trip.items["c:lune"][lib.potion] : 0) == flasks + (fallen ? 2 : 0), "sa part est partie avec son sac");
        if (!fallen) check(t.slay(friendly, beast), "bête vaincue");
        t.wait(lib.rules.remains_hold + 5);
        check(!t.realm.record("lune"), "aucune fiche vide ne prend sa place");
        check(!t.realm.record("") && !t.realm.ledger.gold("c:") && t.realm.ledger.content("c:").empty(), "rien chez une personne sans nom");
        const bool back = t.realm.settle(trip, error);
        check(back && t.join("lune") != 0, std::string("elle peut revenir, bête ") + (fallen ? "tombée avant" : "tombée après") + " son départ : " + error);
        check(t.realm.ledger.audit().empty(), "livre juste");
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const auto texts = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(texts, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    lessons(texts);
    growth(lib);
    quests(lib);
    spoils(lib);
    sheet(lib);
    bodies(lib);
    floors(lib);
    news(lib);
    passage(lib);
    unfinished(lib);
    tables(lib, texts);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK promesses : quetes, butin, fiche, corps de l'hote, etages et murs, annonces, passage entre zones, donnees\n");
    return 0;
}
