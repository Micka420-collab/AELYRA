//! Qui entend qui, vu depuis les jeux : chaque auditeur ne lit que les paquets qu'il reçoit.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use VoiceChannel::{Guild, Near, Party};
use VoiceMode::{Shout, Speech, Whisper};
use aelyra_voice::{Action, Event, Ms, Relay, Seat, receipt, rules::Rules};
use aelyra_wire::*;
use std::collections::{BTreeMap, BTreeSet, HashMap};

const REFUGE: &str = "orea_refuge";
const ROOFS: &str = "halmyre_roofs";
/// Une zone où l'on crie sans se battre entre joueurs.
const WILD: &str = "star_ridge";
/// Vingt millisecondes d'Opus en large bande, telles que le jeu les produit.
const VOICE: [u8; 60] = [0x48; 60];

fn rules() -> Rules {
    Rules::read(&std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")).unwrap()
}

/// Ce que le Royaume sait de quelqu'un.
#[derive(Clone)]
struct Row {
    seat: Seat,
    account: u64,
    open: VoiceOpen,
    ties: Bonds,
    foes: bool,
    silent_ms: Ms,
    post: Seat,
    epoch: u64,
    scene: u64,
    zone: &'static str,
    muted: BTreeSet<u64>,
    blocked: BTreeSet<u64>,
}
/// Un jeu honnête : il apprend les noms avec les voix, et ne sait rien d'autre.
#[derive(Default)]
struct Game {
    names: HashMap<u8, VoiceName>,
    got: Vec<(String, VoiceChannel, VoiceMode, u8, u16, bool)>,
    held: Option<VoiceHeld>,
    at: u16,
    packets: usize,
}

struct Bench {
    relay: Relay,
    now: Ms,
    rows: BTreeMap<String, Row>,
    games: HashMap<Seat, Game>,
    open: BTreeSet<Seat>,
    looks: Vec<(Seat, VoicePair)>,
    count: u32,
}
impl Bench {
    /// L'heure du relais n'est pas celle du Royaume : 1 000 000 de plus.
    fn new() -> Self {
        let mut b = Self { relay: Relay::new(rules()), now: 5000, rows: BTreeMap::new(), games: HashMap::new(), open: BTreeSet::new(), looks: vec![], count: 100 };
        b.realm(VoiceDown::Hello { contract: CONTRACT, server_ms: 1_005_000, proof: [9; 32] });
        b.realm(VoiceDown::Post { seat: 1, key: [1; 32] });
        b
    }
    fn realm(&mut self, msg: VoiceDown) {
        self.event(Event::Realm(msg));
    }
    fn event(&mut self, event: Event) {
        let mut out = vec![];
        self.relay.handle(self.now, event, &mut out);
        let bad = self.relay.audit();
        assert!(bad.is_empty(), "{bad:?}");
        for action in out {
            match action {
                Action::Open { seat, .. } => {
                    assert!(self.open.insert(seat));
                    self.games.insert(seat, Game::default());
                }
                Action::Close { seat } => assert!(self.open.remove(&seat)),
                Action::Post { seat, msg: PostDown::Look { pairs } } => {
                    assert!((1..=64).contains(&pairs.len()));
                    self.looks.extend(pairs.into_iter().map(|p| (seat, p)));
                }
                Action::Post { .. } => panic!("la coquille seule vérifie les adresses"),
                Action::Talk { seat, msg } => {
                    assert!(self.open.contains(&seat), "un paquet pour une place fermée");
                    // En-tête, sceau, UDP et IPv6 compris, un paquet n'est jamais coupé en route.
                    assert!(msg.encode().unwrap().len() + 5 + 16 + 48 <= 1280);
                    let game = self.games.get_mut(&seat).unwrap();
                    game.packets += 1;
                    match msg {
                        TalkDown::Pulse { held, .. } => game.held = Some(held),
                        TalkDown::Check { .. } => panic!("la coquille seule vérifie les adresses"),
                        TalkDown::Mix { clips, names } => {
                            for n in names {
                                game.names.insert(n.voice, n);
                            }
                            for c in clips {
                                let n = game.names.get(&c.voice).expect("une voix sans nom");
                                game.got.push((n.who.clone(), n.channel, n.mode, c.gain, c.at, c.end));
                            }
                        }
                    }
                }
            }
        }
    }
    /// Dit au relais tout ce que le Royaume sait de cette personne.
    fn tell(&mut self, who: &str, change: impl FnOnce(&mut Row)) {
        change(self.rows.get_mut(who).unwrap());
        let r = self.rows[who].clone();
        self.realm(VoiceDown::Person {
            seat: r.seat,
            key: [r.seat as u8; 32],
            who: who.into(),
            account: r.account,
            open: r.open,
            ties: r.ties,
            foes: r.foes,
            silent_ms: r.silent_ms,
            post: r.post,
            epoch: r.epoch,
            scene: r.scene,
            zone: r.zone.into(),
            muted: r.muted.into_iter().collect(),
            blocked: r.blocked.into_iter().collect(),
        });
    }
    /// Quelqu'un arrive, voix ouverte partout, à cet endroit d'une zone où l'on peut crier.
    fn join(&mut self, who: &str, x: f32) -> &mut Self {
        self.count += 1;
        let ties = Bonds { party: 0, leads: false, guild: String::new(), party_open_ms: 0, guild_open_ms: 0, voice: true };
        let row = Row {
            seat: self.count,
            account: self.count as u64,
            open: VoiceOpen { near: true, party: true, guild: true },
            ties,
            foes: false,
            silent_ms: 0,
            post: 1,
            epoch: self.count as u64 * 10,
            scene: 7,
            zone: WILD,
            muted: BTreeSet::new(),
            blocked: BTreeSet::new(),
        };
        self.rows.insert(who.into(), row);
        self.tell(who, |_| ());
        self.pulse(who, 7);
        self.at(who, x);
        self
    }
    fn seat(&self, who: &str) -> Seat {
        self.rows[who].seat
    }
    fn account(&self, who: &str) -> u64 {
        self.rows[who].account
    }
    fn pulse(&mut self, who: &str, ears: u8) {
        let seat = self.seat(who);
        self.event(Event::Talk { seat, msg: TalkUp::Pulse { t: 1, token: 0, ears }, lost: 0 });
    }
    fn at(&mut self, who: &str, x: f32) {
        self.spot(1, false, self.rows[who].epoch, [x, 0.0, 0.0]);
    }
    fn spot(&mut self, seat: Seat, sees: bool, epoch: u64, [x, y, z]: [f32; 3]) {
        self.event(Event::Post { seat, msg: PostUp::Spots { sees, rows: vec![VoiceSpot { epoch, x, y, z }] } });
    }
    fn wait(&mut self, ms: Ms) {
        for _ in 0..ms.div_ceil(5) {
            self.now += 5;
            self.event(Event::Tick);
        }
    }
    /// Vingt millisecondes de voix, puis le temps qu'elles arrivent.
    fn say(&mut self, who: &str, channel: VoiceChannel, mode: VoiceMode) {
        self.slice(who, channel, mode, false);
        self.wait(20);
    }
    fn slice(&mut self, who: &str, channel: VoiceChannel, mode: VoiceMode, end: bool) {
        let seat = self.seat(who);
        let game = self.games.get_mut(&seat).unwrap();
        game.at = game.at.wrapping_add(1);
        let at = game.at;
        self.raw(who, at, channel, mode, end, &VOICE, &[]);
    }
    #[allow(clippy::too_many_arguments)]
    fn raw(&mut self, who: &str, at: u16, channel: VoiceChannel, mode: VoiceMode, end: bool, opus: &[u8], before: &[u8]) {
        let msg = TalkUp::Sound { at, channel, mode, end, opus: opus.to_vec(), before: before.to_vec() };
        self.event(Event::Talk { seat: self.seat(who), msg, lost: 0 });
    }
    /// La touche descend : rien n'est encore dit.
    fn announce(&mut self, who: &str, channel: VoiceChannel, mode: VoiceMode) {
        let at = self.games[&self.seat(who)].at.wrapping_add(1);
        self.raw(who, at, channel, mode, false, &[], &[]);
    }
    /// Une tranche arrivée juste après une tournée : elle attend la suivante chez le relais.
    fn waiting(&mut self, who: &str, channel: VoiceChannel, mode: VoiceMode) {
        self.wait(20);
        self.slice(who, channel, mode, false);
        self.event(Event::Tick);
        for game in self.games.values_mut() {
            game.got.clear();
        }
        self.slice(who, channel, mode, false);
    }
    /// Vide ce que ce jeu a reçu, et le rend.
    fn got(&mut self, who: &str) -> Vec<(String, VoiceChannel, VoiceMode, u8, u16, bool)> {
        let seat = self.seat(who);
        std::mem::take(&mut self.games.get_mut(&seat).unwrap().got)
    }
    fn hears(&mut self, who: &str) -> Vec<String> {
        let names: BTreeSet<String> = self.got(who).into_iter().filter(|c| c.3 > 0).map(|c| c.0).collect();
        names.into_iter().collect()
    }
    /// `who` dit une tranche ; chacun des autres l'entend, ou non.
    fn reaches(&mut self, who: &str, channel: VoiceChannel, mode: VoiceMode) -> Vec<String> {
        let all: Vec<String> = self.rows.keys().cloned().collect();
        for name in &all {
            self.got(name);
        }
        self.say(who, channel, mode);
        all.into_iter().filter(|name| self.hears(name).iter().any(|n| n == who)).collect()
    }
    fn held(&mut self, who: &str) -> VoiceHeld {
        self.games[&self.seat(who)].held.unwrap()
    }
}
fn names(list: &[&str]) -> Vec<String> {
    list.iter().map(|s| s.to_string()).collect()
}

#[test]
fn plus_on_est_loin_moins_on_entend_puis_plus_rien() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 3.0).join("cyr", 10.0).join("dan", 14.0).join("eve", 15.0).join("fay", 16.0).join("gil", 300.0);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob", "cyr", "dan"]), "sous deux centièmes du volume, plus un paquet");
    b.say("ana", Near, Speech);
    let gain = |b: &mut Bench, who| b.got(who)[0].3;
    // Volume = (portée restante / portée utile)², et le jeu en reçoit la racine sur 255.
    assert_eq!((gain(&mut b, "bob"), gain(&mut b, "cyr"), gain(&mut b, "dan")), (255, 128, 43));
    assert_eq!(b.reaches("ana", Near, Whisper), names(&["bob"]));
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob", "cyr", "dan", "eve", "fay"]));
}

