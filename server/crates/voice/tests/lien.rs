//! Le lien avec le Royaume, vu du relais : il s'ouvre, il se tait, il renvoie. Sans Royaume, le relais ne sert personne.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_voice::{Action, Card, Input, Ms, Output, SILENCE, Station, rules::Rules};
use aelyra_wire::*;

struct Post {
    station: Station,
    now: Ms,
}
impl Post {
    fn new() -> Self {
        let rules = Rules::read(&std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")).unwrap();
        let card = Card { boot: 7, address: ("voix.essai".into(), 7100), inner: ("192.0.2.2".into(), 7100) };
        Self { station: Station::new(rules, card), now: 1000 }
    }
    fn feed(&mut self, input: Input) -> Vec<Output> {
        let mut out = vec![];
        self.station.handle(self.now, input, &mut out);
        out
    }
    /// Un lien ouvert, et une personne servie.
    fn open() -> Self {
        let mut p = Self::new();
        assert!(p.feed(Input::Up).is_empty(), "le Royaume parle le premier");
        assert_eq!(p.feed(Input::Realm(hello(CONTRACT))), [here()]);
        assert_eq!(p.feed(Input::Realm(ana())), [Output::Do(Action::Open { seat: 5, key: [5; 32], post: false })]);
        p
    }
    fn alone(&self) -> bool {
        !self.station.on_air() && self.station.relay.people() == 0
    }
}
fn hello(contract: u64) -> VoiceDown {
    VoiceDown::Hello { contract, server_ms: 1_000_000, proof: [9; 32] }
}
fn here() -> Output {
    Output::Realm(VoiceUp::Here { contract: CONTRACT, boot: 7, address: "voix.essai".into(), port: 7100, inner: "192.0.2.2".into(), inner_port: 7100 })
}
fn ana() -> VoiceDown {
    VoiceDown::Person {
        seat: 5,
        key: [5; 32],
        who: "ana".into(),
        account: 1,
        open: VoiceOpen { near: true, party: true, guild: true },
        ties: Bonds { party: 0, leads: false, guild: String::new(), party_open_ms: 0, guild_open_ms: 0, voice: true },
        foes: false,
        silent_ms: 0,
        post: 0,
        epoch: 0,
        scene: 0,
        zone: String::new(),
        muted: vec![],
        blocked: vec![],
    }
}
const GONE: Output = Output::Do(Action::Close { seat: 5 });

#[test]
fn il_bat_toutes_les_deux_secondes_tant_que_le_royaume_repond() {
    let mut p = Post::open();
    p.now += 50;
    assert!(p.feed(Input::Tick).is_empty()); // la première tournée est passée
    p.now -= 50;
    for n in 1..=20 {
        assert_eq!(p.station.deadline(), Some(p.now + 2000));
        p.now += 2000;
        assert_eq!(p.feed(Input::Tick), [Output::Realm(VoiceUp::Beat { n })]);
        assert!(p.feed(Input::Realm(VoiceDown::Beat { n, server_ms: 1_000_000 + p.now })).is_empty());
    }
    assert_eq!(p.station.relay.people(), 1);
}

#[test]
fn un_royaume_muet_est_quitte_avant_de_lire_quoi_que_ce_soit() {
    let mut p = Post::open();
    p.now += SILENCE - 1;
    p.feed(Input::Tick);
    assert_eq!(p.station.relay.people(), 1);
    p.now += 1;
    // Figé puis réveillé, il trouve ce message : il date d'avant, et ne rend pas les places.
    let out = p.feed(Input::Realm(ana()));
    assert_eq!(out, [GONE, Output::HangUp { why: "le Royaume ne répond plus".into(), unwelcome: false }]);
    assert!(p.alone());
}

#[test]
fn renvoye_il_raccroche_et_attend_avant_de_rappeler() {
    for (msg, said) in [(VoiceDown::Away { why: "un autre".into() }, "un autre"), (hello(CONTRACT ^ 1), "le Royaume parle une autre version du contrat")] {
        let mut p = Post::open();
        assert_eq!(p.feed(Input::Realm(msg)), [GONE, Output::HangUp { why: said.into(), unwelcome: true }]);
        assert!(p.alone());
    }
}

#[test]
fn un_lien_neuf_ou_perdu_ferme_les_places_du_precedent() {
    for input in [Input::Up, Input::Down] {
        let mut p = Post::open();
        assert_eq!(p.feed(input), [GONE]);
        assert!(p.alone());
        // Rien ne compte avant les présentations.
        assert!(p.feed(Input::Realm(ana())).is_empty() && p.alone());
    }
}
