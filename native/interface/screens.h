// Registre des écrans : le navigateur, les essais et Unreal les ouvrent par leur nom.
#pragma once
#include <memory>
#include <string>
#include <vector>

#include "catalog.h"
#include "ui.h"

namespace aelyra::ui {

const std::vector<std::string>& screen_ids();
std::unique_ptr<Screen> make_screen(const std::string& id, const Catalog& catalog);   // nul si le nom est inconnu

}  // namespace aelyra::ui