#[test]
fn personne_ne_s_entend_soi_meme_ni_ne_sait_qui_l_ecoute() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    let seat = b.seat("ana");
    b.wait(50);
    let before = b.games[&seat].packets;
    for _ in 0..50 {
        b.say("ana", Near, Speech);
    }
    assert_eq!((b.hears("ana"), b.games[&seat].packets - before), (vec![], 0));
    assert_eq!(b.hears("bob"), names(&["ana"]));
}

#[test]
fn en_lieu_sur_la_voix_porte_moins_et_l_on_ne_crie_pas() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 10.5).join("cyr", 13.0);
    for who in ["ana", "bob", "cyr"] {
        b.tell(who, |r| r.zone = REFUGE);
    }
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]), "seize mètres deviennent douze");
    b.wait(400);
    assert_eq!(b.reaches("ana", Near, Shout), names(&[]));
    assert_eq!(b.held("ana"), VoiceHeld::Place);
    b.tell("ana", |r| r.zone = "zone_inconnue");
    b.at("ana", 0.0);
    assert_eq!(b.reaches("ana", Near, Shout), names(&[]), "une zone inconnue est un lieu sûr");
}

#[test]
fn un_cri_dure_cinq_secondes_puis_demande_du_souffle() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 30.0);
    let mut heard = 0;
    for _ in 0..500 {
        b.say("ana", Near, Shout);
        heard += b.hears("bob").len();
        b.at("ana", 0.0);
        b.at("bob", 30.0);
    }
    assert!((250..=252).contains(&heard), "cinq secondes de cri en font 250 tranches, pas {heard}");
    assert_eq!(b.held("ana"), VoiceHeld::Breath);
    // Ni changer de voix, ni revenir sous une autre place ne rend le souffle.
    b.at("ana", 0.0);
    b.say("ana", Near, Speech);
    assert!(b.reaches("ana", Near, Shout).is_empty());
    let seat = b.seat("ana");
    b.realm(VoiceDown::Leave { seat });
    b.join("ana", 0.0);
    assert!(b.reaches("ana", Near, Shout).is_empty());
    b.wait(9_600);
    b.at("ana", 0.0);
    b.at("bob", 30.0);
    assert!(b.reaches("ana", Near, Shout).is_empty(), "il manque encore un peu de temps");
    b.wait(700);
    b.at("ana", 0.0);
    b.at("bob", 30.0);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]));
}

#[test]
fn un_trou_du_reseau_ne_coupe_pas_un_cri_mais_le_relacher_oui() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 30.0);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]));
    b.wait(800);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]), "le même cri reprend");
    b.slice("ana", Near, Shout, true);
    b.wait(20);
    assert!(b.reaches("ana", Near, Shout).is_empty(), "relâché, il est fini");
    assert_eq!(b.held("ana"), VoiceHeld::Breath);
}

#[test]
fn parler_normalement_finit_un_cri() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 30.0);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]));
    b.say("ana", Near, Speech);
    assert!(b.reaches("ana", Near, Shout).is_empty(), "sinon un cri durerait cinq secondes de cris, et non cinq secondes");
    assert_eq!(b.held("ana"), VoiceHeld::Breath);
}

#[test]
fn un_cri_annonce_puis_ravale_ne_coute_pas_son_souffle() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 30.0);
    let packets = b.games[&b.seat("bob")].packets;
    for _ in 0..3 {
        b.announce("ana", Near, Shout);
        b.wait(60);
        b.raw("ana", 1, Near, Shout, true, &[], &[]); // la touche remonte avant que le micro n'ait rien donné
        b.wait(200);
    }
    assert_eq!((b.relay.talking(), b.games[&b.seat("bob")].packets), (0, packets), "personne n’a rien su");
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]));
    // Un vrai cri, lui, coûte : ni un trou du réseau, ni une fausse annonce n'effacent ce qui a été crié.
    b.wait(800);
    b.announce("ana", Near, Shout);
    let at = b.games[&b.seat("ana")].at + 1;
    b.raw("ana", at, Near, Shout, true, &[], &[]);
    b.wait(20);
    assert!(b.reaches("ana", Near, Shout).is_empty());
    assert_eq!(b.held("ana"), VoiceHeld::Breath);
}

#[test]
fn une_annonce_en_retard_ne_coupe_pas_la_phrase_suivante() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 3.0);
    // La touche, effleurée en chuchotant : son annonce traîne en route, et la phrase d'après a déjà commencé.
    let late = b.games[&b.seat("ana")].at.wrapping_add(1);
    for _ in 0..3 {
        b.say("ana", Near, Speech);
    }
    let phrases = b.relay.tally.phrases;
    b.raw("ana", late, Near, Whisper, false, &[], &[]);
    b.say("ana", Near, Speech);
    assert_eq!((b.relay.tally.phrases, b.held("ana")), (phrases, VoiceHeld::Free));
}

#[test]
fn un_cri_commence_a_son_premier_mot() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 30.0);
    // Un casque sans fil met deux secondes et demie à s'ouvrir : la touche est tenue, rien n'est encore dit.
    for _ in 0..25 {
        b.announce("ana", Near, Shout);
        b.wait(100);
        b.at("ana", 0.0);
        b.at("bob", 30.0);
    }
    let heard: usize = (0..300)
        .map(|_| {
            b.say("ana", Near, Shout);
            b.at("ana", 0.0);
            b.at("bob", 30.0);
            b.hears("bob").len()
        })
        .sum();
    assert!((250..=252).contains(&heard), "le cri garde ses cinq secondes : {heard} tranches");
    // Et parler autrement, sans avoir crié un mot, ne coûte rien non plus.
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 3.0);
    b.announce("ana", Near, Shout);
    b.say("ana", Near, Speech);
    assert_eq!((b.hears("bob"), b.reaches("ana", Near, Shout)), (names(&["bob"]).iter().map(|_| "ana".to_string()).collect(), names(&["bob"])));
}

#[test]
fn la_fin_d_une_phrase_arrivee_apres_l_annonce_de_la_suivante_n_y_change_rien() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 3.0);
    b.say("ana", Near, Speech);
    // Elle passe d'une touche à l'autre : l'annonce du cri double la fin de la phrase d'avant, que le réseau a retardée.
    let at = b.games[&b.seat("ana")].at;
    b.games.get_mut(&b.seat("ana")).unwrap().at += 1;
    b.announce("ana", Near, Shout);
    b.raw("ana", at + 1, Near, Speech, true, &VOICE, &[]);
    b.wait(20);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]), "sinon le cri serait fini avant d’avoir commencé");
    assert_eq!(b.held("ana"), VoiceHeld::Free);
}

#[test]
fn un_cri_s_eteint_a_son_heure_meme_si_sa_fin_se_perd() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 30.0);
    let start = b.now;
    while b.now < start + 5000 {
        b.say("ana", Near, Shout);
        b.at("ana", 0.0);
        b.at("bob", 30.0);
    }
    b.wait(start + 5265 - b.now);
    assert_eq!((b.relay.talking(), b.relay.mix("bob").len()), (1, 0), "le relais attend encore une suite, mais plus personne ne l’entendrait");
}

#[test]
fn un_cri_s_arrete_en_entrant_dans_un_lieu_sur() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]));
    b.waiting("ana", Near, Shout);
    b.tell("ana", |r| r.zone = REFUGE);
    b.wait(20);
    assert!(b.hears("bob").is_empty(), "même la tranche déjà arrivée, même tout près");
    assert!(b.reaches("ana", Near, Shout).is_empty());
    assert_eq!(b.held("ana"), VoiceHeld::Place);
    b.tell("ana", |r| r.zone = WILD);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]), "ressortie à temps, c’est encore le même cri");
}

