// Le codec de la voix par libopus (RFC 6716), celui que porte aussi le moteur Unreal.
#pragma once
#include "codec.h"

namespace aelyra::voice {

constexpr int kBitrate = 24000;       // bits par seconde d'une voix, budget de design/data/voice.json

// Rien si la bibliothèque manque de mémoire, ou si elle est trop ancienne pour recevoir le son de quelqu'un d'autre.
std::unique_ptr<Encoder> opus_encoder();
std::unique_ptr<Decoder> opus_decoder();
bool opus_recent(const char* version);  // « libopus 1.4 » : oui

}  // namespace aelyra::voice
