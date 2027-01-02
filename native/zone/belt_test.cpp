// La ceinture : une fiole et un remède par combat, une garde à la fois. Chaque règle de combat.json et de
// tools/estate/belt.py qui vaut hors d'un donjon a ici son essai.
#include <algorithm>

#include "zone/table_test.h"

static const Flask* row(const Library& lib, const std::string& id) {
    for (auto& f : lib.reference.rules.belt) if (f.id == id) return &f;
    return nullptr;
}
// Le calme revient : assez longtemps pour que la zone oublie le combat et que la recharge finisse.
static void calm(Table& t) { t.wait(std::max(t.realm.library.rules.combat, t.realm.library.reference.rules.potion_cooldown) + .2); }
static void fight(Table& t, Id id) { hero(t, id).fought = t.realm.now(); }
// Tient le personnage au combat sans adversaire, le temps voulu.
static void brawl(Table& t, Id id, double seconds) { for (double s = 0; s < seconds; s += 1) { fight(t, id); t.wait(1); } fight(t, id); }

static void ail(Table& t, Id id, St kind, double value = .1) {
    StatusRow s;
    s.kind = kind;
    s.value = value;
    s.until = t.realm.now() + 1000;
    raw(t, id).statuses.push_back(s);
}

static void choice(const Library& lib) {
    chapter = "choisir";
    Table t(lib, 1, {}, nullptr);
    const Id me = t.join("lune");
    const auto belt = [&] { return t.realm.belt(me); };
    check(belt().flask == lib.potion && belt().remedy.empty() && !belt().flask_left && belt().ward.empty(), "au départ : la potion ordinaire, rien d'autre");
    refused(t.realm.request(me, "belt", {"pocket", "sap_balm"}), "Emplacement inconnu", "emplacement inventé");
    refused(t.realm.request(me, "belt", {"flask", "sap_balm"}), "Tu n’en as pas", "une fiole qu'on n'a pas");
    refused(t.realm.request(me, "belt", {"flask", "ash_antidote"}), "Cela ne va pas là", "un remède à la place d'une fiole");
    give(t, "lune", "ash_antidote", 1);
    refused(t.realm.request(me, "belt", {"flask", "ash_antidote"}), "Cela ne va pas là", "même quand on l'a");
    refused(t.realm.request(me, "belt", {"remedy", lib.potion}), "Cela ne va pas là", "la potion à la place d'un remède");
    refused(t.realm.request(me, "belt", {"flask", "weathered_axe"}), "Cela ne va pas là", "une arme");
    refused(t.realm.request(me, "belt", {}), "Demande mal formée", "rien dit");
    accepted(t.realm.request(me, "belt", {"remedy", "ash_antidote"}), "un remède");
    check(belt().remedy == "ash_antidote" && belt().remedies == 1 && belt().remedy_left, "remède à la ceinture");
    give(t, "lune", "sap_balm", 2);
    const uint32_t before = t.realm.record("lune")->revision;
    accepted(t.realm.request(me, "belt", {"flask", "sap_balm"}), "une fiole");
    check(belt().flask == "sap_balm" && belt().flasks == 2 && belt().flask_left && t.realm.record("lune")->revision != before, "fiole à la ceinture, fiche à renvoyer");
    refused(t.realm.potion(me, lib.potion), "pas à la ceinture", "la potion ordinaire a cédé sa place");
    refused(t.realm.potion(me, "keel_plate"), "pas à la ceinture", "un objet quelconque");
    refused(t.realm.potion(me, "\xff\xfe"), "pas à la ceinture", "des octets au hasard");

    fight(t, me);
    refused(t.realm.request(me, "belt", {"flask"}), "Impossible en combat", "changer en plein combat");
    check(belt().flask == "sap_balm", "rien n'a changé");
    calm(t);
    accepted(t.realm.request(me, "belt", {"flask"}), "revenir à l'ordinaire");
    accepted(t.realm.request(me, "belt", {"remedy"}), "ne plus porter de remède");
    check(belt().flask == lib.potion && belt().remedy.empty() && !belt().remedy_left, "ceinture vidée");
    refused(t.realm.potion(me, "ash_antidote"), "pas à la ceinture", "resté dans le sac");
    accepted(t.realm.request(me, "belt", {"flask", lib.potion}), "nommer la potion ordinaire, même sans en avoir");
    refused(t.realm.potion(me), "Tu n’as plus de potion", "et ne pas pouvoir la boire");

    // La fiole choisie s'épuise : l'ordinaire reprend sa place, puis la rend dès qu'on en retrouve une.
    give(t, "lune", lib.potion, 1);
    put(t, thing("coffre", "chest", "orea_refuge", {}));
    accepted(t.realm.request(me, "belt", {"flask", "sap_balm"}), "reprendre le baume");
    accepted(t.realm.request(me, "use", {"coffre"}), "coffre");
    accepted(t.realm.request(me, "deposit", {"sap_balm"}), "tout ranger");
    check(belt().flask == lib.potion && belt().flask_left, "l'ordinaire prend la suite");
    refused(t.realm.potion(me, "sap_balm"), "Tu n’en as plus", "le baume est au coffre");
    accepted(t.realm.request(me, "withdraw", {"sap_balm", "1"}), "en reprendre");
    check(belt().flask == "sap_balm" && belt().flasks == 1, "le choix tenait toujours");

    // Partir garde le choix.
    t.realm.leave(me);
    const Id back = t.join("lune");
    check(t.realm.belt(back).flask == "sap_balm" && t.realm.belt(back).remedy.empty(), "choix gardé d'un passage à l'autre");
    check(t.realm.belt(me).flask.empty() && t.realm.belt(9999).flasks == 0, "personne n'a pas de ceinture");
}