#[test]
fn un_cri_relache_la_ou_il_ne_portait_plus_est_fini() {
    for opus in [&VOICE[..], &[]] {
        let mut b = Bench::new();
        b.join("ana", 0.0).join("bob", 1.0);
        assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]));
        b.tell("ana", |r| r.zone = REFUGE);
        b.say("ana", Near, Shout);
        b.raw("ana", 9, Near, Shout, true, opus, &[]);
        b.tell("ana", |r| r.zone = WILD);
        assert!(b.reaches("ana", Near, Shout).is_empty(), "relâché, il ne reprend pas");
        assert_eq!(b.held("ana"), VoiceHeld::Breath);
    }
}

#[test]
fn crier_a_son_groupe_n_est_que_lui_parler() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    b.tell("ana", |r| r.ties.party = 5);
    b.tell("bob", |r| r.ties.party = 5);
    for _ in 0..300 {
        b.say("ana", Party, Shout);
        let got = b.got("bob");
        assert!(!got.is_empty() && got.iter().all(|c| (c.1, c.2, c.3) == (Party, Speech, 255)), "six secondes, sans s’essouffler : {got:?}");
    }
    b.at("ana", 0.0);
    b.at("bob", 30.0);
    assert_eq!(b.reaches("ana", Near, Shout), names(&["bob"]), "et son souffle est intact");
}

#[test]
fn un_jeu_apprend_aussitot_qu_une_voix_change_de_canal_ou_de_ton() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    b.tell("ana", |r| r.ties.party = 5);
    b.tell("bob", |r| r.ties.party = 5);
    for (channel, mode) in [(Near, Speech), (Near, Whisper), (Party, Speech), (Near, Speech)] {
        for _ in 0..5 {
            b.say("ana", channel, mode);
            let got = b.got("bob");
            assert!(!got.is_empty() && got.iter().all(|c| (c.1, c.2) == (channel, mode)), "{channel:?} {mode:?} : {got:?}");
        }
    }
}

#[test]
fn couper_vaut_pour_soi_bloquer_vaut_pour_les_deux_sur_tous_les_canaux() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0).join("eva", 2.0);
    let same = b.account("ana");
    b.tell("eva", |r| r.account = same); // l'autre personnage de la personne qui joue ana
    for who in ["ana", "bob", "eva"] {
        b.tell(who, |r| {
            r.ties.party = 5;
            r.ties.guild = "g:1".into();
        });
    }
    let all = |b: &mut Bench, channel| ["ana", "eva", "bob"].map(|who| b.reaches(who, channel, Speech));
    for channel in [Near, Party, Guild] {
        assert_eq!(all(&mut b, channel), [names(&["bob", "eva"]), names(&["ana", "bob"]), names(&["ana", "eva"])]);
        b.tell("bob", |r| flip(&mut r.muted, same));
        assert_eq!(all(&mut b, channel), [names(&["eva"]), names(&["ana"]), names(&["ana", "eva"])], "bob les a coupées toutes les deux, et elles n’en savent rien");
        b.tell("bob", |r| {
            r.muted.clear();
            r.blocked.insert(same);
        });
        assert_eq!(all(&mut b, channel), [names(&["eva"]), names(&["ana"]), names(&[])]);
        b.tell("bob", |r| r.blocked.clear());
    }
}

#[test]
fn un_reglage_vaut_aussi_pour_la_tranche_deja_arrivee() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    b.waiting("ana", Near, Speech);
    let ana = b.account("ana");
    b.tell("bob", |r| flip(&mut r.blocked, ana));
    b.wait(50);
    let got = b.got("bob");
    assert!(got.iter().all(|c| c.3 == 0 && c.5), "seulement la fin de la phrase : {got:?}");
    assert_eq!(got.len(), 1);
}

#[test]
fn groupe_et_guilde_s_entendent_de_loin_et_restent_entre_eux() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 500.0).join("cyr", 1.0).join("dan", 2.0);
    b.tell("ana", |r| r.ties.party = 5);
    b.tell("bob", |r| r.ties.party = 5);
    b.tell("cyr", |r| r.ties.party = 6);
    b.tell("ana", |r| r.ties.guild = "g:1".into());
    b.tell("dan", |r| r.ties.guild = "g:1".into());
    assert_eq!(b.reaches("ana", Party, Speech), names(&["bob"]));
    assert_eq!(b.reaches("ana", Guild, Speech), names(&["dan"]));
    assert_eq!(b.reaches("ana", Near, Speech), names(&["cyr", "dan"]));
    // Partout, même quand la zone ne dit plus où l'on est, et sans tenir compte du cri.
    b.tell("bob", |r| r.post = 0);
    b.wait(3000);
    assert_eq!(b.reaches("ana", Party, Shout), names(&["bob"]));
    assert_eq!(b.reaches("bob", Party, Speech), names(&["ana"]));
    b.say("bob", Near, Speech);
    assert_eq!(b.held("bob"), VoiceHeld::Nowhere);
    b.say("bob", Guild, Speech);
    assert_eq!(b.held("bob"), VoiceHeld::Alone);
}

#[test]
fn quitter_son_groupe_coupe_la_phrase_en_cours() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0).join("cyr", 2.0);
    for (who, party) in [("ana", 5), ("bob", 5), ("cyr", 6)] {
        b.tell(who, |r| r.ties.party = party);
    }
    b.say("ana", Party, Speech);
    assert_eq!(b.hears("bob"), names(&["ana"]));
    b.waiting("ana", Party, Speech);
    b.tell("ana", |r| r.ties.party = 6);
    b.wait(20);
    assert!(b.hears("bob").is_empty() && b.hears("cyr").is_empty(), "dite à l’ancien groupe, elle n’arrive ni à l’un ni à l’autre");
    assert_eq!(b.reaches("ana", Party, Speech), names(&["cyr"]));
}

#[test]
fn la_fin_d_une_phrase_ne_va_jamais_aux_auditeurs_de_la_suivante() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0).join("cyr", 500.0).join("dan", 900.0);
    b.tell("ana", |r| r.ties.guild = "g:1".into());
    b.tell("cyr", |r| r.ties.guild = "g:1".into());
    // Un paquet en retard, et tout arrive à la fois : la fin d'une phrase dite tout près, puis le début d'une autre à la guilde.
    b.slice("ana", Near, Speech, false);
    b.wait(20);
    let first = b.games[&b.seat("bob")].got[0].4;
    // Une voix lointaine vient de faire partir une tournée : la suivante n'est due que dans dix millisecondes.
    b.slice("dan", Near, Speech, false);
    b.event(Event::Tick);
    b.now += 5;
    b.slice("ana", Near, Speech, true);
    b.slice("ana", Guild, Speech, false);
    b.wait(20);
    let got = |b: &mut Bench, who: &str| b.got(who).into_iter().filter(|c| c.3 > 0).map(|c| (c.1, c.4 - first)).collect::<Vec<_>>();
    assert_eq!(got(&mut b, "bob"), [(Near, 0), (Near, 1)], "qui écoutait la première phrase en reçoit la fin");
    assert_eq!(got(&mut b, "cyr"), [(Guild, 2)]);

    // Une tranche coupée avant d'être remise ne ressort pas à la phrase d'après.
    b.waiting("ana", Near, Speech);
    b.tell("ana", |r| r.scene = 8);
    b.wait(5000);
    b.say("ana", Guild, Speech);
    assert_eq!((b.hears("bob"), b.got("cyr").iter().filter(|c| c.3 > 0).count()), (names(&[]), 1));
}

#[test]
fn des_adversaires_ne_s_entendent_que_si_les_deux_le_veulent() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]), "pas d’adversaires en frontière");
    b.tell("ana", |r| r.zone = ROOFS);
    b.at("ana", 0.0);
    assert!(b.reaches("ana", Near, Speech).is_empty() && b.reaches("bob", Near, Speech).is_empty());
    b.tell("ana", |r| r.foes = true);
    assert!(b.reaches("ana", Near, Speech).is_empty(), "un seul accord ne suffit pas");
    b.tell("bob", |r| r.foes = true);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]));
    // Une protection commune en fait des alliés, jusqu'à ce que chacun l'ait ouverte.
    for who in ["ana", "bob"] {
        b.tell(who, |r| {
            r.foes = false;
            r.ties.guild = "g:1".into();
        });
    }
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]));
    let soon = b.now + 1_000_000 + 1000;
    b.tell("ana", |r| r.ties.guild_open_ms = soon);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]), "une seule ouverture ne suffit pas");
    b.tell("bob", |r| r.ties.guild_open_ms = soon);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]), "pas encore l’heure");
    b.wait(1000);
    assert!(b.reaches("ana", Near, Speech).is_empty(), "l’heure passée, ce sont des adversaires");
}

#[test]
fn une_voix_coupee_par_des_signalements_garde_son_groupe() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    for who in ["ana", "bob"] {
        b.tell(who, |r| r.ties.party = 5);
    }
    let until = b.now + 1_000_000 + 1500;
    b.waiting("ana", Near, Speech);
    b.tell("ana", |r| r.silent_ms = until);
    b.wait(20);
    assert!(b.hears("bob").is_empty(), "elle s’arrête en pleine phrase");
    b.say("ana", Near, Speech);
    assert_eq!(b.held("ana"), VoiceHeld::Silenced);
    assert_eq!(b.reaches("ana", Party, Speech), names(&["bob"]));
    assert_eq!(b.reaches("bob", Near, Speech), names(&["ana"]), "elle entend toujours");
    b.wait(1500);
    b.at("ana", 0.0);
    b.at("bob", 1.0);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]), "sa voix revient seule");
}

