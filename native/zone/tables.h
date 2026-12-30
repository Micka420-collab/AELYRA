// Lecture des données depuis un dossier, pour les essais et les outils. Unreal lit les siennes par son propre système de fichiers.
#pragma once
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <string>

#include "zone/library.h"

namespace aelyra {

inline std::string slurp(const std::filesystem::path& path) {
    std::ifstream in(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

inline std::map<std::string, std::string> read_tables(const std::filesystem::path& dir) {
    std::map<std::string, std::string> out;
    for (auto name : Library::files()) out[name] = slurp(dir / (std::string(name) + ".json"));
    std::error_code gone;
    for (auto& entry : std::filesystem::directory_iterator(dir / "quest_scripts", gone))
        if (entry.path().extension() == ".json") out["quest_scripts/" + entry.path().stem().string()] = slurp(entry.path());
    return out;
}

}  // namespace aelyra