// Ce que le marché annonce avant l'achat, le serveur le tient : fiole, remède et garde demandent leur niveau.
static void grown(const Library& known) {
    chapter = "niveau demandé";
    Library lib = known;
    lib.items.at("ash_antidote").min_level = 3;  // aujourd'hui, seules des fioles demandent plus que le premier niveau
    lib.items.at(lib.belt.wards.begin()->first).min_level = 3;
    std::vector<std::pair<std::string, std::string>> things{{"", lib.belt.wards.begin()->first}};
    for (auto& f : lib.reference.rules.belt) if (lib.items.at(f.id).min_level > 1) things.push_back({f.remedy ? "remedy" : "flask", f.id});
    check(things.size() >= 5, "assez d'objets à niveau");
    for (auto& thing : things) {
        const std::string& item = thing.second;
        const int level = lib.items.at(item).min_level;
        const char* verb = thing.first.empty() ? "drink" : "belt";
        const std::vector<std::string> args = thing.first.empty() ? std::vector<std::string>{item} : std::vector<std::string>{thing.first, item};
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune", "axe", "Kwang", {}, false, level - 1);
        const std::string why = "Il faut le niveau " + std::to_string(level) + " pour s’en servir";
        refused(t.realm.request(me, verb, args), why, item + " qu'on n'a pas");
        give(t, "lune", item.c_str(), 1);
        refused(t.realm.request(me, verb, args), why, item + " trop tôt");
        check(t.bag("lune", item.c_str()) == 1 && t.realm.belt(me).flask == lib.potion && t.realm.belt(me).remedy.empty() && t.realm.belt(me).ward.empty(), item + " : refus sans perte ni effet");
        check(t.realm.raise("lune", level, t.error), t.error);
        t.turn();
        accepted(t.realm.request(me, verb, args), item + " au bon niveau");
    }
}