#[test]
fn un_canal_ferme_ne_parle_ni_n_ecoute() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    for who in ["ana", "bob"] {
        b.tell(who, |r| r.ties.party = 5);
    }
    // Un parent n'a ouvert que le groupe.
    b.tell("bob", |r| r.open = VoiceOpen { near: false, party: true, guild: false });
    assert!(b.reaches("ana", Near, Speech).is_empty() && b.reaches("bob", Near, Speech).is_empty());
    assert_eq!(b.held("bob"), VoiceHeld::Closed);
    assert_eq!(b.reaches("ana", Party, Speech), names(&["bob"]));
    assert_eq!(b.reaches("bob", Party, Speech), names(&["ana"]));
    // Le permis qui se referme coupe aussitôt.
    b.waiting("bob", Party, Speech);
    b.tell("bob", |r| r.open.party = false);
    b.wait(20);
    assert!(b.hears("ana").is_empty(), "la tranche déjà arrivée ne part pas");
}

#[test]
fn chacun_choisit_ce_qu_il_ecoute() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    for who in ["ana", "bob"] {
        b.tell(who, |r| r.ties.party = 5);
    }
    b.pulse("bob", 0);
    assert!(b.reaches("ana", Near, Speech).is_empty() && b.reaches("ana", Party, Speech).is_empty());
    b.pulse("bob", 2);
    assert!(b.reaches("ana", Near, Speech).is_empty());
    assert_eq!(b.reaches("ana", Party, Speech), names(&["bob"]));
}

#[test]
fn une_position_perdue_ou_d_une_autre_zone_ne_compte_pas() {
    let mut b = Bench::new();
    b.realm(VoiceDown::Post { seat: 2, key: [2; 32] });
    b.join("ana", 0.0).join("bob", 1.0);
    b.wait(1900);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]));
    b.wait(200);
    assert!(b.reaches("ana", Near, Speech).is_empty(), "deux secondes sans nouvelle : elle n’est nulle part");
    // L'autre zone, une époque passée ou une place fausse ne placent personne.
    let epoch = b.rows["ana"].epoch;
    b.at("bob", 1.0);
    b.spot(2, false, epoch, [0.0; 3]);
    b.spot(1, false, epoch - 1, [0.0; 3]);
    b.spot(99, false, epoch, [0.0; 3]);
    assert!(b.reaches("ana", Near, Speech).is_empty());
    b.at("ana", 0.0);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]));
    // Un voyage : nouvelle époque, autre zone. L'ancienne place ne vaut plus rien, même au même endroit.
    b.tell("ana", |r| {
        r.epoch += 1;
        r.post = 2;
        r.scene = 8;
    });
    b.at("ana", 0.0);
    assert!(b.reaches("ana", Near, Speech).is_empty());
    b.spot(2, false, epoch + 1, [0.0; 3]);
    assert!(b.reaches("ana", Near, Speech).is_empty(), "deux lieux différents, mêmes coordonnées");
}

#[test]
fn une_zone_qui_ferme_son_poste_ne_laisse_personne_quelque_part() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]));
    b.realm(VoiceDown::Leave { seat: 1 });
    assert!(b.reaches("ana", Near, Speech).is_empty());
    assert_eq!(b.held("ana"), VoiceHeld::Nowhere, "son jeu le lui dit tout de suite, sans attendre que sa place soit trop vieille");
    // Une autre zone les reprend : ils se réentendent dès qu'elle dit où ils sont.
    b.realm(VoiceDown::Post { seat: 2, key: [2; 32] });
    for (who, x) in [("ana", 0.0), ("bob", 1.0)] {
        b.tell(who, |r| r.post = 2);
        b.spot(2, false, b.rows[who].epoch, [x, 0.0, 0.0]);
    }
    assert_eq!((b.reaches("ana", Near, Speech), b.held("ana")), (names(&["bob"]), VoiceHeld::Free));
}

#[test]
fn deux_etages_comptent_dans_la_distance() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 0.0);
    b.spot(1, false, b.rows["bob"].epoch, [0.0, 0.0, 14.0]);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]));
    b.spot(1, false, b.rows["bob"].epoch, [0.0, 0.0, -17.0]);
    assert!(b.reaches("ana", Near, Speech).is_empty());
    b.spot(1, false, b.rows["bob"].epoch, [f32::MAX; 3]);
    assert!(b.reaches("ana", Near, Speech).is_empty(), "une position absurde n’est proche de personne");
}

/// Une zone qui voit les murs : elle dit où sont ces personnes.
fn place(b: &mut Bench, spots: &[(&str, f32)]) {
    for (who, x) in spots {
        b.spot(1, true, b.rows[*who].epoch, [*x, 0.0, 0.0]);
    }
}
/// La zone répond à tout ce qu'on lui a demandé, et rend le nombre de questions.
fn count(b: &mut Bench, walls: impl Fn(u64, u64) -> u8) -> usize {
    let rows: Vec<VoiceWall> = b.looks.drain(..).map(|(_, p)| VoiceWall { a: p.a, b: p.b, walls: walls(p.a, p.b) }).collect();
    let asked = rows.len();
    b.event(Event::Post { seat: 1, msg: PostUp::Walls { rows } });
    asked
}

#[test]
fn les_murs_etouffent_et_l_inconnu_se_tait() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 3.0).join("cyr", 300.0).join("dan", 15.0);
    place(&mut b, &[("ana", 0.0), ("bob", 3.0), ("cyr", 300.0), ("dan", 15.0)]); // à quinze mètres, la voix est déjà trop faible
    let packets = b.games[&b.seat("bob")].packets;
    for _ in 0..30 {
        b.say("ana", Near, Speech);
    }
    let pair = VoicePair { a: b.rows["ana"].epoch, b: b.rows["bob"].epoch };
    assert_eq!(b.looks, [(1, pair.clone())], "on ne demande que les murs utiles, une fois");
    assert_eq!(b.games[&b.seat("bob")].packets, packets, "sans réponse, ni voix, ni nom, ni reçu");
    let wall = |gain: f64| (gain.sqrt() * 255.0).round() as u8;
    let answer = |b: &mut Bench, seat, walls| {
        let rows = vec![VoiceWall { a: pair.a, b: pair.b, walls }];
        b.event(Event::Post { seat, msg: PostUp::Walls { rows } });
        b.got("bob");
        b.say("ana", Near, Speech);
        b.got("bob").iter().map(|c| c.3).find(|gain| *gain > 0)
    };
    assert_eq!(answer(&mut b, 1, 0), Some(255), "aussitôt la réponse, aussitôt la voix");
    assert_eq!(answer(&mut b, 1, 2), Some(wall(0.1225)));
    assert_eq!(answer(&mut b, 1, 3), Some(wall(0.0429)));
    assert_eq!(answer(&mut b, 1, 4), None, "quatre murs : plus rien");
    assert_eq!(answer(&mut b, 1, 255), None);
    b.realm(VoiceDown::Post { seat: 2, key: [2; 32] });
    assert_eq!(answer(&mut b, 2, 0), None, "la réponse d’une autre zone ne compte pas");
    assert_eq!(answer(&mut b, 1, 1), Some(wall(0.35)));
    // Plus de zone : plus personne autour, sans attendre que les positions vieillissent.
    b.realm(VoiceDown::Leave { seat: 1 });
    b.got("bob");
    b.say("ana", Near, Speech);
    assert_eq!(b.hears("bob"), names(&[]));
}

#[test]
fn la_touche_previent_et_le_premier_mot_ne_se_perd_pas() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 3.0);
    place(&mut b, &[("ana", 0.0), ("bob", 3.0)]);
    let packets = b.games[&b.seat("bob")].packets;
    b.announce("ana", Near, Speech);
    b.wait(40);
    assert_eq!((count(&mut b, |_, _| 0), b.relay.talking()), (1, 1), "la question part dès que la touche descend");
    for _ in 0..5 {
        b.announce("ana", Near, Speech); // le micro tarde : elle le redit
        b.wait(100);
    }
    assert_eq!(b.games[&b.seat("bob")].packets, packets, "rien n’est dit : ni voix, ni nom, ni reçu");
    b.say("ana", Near, Speech);
    let got = b.got("bob");
    assert_eq!((got.len(), got[0].3, b.looks.len()), (1, 255, 0), "le premier mot arrive entier, sans attendre la zone");
    // Un refus se sait aussi avant le premier mot.
    let realm = b.now + 1_000_000;
    b.tell("ana", |r| r.silent_ms = realm + 60_000);
    b.wait(1100);
    b.announce("ana", Near, Speech);
    b.wait(20);
    assert_eq!((b.held("ana"), b.relay.talking()), (VoiceHeld::Silenced, 0));
}

