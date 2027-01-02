// Dessin du marché. Rien ici ne change l'état : tout vient des listes que market.cpp vient de refaire.
#include "market.h"

#include <algorithm>
#include <cmath>

namespace aelyra::ui {

namespace {

struct Label { const char *name, *icon; };
constexpr Label kTab[Market::kTabs] = {{"Acheter", "UI/ICO_Sac"}, {"Comptoir", "UI/ICO_Ancre"}, {"Vendre", "UI/ICO_Pieces"}, {"Mes ventes", "UI/ICO_Balance"}, {"Atelier", "UI/ICO_Enclume"}};
constexpr Label kAisle[Market::kAisles] = {{"Tout", "UI/ICO_SacOrne"}, {"Armes", "UI/ICO_Epee"}, {"Armures", "UI/ICO_Armure"}, {"Vivres", "UI/ICO_Fiole"}, {"Matières", "UI/ICO_Minerai"}, {"Montures", "UI/ICO_Selle"}, {"Maison", "UI/ICO_Fauteuil"}, {"Animaux", "UI/ICO_Patte"}};
constexpr const char* kRarity[Market::kRarities] = {"common", "uncommon", "rare", "epic", "legendary", "mythic"};
constexpr const char* kColumn[Market::kColumns] = {"Objet", "À l’unité", "Prix", "Écart", "Depuis"};
struct Trade { const char *id, *name, *icon; };
constexpr Trade kTrade[Market::kJobs] = {{"", "Tout", "UI/ICO_Sac"}, {"forge", "Forge", "UI/ICO_Enclume"}, {"woodwork", "Menuiserie", "UI/ICO_Fauteuil"}, {"alchemy", "Alchimie", "UI/ICO_Fiole"}, {"cooking", "Cuisine", "UI/ICO_Foyer"}};
constexpr long long kDay = 86400, kWeek = 7 * kDay;

const char* trade(const std::string& id) { for (auto& t : kTrade) if (id == t.id) return t.name; return ""; }

// Durée en un seul mot, pour une colonne étroite.
std::string age(long long s) {
    if (s < 60) return "<\u00A01\u00A0min";
    if (s < 3600) return number(s / 60) + "\u00A0min";
    return s < kDay ? number(s / 3600) + "\u00A0h" : number(s / kDay) + "\u00A0j";
}
std::string decimal(double v, int digits) {
    const long long scale = digits == 2 ? 100 : 10, n = std::llround(v * double(scale));
    std::string rest = digits == 2 ? two(int(n % 100)) : std::to_string(n % 10);
    while (!rest.empty() && rest.back() == '0') rest.pop_back();
    return number(n / scale) + (rest.empty() ? "" : "," + rest);
}
std::string join(const std::vector<std::string>& list) {
    std::string out;
    for (auto& s : list) out += (out.empty() ? "" : ", ") + s;
    return out;
}

}  // namespace

void Market::draw_thing(const std::string& w, const std::string& item) {
    view_.image(w + "_Icone", item.empty() ? "UI/ICO_Patte" : icon(item));
    view_.style(w + "_Rarete", item.empty() ? "common" : catalog_.item(item).rarity);
}

// Cadre d'une ligne ou d'un bouton : plein là où est la sélection, pâle sur ce qui est choisi quand elle est ailleurs, léger sous la souris.
void Market::draw_mark(const std::string& widget, const std::string& zone, int slot, bool chosen) {
    const bool touch = device_ == Device::Touch, here = !touch && !dialog().open && focus_.on(zone, focus_.zone(zone).index(slot)), near = lit(zone, slot);
    view_.style(widget, here || (chosen && (near || touch)) ? "Choisi" : chosen ? "ChoisiLoin" : near ? "Survol" : "Vide");
}

// ---------------------------------------------------------------- Acheter

void Market::draw_buy() {
    for (int i = 0; i < kAisles; ++i) {
        const std::string w = Focus::name("Rayon", i);
        view_.text(w + "_Nom", kAisle[i].name);
        view_.image(w + "_Icone", kAisle[i].icon);
        view_.text(w + "_Compte", per_aisle_[size_t(i)] ? number(per_aisle_[size_t(i)]) : "");
        view_.style(w + "_Nom", aisle_ == i ? "Actif" : "Normal");
        draw_mark(w + "_Fond", "Rayon", i, aisle_ == i);
    }
    for (int i = 0; i < kRarities; ++i) {
        const std::string w = Focus::name("Rarete", i);
        view_.text(w + "_Nom", catalog_.rarity(kRarity[i]));
        view_.text(w + "_Compte", per_rarity_[size_t(i)] ? number(per_rarity_[size_t(i)]) : "");
        view_.style(w + "_Case", rare_ >> i & 1u ? "Cochee" : "Normal");
        draw_mark(w + "_Fond", "Rarete", i);
    }
    for (int i = 0; i < kColumns; ++i) {
        const std::string w = Focus::name("Colonne", i);
        const bool on = int(order_) == i;
        view_.text(w + "_Nom", std::string(kColumn[i]) + (on ? reverse_ ? " ↓" : " ↑" : ""));
        view_.style(w + "_Nom", on ? "Actif" : "Normal");
        draw_mark(w + "_Fond", "Colonne", i);
    }
    const Zone& z = focus_.zone("Vente");
    for (int i = 0; i < kSales; ++i) {
        const std::string w = Focus::name("Vente", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Sale& s = *sale(listed("Vente")[size_t(z.index(i))]);
        draw_mark(w + "_Fond", "Vente", i, z.at == z.index(i));
        draw_thing(w, s.item);
        const ItemInfo& item = catalog_.item(s.item);
        view_.text(w + "_Nom", s.animal() ? s.beast.called() : item.name);
        view_.text(w + "_Sous", s.animal() ? (s.beast.name.empty() ? s.beast.female ? "Femelle" : "Mâle" : s.beast.species) + " · niveau\u00A0" + number(s.beast.level) : (s.count > 1 ? "×" + number(s.count) + " · " : "") + catalog_.rarity(item.rarity));
        view_.text(w + "_Unite", each(s.price, s.count));
        view_.text(w + "_Prix", number(s.price));
        const long long way = courier(s);
        view_.text(w + "_Coursier", way ? "+" + number(way) + " coursier" : "");
        long long by = 0;
        const bool known = gap(s, by);
        view_.text(w + "_Ecart", known ? apart(by) : "–");
        view_.style(w + "_Ecart", !known || !by ? "Egal" : by < 0 ? "Plus" : "Moins");
        view_.text(w + "_Vendeur", s.seller);
        view_.text(w + "_Ville", city_name(s.city) + (s.city == city_ ? ", ici" : way ? "" : ", à portée"));
    }
    draw_rail(view_, z, "RailVentes", kSales * 51 - 4 - 60);
    view_.shown("Ventes_Vide", !z.count);
    if (!z.count) view_.text("Ventes_Vide", !all_ ? "Personne ne vend rien en ce moment. Le comptoir du port reste ouvert." : !search_.empty() && !aisle_ && !rare_ ? "Aucune vente ne répond à cette recherche. Efface-la pour tout revoir."
                                          : "Aucune vente avec ces filtres. " + (device_ == Device::Touch ? "Touche « Tout » et décoche les raretés." : key_label(Act::Alt3, device_) + std::string(" les efface tous.")));
}

// ---------------------------------------------------------------- Comptoir

void Market::draw_counter() {
    const Zone &z = focus_.zone("Etal"), &g = focus_.zone("Rachat");
    for (int i = 0; i < kShelf; ++i) {
        const std::string w = Focus::name("Etal", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Shelf& s = *shelf(listed("Etal")[size_t(z.index(i))]);
        const ItemInfo& item = catalog_.item(s.item);
        draw_mark(w + "_Fond", "Etal", i, !to_port_ && z.at == z.index(i));
        draw_thing(w, s.item);
        view_.text(w + "_Nom", item.name);
        view_.text(w + "_Sous", s.special ? "Spécialité de la ville" : catalog_.category(item.category));
        view_.style(w + "_Sous", s.special ? "Ici" : "Normal");
        view_.text(w + "_Prix", coins(s.price));
        view_.text(w + "_Reference", s.price < item.price ? "au lieu de " + number(item.price) : "");
    }
    draw_rail(view_, z, "RailEtal", kShelf * 51 - 4 - 60);
    view_.shown("Etal_Vide", !z.count);
    if (!z.count) view_.text("Etal_Vide", search_.empty() ? "L’étal est vide pour le moment." : "Le port ne vend rien de ce nom.");

    view_.text("Bourse_Reste", number(till_.left) + " sur " + coins(till_.day));
    view_.value("Bourse_Barre", till_.day > 0 ? double(till_.left) / double(till_.day) : 0);
    for (int i = 0; i < g.slots(); ++i) {
        Tile t;
        if (g.holds(i)) {
            t.item = listed("Rachat")[size_t(g.index(i))];
            t.count = held(t.item);
            t.chosen = to_port_ && g.at == g.index(i);
            t.far = !focus_.on("Rachat") && device_ != Device::Touch;
            const auto [low, high] = buyback_range(t.item);
            t.dim = high < low || buyback(t.item, t.count) < 1;
        }
        t.lit = g.holds(i) && lit("Rachat", i);
        draw_tile(view_, Focus::name("Rachat", i), catalog_, t);
    }
    draw_rail(view_, g, "RailRachat", kBack * 70 - 6 - 60);
    view_.shown("Rachat_Vide", !g.count);
    if (!g.count) view_.text("Rachat_Vide", search_.empty() ? "Rien dans ton sac n’intéresse le marchand." : "Rien de ce nom à vendre au port.");
}

// ---------------------------------------------------------------- Vendre

void Market::draw_sell() {
    const std::string id = chosen();
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Genre", i);
        view_.text(w + "_Nom", i ? "Mes animaux" : "Mes objets");
        view_.style(w + "_Fond", animals_ == (i == 1) ? "Actif" : "Normal");
        draw_mark(w + "_Cadre", "Genre", i);
    }
    const Zone &bag = focus_.zone("Mien"), &herd = focus_.zone("Bete");
    for (int i = 0; i < bag.slots(); ++i) {
        const std::string w = Focus::name("Mien", i);
        view_.shown(w, !animals_);
        Tile t;
        if (bag.holds(i)) {
            t.item = listed("Mien")[size_t(bag.index(i))];
            t.count = held(t.item);
            t.chosen = bag.at == bag.index(i);
            t.far = !focus_.on("Mien") && device_ != Device::Touch;
        }
        t.lit = bag.holds(i) && lit("Mien", i);
        draw_tile(view_, w, catalog_, t);
    }
    for (int i = 0; i < kBeasts; ++i) {
        const std::string w = Focus::name("Bete", i);
        view_.shown(w, herd.holds(i));
        if (!herd.holds(i)) continue;
        const Pedigree& b = *beast(listed("Bete")[size_t(herd.index(i))]);
        draw_mark(w + "_Fond", "Bete", i, herd.at == herd.index(i));
        view_.text(w + "_Nom", b.called());
        view_.text(w + "_Sous", (b.name.empty() ? "" : b.species + " · ") + (b.female ? "femelle" : "mâle") + " · " +
                                    (b.away ? "au relais" : b.expecting ? "attend un petit" : b.dressed ? "équipé" : b.bound ? "lié à toi" : "niveau\u00A0" + number(b.level)));   // ce qui empêche de vendre d'abord
    }
    draw_rail(view_, animals_ ? herd : bag, "RailMien", kBag * 70 - 6 - 60);
    const bool none = animals_ ? !herd.count : !bag.count;
    view_.shown("Mien_Vide", none);
    if (none) view_.text("Mien_Vide", !search_.empty() ? "Rien de ce nom à vendre." : animals_ ? "Aucun animal à vendre. On en apprivoise loin des villes." : "Rien dans ton sac ne se vend aux autres.");

    view_.shown("Offre", !id.empty());
    view_.shown("Offre_Vide", id.empty());
    if (id.empty()) { view_.text("Offre_Vide", "Choisis ce que tu veux vendre."); return; }
    const Pedigree* b = animals_ ? beast(id) : nullptr;
    const ItemInfo& item = catalog_.item(b ? "" : id);
    auto typed = [&](const char* field, long long n) { view_.typed(field, draft_.first == field ? draft_.second : n ? number(n) : ""); };
    draw_thing("Offre", b ? "" : id);
    view_.text("Offre_Nom", b ? b->called() : item.name);
    view_.text("Offre_Genre", b ? certificate(*b).kind : catalog_.rarity(item.rarity) + " · " + catalog_.category(item.category));
    view_.style("Offre_Genre", b ? "common" : item.rarity);
    view_.shown("Offre_Quantite", !b);
    view_.shown("Offre_Certificat", b != nullptr);
    if (b) view_.text("Offre_Certificat", "Robe : " + b->robe + ". " + plural(b->litters, "portée possible", "portées possibles") + ", génération\u00A0" + number(b->generation) + (b->marks.empty() ? "." : ". " + join(b->marks) + "."));
    else {
        view_.text("Quantite_Sur", "sur " + number(held(id)));
        typed("Vente_Nombre", count_);
        view_.style("Quantite_00_Fond", lit("Quantite", 0) ? "Vif" : "Normal");
        draw_button(view_, "Tout", "Tout", count_ < held(id), hovered("Tout"));
    }
    view_.text("Offre_Prix", b ? "Son prix" : count_ > 1 ? "Prix du lot" : "Prix");
    const bool lot = !b && count_ > 1 && price_;
    view_.shown("Prix_Unite", lot);
    if (lot) view_.text("Prix_Unite", each(price_, count_) + "\u00A0or pièce");
    typed("Vente_Prix", price_);
    view_.style("Montant_00_Fond", lit("Montant", 0) ? "Vif" : "Normal");
    static const char* const names[kAdvice] = {"Au plus bas", "Au milieu", "Référence", "Sans délai"};
    view_.text("Conseil_Titre", "Des prix pour t’aider :");
    for (int i = 0; i < kAdvice; ++i) {
        const std::string w = Focus::name("Conseil", i);
        const long long price = advice(i);
        view_.text(w + "_Nom", names[i]);
        view_.text(w + "_Prix", price ? coins(price) : "–");
        view_.style(w + "_Fond", !price ? "Eteint" : price == price_ ? "Actif" : "Normal");
        draw_mark(w + "_Cadre", "Conseil", i);
    }
    view_.text("Fatigue_Compte", number(sold_) + " sur " + number(rules_.tired_after));
    view_.value("Fatigue_Barre", rules_.tired_after ? double(sold_) / double(rules_.tired_after) : 0);
}

// ---------------------------------------------------------------- Mes ventes

void Market::draw_mine() {
    const Zone& z = focus_.zone("Mienne");
    for (int i = 0; i < kSales; ++i) {
        const std::string w = Focus::name("Mienne", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Sale& s = *sale(listed("Mienne")[size_t(z.index(i))]);
        const ItemInfo& item = catalog_.item(s.item);
        draw_mark(w + "_Fond", "Mienne", i, z.at == z.index(i));
        draw_thing(w, s.item);
        view_.text(w + "_Nom", s.animal() ? s.beast.called() : item.name);
        view_.text(w + "_Sous", !s.mine ? "Pour " + s.seller : s.animal() ? s.beast.species + " · niveau\u00A0" + number(s.beast.level) : (s.count > 1 ? "×" + number(s.count) + " · " : "") + catalog_.rarity(item.rarity));
        view_.text(w + "_Unite", each(s.price, s.count));
        view_.text(w + "_Prix", number(s.price));
        view_.text(w + "_Recu", s.mine ? number(s.price - fee(s.price)) : "–");
        const auto others = peers(s.item, s.beast.family);
        const long long before = std::count_if(others.begin(), others.end(), [&](const Sale* o) { return o->id != s.id && o->price * s.count < s.price * o->count; });
        const bool alone = others.empty() || (others.size() == 1 && others[0]->id == s.id);
        view_.text(w + "_Rang", alone ? "seule en vente" : !before ? "la moins chère" : plural(before, "moins chère", "moins chères"));
        view_.style(w + "_Rang", alone ? "Egal" : before ? "Moins" : "Plus");
        view_.text(w + "_Ville", city_name(s.city));
    }
    draw_rail(view_, z, "RailMiennes", kSales * 51 - 4 - 60);
    view_.shown("Miennes_Vide", !z.count);
    if (!z.count) view_.text("Miennes_Vide", search_.empty() ? "Tu ne vends rien en ce moment. L’onglet Vendre montre ce que ton sac peut rapporter." : "Aucune de tes ventes ne porte ce nom.");
}

// ---------------------------------------------------------------- Atelier

void Market::draw_craft() {
    for (int i = 0; i < kJobs; ++i) {
        const std::string w = Focus::name("Metier", i);
        view_.text(w + "_Nom", kTrade[i].name);
        view_.image(w + "_Icone", kTrade[i].icon);
        view_.style(w + "_Fond", job_ == i ? "Actif" : "Normal");
        draw_mark(w + "_Cadre", "Metier", i);
    }
    auto job = crafts_.find(kTrade[job_].id);
    if (job == crafts_.end()) view_.text("Metier_Texte", number(ready_) + (ready_ > 1 ? " recettes à ta portée" : " recette à ta portée"));
    else view_.text("Metier_Texte", "Niveau\u00A0" + number(job->second.level) + ", le suivant dans " + plural(std::max(0LL, job->second.next - job->second.done), "recette", "recettes"));
    view_.style("Faisable_00_Bascule_Etat", doable_ ? "Oui" : "Non");
    draw_mark("Faisable_00_Fond", "Faisable", 0);

    const Zone& z = focus_.zone("Recette");
    for (int i = 0; i < kRecipes; ++i) {
        const std::string w = Focus::name("Recette", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Recipe& r = *recipe(listed("Recette")[size_t(z.index(i))]);
        const Can c = can(r);
        draw_mark(w + "_Fond", "Recette", i, z.at == z.index(i));
        draw_thing(w, r.item);
        view_.text(w + "_Nom", times(catalog_.item(r.item).name, r.makes));
        view_.text(w + "_Sous", std::string(trade(r.job)) + (r.skill > 1 ? " · niveau\u00A0" + number(r.skill) : ""));
        view_.text(w + "_Faisable", c.times ? number(c.times) + "\u00A0fois" : "–");
        view_.style(w + "_Faisable", c.times ? "Plus" : "Egal");
        view_.text(w + "_Manque", c.brief);
    }
    draw_rail(view_, z, "RailRecettes", kRecipes * 51 - 4 - 60);
    view_.shown("Recettes_Vide", !z.count);
    if (!z.count) view_.text("Recettes_Vide", !search_.empty() ? "Aucune recette ne porte ce nom, ni n’emploie cette matière." : doable_ ? "Rien à ta portée pour l’instant. Montre toutes les recettes pour voir ce qui manque." : "Aucune recette connue.");

    const Recipe* plan = recipe(chosen());
    view_.shown("Plan", plan != nullptr);
    if (!plan) return;
    const ItemInfo& made = catalog_.item(plan->item);
    view_.text("Plan_Nom", times(made.name, plan->makes));
    view_.text("Plan_Sous", "Ce qu’il faut pour une fois");
    for (int i = 0; i < kNeeds; ++i) {
        const std::string w = Focus::name("Matiere", i);
        const bool on = i < int(plan->needs.size());
        view_.shown(w, on);
        if (!on) continue;
        const auto& [item, qty] = plan->needs[size_t(i)];
        const long long have = held(item);
        draw_mark(w + "_Fond", "Matiere", i);
        draw_thing(w, item);
        view_.text(w + "_Nom", catalog_.item(item).name);
        view_.text(w + "_Sous", have >= qty ? "Dans ton sac : " + number(have) : have ? "Il en manque " + number(qty - have) : "Tu n’en as pas");
        view_.text(w + "_Nombre", number(std::min(have, qty)) + " / " + number(qty));
        view_.style(w + "_Nombre", have >= qty ? "Plus" : "Moins");
        view_.image(w + "_Etat", have >= qty ? "UI/ICO_Coche" : "UI/ICO_Loupe");
    }
    const auto known = crafts_.find(plan->job);
    const int skill = known == crafts_.end() ? 1 : known->second.level;
    const Fact lines[kLines] = {{"Or demandé", coins(plan->gold), gold_ < plan->gold ? -1 : 0},
                                {std::string("Métier : ") + trade(plan->job), "niveau\u00A0" + number(plan->skill) + (skill < plan->skill ? ", tu as " + number(skill) : ""), skill < plan->skill ? -1 : 0},
                                {"Ton niveau", number(made.min_level) + (level_ < made.min_level ? ", tu as " + number(level_) : ""), level_ < made.min_level ? -1 : 0}};
    for (int i = 0; i < kLines; ++i) draw_fact(view_, Focus::name("PlanLigne", i), i < 2 || made.min_level > 1 ? &lines[i] : nullptr);
}

// ---------------------------------------------------------------- Hors des villes

void Market::draw_cities() {
    view_.text("Dehors_Texte", "Ici, personne n’achète ni ne vend. Tes ventes en cours et l’atelier, eux, te suivent partout.");
    for (int i = 0; i < kCities; ++i) {
        const std::string w = Focus::name("Ville", i);
        const bool on = i < int(rules_.cities.size());
        view_.shown(w, on);
        if (!on) continue;
        const City& c = rules_.cities[size_t(i)];
        draw_mark(w + "_Cadre", "Ville", i);
        view_.text(w + "_Nom", c.name);
        view_.text(w + "_Texte", c.text);
        view_.text(w + "_Lieux", "Marché : " + join(c.places));
        for (int k = 0; k < kWares; ++k) {
            const std::string b = w + "_Bon" + std::to_string(k);
            const std::string item = k < int(c.wares.size()) ? c.wares[size_t(k)] : "";
            view_.text(b + "_Nom", catalog_.item(item).name);
            if (!item.empty()) view_.image(b + "_Icone", icon(item));
        }
    }
}

// ---------------------------------------------------------------- Colonne de droite

Detail Market::certificate(const Pedigree& b) const {
    Detail d;
    d.title = b.called();
    d.image = "UI/ICO_Patte";
    d.kind = (b.name.empty() ? "" : b.species + " · ") + (b.female ? "femelle" : "mâle") + " · niveau\u00A0" + number(b.level) + (b.unique ? " · seul de son genre" : "");
    d.facts = {{"Robe", b.robe, 0}};
    if (!b.form.empty()) d.facts.push_back({"Mue", b.form, 0});
    d.facts.push_back({"Portées possibles", number(b.litters) + ", génération\u00A0" + number(b.generation), 0});
    const std::string ride[] = {"×" + decimal(b.speed, 2), decimal(b.breath, 1) + "\u00A0s", plural(b.cargo, "bagage", "bagages"), "+" + decimal(100 * b.calm, 1) + "\u00A0%"};   // dans l'ordre des aptitudes
    for (size_t i = 0; i < b.genes.size(); ++i) {
        const Pedigree::Gene& g = b.genes[i];
        d.facts.push_back({g.name, (b.speed > 0 && i < std::size(ride) ? ride[i] + " · " : "") + "gènes " + number(g.a) + " et " + number(g.b) + " sur " + number(b.gene_max), 0});
    }
    const long long marks = static_cast<long long>(b.marks.size());
    if (marks) d.facts.push_back({"Vécu", marks > 1 ? plural(marks, "empreinte", "empreintes") : b.marks[0], 0});
    if (marks > 1) d.text = join(b.marks) + ". ";
    if (b.speed <= 0) d.text += "Il te suit, il ne se monte pas. ";
    if (b.inbreeding > 0) d.text += "Parents proches : aptitudes réduites de " + decimal(100 * b.inbreeding, 1) + "\u00A0%.";
    if (!b.adult) d.warning = "Encore jeune : il ne se monte pas avant d’être adulte.";
    return d;
}

Detail Market::describe(const std::string& id) const {
    const ItemInfo& item = catalog_.item(id);
    Detail d;
    d.item = id;
    d.kind = catalog_.rarity(item.rarity) + " · " + catalog_.category(item.category);
    if (!item.class_id.empty()) d.kind += " · " + catalog_.class_name(item.class_id);
    if (item.min_level > 1) d.facts.push_back({"Niveau demandé", number(item.min_level), item.min_level > level_ ? -1 : 0});
    if (item.item_level) d.facts.push_back({"Niveau de l’objet", number(item.item_level), 0});
    std::vector<std::string> uses;
    for (auto& [key, r] : rules_.recipes) for (auto& n : r.needs) if (n.first == id) uses.push_back(catalog_.item(r.item).name);
    const size_t more = uses.size() > 4 ? uses.size() - 3 : 0;                   // au-delà de quatre : trois noms, et combien d'autres
    if (more) uses.resize(3);
    if (!uses.empty()) d.text = "Sert à fabriquer : " + join(uses) + (more ? " et " + number(static_cast<long long>(more)) + " autres." : ".");
    if (item.min_level > level_) d.warning = "Trop haut pour toi : tu es au niveau\u00A0" + number(level_) + ".";
    return d;
}

void Market::account(const std::vector<Fact>& lines, const std::string& total, const std::string& value) {
    for (int i = 0; i < kLines; ++i) draw_fact(view_, Focus::name("CompteLigne", i), i < int(lines.size()) ? &lines[size_t(i)] : nullptr);
    view_.text("Total_Nom", total);
    view_.text("Total_Valeur", value);
}

void Market::draw_choice() {
    const std::string id = chosen(), why = blocked();
    const bool selling = tab_ == Tab::Sell;
    view_.shown("Droite", !outside());
    view_.shown("Compte", !id.empty());
    view_.shown("Action_00", !id.empty());
    view_.shown("Fiche_Vide", id.empty() && !selling);
    view_.shown("Pairs", selling && !id.empty());
    std::string note, action, tone = "Calme";
    if (id.empty()) {
        view_.text("Fiche_Vide", tab_ == Tab::Buy ? "La fiche d’une vente s’affiche ici." : tab_ == Tab::Counter ? "La fiche d’un objet s’affiche ici." : tab_ == Tab::Mine ? "Ce que tu mets en vente se retrouve ici." : "La fiche de l’objet à fabriquer s’affiche ici.");
        draw_detail(view_, "Fiche", catalog_, nullptr);
    } else if (tab_ == Tab::Buy || tab_ == Tab::Mine) {
        const Sale& s = *sale(id);
        Detail d = s.animal() ? certificate(s.beast) : describe(s.item);
        if (!s.animal()) {
            std::vector<Fact> facts;
            if (s.count > 1) facts.push_back({"Quantité", number(s.count), 0});
            if (s.count > 1) facts.push_back({"À l’unité", each(s.price, s.count) + "\u00A0or", 0});
            long long by = 0;
            const bool known = gap(s, by);
            facts.push_back({"Valeur de référence", known ? coins(catalog_.item(s.item).price) + (by ? "  (" + apart(by) + ")" : "") : "inconnue", known && by ? by < 0 ? 1 : -1 : 0});
            if (s.dear > 0) d.text.clear();                                       // la raison prend la place de ce qui n'aide pas à juger le prix
            else if (tab_ == Tab::Buy && held(s.item)) facts.push_back({"Déjà dans ton sac", number(held(s.item)), 0});
            d.facts.insert(d.facts.begin(), facts.begin(), facts.end());
        }
        if (tab_ == Tab::Buy) {
            const long long way = courier(s);
            if (!s.animal()) d.text = "Vendeur : " + s.seller + ", à " + city_name(s.city) + "." + (d.text.empty() ? "" : " ") + d.text;
            account({{"Prix", coins(s.price), 0}, {"Coursier", way ? "depuis " + city_name(s.city) + ", " + coins(way) : s.city == city_ ? "aucun, sur place" : "aucun, villes voisines", 0}}, "Total", coins(s.price + way));
            action = "Acheter, " + coins(s.price + way);
            note = "Il te restera " + coins(gold_ - s.price - way) + ".";
            if (s.dear > 0) {
                tone = "Attention";
                note = (repeated(s) ? "Avec cet achat, tu auras payé à ce vendeur plus de " + coins(rules_.usual.free) + " au-dessus de la valeur en " + plural(rules_.usual.days, "jour", "jours") : "Prix bien au-dessus de l’habitude") + " : " + counted(s);
            }
        } else {
            if (s.mine) account({{"Prix demandé", coins(s.price), 0}, {"Part du port, " + percent(bps()), "−" + coins(fee(s.price)), 0}}, "Pour toi", coins(s.price - fee(s.price)));
            else account({{"Prix demandé", coins(s.price), 0}}, "Pour", s.seller);
            action = "Reprendre";
            const std::string later = s.mine ? tired(s.price, own_) : "";
            note = later.empty() ? "Elle reste en vente tant que tu veux." : "Seulement " + later + raised();
            if (s.mine && s.dear > 0) {
                tone = hopeless(s.dear) ? "Alerte" : "Attention";
                note = beyond(s.dear, s.price, true) + (later.empty() ? "" : " " + note);
            }
        }
        draw_detail(view_, "Fiche", catalog_, &d);
    } else if (tab_ == Tab::Counter) {
        const ItemInfo& item = catalog_.item(id);
        Detail d = describe(id);
        const long long have = held(id);
        d.facts.insert(d.facts.begin(), {"Dans ton sac", number(have), 0});
        if (to_port_) {
            const auto [low, high] = buyback_range(id);
            const long long count = high >= low ? high : have;
            const auto others = peers(id, "");
            account({{"Valeur de référence", coins(item.price), 0}, {"Le port en donne", percent(std::llround(rules_.buyback * 10000)), 0}, {"Au marché, à l’unité", others.empty() ? "aucune vente" : "dès " + each(others[0]->price, others[0]->count) + "\u00A0or", 0}},
                    count > 1 ? "Pour " + number(count) : "Pour un", coins(buyback(id, count)));
            action = "Vendre au port";
            if (count < have) note = "Sa bourse du jour n’en prend pas plus de\u00A0" + number(count) + ".";
        } else {
            const Shelf& s = *shelf(id);
            account({{"Valeur de référence", coins(item.price), 0}, {s.special ? "Spécialité de la ville" : "Remise", s.price < item.price ? apart(std::llround(100.0 * double(s.price) / double(item.price)) - 100) : "aucune", s.price < item.price ? 1 : 0}}, "À l’unité", coins(s.price));
            action = "Acheter au port";
            const long long most = std::min(rules_.shop_max, gold_ / s.price);
            note = "Ta bourse en paie " + number(most) + (most == rules_.shop_max ? " d’un coup." : ".");
        }
        draw_detail(view_, "Fiche", catalog_, &d);
    } else if (selling) {
        draw_detail(view_, "Fiche", catalog_, nullptr);
        const long long over = excess();
        const Pedigree* b = animals_ ? beast(id) : nullptr;
        const auto others = peers(b ? "" : id, b ? b->family : "");
        view_.text("Pairs_Texte", others.empty() ? "" : plural(static_cast<long long>(others.size()), "vente", "ventes") + (b ? " de la même espèce" : ", prix à l’unité"));
        view_.shown("Pairs_Vide", others.empty());
        if (others.empty()) view_.text("Pairs_Vide", b ? "Personne ne vend cette espèce. À toi de donner le ton." : "Personne n’en vend. À toi de donner le ton.");
        for (int i = 0; i < kPeers; ++i) {
            const std::string w = Focus::name("Pair", i);
            const bool on = i < int(others.size()) && i < (over ? 4 : kPeers);   // la raison prend la place des dernières
            view_.shown(w, on);
            if (!on) continue;
            const Sale& s = *others[size_t(i)];
            view_.text(w + "_Nom", b ? s.beast.called() : s.seller);
            view_.text(w + "_Nombre", b ? "niv.\u00A0" + number(s.beast.level) : "×" + number(s.count));
            view_.text(w + "_Unite", each(s.price, s.count) + "\u00A0or");
        }
        const long long part = fee(price_);
        account({{"Dépôt, payé maintenant", coins(rules_.deposit), 0}, {"Prix demandé", price_ ? coins(price_) : "–", 0}, {"Part du port, " + percent(bps()), price_ ? "−" + coins(part) : "–", bps() > rules_.fee_bps ? -1 : 0}}, "Pour toi", price_ ? coins(price_ - part) : "–");
        action = "Mettre en vente";
        note = over ? beyond(over, price_, false) : "Versé dans ta bourse une fois vendu.";
        if (over) tone = hopeless(over) ? "Alerte" : "Attention";
    } else {
        const Recipe& r = *recipe(id);
        const Can c = can(r);
        Detail d = describe(r.item);
        d.facts.insert(d.facts.begin(), {"Dans ton sac", number(held(r.item)), 0});
        d.warning.clear();
        const auto others = peers(r.item, "");
        const ItemInfo& item = catalog_.item(r.item);
        account({{"Valeur de référence", item.price ? coins(item.price) : "inconnue", 0}, {"Au marché, à l’unité", others.empty() ? "aucune vente" : "dès " + each(others[0]->price, others[0]->count) + "\u00A0or", 0}}, "Tu peux en faire", c.times ? number(c.times * r.makes) : "0");
        action = "Fabriquer";
        if (c.times == rules_.craft_max) note = "Pas plus de " + number(rules_.craft_max) + " fois d’un coup.";
        draw_detail(view_, "Fiche", catalog_, &d);
    }
    const std::string& said = why.empty() ? note : why;
    view_.shown("Raison", !id.empty() && !said.empty());
    if (!id.empty() && !said.empty()) { view_.text("Raison", said); view_.style("Raison", why.empty() ? tone : "Alerte"); }
    if (!id.empty()) draw_button(view_, "Action_00", action, why.empty(), lit("Action", 0));
}

// ---------------------------------------------------------------- Ensemble

void Market::draw_place() {
    view_.text("Lieu_Nom", city_.empty() ? "Hors des villes" : city_name(city_));
    view_.text("Bourse_Or", number(gold_));
    for (int i = 0; i < kTabs; ++i) draw_tab(view_, Focus::name("Onglet", i), kTab[i].name, kTab[i].icon, int(tab_) == i, lit("Onglet", i));
    for (const char* w : {"Lieu_Texte", "Pied"}) view_.shown(w, notice_.empty());   // la réponse du serveur prend leur place
    view_.shown("Cherche", !outside());
    view_.typed("Recherche", search_);
    std::string foot;
    if (tab_ == Tab::Buy && !outside()) { const int n = focus_.zone("Vente").count; foot = filtered() ? number(n) + " sur " + plural(all_, "vente", "ventes") : plural(all_, "vente", "ventes"); }
    else if (tab_ == Tab::Mine || (tab_ == Tab::Sell && !outside())) foot = plural(own_, "vente en cours", "ventes en cours") + " sur " + number(rules_.sales_max);
    view_.text("Pied", foot);
}

// Tout ce qui dépend de l'heure, et rien d'autre : tick() ne rappelle que cette fonction.
void Market::draw_times() {
    std::string near;
    long long until = 0;
    int count = 0;
    for (auto& [id, end] : met_) if (end > now_) { near += (count++ ? ", " : "") + city_name(id); until = count == 1 ? end : std::min(until, end); }
    const City* here = city(city_);
    view_.text("Lieu_Texte", count ? near + (count > 1 ? " touchent" : " touche") + " la ville encore " + duration(until - now_) + " : pas de coursier" : here ? here->text : "Le marché attend dans les villes.");
    if (outside()) return;
    if (tab_ == Tab::Buy || tab_ == Tab::Mine) {
        const char* zone = tab_ == Tab::Buy ? "Vente" : "Mienne";
        const Zone& z = focus_.zone(zone);
        for (int i = 0; i < kSales; ++i) if (z.holds(i)) if (const Sale* s = sale(listed(zone)[size_t(z.index(i))])) view_.text(Focus::name(zone, i) + "_Depuis", age(now_ - s->since));
    } else if (tab_ == Tab::Counter) {
        std::string text = till_.week > 0 ? "Elle se remplit dans " + duration(kDay - now_ % kDay) + "." : "Elle a donné toute sa semaine et rouvre dans " + duration(kWeek - now_ % kWeek) + ".";
        if (!till_.known) text = "Le port te connaît mal et n’ouvre qu’un peu sa bourse. Une quête ou un donjon terminé l’ouvre en entier pour " + number(rules_.known_days) + " jours.";
        view_.text("Bourse_Texte", text);
    } else if (tab_ == Tab::Sell && !chosen().empty()) {
        const std::string left = duration(kWeek - now_ % kWeek);
        view_.text("Fatigue_Texte", sold_ < rules_.tired_after ? "Le port prend " + percent(rules_.fee_bps) + " du prix, et " + percent(rules_.tired_bps) + " à partir de la " + number(rules_.tired_after + 1) + "e vente conclue dans la semaine. Le compte repart de zéro dans " + left + "."
                                                              : "Tu as conclu tes " + number(rules_.tired_after) + " ventes au tarif normal : le port prend " + percent(rules_.tired_bps) + " au lieu de " + percent(rules_.fee_bps) + ". Le compte repart de zéro dans " + left + ".");
    }
}

std::vector<std::pair<Act, std::string>> Market::help() const {
    std::vector<std::pair<Act, std::string>> out;
    const bool ready = !chosen().empty();
    if (outside()) out.push_back({Act::Accept, "Voir la carte"});
    else if (focus_.on("Quantite") || focus_.on("Montant")) {
        out = {{Act::Accept, "Écrire"}, {Act::Left, "Moins"}, {Act::Right, "Plus"}, {Act::PageDown, "Bien moins"}, {Act::PageUp, "Bien plus"}, {Act::Back, "Retour au sac"}};
        return out;
    } else if (focus_.on("Rayon") || focus_.on("Rarete") || focus_.on("Metier") || focus_.on("Faisable")) out.push_back({Act::Accept, "Filtrer"});
    else if (focus_.on("Colonne")) out.push_back({Act::Accept, "Trier"});
    else if (focus_.on("Conseil") || focus_.on("Genre")) out.push_back({Act::Accept, "Choisir"});
    else if (focus_.on("Matiere")) out.push_back({Act::Accept, "Chercher au marché"});
    else if (ready && tab_ == Tab::Sell) out.push_back({Act::Accept, focus_.on("Action") ? "Mettre en vente" : "Fixer le prix"});
    else if (ready) out.push_back({Act::Accept, tab_ == Tab::Buy ? "Acheter" : tab_ == Tab::Counter ? to_port_ ? "Vendre au port" : "Acheter" : tab_ == Tab::Mine ? "Reprendre" : "Fabriquer"});
    out.push_back({Act::NextTab, "Onglet suivant"});
    if (!outside()) {
        if (tab_ == Tab::Buy) out.push_back({Act::Alt1, "Trier"});
        if (tab_ == Tab::Sell) out.push_back({Act::Alt1, animals_ ? "Objets" : "Animaux"});
        if (tab_ == Tab::Craft) out.push_back({Act::Alt1, doable_ ? "Tout montrer" : "Faisables"});
        out.push_back({Act::Alt2, "Chercher"});
        if (tab_ == Tab::Buy && filtered()) out.push_back({Act::Alt3, "Tout montrer"});
    }
    out.push_back({Act::Back, in_form() ? "Retour au sac" : search_.empty() ? "Fermer" : "Effacer"});
    return out;
}

void Market::draw() {
    draw_place();
    const bool out = outside();
    view_.shown("PageDehors", out);
    view_.shown("PageAcheter", !out && tab_ == Tab::Buy);
    view_.shown("PageComptoir", !out && tab_ == Tab::Counter);
    view_.shown("PageVendre", !out && tab_ == Tab::Sell);
    view_.shown("PageMiennes", tab_ == Tab::Mine);
    view_.shown("PageAtelier", tab_ == Tab::Craft);
    if (out) draw_cities();
    else if (tab_ == Tab::Buy) draw_buy();
    else if (tab_ == Tab::Counter) draw_counter();
    else if (tab_ == Tab::Sell) draw_sell();
    else if (tab_ == Tab::Mine) draw_mine();
    else draw_craft();
    draw_choice();
    draw_times();
    draw_hints(help());
}

}  // namespace aelyra::ui
