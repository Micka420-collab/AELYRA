#include "guild.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <iterator>

namespace aelyra::ui {

namespace {

constexpr const char* kTabNames[Guild::kTabs][2] = {{"Équipe", "UI/ICO_Groupe"}, {"Membres", "UI/ICO_Banniere"}, {"Trésor", "UI/ICO_Coffre"}, {"Trophées", "UI/ICO_Coupe"}, {"Voix", "UI/ICO_Parole"}};
constexpr const char* kScopes[2] = {"party", "guild"};
constexpr const char* kRankIcons[] = {"UI/ICO_Etoile", "UI/ICO_Blason", "UI/ICO_Losange", "UI/ICO_Cercle"};
constexpr long long kDay = 86400, kNever = 9000000000000000LL, kLost = 15;   // kLost : secondes sans réponse avant d'oublier une demande

// Ce qu'un droit permet, à l'infinitif. Le retrait se dit avec sa limite.
constexpr const char* kRights[][2] = {{"invite", "inviter"}, {"kick", "exclure"}, {"promote", "changer les rangs"}, {"withdraw", ""}, {"build", "bâtir et prendre au coffre"},
    {"decorate", "décorer"}, {"trophies", "choisir les trophées"}, {"pens", "soigner les animaux"}, {"deposit", "déposer"}, {"enter", "entrer dans les domaines"}};

// Raison d'un mouvement dans le grand livre : ce que l'on en lit.
constexpr const char* kReasons[][2] = {{"guild_deposit", "Dépôt"}, {"guild_withdraw", "Retrait"}, {"guild_take", "Pris"}, {"custody", "Frais de garde"},
    {"estate_buy", "Domaine acheté"}, {"estate_upgrade", "Domaine agrandi"}, {"estate_room", "Pièce ajoutée"}, {"estate_sell", "Domaine vendu"}, {"coffer_open", "Coffre ouvert"},
    {"coffer_grow", "Coffre agrandi"}, {"furnish", "Meuble posé"}, {"unfurnish", "Meuble rangé"}, {"animal_product", "Produit des animaux"}, {"mount_equip", "Harnachement rendu"}, {"stud_fee", "Saillie"}};

std::string gold_text(long long n) { return number(n) + "\u00A0or"; }
std::string metres(double m) {
    const long long tenths = std::llround(m * 10);
    return number(tenths / 10) + (tenths % 10 ? "," + std::to_string(tenths % 10) : "") + "\u00A0m";
}
std::string seconds(long long s) { return s < 60 ? number(std::max(0LL, s)) + "\u00A0s" : duration(s); }
std::string time_of(double s) {
    const long long n = static_cast<long long>(s);
    return n < 60 ? number(n) + "\u00A0s" : number(n / 60) + "\u00A0min " + two(int(n % 60)) + "\u00A0s";
}
std::string of(const std::string& name) {                         // « de Taro », « d’Ondine »
    const std::string f = fold(name);
    return (!f.empty() && std::string("aeiou").find(f[0]) != std::string::npos ? "d’" : "de ") + name;
}
std::string series(const std::vector<std::string>& list, const char* last) {   // « a, b et c »
    std::string out;
    for (size_t i = 0; i < list.size(); ++i) out += (i == 0 ? "" : i + 1 == list.size() ? std::string(" ") + last + " " : ", ") + list[i];
    return out;
}
std::string trimmed(const std::string& text) {
    const size_t a = text.find_first_not_of(' '), b = text.find_last_not_of(' ');
    return a == std::string::npos ? "" : text.substr(a, b - a + 1);
}
int letters(const std::string& text) {                            // un accent tapé à part (U+0300 à U+036F) ne compte pas : le serveur le réunit à sa lettre
    int n = 0;
    for (size_t i = 0; i < text.size(); ++i) {
        const unsigned char c = static_cast<unsigned char>(text[i]), d = i + 1 < text.size() ? static_cast<unsigned char>(text[i + 1]) : 0;
        n += (c & 0xC0) != 0x80 && c != 0xCC && !(c == 0xCD && d < 0xB0);
    }
    return n;
}
std::string tag_of(const std::vector<std::string>& request) {     // la demande voyage dans l'étiquette de la question ; « # » attend la quantité
    std::string out;
    for (auto& part : request) out += (out.empty() ? "" : "\n") + part;
    return out;
}

std::vector<std::string> request_of(const std::string& tag) {
    std::vector<std::string> out;
    for (size_t from = 0, to = 0; to != std::string::npos; from = to + 1) { to = tag.find('\n', from); out.push_back(tag.substr(from, to == std::string::npos ? to : to - from)); }
    return out;
}

// Lecture stricte des données d'essai : un nombre hors bornes ou un nom vide fait tout refuser.
struct Reader {
    bool ok = true;
    long long whole(const Json& j, long long low = 0, long long high = kNever) {
        const double v = j.num(-1e18);
        if (!(v >= double(low) && v <= double(high)) || v != std::floor(v)) { ok = false; return 0; }
        return static_cast<long long>(v);
    }
    long long maybe(const Json& j) { return j.kind == Json::Null ? 0 : whole(j); }   // absent : inconnu, le serveur jugera
    int small(const Json& j, int low = 0) { return int(whole(j, low, 1000000)); }
    double real(const Json& j, double low, double high) {
        const double v = j.num(-1e18);
        if (!(v >= low && v <= high)) { ok = false; return 0; }
        return v;
    }
    std::string word(const Json& j) { if (j.str().empty()) ok = false; return j.str(); }
    const Json& list(const Json& j) { if (j.kind != Json::Array) ok = false; return j; }
};

}  // namespace

Guild::Guild(const Catalog& catalog) : Board(catalog) {
    // En traversant un groupe vide, une flèche continue dans la même direction.
    focus_.add({"Ligne", 1, kRows, "", "Nommer", "", "Action"});
    focus_.add({"Proche", 1, kPeople, "Ligne", "Nommer", "Ligne", "Treve"});
    focus_.add({"Nommer", 1, 1, "Proche", "", "", "Partir"});
    focus_.add({"Partir", 1, 1, "Ligne", "", "Nommer", "Action"});
    focus_.add({"Treve", 2, 1, "", "", "Proche", "Reglage"});
    focus_.add({"Reglage", 1, 2, "", "Mode", "Proche", "Fonder"});
    focus_.add({"Mode", 1, kModes, "Reglage", "", "Proche", "Action"});
    focus_.add({"Fonder", 1, 1, "", "", "Proche", "Action"});
    focus_.add({"Caisse", 1, kTills, "", "Demande", "", "Rayon"});
    focus_.add({"Demande", 1, kRequests, "Caisse", "Signer", "", "Case"});
    focus_.add({"Signer", 1, 2, "Demande", "", "", "Objet"});
    focus_.add({"Rayon", 2, 1, "", "Case", "Caisse", "Ecrit"});
    focus_.add({"Case", kCols, kLines, "Rayon", "Objet", "Caisse", "Ecrit"});
    focus_.add({"Objet", 1, 1, "Case", "Banque", "Signer", "Ecrit"});
    focus_.add({"Banque", 1, 1, "Objet", "", "Signer", "Ecrit"});
    focus_.add({"Ecrit", 1, kMoves, "", "", "Case", ""});
    focus_.add({"Action", 1, kActions, "", "", "Mode", ""});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});
    focus_.resize("Onglet", kTabs);
}

// ---------------------------------------------------------------- Données

void Guild::hero(const std::string& id, const std::string& name, const std::string& class_id, int level) {
    me_ = id; my_name_ = name; my_class_ = class_id; level_ = level;
    list_all();
}

void Guild::purse(long long gold, const std::map<std::string, long long>& bag) {
    gold_ = gold;
    bag_.clear();
    for (auto& [id, n] : bag) if (n > 0 && catalog_.items.count(id)) bag_[id] = n;
    list_all();
}

void Guild::guild(const GuildState& state) {
    const bool was = joined();
    guild_ = state;
    placed_.reset();
    list_all();
    if (was != joined()) show(tab_);                             // entrer ou sortir d'une guilde change tout l'onglet
}