#[test]
fn les_murs_se_redemandent_quand_on_bouge_et_une_question_a_la_fois() {
    // Une seconde de voix, tranche par tranche ; la zone redit les positions et répond, ou non. Rend les questions posées.
    let speak = |b: &mut Bench, seconds: u32, x: &mut f32, step: f32, answers: bool| -> usize {
        let mut asked = 0;
        for i in 0..seconds * 50 {
            if i % 12 == 0 {
                *x += step;
                place(b, &[("ana", 0.0), ("bob", *x)]);
            }
            b.say("ana", Near, Speech);
            asked += if answers { count(b, |_, _| 0) } else { std::mem::take(&mut b.looks).len() };
        }
        asked
    };
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    let mut x = 1.0;
    speak(&mut b, 1, &mut x, 0.0, true);
    assert!((4..=5).contains(&speak(&mut b, 10, &mut x, 0.0, true)), "personne ne bouge : une porte, toutes les deux secondes");
    assert!((16..=20).contains(&speak(&mut b, 10, &mut x, 0.3, true)), "quelqu’un marche : deux fois par seconde");
    b.got("bob");
    // La zone ne répond plus : pas une question de plus sans attendre, et la voix entendue continue un moment.
    let asked = speak(&mut b, 6, &mut x, -0.3, false);
    assert!((3..=4).contains(&asked), "sans réponse, toutes les deux secondes : {asked}");
    let heard = b.got("bob").iter().filter(|c| c.3 > 0).count();
    assert!((125..=175).contains(&heard), "en marchant, elle s’entend trois secondes au plus sur le dernier compte : {heard} tranches");
}

#[test]
fn un_compte_de_murs_ne_vaut_que_la_ou_il_a_ete_fait() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 2.0);
    let phrase = |b: &mut Bench, bob: f32, walls: Option<u8>| {
        b.wait(6000);
        place(b, &[("ana", 0.0), ("bob", bob)]);
        b.looks.clear();
        b.got("bob");
        let mut heard = vec![];
        for _ in 0..25 {
            b.say("ana", Near, Speech);
            if let Some(walls) = walls {
                count(b, |_, _| walls);
            }
            heard.push(!b.hears("bob").is_empty());
        }
        b.slice("ana", Near, Speech, true);
        b.wait(20);
        heard
    };
    assert_eq!(phrase(&mut b, 2.0, Some(0)).iter().filter(|h| !**h).count(), 1, "la première fois, le temps d’une réponse");
    assert!(phrase(&mut b, 2.0, Some(0)).iter().all(|h| *h), "au même endroit, le premier mot passe");
    assert!(phrase(&mut b, 2.4, None).iter().all(|h| *h), "un demi-pas n’y change rien");
    assert!(phrase(&mut b, 4.0, None).iter().all(|h| !h), "trois pas plus loin, on ne sait plus : rien, pas même un instant");
    assert!(phrase(&mut b, 4.0, Some(4)).iter().all(|h| !h));
    assert!(phrase(&mut b, 2.0, Some(200)).iter().all(|h| !h), "revenu là où l’on entendait, derrière une porte fermée depuis");
}

#[test]
fn une_foule_derriere_des_murs_ne_noie_pas_la_zone() {
    let mut b = Bench::new();
    b.join("moi", 0.0);
    let who: Vec<String> = (0..60).map(|i| format!("v{i:02}")).collect();
    let mut spots = vec![("moi", 0.0)];
    for (i, who) in who.iter().enumerate() {
        b.join(who, 500.0);
        b.pulse(who, 0); // elles parlent, sans écouter
        spots.push((who, 1.0 + i as f32 * 0.1));
    }
    place(&mut b, &spots);
    let free = b.rows["v57"].epoch;
    for round in 0..8 {
        who.iter().for_each(|who| b.slice(who, Near, Speech, false));
        b.wait(20);
        let asked = count(&mut b, |a, c| if free == a.max(c) { 0 } else { 9 });
        assert_eq!(asked, if round < 5 { 12 } else { 0 }, "tour {round} : douze questions ouvertes au plus, les plus proches d’abord");
    }
    b.got("moi");
    who.iter().for_each(|who| b.slice(who, Near, Speech, false));
    b.wait(20);
    assert_eq!(b.hears("moi"), names(&["v57"]), "la seule sans mur finit par s’entendre, derrière cinquante-sept voix murées");
}

#[test]
fn douze_voix_au_plus_le_groupe_d_abord() {
    let mut b = Bench::new();
    b.join("moi", 0.0);
    for i in 0..20 {
        b.join(&format!("v{i:02}"), 4.0 + i as f32 * 0.5);
    }
    for who in ["moi", "v18", "v19"] {
        b.tell(who, |r| r.ties.party = 5);
    }
    b.tell("moi", |r| r.ties.guild = "g:1".into());
    b.tell("v17", |r| r.ties.guild = "g:1".into());
    for i in 0..20 {
        let channel = [Near, Guild, Party][if i > 17 { 2 } else { (i == 17) as usize }];
        b.slice(&format!("v{i:02}"), channel, Speech, false);
    }
    b.wait(20);
    let got: BTreeMap<String, u8> = b.got("moi").into_iter().map(|c| (c.0, c.3)).collect();
    let mut want: Vec<String> = (0..9).map(|i| format!("v{i:02}")).collect();
    want.extend(names(&["v17", "v18", "v19"]));
    assert_eq!(got.keys().cloned().collect::<Vec<_>>(), want, "deux du groupe, une de la guilde, puis les neuf plus proches");
    assert!(want[9..].iter().all(|who| got[who] == 255));
}

#[test]
fn une_voix_sans_mur_prend_la_place_d_une_voix_muree() {
    let mut b = Bench::new();
    b.join("moi", 0.0);
    let who: Vec<String> = (0..13).map(|i| format!("v{i:02}")).collect();
    for (i, who) in who.iter().enumerate() {
        b.join(who, 0.0);
        b.spot(1, true, b.rows[who].epoch, [4.0 + i as f32 * 0.1, 0.0, 0.0]);
    }
    let speak = |b: &mut Bench| -> Vec<String> {
        who.iter().for_each(|who| b.slice(who, Near, Speech, false));
        b.wait(20);
        b.hears("moi")
    };
    assert_eq!(speak(&mut b), names(&[]), "la zone n’a rien dit");
    count(&mut b, |_, _| 1);
    assert_eq!(speak(&mut b), who[..12], "un mur devant chacune : les plus proches");
    let (me, last) = (b.rows["moi"].epoch, b.rows["v12"].epoch);
    b.wait(600); // la treizième n'avait pas sa place : ses murs se demandent seulement si elle peut compter
    b.looks.clear();
    b.event(Event::Post { seat: 1, msg: PostUp::Walls { rows: vec![VoiceWall { a: me, b: last, walls: 0 }] } });
    b.got("moi");
    let mut want = who.clone();
    want.remove(11);
    assert_eq!(speak(&mut b), want, "la plus lointaine passe devant toutes, et la moins forte cède sa place");
}

#[test]
fn une_guilde_bavarde_laisse_des_places_a_celles_d_autour() {
    // Combien parlent à leur groupe, à leur guilde, autour d'elles ; puis combien `moi` en entend, de chaque sorte.
    for (talk, want) in
        [([3, 14, 6], [3, 5, 4]), ([3, 14, 1], [3, 5, 1]), ([7, 14, 6], [7, 1, 4]), ([10, 14, 6], [8, 0, 4]), ([2, 1, 14], [2, 1, 9]), ([0, 0, 14], [0, 0, 12])]
    {
        let mut b = Bench::new();
        b.join("moi", 0.0);
        let channels = || [Party, Guild, Near].into_iter().zip(talk).flat_map(|(channel, n)| std::iter::repeat_n(channel, n));
        let who: Vec<(String, VoiceChannel)> = channels().enumerate().map(|(i, channel)| (format!("v{i:02}"), channel)).collect();
        for (i, (who, channel)) in who.iter().enumerate() {
            b.join(who, 1.0 + i as f32 * 0.25);
            b.tell(who, |r| match channel {
                Party => r.ties.party = 5,
                Guild => r.ties.guild = "g:1".into(),
                Near => {}
            });
        }
        b.tell("moi", |r| (r.ties.party, r.ties.guild) = (5, "g:1".into()));
        for _ in 0..2 {
            for (who, channel) in &who {
                b.slice(who, *channel, Speech, false); // l'une après l'autre
                b.wait(1);
            }
        }
        let got: Vec<(String, VoiceChannel)> = b.relay.mix("moi").into_iter().map(|(who, channel, _)| (who.into(), channel)).collect();
        let first = |channel: VoiceChannel, n: usize| who.iter().filter(move |w| w.1 == channel).take(n).cloned();
        let sure: Vec<_> = [Party, Guild, Near].into_iter().zip(want).flat_map(|(channel, n)| first(channel, n)).collect();
        assert_eq!(got, sure, "{talk:?} : les premières du groupe, les premières de la guilde, puis les plus proches");
    }
}

#[test]
fn douze_voix_au_plus_haut_debit_ne_font_jamais_un_paquet_coupe() {
    let mut b = Bench::new();
    b.join("moi", 0.0);
    let who: Vec<String> = (0..12).map(|i| format!("c:{i:022}")).collect();
    who.iter().for_each(|who| _ = b.join(who, 1.0));
    for at in 1..=3 {
        for who in &who {
            b.raw(who, at, Near, Speech, false, &[0xf8; 200], &[]); // la taille se vérifie à chaque paquet, dans le banc
        }
        b.wait(20);
    }
    let got = b.got("moi");
    assert_eq!(got.len(), 36, "aucune tranche ne manque");
}

