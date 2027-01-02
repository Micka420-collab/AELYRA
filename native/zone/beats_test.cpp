// Essais des temps d'un geste : ce qu'une machine montre quand le réseau saute, retarde ou répète.
#include <random>
#include <string>

#include "zone/beats.h"

using namespace aelyra;

static int failures = 0;
static void check(bool ok, const std::string& what) {
    if (ok || ++failures > 40) return;
    std::printf("ECHEC %s\n", what.c_str());
}
static const char* kNames[] = {"-", "P", "C", "R", "X"};  // préparation, coup, retour, arrêt
static std::string say(const Beats::List& list) {
    std::string out;
    for (auto& s : list) out += std::string(s.before ? "<" : "") + kNames[int(s.beat)] + " ";
    if (!out.empty()) out.pop_back();
    return out;
}
static void is(const Beats::List& list, const std::string& want, const std::string& what) { check(say(list) == want, what + " : « " + say(list) + " », attendu « " + want + " »"); }
static Beats::State st(uint32_t serial, Beat beat, double strike, bool after = true) { return {serial, beat, strike, after}; }

static void plain() {
    Beats b;
    is(b.receive({}, false, 0), "", "rien encore");
    is(b.receive(st(1, Beat::Ready, .5), false, .05), "P", "préparation");
    is(b.receive(st(1, Beat::Ready, .5), false, .1), "", "répétée");
    is(b.receive(st(1, Beat::Strike, .5), false, .55), "C", "coup");
    is(b.receive(st(1, Beat::Ready, .5), false, .56), "", "un vieil envoi ne recule pas");
    is(b.receive(st(1, Beat::Done, .5), false, .9), "R", "retour");
    is(b.receive(st(1, Beat::Done, .5), false, .9), "", "fini");
    is(b.receive(st(2, Beat::Ready, 1.5), false, 1), "P", "suivant");
    is(b.receive(st(2, Beat::Broken, 1.5), false, 1.2), "X", "interrompu");
    is(b.receive(st(2, Beat::Broken, 1.5), false, 1.2), "", "une seule fois");
    is(b.receive(st(2, Beat::Strike, 1.5), false, 1.2), "", "un geste arrêté ne frappe plus");
    is(b.receive(st(3, Beat::Strike, 2), false, 2.05), "P C", "coup immédiat");
    is(b.receive(st(4, Beat::Ready, 3), false, 2.45), "<R P", "enchaîné avant que le retour arrive");
    is(b.receive(st(4, Beat::Done, 3), false, 3.4), "C R", "coup et retour ensemble");
}

static void gaps() {
    Beats b;
    b.receive(st(1, Beat::Ready, .5), false, 0);
    is(b.receive(st(2, Beat::Ready, 1.2), false, .95), "<C <R P", "le coup manquant a bien eu lieu");
    is(b.receive(st(3, Beat::Ready, 2, false), false, 1.1), "<X P", "celui-ci a été coupé avant son coup");
    is(b.receive(st(5, Beat::Ready, 2), false, 1.5), "<X P", "deux gestes plus loin, on ne sait plus : pas de coup inventé");
    is(b.receive(st(6, Beat::Strike, 2), false, 2.1), "<C <R P C", "départ à l'instant même du coup d'avant");
    is(b.receive(st(7, Beat::Done, 2.3), false, 2.7), "<R P C R", "un coup entier entre deux envois");
    is(b.receive(st(8, Beat::Done, 3), false, 3.6), "", "trop vieux pour se voir");
    is(b.receive(st(9, Beat::Broken, 4.5), false, 4.1), "", "arrêté avant qu'on l'ait vu");
    is(b.receive(st(10, Beat::Strike, 5), false, 6), "", "arrivé au milieu d'un long retour");
    is(b.receive(st(10, Beat::Done, 5), false, 6.5), "", "et sa fin reste muette");
    is(b.receive(st(11, Beat::Ready, 8), false, 7.9), "P", "arrivé pendant une longue préparation");
    is(b.receive({}, false, 8), "", "un corps sans geste ne dit rien");
}