static void effects(const Library& lib) {
    chapter = "boire";
    const auto able = [&](Table& t, const std::string& item) { return t.join("lune", "axe", "Kwang", {}, false, lib.items.at(item).min_level); };
    for (auto& f : lib.reference.rules.belt) {
        if (f.remedy || lib.belt.dungeon.count(f.id)) continue;
        Table t(lib, 3, {}, nullptr);
        const Id me = able(t, f.id);
        Unit& u = raw(t, me);
        give(t, "lune", f.id, 2);
        accepted(t.realm.request(me, "belt", {"flask", f.id}), f.id);
        const auto kind = f.effects.back().type;
        u.hp = u.hp_max;
        if (kind == Sip::Heal || kind == Sip::Share) {
            const uint32_t before = t.realm.record("lune")->revision;
            t.realm.potion(me);
            check(t.bag("lune", f.id.c_str()) == 2 && t.realm.record("lune")->revision == before && u.potion_ready == 0, f.id + " : rien de bu pour rien");
        }
        u.hp = u.hp_max * .1;
        if (f.effects.front().type == Sip::Cleanse) ail(t, me, St::Rot);
        const double hp = u.hp;
        accepted(t.realm.potion(me), f.id);
        check(t.bag("lune", f.id.c_str()) == 1 && (lib.belt.every.count(f.id) || t.realm.belt(me).flasks == 1), f.id + " : une de moins");
        const auto& g = f.effects.back();
        if (kind == Sip::Heal) same(u.hp, hp + u.hp_max * g.ratio, 1e-6, f.id + ", vitalité");
        if (kind == Sip::Share) same(u.hp, hp + u.hp_max * g.alone, 1e-6, f.id + " seul, vitalité");
        if (kind == Sip::Shield) same(u.shield, u.hp_max * g.ratio, 1e-6, f.id + ", bouclier");
        if (kind == Sip::Status) check(u.has(g.status), f.id + ", état");
        if (kind == Sip::Regen) { t.wait(g.duration + 1); check(u.hp > hp + u.hp_max * g.ratio * .8, f.id + ", soin étalé"); }
        if (f.effects.front().type == Sip::Cleanse) check(!u.has(St::Rot), f.id + ", mal retiré");
        t.turn();
        check(t.count("drink") == 1 && t.last("drink")->what == f.id && t.last("drink")->who == me, f.id + " : annoncée");
    }
    for (auto& f : lib.reference.rules.belt) {
        if (!f.remedy) continue;
        Table t(lib, 3, {}, nullptr);
        const Id me = able(t, f.id);
        Unit& u = raw(t, me);
        give(t, "lune", f.id, 1);
        accepted(t.realm.request(me, "belt", {"remedy", f.id}), f.id);
        refused(t.realm.potion(me, f.id), "rien à soigner", f.id + " sans mal");
        for (St k : {St::Slow, St::Root, St::Bleed, St::Rot, St::Burn, St::Weaken, St::Vulnerable, St::Fracture, St::Stun}) ail(t, me, k);
        accepted(t.realm.potion(me, f.id), f.id);
        const auto& cures = f.effects.front().cures;
        for (auto& s : {St::Slow, St::Root, St::Bleed, St::Rot, St::Burn, St::Weaken, St::Vulnerable, St::Fracture, St::Stun})
            check(u.has(s) != (std::find(cures.begin(), cures.end(), s) != cures.end()), f.id + " : retire ses maux, et eux seuls");
        check(t.bag("lune", f.id.c_str()) == 0 && t.realm.belt(me).remedy.empty(), f.id + " : bu, la ceinture se vide");
        refused(t.realm.potion(me, f.id), "Tu n’en as plus", f.id + " : le dernier était le dernier");
    }
    {   // À deux goulots : la seconde moitié va au plus proche équipier blessé, jamais à travers la zone.
        Table t(lib, 3, {}, nullptr);
        const Id me = able(t, "twin_draught"), near = t.join("ami", "axe", "Kwang", {3, 0, 0}), far = t.join("loin", "axe", "Kwang", {40, 0, 0});
        give(t, "lune", "twin_draught", 1);
        accepted(t.realm.request(me, "belt", {"flask", "twin_draught"}), "deux goulots");
        for (Id id : {me, near, far}) raw(t, id).hp = 10;
        accepted(t.realm.potion(me), "partager");
        const Gulp& g = row(lib, "twin_draught")->effects.front();
        same(raw(t, me).hp, 10 + raw(t, me).hp_max * g.ratio, 1e-6, "pour soi");
        same(raw(t, near).hp, 10 + raw(t, near).hp_max * g.ratio, 1e-6, "pour l'ami");
        check(raw(t, far).hp == 10, "rien pour qui est loin");
    }
}