#[test]
fn une_voix_entendue_ne_clignote_pas_devant_une_voisine() {
    let mut b = Bench::new();
    b.join("moi", 0.0);
    for i in 0..13 {
        b.join(&format!("v{i:02}"), if i < 11 { 2.0 } else { 10.0 });
    }
    let turn = |b: &mut Bench, x: [f32; 2]| {
        b.at("v11", x[0]);
        b.at("v12", x[1]);
        for i in 0..13 {
            b.slice(&format!("v{i:02}"), Near, Speech, false);
        }
        b.wait(20);
        let heard = b.hears("moi");
        assert_eq!(heard.len(), 12);
        heard[11].clone()
    };
    assert_eq!(turn(&mut b, [9.9, 10.0]), "v11");
    for _ in 0..5 {
        assert_eq!(turn(&mut b, [10.0, 9.9]), "v11", "à peine plus proche, elle ne prend pas la place");
    }
    assert_eq!(turn(&mut b, [10.0, 9.0]), "v12", "nettement plus proche, oui");
    assert_eq!(turn(&mut b, [9.9, 10.0]), "v12");
}

#[test]
fn une_tranche_perdue_se_retrouve_dans_la_suivante() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    // Les numéros remis suivent l'heure du relais. Seuls leurs écarts viennent du jeu.
    let mut base = None;
    let mut at = |b: &mut Bench| b.got("bob").iter().map(|c| c.4.wrapping_sub(*base.get_or_insert(c.4)) + 1).collect::<Vec<_>>();
    b.raw("ana", 1, Near, Speech, false, &VOICE, &[]);
    b.raw("ana", 2, Near, Speech, false, &VOICE, &VOICE);
    b.raw("ana", 2, Near, Speech, false, &VOICE, &VOICE); // le réseau double parfois un paquet
    b.wait(20);
    assert_eq!(at(&mut b), [1, 2]);
    b.raw("ana", 4, Near, Speech, false, &VOICE, &VOICE); // 3 perdue, elle voyage avec 4
    b.raw("ana", 3, Near, Speech, false, &VOICE, &VOICE); // puis arrive, trop tard
    b.wait(20);
    assert_eq!(at(&mut b), [3, 4]);
    b.raw("ana", 6, Near, Speech, true, &VOICE, &VOICE);
    b.wait(20);
    assert_eq!(b.games[&b.seat("bob")].got.iter().map(|c| c.5).collect::<Vec<_>>(), [false, true]);
    assert_eq!(at(&mut b), [5, 6]);
    // La fin est passée : une tranche en retard ne rouvre pas la phrase.
    b.raw("ana", 5, Near, Speech, false, &VOICE, &VOICE);
    b.wait(20);
    assert!(b.got("bob").is_empty() && b.relay.talking() == 0);
    // Le compte des tranches revient à zéro après 65 535 sans rien casser.
    let mut c = Bench::new();
    c.join("ana", 0.0).join("bob", 1.0);
    for n in [65_534u16, 65_535, 0, 1] {
        c.raw("ana", n, Near, Speech, false, &VOICE, &[]);
    }
    c.wait(20);
    base = None;
    let mut at = |b: &mut Bench| b.got("bob").iter().map(|c| c.4.wrapping_sub(*base.get_or_insert(c.4))).collect::<Vec<_>>();
    assert_eq!(at(&mut c), [0, 1, 2, 3]);
}

#[test]
fn une_phrase_sans_fin_se_ferme_seule() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    b.say("ana", Near, Speech);
    b.got("bob");
    b.wait(600);
    let got = b.got("bob");
    assert_eq!(got.iter().map(|c| (c.3, c.5)).collect::<Vec<_>>(), [(0, true)], "le jeu apprend la fin une seule fois");
    assert_eq!((b.relay.talking(), b.relay.deadline()), (0, None), "plus rien à faire, le relais dort");
}

#[test]
fn ce_qui_n_est_pas_une_voix_ne_passe_pas() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    let mut n = 0;
    let mut toc = |b: &mut Bench, first: u8| {
        n += 1;
        b.at("ana", 0.0);
        b.at("bob", 1.0);
        b.raw("ana", n, Near, Speech, false, &[first, 1, 2, 3], &[]);
        b.wait(20);
        !b.hears("bob").is_empty()
    };
    let good: Vec<u8> = (0..=255).filter(|t| toc(&mut b, *t)).collect();
    // Une trame, une voix, vingt millisecondes : neuf en-têtes sur 256.
    assert_eq!(good, [8, 40, 72, 104, 120, 152, 184, 216, 248]);
    b.raw("ana", 999, Near, Speech, false, &VOICE, &[0xff, 0xff]);
    b.wait(20);
    assert!(b.hears("bob").is_empty(), "la tranche répétée est regardée aussi");
    assert_eq!(b.relay.tally.odd, 256 - 9 + 1);
}

#[test]
fn personne_ne_parle_plus_vite_que_le_temps() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    // Un réseau qui se débouche : une demi-seconde de voix d'un coup. Rien ne se perd.
    let burst = |b: &mut Bench, from: u16, n: u16| {
        (from..from + n).for_each(|at| b.raw("ana", at, Near, Speech, false, &VOICE, &[]));
        b.wait(10);
        b.got("bob").len()
    };
    assert_eq!(burst(&mut b, 1, 25), 25);
    b.wait(480);
    // Un jeu modifié : trois tranches là où il n'y a le temps que d'une, pendant dix secondes.
    let mut heard = 0;
    for i in 0..500 {
        heard += burst(&mut b, 26 + 3 * i, 3);
        b.at("ana", 0.0);
        b.at("bob", 1.0);
        b.wait(10);
    }
    assert!((500..=560).contains(&heard), "dix secondes de voix, et la marge : {heard}");
    assert!(b.relay.tally.odd > 900);
    // Une horloge qui avance d'un centième n'est pas une triche.
    b.wait(1000);
    let odd = b.relay.tally.odd;
    for i in 0..3000u64 {
        b.now += if i % 5 == 0 { 19 } else { 20 };
        b.slice("ana", Near, Speech, false);
        b.at("ana", 0.0);
    }
    assert_eq!(b.relay.tally.odd, odd);
}

#[test]
fn changer_de_ton_a_chaque_tranche_ne_coute_pas_une_tournee_a_tous() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    let mut clock = 0;
    let mut go = |b: &mut Bench, seconds: u64, every: u64| {
        let before = b.relay.tally.phrases;
        for i in 0..seconds * 50 {
            if i % every == 0 {
                clock += 1;
            }
            b.at("ana", 0.0);
            b.at("bob", 1.0);
            b.say("ana", Near, if clock % 2 == 0 { Speech } else { Whisper });
        }
        b.relay.tally.phrases - before
    };
    assert_eq!(go(&mut b, 10, 12), 42, "une main nerveuse : quatre phrases par seconde, et toutes passent");
    b.got("bob");
    let opened = go(&mut b, 10, 1);
    assert!((50..=56).contains(&opened), "un jeu modifié : cinq par seconde, et la marge, pas {opened}");
    assert_eq!(b.held("ana"), VoiceHeld::Breath);
    b.wait(1000);
    b.at("ana", 0.0);
    b.at("bob", 1.0);
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]), "une seconde de calme, et la voix revient");
}

#[test]
fn un_voisin_ne_sait_pas_combien_on_parle_ailleurs() {
    // Deux mondes où seul change ce qu'ana dit à son groupe, et chuchote à bob. cyr reçoit les mêmes paquets, à l'octet près.
    let world = |elsewhere: bool| {
        let mut b = Bench::new();
        b.join("ana", 0.0).join("bob", 1.0).join("cyr", 10.0);
        for who in ["ana", "bob"] {
            b.tell(who, |r| r.ties.party = 5);
        }
        let mut heard = vec![];
        for round in 0..6 {
            for (channel, mode, near) in [(Near, Speech, true), (Party, Speech, false), (Near, Whisper, false)] {
                for (who, x) in [("ana", 0.0), ("bob", 1.0), ("cyr", 10.0)] {
                    b.at(who, x);
                }
                let slices = 20 + 7 * round;
                for i in 1..=slices {
                    if near || elsewhere {
                        b.slice("ana", channel, mode, i == slices);
                    }
                    b.wait(20);
                }
                b.wait(400);
            }
            heard.extend(b.got("cyr").into_iter().map(|c| (c.0, c.3, c.4, c.5)));
        }
        heard
    };
    let (quiet, busy) = (world(false), world(true));
    assert!(quiet.len() > 200);
    assert_eq!(quiet, busy);
    // Après onze minutes de silence, le numéro a fait plus d'un demi-tour. Le relais, lui, ne recule pas.
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    for _ in 0..3 {
        b.now += 12 * 60_000;
        b.event(Event::Tick);
        b.at("ana", 0.0);
        b.at("bob", 1.0);
        b.say("ana", Near, Speech);
        b.say("ana", Near, Speech);
        let got: Vec<u16> = b.got("bob").into_iter().filter(|c| c.3 > 0).map(|c| c.4).collect();
        assert!(got.len() == 2 && got[1].wrapping_sub(got[0]) == 1, "{got:?}");
    }
}

