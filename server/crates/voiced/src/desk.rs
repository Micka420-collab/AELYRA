//! Le guichet : entre les paquets du réseau et le relais, encore sans réseau.
//!
//! Il ouvre ce qui arrive, vérifie d'où cela vient, et scelle ce qui part. Il ne répond jamais à un inconnu : sans la clé d'une
//! place ouverte par le Royaume, un paquet disparaît, et rien ne dit même qu'un relais écoute ici.
//!
//! Une adresse se prouve. Quelqu'un peut écrire l'adresse d'un autre sur ses propres paquets, pour lui faire envoyer douze voix.
//! À toute adresse nouvelle, le relais envoie donc une question scellée, plus courte que ce qu'il a reçu, et n'envoie du son que
//! là d'où revient la réponse. En attendant, il continue vers l'ancienne : changer de réseau coûte un aller-retour.
use crate::session::{self, MOST, Refusal, Session};
use aelyra_voice::{Action, Card, Input, Ms, Output, Station, rules::Rules};
use aelyra_wire::*;
use aws_lc_rs::hmac;
use std::{collections::HashMap, net::SocketAddr};

/// Une question par place au plus dans ce temps.
const ASK: Ms = 200;
/// Un jeu donne signe de vie toutes les cinq secondes. Après trois oublis, plus rien ne part vers cette adresse.
const DEAD: Ms = 15_000;
/// Paquets d'une personne : cinquante tranches par seconde, ses signes de vie, et de la marge. Puis ceux d'un serveur de zone.
const PERSON: Rate = Rate { per_s: 75.0, burst: 30.0 };
const POST: Rate = Rate { per_s: 2000.0, burst: 1000.0 };

struct Rate {
    per_s: f64,
    burst: f64,
}

/// Pourquoi des paquets ont été ignorés. Des nombres, jamais des noms ni des adresses.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Refused {
    /// Rien qui ressemble à un des nôtres.
    pub shape: u64,
    /// Pour une place qui n'existe pas, ou plus.
    pub unknown: u64,
    /// Pas scellé avec la bonne clé.
    pub seal: u64,
    pub replay: u64,
    pub flood: u64,
    /// Bien scellé, mais illisible : un jeu modifié, ou une erreur de notre part.
    pub garbled: u64,
}
/// Ce qui n'est pas parti.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Unsent {
    /// Pas encore d'adresse prouvée, ou plus.
    pub nowhere: u64,
    /// Message impossible à sceller. Ne doit jamais arriver.
    pub broken: u64,
}

struct Path {
    at: SocketAddr,
    heard: Ms,
}
struct Trial {
    at: SocketAddr,
    token: u64,
    asked: Ms,
}
struct Guest {
    line: Session,
    post: bool,
    path: Option<Path>,
    trial: Option<Trial>,
    left: f64,
    at: Ms,
}
impl Guest {
    fn allowed(&mut self, now: Ms) -> bool {
        let rate = if self.post { &POST } else { &PERSON };
        self.left = (self.left + (now - self.at) as f64 * rate.per_s / 1000.0).min(rate.burst);
        self.at = now;
        let ok = self.left >= 1.0;
        self.left -= ok as u8 as f64;
        ok
    }
    fn alive(&self, now: Ms) -> Option<SocketAddr> {
        self.path.as_ref().filter(|p| now < p.heard + DEAD).map(|p| p.at)
    }
}

/// Ce que le guichet demande à la coquille.
#[derive(Debug, PartialEq)]
pub enum Errand {
    Realm(VoiceUp),
    HangUp { why: String, unwelcome: bool },
}
pub type Send<'a> = &'a mut dyn FnMut(SocketAddr, &[u8]);

pub struct Desk {
    station: Station,
    guests: HashMap<u32, Guest>,
    now: Ms,
    /// Les questions posées aux adresses se tirent d'ici : personne ne peut deviner la suivante.
    dice: hmac::Key,
    drawn: u64,
    pub refused: Refused,
    pub unsent: Unsent,
    packet: Vec<u8>,
    done: Vec<Output>,
    errands: Vec<Errand>,
}
impl Desk {
    pub fn new(rules: Rules, card: Card, seed: [u8; 32]) -> Self {
        Self {
            station: Station::new(rules, card),
            guests: HashMap::new(),
            now: 0,
            dice: hmac::Key::new(hmac::HMAC_SHA256, &seed),
            drawn: 0,
            refused: Refused::default(),
            unsent: Unsent::default(),
            packet: Vec::with_capacity(MOST),
            done: vec![],
            errands: vec![],
        }
    }
    pub fn station(&self) -> &Station {
        &self.station
    }
    pub fn deadline(&self) -> Option<Ms> {
        self.station.deadline()
    }
    /// Ce qu'il reste à dire au Royaume, dans l'ordre.
    pub fn errands(&mut self) -> Vec<Errand> {
        std::mem::take(&mut self.errands)
    }

