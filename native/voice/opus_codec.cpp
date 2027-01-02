#include "opus_codec.h"

#include <algorithm>
#include <cmath>

#if __has_include(<opus/opus.h>)
#include <opus/opus.h>
#else
#include <opus.h>
#endif

namespace aelyra::voice {

namespace {

constexpr int kCount = int(kFrame);

// Le son des autres vient du réseau : rien d'illisible ni de trop fort ne sort d'ici.
void tidy(float* pcm) { for (size_t i = 0; i < kFrame; ++i) pcm[i] = std::isfinite(pcm[i]) ? std::clamp(pcm[i], -1.f, 1.f) : 0.f; }

class Out final : public Encoder {
public:
    explicit Out(OpusEncoder* e) : e_(e) {
        opus_encoder_ctl(e_, OPUS_SET_BITRATE(kBitrate));
        opus_encoder_ctl(e_, OPUS_SET_VBR(1));
        opus_encoder_ctl(e_, OPUS_SET_VBR_CONSTRAINT(1));     // la longueur d'un paquet ne trahit pas trop ce qui se dit
        opus_encoder_ctl(e_, OPUS_SET_SIGNAL(OPUS_SIGNAL_VOICE));
        opus_encoder_ctl(e_, OPUS_SET_COMPLEXITY(8));
        opus_encoder_ctl(e_, OPUS_SET_DTX(0));                // un silence s'envoie aussi : sans tranche, le relais ferme la phrase
        opus_encoder_ctl(e_, OPUS_SET_INBAND_FEC(1));         // chaque tranche porte une copie légère de la précédente
        expect_loss(0);
    }
    ~Out() override { opus_encoder_destroy(e_); }
    std::string encode(const float* pcm) override {
        unsigned char to[kMostOpus];
        const opus_int32 n = opus_encode_float(e_, pcm, kCount, to, opus_int32(sizeof to));
        return n > 0 ? std::string(reinterpret_cast<const char*>(to), size_t(n)) : std::string();
    }
    // Celui qui parle ne connaît pas les pertes de chaque auditeur : il compte toujours sur un réseau moyen.
    void expect_loss(float part) override { opus_encoder_ctl(e_, OPUS_SET_PACKET_LOSS_PERC(std::clamp(int(std::lround(part * 100)), 10, 30))); }
    void reset() override { opus_encoder_ctl(e_, OPUS_RESET_STATE); }

private:
    OpusEncoder* e_;
};

class In final : public Decoder {
public:
    explicit In(OpusDecoder* d) : d_(d) {}
    ~In() override { opus_decoder_destroy(d_); }
    bool decode(std::string_view opus, float* pcm) override { return read(opus, pcm, 0); }
    bool rescue(std::string_view next, float* pcm) override { return read(next, pcm, 1); }
    void guess(float* pcm) override {
        if (opus_decode_float(d_, nullptr, 0, pcm, kCount, 0) != kCount) std::fill(pcm, pcm + kFrame, 0.f);
        tidy(pcm);
    }
    void reset() override { opus_decoder_ctl(d_, OPUS_RESET_STATE); }

private:
    OpusDecoder* d_;
    bool read(std::string_view opus, float* pcm, int copy) {
        if (opus.empty() || opus.size() > kMostOpus) return false;
        if (opus_decode_float(d_, reinterpret_cast<const unsigned char*>(opus.data()), opus_int32(opus.size()), pcm, kCount, copy) != kCount) return false;
        tidy(pcm);
        return true;
    }
};

// Une bibliothèque qui ne dit pas son numéro est refusée, sauf si celui qui compile l'a lu ailleurs, comme AelyraRuntime.Build.cs.
#ifndef AELYRA_OPUS_VERSION
#define AELYRA_OPUS_VERSION opus_get_version_string()
#endif
bool usable() { static const bool ok = opus_recent(AELYRA_OPUS_VERSION); return ok; }

}  // namespace

// La 1.1.4 corrige une lecture hors de la mémoire permise, qu'un paquet forgé exprès pouvait provoquer.
// https://opus-codec.org/release/stable/2017/01/20/libopus-1_1_4.html
bool opus_recent(const char* version) {
    int v[3] = {}, at = -1;
    bool digit = false;
    for (const char* c = version ? version : ""; *c && at < 3; ++c) {
        const bool d = *c >= '0' && *c <= '9';
        if (d && !digit && ++at >= 3) break;
        if (d) v[at] = std::min(9999, v[at] * 10 + (*c - '0'));
        else if (at >= 0 && *c != '.') break;                 // « 1.4-rc1 » : la suite ne compte plus
        digit = d;
    }
    return v[0] != 1 ? v[0] > 1 : v[1] != 1 ? v[1] > 1 : v[2] >= 4;
}

std::unique_ptr<Encoder> opus_encoder() {
    int error = OPUS_OK;
    OpusEncoder* e = usable() ? opus_encoder_create(kRate, 1, OPUS_APPLICATION_VOIP, &error) : nullptr;
    return e && error == OPUS_OK ? std::make_unique<Out>(e) : nullptr;
}
std::unique_ptr<Decoder> opus_decoder() {
    int error = OPUS_OK;
    OpusDecoder* d = usable() ? opus_decoder_create(kRate, 1, &error) : nullptr;
    return d && error == OPUS_OK ? std::make_unique<In>(d) : nullptr;
}

}  // namespace aelyra::voice