bool Guild::feed(const std::string& what, const Json& data) {
    if (data.kind != Json::Object) return false;
    Reader r;
    if (what == "regles") {
        GuildRules g;
        const Json &found = data["fonder"], &voice = data["voix"], &truce = data["treve"];
        for (auto& row : r.list(data["rangs"]).items) {
            Rank k;
            k.id = r.word(row["id"]); k.name = r.word(row["nom"]);
            for (auto& right : r.list(row["droits"]).items) k.rights.insert(right.str());
            k.unlimited = row["par_jour"].kind == Json::Null;
            if (!k.unlimited) k.per_day = r.whole(row["par_jour"]);
            g.ranks.push_back(k);
        }
        g.price = r.whole(found["prix"]); g.seats = r.small(found["places"], 1); g.name_min = r.small(found["min"], 1); g.name_max = r.small(found["max"], 1);
        g.two_keys = r.whole(data["au_dela"]); g.season = r.maybe(data["anciennete"]); g.piles = int(r.maybe(data["piles"])); g.share = r.real(data["part"], 0, 1);
        g.truce_delay = r.small(truce["delai"]); g.truce_text = r.word(truce["texte"]);
        g.voice_level = r.small(voice["niveau"]); g.voice_window = r.small(voice["ecoute"]); g.voice_reports = r.small(voice["signalements"]); g.voice_text = r.word(voice["texte"]);
        for (auto& [id, boss] : data["boss"].fields) g.bosses[id] = r.word(boss);
        if (!r.ok || g.ranks.empty()) return false;
        rules(g);
    } else if (what == "heros") {
        const std::string id = r.word(data["id"]), name = r.word(data["nom"]);
        const int level = r.small(data["niveau"], 1);
        if (!r.ok) return false;
        hero(id, name, data["classe"].str(), level);
    } else if (what == "noms") {
        std::map<std::string, std::string> all;
        for (auto& [id, name] : data.fields) all[id] = r.word(name);
        if (!r.ok) return false;
        names(all);
    } else if (what == "bourse") {
        std::map<std::string, long long> bag;
        const long long gold = r.whole(data["or"]);
        for (auto& [id, n] : data["sac"].fields) { if (!catalog_.items.count(id)) return false; bag[id] = r.whole(n); }
        if (!r.ok) return false;
        purse(gold, bag);
    } else if (what == "guilde") {
        GuildState g;
        if (!data.fields.empty()) {
            g.id = r.word(data["id"]); g.name = r.word(data["nom"]); g.gold = r.whole(data["or"]); g.seats = r.small(data["places"], 1);
            for (auto& m : r.list(data["membres"]).items) {
                GuildMember x;
                x.id = r.word(m["id"]); x.rank = r.word(m["rang"]); x.level = r.small(m["niveau"]); x.since = r.whole(m["depuis"]); x.class_id = m["classe"].str();
                x.online = m["connecte"].kind == Json::Bool ? m["connecte"].truthy() : -1;
                x.signs = r.maybe(m["signe"]); x.twin = m["compte"].truthy();
                if (order(x.rank) < 0) return false;
                g.members.push_back(x);
            }
            for (auto& m : r.list(data["invites"]).items) g.guests.push_back({r.word(m["id"]), r.whole(m["fin"])});
            g.taken_day = r.whole(data["retire"]["jour"]); g.taken = r.whole(data["retire"]["or"]); g.built = r.maybe(data["retire"]["bati"]);
            g.piles_day = r.maybe(data["pris"]["jour"]); g.piles = r.maybe(data["pris"]["piles"]);
            g.watched = r.maybe(data["veille"]); g.coming = r.maybe(data["en_route"]); g.locked = data["verrou"].truthy(); g.opens = r.maybe(data["ouverture"]);
            for (auto& q : r.list(data["demandes"]).items) g.requests.push_back({r.word(q["id"]), r.word(q["qui"]), r.whole(q["or"], 1), r.whole(q["fin"])});
            for (auto& [id, n] : data["coffre"].fields) { if (!catalog_.items.count(id)) return false; g.chest[id] = r.whole(n, 1); }
            for (auto& m : r.list(data["journal"]).items) {
                GuildMove x;
                x.at = r.whole(m["a"]); x.amount = r.whole(m["n"], -kNever); x.who = m["qui"].str(); x.item = m["objet"].str(); x.why = r.word(m["quoi"]); x.with = m["avec"].str();
                if (!x.item.empty() && !catalog_.items.count(x.item)) return false;
                g.moves.push_back(x);
            }
            g.custody = r.whole(data["garde"]);
            if (data["quartier"].kind == Json::Object) { g.quarters = r.word(data["quartier"]["nom"]); g.plinths = r.small(data["quartier"]["socles"], 1); }
            for (auto& v : r.list(data["victoires"]).items) {
                Victory x;
                x.boss = r.word(v["boss"]); x.first = r.whole(v["premiere"]); x.count = r.whole(v["fois"], 1); x.best = r.real(v["meilleur"], 0, 1e7);
                for (auto& who : r.list(v["groupe"]).items) x.party.push_back(r.word(who));
                g.victories.push_back(x);
            }
            for (auto& b : r.list(data["exposes"]).items) g.shown.push_back(r.word(b));
            g.estates = r.small(data["domaines"]); g.animals = r.small(data["animaux"]); g.coffers = r.small(data["coffres"]);
            if (!r.ok || g.members.empty()) return false;
        }
        guild(g);
    } else if (what == "invitations") {
        std::vector<GuildInvite> list;
        for (auto& i : r.list(data["liste"]).items) list.push_back({r.word(i["id"]), r.word(i["nom"]), r.small(i["membres"]), r.small(i["places"]), r.whole(i["fin"])});
        if (!r.ok) return false;
        invites(list);
    } else if (what == "equipe") {
        std::vector<Mate> list;
        for (auto& m : r.list(data["membres"]).items) list.push_back({r.word(m["id"]), r.small(m["niveau"]), m["blesse"].truthy(), m["classe"].str()});
        if (!r.ok) return false;
        team(list);
    } else if (what == "treve") {
        Truce t;
        for (size_t i = 0; i < 2; ++i) t.open[i] = r.whole(data[kScopes[i]]);
        t.fighting_until = r.whole(data["combat"]); t.zone = data["zone"].str(); t.allowed = data["permis"].truthy(); t.shield = r.maybe(data["protege"]);
        if (!r.ok) return false;
        truce(t);
    } else if (what == "voix") {
        VoiceState v;
        v.on = data["active"].truthy(); v.foes = data["adversaires"].truthy(); v.talking = data["parle"].str(); v.silenced_until = r.whole(data["silence"]);
        for (auto& m : r.list(data["modes"]).items) v.modes.push_back({r.word(m["id"]), r.word(m["nom"]), r.real(m["portee"], 0, 1e4), m["permis"].truthy()});
        for (auto& s : r.list(data["autour"]).items) v.speakers.push_back({r.word(s["id"]), s["mode"].str(), r.small(s["niveau"]), r.real(s["force"], 0, 1), r.whole(s["a"])});
        for (auto [set, key] : {std::make_pair(&v.muted, "coupes"), std::make_pair(&v.blocked, "bloques"), std::make_pair(&v.reported, "signales")})
            for (auto& id : r.list(data[key]).items) set->insert(r.word(id));
        if (!r.ok || int(v.modes.size()) > kModes) return false;
        voice(v);
    } else if (what == "portee") {
        voice_mode(data["mode"].str());
    } else if (what == "montrer") {
        if (data["personne"].kind == Json::String) return show_person(data["personne"].str());
        const int to = r.small(data["onglet"]);
        if (!r.ok || to >= kTabs) return false;
        show(to);
    } else return false;
    refresh();
    return true;
}

void Guild::answered(const Demand& sent, bool ok, const std::string& reason) {
    // Un champ n'est vidé que s'il porte encore le nom envoyé : la personne a pu commencer le suivant.
    if (ok && sent.verb == "guild.invite" && !sent.args.empty() && sent.args[0] == "c:" + trimmed(typed_)) typed_.clear();
    if (ok && sent.verb == "guild.create" && !sent.args.empty() && sent.args[0] == trimmed(found_name_)) found_name_.clear();
    if (ok && sent.verb == "guild.exhibit") placed_ = sent.args;
    Board::answered(sent, ok, reason);
}

// ---------------------------------------------------------------- Qui et quoi

std::string Guild::name(const std::string& id) const {
    if (!id.empty() && id == me_) return my_name_;
    auto it = names_.find(id);
    return it != names_.end() ? it->second : id.compare(0, 2, "c:") == 0 ? id.substr(2) : id;
}

const GuildMember* Guild::member(const std::string& id) const {
    for (auto& m : guild_.members) if (m.id == id) return &m;
    return nullptr;
}
const Victory* Guild::victory(const std::string& boss) const {
    for (auto& v : guild_.victories) if (v.boss == boss) return &v;
    return nullptr;
}
const Speaker* Guild::speaker(const std::string& id) const {
    for (auto& s : voice_.speakers) if (s.id == id) return &s;
    return nullptr;
}
int Guild::order(const std::string& id) const {
    for (size_t i = 0; i < rules_.ranks.size(); ++i) if (rules_.ranks[i].id == id) return int(i);
    return -1;
}
const Rank& Guild::rank(const std::string& id) const {
    static const Rank none;
    const int i = order(id);
    return i < 0 ? none : rules_.ranks[size_t(i)];
}
const Rank& Guild::mine() const {
    const GuildMember* m = member(me_);
    return rank(m ? m->rank : "");
}
int Guild::plinth(const std::string& boss) const {
    const auto it = std::find(guild_.shown.begin(), guild_.shown.end(), boss);
    return it == guild_.shown.end() ? -1 : int(it - guild_.shown.begin());
}
const Demand* Guild::pending(const std::string& verb) const {
    const Demand* last = waiting(verb);
    return last && std::llabs(now_ - last->at) < kLost ? last : nullptr;
}
const std::vector<std::string>& Guild::wanted() const {
    const Demand* last = pending("guild.exhibit");
    return last ? last->args : placed_ ? *placed_ : guild_.shown;
}

std::string Guild::need(const char* right) const {
    if (mine().rights.count(right)) return "";
    std::string least;                                            // les rangs vont du plus haut au plus bas
    for (auto& r : rules_.ranks) if (r.rights.count(right)) least = r.name;
    return "Il faut être " + least;
}

std::vector<std::string> Guild::signers(const std::string& who, bool later) const {
    // Guilds.signers : l'une des deux personnes a un rang sans limite, et qui signe tient son rang depuis assez longtemps.
    const GuildMember* by = member(who);
    const Rank& own = rank(by ? by->rank : "");
    const bool free = own.rights.count("withdraw") && own.unlimited;
    auto me = [&](const GuildMember& m) { return m.id == me_ || m.twin; };
    std::vector<const GuildMember*> out;
    for (auto& m : guild_.members) {
        const Rank& r = rank(m.rank);
        if (m.id != who && !(by && me(m) && me(*by)) && r.rights.count("withdraw") && (free || r.unlimited) && (m.signs > now_) == later) out.push_back(&m);
    }
    if (later) std::stable_sort(out.begin(), out.end(), [](const GuildMember* a, const GuildMember* b) { return a->signs < b->signs; });
    std::vector<std::string> ids;
    for (auto* m : out) ids.push_back(m->id);
    return ids;
}

long long Guild::drawable() const {                               // Guilds.withdraw et Guilds.spend
    const GuildMember* m = member(me_);
    const Rank& r = mine();
    if (!m || !r.rights.count("withdraw") || locked()) return 0;
    long long most = guild_.gold;
    if (!r.unlimited) most = std::min(most, r.per_day - spent());
    if (now_ < std::max(guild_.watched, m->signs) || !signers(me_).empty()) most = std::min(most, rules_.two_keys - drawn());
    return std::max(0LL, most);
}

long long Guild::piles_left() const {
    if (mine().rights.count("promote") || !rules_.piles) return -1;
    return std::max(0LL, rules_.piles - (guild_.piles_day == now_ / kDay ? guild_.piles : 0));
}

long long Guild::takeable(const std::string& id) const {          // Guilds.take
    const auto it = guild_.chest.find(id);
    if (it == guild_.chest.end() || !mine().rights.count("build") || locked()) return 0;
    const long long left = piles_left();
    return left < 0 ? it->second : std::min(it->second, left * std::max(1, catalog_.item(id).stack));
}

std::string Guild::when(long long at) const {                     // arrondi à l'heure suivante : à l'heure dite, c'est vraiment possible
    const long long hour = (at + 3599) / 3600, days = hour / 24 - now_ / kDay;
    return (days <= 0 ? "aujourd’hui" : days == 1 ? "demain" : days == 2 ? "après-demain" : "dans " + number(days) + "\u00A0jours") + " vers " + number(hour % 24) + "\u00A0h";
}

