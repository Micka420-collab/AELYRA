//! État du Royaume, événements reçus et actions rendues.
use crate::{
    Link, Ms, SceneId,
    dice::Dice,
    rate::Bucket,
    rules::{RegionId, Rules},
    voice::{Blamed, Permit, Relay, Singer},
};
use aelyra_wire::*;
use aws_lc_rs::hmac;
use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    sync::Arc,
};

const EXPELLED: &str = "L’équipe a fermé l’accès à ce personnage pour un temps.";

/// Identité vérifiée par la coquille avant d'entrer ici.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Passport {
    pub account: String,
    pub who: String,
    pub name: String,
}

#[derive(Clone, Debug)]
pub enum Event {
    /// Une personne dont le passeport est valide.
    Client {
        link: Link,
        passport: Passport,
    },
    /// Un serveur de zone, puis le grand livre, qui ont prouvé leur clé.
    Zone {
        link: Link,
        id: String,
    },
    Ledger {
        link: Link,
    },
    /// Le relais vocal.
    Voice {
        link: Link,
    },
    FromClient {
        link: Link,
        msg: ClientUp,
    },
    FromZone {
        link: Link,
        msg: ZoneUp,
    },
    FromLedger {
        link: Link,
        msg: LedgerUp,
    },
    FromVoice {
        link: Link,
        msg: VoiceUp,
    },
    /// Une personne demande la voix. `None` : la coquille n'a pas reconnu son permis.
    Permit {
        link: Link,
        permit: Option<Permit>,
    },
    Down {
        link: Link,
    },
    /// Vide un serveur de zone sans couper personne, avant une mise à jour.
    Drain {
        zone: String,
        on: bool,
    },
    /// Annonce de l'équipe à tout le monde.
    Announce {
        text: String,
    },
    /// Une personne de l'équipe a relu les signalements d'une voix : coupée pour tant d'heures, ou rendue avec zéro.
    Quiet {
        who: String,
        hours: u16,
    },
    /// Décision d'une personne de l'équipe : fermer la porte à un personnage jusqu'à cette heure.
    Expel {
        who: String,
        until: Ms,
    },
    Tick,
}

#[derive(Clone, Debug)]
pub enum Action {
    /// `soft` : bavardage que la coquille peut jeter si la personne ne suit pas.
    Send {
        to: Vec<Link>,
        bytes: Arc<[u8]>,
        soft: bool,
    },
    /// Fermer après avoir envoyé ce qui précède.
    Close {
        link: Link,
    },
    /// Quelque chose d'anormal, à relire par une personne. Jamais de sanction automatique.
    Signal {
        who: String,
        kind: &'static str,
        detail: String,
    },
    Report {
        by: String,
        who: String,
        blame: Blame,
        text: String,
        heard: Vec<(Ms, String)>,
    },
    /// Serveurs de zone vivants, puis naissance du grand livre écouté : la coquille les note avant d'envoyer la suite, pour
    /// savoir qui attendre et qui renvoyer après un redémarrage.
    Zones {
        ids: Vec<String>,
    },
    Ledger {
        boot: u64,
    },
    /// Personnages à qui l'équipe ferme la porte, et jusqu'à quand. La liste entière, à noter : un redémarrage n'annule rien.
    Barred {
        rows: Vec<(String, Ms)>,
    },
}

#[derive(Clone, Debug, PartialEq)]
pub enum Seat {
    Out,
    /// En file pour une région.
    Queued {
        region: RegionId,
        door: String,
    },
    /// Le serveur de zone est prévenu. `sure` : il a répondu, et la personne a son ticket.
    /// `again` : son corps y est déjà, on ne fait que rattacher une nouvelle connexion.
    Coming {
        scene: SceneId,
        ticket: [u8; 16],
        key: [u8; 32],
        sure: bool,
        again: bool,
    },
    Here {
        scene: SceneId,
    },
    /// On a demandé au serveur de zone de rendre la personne ; une place l'attend dans `to`.
    Going {
        scene: SceneId,
        region: RegionId,
        to: Option<SceneId>,
        door: String,
    },
}
impl Seat {
    pub fn scene(&self) -> Option<SceneId> {
        match self {
            Seat::Coming { scene, .. } | Seat::Here { scene } | Seat::Going { scene, .. } => Some(*scene),
            _ => None,
        }
    }
    pub fn here(&self) -> Option<SceneId> {
        match self {
            Seat::Here { scene } | Seat::Going { scene, .. } => Some(*scene),
            _ => None,
        }
    }
}