static void limits(const Library& lib) {
    chapter = "une par combat";
    const double pause = lib.reference.rules.potion_cooldown;
    Table t(lib, 1, {}, nullptr);
    Id me = t.join("lune");
    const auto hurt = [&] { raw(t, me).hp = raw(t, me).hp_max * .2; };
    give(t, "lune", lib.potion, 5);
    give(t, "lune", "mute_water", 5);
    accepted(t.realm.request(me, "belt", {"remedy", "mute_water"}), "remède");
    fight(t, me);
    hurt();
    accepted(t.realm.potion(me), "la première");
    refused(t.realm.potion(me), "recharge", "aussitôt");
    const auto weaken = [&] { ail(t, me, St::Weaken); };
    weaken();
    accepted(t.realm.potion(me, "mute_water"), "le remède n'attend pas la fiole");
    check(!t.realm.belt(me).flask_left && !t.realm.belt(me).remedy_left && t.realm.belt(me).flasks == 4 && t.realm.belt(me).remedies == 4, "bus pour ce combat, encore quatre au sac");
    brawl(t, me, pause + 1);
    hurt();
    weaken();
    refused(t.realm.potion(me), "Une seule fiole par combat", "le combat dure");
    refused(t.realm.potion(me, "mute_water"), "Un seul remède par combat", "pour le remède aussi");
    check(t.bag("lune", lib.potion.c_str()) == 4, "rien de perdu");
    // Partir et revenir ne regarnit rien tant que le combat n'est pas fini.
    t.realm.leave(me);
    me = t.join("lune");
    raw(t, me).hp = 1;
    refused(t.realm.potion(me), "Une seule fiole par combat", "sorti puis revenu");
    t.wait(lib.rules.combat + .1);
    hurt();
    check(t.realm.belt(me).flask_left && t.realm.belt(me).remedy_left, "le calme regarnit");
    accepted(t.realm.potion(me), "au combat suivant");
    // La recharge suit la personne, pour la fiole comme pour le remède.
    weaken();
    accepted(t.realm.potion(me, "mute_water"), "remède");
    const double flask = t.realm.belt(me).flask_ready, remedy = t.realm.belt(me).remedy_ready;
    same(flask, t.realm.now() + pause, 1e-9, "recharge de la fiole");
    same(remedy, t.realm.now() + pause, 1e-9, "recharge du remède");
    t.realm.leave(me);
    me = t.join("lune");
    check(t.realm.belt(me).flask_ready == flask && t.realm.belt(me).remedy_ready == remedy, "recharges gardées");
    t.wait(lib.rules.combat + 1);
    raw(t, me).hp = 1;
    weaken();
    refused(t.realm.potion(me), "recharge", "calme, mais trop tôt");
    refused(t.realm.potion(me, "mute_water"), "recharge", "le remède aussi");
    // À terre, on ne boit rien.
    raw(t, me).alive = false;
    raw(t, me).hp = 0;
    refused(t.realm.potion(me), "Tu es à terre", "à terre");
    refused(t.realm.request(me, "belt", {"flask"}), "Tu es à terre", "à terre, la ceinture");
    refused(t.realm.potion(12345), "Personnage absent", "personne");
}

