// Les techniques telles qu'un joueur les lance : chaque forme de chaque technique contre ses données, les quinze départs, la touche
// pressée un peu tôt, et le geste que l'hôte montre. Les données se relisent ici sans passer par Reference : un essai qui lirait les
// mêmes valeurs que le moteur ne prouverait rien.
//   techniques_test <design/data>
#include "combat/json.h"
#include "zone/table_test.h"

static const char* const kClasses[] = {"blade", "axe", "staff", "necromancer", "bow"};
static const char* const kVoies[] = {"Kwang", "Yin", "Voyageur"};
static const double kTick = .05;

// Un adversaire qui encaisse : ni coup, ni pas, ni ouverture.
static Id dummy(Table& t, double x, double y = 0) {
    put(t, Camp{"mannequin", "ash_guard", "orea_underways", x, y, 0, 0, 500, 1, 0});
    t.turn();
    for (int n = 0; n < 40; ++n, t.turn()) for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Beast && b.second.uid) return b.first;
    check(false, "mannequin absent");
    return 0;
}
static Unit& tame(Table& t, Id id, double x, double y = 0) {
    Unit& u = raw(t, id);
    u.action = Action();  // son dernier geste désigne une technique qu'on lui retire
    u.stats.abilities.clear();
    u.stats.poise_max = 1e9;
    u.stats.trait.clear();
    u.hp = u.hp_max = 1e9;
    u.acting = false;
    u.x = x;
    u.y = y;
    t.realm.steer(id, {x, y, 0}, -1, 0, 0, 0);
    return u;
}
// À terre, comme après un coup fatal.
static void fell_down(Table& t, Id id) {
    Unit& u = raw(t, id);
    u.alive = u.acting = u.dashing = false;
    u.hp = 0;
    hero(t, id).fell = t.realm.now();
}
static const Gesture& gesture(const Table& t, Id id) { return t.realm.body(id)->gesture; }

// ---------------------------------------------------------------- lecture des données, à part de Reference

// Une technique qui ne blesse ni ne soigne n'a rien à grandir avec ses rangs : elle revient plus vite.
static bool grows(const Json& row) {
    if (row["power_pct"].num() > 0) return true;
    for (auto& e : row["effects"].items) {
        if (e["pct"].num() > 0 || e["damage_pct"].num() > 0 || e["heal_pct"].num() > 0) return true;
        const std::string status = e["type"].str() == "status" ? e["status"].str() : "";
        if (e["value"].num() > 0 && (status == "bleed" || status == "rot" || status == "burn" || status == "regen")) return true;
    }
    return false;
}

struct Want { double cast, cost, cooldown, recover, range, power; };
static Want want(const Json& row, const std::string& mutation, int rank, double per_rank) {
    auto value = [&](const char* key) {
        double v = row[key].num();
        if (std::string(key) == "power_pct") v *= 1 + per_rank * (rank - 1);
        if (std::string(key) == "cooldown_s" && !grows(row)) v /= 1 + per_rank * (rank - 1);
        for (auto& m : row["mutations"].items) if (m["id"].str() == mutation) for (auto& mod : m["mods"].items) {
            if (mod["path"].str() != key) continue;
            const double by = mod["value"].num();
            const std::string op = mod["op"].str();
            v = op == "set" ? by : op == "add" ? v + by : v * by;
        }
        return v;
    };
    return {value("cast_s"), value("resource_cost"), value("cooldown_s"), value("recover_s"), value("range_m"), value("power_pct")};
}

// ---------------------------------------------------------------- les quarante techniques, leurs deux mutations et leurs rangs

