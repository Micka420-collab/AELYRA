// Change le nombre d'échantillons par seconde d'un son : un micro en donne souvent 44 100 ou 16 000, la voix en veut 48 000.
#pragma once
#include <cstddef>
#include <cstdint>
#include <vector>

namespace aelyra::voice {

// Sinus cardinal fenêtré, trente-deux points par échantillon. Retard : seize échantillons d'entrée.
class Rate {
public:
    Rate(int from, int to);
    bool ok() const { return !table_.empty(); }
    void run(const float* in, size_t n, std::vector<float>& out);  // ajoute à `out`
    void reset();

private:
    static constexpr int kTaps = 32, kPhases = 256;
    int64_t from_, to_, part_ = 0;       // place du prochain dans `past_` : `at_`, plus `part_` sur `to_`. Rien ne s'arrondit
    size_t at_ = 0;
    std::vector<float> table_, past_;
};

}  // namespace aelyra::voice