#[derive(Clone, Debug)]
pub struct Person {
    pub account: String,
    /// Ce compte, sous le nombre que lui donne ce Royaume. Voir [`Realm::number`].
    pub number: u64,
    pub who: String,
    pub name: String,
    pub client: Option<Link>,
    pub seen: Ms,
    pub epoch: u64,
    pub seat: Seat,
    /// Échéance de la réponse attendue d'une zone pour cette place.
    pub(crate) due: Ms,
    /// Dernière copie connue du dossier tenu par la zone, et l'époque sous laquelle il a été écrit : entre deux copies, la
    /// plus récente gagne. C'est ici que se branchera la sauvegarde.
    pub state: Vec<u8>,
    pub state_epoch: u64,
    /// Où le dossier d'un départ attend encore, au cas où le Royaume tomberait avant l'arrivée.
    pub parked: Option<(String, u64)>,
    /// Région où reprendre, et expédition en cours.
    pub region: RegionId,
    pub run: Option<String>,
    pub zone: String,
    pub pvp_at: Option<Ms>,
    /// Couche quittée récemment : on y retourne de préférence.
    pub last: Option<(SceneId, Ms)>,
    /// La personne attend une place : on la servira dès que possible.
    pub eager: bool,
    pub tries: u8,
    pub party: Option<u64>,
    pub guild: String,
    /// Le grand livre a dit sa guilde. Avant lui, on croit la zone qui tient cette personne ; après, « aucune guilde » est une réponse.
    pub(crate) tied: bool,
    pub party_open: Ms,
    pub guild_open: Ms,
    /// Comptes qu'elle n'entend plus, et comptes qu'elle a bloqués, sous leur nombre : changer de personnage n'y change rien.
    pub muted: BTreeSet<u64>,
    pub blocked: BTreeSet<u64>,
    pub voice: Singer,
    pub in_flight: u32,
    pub(crate) buckets: [Bucket; 11],
    pub(crate) heard: VecDeque<(Ms, Arc<str>, Arc<str>)>,
}

/// Classes de débit, dans l'ordre des seaux d'une personne.
#[derive(Clone, Copy, Debug)]
pub(crate) enum Class {
    Act,
    Ask,
    Say,
    Trade,
    Party,
    Enter,
    Join,
    Report,
    Ping,
    Voice,
    Strike,
}

#[derive(Clone, Debug)]
pub struct Scene {
    pub id: SceneId,
    pub zone: String,
    pub region: RegionId,
    pub layer: u16,
    pub map: String,
    pub run: String,
    pub seed: u64,
    pub open: bool,
    /// N'accueille plus personne ; se ferme une fois vide.
    pub draining: bool,
    pub closing: bool,
    pub people: BTreeSet<String>,
    pub booked: BTreeSet<String>,
    pub empty_since: Ms,
    /// Échéance de son ouverture.
    pub(crate) due: Ms,
}
impl Scene {
    pub fn count(&self) -> usize {
        self.people.len() + self.booked.len()
    }
}

#[derive(Clone, Debug)]
pub struct Zone {
    pub id: String,
    pub link: Option<Link>,
    pub boot: u64,
    /// A dit ce qu'il tient : on peut lui confier du monde.
    pub ready: bool,
    pub address: String,
    pub port: u16,
    pub slots: usize,
    pub regions: BTreeSet<RegionId>,
    pub draining: bool,
    /// N'a pas su ouvrir ou répondre : on ne lui confie rien de neuf jusque-là.
    pub sulk_until: Ms,
    pub tick_us: u32,
    /// Heure de sa connexion, de son dernier message, et du dernier battement auquel nous avons répondu : c'est de là que
    /// son bail peut courir au plus tard.
    pub up_at: Ms,
    pub beat_at: Ms,
    pub lease_at: Ms,
    /// Connexions de suite sans dire ce qu'il tient.
    pub mute: u8,
}

#[derive(Clone, Debug)]
pub struct Party {
    pub leader: String,
    pub members: Vec<String>,
    pub invited: BTreeMap<String, Ms>,
    /// Faux tant qu'il n'y a qu'une personne et des invitations : personne d'autre ne le voit.
    pub formed: bool,
}