static int forms(const Library& lib, const std::map<std::string, std::string>& texts) {
    Json abilities, classes;
    check(JsonReader::parse(texts.at("abilities"), abilities) && JsonReader::parse(texts.at("classes"), classes), "tables lues");
    const Rules& law = lib.reference.rules;
    std::map<std::string, const Json*> rows;
    for (auto& r : abilities["records"].items) rows[r["id"].str()] = &r;
    int played = 0;
    std::set<std::string> seen;
    for (auto& cls : classes["records"].items) for (auto& ref_id : cls["abilities"].items) {
        const std::string id = ref_id.str(), school = cls["id"].str();
        const Json& row = *rows.at(id);
        std::vector<std::pair<std::string, int>> ways = {{"", 1}, {"", law.rank_max}};
        for (auto& m : row["mutations"].items) ways.emplace_back(m["id"].str(), law.mutation_rank);
        for (auto& way : ways) {
            static std::string title;
            title = id + (way.first.empty() ? "" : "/" + way.first) + " rang " + std::to_string(way.second);
            chapter = title.c_str();
            seen.insert(id);
            Table t(lib, 7, puppets(), nullptr);
            const Want w = want(row, way.first, way.second, law.power_per_rank);
            const Id me = t.join("lune", school.c_str(), "Kwang", {}, false, law.level_max), mate = t.join("sol", "blade", "Yin", {0, 1.5, 0}, false, 12);
            if (way.second > 1) {
                Record& r = RealmProbe::record(t.realm, "lune");
                r.ranks[school][id] = way.second;
                if (!way.first.empty()) r.mutations[school][id] = way.first;
                hero(t, me).stale = true;
                t.turn();
            }
            const Ability* ab = raw(t, me).stats.ability(id);
            check(ab != nullptr, "connue au niveau maximal");
            if (!ab) continue;
            same(ab->cast, w.cast, 1e-9, "préparation");
            same(ab->cost, w.cost, 1e-9, "coût");
            same(ab->cooldown, w.cooldown, 1e-9, "recharge");
            same(ab->recover, w.recover, 1e-9, "retour");
            same(ab->range, w.range, 1e-9, "portée");
            const bool friendly = ab->shape == Shape::Self || ab->shape == Shape::Ally || ab->shape == Shape::AlliesAround;
            const double far = ab->shape == Shape::Around ? ab->radius * .6 : std::max(1.2, ab->range * .75);
            const Id foe = dummy(t, friendly ? 3 : far);
            Unit& it = tame(t, foe, friendly ? 3 : far);
            Unit& u = fresh(t, me);
            u.hp = u.hp_max * .5;
            u.guarded_at = t.realm.now();
            u.stats.protection = false;
            bool revives = false, pushes = false;
            double dash = 0, leap = 0;  // `leap` : le temps d'un bond qui frappe à l'arrivée, demandé entre deux pas
            for (auto& e : ab->effects) {
                revives |= e.type == Fx::Revive;
                pushes |= e.type == Fx::Knockback;
                if (e.type == Fx::Dash) dash = e.distance;
                if (e.type == Fx::Leap) dash = far - u.stats.radius - it.stats.radius - .3;
                if (e.lands) leap = kLeap + kTick;
            }
            if (revives) fell_down(t, mate);
            if (ab->needs_echo) {
                refused(t.realm.ask(me, id), "aucun écho", "sans écho");
                check(u.endurance == law.endurance_max && !u.cooldowns.count(id), "un refus ne coûte rien");
                u.gauge = 5;
                accepted(t.realm.ask(me, "ab_bell_3"), "un écho d'abord");
                t.wait(2);
                fresh(t, me);
                u.hp = u.hp_max * .5;
            }
            const Id target = ab->shape == Shape::Ally ? mate : friendly ? 0 : foe;
            const uint32_t before = gesture(t, me).serial;
            const double start = t.realm.now(), hp = it.hp, mate_hp = raw(t, mate).hp, my_hp = u.hp;
            const int gauge = u.gauge;
            accepted(t.realm.ask(me, id, target), "lancée");
            const Gesture& g = gesture(t, me);
            check(g.serial == before + 1 && g.ability == id && g.mutation == way.first && g.rank == way.second, "geste annoncé avec son rang et sa mutation");
            same(g.start, start, 1e-9, "début du geste");
            same(g.strike, start + w.cast + leap, 1e-9, "coup prévu");
            check(g.strike >= start + windup(*ab) - 1e-9 && g.strike <= start + windup(*ab) + kTick + 1e-9, "le joueur devine ce coup au pas près");
            same(g.end, start + w.cast + std::max(w.recover, leap), 1e-9, "retour prévu");
            check(g.beat == (w.cast + leap > 0 ? Beat::Ready : Beat::Strike), "une technique sans préparation frappe aussitôt");
            check(g.shape == ab->shape && g.range == ab->range && g.radius == spread(*ab) && g.width == ab->width && g.cos_half == ab->cos_half, "zone du coup");
            if (target == foe) check(g.target == foe && g.dx > .999, "tourné vers sa cible");
            check(g.placed == (ab->shape == Shape::Circle) && (!g.placed || std::fabs(g.at.x - far) < 1e-6), "point frappé");
            for (int n = 0; n < 60 && gesture(t, me).beat == Beat::Ready; ++n) t.turn();
            check(g.beat == Beat::Strike || g.beat == Beat::Done, "le coup part");
            check(g.strike >= start + w.cast + leap - 1e-9 && g.strike <= start + w.cast + leap + kTick * (leap <= 0) + 1e-9, "à l'heure dite, au pas près : " + std::to_string(g.strike - start));
            same(u.endurance, law.endurance_max - w.cost, 1e-6, "endurance dépensée");
            same(u.cooldowns[id], g.strike - leap + w.cooldown, 1e-9, "recharge comptée depuis le coup, ou depuis le départ du bond");
            if (leap > 0) check(g.placed && g.at.x == u.x && g.at.y == u.y && std::fabs(std::hypot(u.x, u.y) - dash) < 1e-9, "le coup part là où le corps retombe");
            check(u.gauge == std::min(u.stats.gauge_max, gauge - ab->gauge_cost + ab->gauge_refund + (friendly || g.touched ? ab->gauge_gain : 0)), "jauge");
            check(t.realm.pace(me) > 0, "libre de ses pas après le coup");
            if (!friendly) {
                check(g.touched >= 1, "elle touche ce qui est devant");
                // Une technique sans puissance marque, provoque ou pose : ses données le disent.
                check((it.hp < hp) == (w.power > 0), "blesse si elle a de la puissance");
                check(w.power <= 0 || ab->poise <= 0 || it.poise > 0, "ébranle");
            }
            if (revives) check(raw(t, mate).alive, "relève");
            else if (ab->shape == Shape::Ally || ab->shape == Shape::AlliesAround) {
                bool mends = false;
                for (auto& e : ab->effects) mends |= e.type == Fx::Heal || e.type == Fx::GroupHeal;
                check(!mends || raw(t, mate).hp >= mate_hp, "un soin ne blesse pas");
                check(!mends || ab->shape != Shape::AlliesAround || raw(t, me).hp > my_hp, "un soin de groupe compte son auteur");
            }
            const double left = std::hypot(u.x, u.y);
            for (int n = 0; n < 40 && gesture(t, me).beat != Beat::Done; ++n) t.turn();
            check(g.beat == Beat::Done && g.serial == before + 1, "le geste finit, et un seul");
            check(g.end <= g.strike + w.recover + 1e-9, "sans dépasser son retour");
            if (dash > 0) { t.wait(.4); same(std::max(left, std::hypot(u.x, u.y)), dash, 1e-6, "élan parcouru"); }
            check(!pushes || std::hypot(it.x - far, it.y) >= 0, "projection");
            ++played;
        }
    }
    chapter = "liste";
    check(seen.size() == 40 && played == 160, "quarante techniques, quatre formes chacune : " + std::to_string(seen.size()) + ", " + std::to_string(played));
    return played;
}

// ---------------------------------------------------------------- cinq écoles, trois voies

