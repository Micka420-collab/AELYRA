// Les preuves des platines : ce que rend le mélangeur, image par image, et deux fils qui ne s'attendent jamais.
// Les bandes sont calculées : chaque échantillon dit d'où il vient. tests/audio/test_platines.py a la même formule, et compare.
#include <chrono>
#include <functional>
#include <memory>
#include <thread>

#include "essai.h"
#include "platines.h"

namespace aelyra::audio {
namespace {

enum class Kind { Grain, Flat, Ruler, Broken };      // du bruit qui nomme sa source ; une ligne droite, pour voir les claquements ; le numéro de l'image ; un fichier abîmé
constexpr float kTick = 1.f / (1 << 24);     // la règle : une image, exactement, dans un nombre simple

float grain(int piece, int layer, int64_t frame, int side) {
    const uint64_t x = world::mix64((uint64_t(piece) << 40) ^ (uint64_t(layer) << 34) ^ (uint64_t(frame) << 1) ^ uint64_t(side));
    return float(int32_t(x >> 40) - (1 << 23)) / float(1 << 23);
}

struct Fake final : Tape {
    Kind kind = Kind::Grain;
    int piece = 0, layer = 0;
    bool loops = false, open = false;
    int64_t size = 0, at = 0;
    std::atomic<int>* misuse = nullptr;      // lue fermée, fermée deux fois, posée avant son début
    std::atomic<int> heard{0};

    int64_t frames() const override { return size; }
    void seek(int64_t frame) override { if (!open || frame < 0) ++*misuse; at = frame; }
    void read(float* out, int n) override {
        if (!open || n <= 0) ++*misuse;
        ++heard;
        for (int i = 0; i < n; ++i, ++at) {
            float left = 0, right = 0;
            if (kind == Kind::Broken) { left = float(kNan); right = float(i % 2 ? kInf : 1e30); }
            if (at < size && kind == Kind::Grain) { left = grain(piece, layer, at, 0); right = grain(piece, layer, at, 1); }
            if (at < size && kind == Kind::Ruler) { left = float(at) * kTick; right = 1; }
            if (at < size && kind == Kind::Flat) left = right = loops ? 1 : float(world::dmin(1, double(world::dmin(double(at), double(size - 1 - at))) / 960));
            out[2 * i] = left;
            out[2 * i + 1] = right;
        }
    }
};

struct FakeShelf final : Shelf {
    const std::vector<Piece>& pieces;
    Kind kind;
    std::vector<Fake> pool = std::vector<Fake>(256);
    std::atomic<int> misuse{0};
    int opened = 0, closed = 0, lazy = 0;    // `lazy` : combien de fois une pièce se fait demander avant d'être prête
    std::vector<int> asked;
    Fake* last = nullptr;
    std::function<void()> meanwhile;         // ce que fait l'autre fil pendant qu'une bande s'ouvre