static void guesses() {
    Beats b;
    is(b.drop(), "", "rien à annuler");
    is(b.guess(0), "P", "dès l'appui");
    check(b.guessing() && !b.late(.3, .3) && b.late(.31, .3) && b.late(0. / 0., .3), "patience");
    is(b.receive(st(1, Beat::Ready, .4), true, .2), "", "confirmé sans recommencer");
    check(!b.guessing() && !b.late(9, .3), "confirmé");
    is(b.receive(st(1, Beat::Strike, .4), true, .5), "C", "et il frappe");
    is(b.guess(1), "<R P", "on presse avant d'avoir reçu le retour");
    is(b.receive(st(1, Beat::Done, .4), false, 1.05), "", "dont l'arrivée ne trouble rien");
    check(b.guessing(), "on attend toujours");
    is(b.receive(st(2, Beat::Strike, 1.1), true, 1.2), "C", "coup immédiat confirmé");
    is(b.receive(st(2, Beat::Done, 1.1), false, 1.6), "R", "retour");
    b.guess(2);
    is(b.drop(), "X", "refusé");
    is(b.drop(), "", "une seule fois");
    is(b.receive(st(3, Beat::Ready, 3), false, 2.5), "P", "le suivant repart");
    b.receive(st(3, Beat::Done, 3), false, 3.3);
    b.guess(4);
    is(b.receive(st(4, Beat::Ready, 5), false, 4.2), "<X P", "une autre technique est partie");
    b.receive(st(4, Beat::Done, 5), false, 5.3);
    b.guess(6);
    is(b.receive(st(5, Beat::Broken, 7), true, 6.3), "<X", "parti puis coupé aussitôt");
    b.guess(7);
    is(b.drop(), "X", "");
    is(b.guess(7.5), "P", "un refus ne laisse rien à finir");
    check(!b.late(7.8, .3) && b.late(7.9, .3), "la patience part de l'appui");
    is(b.guess(7.6), "<X P", "deux appuis");
    is(b.receive(st(6, Beat::Ready, 8.5), true, 7.7), "", "confirmé");
    is(b.guess(8.6), "", "rien de deviné tant qu'un coup se prépare");
    check(!b.guessing(), "et rien d'attendu");
    is(b.receive(st(6, Beat::Strike, 8.5), true, 8.7), "C", "il frappe");
}

// Une suite de gestes au hasard, dont on ne reçoit qu'une partie : ce qui se montre reste toujours bien formé.
static void chance() {
    std::mt19937 dice(7);
    auto roll = [&dice](int n) { return int(dice() % unsigned(n)); };
    int drops = 0, shown = 0;
    for (int run = 0; run < 4000; ++run) {
        Beats b;
        Beats::State g;
        double t = 0;
        int open = 0, strikes = 0, guesses = 0;  // `open` : 0 rien, 1 préparé, 2 frappé
        auto see = [&](const Beats::List& list) {
            bool now = false;
            for (auto& s : list) {
                if (s.before) check(!now, "ce qui finit passe avant ce qui commence");
                else now = true;
                if (s.beat == Beat::Ready) { check(open == 0, "une préparation commence au repos"); open = 1; }
                else if (s.beat == Beat::Strike) { check(open == 1, "un coup suit sa préparation"); check(!b.guessing() || s.before, "jamais deviné"); open = 2; ++strikes; }
                else if (s.beat == Beat::Done) { check(open == 2, "un retour suit un coup"); open = 0; }
                else if (s.beat == Beat::Broken) { check(open == 1, "seule une préparation s'arrête"); open = 0; }
                else check(false, "temps vide");
            }
        };
        int struck = 0;
        for (int i = 0; i < 40; ++i) {
            t += .05 + roll(6) * .05;
            const bool still = g.beat == Beat::None || g.beat == Beat::Done || g.beat == Beat::Broken;
            if (still) {
                const double cast = roll(2) * .4;
                g = {g.serial + 1, cast > 0 ? Beat::Ready : Beat::Strike, t + cast, g.beat == Beat::Done};
                struck += cast <= 0;
            } else if (g.beat == Beat::Strike) g.beat = Beat::Done;
            else if (t >= g.strike) { g.beat = Beat::Strike; ++struck; }
            else if (roll(3) == 0) g.beat = Beat::Broken;
            if (still && roll(3) == 0 && !b.guessing()) { see(b.guess(t - .04)); ++guesses; }
            if (roll(3)) see(b.receive(g, roll(8) != 0, t));
            if (b.late(t, .3)) { see(b.drop()); ++drops; }
        }
        check(strikes <= struck, "aucun coup inventé");
        check(!b.guessing() || guesses > 0, "rien d'attendu sans appui");
        shown += strikes;
    }
    check(drops > 100 && shown > 10000, "le hasard passe partout");
}

int main() {
    plain();
    gaps();
    guesses();
    chance();
    if (failures) return std::printf("%d echecs\n", failures), 1;
    std::printf("OK gestes montres : suite, sauts, devances, 4000 reseaux au hasard\n");
}