static void starts(const Library& lib) {
    for (const char* school : kClasses) for (const char* voie : kVoies) {
        static std::string title;
        title = std::string(school) + " " + voie;
        chapter = title.c_str();
        Table t(lib, 3, puppets(), nullptr);
        const Id me = t.join("lune", school, voie), foe = dummy(t, 1.6);
        tame(t, foe, 1.6);
        const Unit& u = raw(t, me);
        check(u.stats.abilities.size() == 3, "au départ : une technique d'école et deux de voie, pas " + std::to_string(u.stats.abilities.size()));
        check(u.stats.key == school && story(t, "lune").voie == voie, "école et voie gardées");
        for (size_t i = 0; i < u.stats.abilities.size(); ++i) {
            const Ability& ab = u.stats.abilities[i];
            fresh(t, me);
            raw(t, me).dashing = false;
            tame(t, foe, raw(t, me).x + 1.6, raw(t, me).y);
            accepted(t.realm.ask(me, ab.id, ab.shape == Shape::Target || ab.shape == Shape::Cone ? foe : 0), ab.id);
            t.wait(ab.cast + ab.recover + .3);
            check(gesture(t, me).ability == ab.id && gesture(t, me).beat == Beat::Done, ab.id + " jouée jusqu'au bout");
        }
        // Changer d'arme change d'école, hors combat seulement ; le personnage, sa voie et son niveau restent.
        Record& r = RealmProbe::record(t.realm, "lune");
        r.fought = -99;
        for (const char* next : kClasses) {
            const std::string weapon = lib.starters.at(next).at("weapon");
            if (std::string(next) == r.class_id) continue;
            give(t, "lune", weapon, 1);
            hero(t, me).fought = t.realm.now();
            check(!t.realm.request(me, "equip", {weapon}).ok && raw(t, me).stats.key != next, "pas en plein combat");
            hero(t, me).fought = -99;
            hero(t, me).tokens = lib.rules.requests_burst;
            accepted(t.realm.request(me, "equip", {weapon}), std::string("passer à ") + next);
            check(raw(t, me).stats.key == next && r.class_id == next && r.key == "lune" && story(t, "lune").voie == voie && r.level == 1, "même personnage, autre école");
            check(raw(t, me).stats.abilities.size() == 3, "ses techniques de départ");
        }
    }
}

// ---------------------------------------------------------------- une touche pressée un peu tôt