    /// Le Royaume parle, son lien s'ouvre ou se ferme, ou le temps passe.
    pub fn input(&mut self, now: Ms, input: Input, send: Send) {
        self.now = self.now.max(now);
        let mut done = std::mem::take(&mut self.done);
        self.station.handle(self.now, input, &mut done);
        for output in done.drain(..) {
            match output {
                Output::Do(Action::Open { seat, key, post }) => {
                    if let Some(line) = Session::relay(&key, seat, post) {
                        let left = if post { POST.burst } else { PERSON.burst };
                        self.guests.insert(seat, Guest { line, post, path: None, trial: None, left, at: self.now });
                    }
                }
                Output::Do(Action::Close { seat }) => {
                    self.guests.remove(&seat);
                }
                Output::Do(Action::Talk { seat, msg }) => self.tell(seat, &msg, send),
                Output::Do(Action::Post { seat, msg }) => self.tell(seat, &msg, send),
                Output::Realm(msg) => self.errands.push(Errand::Realm(msg)),
                Output::HangUp { why, unwelcome } => self.errands.push(Errand::HangUp { why, unwelcome }),
            }
        }
        self.done = done;
    }
    fn tell(&mut self, seat: u32, msg: &impl Wire, send: Send) {
        let Some(guest) = self.guests.get_mut(&seat) else { return };
        let Some(to) = guest.alive(self.now) else {
            self.unsent.nowhere += 1;
            return;
        };
        if guest.line.seal(msg, &mut self.packet) {
            send(to, &self.packet);
        } else {
            self.unsent.broken += 1;
        }
    }

    /// Un paquet est arrivé. Il est déchiffré sur place.
    pub fn packet(&mut self, now: Ms, from: SocketAddr, packet: &mut [u8], send: Send) {
        self.now = self.now.max(now);
        let now = self.now;
        let Some((_, seat)) = session::address(packet) else {
            self.refused.shape += 1;
            return;
        };
        let Some(guest) = self.guests.get_mut(&seat) else {
            self.refused.unknown += 1;
            return;
        };
        let clear = match guest.line.open(packet) {
            Ok(clear) => clear,
            Err(why) => {
                let count = match why {
                    Refusal::Shape => &mut self.refused.shape,
                    Refusal::Replay => &mut self.refused.replay,
                    Refusal::Seal => &mut self.refused.seal,
                };
                *count += 1;
                return;
            }
        };
        // Compté après le sceau : personne ne peut user le débit de quelqu'un d'autre.
        if !guest.allowed(now) {
            self.refused.flood += 1;
            return;
        }
        let (input, echo) = if guest.post {
            match PostUp::decode(clear) {
                Ok(msg) => {
                    let echo = if let PostUp::Pulse { token } = msg { token } else { 0 };
                    (Input::Post { seat, msg }, echo)
                }
                Err(_) => return self.refused.garbled += 1,
            }
        } else {
            match TalkUp::decode(clear) {
                Ok(msg) => {
                    let (echo, lost) = if let TalkUp::Pulse { token, .. } = msg { (token, guest.line.lost()) } else { (0, 0) };
                    (Input::Talk { seat, msg, lost }, echo)
                }
                Err(_) => return self.refused.garbled += 1,
            }
        };
        if let Some(token) = Self::route(guest, now, from, echo, || draw(&self.dice, &mut self.drawn)) {
            let sealed =
                if guest.post { guest.line.seal(&PostDown::Check { token }, &mut self.packet) } else { guest.line.seal(&TalkDown::Check { token }, &mut self.packet) };
            if sealed {
                send(from, &self.packet);
            }
        }
        self.input(now, input, send);
    }

    /// D'où vient ce paquet, qu'il soit déjà prouvé ou non ? Rend la question à poser à cette adresse, s'il en faut une.
    fn route(guest: &mut Guest, now: Ms, from: SocketAddr, echo: u64, draw: impl FnOnce() -> u64) -> Option<u64> {
        if let Some(path) = guest.path.as_mut().filter(|p| p.at == from) {
            path.heard = now;
            guest.trial = None;
            return None;
        }
        match &mut guest.trial {
            Some(trial) if trial.at == from && trial.token == echo => {
                (guest.path, guest.trial) = (Some(Path { at: from, heard: now }), None);
                None
            }
            Some(trial) if now < trial.asked + ASK => None,
            Some(trial) if trial.at == from => {
                trial.asked = now; // la question ou sa réponse s'est perdue : la même, encore une fois
                Some(trial.token)
            }
            _ => {
                let token = draw();
                guest.trial = Some(Trial { at: from, token, asked: now });
                Some(token)
            }
        }
    }
}
/// Un nombre que personne ne peut deviner, et jamais zéro : zéro veut dire « pas de réponse ».
fn draw(dice: &hmac::Key, drawn: &mut u64) -> u64 {
    *drawn += 1;
    let mut out = [0; 8];
    out.copy_from_slice(&hmac::sign(dice, &drawn.to_le_bytes()).as_ref()[..8]);
    u64::from_le_bytes(out).max(1)
}