    FakeShelf(const std::vector<Piece>& p, Kind k) : pieces(p), kind(k), asked(p.size()) {}
    bool ready(int piece) override { return asked[size_t(piece)]++ >= lazy; }
    Tape* open(int piece, int layer) override {
        if (meanwhile) meanwhile();
        for (Fake& f : pool) {
            if (f.open) continue;
            const Piece& p = pieces[size_t(piece)];
            f.kind = kind;
            f.piece = piece;
            f.layer = layer;
            f.loops = p.bar > 0;
            f.open = true;
            f.size = int64_t(p.length * kRate + 0.5);
            f.at = 0;
            f.misuse = &misuse;
            f.heard = 0;
            last = &f;
            ++opened;
            return &f;
        }
        return nullptr;
    }
    void close(Tape* tape) override {
        Fake& f = static_cast<Fake&>(*tape);
        if (!f.open) ++misuse;
        f.open = false;
        ++closed;
    }
    void returned(const char* what) { check(opened == closed && misuse == 0, what, double(opened - closed) + 1000.0 * misuse); }
};

int64_t frame_at(double t) { return int64_t(std::floor((t - kStart) * kRate + 0.5)); }

// Le pire décodeur permis : mille images fausses après chaque saut, et cinq cents à chaque bord du fichier. Le reste est juste.
struct Poor final : Decoder {
    int piece = 0, layer = 0;
    bool loops = false;
    int64_t size = 0, margin = 0, at = 0;
    int sick = 0, jumps = 0;
    void jump(int64_t frame) override { at = frame; sick = 1000; ++jumps; }
    void decode(float* out, int n) override {
        for (int i = 0; i < n; ++i, ++at) {
            const bool wrong = sick-- > 0 || at < 500 || at >= size + 2 * margin - 500;
            if (sick < 0) sick = 0;
            int64_t k = at - margin;
            if (loops) k = (k % size + size) % size;
            const bool empty = k < 0 || k >= size;
            for (int side = 0; side < 2; ++side) out[2 * i + side] = wrong ? 9.f : empty ? 0.f : grain(piece, layer, k, side);
        }
    }
};
struct Filed final : Tape {                  // le décodeur et sa bande, tels que le jeu les ouvre
    Poor poor;
    FileTape tape;
    Filed(int piece, int layer, const Piece& p, int margin) : tape(poor, int64_t(p.length * kRate + 0.5), margin) {
        poor.piece = piece;
        poor.layer = layer;
        poor.loops = p.bar > 0;
        poor.size = tape.frames();
        poor.margin = margin;
    }
    int64_t frames() const override { return tape.frames(); }
    void seek(int64_t frame) override { tape.seek(frame); }
    void read(float* out, int n) override { tape.read(out, n); }
};
struct FiledShelf final : Shelf {
    const std::vector<Piece>& pieces;
    int margin;
    FiledShelf(const std::vector<Piece>& p, int m) : pieces(p), margin(m) {}
    bool ready(int) override { return true; }
    Tape* open(int piece, int layer) override { return new Filed(piece, layer, pieces[size_t(piece)], margin); }
    void close(Tape* tape) override { delete tape; }
};

// Un banc : des feuilles écrites à la main, un battement tous les trentièmes de seconde, et tout ce qui sort.
struct Bench {
    std::vector<Piece> pieces;
    FakeShelf shelf;
    Mixer mixer;
    Score score;
    std::vector<float> out;
    unsigned serial = 0;
    double slip = 0;                         // ce que l'horloge du jeu a perdu

