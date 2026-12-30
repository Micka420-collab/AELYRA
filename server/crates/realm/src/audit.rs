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
            if let Asker::Act { who, .. } | Asker::View { who, .. } = a {
                *asks.entry(who).or_default() += 1;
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
                check!(self.links.get(&link) == Some(&Peer::Client(who.clone())), "{who} croit avoir une connexion");
            }
            if let Some(id) = p.party {
                check!(self.parties.get(&id).is_some_and(|x| x.members.contains(who)), "{who} est dans un groupe qui l’ignore");
            }
            check!(p.guild.is_empty() || self.guilds.get(&p.guild).is_some_and(|g| g.contains(who)), "{who} est dans une guilde qui l’ignore");
            let asked = asks.get(who.as_str()).copied().unwrap_or(0);
            check!(asked == p.in_flight, "{who} : {asked} demandes en cours, {} comptées", p.in_flight);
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
            check!(s.run.is_empty() || s.draining || self.runs.get(&s.run).is_some_and(|r| r.scene == Some(s.id)), "l’expédition {} ignore sa scène", s.run);
            check!(s.region != self.rules.instance || !s.run.is_empty(), "la salle {} n’est à aucune expédition", s.id);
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
                Peer::Client(who) => self.people.get(who).and_then(|p| p.client) == Some(*link),
                Peer::Zone(id) => self.zones.get(id).and_then(|z| z.link) == Some(*link),
                Peer::Ledger => true,
                Peer::Voice => self.relay.link == Some(*link) || self.timers.iter().any(|(_, t)| *t == Timer::Silence { link: *link }),
            };
            check!(held, "le lien {link} n’appartient à personne");
        }
        for z in self.zones.values() {
            check!(z.link.is_some() || leases.contains(&z.id.as_str()), "{} est coupé sans fin de bail", z.id);
            check!(self.scenes.values().filter(|s| s.zone == z.id).count() <= z.slots.max(1) || !z.ready, "{} tient trop de scènes", z.id);
        }
        check!(beats == 2, "{beats} battements au lieu de deux");
        self.audit_voice(&mut bad);
        bad
    }
}
