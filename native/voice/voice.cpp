#include "voice.h"

#include <algorithm>

namespace aelyra::voice {

namespace {

constexpr uint64_t kPulse = 5000, kPulseTalking = 1000;  // un pouls par seconde en parlant : les pertes se mesurent alors
constexpr uint64_t kFirstCall = 100, kLastCall = 1000;   // le relais apprend notre place un peu après nous : on insiste
constexpr uint64_t kSilent = 12000;                      // deux pouls sans réponse, et de la marge
constexpr uint64_t kMicOpens = 3000, kMicStops = 250;    // un micro qui ne donne rien : à l'ouverture, puis en pleine phrase
constexpr uint64_t kComing = 100;                        // tant qu'il s'ouvre, l'annonce se répète : sans elle, le relais oublierait

}  // namespace

struct Voice::Ear {
    Voice& voice;
    uint64_t now;
    template <class M> void operator()(const M& m) { voice.on(now, m); }
};

Voice::Voice(std::unique_ptr<Encoder> encoder, Decoders decoders) : mouth(std::move(encoder)), ears(std::move(decoders)) {}

template <class M> void Voice::send(const M& message) {
    if (!seal_) return;
    std::string packet = seal_->shut(net::encode(message));
    if (!packet.empty()) out.push_back(std::move(packet));
}

void Voice::open(uint64_t now, uint32_t seat, const Key& key) {
    if (seal_ && seal_->is(seat, key)) return;           // la même place, redite : rien ne s'interrompt
    close();
    const uint32_t clock = uint32_t(now);
    seal_.emplace(key, seat, Seal::Person, int32_t(spent_ - clock) > 0 ? spent_ : clock);
    // Le compte des tranches suit l'heure. Ceux qui nous entendent encore sous le même numéro, après une coupure, verraient sinon
    // nos premiers mots comme des doubles de ceux d'avant.
    at_ = uint16_t(now / kSliceMs);
    wait_ = kFirstCall;
    pulse(now, 0);
}

void Voice::close() {
    mouth.cut();
    mouth.out.clear();
    ears.clear();
    if (seal_) spent_ = seal_->sent();
    seal_.reset();
    out.clear();
    before_.clear();
    last_.clear();
    coming_ = false;
    ready_ = false;
    twice_ = true;
    lost_ = 0;
    trip_ = 0;
    held_ = net::VoiceHeld::Free;
}

void Voice::pulse(uint64_t now, uint64_t token) {
    net::talk_up::Pulse m;
    m.t = t_ = uint16_t(now);
    m.token = token;
    m.ears = channels_;
    pulse_at_ = now;
    timed_ = false;
    send(m);
}

void Voice::receive(uint64_t now, std::string_view packet) {
    std::string message;
    if (seal_ && seal_->open(packet, message)) net::talk_down::decode(message, Ear{*this, now});
}

// Il demande si nous sommes bien à cette adresse. Répondre d'ici le prouve.
void Voice::on(uint64_t now, const net::talk_down::Check& m) { pulse(now, m.token); }

void Voice::on(uint64_t now, const net::talk_down::Pulse& m) {
    ready_ = true;
    answer_at_ = now;
    if (m.t == t_ && !timed_) {
        timed_ = true;
        const uint32_t trip = uint16_t(uint16_t(now) - m.t);
        trip_ = trip_ ? (trip_ * 3 + trip) / 4 : trip;
    }
    lost_ = float(m.lost) / 255;
    twice_ = lost_ > (twice_ ? .008f : .015f);
    mouth.expect_loss(lost_);
    if (!asked_ || int16_t(m.t - since_) < 0) return;                    // parle d'une phrase d'avant
    if (m.held != net::VoiceHeld::Free || mouth.open()) held_ = m.held;  // un refus venu après un mot très court se dit encore
    // Ce refus ne changera pas pendant cette phrase : le micro se ferme, et il faudra appuyer de nouveau. Être nulle part peut
    // ne durer qu'un instant, au passage d'une zone à l'autre.
    if (held_ != net::VoiceHeld::Free && held_ != net::VoiceHeld::Nowhere) cut(now);
}

void Voice::on(uint64_t now, const net::talk_down::Mix& m) {
    if (channels_) ears.hear(now, m);     // « n'entendre personne » vaut ici tout de suite, et chez le relais un instant après
}

void Voice::press(uint64_t now, net::VoiceChannel channel, net::VoiceMode mode, bool held) {
    if (!seal_ || !ready_) return;                       // le micro ne s'ouvre pas pour un relais qui ne répond pas
    if (channel != net::VoiceChannel::Near) mode = net::VoiceMode::Speech;  // un canal se parle toujours pareil
    held_ = net::VoiceHeld::Free;
    press_at_ = now;
    if (!mouth.open()) mic_at_ = 0;
    asked_ = false;
    mouth.press(channel, mode, held);
    speak(now);                                          // la fin de la phrase d'avant, si une autre touche était tenue
    if (!mouth.open()) return;
    announce(now, true);
    pulse(now, 0);                                       // juste après : la réponse dira si cette phrase est permise
    since_ = t_;
    asked_ = true;
}

// Une tranche vide. Le relais apprend qu'une phrase vient : il dit tout de suite si elle est permise, et la zone compte les murs
// avant le premier mot. Ou bien qu'elle ne viendra pas, si la touche remonte avant que le micro n'ait rien donné.
void Voice::announce(uint64_t now, bool coming) {
    net::talk_up::Sound m;
    m.at = at_;                                          // le numéro de la première tranche à venir
    m.channel = mouth.channel();
    m.mode = mouth.mode();
    m.end = !coming;
    send(m);
    coming_ = coming;
    said_at_ = now;
}

void Voice::cut(uint64_t now) {
    mouth.cut();
    speak(now);
}

void Voice::listen(uint64_t now, uint8_t channels) {
    if (channels == channels_) return;
    channels_ = channels;
    if (!channels) ears.clear();
    if (seal_) pulse(now, 0);
}

void Voice::capture(uint64_t now, const float* pcm, size_t n) {
    mic_at_ = now;
    mouth.hear(pcm, n);
    speak(now);
}

// Envoie ce que le micro vient de finir.
void Voice::speak(uint64_t now) {
    for (auto& s : mouth.out) {
        net::talk_up::Sound m;
        m.at = at_++;
        m.channel = s.channel;
        m.mode = s.mode;
        m.end = s.end;
        if (twice_ && !s.first) m.before = std::move(before_);
        before_ = s.opus;
        m.opus = std::move(s.opus);
        send(m);
        coming_ = false;
        if (s.end) {
            last_ = net::encode(m);
            last_at_ = now;
        }
    }
    mouth.out.clear();
    if (coming_ && !mouth.open()) announce(now, false);
}

bool Voice::tick(uint64_t now) {
    if (now >= swept_at_ + 1000) {
        swept_at_ = now;
        ears.tick(now);
    }
    if (!seal_) return false;
    const bool deaf = mouth.open() && now > (mic_at_ ? mic_at_ + kMicStops : press_at_ + kMicOpens);
    // Touche levée avant que le micro ne s'ouvre : il n'y a rien à finir, et ce qu'il donnerait maintenant n'était pas pour nous.
    if (deaf || (mouth.open() && !mouth.talking() && !mic_at_)) cut(now);
    if (coming_ && now >= said_at_ + kComing) announce(now, true);
    if (!last_.empty() && now >= last_at_ + kSliceMs) {
        // Perdue, la fin laisserait la voix ouverte un tiers de seconde chez les autres.
        if (std::string packet = seal_->shut(last_); !packet.empty()) out.push_back(std::move(packet));
        last_.clear();
    }
    if (ready_ && now > answer_at_ + kSilent) {
        cut(now);                                        // personne n'écoute plus : le micro se ferme aussi
        ready_ = false;
        wait_ = kFirstCall;
    }
    if (ready_ ? now >= pulse_at_ + (mouth.open() ? kPulseTalking : kPulse) : now >= pulse_at_ + wait_) {
        if (!ready_) wait_ = std::min(kLastCall, wait_ * 2);
        pulse(now, 0);
    }
    return deaf;
}

}  // namespace aelyra::voice
