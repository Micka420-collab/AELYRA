#include "headset.h"

#include <algorithm>

namespace aelyra::voice {

namespace {

constexpr size_t kInbox = 48000;            // un quart de seconde du micro le plus fin : au-delà, le fil de la voix est bloqué
constexpr int kMostPackets = 256;           // par tour : un déluge ne doit pas retenir le micro
constexpr uint32_t kWait = 5, kIdle = 50;   // entre deux tours, avec ou sans place

}  // namespace

Headset::Headset(Host& host, std::unique_ptr<Encoder> encoder, Decoders decoders) : host_(host), voice_(std::move(encoder), std::move(decoders)) {
    inbox_.reserve(kInbox);                 // le fil du micro n'a pas à demander de mémoire
    heard_.reserve(kInbox);
}

// ---------------------------------------------------------------- le jeu

void Headset::order(Order what) {
    std::lock_guard<std::mutex> lock(door_);
    orders_.push_back(std::move(what));
}

void Headset::open(uint32_t seat, const Key& key, const std::string& address, uint16_t port) {
    order([this, want = Seat{seat, key, address, port}](uint64_t) {
        const bool there = seat_ && seat_->address == want.address && seat_->port == want.port;
        if (there && seat_->seat == want.seat && seat_->key == want.key) return;
        voice_.close();
        if (!there) {
            if (dialed_) host_.hang_up();
            dialed_ = sought_ = false;
            dial_at_ = 0;
        }
        seat_ = want;
    });
}

void Headset::close() {
    order([this](uint64_t) {
        voice_.close();
        if (dialed_) host_.hang_up();
        dialed_ = false;
        seat_.reset();
    });
}

void Headset::press(net::VoiceChannel channel, net::VoiceMode mode, bool hold) {
    order([this, channel, mode, hold](uint64_t now) {
        if (!hold && voice_.mouth.talking() && voice_.mouth.channel() == channel) return voice_.release();
        if (!voice_.mouth.open()) forget_mic();                   // rien de ce qui s'est dit avant la touche ne part
        hold_ = hold;
        voice_.press(now, channel, mode, hold);
    });
}

void Headset::release(net::VoiceChannel channel) {
    order([this, channel](uint64_t) { if (hold_ && voice_.mouth.channel() == channel) voice_.release(); });
}

void Headset::cut() { order([this](uint64_t now) { voice_.cut(now); meter_ = false; }); }
void Headset::listen(uint8_t channels) { order([this, channels](uint64_t now) { voice_.listen(now, channels); }); }
void Headset::gain(float mine) { order([this, mine](uint64_t) { voice_.mouth.gain(mine); }); }
void Headset::volume(float all) { order([this, all](uint64_t) { voice_.ears.volume(all); }); }
void Headset::adjust(const std::string& who, float volume) { order([this, who, volume](uint64_t) { voice_.ears.adjust(who, volume); }); }
void Headset::meter(bool on) { order([this, on](uint64_t) { meter_ = on; }); }

void Headset::aim(const std::string& who, float pan) {
    std::lock_guard<std::mutex> lock(door_);
    aims_[who] = pan;                       // le jeu le redit à chaque image : seule la dernière place compte
}

std::shared_ptr<const Headset::View> Headset::view() const {
    std::lock_guard<std::mutex> lock(door_);
    return view_;
}

// ---------------------------------------------------------------- le micro

void Headset::sound(const float* pcm, size_t frames, size_t channels, int rate) {
    if (!pcm || !channels || rate <= 0) return;
    std::lock_guard<std::mutex> lock(ear_);
    if (!wanted_) return;                   // le vrai micro se ferme un instant après qu'on l'a demandé
    if (rate != inbox_rate_ || inbox_.size() > size_t(rate) / 4) inbox_.clear();   // un son trop vieux ne se rattrape pas
    inbox_rate_ = rate;
    for (size_t i = 0; i < frames; ++i, pcm += channels) inbox_.push_back(channels > 1 ? .5f * (pcm[0] + pcm[1]) : pcm[0]);
}

void Headset::opened(Mic state) {
    order([this, state](uint64_t now) {
        mic_state_ = state;
        if (state == Mic::Fine) return;
        voice_.cut(now);
        meter_ = false;                     // rien ne se rouvre tout seul : il faudra le redemander
    });
}

void Headset::forget_mic() {
    std::lock_guard<std::mutex> lock(ear_);
    inbox_.clear();
    if (rate_) rate_->reset();
}

void Headset::listen_to_mic(uint64_t now) {
    int rate = 0;
    heard_.clear();
    {
        std::lock_guard<std::mutex> lock(ear_);
        heard_.swap(inbox_);
        rate = inbox_rate_;
    }
    if (heard_.empty()) return;
    const std::vector<float>* pcm = &heard_;
    if (rate != kRate) {
        if (!rate_ || rate != rate_from_) rate_ = std::make_unique<Rate>(rate, kRate);
        rate_from_ = rate;
        if (!rate_->ok()) return;
        pcm_.clear();
        rate_->run(heard_.data(), heard_.size(), pcm_);
        pcm = &pcm_;
    }
    if (voice_.mouth.open()) voice_.capture(now, pcm->data(), pcm->size());
    else if (meter_) voice_.mouth.measure(pcm->data(), pcm->size());
}

// ---------------------------------------------------------------- la voix

// Vrai si l'on vient de chercher une prise : l'heure a pu tourner, le tour recommence.
bool Headset::connect(uint64_t now) {
    if (sought_ || (seat_ && voice_.link() == Voice::Ready)) {   // l'attente se compte depuis la fin de la recherche
        sought_ = false;
        dial_at_ = now + (dialed_ ? kRedial : kRetry);
    }
    // Jamais micro ouvert : chercher une adresse peut durer des secondes, et rien ne le fermerait pendant ce temps.
    if (!seat_ || mic_ || now < dial_at_) return false;
    if (dialed_) host_.hang_up();
    show(now);                              // le jeu sait déjà qu'on essaie
    dialed_ = host_.dial(seat_->address, seat_->port);
    sought_ = true;
    return true;
}

uint32_t Headset::turn(uint64_t now) {
    std::map<std::string, float> aims;
    {
        std::lock_guard<std::mutex> lock(door_);
        doing_.swap(orders_);
        aims.swap(aims_);
    }
    for (const Order& what : doing_) what(now);
    for (const auto& [who, pan] : aims) voice_.ears.aim(who, pan);
    const bool asked = !doing_.empty();
    doing_.clear();

    if (connect(now)) return 0;
    if (dialed_ && voice_.link() == Voice::Closed) voice_.open(now, seat_->seat, seat_->key);
    for (int n = 0; dialed_ && n < kMostPackets && host_.receive(packet_); ++n) voice_.receive(now, packet_);
    listen_to_mic(now);
    if (now >= tick_at_) {
        tick_at_ = now + 10;
        if (voice_.tick(now)) mic_state_ = Mic::Missing;
    }
    for (const std::string& packet : voice_.out) if (dialed_) host_.send(packet);
    voice_.out.clear();

    const bool mic = voice_.mouth.open() || meter_;
    if (mic != mic_) {
        mic_ = mic;
        {
            std::lock_guard<std::mutex> lock(ear_);
            wanted_ = mic;
            if (!mic) inbox_.clear();
        }
        if (mic) mic_state_ = Mic::Fine;
        host_.microphone(mic);
    }
    if (asked || now >= show_at_) show(now);
    return seat_ || meter_ ? kWait : kIdle;
}

void Headset::show(uint64_t now) {
    show_at_ = now + kShow;
    auto v = std::make_shared<View>();
    v->link = seat_ ? std::max(Voice::Calling, voice_.link()) : Voice::Closed;
    v->held = voice_.held();
    v->open = voice_.live();
    v->opening = voice_.mouth.open() && !v->open;
    v->talking = voice_.mouth.talking();
    v->channel = voice_.mouth.channel();
    v->mode = voice_.mouth.mode();
    v->mic = mic_state_;
    v->level = mic_ ? voice_.mouth.level() : 0;
    v->trip = voice_.trip();
    v->lost_up = voice_.lost_up();
    v->lost_down = voice_.lost_down();
    v->health = voice_.ears.health();
    v->speakers = voice_.ears.speakers(now);
    std::lock_guard<std::mutex> lock(door_);
    view_ = std::move(v);
}

}  // namespace aelyra::voice
