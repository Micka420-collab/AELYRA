// SHA-256, HMAC et poignée de main d'un service : vecteurs officiels, puis les réponses de server/ledger/link.py.
//   proof_test                                               vecteurs
//   proof_test <clé> <id> <question> <hasard> <réponse>      rejoue une poignée de main et affiche la preuve (tout en hexadécimal)
#include <cstdio>
#include <string>

#include "../../native/net/greeting.h"

using namespace aelyra::net;

static int failed = 0;
static void check(bool ok, const char* what) { if (!ok) { ++failed; std::printf("échec : %s\n", what); } }
static std::string hex(std::string_view s) {
    std::string out;
    for (char c : s) { char b[3]; std::snprintf(b, sizeof b, "%02x", uint8_t(c)); out += b; }
    return out;
}
static std::string raw(const std::string& h) {
    std::string out;
    for (size_t i = 0; i + 1 < h.size(); i += 2) out += char(std::stoi(h.substr(i, 2), nullptr, 16));
    return out;
}
static Digest digest(const std::string& h) { Digest d = {}; const std::string b = raw(h); if (b.size() == d.size()) std::memcpy(d.data(), b.data(), d.size()); return d; }
static std::string sha(std::string_view s) { Sha256 h; h.add(s); return hex(view(h.end())); }

int main(int argc, char** argv) {
    if (argc == 6) {
        Greeting g(Role::Zone, argv[2], digest(argv[1]), digest(argv[4]));
        gate::Challenge c;
        c.nonce = digest(argv[3]);
        const std::string proof = g.hear(encode(c));
        gate::Accept a;
        a.mac = digest(argv[5]);
        g.hear(encode(a));
        std::printf("%s %s\n", hex(proof).c_str(), g.state() == Greeting::Proven ? "prouvé" : "refusé");
        return 0;
    }
    // FIPS 180-4
    check(sha("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "message vide");
    check(sha("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", "abc");
    check(sha("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq") == "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1", "deux blocs");
    Sha256 million;
    for (int i = 0; i < 1000; ++i) million.add(std::string(1000, 'a'));
    check(hex(view(million.end())) == "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0", "un million de lettres");
    // Toutes les tailles autour d'un bloc, d'un coup ou octet par octet.
    for (size_t n = 0; n < 200; ++n) {
        std::string s;
        for (size_t i = 0; i < n; ++i) s += char(i * 7);
        Sha256 slow;
        for (char c : s) slow.add({&c, 1});
        check(hex(view(slow.end())) == sha(s), "octet par octet");
    }
    // RFC 4231, cas 1 et 2, clés complétées à 32 octets par des zéros comme le veut HMAC.
    Digest key = {};
    for (size_t i = 0; i < 20; ++i) key[i] = 0x0b;
    check(hex(view(hmac(key, {"Hi ", "There"}))) == "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7", "RFC 4231, cas 1");
    key = {'J', 'e', 'f', 'e'};
    check(hex(view(hmac(key, {"what do ya want for nothing?"}))) == "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843", "RFC 4231, cas 2");
    // Ce qui arrive dans le désordre, deux fois ou d'un autre genre ferme la porte.
    gate::Challenge c;
    gate::Accept a;
    Greeting early(Role::Zone, "z", {}, {});
    check(early.hear(encode(a)).empty() && early.state() == Greeting::Refused, "réponse avant la question");
    check(early.hear(encode(c)).empty() && early.state() == Greeting::Refused, "un refus est définitif");
    Greeting twice(Role::Zone, "z", {}, {});
    check(!twice.hear(encode(c)).empty() && twice.hear(encode(c)).empty() && twice.state() == Greeting::Refused, "deux questions");
    Greeting junk(Role::Zone, "z", {}, {});
    check(junk.hear("\x07zz").empty() && junk.state() == Greeting::Refused, "octets au hasard");
    Greeting forged(Role::Zone, "z", {}, {});
    forged.hear(encode(c));
    check(forged.hear(encode(a)).empty() && forged.state() == Greeting::Refused, "fausse signature");
    std::printf(failed ? "%d échecs\n" : "preuves : tout passe\n", failed);
    return failed != 0;
}
