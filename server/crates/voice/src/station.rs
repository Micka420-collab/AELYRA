//! Le relais entier, encore sans réseau : ses règles, et son lien avec le Royaume.
//!
//! Chaque événement commence par la même question : le Royaume a-t-il parlé il y a peu ? Sinon tout s'éteint, avant de lire quoi que
//! ce soit d'autre. Un relais figé puis réveillé oublie donc qui il servait, au lieu de continuer avec des droits périmés.
use crate::{Action, Event, Ms, Relay, Seat, rules::Rules};
use aelyra_wire::*;

/// Un battement toutes les deux secondes. Après quatre sans réponse, plus personne ne dirait qui bloque qui.
const BEAT: Ms = 2000;
pub const SILENCE: Ms = 8000;

/// Ce que le relais dit de lui : son démarrage, et où l'écoutent les joueurs, puis les serveurs de zone.
#[derive(Clone, Debug, PartialEq)]
pub struct Card {
    pub boot: u64,
    pub address: (String, u16),
    pub inner: (String, u16),
}

#[derive(Debug)]
pub enum Input {
    /// Un lien neuf avec le Royaume, une fois les deux preuves faites.
    Up,
    Realm(VoiceDown),
    Down,
    Talk {
        seat: Seat,
        msg: TalkUp,
        lost: u8,
    },
    Post {
        seat: Seat,
        msg: PostUp,
    },
    Tick,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Output {
    Do(Action),
    Realm(VoiceUp),
    /// Ferme le lien. `unwelcome` : rappeler tout de suite ne changerait rien.
    HangUp {
        why: String,
        unwelcome: bool,
    },
}

struct Link {
    heard: Ms,
    /// Prochain battement, une fois les présentations faites.
    beat: Option<Ms>,
    n: u32,
}

pub struct Station {
    pub relay: Relay,
    card: Card,
    link: Option<Link>,
    now: Ms,
}

impl Station {
    pub fn new(rules: Rules, card: Card) -> Self {
        Self { relay: Relay::new(rules), card, link: None, now: 0 }
    }
    /// Le Royaume est là, et les présentations sont faites.
    pub fn on_air(&self) -> bool {
        self.link.as_ref().is_some_and(|l| l.beat.is_some())
    }
    pub fn deadline(&self) -> Option<Ms> {
        let link = self.link.as_ref().map(|l| l.beat.unwrap_or(Ms::MAX).min(l.heard + SILENCE));
        self.relay.deadline().into_iter().chain(link).min()
    }

    pub fn handle(&mut self, now: Ms, input: Input, out: &mut Vec<Output>) {
        self.now = self.now.max(now);
        if self.link.as_ref().is_some_and(|l| self.now >= l.heard + SILENCE) {
            self.hang_up("le Royaume ne répond plus", false, out);
        }
        let event = match input {
            Input::Up => {
                self.core(Event::Lost, out);
                self.link = Some(Link { heard: self.now, beat: None, n: 0 });
                return;
            }
            Input::Down => {
                self.link = None;
                Event::Lost
            }
            Input::Realm(msg) => {
                let Some(link) = &mut self.link else { return }; // la fin d'un lien que nous avons déjà quitté
                link.heard = self.now;
                match &msg {
                    VoiceDown::Hello { contract, .. } if *contract != CONTRACT => {
                        self.hang_up("le Royaume parle une autre version du contrat", true, out);
                        return;
                    }
                    VoiceDown::Hello { .. } => {
                        link.beat = Some(self.now + BEAT);
                        let Card { boot, address: (address, port), inner: (inner, inner_port) } = self.card.clone();
                        out.push(Output::Realm(VoiceUp::Here { contract: CONTRACT, boot, address, port, inner, inner_port }));
                    }
                    VoiceDown::Away { why } => {
                        self.hang_up(&why.clone(), true, out);
                        return;
                    }
                    _ if link.beat.is_none() => return, // il se présente d'abord
                    _ => {}
                }
                Event::Realm(msg)
            }
            Input::Talk { seat, msg, lost } => Event::Talk { seat, msg, lost },
            Input::Post { seat, msg } => Event::Post { seat, msg },
            Input::Tick => Event::Tick,
        };
        self.core(event, out);
        if let Some(link) = self.link.as_mut().filter(|l| l.beat.is_some_and(|at| at <= self.now)) {
            (link.beat, link.n) = (Some(self.now + BEAT), link.n.wrapping_add(1));
            out.push(Output::Realm(VoiceUp::Beat { n: link.n }));
        }
    }
    fn core(&mut self, event: Event, out: &mut Vec<Output>) {
        let mut done = vec![];
        self.relay.handle(self.now, event, &mut done);
        out.extend(done.into_iter().map(Output::Do));
    }
    fn hang_up(&mut self, why: &str, unwelcome: bool, out: &mut Vec<Output>) {
        self.link = None;
        self.core(Event::Lost, out);
        out.push(Output::HangUp { why: why.into(), unwelcome });
    }
}
