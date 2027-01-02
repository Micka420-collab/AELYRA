//! Un service qui se présente : serveur de zone, puis grand livre.
//!
//! Connaître la clé ne suffit pas pour prendre une place. Tant qu'un nouveau venu n'a pas tout dit, rien de ce que nous
//! croyons ne change ; et s'il porte le nom d'un serveur qui vit peut-être encore, il attend. Deux serveurs du même nom, ce
//! serait deux corps par personne. Deux grands livres, ce serait deux banques.
//!
//! Un nouveau venu n'attend pas s'il prouve que l'ancien est mort : les deux ont tenu le même verrou, l'un après l'autre.
use crate::{Link, Ms, realm::*, rules::RegionId, seal::Seal};
use aelyra_wire::*;
use std::collections::{BTreeMap, BTreeSet};

/// Ce qu'une zone peut dire tenir, au plus. Bien plus que ce qu'un seul processus fera jamais vivre.
const PEOPLE: usize = 4096;
/// Messages gardés pour un nouveau venu pendant que le disque note son nom.
const LATER: usize = 4096;
/// Présentations en cours sous un même nom. La plus ancienne cède.
const DOORSTEP: usize = 4;
/// Scènes d'un serveur : la borne de la liste qu'il envoie.
pub(crate) const SLOTS: u8 = 64;

/// Un serveur de zone sur le pas de la porte.
#[derive(Clone, Debug)]
pub(crate) struct Knock {
    pub id: String,
    /// Dernier progrès de sa présentation.
    pub seen: Ms,
    card: Option<Card>,
    rows: Vec<PersonRow>,
    /// Son dernier battement : y répondre renouvelle son bail, ce qui n'arrive qu'une fois accepté.
    beat: Option<(u32, u32)>,
    /// Tout est dit, il ne manque que le disque.
    pub waits: bool,
    later: Vec<ZoneUp>,
}
#[derive(Clone, Debug)]
struct Card {
    boot: u64,
    past: Vec<u64>,
    address: String,
    port: u16,
    slots: u8,
    regions: Vec<String>,
    scenes: Vec<SceneRow>,
    people: usize,
}

/// Un grand livre accepté, dont le disque n'a pas encore noté la naissance.
#[derive(Clone, Debug)]
pub(crate) struct Suitor {
    pub link: Link,
    boot: u64,
    later: Vec<LedgerUp>,
}

/// Ce que le disque doit savoir pour qu'un prochain Royaume attende les bonnes personnes : chaque ligne avec le numéro de
/// l'écriture qui l'a apportée. `done` : la dernière écriture faite, avec toutes celles d'avant.
#[derive(Clone, Debug, Default)]
pub(crate) struct Disk {
    n: u64,
    done: u64,
    zones: BTreeMap<String, (u64, u64)>,
    ledger: (u64, u64),
}
impl Disk {
    pub fn new(zones: &BTreeMap<String, u64>, ledger: u64) -> Self {
        Self { n: 0, done: 0, zones: zones.iter().map(|(id, boot)| (id.clone(), (*boot, 0))).collect(), ledger: (ledger, 0) }
    }
    fn has_zone(&self, id: &str, boot: u64) -> bool {
        self.zones.get(id).is_some_and(|(b, n)| *b == boot && *n <= self.done)
    }
    fn has_ledger(&self, boot: u64) -> bool {
        self.ledger.0 == boot && self.ledger.1 <= self.done
    }
}

impl Realm {
    // -- serveurs de zone ------------------------------------------------------------------
    pub(crate) fn zone_up(&mut self, link: Link, id: String) {
        let same: Vec<Link> = self.knocks.iter().filter(|(_, k)| k.id == id).map(|(l, _)| *l).collect();
        if same.len() >= DOORSTEP {
            self.cut(same[0]);
        }
        let now = self.now;
        self.links.insert(link, Peer::Knock);
        self.knocks.insert(link, Knock { id, seen: now, card: None, rows: vec![], beat: None, waits: false, later: vec![] });
        self.send(link, &ZoneDown::Hello { contract: CONTRACT, server_ms: now, opened_ms: self.opened, pace: self.rules.times.pace() }, false);
        self.arm(self.rules.times.zone_silence, Timer::Silence { link });
    }
    /// Il est parti avant d'être accepté.
    pub(crate) fn knock_down(&mut self, link: Link) {
        if self.knocks.remove(&link).is_some_and(|k| k.waits) {
            self.tell_zones();
        }
    }

