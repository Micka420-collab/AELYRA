// Le codec de la voix, vu du reste. Une seule forme de son partout : 48 000 échantillons par seconde, une voix, des tranches de
// vingt millisecondes. Le relais refuse toute autre forme.
#pragma once
#include <cstddef>
#include <functional>
#include <memory>
#include <string>
#include <string_view>

namespace aelyra::voice {

constexpr int kRate = 48000;
constexpr size_t kFrame = 960;        // échantillons d'une tranche
constexpr int kSliceMs = 20;
constexpr size_t kMostOpus = 200;     // octets d'une tranche, comme dans le contrat

struct Encoder {
    virtual ~Encoder() = default;
    virtual std::string encode(const float* pcm) = 0;                   // une tranche ; vide si le codec refuse
    virtual void expect_loss(float part) = 0;                           // de 0 à 1 : combien de tranches se perdent en route
    virtual void reset() = 0;                                           // une autre phrase commence
};
struct Decoder {
    virtual ~Decoder() = default;
    virtual bool decode(std::string_view opus, float* pcm) = 0;         // une tranche entière ; faux si elle est illisible
    virtual bool rescue(std::string_view next, float* pcm) = 0;         // la tranche perdue, d'après la copie que porte la suivante
    virtual void guess(float* pcm) = 0;                                 // la tranche perdue, d'après ce qui précède
    virtual void reset() = 0;
};
using Decoders = std::function<std::unique_ptr<Decoder>()>;

}  // namespace aelyra::voice
