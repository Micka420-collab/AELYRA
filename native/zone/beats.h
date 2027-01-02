// Les temps d'un geste à montrer sur une machine : chacun une fois, dans l'ordre, même si le réseau en saute.
//
// Le serveur ne publie que le dernier état du geste (voir Gesture). Entre deux envois, un coup entier a pu passer, ou un autre
// commencer. Ici, on rétablit la suite : préparation, coup, retour, ou arrêt. Et la préparation de notre propre corps se montre
// dès l'appui, avant la réponse du serveur ; le coup, lui, attend toujours qu'il le dise.
#pragma once
#include <cstdint>

#include "zone/realm.h"

namespace aelyra {

class Beats {
public:
    struct State { uint32_t serial = 0; Beat beat = Beat::None; double strike = 0; bool after = false; };
    struct Show { Beat beat = Beat::None; bool before = false; };  // `before` : il finit le geste montré jusqu'ici
    struct List {
        Show at[5];
        int n = 0;
        const Show* begin() const { return at; }
        const Show* end() const { return at + n; }
    };

    // Ce qu'on vient de recevoir. `same` : c'est la technique qu'on a devancée. `now` : heure du serveur.
    List receive(const State& next, bool same, double now) {
        List out;
        if (next.serial == 0 || next.serial == last_) {
            if (!guess_ && next.serial == last_) forward(out, next.beat);
            return out;
        }
        const bool struck = next.after && next.serial == last_ + 1;
        last_ = next.serial;
        if (guess_ && same && next.beat != Beat::Broken) {
            guess_ = false;
            forward(out, next.beat);
            return out;
        }
        close(out, struck);
        beat_ = next.beat;
        if (next.beat == Beat::Ready) return add(out, Beat::Ready);
        // Arrivé trop tard pour se voir, ou arrêté avant qu'on l'ait montré : le silence vaut mieux qu'un coup fantôme.
        if (next.beat == Beat::Broken || next.beat == Beat::None || now - next.strike > kLate) { beat_ = Beat::Done; return out; }
        add(out, Beat::Ready);
        add(out, Beat::Strike);
        return next.beat == Beat::Done ? add(out, Beat::Done) : out;
    }

    // Notre corps se prépare sans attendre la réponse. Rien si un coup se prépare encore : on ne sait pas s'il partira.
    List guess(double now) {
        List out;
        if (beat_ == Beat::Ready && !guess_) return out;
        close(out, false);
        guess_ = true;
        beat_ = Beat::Ready;
        since_ = now;
        return add(out, Beat::Ready);
    }
    bool guessing() const { return guess_; }
    bool late(double now, double patience) const { return guess_ && !(now - since_ <= patience); }
    // Le serveur a refusé, ou n'a pas répondu.
    List drop() {
        List out;
        if (!guess_) return out;
        guess_ = false;
        beat_ = Beat::Broken;
        return add(out, Beat::Broken);
    }

private:
    static constexpr double kLate = .5;
    static List& add(List& out, Beat beat, bool before = false) { out.at[out.n++] = {beat, before}; return out; }
    // Le même geste avance ; un envoi plus vieux que ce qu'on a montré ne le fait pas reculer.
    void forward(List& out, Beat to) {
        const bool strikes = to == Beat::Strike || to == Beat::Done;
        if (beat_ == Beat::Ready && strikes) add(out, beat_ = Beat::Strike);
        if (beat_ == Beat::Strike && to == Beat::Done) add(out, beat_ = Beat::Done);
        if (beat_ == Beat::Ready && to == Beat::Broken) add(out, beat_ = Beat::Broken);
    }
    // Un autre geste commence. Celui d'avant n'a frappé que si le serveur le dit.
    void close(List& out, bool struck) {
        if (beat_ == Beat::Ready && (guess_ || !struck)) add(out, Beat::Broken, true);
        else if (beat_ == Beat::Ready) add(out, beat_ = Beat::Strike, true);
        if (beat_ == Beat::Strike) add(out, Beat::Done, true);
        guess_ = false;
    }
    uint32_t last_ = 0;                     // dernier geste reçu du serveur
    Beat beat_ = Beat::None;                // dernier temps montré
    double since_ = 0;
    bool guess_ = false;
};

}  // namespace aelyra
