//! État du Royaume, événements reçus et actions rendues.
use crate::{
    Link, Ms, SceneId,
    account::Account,
    dice::Dice,
    knock::{Disk, Knock, Suitor},
    rules::{RegionId, Rules},
    seal::{Deed, Seal},
    voice::{Permit, Relay, Singer},
};
use aelyra_wire::*;
use aws_lc_rs::hmac;
use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    sync::Arc,
};

/// Au-delà, ce n'est plus un battement manqué : la machine s'est arrêtée, puis est repartie.
const PAUSE: Ms = 2000;
/// Le temps de lire ce qui s'est accumulé pendant un tel arrêt, avant de croire que quelqu'un se tait.
const DEAF: Ms = 5000;
/// Un même avertissement ne remplit pas le journal.
const HUSH: Ms = 60_000;
/// La fiche de quelqu'un, quand le grand livre l'a dite : rien ne la remplace, sauf lui.
pub(crate) const SAID: u64 = u64::MAX;

#[derive(Clone, Debug)]
pub enum Event {
    /// Un compte dont le passeport est valide.
    Client {
        link: Link,
        account: String,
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
    /// Un jeu demande la voix. `None` : la coquille n'a pas reconnu son permis.
    Permit {
        link: Link,
        permit: Option<Permit>,
    },
    Down {
        link: Link,
    },
    /// L'écriture `n`, demandée par `Action::Zones` ou `Action::Ledger`, est sur le disque avec toutes celles d'avant.
    Written {
        n: u64,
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
    /// Décision d'une personne de l'équipe : fermer la porte à un personnage, ou à « @compte », jusqu'à cette heure.
    Expel {
        who: String,
        until: Ms,
    },
    /// Décision de l'équipe que seul le grand livre peut prendre. Sa réponse vient par `Action::Ordered`, avec le même `ask`.
    Order {
        ask: u64,
        command: String,
        args: Vec<Value>,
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
    /// Serveurs à attendre si nous tombions maintenant, avec leur naissance, puis naissance du grand livre écouté. Un nouveau
    /// venu n'est accepté qu'une fois son nom sur le disque : la coquille le dit par `Event::Written`.
    Zones {
        n: u64,
        rows: Vec<(String, u64)>,
    },
    Ledger {
        n: u64,
        boot: u64,
    },
    /// Personnages à qui l'équipe ferme la porte, et jusqu'à quand. La liste entière, à noter : un redémarrage n'annule rien.
    Barred {
        rows: Vec<(String, Ms)>,
    },
    Ordered {
        ask: u64,
        ok: bool,
        why: String,
    },
}

/// Ce qui ouvre la porte d'une zone. Le ticket voyage en clair, la clé jamais.
#[derive(Clone, Debug, PartialEq)]
pub struct Pass {
    pub ticket: [u8; 16],
    pub key: [u8; 32],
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
    /// `again` : le même séjour, pour une nouvelle connexion ; son corps y est déjà, ou peut y être. `pass` manque après un
    /// redémarrage : la zone connaît encore ce ticket, et nous l'avons oublié.
    Coming {
        scene: SceneId,
        pass: Option<Pass>,
        door: String,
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

/// Rang d'une copie de dossier : la place où elle fut écrite, puis son numéro dans cette place. La plus grande gagne.
pub type Version = (u64, u32);
pub fn version(d: &Dossier) -> Version {
    (d.epoch, d.rev)
}

#[derive(Clone, Debug)]
pub struct Person {
    pub who: String,
    /// Le compte tel que les zones le portent, puis en clair dès que quelqu'un nous l'a dit.
    pub owner: Deed,
    /// Ce compte encore, sous le nombre que lui donne cette vie du Royaume. Voir [`Realm::number`].
    pub number: u64,
    pub account: String,
    pub hero: Hero,
    /// D'où vient sa fiche : du grand livre (`SAID`), ou d'une zone, qui l'a reçue au début de ce séjour. La plus récente gagne.
    pub card: u64,
    /// Connexion du compte, quand ce personnage est celui qu'il joue.
    pub client: Option<Link>,
    pub seen: Ms,
    pub epoch: u64,
    pub seat: Seat,
    /// Échéance de la réponse attendue d'une zone pour cette place.
    pub(crate) due: Ms,
    /// Dernière copie connue du dossier tenu par la zone. C'est ici que se branchera la sauvegarde.
    pub dossier: Dossier,
    /// La meilleure copie gardée ailleurs que dans notre mémoire : zone, époque de la place, rang de la copie.
    pub parked: Option<(String, u64, Version)>,
    /// Région où reprendre, et expédition en cours.
    pub region: RegionId,
    pub run: Option<String>,
    pub zone: String,
    pub pvp_at: Option<Ms>,
    /// Voyage accordé par le grand livre : sa zone, et jusqu'à quand.
    pub refuge: Option<(String, Ms)>,
    /// Couche quittée récemment : on y retourne de préférence.
    pub last: Option<(SceneId, Ms)>,
    /// La personne attend une place : on la servira dès que possible.
    pub eager: bool,
    pub tries: u8,
    pub party: Option<u64>,
    /// Le grand livre a dit sa guilde et ses trêves, puis qui elle bloque.
    pub tied: bool,
    pub shut: bool,
    pub guild: String,
    pub party_open: Ms,
    pub guild_open: Ms,
    /// Comptes qu'elle n'entend plus, et comptes qu'elle a bloqués, sous leur nombre : changer de personnage n'y change rien.
    pub muted: BTreeSet<u64>,
    pub blocked: BTreeSet<u64>,
    pub voice: Singer,
    pub(crate) heard: VecDeque<(Ms, Arc<str>, Arc<str>)>,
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
    /// Relié : on peut lui confier du monde.
    pub ready: bool,
    pub address: String,
    pub port: u16,
    pub slots: usize,
    pub regions: BTreeSet<RegionId>,
    pub draining: bool,
    /// Il l'a dit lui-même : il s'arrête.
    pub stopping: bool,
    /// N'a pas su ouvrir ou répondre : on ne lui confie rien de neuf jusque-là.
    pub sulk_until: Ms,
    pub tick_us: u32,
    /// Heure de son dernier message, et du dernier battement auquel nous avons répondu : c'est de là que son bail peut courir
    /// au plus tard.
    pub beat_at: Ms,
    pub lease_at: Ms,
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
    /// Un compte.
    Client(String),
    /// Un serveur de zone qui n'a pas fini de se présenter, puis un serveur accepté.
    Knock,
    Zone(String),
    Ledger,
    Voice,
}

#[derive(Clone, Debug)]
pub(crate) enum Asker {
    Act { account: String, key: String },
    View { account: String, n: u32 },
    Pick { account: String, who: String },
    Fact { link: Link, n: u64, who: String, then: Then },
    Team { ask: u64 },
}
/// Ce qu'un fait enregistré change aussi ici.
#[derive(Clone, Debug, PartialEq)]
pub(crate) enum Then {
    Nothing,
    /// La personne a changé de zone.
    Moved(String),
    /// La règle l'emmène ailleurs, à son refuge ou devant une fusée ; la réponse dit dans quelle zone.
    Refuge,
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
    Idle {
        account: String,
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
    /// Hasard de cette vie, puis secret des titres, qui traverse les redémarrages.
    pub seed: [u8; 32],
    pub secret: [u8; 32],
    /// Serveurs de zone encore vivants au dernier arrêt, et leur naissance. On attend qu'ils parlent avant de placer qui que ce
    /// soit.
    pub awaited: Vec<(String, u64)>,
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
    pub(crate) seal: Seal,
    /// Ce qui change un compte en nombre. Ne sort jamais d'ici.
    veil: hmac::Key,
    pub(crate) links: BTreeMap<Link, Peer>,
    pub(crate) accounts: BTreeMap<String, Account>,
    pub(crate) knocks: BTreeMap<Link, Knock>,
    pub(crate) zones: BTreeMap<String, Zone>,
    pub(crate) scenes: BTreeMap<SceneId, Scene>,
    pub(crate) people: BTreeMap<String, Person>,
    /// Places rendues ou retirées dont la zone n'a pas fini d'enregistrer les faits : personne, zone, époque. Ces faits ont eu
    /// lieu : ils comptent, même si la personne joue déjà ailleurs. La zone finit chacune par `gone`.
    pub(crate) owing: BTreeSet<(String, String, u64)>,
    /// Nom affiché, en minuscules -> personnage ; compte -> ses personnages connus ; guilde -> personnes connues.
    pub(crate) names: BTreeMap<String, String>,
    pub(crate) owners: BTreeMap<Deed, BTreeSet<String>>,
    pub(crate) guilds: BTreeMap<String, BTreeSet<String>>,
    pub(crate) parties: BTreeMap<u64, Party>,
    pub(crate) runs: BTreeMap<String, Run>,
    pub(crate) queues: Vec<VecDeque<String>>,
    pub(crate) low_since: Vec<Option<Ms>>,
    /// Dernière personne priée de quitter un serveur qu'on vide.
    pub(crate) evicted: String,
    pub(crate) awaited: BTreeMap<String, u64>,
    asleep: bool,
    pub(crate) barred: BTreeMap<String, Ms>,
    pub(crate) outcasts: BTreeMap<Deed, Ms>,
    pub(crate) disk: Disk,
    pub(crate) ledger: Option<Link>,
    /// Naissance du dernier grand livre écouté, et heure à laquelle il s'est tu. Un plus ancien ne sera plus jamais écouté.
    pub(crate) ledger_boot: u64,
    pub(crate) ledger_gone: Ms,
    /// Dernier mot de chaque connexion de grand livre, acceptée ou non.
    pub(crate) books: BTreeMap<Link, Ms>,
    pub(crate) suitor: Option<Suitor>,
    pub(crate) asks: BTreeMap<u64, Asker>,
    pub(crate) world: BTreeMap<String, Value>,
    pub(crate) ears: BTreeMap<u32, (String, Arc<str>)>,
    pub(crate) relay: Relay,
    pub(crate) timers: BTreeSet<(Ms, Timer)>,
    pub(crate) out: Vec<Action>,
    /// Après un long arrêt, le silence des autres ne prouve rien jusqu'à cette heure.
    pub(crate) deaf_until: Ms,
    hushed: BTreeMap<String, Ms>,
    pub tally: Tally,
}

impl Realm {
    pub fn new(rules: Arc<Rules>, birth: Birth) -> Self {
        let regions = rules.regions.len();
        let awaited: BTreeMap<String, u64> = birth.awaited.into_iter().collect();
        let mut dice = Dice::new(&birth.seed);
        let mut realm = Self {
            now: birth.now,
            opened: birth.opened,
            // Les numéros repartent toujours au-dessus de ceux d'avant : une époque plus haute est une époque plus récente.
            count: (birth.now << 20).max(birth.ledger_boot),
            relay: Relay::new(dice.block()),
            veil: hmac::Key::new(hmac::HMAC_SHA256, &dice.block()),
            dice,
            seal: Seal::new(&birth.secret),
            links: BTreeMap::new(),
            accounts: BTreeMap::new(),
            knocks: BTreeMap::new(),
            zones: BTreeMap::new(),
            scenes: BTreeMap::new(),
            people: BTreeMap::new(),
            owing: BTreeSet::new(),
            names: BTreeMap::new(),
            owners: BTreeMap::new(),
            guilds: BTreeMap::new(),
            parties: BTreeMap::new(),
            runs: BTreeMap::new(),
            queues: vec![VecDeque::new(); regions],
            low_since: vec![None; regions],
            evicted: String::new(),
            disk: Disk::new(&awaited, birth.ledger_boot),
            awaited,
            asleep: true,
            barred: birth.barred.into_iter().collect(),
            outcasts: BTreeMap::new(),
            ledger: None,
            ledger_boot: birth.ledger_boot,
            ledger_gone: birth.now,
            books: BTreeMap::new(),
            suitor: None,
            asks: BTreeMap::new(),
            world: BTreeMap::new(),
            ears: BTreeMap::new(),
            timers: BTreeSet::new(),
            out: vec![],
            deaf_until: 0,
            hushed: BTreeMap::new(),
            tally: Tally::default(),
            rules,
        };
        realm.outcasts = realm.outcast();
        let lease = realm.rules.times.lease.max(birth.lease) + realm.rules.times.lease_margin;
        for zone in realm.awaited.keys().cloned().collect::<Vec<_>>() {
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
        let now = self.now.max(now); // l'heure ne recule jamais, même si l'horloge de la machine est remise à l'heure
        if now > self.now + PAUSE {
            self.deaf_until = now + DEAF;
        }
        self.now = now;
        self.ring();
        match event {
            Event::Client { link, account } => self.client_up(link, account),
            Event::Zone { link, id } => self.zone_up(link, id),
            Event::Ledger { link } => self.ledger_up(link),
            Event::Voice { link } => self.relay_up(link),
            Event::FromClient { link, msg } => {
                if let Some(Peer::Client(account)) = self.links.get(&link).cloned() {
                    self.from_client(&account, link, msg);
                }
            }
            Event::FromZone { link, msg } => match self.links.get(&link).cloned() {
                Some(Peer::Zone(id)) => self.from_zone(&id, link, msg),
                Some(Peer::Knock) => self.knocking(link, msg),
                _ => {}
            },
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
                if let Some(Peer::Client(account)) = self.links.get(&link).cloned() {
                    self.show_permit(&account, link, permit);
                }
            }
            Event::Down { link } => self.down(link),
            Event::Written { n } => self.written(n),
            Event::Drain { zone, on } => self.drain(&zone, on),
            Event::Announce { text } => self.cry(&ClientDown::Notice { kind: Tone::Info, text: clip(&text, 400) }, false),
            Event::Expel { who, until } => self.expel(&who, until),
            Event::Order { ask, command, args } => self.order(ask, command, args),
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
            let Some(timer) = self.patient(timer) else { continue };
            match timer {
                Timer::Answer { who, epoch } => self.no_answer(&who, epoch),
                Timer::Silence { link } => self.silence(link),
                Timer::Lease { zone, boot } => self.lease_over(&zone, boot),
                Timer::Awaited { zone } => {
                    // Accepté entre-temps, il n'est plus attendu. Sinon son bail est fini, même s'il est sur le pas de la porte.
                    if self.awaited.remove(&zone).is_some() {
                        self.tell_zones();
                        self.wake();
                    }
                }
                Timer::Open { scene } => self.open_failed(scene),
                Timer::Ask { n } => self.ask_late(n),
                Timer::Invite { party, who } => self.invite_over(party, &who),
                Timer::Absent { who } => self.absent(&who),
                Timer::Idle { account } => self.idle(&account),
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
                    // Celui qui attend le disque aussi : ne rien lui dire le ferait taire, et passer pour mort.
                    let books = self.ledger.into_iter().chain(self.suitor.as_ref().map(|s| s.link)).collect();
                    self.fan(books, &LedgerDown::Clock { server_ms: self.now }, false);
                    self.arm(1000, Timer::Clock);
                }
            }
        }
    }

    /// Nous sortons d'un long arrêt : des réponses arrivées à temps attendent encore d'être lues. Un bail, lui, court aussi chez
    /// la zone, et ne se prolonge jamais.
    fn patient(&mut self, timer: Timer) -> Option<Timer> {
        let until = self.deaf_until;
        if self.now >= until {
            return Some(timer);
        }
        match &timer {
            Timer::Answer { who, epoch } => {
                if let Some(p) = self.people.get_mut(who).filter(|p| p.epoch == *epoch) {
                    p.due = p.due.max(until);
                }
            }
            Timer::Open { scene } => {
                if let Some(s) = self.scenes.get_mut(scene) {
                    s.due = s.due.max(until);
                }
            }
            Timer::Silence { .. } | Timer::Ask { .. } => {}
            _ => return Some(timer),
        }
        self.timers.insert((until, timer));
        None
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
    /// À tous les jeux connectés.
    pub(crate) fn cry(&mut self, msg: &ClientDown, soft: bool) {
        let to = self.links.iter().filter(|(_, p)| matches!(p, Peer::Client(_))).map(|(l, _)| *l).collect();
        self.fan(to, msg, soft);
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
    /// Comme `signal`, au plus une fois par minute pour une même cause.
    pub(crate) fn signal_once(&mut self, cause: &str, kind: &'static str, detail: impl Into<String>) {
        let now = self.now;
        self.hushed.retain(|_, until| *until > now);
        if !self.hushed.contains_key(cause) {
            self.hushed.insert(cause.to_owned(), now + HUSH);
            self.signal("", kind, detail);
        }
    }
    /// Coupe un lien. Ce qui suivra de sa part sera ignoré, même si la coquille ne l'a pas encore fermé.
    pub(crate) fn cut(&mut self, link: Link) {
        self.out.push(Action::Close { link });
        self.down(link);
    }

    // -- personnes ------------------------------------------------------------------
    /// Un compte, sous un nombre. Le même tant que vit ce Royaume, et qui ne dit rien à qui ne connaît pas son secret : le relais
    /// peut comparer deux comptes sans apprendre lesquels. Aucun jeu ne reçoit ces nombres : ils diraient quels personnages vont
    /// ensemble.
    pub fn number(&self, owner: &Deed) -> u64 {
        let mut out = [0; 8];
        out.copy_from_slice(&hmac::sign(&self.veil, owner).as_ref()[..8]);
        u64::from_le_bytes(out)
    }
    /// Le même, pour un compte dont nous savons le nom.
    pub fn number_of(&self, account: &str) -> u64 {
        self.number(&self.seal.owner(account))
    }
    pub(crate) fn person_or_new(&mut self, who: &str, owner: Deed) -> &mut Person {
        if !self.people.contains_key(who) {
            let person = Person {
                who: who.to_owned(),
                owner,
                number: self.number(&owner),
                account: String::new(),
                hero: Hero::default(),
                card: 0,
                client: None,
                seen: self.now,
                epoch: 0,
                seat: Seat::Out,
                due: 0,
                dossier: Dossier::default(),
                parked: None,
                region: self.rules.start,
                run: None,
                zone: String::new(),
                pvp_at: None,
                refuge: None,
                last: None,
                eager: false,
                tries: 0,
                party: None,
                tied: false,
                shut: false,
                guild: String::new(),
                party_open: 0,
                guild_open: 0,
                muted: BTreeSet::new(),
                blocked: BTreeSet::new(),
                voice: Singer::default(),
                heard: VecDeque::new(),
            };
            self.people.insert(who.to_owned(), person);
            self.owners.entry(owner).or_default().insert(who.to_owned());
        }
        // La personne vient d'être ajoutée si elle manquait.
        #[allow(clippy::expect_used)]
        self.people.get_mut(who).expect("personne présente")
    }
    /// Sa fiche : nom, corps, école, voie, apparence.
    pub(crate) fn set_hero(&mut self, who: &str, hero: Hero) {
        let Some(p) = self.people.get_mut(who) else { return };
        let old = std::mem::replace(&mut p.hero, hero);
        let (old, new) = (old.name.to_lowercase(), p.hero.name.to_lowercase());
        // Un nom libéré a pu être repris : il n'est plus à elle.
        if old != new && self.names.get(&old).is_some_and(|w| w == who) {
            self.names.remove(&old);
        }
        if !new.is_empty() {
            self.names.insert(new, who.to_owned());
        }
    }
    /// Ce personnage n'existe plus : rien ne doit rester de lui, pas même un corps.
    pub(crate) fn erase(&mut self, who: &str) {
        let Some(p) = self.people.get(who) else { return };
        let (epoch, account, zone) = (p.epoch, p.account.clone(), p.seat.scene().and_then(|s| self.scenes.get(&s)).map(|s| s.zone.clone()));
        if let Some(zone) = zone {
            self.to_zone(&zone, &ZoneDown::Drop { who: who.to_owned(), epoch });
        }
        self.unseat(who);
        self.leave_party(who);
        self.join_guild(who, "");
        self.forget_voice(who);
        if let Some(a) = self.accounts.get_mut(&account).filter(|a| a.who.as_deref() == Some(who)) {
            a.who = None;
            self.tell_account(&account, &ClientDown::Wait { why: Delay::Outside, place: 0 });
        }
        let Some(p) = self.people.remove(who) else { return };
        let name = p.hero.name.to_lowercase();
        if self.names.get(&name).is_some_and(|w| w == who) {
            self.names.remove(&name);
        }
        if let Some(all) = self.owners.get_mut(&p.owner) {
            all.remove(who);
            if all.is_empty() {
                self.owners.remove(&p.owner);
            }
        }
        self.owing.retain(|(w, ..)| w != who);
    }

    pub(crate) fn down(&mut self, link: Link) {
        match self.links.remove(&link) {
            Some(Peer::Client(account)) => self.client_down(&account, link),
            Some(Peer::Knock) => self.knock_down(link),
            Some(Peer::Zone(id)) => self.zone_down(&id, link),
            Some(Peer::Ledger) => self.ledger_down(link),
            Some(Peer::Voice) => self.relay_down(link),
            None => {}
        }
    }

    fn silence(&mut self, link: Link) {
        let (client, service) = (self.rules.times.silence, self.rules.times.zone_silence);
        let (seen, limit) = match self.links.get(&link) {
            Some(Peer::Client(account)) => (self.accounts.get(account).map_or(0, |a| a.seen), client),
            Some(Peer::Knock) => (self.knocks.get(&link).map_or(0, |k| k.seen), service),
            Some(Peer::Zone(id)) => (self.zones.get(id).map_or(0, |z| z.beat_at), service),
            Some(Peer::Ledger) => (self.books.get(&link).copied().unwrap_or(0), service),
            Some(Peer::Voice) => (self.relay_seen(link), service),
            None => return,
        };
        if self.now < seen + limit {
            self.timers.insert((seen + limit, Timer::Silence { link }));
            return;
        }
        match self.links.get(&link) {
            Some(Peer::Client(_)) => self.send(link, &ClientDown::Closed { why: End::Silent, text: "Plus de nouvelles de ton jeu.".into() }, false),
            _ => self.tally.resets += 1,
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
                self.tell_place(&who, false);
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