#[derive(Clone, Debug)]
pub struct Run {
    pub dungeon: String,
    pub members: BTreeSet<String>,
    pub scene: Option<SceneId>,
    /// Vient d'être ouvert : on y conduit le groupe sans attendre qu'il le demande.
    pub fetch: bool,
    pub over: bool,
}

#[derive(Clone, Debug, PartialEq)]
pub(crate) enum Peer {
    Client(String),
    Zone(String),
    Ledger,
    Voice,
}

#[derive(Clone, Debug)]
pub(crate) enum Asker {
    Act { who: String, key: String, blamed: Option<Blamed> },
    View { who: String, n: u32 },
    Fact { link: Link, n: u64, who: String, zone: Option<String> },
}

#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub(crate) enum Timer {
    /// Un serveur de zone doit une réponse sur cette place.
    Answer {
        who: String,
        epoch: u64,
    },
    Silence {
        link: Link,
    },
    Lease {
        zone: String,
        boot: u64,
    },
    Awaited {
        zone: String,
    },
    Open {
        scene: SceneId,
    },
    Ask {
        n: u64,
    },
    Invite {
        party: u64,
        who: String,
    },
    Absent {
        who: String,
    },
    Ears {
        n: u32,
    },
    Retry {
        region: RegionId,
    },
    /// Fin d'un permis de voix.
    Permit {
        who: String,
    },
    Scale,
    Clock,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Tally {
    pub arrivals: u64,
    pub departures: u64,
    pub transfers: u64,
    pub refused: u64,
    pub stale: u64,
    pub lost: u64,
    pub chat: u64,
    pub acts: u64,
    pub facts: u64,
    /// Demandes et faits restés sans réponse du grand livre à temps.
    pub late: u64,
    pub resets: u64,
    /// Scènes voulues sans qu'aucun serveur n'ait de place : il faut plus de serveurs.
    pub full: u64,
    pub broken: u64,
}

/// Ce que le Royaume sait en démarrant.
#[derive(Clone, Debug)]
pub struct Birth {
    pub now: Ms,
    /// Ouverture du monde : l'origine du calendrier du jeu.
    pub opened: Ms,
    pub seed: [u8; 32],
    /// Serveurs de zone encore vivants au dernier arrêt. On attend qu'ils parlent avant de placer qui que ce soit.
    pub awaited: Vec<String>,
    /// Bail promis par la vie d'avant, zéro s'il n'y en a pas : un réglage raccourci ne raccourcit pas les baux déjà donnés.
    pub lease: Ms,
    /// Naissance du dernier grand livre écouté, zéro s'il n'y en a pas.
    pub ledger_boot: u64,
    /// Portes fermées par l'équipe.
    pub barred: Vec<(String, Ms)>,
}

#[derive(Clone)]
pub struct Realm {
    pub rules: Arc<Rules>,
    pub(crate) now: Ms,
    pub(crate) opened: Ms,
    pub(crate) count: u64,
    pub(crate) dice: Dice,
    /// Ce qui change un compte en nombre. Ne sort jamais d'ici.
    veil: hmac::Key,
    pub(crate) links: BTreeMap<Link, Peer>,
    pub(crate) zones: BTreeMap<String, Zone>,
    pub(crate) scenes: BTreeMap<SceneId, Scene>,
    pub(crate) people: BTreeMap<String, Person>,
    /// Nom affiché, en minuscules -> personnage ; guilde -> personnes connues.
    pub(crate) names: BTreeMap<String, String>,
    pub(crate) guilds: BTreeMap<String, BTreeSet<String>>,
    pub(crate) parties: BTreeMap<u64, Party>,
    pub(crate) runs: BTreeMap<String, Run>,
    pub(crate) queues: Vec<VecDeque<String>>,
    pub(crate) low_since: Vec<Option<Ms>>,
    pub(crate) awaited: BTreeSet<String>,
    asleep: bool,
    barred: BTreeMap<String, Ms>,
    pub(crate) ledger: Option<Link>,
    /// Naissance du dernier grand livre écouté. Un plus ancien ne le sera plus jamais.
    pub(crate) ledger_boot: u64,
    pub(crate) asks: BTreeMap<u64, Asker>,
    pub(crate) world: BTreeMap<String, Value>,
    pub(crate) ears: BTreeMap<u32, (String, Arc<str>)>,
    pub(crate) relay: Relay,
    pub(crate) timers: BTreeSet<(Ms, Timer)>,
    pub(crate) out: Vec<Action>,
    pub tally: Tally,
}