    pub(crate) fn knocking(&mut self, link: Link, msg: ZoneUp) {
        let now = self.now;
        let Some(k) = self.knocks.get_mut(&link) else { return };
        if k.waits {
            k.seen = now; // il a tout dit : c'est nous qui le faisons attendre
        }
        let why = match msg {
            ZoneUp::Beat { n, tick_p95_us, .. } => {
                k.beat = Some((n, tick_p95_us));
                ""
            }
            ZoneUp::Here { contract, .. } if contract != CONTRACT => "parle une autre version",
            ZoneUp::Here { boot: 0, .. } => "n’a pas de naissance",
            ZoneUp::Here { .. } if k.card.is_some() => "se présente deux fois",
            ZoneUp::Here { people, .. } if people as usize > PEOPLE => "dit tenir trop de monde",
            ZoneUp::Here { contract: _, boot, past, address, port, slots, regions, scenes, people } => {
                k.seen = now;
                k.card = Some(Card { boot, past, address, port, slots, regions, scenes, people: people as usize });
                ""
            }
            ZoneUp::People { rows } if !k.waits => match k.card.as_ref().map(|c| c.people) {
                Some(all) if !rows.is_empty() && k.rows.len() + rows.len() <= all => {
                    k.seen = now;
                    k.rows.extend(rows);
                    ""
                }
                _ => "compte mal ceux qu’il tient",
            },
            msg if k.waits && k.later.len() < LATER => {
                k.later.push(msg);
                ""
            }
            _ if k.waits => "parle trop avant d’être accepté",
            _ => "", // il n'a pas encore dit ce qu'il tient : rien d'autre n'a de sens
        };
        let (id, ready) = (k.id.clone(), !k.waits && k.card.as_ref().is_some_and(|c| c.people == k.rows.len()));
        if !why.is_empty() {
            self.signal("", "zone", format!("{id} {why}"));
            self.cut(link);
        } else if ready {
            self.presented(link);
        }
    }

    /// Ce nom est-il déjà pris par un autre processus, dont la mort n'est pas prouvée ?
    fn taken(&self, link: Link, id: &str, boot: u64, past: &[u64]) -> bool {
        let held = self.zones.get(id).map(|z| z.boot).or_else(|| self.awaited.get(id).copied());
        let waiting = self.knocks.iter().filter(|(l, k)| **l != link && k.id == id && k.waits).filter_map(|(_, k)| Some(k.card.as_ref()?.boot));
        held.into_iter().chain(waiting).any(|b| b != boot && !past.contains(&b))
    }

    /// Sa présentation est entière : on l'accepte, on le fait attendre, ou on le renvoie.
    fn presented(&mut self, link: Link) {
        let Some((id, boot, past)) = self.knocks.get(&link).and_then(|k| k.card.as_ref().map(|c| (k.id.clone(), c.boot, c.past.clone()))) else { return };
        if self.taken(link, &id, boot, &past) {
            self.signal_once(&id, "zone", format!("deux serveurs se nomment {id} : le second attend que le premier ait fini"));
            self.send(link, &ZoneDown::Away { why: "Un autre serveur porte ce nom, et il vit peut-être encore.".into() }, false);
            self.cut(link);
            return;
        }
        // On ne lui confie personne avant que le disque sache qu'il faut l'attendre : nous pouvons mourir à la ligne suivante.
        if let Some(k) = self.knocks.get_mut(&link) {
            k.waits = true;
        }
        self.tell_zones();
        if self.disk.has_zone(&id, boot) {
            self.welcome(link);
        }
    }