std::string Guild::accord(const std::string& who) const {
    std::vector<std::string> now, next = signers(who, true);
    for (auto& id : signers(who)) now.push_back(name(id));
    const size_t few = next.empty() ? 3 : 2, more = now.size() > few ? now.size() - few : 0;
    if (more) { now.resize(few); now.push_back(plural(static_cast<long long>(more), "autre personne", "autres personnes")); }
    const std::string first = next.empty() ? "" : when(member(next[0])->signs) + ".";
    if (now.empty()) return next.empty() ? "Personne d’autre ne peut signer pour l’instant." : name(next[0]) + " pourra signer " + first;
    return series(now, "ou") + (now.size() > 1 ? " peuvent signer" : " peut signer") + (next.empty() ? "." : " maintenant, " + name(next[0]) + " " + first);
}

std::string Guild::bounds() const {
    const GuildMember* m = member(me_);
    const Rank& r = mine();
    const long long most = drawable(), free = std::max(guild_.watched, m ? m->signs : 0);
    if (most == guild_.gold) return "L’or ira dans ta bourse.";
    if (!r.unlimited && most == r.per_day - spent())
        return "Ton rang sort " + gold_text(r.per_day) + " par jour, retraits et travaux compris." + (spent() ? " Il t’en reste " + gold_text(most) + "." : "");
    if (!signers(me_).empty()) return "Sans signature, " + gold_text(rules_.two_keys) + " par jour au plus." + (drawn() ? " Il t’en reste " + gold_text(most) + "." : "");
    return (now_ < guild_.watched ? "Une personne qui signait vient de partir. " : "Ton rang est récent. ") + std::string("Plus de ") + gold_text(rules_.two_keys) + " par jour : possible " + when(free) + ".";
}

std::string Guild::rights(const Rank& r, const std::string& lead) const {
    std::vector<std::string> list, barred;
    std::string draws;
    for (auto& [id, what] : kRights) {
        if (!r.rights.count(id)) { barred.push_back(what); continue; }
        if (!*what) draws = r.unlimited ? "retirer l’or sans limite" : "retirer " + gold_text(r.per_day) + " par jour";
        list.push_back(*what ? what : draws);
    }
    if (lead.empty()) return "Droits du rang " + r.name + " : " + series(list, "et") + ".";
    if (!draws.empty() && barred.empty()) list = {"tout faire", draws};
    else if (!draws.empty() && barred.size() == 1) list = {draws, "tout faire, sauf " + barred[0]};
    return lead + series(list, "et") + ".";
}

std::string Guild::ago(long long at) const { return now_ <= at ? "à l’instant" : "il y a " + (now_ - at < 60 ? seconds(now_ - at) : duration(now_ - at)); }
std::string Guild::left(long long until) const { return "encore " + duration(until - now_); }

// ---------------------------------------------------------------- Listes

const std::string& Guild::at(const std::string& zone, const std::vector<std::string>& rows) const {
    static const std::string none;
    const int i = focus_.zone(zone).at;
    return i >= 0 && i < int(rows.size()) ? rows[size_t(i)] : none;
}

void Guild::keep(const std::string& zone, std::vector<std::string>& rows, std::vector<std::string> next) {
    const std::string was = at(zone, rows), focus = focus_.current();
    rows.swap(next);
    focus_.resize(zone, int(rows.size()));
    const auto it = std::find(rows.begin(), rows.end(), was);
    if (was.empty() || it == rows.end() || int(it - rows.begin()) == focus_.zone(zone).at) return;
    focus_.go(zone, int(it - rows.begin()));                      // ce qu'on lisait garde le choix, même si la liste a bougé
    focus_.go(focus);
}

std::vector<std::string> Guild::people() const {
    std::vector<std::string> out;
    if (tab_ == Team) {
        for (auto& m : mates_) if (m.id == me_) out.push_back(m.id);
        for (auto& m : mates_) if (m.id != me_) out.push_back(m.id);
    } else if (tab_ == Voices) {
        std::vector<const Speaker*> heard;
        for (auto& s : voice_.speakers) heard.push_back(&s);
        std::stable_sort(heard.begin(), heard.end(), [](const Speaker* a, const Speaker* b) { return a->gain != b->gain ? a->gain > b->gain : a->heard > b->heard; });
        for (auto* s : heard) if (recent(s) || s->gain > 0) out.push_back(s->id);
        auto add = [&](const std::string& id) { if (!id.empty() && std::find(out.begin(), out.end(), id) == out.end()) out.push_back(id); };
        if (voice_.on || focus_.on("Action")) add(at("Proche", people_));   // la fiche ouverte reste à la même personne, même si elle se tait
        add(sought_);
        for (auto& id : voice_.blocked) add(id);
        for (auto& id : voice_.muted) add(id);
    } else for (auto& o : offers_) if (o.until >= now_) out.push_back(o.id);
    return out;
}

void Guild::list_all() {
    std::vector<std::string> rows, asks, shelf;
    if (joined() && tab_ == Members) {
        std::vector<const GuildMember*> all;
        for (auto& m : guild_.members) all.push_back(&m);
        std::stable_sort(all.begin(), all.end(), [&](const GuildMember* a, const GuildMember* b) {
            const int x = order(a->rank), y = order(b->rank);
            return x != y ? x < y : fold(name(a->id)) < fold(name(b->id));
        });
        for (auto* m : all) rows.push_back(m->id);
        for (auto& g : guild_.guests) if (g.until >= now_) rows.push_back(g.id);
    } else if (joined() && tab_ == Trophies) {
        rows = guild_.shown;                                      // d'abord les socles, dans leur ordre
        for (auto& v : guild_.victories) if (plinth(v.boss) < 0) rows.push_back(v.boss);
        rows.erase(std::remove_if(rows.begin(), rows.end(), [&](const std::string& b) { return !victory(b); }), rows.end());
    } else if (joined() && tab_ == Treasury) {
        for (auto& q : guild_.requests) if (q.until >= now_) asks.push_back(q.id);
        for (auto& [id, n] : from_bag_ ? bag_ : guild_.chest) if (n > 0) shelf.push_back(id);
        std::stable_sort(shelf.begin(), shelf.end(), [&](const std::string& a, const std::string& b) {
            const ItemInfo &x = catalog_.item(a), &y = catalog_.item(b);
            return x.tradable != y.tradable ? x.tradable : fold(x.name) < fold(y.name);
        });
    }
    keep("Ligne", rows_, rows);
    keep("Demande", asks_, asks);
    keep("Case", shelf_, shelf);
    keep("Proche", people_, list_of_people() ? people() : std::vector<std::string>());
}

std::string Guild::chosen() const { return table() ? at("Ligne", rows_) : list_of_people() ? at("Proche", people_) : ""; }

const GuildRequest* Guild::request() const {
    const std::string& id = at("Demande", asks_);
    for (auto& q : guild_.requests) if (q.id == id) return &q;
    return nullptr;
}
std::string Guild::shelf_item() const { return at("Case", shelf_); }

void Guild::show(int to) {
    const bool turned = to != tab_;
    tab_ = (to + kTabs) % kTabs;
    if (turned && tab_ != Voices) sought_.clear();
    if (turned) { typed_.clear(); people_.clear(); }
    list_all();
    settle();
    static const std::vector<const char*> first[kTabs] = {{"Proche", "Treve"}, {"Ligne", "Proche", "Fonder"}, {"Caisse", "Proche", "Fonder"}, {"Ligne", "Proche", "Fonder"}, {"Proche", "Reglage"}};
    for (const char* zone : first[tab_]) if (focus_.go(zone, 0)) break;
}

bool Guild::show_person(const std::string& id) {
    if (id.empty() || id == me_) return false;
    if (!member(id)) return seek(id);
    show(Members);
    focus_.go("Ligne", int(std::find(rows_.begin(), rows_.end(), id) - rows_.begin()));
    refresh();
    return true;
}

bool Guild::seek(const std::string& id) {
    if (id.empty() || id == me_) return false;
    show(Voices);
    sought_ = id;
    typed_.clear();
    list_all();
    focus_.go("Proche", int(std::find(people_.begin(), people_.end(), id) - people_.begin()));
    refresh();
    return true;
}

// ---------------------------------------------------------------- Ce que chaque bouton peut faire
// Une raison donnée ici évite une demande perdue. Le serveur refait toujours la vérification.

bool Guild::shut(Deed& d) const {
    if (d.why.empty() && locked()) {
        d.why = "Ton compte est verrouillé";
        d.full = d.why + (guild_.opens ? " : il s’ouvre " + when(guild_.opens) + "." : ". Son verrou s’ouvre à la banque.");
    }
    return !d.why.empty();
}

Guild::Deed Guild::till(int i) const {
    const std::string barred = need(i ? "withdraw" : "deposit");
    if (i == 0) return {"Déposer", !barred.empty() ? barred : gold_ <= 0 ? "Ta bourse est vide" : ""};
    Deed d{i == 1 ? "Retirer" : "Demander", barred};
    if (shut(d)) return d;
    const Rank& r = mine();
    const GuildMember* m = member(me_);
    const bool alone = signers(me_).empty();
    const std::string age = "Ton rang est trop récent pour une telle somme";
    if (i == 1 && drawable() <= 0) {
        const long long free = std::max(guild_.watched, m ? m->signs : 0);
        const std::string reached = "Limite du jour atteinte";
        if (!r.unlimited && spent() >= r.per_day) return {d.text, reached, true, "Limite de retrait du jour atteinte : " + gold_text(r.per_day) + ", retraits et travaux compris. Elle repart à minuit."};
        if (drawn() < rules_.two_keys || (alone && now_ >= free)) return {d.text, "Le trésor est vide"};
        if (!alone) return {d.text, reached, true, "Demande l’accord d’une deuxième personne : sans elle, " + gold_text(rules_.two_keys) + " par jour au plus."};
        return {d.text, reached, true,
                (now_ < guild_.watched ? "Une personne qui signait vient de partir : au-delà de cette somme, attends trois jours" : age) + ". Ce sera possible " + when(free) + "."};
    }
    if (i == 1) return d;
    const std::vector<std::string> next = signers(me_, true);
    const bool asked = std::any_of(guild_.requests.begin(), guild_.requests.end(), [&](const GuildRequest& q) { return q.who == me_ && q.until >= now_; });
    if (guild_.gold <= 0) d.why = "Le trésor est vide";
    else if (m && m->signs > now_) { d.why = "Ton rang signera " + when(m->signs); d.full = age + ". Tu pourras demander et signer " + when(m->signs) + "."; }
    else if (alone) {
        d.why = next.empty() ? "Personne d’autre ne peut signer" : "Accord possible " + when(member(next[0])->signs);
        d.full = "Personne d’autre ne peut signer pour l’instant." + (next.empty() ? "" : " " + accord(me_));
    } else if (asked) d.why = "Tu as déjà une demande en attente";
    return d;
}