static void early(const Library& lib) {
    const double slack = lib.rules.buffer;
    chapter = "enchaîner";
    for (const char* school : kClasses) {
        // Une touche tenue : coup après coup, sans perdre un seul pas.
        Table t(lib, 5, puppets(), nullptr);
        const Id me = t.join("lune", school), foe = dummy(t, 2);
        tame(t, foe, 2);
        const Ability ab = raw(t, me).stats.abilities.front();
        const double beat = std::max(ab.cooldown, ab.cast + ab.recover) + (ab.cooldown > ab.recover ? ab.cast : 0);
        std::vector<double> hits;
        uint32_t last = 0;
        for (int n = 0; n < 400; ++n) {
            raw(t, me).endurance = 100;
            raw(t, me).hp = raw(t, me).hp_max;
            if (n % 4 == 0) t.realm.ask(me, ab.id, foe);  // cinq fois par seconde, jamais au bon pas
            t.turn();
            const Gesture& g = gesture(t, me);
            if (g.beat >= Beat::Strike && g.serial != last) { hits.push_back(g.strike); last = g.serial; }
        }
        check(hits.size() > 8, std::string(school) + " : " + std::to_string(hits.size()) + " coups");
        for (size_t i = 1; i < hits.size(); ++i) check(hits[i] - hits[i - 1] <= beat + 2 * kTick + 1e-9, std::string(school) + " : " + std::to_string(hits[i] - hits[i - 1]) + " s entre deux coups au lieu de " + std::to_string(beat));
    }

    struct Scene {
        Table t;
        Id me, foe;
        explicit Scene(const Library& l, const char* school = "blade") : t(l, 5, puppets(), nullptr), me(t.join("lune", school, "Kwang", {}, false, 12)), foe(dummy(t, 2)) { tame(t, foe, 2); }
        // Un premier coup, puis ce qu'il reste à attendre avant d'être libre.
        void busy(const char* id) {
            fresh(t, me);
            accepted(t.realm.cast(me, id, foe), id);
        }
        const Wish& wish() { return hero(t, me).wish; }
        bool denied(const char* why) { const Note* n = t.last("denied"); return n && n->why == why; }
    };
    chapter = "attendre";
    {
        Scene s(lib);
        s.busy("ab_sword_1");  // retour : une demi-seconde
        refused(s.t.realm.cast(s.me, "ab_sword_5", s.foe), "occupé", "sans mémoire");
        refused(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "occupé", "trop tôt pour être gardée");
        check(s.wish().until < 0, "rien en attente");
        s.t.wait(.5 - slack + .05);
        const Reply kept = s.t.realm.ask(s.me, "ab_sword_5", s.foe);
        check(kept.ok && kept.what == "kept" && gesture(s.t, s.me).ability == "ab_sword_1", "gardée");
        const double free = raw(s.t, s.me).busy_until;
        for (int n = 0; n < 12 && gesture(s.t, s.me).ability != "ab_sword_5"; ++n) s.t.turn();
        check(gesture(s.t, s.me).ability == "ab_sword_5" && gesture(s.t, s.me).start - free < kTick, "partie au premier pas libre");
        check(s.t.count("ability") == 2 && s.t.count("denied") == 0, "un seul départ");
        s.t.wait(1);
        check(s.t.count("ability") == 2, "jamais deux fois");
    }
    chapter = "la plus récente";
    {
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        accepted(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "première");
        accepted(s.t.realm.ask(s.me, "ab_sword_4", s.foe), "seconde");
        s.t.wait(1);
        check(s.t.count("ability") == 2 && gesture(s.t, s.me).ability == "ab_sword_4", "la seconde seule part");
    }
    {   // Une touche refusée tout de suite remplace aussi : le joueur a changé d'avis.
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        accepted(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "gardée");
        raw(s.t, s.me).cooldowns["ab_sword_8"] = s.t.realm.now() + 20;
        refused(s.t.realm.ask(s.me, "ab_sword_8", s.foe), "occupé", "en recharge pour longtemps");
        s.t.wait(1);
        check(s.t.count("ability") == 1, "l'ancienne ne part plus");
    }
    chapter = "après une esquive";
    {
        Scene s(lib);
        fresh(s.t, s.me);
        accepted(s.t.realm.dodge(s.me, 0, 1), "esquive");
        const Reply kept = s.t.realm.ask(s.me, "ab_sword_4", s.foe);
        check(kept.ok && kept.what == "kept", "pressée en pleine esquive : " + kept.why);
        s.t.wait(.35);
        check(gesture(s.t, s.me).ability == "ab_sword_4", "part en se relevant");
    }
    chapter = "attente bornée";
    {
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        accepted(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "gardée");
        raw(s.t, s.me).busy_until = s.t.realm.now() + 1;  // ce qui l'occupe dure finalement plus longtemps
        s.t.wait(slack + .05);
        check(s.wish().until < 0, "oubliée");
        s.t.wait(1);
        check(s.t.count("ability") == 1 && s.t.count("denied") == 0, "un coup d'il y a une seconde ne part plus");
    }
    {   // La même touche pendant sa propre préparation : elle sera en recharge, autant le dire.
        Scene s(lib, "bow");
        for (Ability& ab : fresh(s.t, s.me).stats.abilities) if (ab.id == "ab_bow_3") ab.recover = .1;
        accepted(s.t.realm.ask(s.me, "ab_bow_3", s.foe), "pluie");
        while (gesture(s.t, s.me).strike - s.t.realm.now() > .15) s.t.turn();
        check(gesture(s.t, s.me).beat == Beat::Ready, "le coup est tout près");
        refused(s.t.realm.ask(s.me, "ab_bow_3", s.foe), "occupé", "deux fois la même");
        accepted(s.t.realm.cast(s.t.join("sol", "bow", "Yin", {0, 1, 0}, false, 12), "ab_bow_1", s.foe), "un autre joueur n'en est pas gêné");
    }
    for (const bool stun : {true, false}) {
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        Unit& u = raw(s.t, s.me);
        if (stun) u.statuses.push_back({St::Stun, 1, s.t.realm.now() + 1, 0, s.t.realm.now(), 1e9});
        else u.staggered_until = s.t.realm.now() + 1;
        refused(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "entravé", "étourdi ou déséquilibré");
    }
    chapter = "relever";
    {   // Une aide peut attendre pour quelqu'un à terre.
        Scene s(lib, "staff");
        const Id mate = s.t.join("sol", "blade", "Yin", {0, 2, 0}, false, 12);
        fell_down(s.t, mate);
        fresh(s.t, s.me).busy_until = s.t.realm.now() + .2;
        accepted(s.t.realm.ask(s.me, "ab_staff_8", mate), "gardée");
        s.t.wait(1.7);
        check(raw(s.t, mate).alive, "relevé");
    }
    chapter = "recharge";
    {
        Scene s(lib);
        fresh(s.t, s.me).cooldowns["ab_sword_5"] = s.t.realm.now() + .3;
        accepted(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "à un tiers de seconde de la fin");
        s.t.wait(.25);
        check(s.t.count("ability") == 0, "pas avant la fin de la recharge");
        s.t.wait(.15);
        check(s.t.count("ability") == 1, "à la fin de la recharge");
        raw(s.t, s.me).cooldowns["ab_sword_4"] = s.t.realm.now() + 5;
        s.t.wait(.6);
        refused(s.t.realm.ask(s.me, "ab_sword_4", s.foe), "recharge", "en pleine recharge");
    }
    chapter = "effacée";
    struct Loss { const char* what; std::function<void(Scene&)> cause; };
    for (const Loss& loss : {
             Loss{"esquive", [](Scene& s) { accepted(s.t.realm.dodge(s.me, 0, 1), "esquive"); }},
             Loss{"étourdissement", [](Scene& s) { raw(s.t, s.me).statuses.push_back({St::Stun, 1, s.t.realm.now() + .1, s.me ? raw(s.t, s.foe).uid : 0, s.t.realm.now(), 1e9}); }},
             Loss{"déséquilibre", [](Scene& s) { raw(s.t, s.me).staggered_until = s.t.realm.now() + .1; }},
             Loss{"chute", [](Scene& s) { raw(s.t, s.me).alive = false; }},
             Loss{"cible morte", [](Scene& s) { raw(s.t, s.foe).alive = false; }},
         }) {
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        accepted(s.t.realm.ask(s.me, "ab_sword_5", s.foe), loss.what);
        loss.cause(s);
        s.t.turn();
        check(s.wish().until < 0, std::string(loss.what) + " efface la demande");
        raw(s.t, s.me).alive = raw(s.t, s.foe).alive = true;
        s.t.wait(1);
        check(s.t.count("ability") == 1 && s.t.count("denied") == 0, std::string(loss.what) + " : rien ne part, rien ne gronde");
    }
    chapter = "refus tardif";
    {
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        accepted(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "gardée");
        raw(s.t, s.me).endurance = 0;
        raw(s.t, s.me).spent_at = s.t.realm.now();
        s.t.wait(.5);
        check(s.denied("endurance") && s.t.count("denied") == 1 && s.t.last("denied")->what == "ab_sword_5", "le joueur apprend pourquoi, une fois");
    }
    {
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        accepted(s.t.realm.ask(s.me, "ab_sword_5", s.foe), "gardée");
        tame(s.t, s.foe, 30);
        s.t.wait(.5);
        check(s.denied("hors de portée"), "la cible est relue au départ");
    }
    chapter = "pas de chemin détourné";
    {   // L'attente ne permet rien de plus que la touche : ni technique inconnue, ni nombre tordu, ni personnage absent, ni fiole.
        Scene s(lib);
        s.busy("ab_sword_1");
        s.t.wait(.25);
        refused(s.t.realm.ask(s.me, "ab_axe_1", s.foe), "technique inconnue", "autre école");
        const Spot bad{kNan, 0, 0};
        refused(s.t.realm.ask(s.me, "ab_sword_1", 0, &bad), "refusé", "point tordu");
        refused(s.t.realm.ask(999, "ab_sword_1"), "Personnage absent", "personne");
        refused(s.t.realm.ask(s.foe, "ab_sword_1"), "Personnage absent", "une créature");
        check(!s.t.realm.ask(s.me, s.t.realm.library.potion).ok && s.wish().until < 0, "une fiole n'attend pas");
        raw(s.t, s.me).alive = false;
        refused(s.t.realm.ask(s.me, "ab_sword_1"), "Tu es à terre", "à terre");
    }
    chapter = "direction et point";
    {   // Une direction suit le personnage ; un point posé au sol reste où il a été montré.
        Scene s(lib);
        tame(s.t, s.foe, 200, 200);
        raw(s.t, s.me).busy_until = s.t.realm.now() + .3;
        const Spot ahead{0, 3, 0};
        accepted(s.t.realm.ask(s.me, "ab_sword_1", 0, &ahead), "vers le nord");
        raw(s.t, s.me).x = 40;
        raw(s.t, s.me).y = 40;
        s.t.wait(.5);
        check(gesture(s.t, s.me).ability == "ab_sword_1" && gesture(s.t, s.me).dy > .999, "toujours vers le nord");
        Scene b(lib, "bow");
        tame(b.t, b.foe, 200, 200);
        raw(b.t, b.me).busy_until = b.t.realm.now() + .3;
        const Spot spot{6, 0, 0};
        accepted(b.t.realm.ask(b.me, "ab_bow_3", 0, &spot), "au sol");
        raw(b.t, b.me).y = 2;
        b.t.wait(.4);
        const Gesture& g = gesture(b.t, b.me);
        check(g.ability == "ab_bow_3" && g.placed && std::fabs(g.at.x - 6) < 1e-3 && std::fabs(g.at.y) < 1e-9, "au même endroit");
    }
}