impl Realm {
    pub fn new(rules: Arc<Rules>, birth: Birth) -> Self {
        let regions = rules.regions.len();
        let mut dice = Dice::new(&birth.seed);
        let mut realm = Self {
            now: birth.now,
            opened: birth.opened,
            // Les numéros repartent toujours au-dessus de ceux d'avant : une époque plus haute est une époque plus récente.
            count: birth.now << 20,
            relay: Relay::new(dice.block()),
            veil: hmac::Key::new(hmac::HMAC_SHA256, &dice.block()),
            dice,
            links: BTreeMap::new(),
            zones: BTreeMap::new(),
            scenes: BTreeMap::new(),
            people: BTreeMap::new(),
            names: BTreeMap::new(),
            guilds: BTreeMap::new(),
            parties: BTreeMap::new(),
            runs: BTreeMap::new(),
            queues: vec![VecDeque::new(); regions],
            low_since: vec![None; regions],
            awaited: birth.awaited.into_iter().collect(),
            asleep: true,
            barred: birth.barred.into_iter().collect(),
            ledger: None,
            ledger_boot: birth.ledger_boot,
            asks: BTreeMap::new(),
            world: BTreeMap::new(),
            ears: BTreeMap::new(),
            timers: BTreeSet::new(),
            out: vec![],
            tally: Tally::default(),
            rules,
        };
        let lease = realm.rules.times.lease.max(birth.lease) + realm.rules.times.lease_margin;
        for zone in realm.awaited.clone() {
            realm.arm(lease, Timer::Awaited { zone });
        }
        realm.arm(0, Timer::Scale);
        realm.arm(1000, Timer::Clock);
        realm
    }

    pub(crate) fn next(&mut self) -> u64 {
        self.count += 1;
        self.count
    }
    pub(crate) fn arm(&mut self, after: Ms, timer: Timer) {
        self.timers.insert((self.now + after, timer));
    }
    /// Prochaine échéance, pour que la coquille ou la simulation sache quand rappeler.
    pub fn deadline(&self) -> Option<Ms> {
        self.timers.first().map(|(at, _)| *at)
    }
    pub fn person(&self, who: &str) -> Option<&Person> {
        self.people.get(who)
    }
    pub fn scenes(&self) -> impl Iterator<Item = &Scene> {
        self.scenes.values()
    }
    pub fn zones(&self) -> impl Iterator<Item = &Zone> {
        self.zones.values()
    }
    pub fn party_of(&self, who: &str) -> Option<&Party> {
        self.parties.get(&self.people.get(who)?.party?)
    }
    pub fn clients(&self) -> usize {
        self.links.values().filter(|p| matches!(p, Peer::Client(_))).count()
    }
    pub fn waiting(&self) -> usize {
        self.queues.iter().map(VecDeque::len).sum()
    }
    /// Expéditions dont le groupe attend encore que la salle s'ouvre.
    pub fn expecting(&self) -> usize {
        self.runs.values().filter(|r| r.fetch && !r.over).count()
    }
    pub fn awake(&self) -> bool {
        self.awaited.is_empty()
    }
    pub fn has_ledger(&self) -> bool {
        self.ledger.is_some()
    }

    // -- entrée unique ------------------------------------------------------------
    pub fn handle(&mut self, now: Ms, event: Event, out: &mut Vec<Action>) {
        self.now = self.now.max(now); // l'heure ne recule jamais, même si l'horloge de la machine est remise à l'heure
        self.ring();
        match event {
            Event::Client { link, passport } => self.client_up(link, passport),
            Event::Zone { link, id } => self.zone_up(link, id),
            Event::Ledger { link } => self.ledger_up(link),
            Event::Voice { link } => self.relay_up(link),
            Event::FromClient { link, msg } => {
                if let Some(Peer::Client(who)) = self.links.get(&link).cloned() {
                    self.from_client(&who, link, msg);
                }
            }
            Event::FromZone { link, msg } => {
                if let Some(Peer::Zone(id)) = self.links.get(&link).cloned() {
                    self.from_zone(&id, link, msg);
                }
            }
            Event::FromLedger { link, msg } => {
                if self.links.get(&link) == Some(&Peer::Ledger) {
                    self.from_ledger(link, msg);
                }
            }
            Event::FromVoice { link, msg } => {
                if self.links.get(&link) == Some(&Peer::Voice) {
                    self.from_relay(link, msg);
                }
            }
            Event::Permit { link, permit } => {
                if let Some(Peer::Client(who)) = self.links.get(&link).cloned()
                    && self.admit(&who, link, Class::Voice, &ClientUp::Voice { permit: vec![] })
                {
                    self.permit(&who, permit);
                }
            }
            Event::Down { link } => self.down(link),
            Event::Drain { zone, on } => self.drain(&zone, on),
            Event::Announce { text } => {
                let to = self.links.iter().filter(|(_, p)| matches!(p, Peer::Client(_))).map(|(l, _)| *l).collect();
                self.fan(to, &ClientDown::Notice { kind: Tone::Info, text: clip(&text, 400) }, false);
            }
            Event::Expel { who, until } => self.expel(&who, until),
            Event::Quiet { who, hours } => match self.ledger {
                Some(ledger) => self.send(ledger, &LedgerDown::Quiet { who, hours }, false),
                None => self.signal(&who, "voix", "Le grand livre est absent : cette décision reste à prendre."),
            },
            Event::Tick => {}
        }
        self.tune_up();
        out.append(&mut self.out);
    }