static void rare(const Library& lib) {
    chapter = "fioles rares";
    Table t(lib, 1, {}, nullptr);
    t.realm.epoch = 1.8e9;
    Id me = t.join("lune", "axe", "Kwang", {}, false, lib.items.at("sela_dose").min_level);
    give(t, "lune", "titan_tear", 3);
    give(t, "lune", lib.potion, 1);
    accepted(t.realm.request(me, "belt", {"flask", "titan_tear"}), "la larme");
    const auto hurt = [&] { raw(t, me).hp = 5; };
    hurt();
    accepted(t.realm.potion(me), "une larme");
    calm(t);
    check(t.realm.belt(me).flask == lib.potion && t.realm.belt(me).flask_left, "l'ordinaire remplace la larme qui se repose");
    refused(t.realm.potion(me, "titan_tear"), "Trop tôt pour en reboire", "deux le même jour");
    t.realm.leave(me);
    me = t.join("lune");
    refused(t.realm.potion(me, "titan_tear"), "Trop tôt pour en reboire", "ni après être sorti");
    const double day = lib.belt.every.at("titan_tear");
    same(day, 86400, 0, "vingt-quatre heures");
    t.realm.epoch += day - t.realm.now() - 1;
    hurt();
    refused(t.realm.potion(me, "titan_tear"), "Trop tôt pour en reboire", "une seconde trop tôt");
    t.wait(2 + lib.reference.rules.potion_cooldown);
    hurt();
    accepted(t.realm.potion(me, "titan_tear"), "le lendemain");
    check(t.bag("lune", "titan_tear") == 1, "deux bues sur trois");

    // Une zone qui redémarre repart de zéro ; la personne, elle, garde l'heure du calendrier.
    t.realm.leave(me);
    Table later(lib, 2, {}, nullptr);
    later.realm.epoch = t.realm.epoch + t.realm.now() + 60;
    Record known = *t.realm.record("lune");
    known.potion_ready = known.remedy_ready = 0;   // ces heures-là sont celles de la première zone
    known.fought = -99;
    RealmProbe::remember(later.realm, "lune", known);
    give(later, "lune", "titan_tear", 1);
    const Id back = later.join("lune");
    raw(later, back).hp = 5;
    refused(later.realm.potion(back, "titan_tear"), "Trop tôt pour en reboire", "une zone redémarrée n'en fait pas boire deux");
    later.realm.epoch += day - 61;
    refused(later.realm.potion(back, "titan_tear"), "Trop tôt pour en reboire", "encore une seconde");
    later.wait(1.1);
    raw(later, back).hp = 5;
    accepted(later.realm.potion(back, "titan_tear"), "vingt-quatre heures après, dans l'autre zone");
    me = t.join("lune");

    // La dose qui relève se garde pour un donjon : on peut la choisir, elle n'est jamais bue ici.
    calm(t);
    give(t, "lune", "sela_dose", 1);
    accepted(t.realm.request(me, "belt", {"flask", "sela_dose"}), "la dose");
    const Id ally = t.join("ami", "axe", "Kwang", {1, 0, 0});
    raw(t, ally).alive = false;
    raw(t, ally).hp = 0;
    refused(t.realm.potion(me, "sela_dose", ally), "À garder pour un donjon", "relever en pleine zone");
    check(t.bag("lune", "sela_dose") == 1 && t.realm.belt(me).flask == lib.potion && !raw(t, ally).alive, "la dose reste au sac");

    // Une cible inventée, ou cachée par un mur, se refuse avant de boire.
    bool wall = false;
    Host h;
    h.clear = [&](const Spot&, const Spot&) { return !wall; };
    Table w(lib, 1, h, nullptr);
    const Id one = w.join("lune"), two = w.join("ami", "axe", "Kwang", {1, 0, 0});
    give(w, "lune", lib.potion, 3);
    raw(w, one).hp = 1;
    refused(w.realm.potion(one, "", 777), "cible invalide", "cible inventée");
    wall = true;
    refused(w.realm.potion(one, "", two), "cible invalide", "derrière un mur");
    wall = false;
    RealmProbe::body(w.realm, two).at.z = 6;
    refused(w.realm.potion(one, "", two), "cible invalide", "un étage plus haut");
    RealmProbe::body(w.realm, two).at.z = 0;
    Table town(lib, 1);
    const Id guest = town.join("lune", "bow", "Kwang", {20, 0, 0});
    give(town, "lune", lib.potion, 1);
    raw(town, guest).hp = 1;
    town.wait(1);
    const Id beast = town.prey(guest);
    check(beast != 0, "une créature debout");
    if (beast) RealmProbe::send_home(town.realm, beast);
    refused(town.realm.potion(guest, "", beast), "cible invalide", "une créature qui a quitté le combat");
    check(town.bag("lune", lib.potion.c_str()) == 1, "rien de bu pour elle");
    check(w.bag("lune", lib.potion.c_str()) == 3 && raw(w, one).hp == 1, "rien de bu");
    wall = true;
    accepted(w.realm.potion(one), "pour soi, un mur ne gêne pas");
}