Guild::Deed Guild::sign(int i) const {
    const GuildRequest* q = request();
    if (!q) return {"", "", false};
    const bool own = q->who == me_;
    Deed d{i == 0 ? "Signer" : own ? "Annuler" : "Refuser", need("withdraw")};
    if (i || shut(d)) return d;
    const GuildMember *by = member(q->who), *m = member(me_);
    const std::vector<std::string> now = signers(q->who), later = signers(q->who, true);
    auto in = [&](const std::vector<std::string>& list) { return std::find(list.begin(), list.end(), me_) != list.end(); };
    if (own) { d.why = "Une autre personne doit signer"; d.full = "Il faut l’accord d’une autre personne. " + accord(me_); }
    else if (!by || !rank(by->rank).rights.count("withdraw") || by->signs > now_) d.why = "Cette personne n’a plus ce droit";
    else if (by->twin) d.why = "Il faut l’accord d’une autre personne";
    else if (in(later)) { d.why = "Ton rang signera " + when(m->signs); d.full = "Ton rang est récent : tu pourras signer " + when(m->signs) + "."; }
    else if (!in(now)) {
        std::vector<std::string> free;
        for (auto& r : rules_.ranks) if (r.unlimited && r.rights.count("withdraw")) free.push_back(r.name);
        d.why = "Il faut un rang sans limite : " + series(free, "ou");
    } else if (guild_.gold < q->gold) d.why = "Il manque " + gold_text(q->gold - guild_.gold) + " au trésor";
    return d;
}

Guild::Deed Guild::nearest() const { return tab_ == Voices ? Deed{"Trouver", "", true} : Deed{"Inviter", need("invite"), true}; }

Guild::Deed Guild::leaving() const {
    const GuildMember* m = member(me_);
    if (guild_.members.size() == 1 && mine().rights.count("promote")) {
        if (now_ < guild_.watched) return {"Dissoudre", "Possible " + when(guild_.watched), true, "Une personne qui signait vient de partir : attends trois jours. Ce sera possible " + when(guild_.watched) + "."};
        return {"Dissoudre", guild_.coming ? "L’or d’une vente est encore en route" : guild_.estates ? "Vends d’abord les domaines de la guilde" : guild_.animals ? "Il reste des animaux de guilde"
                             : guild_.coffers ? "Vide puis ferme d’abord les coffres" : ""};
    }
    return {"Quitter", m && m->rank == "founder" ? "Transmets d’abord la guilde" : "", true};
}

Guild::Deed Guild::shelf() const {
    const std::string id = shelf_item();
    if (id.empty()) return {"", "", false};
    if (!from_bag_) {
        Deed d{"Prendre", need("build")};
        if (!shut(d) && !takeable(id)) { d.why = "Tu as assez pris dans ce coffre aujourd’hui"; d.full = d.why + " : " + plural(rules_.piles, "pile", "piles") + " par jour. Tu pourras en reprendre à minuit."; }
        return d;
    }
    return {"Déposer", !catalog_.item(id).tradable ? "Cet objet est lié à toi" : need("deposit"), true};
}

Guild::Deed Guild::founding() const {
    const int n = letters(trimmed(found_name_));
    return {"Fonder", gold_ < rules_.price ? "Il te manque " + gold_text(rules_.price - gold_)
                      : n && (n < rules_.name_min || n > rules_.name_max) ? "Le nom compte de " + number(rules_.name_min) + " à " + number(rules_.name_max) + " lettres" : "", true};
}

Guild::Deed Guild::deed(int i) const {
    const Deed none{"", "", false};
    const std::string id = chosen();
    if (id.empty() || tab_ == Team) return none;
    if (tab_ == Voices) {
        const Speaker* s = speaker(id);
        if (i == 0) return {voice_.muted.count(id) ? "Rétablir" : "Couper", "", true};
        if (i == 1) return {voice_.blocked.count(id) ? "Débloquer" : "Bloquer", "", true};
        if (i == 2) return {"Signaler", !recent(s) ? "Voix pas entendue depuis " + duration(rules_.voice_window) : voice_.reported.count(id) ? "Tu l’as déjà signalée"
                                        : int(voice_.reported.size()) >= rules_.voice_reports ? "Trop de signalements aujourd’hui" : "", true};
        return none;
    }
    if (!joined()) {
        const auto o = std::find_if(offers_.begin(), offers_.end(), [&](const GuildInvite& x) { return x.id == id; });
        return i || o == offers_.end() ? none : Deed{"Rejoindre", o->members >= o->seats ? "La guilde est complète" : "", true};
    }
    if (tab_ == Trophies) {
        const int place = plinth(id);
        std::string why = need("trophies");
        if (why.empty() && !guild_.plinths) why = "Il faut un quartier général";
        if (i == 0) return {place < 0 ? "Exposer" : "Ranger", !why.empty() || place >= 0 || int(wanted().size()) < guild_.plinths ? why : "Tous les socles sont pris", true};
        return i == 1 && place >= 0 ? Deed{"Avancer", !why.empty() ? why : place == 0 ? "Déjà sur le premier socle" : "", true} : none;
    }
    const GuildMember* m = member(id);
    if (!m || id == me_) return none;
    const int own = order(mine().id), is = order(m->rank), last = int(rules_.ranks.size()) - 1;
    const std::string barred = need("promote");
    if (i == 0) return {"Promouvoir", !barred.empty() ? barred : is <= 1 ? "Rien au-dessus, sauf transmettre la guilde" : "", true};
    if (i == 1) return {"Rétrograder", !barred.empty() ? barred : is >= last ? rules_.ranks[size_t(last)].name + " est le premier rang" : "", true};
    if (i == 2) { const std::string why = need("kick"); return {"Exclure", !why.empty() ? why : is <= own ? "Tu ne peux exclure qu’un rang inférieur" : "", true}; }
    return i == 3 ? Deed{"Transmettre", barred, true} : none;
}

// ---------------------------------------------------------------- Gestes

bool Guild::refuse(const std::string& why) { notice_ = why; cue("Refuser"); return true; }

void Guild::question(const std::string& title, const std::string& text, const std::string& yes, std::vector<std::string> request, bool danger, long long high, long long value) {
    Dialog d;
    d.tag = tag_of(request); d.title = title; d.text = text; d.yes = yes; d.danger = danger;
    if (high > 0) { d.low = 1; d.high = high; d.value = value; }
    confirm(d);
}

void Guild::confirmed(const std::string& tag, long long value) {
    std::vector<std::string> parts = request_of(tag);
    for (auto& part : parts) if (part == "#") part = std::to_string(value);
    const std::string done = parts[0] == "guild.ask" ? "Ta demande attend une signature." : parts[0] == "voice.report" ? "Ton signalement est transmis." : "";
    ask_once(parts[0], {parts.begin() + 1, parts.end()}, done);
}

std::string Guild::consequence(const std::string& who, const std::string& to) const {   // ce qu'un changement de rang fait aux signatures
    const GuildMember* m = member(who);
    if (!m || !rules_.season) return "";
    const bool had = rank(m->rank).rights.count("withdraw"), has = rank(to).rights.count("withdraw");
    if (!had && has) return "Sa signature comptera " + when(now_ + rules_.season) + ".";
    if (!had || has || !mine().unlimited || signers(me_) != std::vector<std::string>{who}) return "";
    return "Plus personne d’autre ne signera : pas plus de " + gold_text(rules_.two_keys) + " par jour pendant " + plural(rules_.season / kDay, "jour", "jours") + ".";
}

std::string Guild::dialog_note(const std::string& tag, long long value) {
    const std::vector<std::string> parts = request_of(tag);
    const std::string& verb = parts[0];
    if (verb == "guild.take" && piles_left() >= 0) {
        const long long stack = std::max(1, catalog_.item(parts[1]).stack);
        return plural((value + stack - 1) / stack, "pile", "piles") + " sur les " + number(piles_left()) + " encore permises aujourd’hui.";
    }
    if (verb == "guild.promote" || verb == "guild.kick") return consequence(parts[1], parts.size() > 2 ? parts[2] : "");
    if (verb == "guild.deposit_gold") return "Il te restera " + gold_text(gold_ - value) + ".";
    return verb == "guild.withdraw" || verb == "guild.ask" ? "Il restera " + gold_text(guild_.gold - value) + " au trésor." : "";
}

void Guild::set_rank(const std::string& who, const Rank& to) {
    const bool up = order(to.id) < order(member(who)->rank);
    question(name(who) + (up ? " passe " : " redescend ") + to.name + "\u00A0?", rights(to), up ? "Promouvoir" : "Rétrograder", {"guild.promote", who, to.id});
}

bool Guild::exhibit(const std::string& boss, int step) {
    // La demande porte toute la liste : un second geste part de celle déjà demandée. Le bouton montre encore l'état du serveur,
    // et le répéter avant la réponse ne doit pas défaire le premier geste.
    std::vector<std::string> list = wanted();
    const auto it = std::find(list.begin(), list.end(), boss);
    const bool there = it != list.end();
    if (step ? !there || it == list.begin() : there == (plinth(boss) < 0)) return refuse(kWait);
    if (step) std::iter_swap(it, std::prev(it));
    else if (there) list.erase(it);
    else list.push_back(boss);
    ask("guild.exhibit", list);                                   // dans l'ordre des socles
    cue("Valider");
    return true;
}

void Guild::depart() {
    if (leaving().text == "Dissoudre")
        question("Dissoudre " + guild_.name + "\u00A0?", "Le trésor et le coffre te reviennent. Le nom et les victoires de la guilde disparaissent pour toujours.", "Dissoudre", {"guild.disband"}, true);
    else question("Quitter " + guild_.name + "\u00A0?", "Tu perds ton rang et l’accès au trésor. Pour revenir, il te faudra une nouvelle invitation.", "Quitter", {"guild.leave"}, true);
}