#[test]
fn le_recu_prouve_ce_qui_a_ete_entendu_et_rien_d_autre() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    for _ in 0..30 {
        b.say("ana", Near, Speech);
    }
    b.slice("ana", Near, Speech, true);
    b.wait(20);
    let game = &b.games[&b.seat("bob")];
    let n = game.names.values().next().unwrap();
    let key = receipt::key(&[9; 32]);
    assert!(receipt::good(&key, "bob", "ana", n.at_ms, Near, &n.proof));
    assert!(!receipt::good(&key, "ana", "bob", n.at_ms, Near, &n.proof));
    assert!((0..=20).contains(&(b.now + 1_000_000 - n.at_ms)), "à l’heure du Royaume, et tout frais à la fin de la phrase");
    assert!(b.games[&b.seat("ana")].names.is_empty());
}

#[test]
fn un_numero_de_voix_ne_change_pas_de_personne_trop_vite() {
    let mut b = Bench::new();
    b.join("moi", 0.0);
    let mut last: HashMap<u8, (String, Ms)> = HashMap::new();
    let mut own: HashMap<String, u8> = HashMap::new();
    for round in 0..600 {
        let who = format!("v{:03}", round % 40);
        if round < 40 {
            b.join(&who, 1.0);
        }
        b.at("moi", 0.0);
        b.at(&who, 1.0);
        b.slice(&who, Near, Speech, true);
        b.wait(200);
        assert_eq!(b.hears("moi"), names(&[&who]));
        let game = &b.games[&b.seat("moi")];
        let (number, _) = game.names.iter().find(|(_, n)| n.who == who && b.now - (n.at_ms - 1_000_000) < 250).unwrap();
        if let Some((other, at)) = last.insert(*number, (who.clone(), b.now)) {
            assert!(other == who || b.now - at > 29_000, "{other} puis {who} sous {number} en {} ms", b.now - at);
        }
        assert_eq!(*own.entry(who).or_insert(*number), *number, "qui reparle bientôt garde son numéro");
    }
}

#[test]
fn le_lien_perdu_ferme_tout() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    b.say("ana", Near, Speech);
    b.event(Event::Lost);
    assert!(b.open.is_empty() && b.relay.people() == 0);
    b.slice("ana", Near, Speech, false);
    b.at("ana", 0.0);
    b.wait(50);
    assert_eq!(b.relay.tally.clips, 1);
    // Le même message redit n'ouvre pas la place deux fois ; une autre clé ferme l'ancienne d'abord.
    b.realm(VoiceDown::Post { seat: 1, key: [1; 32] });
    b.realm(VoiceDown::Post { seat: 1, key: [1; 32] });
    b.realm(VoiceDown::Post { seat: 1, key: [3; 32] });
    assert_eq!(b.open.len(), 1);
    b.realm(VoiceDown::Hello { contract: CONTRACT, server_ms: 1_005_000, proof: [9; 32] });
    assert!(b.open.is_empty(), "ce Royaume-là redira tout");
    b.realm(VoiceDown::Post { seat: 1, key: [1; 32] });
    b.realm(VoiceDown::Away { why: String::new() });
    assert!(b.open.is_empty());
}

#[test]
fn une_personne_n_a_qu_une_place() {
    let mut b = Bench::new();
    b.join("ana", 0.0).join("bob", 1.0);
    let old = b.seat("ana");
    b.join("ana", 0.0);
    assert!(b.seat("ana") != old && !b.open.contains(&old) && b.relay.people() == 2);
    let msg = TalkUp::Sound { at: 9, channel: Near, mode: Speech, end: false, opus: VOICE.to_vec(), before: vec![] };
    b.event(Event::Talk { seat: old, msg, lost: 0 });
    b.wait(20);
    assert!(b.hears("bob").is_empty(), "l’ancienne place ne parle plus");
    assert_eq!(b.reaches("ana", Near, Speech), names(&["bob"]));
}

// ---------------------------------------------------------------------------------------------------------------------------
// Au hasard : beaucoup de monde, et une seconde façon de calculer, lente et sans mémoire.