    pub(crate) fn written(&mut self, n: u64) {
        self.disk.done = self.disk.done.max(n.min(self.disk.n));
        let ready = |k: &Knock| k.waits && k.card.as_ref().is_some_and(|c| self.disk.has_zone(&k.id, c.boot));
        for link in self.knocks.iter().filter(|(_, k)| ready(k)).map(|(l, _)| *l).collect::<Vec<_>>() {
            self.welcome(link);
        }
        if self.suitor.as_ref().is_some_and(|s| self.disk.has_ledger(s.boot))
            && let Some(s) = self.suitor.take()
        {
            self.adopt_ledger(s.link, s.boot);
            for msg in s.later {
                self.from_ledger(s.link, msg);
            }
        }
    }

    fn welcome(&mut self, link: Link) {
        let Some(Knock { id, card: Some(card), rows, beat, later, .. }) = self.knocks.remove(&link) else { return };
        let now = self.now;
        if let Some(old) = self.zones.get(&id).and_then(|z| z.link) {
            self.cut(old);
        }
        if self.zones.get(&id).is_some_and(|z| z.boot != card.boot) {
            self.bury(&id); // même nom, et l'ancien processus est mort : inutile d'attendre son bail
            self.zones.remove(&id);
        }
        let all: BTreeSet<RegionId> =
            if card.regions.is_empty() { (0..self.rules.regions.len()).collect() } else { card.regions.iter().filter_map(|r| self.rules.region(r)).collect() };
        let old = self.zones.remove(&id);
        let zone = Zone {
            id: id.clone(),
            link: Some(link),
            boot: card.boot,
            ready: true,
            address: card.address,
            port: card.port,
            slots: card.slots.min(SLOTS) as usize,
            regions: all,
            draining: old.as_ref().is_some_and(|z| z.draining),
            stopping: false,
            sulk_until: old.as_ref().map_or(0, |z| z.sulk_until),
            tick_us: beat.map_or(0, |(_, tick)| tick),
            beat_at: now,
            lease_at: now,
        };
        self.zones.insert(id.clone(), zone);
        self.links.insert(link, Peer::Zone(id.clone()));
        // Son bail d'abord : rien de ce qui suit ne doit faire naître un corps sous un bail fini.
        if let Some((n, _)) = beat {
            self.send(link, &ZoneDown::Beat { n, server_ms: now }, false);
        }
        self.zone_here(&id, card.scenes, rows);
        for msg in later {
            self.from_zone(&id, link, msg);
        }
    }

    /// Serveurs dont il faudrait attendre des nouvelles si le Royaume tombait maintenant. Ceux que l'on attend encore en font
    /// partie : deux redémarrages rapprochés ne doivent pas faire oublier un serveur qui tient toujours du monde.
    pub(crate) fn tell_zones(&mut self) {
        let mut rows = self.awaited.clone();
        rows.extend(self.zones.values().map(|z| (z.id.clone(), z.boot)));
        rows.extend(self.knocks.values().filter(|k| k.waits).filter_map(|k| Some((k.id.clone(), k.card.as_ref()?.boot))));
        let disk = &mut self.disk;
        if rows.iter().map(|(id, boot)| (id, *boot)).eq(disk.zones.iter().map(|(id, (boot, _))| (id, *boot))) {
            return;
        }
        disk.n += 1;
        let old = std::mem::take(&mut disk.zones);
        disk.zones = rows.iter().map(|(id, boot)| (id.clone(), old.get(id).filter(|(b, _)| b == boot).copied().unwrap_or((*boot, disk.n)))).collect();
        self.out.push(Action::Zones { n: disk.n, rows: rows.into_iter().collect() });
    }

    // -- grand livre ------------------------------------------------------------------------
    pub(crate) fn ledger_up(&mut self, link: Link) {
        self.links.insert(link, Peer::Ledger);
        self.books.insert(link, self.now);
        let birth = self.next();
        self.send(link, &LedgerDown::Hello { contract: CONTRACT, server_ms: self.now, opened_ms: self.opened, birth }, false);
        self.arm(self.rules.times.zone_silence, Timer::Silence { link });
    }

