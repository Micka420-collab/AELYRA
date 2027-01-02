//! Ce qui doit rester vrai à tout instant. Les essais le vérifient après chaque événement.
use crate::realm::*;
use std::collections::BTreeMap;

impl Realm {
    /// Rend la liste des règles violées, vide si tout va bien.
    pub fn audit(&self) -> Vec<String> {
        let mut bad = vec![];
        // Le message ne s'écrit que si la règle est violée : ce contrôle tourne après chaque événement simulé.
        macro_rules! check {
            ($ok:expr, $($why:tt)*) => {
                if !$ok {
                    bad.push(format!($($why)*));
                }
            };
        }
        // Une seule lecture des échéances et des demandes en cours : ce sont les plus longues listes.
        let (mut leases, mut asks, mut beats) = (vec![], BTreeMap::<&str, u32>::new(), 0);
        for (_, t) in &self.timers {
            match t {
                Timer::Lease { zone, .. } => leases.push(zone.as_str()),
                Timer::Scale | Timer::Clock => beats += 1,
                _ => {}
            }
        }
        for a in self.asks.values() {
            if let Asker::Act { account, .. } | Asker::View { account, .. } | Asker::Pick { account, .. } = a {
                *asks.entry(account).or_default() += 1;
            }
        }
        for p in self.people.values() {
            let who = &p.who;
            match &p.seat {
                Seat::Out => {}
                Seat::Queued { region, .. } => check!(self.queues[*region].iter().filter(|w| *w == who).count() == 1, "{who} attend sans être dans la file"),
                seat => {
                    let scene = seat.scene().and_then(|s| self.scenes.get(&s));
                    check!(scene.is_some_and(|s| s.people.contains(who)), "{who} est dans une scène qui l’ignore");
                    let ready = scene.and_then(|s| self.zones.get(&s.zone)).is_some_and(|z| z.ready);
                    let timer = (p.due, Timer::Answer { who: who.clone(), epoch: p.epoch });
                    check!(!ready || matches!(seat, Seat::Here { .. }) || self.timers.contains(&timer), "{who} passe sans échéance");
                }
            }
            if let Seat::Going { to: Some(to), .. } = &p.seat {
                check!(self.scenes.get(to).is_some_and(|s| s.booked.contains(who)), "{who} part sans place retenue");
            }
            if let Some(link) = p.client {
                let account = self.accounts.get(&p.account);
                check!(account.is_some_and(|a| a.link == Some(link) && a.who.as_ref() == Some(who)), "{who} croit avoir une connexion");
            }
            check!(self.owners.get(&p.owner).is_some_and(|all| all.contains(who)), "le compte de {who} l’ignore");
            if let Some(id) = p.party {
                check!(self.parties.get(&id).is_some_and(|x| x.members.contains(who)), "{who} est dans un groupe qui l’ignore");
            }
            check!(p.guild.is_empty() || self.guilds.get(&p.guild).is_some_and(|g| g.contains(who)), "{who} est dans une guilde qui l’ignore");
        }
        for (id, a) in &self.accounts {
            let asked = asks.get(id.as_str()).copied().unwrap_or(0);
            check!(asked == a.in_flight, "le compte {id} : {asked} demandes en cours, {} comptées", a.in_flight);
            if let Some(who) = &a.who {
                check!(self.people.get(who).is_some_and(|p| p.client == a.link && a.link.is_some()), "le compte {id} joue {who} qui l’ignore");
            }
        }
        for all in self.owners.values() {
            let inside = || all.iter().filter(|w| self.people.get(*w).is_some_and(|p| p.seat != Seat::Out));
            check!(inside().count() < 2, "un même compte a deux personnages dans le monde : {:?}", inside().collect::<Vec<_>>());
        }
        for (who, zone, epoch) in &self.owing {
            let same = self.people.get(who).is_some_and(|p| p.epoch == *epoch && p.seat.scene().and_then(|s| self.scenes.get(&s)).is_some_and(|s| s.zone == *zone));
            check!(!same, "{who} doit des faits sous la place qu’il occupe encore");
            check!(self.zones.contains_key(zone), "{who} doit des faits à un serveur inconnu, {zone}");
        }
        let mut layers = BTreeMap::new();
        for s in self.scenes.values() {
            let rules = &self.rules.regions[s.region];
            check!(self.zones.contains_key(&s.zone), "la scène {} n’a pas de serveur", s.id);
            check!(s.count() <= rules.hard, "{} {} : {} personnes pour {} places", rules.id, s.layer, s.count(), rules.hard);
            check!(layers.insert((s.region, s.layer), s.id).is_none(), "deux couches {} portent le numéro {}", rules.id, s.layer);
            for who in &s.people {
                check!(self.people.get(who).and_then(|p| p.seat.scene()) == Some(s.id), "{who} est compté dans une scène sans y être");
            }
            for who in &s.booked {
                check!(matches!(self.people.get(who).map(|p| &p.seat), Some(Seat::Going { to: Some(to), .. }) if *to == s.id), "place retenue pour {who} sans départ");
            }
            check!(s.run.is_empty() || s.draining || s.closing || self.runs.get(&s.run).is_some_and(|r| r.scene == Some(s.id)), "l’expédition {} ignore sa scène", s.run);
            check!(s.region != self.rules.instance || !s.run.is_empty(), "la salle {} n’est à aucune expédition", s.id);
            let ready = self.zones.get(&s.zone).is_some_and(|z| z.ready);
            check!(!ready || s.open && !s.closing || self.timers.contains(&(s.due, Timer::Open { scene: s.id })), "la scène {} s’ouvre ou se ferme sans échéance", s.id);
        }
        for (region, q) in self.queues.iter().enumerate() {
            for who in q {
                check!(matches!(self.people.get(who).map(|p| &p.seat), Some(Seat::Queued { region: r, .. }) if *r == region), "{who} est dans une file sans attendre");
            }
        }
        for (id, x) in &self.parties {
            check!(!x.members.is_empty() && x.members.contains(&x.leader), "le groupe {id} n’a personne pour le mener");
            check!(x.members.len() + x.invited.len() <= self.rules.party_max, "le groupe {id} est trop grand");
            for who in &x.members {
                check!(self.people.get(who).and_then(|p| p.party) == Some(*id), "{who} est compté dans un groupe sans y être");
            }
        }
        for (link, peer) in &self.links {
            let held = match peer {
                Peer::Client(account) => self.accounts.get(account).and_then(|a| a.link) == Some(*link),
                Peer::Knock => self.knocks.contains_key(link),
                Peer::Zone(id) => self.zones.get(id).and_then(|z| z.link) == Some(*link),
                Peer::Ledger => self.books.contains_key(link),
                Peer::Voice => self.relay.link == Some(*link) || self.timers.iter().any(|(_, t)| *t == Timer::Silence { link: *link }),
            };
            check!(held, "le lien {link} n’appartient à personne");
        }
        for z in self.zones.values() {
            check!(z.link.is_some() || leases.contains(&z.id.as_str()), "{} est coupé sans fin de bail", z.id);
            // Sans une seule place, c'est un serveur qui s'arrête : il rend encore les scènes qu'il avait.
            check!(z.slots == 0 || !z.ready || self.scenes.values().filter(|s| s.zone == z.id).count() <= z.slots, "{} tient trop de scènes", z.id);
        }
        check!(self.knocks.keys().all(|l| self.links.get(l) == Some(&Peer::Knock)), "une présentation sans lien");
        check!(self.ledger.is_none_or(|l| self.links.get(&l) == Some(&Peer::Ledger)), "le grand livre écouté n’a plus de lien");
        check!(beats == 2, "{beats} battements au lieu de deux");
        self.audit_voice(&mut bad);
        bad
    }
}
