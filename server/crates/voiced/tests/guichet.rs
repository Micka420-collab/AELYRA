//! Ce qu'un inconnu, un curieux ou un tricheur peut tenter sur le réseau. Chaque paquet est un vrai, scellé ; seul le câble est imité.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_voice::{Card, Input, Ms, rules::Rules};
use aelyra_voiced::{
    desk::Desk,
    session::{LEAST, Session},
};
use aelyra_wire::*;
use std::net::SocketAddr;

type Parcel = (SocketAddr, Vec<u8>);

fn at(n: u8) -> SocketAddr {
    SocketAddr::from(([192, 0, 2, n], 40_000 + n as u16))
}

struct Rig {
    desk: Desk,
    now: Ms,
}
impl Rig {
    /// Un relais relié au Royaume, un serveur de zone à la place 1, et deux personnes côte à côte : ana, place 11, et bob, place 12.
    fn new() -> Self {
        let rules = Rules::read(&std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")).unwrap();
        let card = Card { boot: 1, address: ("voix.essai".into(), 7100), inner: ("voix.essai".into(), 7100) };
        let mut r = Self { desk: Desk::new(rules, card, [3; 32]), now: 1000 };
        r.input(Input::Up);
        r.realm(VoiceDown::Hello { contract: CONTRACT, server_ms: 1_000_000, proof: [9; 32] });
        r.realm(VoiceDown::Post { seat: 1, key: [1; 32] });
        r.person(11, "ana");
        r.person(12, "bob");
        r
    }
    fn input(&mut self, input: Input) -> Vec<Parcel> {
        let mut sent = vec![];
        self.desk.input(self.now, input, &mut |to, bytes| sent.push((to, bytes.to_vec())));
        sent
    }
    fn realm(&mut self, msg: VoiceDown) {
        assert!(self.input(Input::Realm(msg)).is_empty());
    }
    fn person(&mut self, seat: u32, who: &str) {
        let ties = Bonds { party: 5, leads: false, guild: String::new(), party_open_ms: 0, guild_open_ms: 0, voice: true };
        let open = VoiceOpen { near: true, party: true, guild: true };
        let (key, zone) = ([seat as u8; 32], String::new());
        self.realm(VoiceDown::Person {
            seat,
            key,
            who: who.into(),
            account: seat as u64,
            open,
            ties,
            foes: false,
            silent_ms: 0,
            post: 1,
            epoch: seat as u64,
            scene: 1,
            zone,
            muted: vec![],
            blocked: vec![],
        });
    }
    fn packet(&mut self, from: SocketAddr, packet: &[u8]) -> Vec<Parcel> {
        let (mut sent, mut packet) = (vec![], packet.to_vec());
        self.desk.packet(self.now, from, &mut packet, &mut |to, bytes| sent.push((to, bytes.to_vec())));
        sent
    }
    fn wait(&mut self, ms: Ms) -> Vec<Parcel> {
        let mut sent = vec![];
        for _ in 0..ms.div_ceil(10) {
            self.now += 10;
            sent.extend(self.input(Input::Tick));
        }
        sent
    }
}

/// Un jeu, ou un serveur de zone : une clé, une adresse, et ce qu'il a compris.
struct Game {
    line: Session,
    from: SocketAddr,
    token: u64,
    at: u16,
}
impl Game {
    fn new(seat: u32, from: SocketAddr) -> Self {
        Self { line: Session::game(&[seat as u8; 32], seat, false).unwrap(), from, token: 0, at: 0 }
    }
    fn seal(&mut self, msg: &impl Wire) -> Vec<u8> {
        let mut packet = vec![];
        assert!(self.line.seal(msg, &mut packet));
        packet
    }
    fn pulse(&mut self) -> Vec<u8> {
        let token = self.token;
        self.seal(&TalkUp::Pulse { t: 1, token, ears: 7 })
    }
    /// Une tranche dite au groupe : ni distance ni zone ne comptent ici.
    fn sound(&mut self) -> Vec<u8> {
        self.at += 1;
        self.seal(&TalkUp::Sound { at: self.at, channel: VoiceChannel::Party, mode: VoiceMode::Speech, end: false, opus: vec![0x48; 60], before: vec![] })
    }
    /// Lit un paquet du relais, comme le vrai jeu : une question reçue revient avec le prochain signe de vie.
    fn read(&mut self, packet: &[u8]) -> TalkDown {
        let msg = TalkDown::decode(self.line.open(&mut packet.to_vec()).expect("un vrai paquet")).unwrap();
        if let TalkDown::Check { token } = msg {
            self.token = token;
        }
        msg
    }
    /// Prouve son adresse : un aller-retour.
    fn arrive(&mut self, r: &mut Rig) {
        let hello = self.pulse();
        let asked = r.packet(self.from, &hello);
        assert!(matches!(&asked[..], [(to, _)] if *to == self.from), "une question, et rien d’autre");
        assert!(matches!(self.read(&asked[0].1), TalkDown::Check { .. }));
        let answer = self.pulse();
        let back = r.packet(self.from, &answer);
        assert!(matches!(self.read(&back[0].1), TalkDown::Pulse { .. }), "prouvée, on lui répond");
    }
}
fn two() -> (Rig, Game, Game) {
    let mut r = Rig::new();
    let (mut ana, mut bob) = (Game::new(11, at(1)), Game::new(12, at(2)));
    ana.arrive(&mut r);
    bob.arrive(&mut r);
    (r, ana, bob)
}

#[test]
fn aucun_son_ne_part_vers_une_adresse_qui_ne_s_est_pas_prouvee() {
    let mut r = Rig::new();
    let (mut ana, mut bob) = (Game::new(11, at(1)), Game::new(12, at(2)));
    ana.arrive(&mut r);
    // Bob dit vouloir tout entendre, puis se tait : quelqu'un d'autre a peut-être écrit cette adresse.
    let hello = bob.pulse();
    assert!(hello.len() > r.packet(bob.from, &hello)[0].1.len(), "la question est plus courte que ce qui l’a provoquée");
    for _ in 0..50 {
        let packet = ana.sound();
        let sent = [r.packet(ana.from, &packet), r.wait(20)].concat();
        assert!(sent.iter().all(|(to, _)| *to != bob.from), "{sent:?}");
    }
    assert!(r.desk.unsent.nowhere > 40);
    // Une réponse au hasard ne prouve rien ; la question revient, la même, pas plus de cinq fois par seconde.
    bob.token = 1;
    let guess = bob.pulse();
    let again = r.packet(bob.from, &guess);
    let TalkDown::Check { token } = bob.read(&again[0].1) else { panic!() };
    let mut questions = 0;
    for _ in 0..50 {
        bob.token = 1;
        let guess = bob.pulse();
        r.wait(20);
        questions += r.packet(bob.from, &guess).len();
    }
    assert!((4..=5).contains(&questions), "{questions}");
    bob.token = token;
    let answer = bob.pulse();
    assert!(matches!(bob.read(&r.packet(bob.from, &answer)[0].1), TalkDown::Pulse { .. }));
}

#[test]
fn le_relais_n_envoie_jamais_plus_qu_il_ne_recoit_a_qui_n_a_rien_prouve() {
    let mut r = Rig::new();
    // Les plus petits messages qui existent, d'une personne puis d'une zone.
    let empty = |at| TalkUp::Sound { at, channel: VoiceChannel::Near, mode: VoiceMode::Speech, end: false, opus: vec![], before: vec![] };
    let packet = Game::new(11, at(1)).seal(&empty(0));
    let sent = r.packet(at(1), &packet);
    assert!(sent.len() == 1 && sent[0].1.len() <= packet.len(), "{} pour {}", sent[0].1.len(), packet.len());
    let mut post = Session::game(&[1; 32], 1, true).unwrap();
    let mut packet = vec![];
    for msg in [PostUp::Spots { sees: false, rows: vec![] }, PostUp::Walls { rows: vec![] }] {
        assert!(post.seal(&msg, &mut packet));
        assert!(packet.len() < LEAST && r.packet(at(9), &packet).is_empty(), "plus court que la question, il est ignoré");
    }
    assert!(post.seal(&PostUp::Pulse { token: 0 }, &mut packet));
    let sent = r.packet(at(9), &packet);
    assert!(sent.len() == 1 && sent[0].1.len() <= packet.len());
}

#[test]
fn changer_de_reseau_coute_un_aller_retour_et_l_ancienne_adresse_ne_recoit_plus_rien() {
    let (mut r, mut ana, mut bob) = two();
    let old = bob.from;
    bob.from = at(20);
    let first = bob.pulse();
    let sent = r.packet(bob.from, &first);
    assert!(sent.iter().any(|(to, p)| *to == bob.from && matches!(bob.read(p), TalkDown::Check { .. })));
    // En attendant la réponse, la voix continue vers l'adresse déjà prouvée.
    let packet = ana.sound();
    let sent = [r.packet(ana.from, &packet), r.wait(20)].concat();
    assert_eq!(sent.iter().map(|(to, _)| *to).collect::<Vec<_>>(), [old]);
    let answer = bob.pulse();
    r.packet(bob.from, &answer);
    let packet = ana.sound();
    let sent = [r.packet(ana.from, &packet), r.wait(20)].concat();
    assert_eq!(sent.iter().map(|(to, _)| *to).collect::<Vec<_>>(), [bob.from]);
}

#[test]
fn personne_ne_fait_envoyer_des_voix_a_quelqu_un_d_autre() {
    let mut r = Rig::new();
    let (mut ana, mut mean) = (Game::new(11, at(1)), Game::new(12, at(2)));
    ana.arrive(&mut r);
    // Il apprend la réponse chez lui, puis l'envoie en écrivant l'adresse de sa cible sur le paquet.
    let hello = mean.pulse();
    let asked = r.packet(mean.from, &hello);
    mean.read(&asked[0].1);
    let target = at(200);
    let mut to_target = 0;
    for i in 0..100 {
        let lie = mean.pulse();
        let sent = r.packet(target, &lie);
        assert!(sent.iter().all(|(to, p)| *to != target || p.len() <= lie.len()), "une question, jamais une voix");
        let packet = ana.sound();
        let sent = [sent, r.packet(ana.from, &packet), r.wait(20)].concat();
        to_target += sent.iter().filter(|(to, _)| *to == target).count();
        assert!(sent.iter().all(|(to, p)| *to != target || p.len() == LEAST), "tour {i}");
    }
    assert!(to_target <= 11, "cinq questions par seconde au plus : {to_target}");
}

#[test]
fn un_paquet_vole_ne_detourne_pas_une_voix() {
    let (mut r, mut ana, mut bob) = two();
    let thief = at(66);
    // Renvoyé après coup, il a déjà servi : silence.
    let used = bob.pulse();
    r.packet(bob.from, &used);
    assert!(r.packet(thief, &used).is_empty());
    assert_eq!(r.desk.refused.replay, 1);
    // Arrivé avant le vrai, il ne vaut au voleur qu'une question scellée, qu'il ne sait pas lire.
    let fresh = bob.pulse();
    let sent = r.packet(thief, &fresh);
    let to_thief: Vec<_> = sent.iter().filter(|(to, _)| *to == thief).collect();
    assert!(to_thief.len() == 1 && matches!(bob.read(&to_thief[0].1), TalkDown::Check { .. }));
    for _ in 0..50 {
        let packet = ana.sound();
        let sent = [r.packet(ana.from, &packet), r.wait(20)].concat();
        assert!(sent.iter().all(|(to, _)| *to == bob.from) && !sent.is_empty(), "la voix va à bob, et à lui seul");
    }
}

#[test]
fn un_inconnu_n_obtient_jamais_de_reponse() {
    let (mut r, mut ana, _) = two();
    let real = ana.pulse();
    let mut stranger = Session::game(&[99; 32], 11, false).unwrap(); // connaît le numéro de la place, pas sa clé
    let mut forged = vec![];
    (0..20).for_each(|_| assert!(stranger.seal(&TalkUp::Pulse { t: 1, token: 0, ears: 7 }, &mut forged)));
    let mut ghost = Session::game(&[11; 32], 404, false).unwrap();
    let mut nobody = vec![];
    ghost.seal(&TalkUp::Pulse { t: 1, token: 0, ears: 7 }, &mut nobody);
    let mut noise = vec![0u8; 0];
    for n in 0..2048usize {
        assert!(r.packet(at(99), &noise).is_empty());
        noise.push((n * 151 + 7) as u8);
    }
    for packet in [forged, nobody, real[..real.len() - 1].to_vec(), [&real[..], &[0]].concat(), b"GET / HTTP/1.1\r\n\r\n".to_vec()] {
        assert!(r.packet(at(99), &packet).is_empty(), "{packet:?}");
    }
    let seen = r.desk.refused;
    assert!(seen.shape > 0 && seen.unknown > 0 && seen.seal >= 3, "{seen:?}");
    assert!(!r.packet(ana.from, &real).is_empty(), "et rien de tout cela n’a usé le vrai paquet");
}

#[test]
fn la_cle_d_une_personne_ne_place_personne() {
    let (mut r, _, _) = two();
    let row = VoiceSpot { epoch: 12, x: 0.0, y: 0.0, z: 0.0 };
    // Ana parle comme une zone, avec sa propre clé ; puis une zone parle comme une personne.
    let mut fake = Session::game(&[11; 32], 11, true).unwrap();
    let mut packet = vec![];
    fake.seal(&PostUp::Spots { sees: false, rows: vec![row] }, &mut packet);
    assert!(r.packet(at(1), &packet).is_empty());
    let mut fake = Session::game(&[1; 32], 1, false).unwrap();
    fake.seal(&TalkUp::Pulse { t: 1, token: 0, ears: 7 }, &mut packet);
    assert!(r.packet(at(9), &packet).is_empty());
    assert_eq!(r.desk.refused.shape, 2);
    // Un message d'un autre genre, bien scellé, n'est pas lu non plus.
    let mut ana = Game::new(11, at(1));
    (0..5).for_each(|_| _ = ana.pulse()); // ses premiers comptes ont déjà servi
    let bad = ana.seal(&PostUp::Pulse { token: 0 });
    r.packet(at(1), &bad);
    assert_eq!(r.desk.refused.garbled, 1);
}

#[test]
fn un_jeu_trop_bavard_se_prive_tout_seul() {
    let (mut r, mut ana, mut bob) = two();
    let start = r.now;
    let mut through = 0;
    while r.now < start + 2000 {
        for _ in 0..10 {
            let packet = ana.sound(); // mille paquets par seconde
            let before = r.desk.refused.flood;
            r.packet(ana.from, &packet);
            through += (r.desk.refused.flood == before) as u32;
        }
        r.wait(10);
    }
    assert!((150..=190).contains(&through), "{through}");
    let hello = bob.pulse();
    assert!(!r.packet(bob.from, &hello).is_empty(), "les autres ne s’en aperçoivent pas");
    // Et quelqu'un qui ne connaît pas sa clé ne peut pas la faire taire.
    r.wait(1000);
    for _ in 0..1000 {
        r.packet(at(66), &[&[1u8, 12, 0, 0, 0][..], &[7; 60]].concat());
    }
    let hello = bob.pulse();
    assert!(!r.packet(bob.from, &hello).is_empty());
}

/// Un moment de la vie du relais : ana parle au groupe, répond à tout comme un vrai jeu, et `other` fait ce qu'il veut. Rend ce
/// qui est parti vers chaque adresse, avec l'heure.
fn live(r: &mut Rig, ana: &mut Game, ms: Ms, mut other: impl FnMut(&mut Rig, Ms, &[Parcel]) -> Vec<Parcel>) -> Vec<(Ms, SocketAddr, usize)> {
    let (start, mut seen, mut last) = (r.now, vec![], vec![]);
    while r.now < start + ms {
        let t = r.now - start;
        if t.is_multiple_of(1000) {
            let server_ms = r.now + 999_000;
            r.realm(VoiceDown::Beat { n: 0, server_ms }); // sans le Royaume, tout serait fermé
        }
        let packet = ana.sound();
        let mut sent = r.packet(ana.from, &packet);
        if t.is_multiple_of(5000) {
            let pulse = ana.pulse();
            sent.extend(r.packet(ana.from, &pulse));
        }
        sent.extend(other(r, t, &last));
        sent.extend(r.wait(20));
        let home = ana.from;
        for (_, packet) in sent.iter().filter(|(to, _)| *to == home) {
            if let TalkDown::Check { .. } = ana.read(packet) {
                let answer = ana.pulse();
                seen.extend(r.packet(ana.from, &answer).iter().map(|(to, p)| (t, *to, p.len())));
            }
        }
        seen.extend(sent.iter().map(|(to, p)| (t, *to, p.len())));
        last = sent;
    }
    seen
}

#[test]
fn sans_signe_de_vie_plus_rien_ne_part() {
    let (mut r, mut ana, mut bob) = two();
    let seen = live(&mut r, &mut ana, 20_000, |_, _, _| vec![]);
    let voice = |seen: &[(Ms, SocketAddr, usize)]| seen.iter().filter(|(_, to, len)| *to == at(2) && *len > LEAST).map(|(t, ..)| *t).collect::<Vec<_>>();
    let heard = voice(&seen);
    assert!(heard.len() > 740 && (14_900..=15_000).contains(heard.last().unwrap()), "{:?}", heard.last());
    // Le relais a demandé, encore et encore, sans noyer personne ; puis il s'est tu.
    let asked = seen.iter().filter(|(_, to, len)| *to == at(2) && *len == LEAST).count();
    assert!((8..=11).contains(&asked), "{asked}");
    assert!(voice(&live(&mut r, &mut ana, 2000, |_, _, _| vec![])).is_empty());
    // Son jeu revient, par la même adresse : un aller-retour, et il entend de nouveau.
    let hello = bob.pulse();
    let asked = r.packet(bob.from, &hello);
    assert!(matches!(bob.read(&asked[0].1), TalkDown::Check { .. }) && asked.len() == 1);
    let answer = bob.pulse();
    r.packet(bob.from, &answer);
    assert!(voice(&live(&mut r, &mut ana, 1000, |_, _, _| vec![])).len() > 45);
}

#[test]
fn une_adresse_quittee_ne_recoit_bientot_plus_rien() {
    let (mut r, mut ana, mut bob) = two();
    // Bob était là, et l'a prouvé. Il est parti, mais continue d'écrire cette adresse sur ses paquets : la voix irait à qui y est.
    let gone = bob.from;
    let seen = live(&mut r, &mut ana, 40_000, |r, t, _| if t.is_multiple_of(1000) { r.packet(gone, &bob.pulse()) } else { vec![] });
    let voice = seen.iter().filter(|(_, to, len)| *to == gone && *len > LEAST).map(|(t, ..)| *t).max();
    assert!(voice.is_some_and(|last| last <= 15_000), "{voice:?}");
    let after = seen.iter().filter(|(t, to, _)| *to == gone && *t > 15_000).count();
    assert!(after <= 25, "une question par seconde, et rien d’autre : {after}");
}

#[test]
fn une_copie_plus_rapide_ne_rend_pas_sourd() {
    let (mut r, mut ana, mut bob) = two();
    let thief = at(66);
    // Un voisin de réseau recopie chaque paquet de bob et l'envoie le premier, de chez lui. Le vrai n'est plus alors qu'un double.
    let both = |r: &mut Rig, packet: &[u8], home: SocketAddr| [r.packet(thief, packet), r.packet(home, packet)].concat();
    let seen = live(&mut r, &mut ana, 40_000, |r, t, last| {
        let (home, mut sent) = (bob.from, vec![]);
        if t.is_multiple_of(5000) {
            sent.extend(both(r, &bob.pulse(), home));
        }
        for (_, packet) in last.iter().filter(|(to, _)| *to == home) {
            if let TalkDown::Check { .. } = bob.read(packet) {
                sent.extend(both(r, &bob.pulse(), home));
            }
        }
        sent
    });
    let heard = seen.iter().filter(|(_, to, len)| *to == at(2) && *len > LEAST).count();
    assert!(heard >= 1990, "bob entend tout : {heard}");
    assert!(seen.iter().all(|(_, to, len)| *to != thief || *len == LEAST), "le voisin ne reçoit que des questions scellées");
}

#[test]
fn changer_de_reseau_reste_possible_pres_d_un_curieux() {
    let (mut r, mut ana, mut bob) = two();
    let (thief, home) = (at(66), at(30));
    bob.from = home;
    // Sur son nouveau réseau, quelqu'un envoie chaque copie avant lui. La réponse prouve quand même l'adresse où la question est allée.
    let mut asked = vec![];
    for i in 0..20 {
        let packet = bob.pulse();
        let first = if i == 0 { home } else { thief };
        let sent = [r.packet(first, &packet), r.packet(home, &packet), r.wait(20)].concat();
        for (to, packet) in sent.iter().filter(|(to, _)| *to == home) {
            bob.read(packet);
            asked.push(*to);
        }
    }
    let packet = ana.sound();
    let sent = [r.packet(ana.from, &packet), r.wait(20)].concat();
    assert_eq!(sent.iter().map(|(to, _)| *to).collect::<Vec<_>>(), [home], "{asked:?}");
}

#[test]
fn une_place_fermee_ne_repond_plus_et_le_royaume_absent_les_ferme_toutes() {
    let (mut r, mut ana, mut bob) = two();
    r.realm(VoiceDown::Leave { seat: 11 });
    let packet = ana.pulse();
    assert!(r.packet(ana.from, &packet).is_empty());
    assert_eq!(r.desk.refused.unknown, 1);
    r.input(Input::Down);
    let packet = bob.pulse();
    assert!(r.packet(bob.from, &packet).is_empty());
    assert_eq!(r.desk.refused.unknown, 2);
}