static void wards(const Library& lib) {
    chapter = "gardes";
    Table t(lib, 1, {}, nullptr);
    t.realm.epoch = 1.8e9;
    Id me = t.join("lune");
    const auto taken = [&](const std::string& a) { auto& m = raw(t, me).stats.affinity_taken; auto it = m.find(a); return it == m.end() ? 1.0 : it->second; };
    const std::string first = lib.belt.wards.begin()->first, second = lib.belt.wards.rbegin()->first;
    const std::string cold = lib.belt.wards.at(first), loud = lib.belt.wards.at(second);
    refused(t.realm.request(me, "drink", {first}), "Tu n’en as pas", "sans l'avoir");
    refused(t.realm.request(me, "drink", {lib.potion}), "Cela ne s’utilise pas ainsi", "une potion n'est pas une garde");
    refused(t.realm.request(me, "drink", {"keel_plate"}), "Cela ne s’utilise pas ainsi", "une matière non plus");
    give(t, "lune", first, 2);
    give(t, "lune", second, 1);
    refused(t.realm.potion(me, first), "pas à la ceinture", "une garde ne se boit pas comme une fiole");
    fight(t, me);
    refused(t.realm.request(me, "drink", {first}), "Impossible en combat", "en combat");
    check(t.bag("lune", first.c_str()) == 2 && taken(cold) == 1 && t.realm.belt(me).ward.empty(), "refus sans perte ni effet");
    calm(t);
    raw(t, me).hp = raw(t, me).hp_max * .5;
    const double hp = raw(t, me).hp;
    accepted(t.realm.request(me, "drink", {first}), "une garde");
    check(t.bag("lune", first.c_str()) == 1 && t.realm.belt(me).ward == cold, "bue et annoncée");
    same(taken(cold), lib.belt.ward_taken, 1e-12, "part des dégâts reçus");
    same(raw(t, me).hp, hp, 1e-9, "elle ne soigne pas");
    same(t.realm.belt(me).ward_until - t.realm.now(), lib.belt.ward_s, 1e-6, "durée");

    // En reboire une ne les ajoute pas : la même se renouvelle, une autre remplace.
    accepted(t.realm.request(me, "drink", {first}), "la même");
    same(taken(cold), lib.belt.ward_taken, 1e-12, "jamais deux fois");
    accepted(t.realm.request(me, "drink", {second}), "une autre");
    check(t.realm.belt(me).ward == loud && taken(cold) == 1 && std::fabs(taken(loud) - lib.belt.ward_taken) < 1e-12, "une seule à la fois");

    // Refusée en plein combat, une autre garde ne touche ni à celle qui court, ni à sa durée, ni au sac.
    give(t, "lune", first, 1);
    give(t, "lune", second, 1);
    const double until = t.realm.belt(me).ward_until, kept = t.realm.record("lune")->ward_until;
    fight(t, me);
    t.wait(1);
    for (const std::string& again : {first, second}) {
        refused(t.realm.request(me, "drink", {again}), "Impossible en combat", "remplacer en combat");
        check(t.realm.belt(me).ward == loud && std::fabs(t.realm.belt(me).ward_until - until) < 1e-3 && t.realm.record("lune")->ward == loud && t.realm.record("lune")->ward_until == kept, "la garde en cours reste, avec sa durée");
        check(t.bag("lune", again.c_str()) == 1, "et l'objet reste au sac");
    }
    t.turn();
    check(taken(cold) == 1 && std::fabs(taken(loud) - lib.belt.ward_taken) < 1e-12, "les dégâts reçus non plus ne changent pas");
    calm(t);

    // Ni la tenue, ni le niveau, ni un aller-retour ne l'effacent.
    accepted(t.realm.request(me, "unequip", {"feet"}), "changer de tenue");
    same(taken(loud), lib.belt.ward_taken, 1e-12, "après la tenue");
    check(t.realm.raise("lune", 2, t.error), t.error);
    t.turn();
    same(taken(loud), lib.belt.ward_taken, 1e-12, "après un niveau");
    t.realm.leave(me);
    me = t.join("lune");
    same(taken(loud), lib.belt.ward_taken, 1e-12, "après un aller-retour");

    // Vingt minutes, pas une de plus, même si un geste est en cours quand elles finissent.
    const double left = t.realm.belt(me).ward_until - t.realm.now();
    t.realm.epoch += left - 1;
    t.turn();
    check(t.realm.belt(me).ward == loud && taken(loud) < 1, "encore une seconde");
    t.wait(1.2);
    check(t.realm.belt(me).ward.empty() && taken(loud) == 1 && t.realm.record("lune")->ward.empty(), "finie");

    // Revenir après la fin : rien n'en reste.
    give(t, "lune", first, 1);
    accepted(t.realm.request(me, "drink", {first}), "une dernière");
    t.realm.leave(me);
    t.realm.epoch += lib.belt.ward_s + 1;
    me = t.join("lune");
    check(taken(cold) == 1 && t.realm.belt(me).ward.empty(), "finie pendant l'absence");
}