    /// Pourquoi ce grand livre ne peut pas tenir la banque, ou rien.
    fn not_this_one(&self, link: Link, contract: u64, boot: u64, past: &[u64]) -> Option<&'static str> {
        let now = self.suitor.as_ref().filter(|s| s.link != link).map_or(self.ledger_boot, |s| s.boot);
        // Celui que nous écoutions s'est tu depuis tout un bail. Ce qu'il savait est perdu, mais la banque doit rouvrir, même avec
        // un plus ancien : il en sait toujours plus qu'un grand livre vide.
        let gone = self.ledger.is_none() && self.suitor.is_none() && self.now >= self.ledger_gone + self.rules.times.lease + self.rules.times.lease_margin;
        if contract != CONTRACT {
            Some("Le grand livre parle une autre version du contrat")
        } else if boot == 0 || boot > self.count {
            Some("Ce grand livre porte une naissance que le Royaume n’a pas donnée")
        } else if boot == now || boot == self.ledger_boot || now == 0 || gone || past.contains(&now) {
            None
        } else if boot < now {
            Some("Un grand livre plus récent tient déjà la banque")
        } else {
            Some("Un autre grand livre tient la banque, et il vit peut-être encore")
        }
    }

    pub(crate) fn ledger_here(&mut self, link: Link, contract: u64, boot: u64, past: Vec<u64>) {
        if let Some(why) = self.not_this_one(link, contract, boot, &past) {
            self.signal("", "grand livre", why);
            self.send(link, &LedgerDown::Away { why: why.into() }, false);
            self.cut(link);
            return;
        }
        if let Some(old) = self.suitor.take().map(|s| s.link).filter(|old| *old != link) {
            self.cut(old);
        }
        if self.disk.ledger.0 != boot {
            self.disk.n += 1;
            self.disk.ledger = (boot, self.disk.n);
            self.out.push(Action::Ledger { n: self.disk.n, boot });
        }
        if self.disk.has_ledger(boot) {
            self.adopt_ledger(link, boot);
        } else {
            self.suitor = Some(Suitor { link, boot, later: vec![] });
        }
    }
    /// Garde pour plus tard ce que dit un grand livre pas encore noté. Rend le message s'il n'y a pas à l'attendre.
    pub(crate) fn hold(&mut self, link: Link, msg: LedgerUp) -> Option<LedgerUp> {
        match self.suitor.as_mut().filter(|s| s.link == link) {
            Some(s) if s.later.len() < LATER => s.later.push(msg),
            Some(_) => self.cut(link),
            None => return Some(msg),
        }
        None
    }

    // -- titres -----------------------------------------------------------------------------
    /// Les lignes dont le titre est bon. Nos numéros doivent rester au-dessus de tous ceux déjà donnés, même si l'horloge de la
    /// machine a reculé entre deux démarrages : ces lignes-là le disent, et elles ne peuvent pas mentir.
    pub(crate) fn vouched(&mut self, zone: &str, scenes: Vec<SceneRow>, people: Vec<PersonRow>) -> (Vec<SceneRow>, Vec<PersonRow>) {
        let seal = self.seal.clone();
        let (scenes, odd): (Vec<_>, Vec<_>) = scenes.into_iter().partition(|s| Seal::same(&s.deed, &seal.scene(zone, s.scene, &s.region, &s.map, &s.run)));
        for s in &odd {
            self.to_zone(zone, &ZoneDown::Close { scene: s.scene });
        }
        let (people, strangers): (Vec<_>, Vec<_>) =
            people.into_iter().partition(|p| Seal::same(&p.deed, &seal.person(zone, &p.who, p.epoch, p.scene, &p.owner)) && p.dossier.epoch <= p.epoch);
        for p in &strangers {
            self.to_zone(zone, &ZoneDown::Drop { who: p.who.clone(), epoch: p.epoch });
        }
        if odd.len() + strangers.len() > 0 {
            self.signal("", "titre", format!("{zone} cite sans titre valable {} scènes et {} personnes", odd.len(), strangers.len()));
        }
        let last = scenes.iter().map(|s| s.scene).chain(people.iter().map(|p| p.epoch)).max().unwrap_or(0);
        self.count = self.count.max(last);
        (scenes, people)
    }
}
