//! Une extrémité d'une place : elle scelle dans un sens, et ouvre dans l'autre.
//!
//! ```text
//! vers le relais   genre u8 | place u32 | compte u32 | message scellé | sceau de 16 octets
//! vers le jeu      genre u8 |             compte u32 | message scellé | sceau de 16 octets
//! ```
//!
//! ChaCha20-Poly1305 (RFC 8439). Le Royaume donne à chaque place une clé neuve, qui sert dans les deux sens : le genre, écrit
//! dans le nonce à côté du compte, les sépare. L'en-tête est scellé avec le message. Un compte ne sert qu'une fois : le même
//! paquet renvoyé, même d'une autre adresse, ne vaut plus rien.
//!
//! Le même fichier sert au relais, aux essais et aux robots de charge. Celui du jeu est en C++, dans `native/voice`.
use aelyra_wire::{Bad, Wire};
use aws_lc_rs::aead::{Aad, CHACHA20_POLY1305, LessSafeKey, Nonce, UnboundKey};

/// Qui parle, et dans quel sens. Une place de zone ne sait pas parler comme une personne, ni l'inverse.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Kind {
    PersonUp = 1,
    PersonDown = 2,
    PostUp = 3,
    PostDown = 4,
}
impl Kind {
    pub fn read(byte: u8) -> Option<Self> {
        [Self::PersonUp, Self::PersonDown, Self::PostUp, Self::PostDown].into_iter().find(|k| *k as u8 == byte)
    }
    fn up(self) -> bool {
        matches!(self, Self::PersonUp | Self::PostUp)
    }
}

/// Octets d'en-tête vers le relais, puis du sceau.
pub const UP: usize = 9;
const SEAL: usize = 16;
/// Le plus petit paquet lu par le relais : aussi long que la question qu'il pose à une adresse neuve. Il ne peut donc servir à
/// personne pour en envoyer plus qu'il n'en reçoit.
pub const LEAST: usize = 30;
/// Le plus gros paquet, dans les deux sens. Avec l'en-tête UDP et IPv6, il passe entier dans le plus petit réseau permis (1280).
pub const MOST: usize = 1205;

/// Pourquoi un paquet ne vaut rien. Le relais compte ces cas, et n'y répond jamais.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Refusal {
    /// Trop court, trop long, ou d'un genre qui n'existe pas ici.
    Shape,
    /// Déjà reçu, ou bien trop vieux.
    Replay,
    /// Pas scellé avec la clé de cette place.
    Seal,
}

/// La place écrite dans un paquet qui va vers le relais, et son genre. Rien n'est encore vérifié.
pub fn address(packet: &[u8]) -> Option<(Kind, u32)> {
    let kind = Kind::read(*packet.first()?).filter(|k| k.up() && (LEAST..=MOST).contains(&packet.len()))?;
    Some((kind, number(packet, 1)?))
}
fn number(packet: &[u8], at: usize) -> Option<u32> {
    Some(u32::from_le_bytes(packet.get(at..at + 4)?.try_into().ok()?))
}

/// Comptes déjà reçus. Au-delà de cent vingt-huit paquets de retard, soit plus d'une seconde de voix, un paquet est perdu.
#[derive(Clone, Copy, Debug, Default)]
struct Window {
    top: u32,
    bits: u128,
}
impl Window {
    fn knows(&self, n: u32) -> bool {
        n == 0 || n <= self.top && (self.top - n >= 128 || self.bits >> (self.top - n) & 1 == 1)
    }
    fn take(&mut self, n: u32) {
        if n > self.top {
            self.bits = self.bits.checked_shl(n - self.top).unwrap_or(0) | 1;
            self.top = n;
        } else {
            self.bits |= 1 << (self.top - n);
        }
    }
}