// Un vrai coup de la bonne affinité fait bien moins mal, et seulement celui-là.
static void shelter(const Library& lib) {
    chapter = "garde sous les coups";
    std::string beast, affinity;
    for (auto& c : lib.creatures) {
        Stats s;
        std::string error;
        if (!lib.reference.creature(c.first, "base", 0, 1, 1, s, error) || s.abilities.empty()) continue;
        bool one = !s.abilities.front().affinity.empty();
        for (auto& a : s.abilities) one &= a.affinity == s.abilities.front().affinity && a.power > 0;
        if (one) { beast = c.first; affinity = s.abilities.front().affinity; break; }
    }
    check(!beast.empty(), "une créature d'une seule affinité");
    std::string ward, other;
    for (auto& w : lib.belt.wards) (w.second == affinity ? ward : other) = w.first;
    const auto first_blow = [&](const std::string& drink) {
        Table t(lib, 7, {}, nullptr);
        put(t, Camp{"camp", beast, "orea_quay", 0, 0, 0, 0, 999, 1, 0});
        const Id me = t.join("lune", "axe", "Kwang", {30, 0, 0}, false, 20);
        if (!drink.empty()) { give(t, "lune", drink, 1); accepted(t.realm.request(me, "drink", {drink}), drink); }
        t.wait(1);
        const Id foe = only(t);
        raw(t, me).x = 1.5;
        RealmProbe::fight(t.realm).units[0]->hp = raw(t, me).hp_max;
        t.go(me, 1.5, 0);
        t.realm.cast(me, raw(t, me).stats.abilities.front().id, foe);
        for (int i = 0; i < 20 * 60; ++i) {
            raw(t, foe).hp = raw(t, foe).hp_max;
            t.turn();
            if (const Note* n = t.last("damage"); n && n->who == me && n->amount > 0) return n->amount + n->absorbed;
            t.seen.clear();
        }
        check(false, "aucun coup reçu de " + beast);
        return 0.0;
    };
    const double bare = first_blow(""), kept = first_blow(ward), wrong = first_blow(other);
    same(kept / bare, lib.belt.ward_taken, .001, beast + ", " + affinity + ", coup adouci");
    same(wrong / bare, 1, 1e-9, "une autre garde n'y fait rien");
}