    fn ring(&mut self) {
        while let Some((at, _)) = self.timers.first() {
            if *at > self.now {
                break;
            }
            let Some((_, timer)) = self.timers.pop_first() else { break };
            match timer {
                Timer::Answer { who, epoch } => self.no_answer(&who, epoch),
                Timer::Silence { link } => self.silence(link),
                Timer::Lease { zone, boot } => self.lease_over(&zone, boot),
                Timer::Awaited { zone } => {
                    // S'il nous a parlé entre-temps, son bail a pu être renouvelé : c'est `lease_over` ou sa liste qui décidera.
                    if !self.zones.contains_key(&zone) && self.awaited.remove(&zone) {
                        self.tell_zones();
                        self.wake();
                    }
                }
                Timer::Open { scene } => self.open_failed(scene),
                Timer::Ask { n } => self.ask_late(n),
                Timer::Invite { party, who } => self.invite_over(party, &who),
                Timer::Absent { who } => self.absent(&who),
                Timer::Ears { n } => {
                    self.ears.remove(&n);
                }
                Timer::Retry { region } => self.pump(region),
                Timer::Permit { who } => self.retune(&who),
                Timer::Scale => {
                    self.scale();
                    self.arm(self.rules.scaling.every, Timer::Scale);
                }
                Timer::Clock => {
                    if let Some(link) = self.ledger {
                        self.send(link, &LedgerDown::Clock { server_ms: self.now }, false);
                    }
                    self.arm(1000, Timer::Clock);
                }
            }
        }
    }

    // -- envois ---------------------------------------------------------------------
    pub(crate) fn fan(&mut self, to: Vec<Link>, msg: &impl Wire, soft: bool) {
        if to.is_empty() {
            return;
        }
        match msg.encode() {
            Ok(bytes) => self.out.push(Action::Send { to, bytes: bytes.into(), soft }),
            Err(why) => {
                self.tally.broken += 1;
                self.out.push(Action::Signal { who: String::new(), kind: "message", detail: why.to_string() });
            }
        }
    }
    pub(crate) fn send(&mut self, link: Link, msg: &impl Wire, soft: bool) {
        self.fan(vec![link], msg, soft);
    }
    pub(crate) fn tell(&mut self, who: &str, msg: &ClientDown) {
        if let Some(link) = self.people.get(who).and_then(|p| p.client) {
            self.send(link, msg, false);
        }
    }
    pub(crate) fn notice(&mut self, who: &str, kind: Tone, text: &str) {
        self.tell(who, &ClientDown::Notice { kind, text: clip(text, 400) });
    }
    pub(crate) fn to_zone(&mut self, zone: &str, msg: &ZoneDown) -> bool {
        match self.zones.get(zone).and_then(|z| z.link) {
            Some(link) => {
                self.send(link, msg, false);
                true
            }
            None => false,
        }
    }
    pub(crate) fn signal(&mut self, who: &str, kind: &'static str, detail: impl Into<String>) {
        self.out.push(Action::Signal { who: who.to_owned(), kind, detail: detail.into() });
    }
    /// Coupe un lien. Ce qui suivra de sa part sera ignoré, même si la coquille ne l'a pas encore fermé.
    pub(crate) fn cut(&mut self, link: Link) {
        self.out.push(Action::Close { link });
        self.down(link);
    }