bool Guild::act_deed(int i) {
    const Deed d = deed(i);
    if (!d.shown) return false;
    if (!d.why.empty()) return refuse(d);
    const std::string id = chosen(), who = name(id);
    if (tab_ == Voices) {
        if (i == 2) question("Signaler la voix " + of(who) + "\u00A0?", "Un signalement ne s’annule pas. Si plusieurs personnes sans lien entre elles en font un, cette voix est coupée et l’équipe du jeu vérifie.", "Signaler", {"voice.report", id}, true);
        else { ask(i ? "voice.block" : "voice.mute", {id, (i ? voice_.blocked : voice_.muted).count(id) ? "false" : "true"}); cue("Valider"); }
    } else if (!joined()) {
        for (auto& o : offers_) if (o.id == id) question("Rejoindre " + o.name + "\u00A0?", "Tu entres au rang " + rank("recruit").name + ". On ne peut avoir qu’une guilde à la fois.", "Rejoindre", {"guild.accept", id});
    } else if (tab_ == Trophies) return exhibit(id, i ? -1 : 0);
    else {
        const int is = order(member(id)->rank);
        if (i < 2) set_rank(id, rules_.ranks[size_t(i ? is + 1 : is - 1)]);
        else if (i == 2) question("Exclure " + who + "\u00A0?", who + " perd tout de suite son rang et l’accès au trésor. Pour revenir, il lui faudra une nouvelle invitation.", "Exclure", {"guild.kick", id}, true);
        else question("Transmettre la guilde à " + who + "\u00A0?", who + " dirigera " + guild_.name + " et tu passeras " + rank("officer").name + ". Tu ne pourras pas revenir en arrière sans son accord.", "Transmettre", {"guild.promote", id, "founder"}, true);
    }
    return true;
}

bool Guild::act_till(int i) {
    const Deed d = till(i);
    if (!d.why.empty()) return refuse(d);
    if (i == 0) question("Déposer au trésor", "L’or déposé appartient à la guilde. Tu ne le reprends que si ton rang le permet.", "Déposer", {"guild.deposit_gold", "#"}, false, gold_);
    else if (i == 1) question("Retirer du trésor", bounds(), "Retirer", {"guild.withdraw", "#"}, false, drawable(), drawable());
    else question("Demander un retrait", "Il faut une signature. " + accord(me_), "Demander", {"guild.ask", "#"}, false, guild_.gold, std::min(guild_.gold, drawable() + 1));
    return true;
}

bool Guild::act_sign(int i) {
    const Deed d = sign(i);
    if (!d.shown) return false;
    if (!d.why.empty()) return refuse(d);
    const GuildRequest& q = *request();
    const std::string who = name(q.who);
    if (i == 0) question("Signer pour " + who + "\u00A0?", gold_text(q.gold) + " quittent le trésor et vont tout de suite à " + who + ". Une signature ne se reprend pas.", "Signer", {"guild.sign", q.id, std::to_string(q.gold)}, true);
    else if (q.who == me_) question("Annuler ta demande\u00A0?", "Tu avais demandé " + gold_text(q.gold) + ". Rien n’est sorti du trésor.", "Oui, annuler", {"guild.refuse", q.id});
    else question("Refuser la demande " + of(who) + "\u00A0?", who + " demande " + gold_text(q.gold) + ". La demande s’efface et rien ne sort du trésor.", "Refuser", {"guild.refuse", q.id});
    return true;
}

bool Guild::press(const std::string& zone, int i) {
    if (zone == "Onglet") { show(i); cue("Page"); return true; }
    if (zone == "Action") return act_deed(i);
    if (zone == "Caisse") return act_till(i);
    if (zone == "Signer") return act_sign(i);
    if (zone == "Rayon") { from_bag_ = i == 1; list_all(); focus_.zone("Case").at = focus_.zone("Case").top = 0; cue("Plier"); return true; }
    if (zone == "Banque") { ask("ouvrir_ecran", {"Banque"}); return true; }
    if (zone == "Partir") { const Deed d = leaving(); if (!d.why.empty()) return refuse(d); depart(); return true; }
    if (zone == "Objet") {
        const Deed d = shelf();
        const std::string id = shelf_item();
        if (!d.why.empty()) return refuse(d);
        if (from_bag_) question("Déposer au coffre", catalog_.item(id).name + " : l’objet appartiendra à la guilde.", "Déposer", {"guild.deposit_item", id, "#"}, false, bag_.at(id));
        else question("Prendre au coffre", catalog_.item(id).name + " ira dans ton sac. Le journal gardera ton nom.", "Prendre", {"guild.take", id, "#"}, false, takeable(id));
        return true;
    }
    if (zone == "Fonder") {
        const Deed d = founding();
        const std::string wanted = trimmed(found_name_);
        if (!d.why.empty()) return refuse(d.why);
        if (wanted.empty()) edit("NomGuilde");
        else question("Fonder " + wanted + "\u00A0?", "Fonder une guilde coûte " + gold_text(rules_.price) + ". Le nom ne se change pas.", "Fonder", {"guild.create", wanted});
        return true;
    }
    if (zone == "Nommer") {
        const std::string wanted = trimmed(typed_);
        const Deed d = nearest();
        if (!d.why.empty()) return refuse(d.why);
        if (wanted.empty()) edit("Nom");
        else if (tab_ == Members && member("c:" + wanted)) return refuse("Invitation impossible : " + wanted + " est déjà dans ta guilde");
        else if (tab_ == Members) { ask("guild.invite", {"c:" + wanted}, "L’invitation est partie."); cue("Valider"); }
        else if (!seek("c:" + wanted)) return refuse("C’est ton propre nom");
        return true;
    }
    if (zone == "Treve") {
        const std::string scope = kScopes[i];
        if (truce_.open[size_t(i)]) { ask("truce.damage", {scope, "false"}); cue("Valider"); }
        else if (truce_.fighting_until > now_) return refuse("Impossible en combat");
        else question(i ? "Autoriser les dégâts dans la guilde\u00A0?" : "Autoriser les dégâts dans l’équipe\u00A0?",
                      "Dans " + seconds(rules_.truce_delay) + ", ta protection tombe. Les coups passeront dans les deux sens avec chaque allié qui a fait le même choix.", "Autoriser", {"truce.damage", scope, "true"});
        return true;
    }
    if (zone == "Reglage") {
        if (!voice_.on && level_ < rules_.voice_level) return refuse("La voix s’ouvre au niveau\u00A0" + number(rules_.voice_level));
        if (i && !voice_.on) return refuse("Active d’abord la voix");
        const Demand* last = pending("voice.set");
        if (i && last && last->args[0] == "false") return refuse(kWait);   // la voix vient d'être coupée : ne pas la rouvrir
        ask("voice.set", i ? std::vector<std::string>{"true", voice_.foes ? "false" : "true"} : std::vector<std::string>{voice_.on ? "false" : "true", "false"});
        cue("Valider");
        return true;
    }
    if (zone == "Mode") {
        const VoiceMode& m = voice_.modes[size_t(i)];
        if (!m.allowed) return refuse("On ne crie pas ici");
        mode_ = m.id;
        ask("choisir_voix", {m.id});                              // préférence de la touche « parler » : le serveur n'en sait rien
        cue("Valider");
        return true;
    }
    if (!again()) return false;                                   // un premier clic choisit, le second agit
    if (zone == "Demande") return focus_.go("Signer", 0);
    if (zone == "Case") return press("Objet", 0);
    if (zone == "Proche" && tab_ == Team) return seek(chosen());
    if (zone == "Proche" && tab_ != Voices) return act_deed(0);
    return (zone == "Ligne" || zone == "Proche") && focus_.go("Action", 0);
}

bool Guild::second(const std::string& zone, int) {
    if (zone == "Demande") return act_sign(1);
    if (zone == "Case") return press("Objet", 0);
    if ((zone == "Proche" && tab_ == Voices) || (zone == "Ligne" && tab_ == Trophies)) return act_deed(0);
    return false;
}

bool Guild::key(Act action) {
    if (action == Act::NextTab || action == Act::PrevTab) { show(tab_ + (action == Act::NextTab ? 1 : -1)); cue("Page"); return true; }
    if (action == Act::Alt2) {
        const bool founds = !joined() && tab_ != Team && tab_ != Voices;
        if (founds) edit("NomGuilde");
        else if (tab_ == Voices || (tab_ == Members && nearest().why.empty())) edit("Nom");
        else return false;
        return true;
    }
    return false;
}

void Guild::wrote(const std::string& field, const std::string& text) {
    if (field == "Nom") typed_ = text;
    else if (field == "NomGuilde") found_name_ = text;
}

// ---------------------------------------------------------------- Dessin

void Guild::settle() {
    const bool in = joined(), t = in && tab_ == Treasury;
    auto size = [&](const char* zone, bool on, size_t count = 1) { focus_.resize(zone, on ? int(count) : 0); };
    size("Nommer", tab_ == Voices || (in && tab_ == Members));
    size("Partir", in && tab_ == Members);
    size("Treve", tab_ == Team, 2);
    size("Reglage", tab_ == Voices, 2);
    size("Mode", tab_ == Voices, voice_.modes.size());
    size("Fonder", !in && tab_ != Team && tab_ != Voices);
    size("Caisse", t, kTills);
    size("Signer", t && request(), 2);
    size("Rayon", t, 2);
    size("Objet", t && !shelf_item().empty());
    size("Banque", t);
    size("Ecrit", t, guild_.moves.size());
    int deeds = 0;
    while (deeds < kActions && deed(deeds).shown) ++deeds;
    size("Action", deeds > 0, size_t(deeds));
    if (!focus_.zone(focus_.current()).count) for (const char* zone : {"Ligne", "Proche", "Treve", "Reglage", "Fonder", "Caisse", "Onglet"}) if (focus_.go(zone)) break;

    next_ = (now_ / kDay + 1) * kDay;                             // les limites repartent chaque jour
    auto soon = [&](long long at) { if (at > now_) next_ = std::min(next_, at); };
    for (long long at : truce_.open) soon(at);
    soon(truce_.fighting_until);
    soon(voice_.silenced_until);
    soon(guild_.watched);
    soon(guild_.opens);
    for (auto& m : guild_.members) soon(m.signs);
    for (auto& q : guild_.requests) soon(q.until + 1);
    for (auto& g : guild_.guests) soon(g.until + 1);
    for (auto& o : offers_) soon(o.until + 1);
    for (auto& s : voice_.speakers) soon(s.heard + rules_.voice_window + 1);
}