    static std::vector<Piece> three() {      // une boucle de deux couches, un geste, un signal
        std::vector<Piece> all(3);
        all[0].length = 480001.0 / kRate;
        all[0].bar = all[0].beat = all[0].length / 5;
        all[0].layers = {"a", "b"};
        all[1].length = 3;
        all[1].layers = {"a"};
        all[2].length = 1;
        all[2].layers = {"a", "b"};
        return all;
    }
    explicit Bench(Kind kind) : pieces(three()), shelf(pieces, kind), mixer(pieces, shelf) { mixer.follow(score, kStart); }
    int64_t frames() const { return int64_t(out.size() / 2); }
    double now() const { return kStart + double(frames()) / kRate - slip; }
    Voice& play(int deck, int piece, double origin, double from, float gain = 1) {
        Voice& v = score.decks[deck];
        v = Voice();
        v.piece = piece;
        v.serial = ++serial;
        v.origin = origin;
        v.from = from;
        for (float& g : v.gain) g = gain;
        return v;
    }
    void shoot(int slot, double at) { score.shots[slot] = {2, 1, ++serial, at}; }
    void run(double seconds) {
        for (int64_t left = int64_t(seconds * kRate + 0.5); left > 0;) {
            const int n = int(left < 1600 ? left : 1600);
            mixer.follow(score, now());
            out.resize(out.size() + size_t(2 * n));
            mixer.render(out.data() + out.size() - 2 * n, n);
            left -= n;
        }
    }
    double left(int64_t f) const { return double(out[size_t(2 * f)]); }
    double right(int64_t f) const { return double(out[size_t(2 * f + 1)]); }
    double place(int64_t f) const { return right(f) > 0 ? left(f) / right(f) / double(kTick) : -1; }      // l'image de la bande entendue à l'image f
};

void contract() {
    g_about = "le contrat des platines";
    const int64_t turn = 480001;
    {   // Une boucle prise au milieu : elle part trois centièmes avant l'heure, s'ouvre en deux, tourne à l'image près, et se ferme à l'heure.
        Bench b(Kind::Ruler);
        Voice& v = b.play(kPlace, 0, kStart - 3.25, kStart + 0.5);
        for (int l = 1; l < kLayers; ++l) v.gain[l] = 0;
        b.run(9);
        v.until = kStart + 21;
        b.run(13);
        const int64_t begin = frame_at(kStart + 0.5) - 1440, end = frame_at(v.until);
        for (int64_t f = 0; f < b.frames(); ++f) {
            const double open = clamp(double(f - begin) / 960, 0, 1), close = clamp(double(end - f) / 960, 0, 1);
            check(dabs(b.right(f) - dmin(open, close)) < 1e-6, "l'ouverture ou la fermeture", double(f));
            if (b.right(f) > 0.01) check(dabs(b.place(f) - double((f + 156000) % turn)) < 1, "la boucle n'est pas à sa place", b.place(f) - double((f + 156000) % turn));
        }
        check(b.shelf.opened == 2, "une boucle ouvre toutes ses couches", b.shelf.opened);
        b.mixer.stop();
        b.shelf.returned("une bande n'est pas revenue");
    }
    {   // Une fin dite trop tard laisse deux centièmes ; une voix retirée descend en un vingtième de seconde ; un gain aussi.
        Bench b(Kind::Ruler);
        Voice& v = b.play(kFight, 0, kStart, kStart + 0.1);
        v.gain[1] = 0;
        b.run(1);
        v.gain[0] = 0.25f;
        b.run(1);
        const int64_t told = b.frames();
        check(dabs(b.right(frame_at(kStart + 1) + 1200) - 0.625) < 1e-6 && dabs(b.right(frame_at(kStart + 1) + 2400) - 0.25) < 1e-6, "la rampe d'un gain", b.right(frame_at(kStart + 1) + 1200));
        v.until = b.now() + 0.001;
        b.run(0.5);
        check(b.right(told + 480) > 0.12 && b.right(told + 480) < 0.13 && b.right(told + 960) == 0, "la fin dite trop tard", b.right(told + 480));
        b.play(kFight, 0, kStart, b.now() + 0.1).gain[1] = 0;
        b.run(1);
        const int64_t gone = b.frames();
        b.score.decks[kFight].piece = -1;
        b.run(0.5);
        check(dabs(b.right(gone) - 1) < 1e-6 && dabs(b.right(gone + 1200) - 0.5) < 1e-3 && b.right(gone + 2400) == 0, "la voix retirée", b.right(gone + 1200));
        // Un geste annulé juste avant de partir ne s'entend pas.
        b.play(kGestureA, 1, b.now() + 0.2, b.now() + 0.2);
        b.run(1.0 / 6);
        b.score.decks[kGestureA].piece = -1;
        const int64_t cancelled = b.frames();
        b.run(1);
        double heard = 0;
        for (int64_t f = cancelled - 4800; f < b.frames(); ++f) heard += b.right(f);
        check(heard == 0, "un geste annulé s'entend", heard);
        b.run(0.1);
        b.shelf.returned("une bande finie n'est pas rendue");
    }
    {   // Un geste part à l'image exacte, entier. En retard d'un quart de seconde, il entre à sa place et s'ouvre sur ce même quart.
        Bench b(Kind::Ruler);
        b.play(kGestureA, 1, kStart + 0.1, kStart + 0.1);
        b.run(4);
        check(b.right(4799) == 0 && b.right(4800) == 1 && b.place(4800 + 1000) == 1000 && b.right(4800 + 143999) == 1 && b.right(4800 + 144000) == 0, "un geste entier", b.place(5800));
        b.shelf.returned("le geste est fini, pas sa bande");
        b.shelf.lazy = 1000;
        b.play(kGestureB, 1, b.now() + 0.1, b.now() + 0.1);
        const int64_t zero = b.frames() + 4800;
        b.run(0.35);
        b.shelf.lazy = 0;
        const int64_t late = b.frames();
        b.run(3);
        check(b.right(late) == 0 && dabs(b.right(late + (late - zero) / 2) - 0.5) < 1e-3 && b.right(late + (late - zero)) == 1, "l'entrée en retard", b.right(late + (late - zero) / 2));
        check(dabs(b.place(late + 20000) - double(late + 20000 - zero)) < 1, "en retard, mais pas à sa place", b.place(late + 20000) - double(late + 20000 - zero));
    }
    {   // Un signal joue sa seule couche, de son début, même un peu en retard ; trop en retard, il se tait.
        Bench b(Kind::Ruler);
        b.shoot(0, kStart + 0.1);
        b.run(2);
        check(b.shelf.opened == 1 && b.right(4799) == 0 && b.right(4800) == 1 && b.place(4800 + 47000) == 47000 && b.right(4800 + 48000) == 0, "un signal", b.place(5800));
        b.shelf.lazy = 1000;
        b.shoot(1, b.now() + 0.1);
        b.run(0.4);
        b.shelf.lazy = 0;
        const int64_t late = b.frames();
        b.run(2);
        check(b.right(late) == 1 && b.place(late + 47000) == 47000, "un signal en retard part de son début", b.place(late + 47000));
        b.shelf.lazy = 1000;
        b.shoot(2, b.now() + 0.1);
        b.run(0.7);
        b.shelf.lazy = 0;
        const int64_t never = b.frames();
        b.run(2);
        double heard = 0;
        for (int64_t f = never; f < b.frames(); ++f) heard += b.right(f);
        check(heard == 0, "un signal bien trop en retard", heard);
    }
    {   // L'horloge du jeu perd sept dixièmes : la boucle se recale, l'ancienne place fondue dans la nouvelle, sans trou.
        Bench b(Kind::Ruler);
        b.play(kPlace, 0, kStart, kStart).gain[1] = 0;
        b.run(5);
        b.slip = 0.7;
        const int64_t slipped = b.frames();
        b.run(3);
        check(dabs(b.place(b.frames() - 1) - double(b.frames() - 1 - 33600)) < 1.5, "la boucle n'a pas suivi l'heure", b.place(b.frames() - 1) - double(b.frames() - 1 - 33600));
        int mixed = 0;
        for (int64_t f = slipped; f < b.frames(); ++f) {
            check(dabs(b.right(f) - 1) < 1e-6, "un trou pendant qu'elle se recale", b.right(f));
            mixed += dabs(b.place(f) - double(f)) > 1.5 && dabs(b.place(f) - double(f - 33600)) > 1.5;
        }
        check(mixed > 2300 && mixed < 2410, "le fondu où elle se recale", mixed);
        // Un nombre insensé dans l'heure, une feuille folle : rien ne casse.
        b.mixer.follow(b.score, kNan);
        b.score.decks[kPlace].until = kNan;
        b.score.decks[kHaltA] = {0, 99, kNan, kNan, kNever, {1, 1}};
        b.score.decks[kHaltB] = {999, 98, 0, 0, kNever, {1, 1}};
        b.score.shots[0] = {1, 7, 97, kNan};
        b.score.shots[1] = {1, 7, 96, b.now()};
        b.run(1);
        for (float x : b.out) check(x > -16 && x < 16, "un nombre insensé sort des platines", double(x));
        // Le son passe entre deux bobines d'un même battement : la première est déjà nommée par la feuille, elle s'entend.
        Bench two(Kind::Flat);
        float some[2 * 64];
        int64_t stolen = 0;
        two.shelf.meanwhile = [&] { two.mixer.render(some, 64); stolen += 64; };
        two.play(kPlace, 0, kStart - 1, kStart - 1);
        two.play(kFight, 0, kStart - 1, kStart - 1);
        two.run(1);
        check(stolen == 4 * 64 && dabs(two.left(two.frames() - 1) - 4) < 1e-5, "une bobine nommée trop tard se perd", two.left(two.frames() - 1));
        Bench broken(Kind::Broken);
        broken.play(kPlace, 0, kStart, kStart + 0.1);
        broken.run(1);
        for (float x : broken.out) check(x == 0, "un fichier abîmé s'entend", double(x));
    }
}

// Le jeu avance par images irrégulières, la carte son par blocs et à son propre pas. La musique entendue reste à l'heure du jeu.
void clocks() {
    g_about = "l'horloge des platines";
    {   // Le son a commencé avant le jeu : la première heure reçue est crue aussitôt, et la première musique s'entend.
        const std::vector<Piece> pieces = Bench::three();
        FakeShelf shelf(pieces, Kind::Flat);
        Mixer mixer(pieces, shelf);
        float some[2 * 480];
        for (int i = 0; i < 100; ++i) mixer.render(some, 480);
        Score score;
        score.decks[kPlace] = {0, 1, kStart - 60, kStart - 60, kNever, {1, 1}};
        mixer.follow(score, kStart);
        mixer.render(some, 480);
        check(dabs(mixer.epoch() - (kStart - 1)) < 1e-6 && shelf.last->heard > 0, "la première heure reçue se perd", mixer.epoch());
    }
    for (double drift : {0.0, 3e-4, -3e-4}) {
        constexpr int kBurst = 1024;
        constexpr double kWay = 0.05;                        // du calcul d'un bloc à son début dans l'oreille
        const double rate = kRate * (1 + drift);
        const std::vector<Piece> pieces = Bench::three();
        FakeShelf shelf(pieces, Kind::Ruler);
        Mixer mixer(pieces, shelf, kWay + kBurst / 2.0 / kRate);
        Score score;
        world::Rng rng(uint64_t(4 + drift * 1e5));
        std::vector<float> out(2 * kBurst);
        double frame = 0, seen = 0, slip = 0, slipped = -10, worst = 0, fresh = 0;
        unsigned serial = 0;
        int64_t blocks = 0;
        double born = 0;
        while (frame < 400) {
            const double call = frame + rng.range(0, 0.004);       // le chef est appelé un peu après le début de l'image
            for (; double(blocks * kBurst) / rate <= call; ++blocks) {
                mixer.render(out.data(), kBurst);
                // Ce bloc s'entendra dans kWay : quelle image de la bande, et laquelle le jeu attendait-il ?
                const double heard = double(blocks * kBurst) / rate + kWay - slip;
                if (serial == 0 || out[1] < 0.999f || heard < born + 0.2) continue;      // pendant un recalage, la règle lit une moyenne des deux places
                const double wrong = double(out[0]) / double(out[1]) / double(kTick) / kRate - std::fmod(heard, pieces[0].length);
                const double error = dabs(wrong - std::floor(wrong / pieces[0].length + 0.5) * pieces[0].length);
                if (heard + slip > 3 && heard + slip > slipped + 0.5) worst = dmax(worst, error);
                if (heard + slip > 3 && heard < born + 0.3 && heard + slip > slipped + 3) fresh = dmax(fresh, error);
            }
            if (frame - seen > 20 && frame > 3) {                  // une nouvelle voix, sur la même horloge
                seen = frame;
                Voice& v = score.decks[kPlace];
                v = Voice();
                v.piece = 0;
                v.serial = ++serial;
                v.origin = kStart;
                v.from = kStart + frame - slip + 0.2;
                v.gain[0] = 1;
                born = frame - slip + 0.2;
                if (serial % 2) seen += 120;                       // une sur deux dure plus de deux minutes : assez pour dériver
            }
            if (frame > 200 && slip == 0) { slip = 0.6; slipped = frame; }
            mixer.follow(score, kStart + frame - slip);
            frame += rng.u() < 0.01 ? rng.range(0.05, 0.2) : rng.range(0.006, 0.03);
        }
        check(fresh < 0.006, "une voix neuve n'est pas à l'heure", fresh);
        check(worst < 0.027, "la musique s'éloigne de l'heure du jeu", worst);
        mixer.stop();
        shelf.returned("une bande perdue");
        std::printf("    carte son à %+.0f millionièmes : une voix neuve à %.1f ms de l'heure, jamais plus de %.1f ms ensuite\n", drift * 1e6, fresh * 1e3, worst * 1e3);
    }
}

// Rien ne claque : sur des bandes toutes droites, la sortie ne saute jamais, quoi que dise la feuille.
void seams() {
    g_about = "les coutures";
    for (uint64_t seed = 1; seed <= 6; ++seed) {
        Bench b(Kind::Flat);
        world::Rng rng(seed);
        b.shelf.lazy = 0;
        double next = 0;
        for (int i = 0; i < 3600; ++i) {
            Voice& v = b.score.decks[kPlace];
            if (b.now() - kStart + b.slip > next) {
                const int piece = rng.u() < 0.7 ? 0 : 1;
                const double soon = b.now() + rng.range(-0.3, 0.3), age = piece ? 0 : rng.range(0, 30);
                b.play(kPlace, piece, soon - age, soon, float(rng.u()));
                b.shelf.asked.assign(3, 0);
                b.shelf.lazy = rng.u() < 0.3 ? int(rng.below(20)) : 0;
                next = b.now() - kStart + b.slip + rng.range(0.15, 3);
            }
            if (rng.u() < 0.2) v.gain[rng.below(2)] = float(rng.u());
            if (rng.u() < 0.05) v.gain[rng.below(2)] = 0;
            if (rng.u() < 0.03) v.until = b.now() + rng.range(-0.1, 0.2);
            if (rng.u() < 0.01) v.until = kNever;
            if (rng.u() < 0.01) v.piece = -1;
            if (rng.u() < 0.01) b.shoot(int(rng.below(kShots)), b.now() + rng.range(-0.3, 0.2));
            if (rng.u() < 0.003) b.slip += rng.range(-0.8, 0.8);
            b.run(1.0 / 30);
        }
        double jump = 0;
        for (int64_t f = 1; f < b.frames(); ++f) jump = dmax(jump, dabs(b.left(f) - b.left(f - 1)));
        // Deux couches, deux voix qui se croisent, deux signaux : chacun bouge d'un neuf cent soixantième au plus, et son gain d'un deux mille quatre centième.
        check(jump < 6 * (1.0 / 960 + 1.0 / 2400), "un claquement", jump);
        b.mixer.stop();
        b.shelf.returned("une bande perdue dans les coutures");
    }
}

// La même partie, quelle que soit la taille des blocs que demande la carte son ; et pas un octet de mémoire demandé.
// Un fichier compressé, avec ses marges, ne s'entend pas d'une bande parfaite : aucune faute du décodeur ne sort.
void files(const Data& d) {
    g_about = "Les fichiers";
    Director chef;
    chef.load(d.pieces, d.rules, &d.ronde);
    const int margin = chef.margin();
    check(margin >= 2048, "la table donne une marge", margin);
    world::Rng r(20270102);
    float out[2 * 700];
    for (const Piece& p : Bench::three()) {
        Filed file(1, 2, p, margin);
        const int64_t size = file.frames();
        int64_t at = 0;
        int moves = 1, wrong = 0;
        for (int i = 0; i < 4000; ++i) {
            if (i % 7 == 3) {
                const int64_t to = i % 3 ? int64_t(r.next() % uint64_t(size)) : i % 2 ? 0 : size - 1 - int64_t(r.next() % 600);
                moves += to != at;
                file.seek(at = to);
            }
            const int n = 1 + int(r.next() % 700);
            file.read(out, n);
            for (int k = 0; k < 2 * n; ++k) { const int64_t f = at + k / 2; wrong += out[k] != (f < size ? grain(1, 2, f, k & 1) : 0.f); }
            at += n;
            if (at >= size) { file.seek(at = 0); ++moves; }
        }
        check(wrong == 0, "toutes les images justes, où qu'on saute", wrong);
        check(file.poor.jumps <= moves, "le décodeur ne saute que si on le lui demande", file.poor.jumps - moves);
    }
    // Les mêmes feuilles, jouées par deux mélangeurs : les bandes parfaites d'un côté, les fichiers de l'autre.
    Bench b(Kind::Grain);
    FiledShelf shelf(b.pieces, margin);
    Mixer other(b.pieces, shelf);
    std::vector<float> both;
    b.play(0, 0, kStart - 3.25, kStart + 0.5);
    b.play(2, 1, kStart + 4.1, kStart + 4.1);
    b.shoot(0, kStart + 7.3);
    other.follow(Score(), kStart);
    for (int i = 0; i < 26 * 30; ++i) {
        if (i == 300) b.play(1, 0, kStart + 9.9, kStart + 9.0, 0.5f);          // en retard : elle entre en route
        if (i == 450) b.score.decks[0].piece = -1;
        other.follow(b.score, b.now());
        b.run(1.0 / 30);
        both.resize(b.out.size());
        other.render(both.data() + both.size() - 2 * 1600, 1600);
    }
    int apart = 0;
    for (size_t i = 0; i < both.size(); ++i) apart += both[i] != b.out[i];
    check(apart == 0, "le même son qu'avec des bandes parfaites, échantillon pour échantillon", apart);
    check(b.shelf.opened > 5, "toutes les pièces ont joué", b.shelf.opened);
    other.stop();
    b.mixer.stop();
}

void blocks(const Data& d) {
    g_about = "les blocs";
    uint64_t first = 0;
    for (int size : {1600, 1, 7, 64, 441, 512, 513, 1024, 4096, 0}) {
        Player p(d, kStart, "amber_paths");
        world::Rng rng(21), chance(99);
        FakeShelf shelf(p.chef.pieces(), Kind::Grain);
        Mixer mixer(p.chef.pieces(), shelf);
        mixer.follow(p.chef.score(), kStart);
        std::vector<float> out(2 * 8192);
        uint64_t print = 0xCBF29CE484222325ull;
        long long asked = 0;
        int64_t done = 0;
        double loudest = 0;
        for (int tick = 0; tick < 1500; ++tick) {
            stir(p, rng, false);
            if (tick % 300 == 20) { p.s.stage = Stage::World; p.s.foes_seen = 0; p.foe(3, true); }
            const Score& score = p.step(rng.range(0.008, 0.06));
            const long long had = g_asked;
            mixer.follow(score, p.s.now);
            const int64_t until = frame_at(p.s.now + 0.03);
            while (done < until) {
                int n = size ? size : 1 + int(chance.below(3000));
                if (n > until - done) n = int(until - done);
                mixer.render(out.data(), n);
                done += n;
                for (int i = 0; i < 2 * n; ++i) {
                    uint32_t bits;
                    std::memcpy(&bits, &out[size_t(i)], 4);
                    print = (print ^ bits) * 0x100000001B3ull;
                    loudest = dmax(loudest, dabs(double(out[size_t(i)])));
                }
            }
            if (tick > 200) asked += g_asked - had;
        }
        if (!first) first = print;
        check(print == first, "la taille des blocs change le son", size);
        check(asked == 0, "de la mémoire demandée en mélangeant", double(asked));
        check(loudest > 0.5, "rien ne sonne", loudest);
        mixer.stop();
        shelf.returned("une bande perdue entre deux blocs");
    }
}

// Deux vrais fils. Le jeu bat et le son rend, chacun à son pas ; puis le jeu s'en va pendant que le son rend encore.
void threads(const Data& d) {
    g_about = "les deux fils";
    int games = 0, reels = 0;
    for (uint64_t seed = 1; seed <= 6; ++seed, ++games) {
        Player p(d, kStart, "orea_quay");
        world::Rng rng(seed);
        FakeShelf shelf(p.chef.pieces(), Kind::Grain);
        shelf.lazy = int(seed % 3);
        Mixer mixer(p.chef.pieces(), shelf);
        std::atomic<double> reached{0};
        std::atomic<bool> gone{false}, over{false};
        std::atomic<long long> asked{0};
        std::atomic<int> wild{0}, after{0};
        std::thread sound([&] {
            world::Rng chance(seed + 77);
            std::vector<float> out(2 * 1024);
            const long long had = g_asked;
            while (!over.load()) {
                if (double(mixer.rendered()) > reached.load() * kRate + 4800 && !gone.load()) { std::this_thread::yield(); continue; }
                const bool left = gone.load();
                const int n = 1 + int(chance.below(1024));
                mixer.render(out.data(), n);
                for (int i = 0; i < 2 * n; ++i) {
                    if (!(dabs(double(out[size_t(i)])) < 16)) ++wild;
                    if (left && out[size_t(i)] != 0) ++after;
                }
            }
            asked = g_asked - had;
        });
        while (p.s.now < kStart + 60) {
            stir(p, rng, seed % 2 == 0);
            if (rng.u() < 0.002) p.s.now += rng.range(-3, 3);
            p.both = p.twice = 0;
            p.before = Score();
            mixer.follow(p.step(rng.range(0.008, 0.06)), p.s.now);
            reached = p.s.now - kStart;
            while (reached.load() * kRate > double(mixer.rendered()) + 48000) std::this_thread::yield();
        }
        mixer.stop();
        gone = true;
        shelf.returned("une bande perdue entre les deux fils");
        for (int64_t end = 0; end < 50; ++end) std::this_thread::yield();
        mixer.follow(p.chef.score(), p.s.now);
        over = true;
        sound.join();
        reels += shelf.opened;
        check(shelf.opened == shelf.closed, "une bande ouverte après la fin", shelf.opened - shelf.closed);
        check(wild == 0 && after == 0, "du bruit entre les deux fils", wild + after);
        check(asked == 0, "le fil du son demande de la mémoire", double(asked));
    }
    std::printf("    deux fils, %d parties : %d bandes ouvertes, toutes rendues\n", games, reels);
}

// Chaque bobine donnée s'entend, même quand le fil du son regarde au pire moment : entre la feuille et ses bandes.
void handed() {
    g_about = "de la main à la main";
    const std::vector<Piece> pieces = Bench::three();
    FakeShelf shelf(pieces, Kind::Flat);
    Mixer mixer(pieces, shelf);
    Score score;
    std::atomic<bool> over{false};
    std::thread sound([&] { float out[32]; while (!over.load()) mixer.render(out, 16); });
    int silent = 0;
    for (unsigned serial = 1; serial <= 20000; ++serial) {
        const auto now = [&] { return kStart + double(mixer.rendered()) / kRate; };
        score.decks[serial % kDecks] = {0, serial, now() - 60, now() - 60, kNever, {1, 1}};
        // Bien plus vite qu'aucun jeu : les bobines manquent parfois, le temps que les anciennes s'éteignent.
        const auto patience = std::chrono::steady_clock::now() + std::chrono::seconds(5);
        for (shelf.last = nullptr; !shelf.last && std::chrono::steady_clock::now() < patience; std::this_thread::yield()) mixer.follow(score, now());
        check(shelf.last != nullptr, "plus aucune bobine ne revient", serial);
        if (!shelf.last) break;
        const int64_t given = mixer.rendered();
        while (mixer.rendered() < given + 64) {}
        silent += shelf.last->heard == 0;
    }
    check(silent == 0, "une bobine donnée ne s'entend pas", silent);
    mixer.stop();
    over = true;
    sound.join();
    shelf.returned("une bande perdue de la main à la main");
}

void cost() {
    Bench b(Kind::Flat);
    for (int d = 0; d < kDecks; ++d) b.play(d, 0, kStart, kStart);
    b.run(1);
    std::vector<float> out(2 * 1024);
    const auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < 2000; ++i) b.mixer.render(out.data(), 1024);
    const double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count() / 2000;
    std::printf("    douze couches ouvertes : %.1f microsecondes par bloc de 1024 images, soit %.2f %% du temps qu'il dure, sans compter le décodage\n", us, us / (1024e6 / kRate) * 100);
}

// De vraies bandes, en sons bruts, pour écouter une partie jouée par le code du jeu : BANDES/<fichier>.f32, stéréo, 48 000 images par seconde.
struct Reading final : Tape {
    const std::vector<float>* sound = nullptr;
    int64_t at = 0;
    int64_t frames() const override { return int64_t(sound->size() / 2); }
    void seek(int64_t frame) override { at = frame; }
    void read(float* out, int n) override { for (int i = 0; i < 2 * n; ++i) { const size_t k = size_t(2 * at + i); out[i] = k < sound->size() ? (*sound)[k] : 0; } at += n; }
};
struct Folder final : Shelf {
    const std::vector<Piece>& pieces;
    std::string where;
    std::vector<std::vector<std::vector<float>>> sounds;
    bool missing = false;
    Folder(const std::vector<Piece>& p, const char* w) : pieces(p), where(w), sounds(p.size()) {}
    bool ready(int piece) override {
        const Piece& p = pieces[size_t(piece)];
        auto& all = sounds[size_t(piece)];
        if (!all.empty()) return true;
        all.resize(p.files.size());
        for (size_t l = 0; l < p.files.size(); ++l) {
            FILE* f = std::fopen((where + "/" + p.files[l] + ".f32").c_str(), "rb");
            if (!f) { std::printf("il manque %s\n", p.files[l].c_str()); missing = true; continue; }
            float some[16384];
            for (size_t n; (n = std::fread(some, sizeof(float), 16384, f)) > 0;) all[l].insert(all[l].end(), some, some + n);
            std::fclose(f);
        }
        return true;
    }
    Tape* open(int piece, int layer) override { Reading* r = new Reading; r->sound = &sounds[size_t(piece)][size_t(layer)]; return r; }
    void close(Tape* tape) override { delete tape; }
};

}  // namespace