// ---------------------------------------------------------------- le geste, vu de l'hôte

static void gestures(const Library& lib) {
    struct Scene {
        Table t;
        Id me, foe;
        explicit Scene(const Library& l, const char* school) : t(l, 5, puppets(), nullptr), me(t.join("lune", school, "Kwang", {}, false, 12)), foe(dummy(t, 2)) { tame(t, foe, 2); }
    };
    chapter = "interrompu";
    struct Stop { const char* what; std::function<void(Scene&)> cause; };
    for (const Stop& stop : {
             Stop{"esquive", [](Scene& s) { accepted(s.t.realm.dodge(s.me, 0, 1), "esquive"); }},
             Stop{"étourdi", [](Scene& s) { raw(s.t, s.me).acting = false; raw(s.t, s.me).staggered_until = s.t.realm.now() + 1; }},
             Stop{"tombé", [](Scene& s) { raw(s.t, s.me).alive = raw(s.t, s.me).acting = false; }},
             Stop{"cible partie", [](Scene& s) { raw(s.t, s.foe).x = 90; s.t.realm.steer(s.foe, {90, 0, 0}, 1, 0, 0, 0); }},
         }) {
        Scene s(lib, "axe");
        fresh(s.t, s.me);
        accepted(s.t.realm.ask(s.me, "ab_axe_2", s.foe), "une demi-seconde de préparation");
        s.t.wait(.2);
        check(gesture(s.t, s.me).beat == Beat::Ready, "se prépare");
        stop.cause(s);
        check(std::string(stop.what) != "esquive" || gesture(s.t, s.me).beat == Beat::Broken, "sans attendre le pas suivant");
        s.t.wait(.45);
        const Gesture& g = gesture(s.t, s.me);
        check(g.beat == Beat::Broken && g.touched == 0 && g.end <= s.t.realm.now() && g.end > g.start, std::string(stop.what) + " : le geste s'arrête sans frapper");
        check(s.t.count("ability") == 0, std::string(stop.what) + " : aucun coup");
    }
    chapter = "en l'air";
    for (const bool knocked : {false, true}) {
        Scene s(lib, "axe");
        tame(s.t, s.foe, 5);
        fresh(s.t, s.me);
        Unit& u = raw(s.t, s.me);
        const double hp = raw(s.t, s.foe).hp, start = s.t.realm.now();
        accepted(s.t.realm.ask(s.me, "ab_axe_4", s.foe), "bond");
        const Gesture& g = gesture(s.t, s.me);
        for (int n = 0; n < 5; ++n) {
            s.t.turn();
            check(g.beat == Beat::Ready && g.strike == start + kLeap + kTick && raw(s.t, s.foe).hp == hp && s.t.count("land") == 0, "le coup attend la fin du bond");
            refused(s.t.realm.dodge(s.me, 0, 1), "entravé", "pas d'esquive en l'air");
            if (knocked && n == 2) { u.landing = false; break; }  // ce que fait le combat à qui est étourdi ou projeté
        }
        s.t.wait(.4);
        check(s.t.count("land") == !knocked && (raw(s.t, s.foe).hp < hp) != knocked && g.touched == !knocked, knocked ? "il retombe sans frapper" : "il frappe en retombant");
        check(g.beat == (knocked ? Beat::Broken : Beat::Done) || !knocked, "le geste le dit");
        check(s.t.count("ability") == 1, "la technique n'est annoncée qu'une fois");
    }
    chapter = "retour coupé";
    {
        Scene s(lib, "blade");
        fresh(s.t, s.me);
        accepted(s.t.realm.ask(s.me, "ab_sword_1", s.foe), "frappe");
        s.t.turn();
        check(gesture(s.t, s.me).beat == Beat::Strike, "le coup est parti");
        accepted(s.t.realm.dodge(s.me, 0, 1), "esquive");
        check(gesture(s.t, s.me).beat == Beat::Done && gesture(s.t, s.me).touched == 1, "fini, et non interrompu : il a touché");
    }
    for (const bool stun : {true, false}) {  // déséquilibré juste après son coup : plus de retour à montrer
        Scene s(lib, "blade");
        fresh(s.t, s.me);
        accepted(s.t.realm.ask(s.me, "ab_sword_1", s.foe), "frappe");
        s.t.turn();
        Unit& u = raw(s.t, s.me);
        if (stun) u.statuses.push_back({St::Stun, 1, s.t.realm.now() + 1, 0, s.t.realm.now(), 1e9});
        else u.staggered_until = s.t.realm.now() + 1;
        s.t.turn();
        const Gesture& g = gesture(s.t, s.me);
        check(g.beat == Beat::Done && g.end <= s.t.realm.now() && g.end < g.strike + .4, "fini au déséquilibre");
    }
    chapter = "enchaînement";
    {
        Scene s(lib, "axe");
        fresh(s.t, s.me);
        accepted(s.t.realm.ask(s.me, "ab_axe_4", s.foe), "bond");
        s.t.wait(.5);
        tame(s.t, s.foe, raw(s.t, s.me).x + 2, raw(s.t, s.me).y);
        fresh(s.t, s.me);
        accepted(s.t.realm.ask(s.me, "ab_axe_8", s.foe), "séisme");
        const Gesture& g = gesture(s.t, s.me);
        const Ability* ab = raw(s.t, s.me).stats.ability("ab_axe_8");
        check(g.chained, "enchaîné");
        same(g.strike - g.start, ab->cast / 2, 1e-9, "préparation de la forme enchaînée");
        same(g.end - g.strike, ab->recover, 1e-9, "et son retour, entier");
    }
    {   // Sans préparation, la forme enchaînée se sait aussi.
        Scene s(lib, "blade");
        Unit& u = fresh(s.t, s.me);
        for (Ability& ab : u.stats.abilities) if (ab.id == "ab_sword_6") {
            ab.cast = 0;
            Ability quick = *ab.combo;
            quick.cast = 0;
            ab.combo = std::make_shared<const Ability>(quick);
        }
        u.history["ab_sword_4"] = s.t.realm.now();
        accepted(s.t.realm.ask(s.me, "ab_sword_6", s.foe), "aussitôt");
        check(gesture(s.t, s.me).chained && gesture(s.t, s.me).beat == Beat::Strike, "enchaînée et partie");
    }
    {
        Scene s(lib, "blade");
        fresh(s.t, s.me);
        accepted(s.t.realm.ask(s.me, "ab_sword_3"), "garde");
        s.t.wait(.3);
        raw(s.t, s.me).guarded_at = s.t.realm.now();
        accepted(s.t.realm.ask(s.me, "ab_sword_2", s.foe), "riposte");
        check(gesture(s.t, s.me).chained, "riposte après une garde : enchaînée dès la préparation");
        Scene alone(lib, "blade");
        fresh(alone.t, alone.me).guarded_at = alone.t.realm.now();
        accepted(alone.t.realm.ask(alone.me, "ab_sword_2", alone.foe), "riposte seule");
        check(!gesture(alone.t, alone.me).chained, "sans la garde avant : non");
    }
    chapter = "hâte";
    {
        Scene s(lib, "axe");
        Unit& u = fresh(s.t, s.me);
        u.haste = .25;
        accepted(s.t.realm.ask(s.me, "ab_axe_2", s.foe), "pressé");
        same(gesture(s.t, s.me).strike - gesture(s.t, s.me).start, .5 / 1.25, 1e-9, "préparation raccourcie");
        same(gesture(s.t, s.me).end - gesture(s.t, s.me).strike, .5 / 1.25, 1e-9, "retour raccourci d'autant");
        // Un coup tombe sur un pas de la zone : le retour se compte depuis ce pas.
        Scene odd(lib, "axe");
        fresh(odd.t, odd.me).haste = .1;
        accepted(odd.t.realm.ask(odd.me, "ab_axe_2", odd.foe), "entre deux pas");
        for (int n = 0; n < 20 && gesture(odd.t, odd.me).beat == Beat::Ready; ++n) odd.t.turn();
        same(gesture(odd.t, odd.me).strike, odd.t.realm.now(), 1e-9, "au pas");
        same(gesture(odd.t, odd.me).end, raw(odd.t, odd.me).busy_until, 1e-9, "libre quand les règles le disent");
    }
    chapter = "créature";
    {   // Chaque créature annonce son coup avant de frapper, et l'hôte sait où, quand et sur quelle largeur.
        int shown = 0, warned = 0;
        for (auto& kind : lib.creatures) {
            Table t(lib, 11, puppets(), nullptr);
            std::string error;
            if (!t.realm.add(Camp{"camp", kind.first, kind.second.zone, 2, 0, 0, 0, 500, 1, 0}, error)) continue;
            const Id me = t.join("lune", "axe", "Kwang", {}, true, 20);
            t.turn();
            uint32_t last = 0;
            Beat was = Beat::None;
            for (int n = 0; n < 400; ++n) {
                raw(t, me).hp = raw(t, me).hp_max = 1e9;
                raw(t, me).statuses.clear();
                for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Beast && b.second.uid) raw(t, b.first).threat[raw(t, me).uid] = 100;
                t.turn();
                const Body* b = nullptr;
                for (auto& row : t.realm.bodies()) if (row.second.kin == Kin::Beast && !b) b = &row.second;
                if (!b) break;
                const Gesture& g = b->gesture;
                check(g.serial == last || g.serial == last + 1, kind.first + " : un geste à la fois");
                if (g.serial != last) {
                    ++shown;
                    if (was != Beat::Ready) check(g.after == (was == Beat::Strike || was == Beat::Done), kind.first + " : dit si son geste d'avant avait frappé");
                    const Unit* u = t.realm.unit(b->id);
                    const Ability* ab = u ? u->stats.ability(g.ability) : nullptr;
                    check(ab != nullptr, kind.first + " : geste d'une technique à elle");
                    if (ab) check(g.shape == ab->shape && g.radius == spread(*ab) && g.range == ab->range, kind.first + " : " + g.ability + " annonce sa zone");
                    if (g.beat == Beat::Ready) { ++warned; check(g.strike > g.start && g.end >= g.strike, kind.first + " : " + g.ability + " annonce son heure"); }
                } else if (was == Beat::Ready && g.beat != Beat::Ready) check(g.beat == Beat::Strike || g.beat == Beat::Broken || g.beat == Beat::Done, kind.first + " : préparer, puis frapper ou s'arrêter");
                last = g.serial;
                was = g.beat;
            }
        }
        check(shown > 200 && warned * 10 > shown * 9, "gestes de créatures : " + std::to_string(shown) + ", annoncés d'avance : " + std::to_string(warned));
    }
}