void Guild::tick() {
    if (now_ < next_) { draw_clock(); return; }
    list_all();
    refresh();
}

void Guild::draw_deed(const std::string& w, const Deed& d, bool on) {
    view_.shown(w + "_Rang", d.shown);
    if (d.shown) draw_button(view_, w, d.text, d.why.empty(), on);
}

namespace {
void note(View& view, const std::string& w, const std::string& why, const std::string& what) {   // à droite du bouton : la raison, ou ce qu'il fera
    view.text(w + "_Note", why.empty() ? what : why);
    view.style(w + "_Note", why.empty() ? "Normal" : "Refus");
}
void draw_row(View& view, const std::string& w, bool chosen, bool lit, bool here) {
    view.style(w + "_Fond", chosen ? (here ? "Choisi" : "ChoisiLoin") : lit ? "Survol" : "Vide");
}
}  // namespace

void Guild::draw_table() {
    view_.shown("VueTable", table());
    if (!table()) return;
    const bool members = tab_ == Members;
    static const char* const heads[2][4] = {{"Victoire", "Socle", "Meilleur temps", "Première fois"}, {"Nom", "Rang", "Niveau", "Depuis"}};
    for (int i = 0; i < 4; ++i) view_.text(Focus::name("Colonne", i), heads[members][i]);
    const Zone& z = focus_.zone("Ligne");
    for (int i = 0; i < kRows; ++i) {
        const std::string w = Focus::name("Ligne", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const std::string& id = rows_[size_t(z.index(i))];
        draw_row(view_, w, z.index(i) == z.at, lit("Ligne", i), here("Ligne"));
        if (!members) {
            const Victory& v = *victory(id);
            const int place = plinth(id);
            auto boss = rules_.bosses.find(id);
            view_.image(w + "_Icone", place < 0 ? "UI/ICO_Cercle" : "UI/ICO_Coupe");
            view_.text(w + "_Nom", boss == rules_.bosses.end() ? id : boss->second);
            view_.text(w + "_A", place < 0 ? "—" : "Socle\u00A0" + number(place + 1));
            view_.text(w + "_B", time_of(v.best));
            view_.text(w + "_C", "Jour\u00A0" + number(v.first / kDay + 1));
            continue;
        }
        view_.text(w + "_Nom", name(id));
        const GuildMember* m = member(id);
        const int r = m ? order(m->rank) : -1;
        view_.image(w + "_Icone", m ? kRankIcons[std::min(r, 3)] : "UI/ICO_Plume");
        view_.text(w + "_A", m ? rank(m->rank).name : "Invitation");
        std::string kind = m && m->level ? number(m->level) : m ? "—" : "";
        const std::string klass = m ? catalog_.class_name(id == me_ ? my_class_ : m->class_id) : "";
        if (!klass.empty()) kind += " · " + klass;
        view_.text(w + "_B", kind);
    }
    draw_rail(view_, z, "RailTable", kTableRun);
    view_.shown("Table_Vide", rows_.empty());
    if (rows_.empty()) view_.text("Table_Vide", "Aucune victoire inscrite. Un chef vaincu revient à la guilde qui forme plus de " + number(std::llround(rules_.share * 100)) + "\u00A0% du groupe.");
    view_.shown("Table_Pied", !members);
    if (!members) view_.text("Table_Pied", guild_.plinths ? guild_.quarters + " : " + plural(static_cast<long long>(guild_.shown.size()), "socle pris", "socles pris") + " sur " + number(guild_.plinths) + "."
                                                          : "Sans quartier général, les victoires sont inscrites mais rien ne s’expose.");
    draw_deed("Partir_00", members ? leaving() : Deed{"", "", false}, lit("Partir", 0));
    if (members) note(view_, "Partir_00", leaving().why, leaving().text == "Quitter" ? "Tu perds ton rang" : "Le trésor te revient");
}

void Guild::draw_people() {
    view_.shown("VueGens", list_of_people());
    if (!list_of_people()) return;
    view_.text("Gens_Titre", tab_ == Team ? "Ton équipe" : tab_ == Voices ? "Autour de toi" : "Invitations");
    const long long n = static_cast<long long>(people_.size());
    const long long talking = std::count_if(voice_.speakers.begin(), voice_.speakers.end(), [](const Speaker& s) { return s.gain > 0; });
    view_.text("Gens_Compte", tab_ == Voices ? (talking ? number(talking) + (talking > 1 ? "\u00A0parlent" : "\u00A0parle") : "") : tab_ == Team && n ? plural(n, "personne", "personnes") : "");
    const Zone& z = focus_.zone("Proche");
    for (int i = 0; i < kPeople; ++i) {
        const std::string w = Focus::name("Proche", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const std::string& id = people_[size_t(z.index(i))];
        draw_row(view_, w, z.index(i) == z.at, lit("Proche", i), here("Proche"));
        std::string icon = "UI/ICO_Groupe", who = name(id), state, mood = "Normal";
        double gain = 0;
        if (tab_ == Team) {
            const Mate& m = *std::find_if(mates_.begin(), mates_.end(), [&](const Mate& x) { return x.id == id; });
            const std::string klass = catalog_.class_name(id == me_ ? my_class_ : m.class_id);
            std::string line = klass;
            if (m.level) line += (line.empty() ? "Niveau\u00A0" : " · niveau\u00A0") + number(m.level);
            if (joined() && member(id)) { icon = "UI/ICO_Blason"; line += (line.empty() ? "Ta guilde" : " · ta guilde"); }
            view_.text(w + "_Note", line);
            state = id == me_ ? "Toi" : m.hurts ? "Coups réels" : "Trêve";
            mood = id == me_ ? "Normal" : m.hurts ? "Alerte" : "Vif";
        } else if (tab_ == Voices) {
            const Speaker* s = speaker(id);
            gain = s ? s->gain : 0;
            const bool blocked = voice_.blocked.count(id) > 0, muted = voice_.muted.count(id) > 0;
            icon = blocked ? "UI/ICO_Cadenas" : muted ? "UI/ICO_Oreille" : gain > 0 ? "UI/ICO_Parole" : "UI/ICO_Groupe";
            state = blocked ? "Blocage" : muted ? "Son coupé" : gain > 0 ? "Parle" : "";
            mood = blocked || muted ? "Alerte" : "Vif";
        } else {
            const GuildInvite& o = *std::find_if(offers_.begin(), offers_.end(), [&](const GuildInvite& x) { return x.id == id; });
            icon = "UI/ICO_Banniere";
            who = o.name;
            view_.text(w + "_Note", plural(o.members, "membre", "membres") + " sur " + number(o.seats));
        }
        view_.image(w + "_Icone", icon);
        view_.text(w + "_Nom", who);
        if (tab_ == Team || tab_ == Voices) view_.text(w + "_Etat", state);   // une invitation y montre sa durée : draw_clock
        view_.style(w + "_Etat", mood);
        view_.shown(w + "_Jauge", gain > 0);
        view_.value(w + "_Volume", gain);
    }
    draw_rail(view_, z, "RailGens", kPeopleRun);
    view_.shown("Gens_Vide", people_.empty());
    if (people_.empty()) view_.text("Gens_Vide", tab_ == Team ? "Tu n’as pas d’équipe. Tes réglages compteront dès que tu en rejoindras une."
                                                : tab_ != Voices ? "Aucune invitation. Donne ton nom à la guilde de ton choix : " + my_name_ + "."
                                                : voice_.on ? "Aucune voix autour de toi depuis " + duration(rules_.voice_window) + "." : "La voix est coupée. Tu n’entends personne, et personne ne t’entend.");
}

void Guild::draw_truce() {
    view_.shown("VueTreve", tab_ == Team);
    if (tab_ != Team) return;
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Treve", i), us = i ? "les membres de ta guilde" : "tes équipiers";
        const long long at = truce_.open[size_t(i)];
        std::vector<std::string> real;
        for (auto& m : mates_) if (m.hurts && (i == 0 || member(m.id))) real.push_back(name(m.id));
        view_.style(w + "_Etat", at ? "Oui" : "Non");
        view_.style(w + "_Fond", lit("Treve", i) ? "Survol" : "Vide");
        view_.image(w + "_Icone", !at ? "UI/ICO_Blason" : at > now_ ? "UI/ICO_Pause" : "UI/ICO_Epee");
        view_.style(w + "_Dit", !at ? "Normal" : at > now_ ? "Attente" : "Ouvert");
        view_.text(w + "_Dit", !at ? "Protection active" : at > now_ ? "Ouvert dans " + seconds(at - now_) : "Ouvert de ton côté");
        view_.text(w + "_Detail", !at ? "Vos coups ne se touchent pas : toi et " + us + "."
                                  : at > now_ ? "Tu peux encore changer d’avis : la protection revient aussitôt."
                                  : !real.empty() ? "Vos coups sont réels avec " + series(real, "et") + "."
                                  : "Les coups ne passeront qu’avec " + us + " qui l’acceptent aussi.");
    }
    view_.text("Treve_Regle", rules_.truce_text + " Si vous partagez l’équipe et la guilde, les deux réglages comptent.");
    view_.text("Zone_Nom", truce_.zone.empty() ? "Autour de toi" : truce_.zone);
    view_.text("Zone_Regle", truce_.allowed ? (truce_.shield > now_ ? "Tu viens d’arriver : encore " + seconds(truce_.shield - now_) + ", aucun joueur ne te blesse et tu n’en blesses aucun. Ton premier coup lève cette protection. " : "") + std::string("Ici, les joueurs peuvent se battre. Entre alliés, ces deux réglages décident.") : "Ici, aucun joueur ne peut en blesser un autre, quels que soient ces réglages.");
}

void Guild::draw_card() {
    const bool on = table() || (list_of_people() && tab_ != Team);
    view_.shown("VueFiche", on);
    if (!on) return;
    const std::string id = chosen();
    Detail d;
    std::string what[kActions];
    if (tab_ == Voices) {
        const Speaker* s = speaker(id);
        const GuildMember* m = member(id);
        const bool blocked = voice_.blocked.count(id) > 0, muted = voice_.muted.count(id) > 0;
        d.title = id.empty() ? "Personne" : name(id);
        d.image = blocked ? "UI/ICO_Cadenas" : muted ? "UI/ICO_Oreille" : "UI/ICO_Parole";
        if (s && s->level) d.kind = "Niveau\u00A0" + number(s->level);
        if (m) d.kind += (d.kind.empty() ? "" : " · ") + rank(m->rank).name + " de ta guilde";
        if (d.kind.empty()) d.kind = id.empty() ? "Aucune voix à régler" : "Hors de portée";
        if (s && s->gain > 0) {
            const auto mode = std::find_if(voice_.modes.begin(), voice_.modes.end(), [&](const VoiceMode& x) { return x.id == s->mode; });
            d.facts.push_back({"Voix", mode == voice_.modes.end() ? "" : mode->name, 0});
            d.facts.push_back({"Volume reçu", number(std::llround(s->gain * 100)) + "\u202F%", 0});
        } else if (recent(s)) d.facts.push_back({"Entendue", ago(s->heard), 0});
        if (!id.empty()) d.facts.push_back({"Signalements", number(rules_.voice_reports - static_cast<long long>(voice_.reported.size())) + " possibles aujourd’hui", 0});
        d.text = id.empty() ? "Les personnes que tu entends paraissent à gauche. Tu peux aussi en chercher une par son nom." : "Un blocage empêche aussi les envois d’or entre vous, sans dire pourquoi.";
        what[0] = muted ? "Tu l’entendras de nouveau" : "Elle n’en saura rien";
        what[1] = blocked ? "Vous pourrez vous entendre" : "Plus aucun son entre vous";
        what[2] = "Prévient l’équipe du jeu";
    } else if (!joined()) {
        const auto o = std::find_if(offers_.begin(), offers_.end(), [&](const GuildInvite& x) { return x.id == id; });
        if (o != offers_.end()) {
            d.title = o->name; d.kind = "T’invite à la rejoindre"; d.image = "UI/ICO_Banniere";
            d.facts = {{"Membres", number(o->members) + " sur " + number(o->seats), 0}, {"Invitation", left(o->until), 0}};
            d.text = rights(rank("recruit"));
        } else {
            d.title = "Les rangs"; d.kind = "Ce que chacun peut retirer"; d.image = "UI/ICO_Blason";
            for (auto& r : rules_.ranks) d.facts.push_back({r.name, !r.rights.count("withdraw") ? "rien" : r.unlimited ? "sans limite" : gold_text(r.per_day) + " par jour", 0});
            d.text = "Au-delà de " + gold_text(rules_.two_keys) + " par jour, il faut l’accord de deux personnes.";
        }
        what[0] = "Au rang " + rank("recruit").name;
    } else if (tab_ == Trophies) {
        const Victory* v = victory(id);
        const int place = plinth(id);
        auto boss = rules_.bosses.find(id);
        d.title = !v ? "Salle des victoires" : boss == rules_.bosses.end() ? id : boss->second;
        d.kind = !v ? "Rien à lire pour l’instant" : place < 0 ? "Victoire inscrite, pas exposée" : "Exposée sur le socle\u00A0" + number(place + 1);
        d.image = "UI/ICO_Coupe";
        if (v) {
            std::vector<std::string> party;
            for (auto& who : v->party) party.push_back(name(who));
            d.facts = {{"Première victoire", "jour\u00A0" + number(v->first / kDay + 1), 0}, {"Depuis", duration(now_ - v->first), 0}, {"Meilleur temps", time_of(v->best), 0}, {"Victoires", number(v->count), 0}};
            d.text = "Groupe de la première fois : " + series(party, "et") + ".";
        }
        what[0] = place < 0 ? "Sur le socle\u00A0" + number(static_cast<long long>(wanted().size()) + 1) : "Libère le socle\u00A0" + number(place + 1);
        what[1] = "Passe au socle\u00A0" + number(place);
    } else {
        const GuildMember* m = member(id);
        const auto g = std::find_if(guild_.guests.begin(), guild_.guests.end(), [&](const GuildGuest& x) { return x.id == id; });
        d.title = name(id);
        if (m) {
            const int is = order(m->rank), last = int(rules_.ranks.size()) - 1;
            const std::string klass = catalog_.class_name(id == me_ ? my_class_ : m->class_id);
            d.image = kRankIcons[std::min(is, 3)];
            d.kind = rank(m->rank).name + (id == me_ ? " · toi" : "");
            if (m->level) d.facts.push_back({"Niveau", number(m->level) + (klass.empty() ? "" : " · " + klass), 0});
            else if (!klass.empty()) d.facts.push_back({"Classe", klass, 0});
            d.facts.push_back({"Membre depuis", duration(now_ - m->since), 0});
            if (rank(m->rank).rights.count("withdraw")) d.facts.push_back({"Peut signer", m->signs > now_ ? when(m->signs) : "oui", m->signs > now_ ? 0 : 1});
            if (m->online >= 0) d.facts.push_back({"En jeu", m->online ? "oui" : "non", m->online ? 1 : 0});
            d.text = rights(rank(m->rank), id == me_ ? "Tu peux " : "Peut ");
            if (is > 1) what[0] = "Nouveau rang : " + rules_.ranks[size_t(is - 1)].name;
            if (is < last) what[1] = "Nouveau rang : " + rules_.ranks[size_t(is + 1)].name;
            what[2] = "Quitte la guilde aussitôt";
            what[3] = "Tu passes " + rank("officer").name;
        } else {
            d.image = "UI/ICO_Plume"; d.kind = "Invitation envoyée";
            d.facts.push_back({"Expire", g == guild_.guests.end() ? "" : "dans " + duration(g->until - now_), 0});
            d.text = "L’invitation s’éteint d’elle-même. Acceptée, elle donne le rang " + rank("recruit").name + ".";
        }
    }
    draw_detail(view_, "Carte", catalog_, &d);
    for (int i = 0; i < kActions; ++i) {
        const std::string w = Focus::name("Action", i);
        const Deed x = deed(i);
        draw_deed(w, x, lit("Action", i));
        if (x.shown) note(view_, w, x.why, what[i]);
    }
}

void Guild::draw_treasury() {
    const bool on = joined() && tab_ == Treasury;
    view_.shown("VueTresor", on);
    if (!on) return;
    view_.text("Tresor_Or", gold_text(guild_.gold));
    view_.text("Tresor_Garde", guild_.custody ? "Garde : " + gold_text(guild_.custody) + " par semaine" : "Aucun frais de garde");
    view_.text("Tresor_Route", guild_.coming ? gold_text(guild_.coming) + " en chemin" : "");
    const std::vector<std::string> can = signers(me_);
    const bool signable = !can.empty() && member(me_)->signs <= now_;
    const std::string what[kTills] = {"Ta bourse : " + gold_text(gold_), "Jusqu’à " + gold_text(drawable()) + (signable && drawable() < guild_.gold ? " sans signature" : ""),
                                      can.size() == 1 ? name(can[0]) + " peut signer" : number(static_cast<long long>(can.size())) + " signatures possibles"};
    for (int i = 0; i < kTills; ++i) {
        const std::string w = Focus::name("Caisse", i);
        const Deed d = till(i);
        const bool again = i == 2 && !d.why.empty() && d.why == till(1).why;          // la raison est déjà écrite juste au-dessus
        draw_deed(w, d, lit("Caisse", i));
        note(view_, w, again ? "" : d.why, again ? "" : what[i]);
    }
    const Zone& asks = focus_.zone("Demande");
    view_.text("Demande_Compte", asks.count ? number(asks.count) + " en attente" : "");
    for (int i = 0; i < kRequests; ++i) {
        const std::string w = Focus::name("Demande", i);
        view_.shown(w, asks.holds(i));
        if (!asks.holds(i)) continue;
        const GuildRequest& q = *std::find_if(guild_.requests.begin(), guild_.requests.end(), [&](const GuildRequest& x) { return x.id == asks_[size_t(asks.index(i))]; });
        draw_row(view_, w, asks.index(i) == asks.at, lit("Demande", i), here("Demande"));
        view_.text(w + "_Nom", q.who == me_ ? "Ta demande" : name(q.who));
        view_.text(w + "_Or", gold_text(q.gold));
    }
    draw_rail(view_, asks, "RailDemandes", kRequestRun);
    view_.shown("Demande_Vide", !asks.count);
    view_.text("Demande_Vide", "Aucune demande. Au-delà de " + gold_text(rules_.two_keys) + " par jour, un retrait se signe à deux.");
    const GuildRequest* q = request();
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Signer", i);
        const Deed d = sign(i);
        draw_deed(w, d, lit("Signer", i));
        if (d.shown) note(view_, w, d.why, i ? "Rien ne sort du trésor" : gold_text(q->gold) + " pour " + name(q->who));
    }

    for (int i = 0; i < 2; ++i) draw_tab(view_, Focus::name("Rayon", i), i ? "Ton sac" : "Le coffre", i ? "UI/ICO_Sac" : "UI/ICO_Coffre", from_bag_ == (i == 1), lit("Rayon", i));
    for (int i = 0; i < 2; ++i) view_.style(Focus::name("Rayon", i) + "_Halo", lit("Rayon", i) ? "Vif" : "Vide");   // le rayon ouvert, déjà vert, ne dirait pas que le choix est sur lui
    const Zone& grid = focus_.zone("Case");
    const std::map<std::string, long long>& stock = from_bag_ ? bag_ : guild_.chest;
    for (int i = 0; i < grid.slots(); ++i) {
        Tile t;
        if (grid.holds(i)) {
            t.item = shelf_[size_t(grid.index(i))];
            t.count = stock.at(t.item);
            t.chosen = grid.index(i) == grid.at;
            t.far = !here("Case");
            if (!catalog_.item(t.item).tradable) { t.mark = "UI/ICO_Cadenas"; t.dim = true; }
        }
        t.lit = grid.holds(i) && lit("Case", i);
        draw_tile(view_, Focus::name("Case", i), catalog_, t);
    }
    draw_rail(view_, grid, "RailCoffre", kShelfRun);
    const std::string item = shelf_item();
    const ItemInfo& info = catalog_.item(item);
    view_.shown("Coffre_Vide", shelf_.empty());
    view_.text("Coffre_Vide", from_bag_ ? "Ton sac est vide." : "Le coffre est vide. Chacun peut y déposer.");
    view_.text("Choisi_Nom", item.empty() ? "" : info.name + (stock.at(item) > 1 ? " × " + number(stock.at(item)) : ""));
    view_.text("Choisi_Genre", item.empty() ? "" : catalog_.rarity(info.rarity) + " · " + catalog_.category(info.category));
    const Deed take = shelf();
    draw_deed("Objet_00", take, lit("Objet", 0));
    if (take.shown) note(view_, "Objet_00", take.why, from_bag_ ? "Pour toute la guilde" : piles_left() < 0 ? "Ira dans ton sac" : "Encore " + plural(piles_left(), "pile", "piles") + " aujourd’hui");
    draw_deed("Banque_00", {"À la banque", "", true}, lit("Banque", 0));
    note(view_, "Banque_00", "", locked() ? (guild_.opens ? "Verrou ouvert " + when(guild_.opens) : "Pour ouvrir ton verrou") : guild_.coffers ? plural(guild_.coffers, "autre coffre de guilde", "autres coffres de guilde") : "Pour ouvrir d’autres coffres");

    const Zone& log = focus_.zone("Ecrit");
    for (int i = 0; i < kMoves; ++i) {
        const std::string w = Focus::name("Ecrit", i);
        view_.shown(w, log.holds(i));
        if (!log.holds(i)) continue;
        const GuildMove& m = guild_.moves[size_t(log.index(i))];
        draw_row(view_, w, false, lit("Ecrit", i), true);
        std::string why = "Mouvement";
        for (auto& [id, text] : kReasons) if (m.why == id) why = text;
        view_.image(w + "_Icone", m.item.empty() ? "UI/ICO_Pieces" : icon(m.item));
        view_.text(w + "_Nom", m.who.empty() ? why : name(m.who));
        view_.text(w + "_Nombre", (m.amount > 0 ? "+" : "") + (m.item.empty() ? gold_text(m.amount) : number(m.amount)));
        view_.style(w + "_Nombre", m.amount > 0 ? "Plus" : m.amount < 0 ? "Moins" : "Egal");
    }
    draw_rail(view_, log, "RailJournal", kMovesRun);
    view_.shown("Journal_Vide", !log.count);
    view_.text("Journal_Vide", "Rien n’est encore entré ni sorti.");
}