    // -- personnes ------------------------------------------------------------------
    fn buckets(&self) -> [Bucket; 11] {
        let l = &self.rules.limits;
        [&l.act, &l.ask, &l.say, &l.trade, &l.party, &l.enter, &l.join, &l.report, &l.ping, &l.voice, &self.strike_rate()].map(|r| Bucket::full(r, self.now))
    }
    fn strike_rate(&self) -> crate::rules::Rate {
        crate::rules::Rate { per_s: self.rules.strikes as f64 / 60.0, burst: self.rules.strikes as f64 }
    }
    fn rate(&self, class: Class) -> crate::rules::Rate {
        let l = &self.rules.limits;
        match class {
            Class::Act => l.act,
            Class::Ask => l.ask,
            Class::Say => l.say,
            Class::Trade => l.trade,
            Class::Party => l.party,
            Class::Enter => l.enter,
            Class::Join => l.join,
            Class::Report => l.report,
            Class::Ping => l.ping,
            Class::Voice => l.voice,
            Class::Strike => self.strike_rate(),
        }
    }
    /// Prend un jeton. Sinon, rend le nombre de secondes à attendre.
    pub(crate) fn allow(&mut self, who: &str, class: Class) -> Result<(), u64> {
        let (rate, now) = (self.rate(class), self.now);
        let Some(p) = self.people.get_mut(who) else { return Err(1) };
        let b = &mut p.buckets[class as usize];
        if b.take(&rate, now) { Ok(()) } else { Err(b.wait_s(&rate).max(1)) }
    }

    /// Un compte, sous un nombre. Le même tant que vit ce Royaume, et qui ne dit rien à qui ne connaît pas son secret : le relais
    /// peut comparer deux comptes sans apprendre lesquels. Aucun jeu ne reçoit ces nombres : ils diraient quels personnages vont
    /// ensemble.
    pub fn number(&self, account: &str) -> u64 {
        let mut out = [0; 8];
        out.copy_from_slice(&hmac::sign(&self.veil, account.as_bytes()).as_ref()[..8]);
        u64::from_le_bytes(out)
    }

    pub(crate) fn person_or_new(&mut self, who: &str, name: &str) -> &mut Person {
        if !self.people.contains_key(who) {
            let person = Person {
                account: String::new(),
                number: 0,
                who: who.to_owned(),
                name: name.to_owned(),
                client: None,
                seen: self.now,
                epoch: 0,
                seat: Seat::Out,
                due: 0,
                state: vec![],
                state_epoch: 0,
                parked: None,
                region: self.rules.start,
                run: None,
                zone: String::new(),
                pvp_at: None,
                last: None,
                eager: false,
                tries: 0,
                party: None,
                guild: String::new(),
                tied: false,
                party_open: 0,
                guild_open: 0,
                muted: BTreeSet::new(),
                blocked: BTreeSet::new(),
                voice: Singer::default(),
                in_flight: 0,
                buckets: self.buckets(),
                heard: VecDeque::new(),
            };
            self.people.insert(who.to_owned(), person);
        }
        // La personne vient d'être ajoutée si elle manquait.
        #[allow(clippy::expect_used)]
        self.people.get_mut(who).expect("personne présente")
    }

    fn client_up(&mut self, link: Link, passport: Passport) {
        let Passport { account, who, name } = passport;
        let known = self.people.get(&who).map(|p| p.account.clone()).unwrap_or_default();
        if !known.is_empty() && known != account {
            self.signal(&who, "passeport", "personnage présenté par un autre compte");
            self.send(link, &ClientDown::Closed { why: End::Passport, text: "Ce personnage appartient à un autre compte.".into() }, false);
            self.out.push(Action::Close { link });
            return;
        }
        if self.is_barred(&who) {
            self.send(link, &ClientDown::Closed { why: End::Expelled, text: EXPELLED.into() }, false);
            self.out.push(Action::Close { link });
            return;
        }
        if let Some(old) = self.people.get(&who).and_then(|p| p.client) {
            self.send(old, &ClientDown::Closed { why: End::Elsewhere, text: "Ce personnage vient de se connecter ailleurs.".into() }, false);
            self.cut(old);
        }
        let (now, number) = (self.now, self.number(&account));
        let p = self.person_or_new(&who, &name);
        (p.account, p.number) = (account, number);
        p.client = Some(link);
        p.seen = now;
        let old_name = std::mem::replace(&mut p.name, name.clone());
        self.names.remove(&old_name.to_lowercase());
        self.names.insert(name.to_lowercase(), who.clone());
        self.links.insert(link, Peer::Client(who.clone()));
        self.arm(self.rules.times.silence, Timer::Silence { link });
        self.send(link, &ClientDown::Welcome { server_ms: now, opened_ms: self.opened, who: who.clone(), name }, false);
        if let Some(ledger) = self.ledger {
            self.tell_online(ledger, &who);
        }
        if let Some(scene) = self.people.get(&who).and_then(|p| p.seat.here()) {
            self.tell_placed(&who, scene);
        }
        self.party_changed_for(&who);
    }