struct Dice(u64);
impl Dice {
    fn next(&mut self) -> u64 {
        // SplitMix64 : assez pour des essais, et rejouable.
        self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let z = (self.0 ^ (self.0 >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        let z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: u64) -> u64 {
        self.next() % n
    }
}

/// Ce que la règle donne, relue mot à mot et sans rien garder d'une fois sur l'autre.
struct Truth {
    spot: BTreeMap<String, ([f64; 3], Ms)>,
    talk: BTreeMap<String, (VoiceChannel, VoiceMode)>,
    ears: BTreeMap<String, u8>,
}
fn hears(b: &Bench, t: &Truth, rules: &Rules, me: &str, him: &str, now: Ms) -> bool {
    let (l, s) = (&b.rows[me], &b.rows[him]);
    let Some((channel, mode)) = t.talk.get(him) else { return false };
    let open = |r: &Row| [r.open.near, r.open.party, r.open.guild][*channel as usize];
    if me == him || !open(l) || !open(s) || t.ears[me] & (1 << *channel as u8) == 0 {
        return false;
    }
    if l.muted.contains(&s.account) || l.blocked.contains(&s.account) || s.blocked.contains(&l.account) {
        return false;
    }
    let (party, guild) = (l.ties.party != 0 && l.ties.party == s.ties.party, !l.ties.guild.is_empty() && l.ties.guild == s.ties.guild);
    match channel {
        Party => return party,
        Guild => return guild,
        Near => {}
    }
    let realm = now + 1_000_000;
    if l.post == 0 || s.post == 0 || l.scene != s.scene || realm < s.silent_ms {
        return false;
    }
    let place = |r: &Row| rules.zones[r.zone];
    let shut = |r: &Row| party && (r.ties.party_open_ms == 0 || realm < r.ties.party_open_ms) || guild && (r.ties.guild_open_ms == 0 || realm < r.ties.guild_open_ms);
    let foes = (place(l).consent || place(s).consent) && !shut(l) && !shut(s);
    if foes && !(l.foes && s.foes) {
        return false;
    }
    let (Some((a, since_a)), Some((c, since_c))) = (t.spot.get(me), t.spot.get(him)) else { return false };
    if now > since_a + 2000 || now > since_c + 2000 {
        return false;
    }
    let far = ((a[0] - c[0]).powi(2) + (a[1] - c[1]).powi(2) + (a[2] - c[2]).powi(2)).sqrt();
    let (m, k) = (&rules.modes[*mode as usize], place(s).mult);
    let left = (m.reach * k - far) / (m.reach * k - m.full * k);
    far < m.reach * k && (far <= m.full * k || left * left > rules.faintest + 0.000_05)
}

fn flip(list: &mut BTreeSet<u64>, account: u64) {
    if !list.remove(&account) {
        list.insert(account);
    }
}

#[test]
fn au_hasard_personne_n_entend_trop_ni_trop_peu() {
    // Six tas de graines à la fois : la même épreuve, six fois plus vite.
    let counts =
        std::thread::scope(|s| (0..6).map(|i| s.spawn(move || crowd(i * 4..i * 4 + 4))).collect::<Vec<_>>().into_iter().map(|t| t.join().unwrap()).collect::<Vec<_>>());
    let [heard, close, quiet, breath] = [0, 1, 2, 3].map(|i| counts.iter().map(|c| c[i]).sum::<u64>());
    println!("{heard} voix entendues, dont {close} autour ; {quiet} voix tues ; {breath} phrases de trop");
    assert!(heard > 20_000 && close > 5_000 && quiet > 500_000, "trop peu de cas : {heard}, {close}, {quiet}");
    assert!(breath < 3_000, "elles doivent rester rares : {breath}");
}

/// Onze personnes qui bougent, parlent, voyagent et se fâchent. Rend le nombre de voix entendues, dont autour, de voix tues, et de
/// phrases retenues parce qu'elles se suivaient trop vite.
fn crowd(seeds: std::ops::Range<u64>) -> [u64; 4] {
    let zones = [REFUGE, WILD, ROOFS];
    let rules = rules();
    let (mut heard, mut quiet, mut close, mut breath) = (0u64, 0u64, 0u64, 0u64);
    for seed in seeds {
        let (mut b, mut d) = (Bench::new(), Dice(seed));
        let mut t = Truth { spot: BTreeMap::new(), talk: BTreeMap::new(), ears: BTreeMap::new() };
        let all: Vec<String> = (0..11).map(|i| format!("p{i:02}")).collect();
        b.realm(VoiceDown::Post { seat: 2, key: [2; 32] });
        for (i, who) in all.iter().enumerate() {
            b.join(who, 0.0);
            b.tell(who, |r| r.account = i as u64 % 7); // quatre comptes ont deux personnages
            t.ears.insert(who.clone(), 7);
            t.spot.insert(who.clone(), ([0.0; 3], b.now));
        }
        for _ in 0..250 {
            for _ in 0..=d.below(4) {
                let who = all[d.below(11) as usize].clone();
                let other = d.below(7);
                let realm = b.now + 1_000_000;
                match d.below(24) {
                    0 => {
                        let calm = d.below(2) == 0;
                        b.tell(&who, |r| if calm { r.muted.clear() } else { flip(&mut r.muted, other) });
                    }
                    1 => {
                        let calm = d.below(2) == 0;
                        b.tell(&who, |r| if calm { r.blocked.clear() } else { flip(&mut r.blocked, other) });
                    }
                    2 => {
                        let party = d.below(3);
                        b.tell(&who, |r| r.ties.party = party);
                    }
                    3 => {
                        let guild = ["", "g:1", "g:2"][d.below(3) as usize];
                        b.tell(&who, |r| r.ties.guild = guild.into());
                    }
                    4 => {
                        let at = [0, realm + d.below(2000)][d.below(2) as usize];
                        b.tell(&who, |r| r.ties.party_open_ms = at);
                    }
                    5 => {
                        let at = [0, realm + d.below(2000)][d.below(2) as usize];
                        b.tell(&who, |r| r.ties.guild_open_ms = at);
                    }
                    6 => b.tell(&who, |r| r.foes = !r.foes),
                    7 => {
                        let until = realm + d.below(1500);
                        b.tell(&who, |r| r.silent_ms = until);
                    }
                    8 => {
                        // Voyage : une nouvelle époque, peut-être ailleurs, parfois nulle part.
                        let (scene, zone) = (7 + d.below(3) / 2, zones[d.below(3) as usize]);
                        let post = if d.below(8) == 0 { 0 } else { (scene - 6) as u32 };
                        b.count += 1;
                        let epoch = b.count as u64 * 10;
                        b.tell(&who, |r| (r.scene, r.post, r.zone, r.epoch) = (scene, post, zone, epoch));
                        t.spot.remove(&who);
                        t.talk.retain(|w, (c, _)| *w != who || *c != Near);
                    }
                    9 => {
                        let open = VoiceOpen { near: d.below(9) > 0, party: d.below(9) > 0, guild: d.below(9) > 0 };
                        b.tell(&who, |r| r.open = open);
                    }
                    10 => {
                        let ears = [7, 7, 7, d.below(8) as u8][d.below(4) as usize];
                        b.pulse(&who, ears);
                        t.ears.insert(who, ears);
                    }
                    _ => {
                        let at = [d.below(200) as f32 / 8.0, d.below(80) as f32 / 8.0, d.below(24) as f32 / 8.0];
                        let (post, epoch) = (b.rows[&who].post, b.rows[&who].epoch);
                        b.spot(post, false, epoch, at);
                        if post != 0 {
                            t.spot.insert(who, (at.map(f64::from), b.now));
                        }
                    }
                }
            }
            // Chacun parle, ou se tait, puis tous les jeux reçoivent leur part.
            for game in b.games.values_mut() {
                game.got.clear();
            }
            t.talk.clear();
            for who in &all {
                if d.below(3) > 0 {
                    let (channel, mode) = ([Near, Near, Party, Guild][d.below(4) as usize], [Whisper, Speech, Speech][d.below(3) as usize]);
                    b.slice(who, channel, mode, false);
                    // Refusée à son arrivée, une tranche ne part plus, même si la raison tombe juste après.
                    let refused = b.now + 1_000_000 < b.rows[who].silent_ms || t.spot.get(who).is_none_or(|(_, at)| b.now > at + 2000);
                    if channel != Near || !refused {
                        t.talk.insert(who.clone(), (channel, if channel == Near { mode } else { Speech }));
                    }
                }
            }
            b.now += 11;
            b.event(Event::Tick);
            // Qui change de canal à chaque pas finit par devoir reprendre son souffle : sa voix est retenue, et son jeu le sait.
            for who in &all {
                if b.games[&b.rows[who].seat].held == Some(VoiceHeld::Breath) {
                    breath += t.talk.remove(who).is_some() as u64;
                }
            }
            for me in &all {
                let got: BTreeSet<String> = b.hears(me).into_iter().collect();
                for him in &all {
                    // Ce que le temps seul change vaut au quart de seconde suivant : entre les deux, les deux réponses sont bonnes.
                    let want = hears(&b, &t, &rules, me, him, b.now);
                    if want != hears(&b, &t, &rules, me, him, b.now - 265) {
                        continue;
                    }
                    let why = || format!("graine {seed}, {me} entend {him} ? {:?}\n{:?} {:?}", t.talk.get(him), t.spot.get(me), t.spot.get(him));
                    assert_eq!(got.contains(him), want, "{}", why());
                    heard += want as u64;
                    quiet += !want as u64;
                    close += (want && t.talk[him].0 == Near) as u64;
                }
            }
            let gap = [30, 100, 300, 2100][(d.below(13) / 4) as usize];
            b.wait(gap);
        }
    }
    [heard, close, quiet, breath]
}

/// Un immeuble : deux murs entre deux pièces voisines, on s'y entend encore ; quatre entre deux autres, plus rien ne passe. Chacun
/// change de pièce à l'improviste, et la zone répond en retard, ou oublie une question.
#[test]
fn au_hasard_aucun_mot_ne_passe_un_mur_que_la_zone_n_a_pas_compte() {
    let counts = std::thread::scope(|s| {
        let runs: Vec<_> = (0..6).map(|seed| s.spawn(move || building(seed))).collect();
        runs.into_iter().map(|t| t.join().unwrap()).collect::<Vec<_>>()
    });
    let [words, starts, late] = [0, 1, 2].map(|i| counts.iter().map(|c| c[i]).sum::<u64>());
    println!("{words} tranches entendues, {starts} débuts de phrase, {late} entendues juste après qu’un mur est venu s’y mettre");
    assert!(words > 50_000 && starts > 1_000 && late > 100, "trop peu de cas : {words}, {starts}, {late}");
}
fn building(seed: u64) -> [u64; 3] {
    const MANY: usize = 8;
    let (mut b, mut d) = (Bench::new(), Dice(900 + seed));
    let who: Vec<String> = (0..MANY).map(|i| format!("p{i}")).collect();
    who.iter().for_each(|who| _ = b.join(who, 0.0));
    let epochs: Vec<u64> = who.iter().map(|who| b.rows[who].epoch).collect();
    let (mut room, mut moved, mut since, mut mute) = ([0i32; MANY], [b.now; MANY], [None::<Ms>; MANY], [0; MANY]);
    let (mut due, mut lost, mut last) = (vec![], BTreeSet::new(), [[0; MANY]; MANY]);
    // Pour chaque paire, la dernière fois que rien n'empêchait de s'entendre.
    let mut clear = [[b.now; MANY]; MANY];
    let [mut words, mut starts, mut late] = [0u64; 3];
    place(&mut b, &who.iter().map(|who| (&**who, 0.0)).collect::<Vec<_>>());
    for step in 1..5000u64 {
        b.now += 5;
        let now = b.now;
        let ready: Vec<VoicePair> = due.extract_if(.., |(at, _)| *at <= now).map(|(_, p)| p).collect();
        let index = |epoch: u64| epochs.iter().position(|e| *e == epoch).unwrap();
        let rows = ready.into_iter().map(|p| VoiceWall { a: p.a, b: p.b, walls: (room[index(p.a)] - room[index(p.b)]).unsigned_abs() as u8 * 2 }).collect();
        b.event(Event::Post { seat: 1, msg: PostUp::Walls { rows } });
        for i in (0..MANY).filter(|i| step % 4 == *i as u64 % 4) {
            let toggle = d.below(if since[i].is_some() { 150 } else { 60 }) == 0;
            if toggle {
                since[i] = if since[i].is_some() { None } else { Some(now) };
                mute[i] = now + d.below(2) * d.below(250); // une phrase sur deux s'annonce avant ses premiers mots
            }
            if since[i].is_some() && now < mute[i] {
                b.announce(&who[i], Near, Speech);
            } else if toggle || since[i].is_some() {
                b.slice(&who[i], Near, Speech, since[i].is_none());
            }
        }
        b.event(Event::Tick);
        for (_, p) in std::mem::take(&mut b.looks) {
            // Une question sur vingt se perd, mais jamais deux fois de suite la même.
            if d.below(20) == 0 && lost.insert((p.a, p.b)) {
                continue;
            }
            lost.remove(&(p.a, p.b));
            due.push((now + 5 + d.below(300), p));
        }
        for me in 0..MANY {
            for (name, _, _, gain, _, _) in b.got(&who[me]) {
                let him = who.iter().position(|w| *w == name).unwrap();
                if gain == 0 {
                    continue;
                }
                let open = (room[me] - room[him]).abs() <= 1;
                if now > last[me][him] + 600 {
                    starts += 1;
                    assert!(open, "graine {seed} : {name} s’entend soudain à travers quatre murs");
                }
                assert!(open || now <= clear[me][him] + 3300, "graine {seed} : {name} s’entend toujours, {} ms après", now - clear[me][him]);
                (words, late) = (words + 1, late + !open as u64);
                last[me][him] = now;
            }
            for him in (0..MANY).filter(|him| *him != me) {
                let open = (room[me] - room[him]).abs() <= 1;
                if open {
                    clear[me][him] = now;
                }
                let calm = now - moved[me].max(moved[him]) > 2700 && since[him].is_some_and(|at| now > at + 2700);
                assert!(!(open && calm) || now <= last[me][him] + 60, "graine {seed} : {} ne s’entend plus alors que rien ne l’arrête", who[him]);
            }
        }
        if step % 50 == 0 {
            for i in 0..MANY {
                let next = d.below(5) as i32;
                if d.below(12) == 0 && next != room[i] {
                    (room[i], moved[i]) = (next, now);
                }
            }
            let spots: Vec<(&str, f32)> = who.iter().zip(room).map(|(who, room)| (&**who, room as f32 * 3.0)).collect();
            place(&mut b, &spots);
        }
    }
    [words, starts, late]
}