pub struct Session {
    key: LessSafeKey,
    says: Kind,
    hears: Kind,
    /// Écrite dans l'en-tête de ce qui va vers le relais.
    seat: u32,
    sent: u32,
    window: Window,
    // Ce qu'il faut pour compter les pertes en route.
    base: u32,
    got: u32,
    lost: Option<f32>,
}
impl Session {
    fn new(key: &[u8; 32], seat: u32, says: Kind, hears: Kind) -> Option<Self> {
        let key = LessSafeKey::new(UnboundKey::new(&CHACHA20_POLY1305, key).ok()?);
        Some(Self { key, says, hears, seat, sent: 0, window: Window::default(), base: 0, got: 0, lost: None })
    }
    /// Le côté du relais. `post` : la place d'un serveur de zone.
    pub fn relay(key: &[u8; 32], seat: u32, post: bool) -> Option<Self> {
        let (says, hears) = if post { (Kind::PostDown, Kind::PostUp) } else { (Kind::PersonDown, Kind::PersonUp) };
        Self::new(key, seat, says, hears)
    }
    /// Le côté du jeu, ou du serveur de zone.
    pub fn game(key: &[u8; 32], seat: u32, post: bool) -> Option<Self> {
        let (says, hears) = if post { (Kind::PostUp, Kind::PostDown) } else { (Kind::PersonUp, Kind::PersonDown) };
        Self::new(key, seat, says, hears)
    }

    fn nonce(kind: Kind, count: u32) -> Nonce {
        let mut n = [0; 12];
        n[0] = kind as u8;
        n[8..].copy_from_slice(&count.to_le_bytes());
        Nonce::assume_unique_for_key(n)
    }

    /// Scelle un message dans `packet`, vidé d'abord. Rend faux si rien ne peut partir : message impossible, ou clé usée.
    pub fn seal(&mut self, msg: &impl Wire, packet: &mut Vec<u8>) -> bool {
        self.write(msg, packet).is_ok()
    }
    fn write(&mut self, msg: &impl Wire, packet: &mut Vec<u8>) -> Result<(), Bad> {
        packet.clear();
        let count = self.sent.checked_add(1).ok_or(Bad::Number)?; // jamais deux fois le même compte : la clé a fini de servir
        packet.push(self.says as u8);
        if self.says.up() {
            packet.extend_from_slice(&self.seat.to_le_bytes());
        }
        packet.extend_from_slice(&count.to_le_bytes());
        let head = packet.len();
        msg.put(packet)?;
        if packet.len() + SEAL > MOST {
            return Err(Bad::Long);
        }
        let (header, body) = packet.split_at_mut(head);
        let tag = self.key.seal_in_place_separate_tag(Self::nonce(self.says, count), Aad::from(&*header), body).map_err(|_| Bad::Number)?;
        packet.extend_from_slice(tag.as_ref());
        self.sent = count;
        Ok(())
    }

    /// Ouvre un paquet reçu. Le compte n'est noté qu'une fois le sceau vérifié : un faux ne peut pas en user un vrai.
    pub fn open<'a>(&mut self, packet: &'a mut [u8]) -> Result<&'a [u8], Refusal> {
        let head = if self.hears.up() { UP } else { UP - 4 };
        if packet.len() <= head + SEAL || packet.len() > MOST || packet[0] != self.hears as u8 {
            return Err(Refusal::Shape);
        }
        if self.hears.up() && number(packet, 1) != Some(self.seat) {
            return Err(Refusal::Shape);
        }
        let count = number(packet, head - 4).ok_or(Refusal::Shape)?;
        if self.window.knows(count) {
            return Err(Refusal::Replay);
        }
        let (header, body) = packet.split_at_mut(head);
        let clear = self.key.open_in_place(Self::nonce(self.hears, count), Aad::from(&*header), body).map_err(|_| Refusal::Seal)?;
        self.window.take(count);
        self.got = self.got.saturating_add(1);
        Ok(clear)
    }

    /// Part des paquets perdus en route depuis la dernière question, sur 255, adoucie. L'autre côté s'en sert pour envoyer
    /// chaque tranche deux fois quand le réseau est mauvais.
    pub fn lost(&mut self) -> u8 {
        let due = self.window.top - self.base;
        if due >= 8 {
            let now = 1.0 - (self.got as f32 / due as f32).min(1.0); // un paquet en retard compte dans la mesure suivante
            self.lost = Some(self.lost.map_or(now, |old| (old + now) / 2.0));
            (self.base, self.got) = (self.window.top, 0);
        }
        (self.lost.unwrap_or(0.0) * 255.0).round() as u8
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::panic)]
mod tests {
    use super::*;
    use aelyra_wire::*;

    const KEY: [u8; 32] = [7; 32];
    fn pair(post: bool) -> (Session, Session) {
        (Session::game(&KEY, 77, post).unwrap(), Session::relay(&KEY, 77, post).unwrap())
    }
    fn pulse(t: u16) -> TalkUp {
        TalkUp::Pulse { t, token: 0, ears: 7 }
    }
    fn sealed(end: &mut Session, msg: &impl Wire) -> Vec<u8> {
        let mut packet = vec![];
        assert!(end.seal(msg, &mut packet));
        packet
    }