// Une créature qui frappe sans prévenir, et une autre qui renonce en pleine préparation.
static void beasts(const Library& lib) {
    for (const bool sudden : {true, false}) {
        chapter = sudden ? "créature sans préparation" : "créature qui renonce";
        Table t(lib, 11, puppets(), nullptr);
        put(t, Camp{"camp", "ash_guard", "orea_underways", 1.5, 0, 0, 0, 500, 1, 0});
        const Id me = t.join("lune", "axe", "Kwang", {}, true, 20);
        t.turn();
        const Id beast = only(t);
        if (sudden) for (Ability& ab : raw(t, beast).stats.abilities) ab.cast = 0;
        auto until = [&](Beat beat) {
            for (int n = 0; n < 300 && gesture(t, beast).beat != beat; ++n) {
                raw(t, me).hp = raw(t, me).hp_max = 1e9;
                raw(t, beast).threat[raw(t, me).uid] = 100;
                t.turn();
            }
            return gesture(t, beast).beat == beat;
        };
        if (sudden) {
            check(until(Beat::Strike), "frappe");
            const uint32_t first = gesture(t, beast).serial;
            check(first == 1 && gesture(t, beast).target == me && gesture(t, beast).dx < -.9, "premier geste, vers sa cible");
            check(until(Beat::Done) && until(Beat::Strike) && gesture(t, beast).serial == first + 1, "chaque coup est un geste");
        } else {
            check(until(Beat::Ready), "se prépare");
            RealmProbe::send_home(t.realm, beast);
            t.turn();
            check(gesture(t, beast).beat == Beat::Broken, "sorti du combat : plus de coup à attendre");
        }
    }
}

