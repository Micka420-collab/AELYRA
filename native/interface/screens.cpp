#include "screens.h"

#include "atlas.h"
#include "bank.h"
#include "estates.h"
#include "guild.h"
#include "home.h"
#include "inventory.h"
#include "journal.h"
#include "loom.h"
#include "market.h"
#include "mounts.h"
#include "settings.h"

namespace aelyra::ui {

namespace {
template <class T> std::unique_ptr<Screen> make(const Catalog& catalog) { return std::make_unique<T>(catalog); }
template <> std::unique_ptr<Screen> make<Loom>(const Catalog& catalog) { return Loom::fits(catalog) ? std::make_unique<Loom>(catalog) : nullptr; }   // sans ses cinq arbres, pas d'écran
struct Entry { const char* id; std::unique_ptr<Screen> (*make)(const Catalog&); };
// Une ligne par écran, dans l'ordre alphabétique des noms.
constexpr Entry kScreens[] = {
    {"Banque", make<Bank>},
    {"Carte", make<Atlas>},
    {"Competences", make<Loom>},
    {"Demeure", make<Home>},
    {"Domaines", make<Estates>},
    {"Guilde", make<Guild>},
    {"Inventaire", make<Inventory>},
    {"Journal", make<Journal>},
    {"Marche", make<Market>},
    {"Montures", make<Mounts>},
    {"Reglages", make<Settings>},
};
}  // namespace

const std::vector<std::string>& screen_ids() {
    static const std::vector<std::string> ids = [] {
        std::vector<std::string> out;
        for (auto& e : kScreens) out.push_back(e.id);
        return out;
    }();
    return ids;
}

std::unique_ptr<Screen> make_screen(const std::string& id, const Catalog& catalog) {
    for (auto& e : kScreens) if (id == e.id) return e.make(catalog);
    return nullptr;
}

}  // namespace aelyra::ui