static void tables(const std::map<std::string, std::string>& texts) {
    chapter = "données de la ceinture";
    struct Case { const char *table, *from, *to, *says; };
    const Case cases[] = {
        {"realm", "\"flasks_per_fight\": 1", "\"flasks_per_fight\": 0", "incohérent"},
        {"realm", "\"flasks_per_fight\": 1, ", "", "flasks_per_fight"},
        {"combat", "\"id\": \"sap_balm\"", "\"id\": \"sap_balmm\"", "sap_balmm"},
        {"combat", "\"id\": \"sap_balm\"", "\"id\": \"shell_brew\"", "shell_brew"},
        {"combat", "\"slot\": \"flask\", \"effects\": [{\"type\": \"heal\", \"ratio\": 0.3}]", "\"slot\": \"remedy\", \"effects\": [{\"type\": \"heal\", \"ratio\": 0.3}]", "ordinaire"},
        {"combat", "{\"per\": \"person\", \"every_h\": 24}", "{\"per\": \"person\"}", "titan_tear"},
        {"combat", "{\"per\": \"run\"", "{\"per\": \"rune\"", "sela_dose"},
        {"combat", "\"ward_sap\": \"sap\"", "\"ward_sap\": \"sapp\"", "ward_sap"},
        {"combat", "\"ward_sap\": \"sap\"", "\"ward_sapp\": \"sap\"", "ward_sapp"},
        {"combat", "\"minutes\": 20, \"taken\"", "\"taken\"", "ceinture"},
        {"combat", "\"taken\": 0.92", "\"taken\": 1.5", "ceinture"},
        {"combat", "\"taken\": 0.92", "\"taken\": 0", "ceinture"},
        {"combat", "\"remedies_per_encounter\": 1", "\"remedies_per_encounter\": -1", "ceinture"},
    };
    for (auto& c : cases) {
        auto copy = texts;
        const size_t at = copy[c.table].find(c.from);
        check(at != std::string::npos, std::string("texte à abîmer absent : ") + c.from);
        if (at == std::string::npos) continue;
        copy[c.table].replace(at, std::string(c.from).size(), c.to);
        Library lib;
        std::string error;
        check(!lib.load(copy, error) && error.find(c.says) != std::string::npos, std::string(c.to) + " : « " + error + " »");
    }

    // Relue à chaud, la ceinture est celle des nouvelles tables, sans rien de l'ancienne.
    auto fewer = texts;
    Library lib;
    std::string error;
    check(lib.load(texts, error) && lib.load(texts, error), "relire les mêmes tables : " + error);
    const std::string own = "\"ward_sap\": \"sap\"";
    const size_t at = fewer["combat"].find(own), all = lib.belt.wards.size();
    size_t end = fewer["combat"].find_first_of(",}", at + own.size()), from = at;
    if (at != std::string::npos && fewer["combat"][end] == ',') ++end;
    else from = fewer["combat"].rfind(',', at);
    if (at != std::string::npos) fewer["combat"].erase(from, end - from);
    check(lib.load(fewer, error) && lib.belt.wards.size() + 1 == all && !lib.belt.wards.count("ward_sap"), "une garde retirée des tables ne reste pas : " + error);
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const auto texts = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(texts, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    choice(lib);
    grown(lib);
    effects(lib);
    limits(lib);
    rare(lib);
    wards(lib);
    shelter(lib);
    tables(texts);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK ceinture : choix, niveau, effets, une par combat, fioles rares, gardes, donnees\n");
    return 0;
}