void mixes(const Data& d) {
    contract();
    clocks();
    seams();
    files(d);
    blocks(d);
    threads(d);
    handed();
    cost();
}

int record(const Data& d, const char* path, const char* sound, const char* tapes) {
    Party party(d);
    if (!party.load(path)) return 1;
    FILE* file = std::fopen(sound, "wb");
    if (!file) { std::printf("%s ne s'ouvre pas\n", sound); return 1; }
    const std::vector<Piece>& pieces = party.p.chef.pieces();
    FakeShelf fake(pieces, Kind::Grain);
    std::unique_ptr<Folder> folder(tapes ? new Folder(pieces, tapes) : nullptr);
    Mixer mixer(pieces, folder ? static_cast<Shelf&>(*folder) : fake);
    mixer.follow(Score(), party.start);
    std::vector<float> out;
    int64_t done = 0;
    const int64_t all = int64_t(party.length * kRate + 0.5);
    const auto upto = [&](double t) {
        int64_t end = int64_t(std::floor((t - party.start) * kRate + 0.5));
        end = end < all ? end : all;
        if (end <= done) return;
        out.resize(size_t(2 * (end - done)));
        mixer.render(out.data(), int(end - done));
        std::fwrite(out.data(), sizeof(float), out.size(), file);
        done = end;
    };
    upto(party.start + kBeat);
    while (party.step()) {
        mixer.follow(party.p.chef.score(), party.p.s.now);
        upto(party.p.s.now + kBeat);
    }
    mixer.stop();
    std::fclose(file);
    if (!folder) fake.returned("une bande perdue dans la partie");
    return g_failed || done != all || (folder && folder->missing) ? 1 : 0;
}

}  // namespace aelyra::audio