    #[test]
    fn un_message_arrive_une_seule_fois_quel_que_soit_l_ordre() {
        let (mut game, mut relay) = pair(false);
        let packets: Vec<_> = (0..300).map(|t| sealed(&mut game, &pulse(t))).collect();
        let read = |relay: &mut Session, i: usize| relay.open(&mut packets[i].clone()).map(|b| TalkUp::decode(b).unwrap());
        assert_eq!(address(&packets[0]), Some((Kind::PersonUp, 77)));
        // Mélangés par paquets de cent, tous arrivent ; renvoyés, aucun.
        for i in [2, 0, 1, 99, 50].into_iter().chain(3..50).chain(51..99) {
            assert_eq!(read(&mut relay, i), Ok(pulse(i as u16)), "paquet {i}");
        }
        (0..100).for_each(|i| assert_eq!(read(&mut relay, i), Err(Refusal::Replay), "paquet {i} renvoyé"));
        // Le compte saute : cent vingt-sept de retard passent encore, cent vingt-huit non.
        assert!(read(&mut relay, 299).is_ok() && read(&mut relay, 299 - 127).is_ok());
        assert_eq!((read(&mut relay, 299 - 128), read(&mut relay, 299 - 127)), (Err(Refusal::Replay), Err(Refusal::Replay)));
    }

    #[test]
    fn le_moindre_octet_change_et_rien_ne_s_ouvre() {
        for post in [false, true] {
            let (mut game, mut relay) = pair(post);
            let up = if post { sealed(&mut game, &PostUp::Pulse { token: 5 }) } else { sealed(&mut game, &pulse(5)) };
            let down = if post { sealed(&mut relay, &PostDown::Check { token: 5 }) } else { sealed(&mut relay, &TalkDown::Check { token: 5 }) };
            for (packet, end) in [(&up, &mut relay), (&down, &mut game)] {
                for at in 0..packet.len() {
                    for bit in 0..8 {
                        let mut bad = packet.clone();
                        bad[at] ^= 1 << bit;
                        assert!(end.open(&mut bad).is_err(), "octet {at}, bit {bit}");
                    }
                }
                for n in 0..packet.len() {
                    assert!(end.open(&mut packet[..n].to_vec()).is_err(), "coupé à {n}");
                }
                assert!(end.open(&mut [&packet[..], &[0]].concat()).is_err());
                assert!(end.open(&mut packet.clone()).is_ok(), "les faux n’ont pas usé le compte du vrai");
            }
        }
    }

    #[test]
    fn un_paquet_ne_vaut_que_pour_sa_place_son_sens_et_son_genre() {
        let (mut game, mut relay) = pair(false);
        let up = sealed(&mut game, &pulse(1));
        let down = sealed(&mut relay, &TalkDown::Check { token: 1 });
        for mut other in [Session::relay(&KEY, 78, false).unwrap(), Session::relay(&[8; 32], 77, false).unwrap(), Session::relay(&KEY, 77, true).unwrap()] {
            assert!(other.open(&mut up.clone()).is_err());
        }
        assert!(game.open(&mut up.clone()).is_err() && relay.open(&mut down.clone()).is_err(), "renvoyé à celui qui l’a écrit");
        // Même en réécrivant l'en-tête : le sens et la place sont dans le sceau.
        let turned = [&[Kind::PersonUp as u8][..], &77u32.to_le_bytes(), &down[1..]].concat();
        assert_eq!(relay.open(&mut turned.clone()), Err(Refusal::Seal));
    }

    #[test]
    fn deux_paquets_ne_partagent_jamais_un_compte() {
        let (mut game, _) = pair(false);
        game.sent = u32::MAX - 1;
        let mut packet = vec![];
        assert!(game.seal(&pulse(1), &mut packet));
        assert!(!game.seal(&pulse(2), &mut packet), "la clé est usée : il faut une autre place");
        // Un message trop gros ne part pas, et n'use rien.
        let (_, mut relay) = pair(false);
        let clip = VoiceClip { voice: 1, gain: 255, at: 0, end: false, opus: vec![0; 200] };
        assert!(!relay.seal(&TalkDown::Mix { clips: vec![clip.clone(); 6], names: vec![] }, &mut packet));
        assert!(relay.seal(&TalkDown::Mix { clips: vec![clip; 5], names: vec![] }, &mut packet) && relay.sent == 1 && packet.len() <= MOST);
    }