    /// La personne sort tout de suite, mais son dossier et ses derniers gains sont enregistrés : une erreur se répare. La porte
    /// se ferme aussi à quelqu'un que nous n'avons pas encore vu.
    fn expel(&mut self, who: &str, until: Ms) {
        let now = self.now;
        self.barred.retain(|w, end| *end > now && w != who);
        if until > now {
            self.barred.insert(who.to_owned(), until);
        }
        self.out.push(Action::Barred { rows: self.barred.iter().map(|(w, end)| (w.clone(), *end)).collect() });
        if until <= now {
            return;
        }
        if let Some(link) = self.people.get(who).and_then(|p| p.client) {
            self.send(link, &ClientDown::Closed { why: End::Expelled, text: EXPELLED.into() }, false);
            self.cut(link);
        }
        self.release_now(who);
    }
    fn is_barred(&self, who: &str) -> bool {
        self.barred.get(who).is_some_and(|until| *until > self.now)
    }
    pub(crate) fn all_barred(&self) -> Vec<String> {
        self.barred.keys().filter(|w| self.is_barred(w)).cloned().collect()
    }
    /// Prie la zone de rendre une personne à qui la porte est fermée, même au milieu d'un combat.
    pub(crate) fn release_now(&mut self, who: &str) {
        let Some(p) = self.people.get(who).filter(|_| self.is_barred(who)) else { return };
        let epoch = p.epoch;
        let Some(zone) = p.seat.scene().and_then(|s| self.scenes.get(&s)).map(|s| s.zone.clone()) else { return };
        if matches!(p.seat, Seat::Coming { sure: false, again: false, .. }) {
            self.to_zone(&zone, &ZoneDown::Drop { who: who.to_owned(), epoch }); // aucun ticket n'est sorti : il n'y a rien à rendre
            self.unseat(who);
            self.tell_place(who);
        } else {
            self.to_zone(&zone, &ZoneDown::Release { who: who.to_owned(), epoch, now: true });
        }
    }

    fn from_client(&mut self, who: &str, link: Link, msg: ClientUp) {
        let class = match &msg {
            ClientUp::Hello { .. } | ClientUp::Leave => None,
            ClientUp::Enter => Some(Class::Enter),
            ClientUp::Join => Some(Class::Join),
            ClientUp::Act { .. } => Some(Class::Act),
            ClientUp::Ask { .. } => Some(Class::Ask),
            ClientUp::Say { channel: Channel::Trade, .. } => Some(Class::Trade),
            ClientUp::Say { .. } => Some(Class::Say),
            ClientUp::Party { .. } => Some(Class::Party),
            ClientUp::Report { .. } => Some(Class::Report),
            ClientUp::Ping { .. } => Some(Class::Ping),
            ClientUp::Voice { .. } => Some(Class::Voice),
        };
        if let Some(p) = self.people.get_mut(who) {
            p.seen = self.now;
        }
        if class.is_some_and(|class| !self.admit(who, link, class, &msg)) {
            return;
        }
        match msg {
            ClientUp::Hello { .. } => {}
            ClientUp::Enter => self.enter(who),
            ClientUp::Join => self.join(who),
            ClientUp::Leave => {
                self.send(link, &ClientDown::Closed { why: End::Bye, text: "À bientôt.".into() }, false);
                self.cut(link);
            }
            ClientUp::Act { key, command, args } => self.act(who, key, command, args),
            ClientUp::Ask { n, view, args } => self.view(who, n, view, args),
            ClientUp::Say { channel, to, text } => self.say(who, channel, &to, &text),
            ClientUp::Party { act, who: other } => self.party(who, act, &other),
            ClientUp::Report { who: other, blame, text } => self.report(who, &other, blame, &text),
            ClientUp::Ping { t } => self.send(link, &ClientDown::Pong { t, server_ms: self.now }, false),
            ClientUp::Voice { .. } => {} // la coquille vérifie le permis et envoie `Event::Permit`
        }
    }