void Guild::draw_voice() {
    view_.shown("VueVoix", tab_ == Voices);
    if (tab_ != Voices) return;
    const bool young = level_ < rules_.voice_level;
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Reglage", i);
        view_.style(w + "_Etat", (i ? voice_.foes : voice_.on) ? "Oui" : "Non");
        view_.style(w + "_Fond", lit("Reglage", i) ? "Survol" : "Vide");
        view_.text(w + "_Note", young ? "S’ouvre au niveau\u00A0" + number(rules_.voice_level) : i ? "Il faut que chacun l’accepte" : voice_.on ? "Écoute ouverte, micro à la touche" : "Ni micro, ni écoute");
    }
    for (int i = 0; i < kModes; ++i) {
        const std::string w = Focus::name("Mode", i);
        const bool known = i < int(voice_.modes.size());
        view_.shown(w, known);
        if (!known) continue;
        const VoiceMode& m = voice_.modes[size_t(i)];
        const bool mine = m.id == mode_;
        draw_row(view_, w, mine, lit("Mode", i), here("Mode"));
        view_.image(w + "_Marque", mine ? "UI/ICO_Coche" : "UI/ICO_Cercle");
        view_.text(w + "_Nom", m.name);
        view_.text(w + "_Portee", m.allowed ? metres(m.metres) : "On ne crie pas ici");
        view_.style(w + "_Portee", m.allowed ? "Normal" : "Refus");
    }
    view_.text("Voix_Regle", rules_.voice_text);
}