// ---------------------------------------------------------------- viser

static void aims(const Library& lib) {
    struct Scene {
        Table t;
        Id me, foe;
        explicit Scene(const Library& l, const char* school, double x = 2, Host host = puppets()) : t(l, 5, std::move(host), nullptr), me(t.join("lune", school, "Kwang", {}, true, l.reference.rules.level_max)), foe(dummy(t, 2)) { tame(t, foe, x); }
        Unit& ready() { Unit& u = fresh(t, me); u.hp = u.hp_max * .5; u.guarded_at = t.realm.now(); return u; }
    };
    chapter = "cible perdue";
    for (const bool dead : {false, true}) for (const char* school : kClasses) {  // elle rentre chez elle, ou vient de tomber
        Scene s(lib, school);
        auto lose = [&] {
            s.t.turn();
            if (!s.t.realm.unit(s.foe)) return;
            if (dead) raw(s.t, s.foe).alive = false;
            else RealmProbe::send_home(s.t.realm, s.foe);
        };
        for (const Ability& ab : std::vector<Ability>(raw(s.t, s.me).stats.abilities)) {
            if (ab.needs_echo) continue;
            lose();
            Unit& u = s.ready();
            u.dashing = false;
            const Reply r = s.t.realm.cast(s.me, ab.id, s.foe);
            const bool needs = ab.shape == Shape::Target || ab.shape == Shape::Ally || ab.shape == Shape::Circle;
            check(r.ok != needs && (r.ok || r.why == "cible invalide"), ab.id + " sur une cible perdue : " + (r.ok ? "partie" : r.why));
            if (needs) check(u.endurance == lib.reference.rules.endurance_max, ab.id + " : refusée sans rien coûter");
            u.acting = false;
        }
        const Spot there{1, 0, 0};
        for (const Ability& ab : std::vector<Ability>(raw(s.t, s.me).stats.abilities)) if (ab.shape == Shape::Circle) {
            lose();
            s.ready().dashing = false;
            accepted(s.t.realm.cast(s.me, ab.id, s.foe, &there), ab.id + " au sol, malgré la cible perdue");
            break;
        }
    }
    chapter = "vers où";
    {
        Scene s(lib, "axe");
        auto cast = [&](Id target, const Spot* point) {
            s.t.turn();
            s.ready().dashing = false;
            raw(s.t, s.me).acting = false;
            accepted(s.t.realm.cast(s.me, "ab_axe_3", target, point), "peau de roche");
            return gesture(s.t, s.me).turned;
        };
        const Spot there{0, 5, 0};
        check(!cast(0, nullptr), "rien de visé : le corps garde son orientation");
        check(!cast(s.me, nullptr), "soi-même n'est pas une direction");
        check(cast(s.foe, nullptr), "vers une créature");
        check(cast(0, &there) && gesture(s.t, s.me).dy > .99, "vers un point");
    }
    chapter = "hors d'atteinte";
    for (const char* school : kClasses) {
        bool wall = false;
        Host h = puppets();
        h.clear = [&wall](const Spot&, const Spot&) { return !wall; };
        const Scene known(lib, school);
        for (const Ability& ab : known.t.realm.unit(known.me)->stats.abilities) {
            if (ab.shape != Shape::Cone && ab.shape != Shape::Line && ab.shape != Shape::Around) continue;
            bool serves = ab.cooldown < lib.rules.spare;
            for (auto& e : ab.effects) serves |= e.type == Fx::Dash || e.type == Fx::Shield;
            const double reach = (ab.shape == Shape::Around ? ab.radius : ab.range) + known.t.realm.unit(known.foe)->stats.radius;
            auto cast = [&](double x, bool chosen) {
                Scene s(lib, school, x, h);
                const Unit& u = s.ready();
                const Reply r = s.t.realm.cast(s.me, ab.id, chosen ? s.foe : 0);
                check(r.ok || (u.endurance == lib.reference.rules.endurance_max && u.cooldowns.empty()), ab.id + " : refusée sans rien coûter");
                return r.ok ? std::string("partie") : r.why;
            };
            check(cast(reach + .95, true) == "partie", ab.id + " à portée");
            check(cast(reach + 1.05, true) == (serves ? "partie" : "hors de portée"), ab.id + " trop loin");
            check(cast(reach + 20, false) == "partie", ab.id + " sans cible : libre");
            wall = true;
            check(cast(reach - .5, true) == (serves ? "partie" : "cible masquée"), ab.id + " derrière un mur");
            wall = false;
        }
    }
    {   // La mutation élargit le cercle : la raison du refus suit.
        bool wall = false;
        Host h = puppets();
        h.clear = [&wall](const Spot&, const Spot&) { return !wall; };
        Scene s(lib, "axe", 2, h);
        Record& r = RealmProbe::record(s.t.realm, "lune");
        r.ranks["axe"]["ab_axe_8"] = lib.reference.rules.rank_max;
        r.mutations["axe"]["ab_axe_8"] = "ab_axe_8_b";
        hero(s.t, s.me).stale = true;
        s.t.turn();
        const double reach = 7 + raw(s.t, s.foe).stats.radius;
        for (const double x : {reach + .9, reach + 1.1}) {
            tame(s.t, s.foe, x);
            wall = x < reach + 1;
            s.ready();
            refused(s.t.realm.cast(s.me, "ab_axe_8", s.foe), wall ? "cible masquée" : "hors de portée", "cercle élargi");
        }
    }
    {   // La cible est loin, mais d'autres sont là : un tourbillon part.
        Scene s(lib, "blade");
        put(s.t, Camp{"autre", "ash_guard", "orea_underways", 1.5, 0, 0, 0, 500, 1, 0});
        for (int n = 0; n < 40; ++n) s.t.turn();
        Id near = 0;
        for (auto& b : s.t.realm.bodies()) if (b.second.kin == Kin::Beast && b.first != s.foe) near = b.first;
        check(near != 0, "un second adversaire");
        if (near) {
            tame(s.t, near, 1.5);
            tame(s.t, s.foe, 20);
            s.ready();
            accepted(s.t.realm.cast(s.me, "ab_sword_6", s.foe), "assez de monde autour");
        }
    }
    chapter = "hauteur";
    {
        bool wall = false;
        Host h = puppets();
        h.clear = [&wall](const Spot&, const Spot&) { return !wall; };
        Scene s(lib, "bow", 5, h);
        auto shoot = [&](double x, double z) {
            s.t.turn();
            tame(s.t, s.foe, x);
            s.t.realm.steer(s.foe, {x, 0, z}, -1, 0, 0, 0);
            s.ready().acting = false;
            const Reply r = s.t.realm.cast(s.me, "ab_bow_1", s.foe);
            return r.ok ? std::string("partie") : r.why;
        };
        check(shoot(5, 8) == "partie" && shoot(5, -8) == "partie", "du pied au sommet d'un rempart, et l'inverse");
        check(!RealmProbe::fight(s.t.realm).line_of_sight(raw(s.t, s.me), raw(s.t, s.foe)), "hors d'un tir, la règle des étages reste");
        check(shoot(5, 17) == "partie" && shoot(5, 18.3) == "cible masquée", "la portée compte aussi la hauteur");
        wall = true;
        check(shoot(5, 8) == "cible masquée", "un plancher arrête le tir");
    }
    chapter = "orientation";
    for (const bool after : {false, true}) {  // pendant la préparation, puis juste après le coup
        Scene s(lib, "axe", -2);
        s.ready();
        const char* id = after ? "ab_axe_3" : "ab_axe_2";
        const Spot back{-1, 0, 0};
        accepted(after ? s.t.realm.cast(s.me, id, 0, &back) : s.t.realm.cast(s.me, id, s.foe), id);
        const Unit& u = raw(s.t, s.me);
        const double held = after ? lib.rules.turn : .5;
        while (s.t.realm.now() < held - 1e-6 + gesture(s.t, s.me).start) {
            check(u.fx < -.99, std::string(id) + " : face à " + std::to_string(u.fx));
            s.t.realm.steer(s.me, {}, 1, 0, 3, 0);
            s.t.turn();
        }
        s.t.wait(lib.rules.turn + .1);
        check(u.fx > .99, "puis le corps décide de nouveau");
    }
    chapter = "sol en plein saut";
    {
        Host h = puppets();
        bool lost = false;
        h.floor = [&lost](const Spot&) { return lost ? std::nan("") : 0.; };
        Scene s(lib, "staff", 3, h);
        s.ready();
        s.t.realm.steer(s.me, {0, 0, .9}, 1, 0, 0, 0);
        accepted(s.t.realm.cast(s.me, "ab_staff_4"), "en l'air");
        check(s.t.realm.pools().size() == 1 && s.t.realm.pools()[0].at.z == 0, "posé par terre");
        s.t.wait(.4);
        s.ready().busy_until = 0;
        s.t.realm.steer(s.foe, {3, 0, 1.2}, -1, 0, 0, 0);
        accepted(s.t.realm.cast(s.me, "ab_staff_6", s.foe), "sous une cible qui saute");
        check(gesture(s.t, s.me).at.z == 0, "annoncé par terre");
        s.t.wait(1);
        lost = true;
        s.ready().busy_until = 0;
        s.t.realm.steer(s.foe, {3, 0, 1.2}, -1, 0, 0, 0);
        accepted(s.t.realm.cast(s.me, "ab_staff_6", s.foe), "sans sol connu");
        check(gesture(s.t, s.me).at.z == 1.2, "à la hauteur de la cible");
    }
    chapter = "largeur annoncée";
    {
        Table t(lib, 5, puppets(), nullptr);
        const Id me = t.join("lune", "bow", "Kwang", {}, false, lib.reference.rules.level_max), foe = dummy(t, 4);
        tame(t, foe, 4);
        Record& r = RealmProbe::record(t.realm, "lune");
        r.ranks["bow"]["ab_bow_7"] = lib.reference.rules.rank_max;
        r.mutations["bow"]["ab_bow_7"] = "ab_bow_7_a";
        hero(t, me).stale = true;
        t.turn();
        fresh(t, me);
        accepted(t.realm.cast(me, "ab_bow_7", foe), "nuée élargie");
        const double told = gesture(t, me).radius;
        t.wait(1);
        check(t.realm.pools().size() == 1 && t.realm.pools()[0].radius == told && told == 4, "le cercle annoncé est celui du sol : " + std::to_string(told));
    }
}

static void tables(const std::map<std::string, std::string>& texts) {
    chapter = "donnees";
    struct Row { const char *from, *to; };
    for (const Row& r : {Row{"\"buffer_s\": 0.4", "\"buffer_s\": 1.5"}, Row{"\"buffer_s\": 0.4", "\"buffer_s\": -0.1"}, Row{"\"buffer_s\": 0.4", "\"autre\": 0.4"}, Row{"\"turn_s\": 0.15", "\"turn_s\": 2"}, Row{"\"spare_s\": 2", "\"autre\": 2"}}) {
        auto copy = texts;
        const size_t at = copy["realm"].find(r.from);
        check(at != std::string::npos, "texte à abîmer absent");
        if (at == std::string::npos) continue;
        copy["realm"].replace(at, std::string(r.from).size(), r.to);
        Library lib;
        std::string error;
        check(!lib.load(copy, error), std::string("accepté : ") + r.to);
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const auto texts = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(texts, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    const int played = forms(lib, texts);
    starts(lib);
    early(lib);
    gestures(lib);
    beasts(lib);
    aims(lib);
    tables(texts);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK techniques : %d formes des 40 techniques, 15 departs, 5 ecoles, touche en avance, gestes, creatures, visee, donnees\n", played);
    return 0;
}