    /// Vrai si cette demande tient dans le débit permis. Sinon, y répond, et coupe qui insiste.
    fn admit(&mut self, who: &str, link: Link, class: Class, msg: &ClientUp) -> bool {
        let Err(wait) = self.allow(who, class) else { return true };
        self.tally.refused += 1;
        if self.allow(who, Class::Strike).is_err() {
            self.signal(who, "débit", format!("{} demandes refusées en une minute", self.rules.strikes));
            self.send(link, &ClientDown::Closed { why: End::Flood, text: "Trop de demandes à la fois.".into() }, false);
            self.cut(link);
            return false;
        }
        // Une réponse par demande refusée, sinon l'interface attendrait pour rien. Une demande au grand livre a pu être
        // faite avant une coupure : pour elle, « renvoie », jamais « refusé ».
        let why = format!("Doucement : réessaie dans {wait} s.");
        match msg {
            ClientUp::Act { key, .. } => self.again(who, key.clone(), wait * 1000),
            ClientUp::Ask { n, .. } => self.tell(who, &ClientDown::Answer { n: *n, ok: false, result: Value::Null, why }),
            _ => self.tell(who, &ClientDown::Refused { what: msg.name().into(), why }),
        }
        false
    }

    pub(crate) fn down(&mut self, link: Link) {
        match self.links.remove(&link) {
            Some(Peer::Client(who)) => {
                if let Some(p) = self.people.get_mut(&who).filter(|p| p.client == Some(link)) {
                    p.client = None;
                    p.eager = false;
                    p.voice.hang_up(); // la prochaine connexion remontrera son permis
                    let queued = if let Seat::Queued { region, .. } = p.seat { Some(region) } else { None };
                    if let Some(region) = queued {
                        p.seat = Seat::Out;
                        self.queues[region].retain(|w| *w != who);
                    }
                    self.arm(self.rules.absent, Timer::Absent { who: who.clone() });
                    self.retune(&who);
                    self.party_changed_for(&who);
                }
            }
            Some(Peer::Zone(id)) => self.zone_down(&id, link),
            Some(Peer::Ledger) => self.ledger_down(link),
            Some(Peer::Voice) => self.relay_down(link),
            None => {}
        }
    }

    fn silence(&mut self, link: Link) {
        let (seen, limit) = match self.links.get(&link) {
            Some(Peer::Client(who)) => (self.people.get(who).map_or(0, |p| p.seen), self.rules.times.silence),
            Some(Peer::Zone(id)) => (self.zones.get(id).map_or(0, |z| if z.ready { z.beat_at } else { z.up_at }), self.rules.times.zone_silence),
            Some(Peer::Voice) => (self.relay_seen(link), self.rules.times.zone_silence),
            _ => return,
        };
        if self.now < seen + limit {
            self.timers.insert((seen + limit, Timer::Silence { link }));
            return;
        }
        match self.links.get(&link).cloned() {
            Some(Peer::Zone(id)) => {
                self.tally.resets += 1;
                if let Some(z) = self.zones.get_mut(&id).filter(|z| !z.ready) {
                    z.mute = z.mute.saturating_add(1);
                }
            }
            Some(Peer::Voice) => self.tally.resets += 1,
            _ => self.send(link, &ClientDown::Closed { why: End::Silent, text: "Plus de nouvelles de ton jeu.".into() }, false),
        }
        self.cut(link);
    }

    /// Tous les serveurs de zone attendus ont parlé, ou leur délai est passé : on ouvre les portes.
    pub(crate) fn wake(&mut self) {
        if !self.awaited.is_empty() {
            return;
        }
        if std::mem::take(&mut self.asleep) {
            for who in self.people.values().filter(|p| p.seat.here().is_some()).map(|p| p.who.clone()).collect::<Vec<_>>() {
                self.tell_place(&who);
            }
            self.air();
        }
        self.scale();
        let eager: Vec<String> = self.people.values().filter(|p| p.eager && p.client.is_some()).map(|p| p.who.clone()).collect();
        for who in eager {
            self.seat_eager(&who);
        }
    }
}