void Guild::draw_clock() {
    if (tab_ == Team) draw_truce();
    if (table() && tab_ == Members) {
        const Zone& z = focus_.zone("Ligne");
        for (int i = 0; i < kRows; ++i) {
            if (!z.holds(i)) continue;
            const std::string &id = rows_[size_t(z.index(i))], w = Focus::name("Ligne", i);
            if (const GuildMember* m = member(id)) view_.text(w + "_C", duration(now_ - m->since) + (m->online < 0 ? "" : m->online ? " · en jeu" : " · absence"));
            else for (auto& g : guild_.guests) if (g.id == id) view_.text(w + "_C", left(g.until));
        }
    }
    if (joined() && tab_ == Treasury) {
        const Zone &asks = focus_.zone("Demande"), &log = focus_.zone("Ecrit");
        for (int i = 0; i < kRequests; ++i) if (asks.holds(i)) for (auto& q : guild_.requests) if (q.id == asks_[size_t(asks.index(i))]) view_.text(Focus::name("Demande", i) + "_Note", "Expire dans " + duration(q.until - now_));
        for (int i = 0; i < kMoves; ++i) {
            if (!log.holds(i)) continue;
            const GuildMove& m = guild_.moves[size_t(log.index(i))];
            std::string line = m.item.empty() ? "" : catalog_.item(m.item).name + " · ";
            for (auto& [id, text] : kReasons) if (m.why == id && !m.who.empty()) line += std::string(text) + (m.with.empty() ? "" : ", signé par " + name(m.with)) + " · ";
            view_.text(Focus::name("Ecrit", i) + "_Note", line + ago(m.at));
        }
    }
    if (tab_ == Voices) {
        const auto mode = std::find_if(voice_.modes.begin(), voice_.modes.end(), [&](const VoiceMode& m) { return m.id == (voice_.talking.empty() ? mode_ : voice_.talking); });
        const std::string how = mode == voice_.modes.end() ? "." : " : " + mode->name + ", jusqu’à " + metres(mode->metres) + ".";
        view_.text("Voix_Etat", voice_.silenced_until > now_ ? "Ta voix est coupée encore " + duration(voice_.silenced_until - now_) + ", après plusieurs signalements."
                                : !voice_.on ? "Active la voix pour parler et pour entendre." : voice_.talking.empty() ? "Maintiens la touche pour parler" + how : "Tu parles" + how);
    }
    if (list_of_people() && tab_ != Team) {
        const Zone& z = focus_.zone("Proche");
        for (int i = 0; i < kPeople; ++i) {
            if (!z.holds(i)) continue;
            const std::string &id = people_[size_t(z.index(i))], w = Focus::name("Proche", i);
            if (tab_ == Voices) {
                const Speaker* s = speaker(id);
                const auto mode = std::find_if(voice_.modes.begin(), voice_.modes.end(), [&](const VoiceMode& m) { return s && m.id == s->mode; });
                view_.text(w + "_Note", s && s->gain > 0 && mode != voice_.modes.end() ? mode->name : recent(s) ? "Voix entendue " + ago(s->heard) : "Pas entendue récemment");
            } else for (auto& o : offers_) if (o.id == id) view_.text(w + "_Etat", left(o.until));
        }
    }
    draw_card();
}

void Guild::draw() {
    const GuildMember* m = member(me_);
    for (int i = 0; i < kTabs; ++i) draw_tab(view_, Focus::name("Onglet", i), kTabNames[i][0], kTabNames[i][1], i == tab_, lit("Onglet", i));
    view_.text("Entete_Nom", joined() ? guild_.name : "Sans guilde");
    view_.text("Entete_Ligne", joined() ? (m ? rank(m->rank).name + " · " : "") + plural(static_cast<long long>(guild_.members.size()), "membre", "membres") + " sur " + number(guild_.seats) : "");
    view_.text("Bourse_Or", number(gold_));

    draw_table();
    draw_people();
    draw_treasury();
    draw_voice();
    if (tab_ != Team) view_.shown("VueTreve", false);
    const bool names = focus_.zone("Nommer").count > 0, founds = focus_.zone("Fonder").count > 0;
    view_.shown("VueNommer", names);
    if (names) {
        const Deed d = nearest();
        view_.shown("Nom_Champ", d.why.empty());
        view_.shown("Nommer_00_Note", !d.why.empty());
        if (!d.why.empty()) view_.text("Nommer_00_Note", d.why);
        view_.typed("Nom", typed_);
        draw_button(view_, "Nommer_00", d.text, d.why.empty(), lit("Nommer", 0));
    }
    view_.shown("VueFonder", founds);
    if (founds) {
        view_.typed("NomGuilde", found_name_);
        view_.text("Fonder_Texte", "Une guilde partage un trésor, un coffre et ses victoires. Elle accueille " + number(rules_.seats) + " personnes, et davantage avec un quartier général.");
        view_.text("Fonder_Regle", "De " + number(rules_.name_min) + " à " + number(rules_.name_max) + " lettres. Le nom ne se change pas.");
        const Deed d = founding();
        draw_deed("Fonder_00", d, lit("Fonder", 0));
        note(view_, "Fonder_00", d.why, "Coûte " + gold_text(rules_.price));
    }
    draw_clock();

    std::vector<std::pair<Act, std::string>> help;
    const std::string zone = focus_.current();
    const int index = focus_.zone(zone).at;
    std::string go = "Valider";                                   // ce que fait Entrée ici
    if (zone == "Treve" || zone == "Reglage") go = "Changer";
    else if (zone == "Mode" || zone == "Rayon" || zone == "Onglet") go = "Choisir";
    else if (zone == "Ecrit") go.clear();
    else if (zone == "Demande") go = "Ses gestes";
    else if (zone == "Proche" && tab_ == Team) go = chosen() == me_ ? "" : "Régler sa voix";
    else if (zone == "Ligne" || zone == "Proche") go = !(joined() || tab_ == Voices) ? deed(0).text : deed(0).shown ? "Ses gestes" : "";
    else if (zone == "Action") go = deed(index).text;
    else if (zone == "Caisse") go = till(index).text;
    else if (zone == "Signer") go = sign(index).text;
    else if (zone == "Case" || zone == "Objet") go = shelf().text;
    else if (zone == "Banque") go = "Ouvrir la banque";
    else if (zone == "Nommer") go = nearest().text;
    else if (zone == "Partir") go = leaving().text;
    else if (zone == "Fonder") go = founding().text;
    if (!go.empty() && focus_.zone(zone).count) help.push_back({Act::Accept, go});
    help.push_back({Act::NextTab, "Onglet suivant"});
    if (names && nearest().why.empty()) help.push_back({Act::Alt2, tab_ == Members ? "Écrire un nom" : "Chercher un nom"});
    if (founds) help.push_back({Act::Alt2, "Écrire le nom"});
    if (zone == "Demande") help.push_back({Act::Alt1, request() && request()->who == me_ ? "Annuler" : "Refuser"});
    if (zone == "Proche" && tab_ == Voices) help.push_back({Act::Alt1, deed(0).text + " le son"});
    if (zone == "Ligne" && tab_ == Trophies && deed(0).shown) help.push_back({Act::Alt1, deed(0).text});
    help.push_back({Act::Back, "Fermer"});
    draw_hints(help);
}

}  // namespace aelyra::ui