    #[test]
    fn les_pertes_se_mesurent() {
        let (mut game, mut relay) = pair(false);
        let mut run = |relay: &mut Session, n: u16, keep: &dyn Fn(u16) -> bool| {
            for t in 0..n {
                let mut p = sealed(&mut game, &pulse(t));
                if keep(t) {
                    relay.open(&mut p).unwrap();
                }
            }
            relay.lost()
        };
        assert_eq!(run(&mut relay, 100, &|_| true), 0);
        assert_eq!(run(&mut relay, 100, &|t| t % 5 != 1), 25, "un cinquième perdu, adouci de moitié");
        assert_eq!(run(&mut relay, 4, &|_| true), 25, "trop peu de paquets pour en juger");
        assert!(run(&mut relay, 1000, &|_| true) < 14);
    }

    /// `tests/voice/paquets.txt` : clé 00 à 1f, place 01020304, deux messages dans chaque sens, scellés par une autre bibliothèque
    /// (Python « cryptography »). Le jeu, en C++, lit le même fichier : s'il change, les jeux déjà installés deviennent muets.
    #[test]
    fn les_paquets_sont_ceux_du_fichier_temoin() {
        let key: [u8; 32] = std::array::from_fn(|i| i as u8);
        let hex = |t: &str| (0..t.len() / 2).map(|i| u8::from_str_radix(&t[2 * i..2 * i + 2], 16).unwrap()).collect::<Vec<u8>>();
        let mut ends: Vec<(&str, Session, Session)> = [false, true]
            .into_iter()
            .flat_map(|post| {
                let ends = || (Session::game(&key, 0x0102_0304, post).unwrap(), Session::relay(&key, 0x0102_0304, post).unwrap());
                let ((g1, r1), (g2, r2)) = (ends(), ends());
                [(if post { "post_up" } else { "talk_up" }, g1, r1), (if post { "post_down" } else { "talk_down" }, r2, g2)]
            })
            .collect();
        let mut seen = 0;
        for line in include_str!("../../../../tests/voice/paquets.txt").lines() {
            let [group, _, clear, packet] = line.split(' ').collect::<Vec<_>>()[..] else { panic!("{line}") };
            let (_, from, to) = ends.iter_mut().find(|e| e.0 == group).unwrap();
            let clear = hex(clear);
            let made = match group {
                "talk_up" => sealed(from, &TalkUp::decode(&clear).unwrap()),
                "talk_down" => sealed(from, &TalkDown::decode(&clear).unwrap()),
                "post_up" => sealed(from, &PostUp::decode(&clear).unwrap()),
                _ => sealed(from, &PostDown::decode(&clear).unwrap()),
            };
            assert_eq!(made, hex(packet), "{group}");
            assert_eq!(to.open(&mut made.clone()).unwrap(), clear);
            seen += 1;
        }
        assert_eq!(seen, 8);
    }

    /// Le sceau de la norme (RFC 8439, 2.8.2) : la bibliothèque fait bien ce que son nom promet.
    #[test]
    fn le_sceau_est_celui_de_la_norme() {
        let key: Vec<u8> = (0x80..0xa0).collect();
        let nonce = [7, 0, 0, 0, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47];
        let aad = [0x50, 0x51, 0x52, 0x53, 0xc0, 0xc1, 0xc2, 0xc3, 0xc4, 0xc5, 0xc6, 0xc7];
        let mut text = b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it.".to_vec();
        let key = LessSafeKey::new(UnboundKey::new(&CHACHA20_POLY1305, &key).unwrap());
        let tag = key.seal_in_place_separate_tag(Nonce::assume_unique_for_key(nonce), Aad::from(aad), &mut text).unwrap();
        assert_eq!(text[..8], [0xd3, 0x1a, 0x8d, 0x34, 0x64, 0x8e, 0x60, 0xdb]);
        assert_eq!(tag.as_ref(), [0x1a, 0xe1, 0x0b, 0x59, 0x4f, 0x09, 0xe2, 0x6a, 0x7e, 0x90, 0x2e, 0xcb, 0xd0, 0x60, 0x06, 0x91]);
    }
}
