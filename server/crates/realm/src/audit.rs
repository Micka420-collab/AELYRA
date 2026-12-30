//! Ce qui doit rester vrai à tout instant. Les essais le vérifient après chaque événement.
use crate::realm::*;
use std::collections::BTreeMap;

impl Realm {
    /// Rend la liste des règles violées, vide si tout va bien.
    pub fn audit(&self) -> Vec<String> {
        let mut bad = vec![];
        let mut check = |ok: bool, why: String| {
            if !ok {
                bad.push(why);
            }
        };
        for p in self.people.values() {
            let who = &p.who;
            match &p.seat {
                Seat::Out => {}
                Seat::Queued { region, .. } => check(self.queues[*region].iter().filter(|w| *w == who).count() == 1, format!("{who} attend sans être dans la file")),
                seat => {
                    let scene = seat.scene().and_then(|s| self.scenes.get(&s));
                    check(scene.is_some_and(|s| s.people.contains(who)), format!("{who} est dans une scène qui l’ignore"));
                    let ready = scene.and_then(|s| self.zones.get(&s.zone)).is_some_and(|z| z.ready);
                    let timer = (p.due, Timer::Answer { who: who.clone(), epoch: p.epoch });
                    check(!ready || matches!(seat, Seat::Here { .. }) || self.timers.contains(&timer), format!("{who} passe sans échéance"));
                }
            }
            if let Seat::Going { to: Some(to), .. } = &p.seat {
                check(self.scenes.get(to).is_some_and(|s| s.booked.contains(who)), format!("{who} part sans place retenue"));
            }
            if let Some(link) = p.client {
                check(self.links.get(&link) == Some(&Peer::Client(who.clone())), format!("{who} croit avoir une connexion"));
            }
            if let Some(id) = p.party {
                check(self.parties.get(&id).is_some_and(|x| x.members.contains(who)), format!("{who} est dans un groupe qui l’ignore"));
            }
            check(p.guild.is_empty() || self.guilds.get(&p.guild).is_some_and(|g| g.contains(who)), format!("{who} est dans une guilde qui l’ignore"));
            let asks = self.asks.values().filter(|a| matches!(a, Asker::Act { who: w, .. } | Asker::View { who: w, .. } if w == who)).count();
            check(asks == p.in_flight as usize, format!("{who} : {asks} demandes en cours, {} comptées", p.in_flight));
        }
        let mut layers = BTreeMap::new();
        for s in self.scenes.values() {
            let rules = &self.rules.regions[s.region];
            check(self.zones.contains_key(&s.zone), format!("la scène {} n’a pas de serveur", s.id));
            check(s.count() <= rules.hard, format!("{} {} : {} personnes pour {} places", rules.id, s.layer, s.count(), rules.hard));
            check(layers.insert((s.region, s.layer), s.id).is_none(), format!("deux couches {} portent le numéro {}", rules.id, s.layer));
            for who in &s.people {
                check(self.people.get(who).and_then(|p| p.seat.scene()) == Some(s.id), format!("{who} est compté dans une scène sans y être"));
            }
            for who in &s.booked {
                check(
                    matches!(self.people.get(who).map(|p| &p.seat), Some(Seat::Going { to: Some(to), .. }) if *to == s.id),
                    format!("place retenue pour {who} sans départ"),
                );
            }
            check(s.run.is_empty() || self.runs.get(&s.run).is_some_and(|r| r.scene == Some(s.id)), format!("l’expédition {} ignore sa scène", s.run));
        }
        for (region, q) in self.queues.iter().enumerate() {
            for who in q {
                check(
                    matches!(self.people.get(who).map(|p| &p.seat), Some(Seat::Queued { region: r, .. }) if *r == region),
                    format!("{who} est dans une file sans attendre"),
                );
            }
        }
        for (id, x) in &self.parties {
            check(!x.members.is_empty() && x.members.contains(&x.leader), format!("le groupe {id} n’a personne pour le mener"));
            check(x.members.len() + x.invited.len() <= self.rules.party_max, format!("le groupe {id} est trop grand"));
            for who in &x.members {
                check(self.people.get(who).and_then(|p| p.party) == Some(*id), format!("{who} est compté dans un groupe sans y être"));
            }
        }
        for (link, peer) in &self.links {
            let held = match peer {
                Peer::Client(who) => self.people.get(who).and_then(|p| p.client) == Some(*link),
                Peer::Zone(id) => self.zones.get(id).and_then(|z| z.link) == Some(*link),
                Peer::Ledger => true,
            };
            check(held, format!("le lien {link} n’appartient à personne"));
        }
        for z in self.zones.values() {
            let lease = self.timers.iter().any(|(_, t)| matches!(t, Timer::Lease { zone, .. } if *zone == z.id));
            check(z.link.is_some() || lease, format!("{} est coupé sans fin de bail", z.id));
            check(self.scenes.values().filter(|s| s.zone == z.id).count() <= z.slots.max(1) || !z.ready, format!("{} tient trop de scènes", z.id));
        }
        check(self.timers.iter().any(|(_, t)| *t == Timer::Scale) && self.timers.iter().any(|(_, t)| *t == Timer::Clock), "le battement s’est arrêté".into());
        bad
    }
}
