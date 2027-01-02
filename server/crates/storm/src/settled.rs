//! Ce qui doit être vrai une fois le calme revenu.
use super::*;
use aelyra_realm::{Scene, Seat};
use toy::{Row, Toy};

impl Storm {
    /// Une place libre, ou tenue par une couche vide dont sa région se passerait. Un croisement de Titans justifie une marge.
    fn wasteful(&self, realm: &Realm) -> bool {
        let regions = &self.rules.regions;
        let crossing = |region: usize| {
            let soon = |a, b| self.rules.meeting(a, b, self.now).is_some_and(|m| m.open.saturating_sub(self.rules.scaling.crossing_lead) <= self.now);
            regions[region].walker.is_some_and(|a| regions.iter().filter_map(|r| r.walker).any(|b| a != b && soon(a, b)))
        };
        let slot = realm.zones().any(|z| z.ready && realm.scenes().filter(|s| s.zone == z.id).count() < z.slots);
        let idle = |s: &Scene| s.open && s.count() == 0 && s.run.is_empty() && !crossing(s.region);
        let other = |s: &Scene| realm.scenes().any(|o| o.region == s.region && o.id != s.id && o.open && !o.draining && o.count() < regions[o.region].hard);
        slot || realm.scenes().any(|s| idle(s) && other(s))
    }
    /// Le calme est revenu : tout doit s'être remis en place, sans aide. Rend ce qui ne l'est pas encore.
    pub(crate) fn unsettled(&self) -> Vec<String> {
        let mut bad = vec![];
        let Some(realm) = &self.realm else { return vec!["le Royaume n’est pas revenu".into()] };
        let Some((b, _)) = self.charge.filter(|(b, life)| self.banks[*b].life == *life) else { return vec!["personne ne tient la banque".into()] };
        let books = &self.banks[b].books;
        let mut living: BTreeMap<String, (usize, Row)> = BTreeMap::new();
        for (h, host) in self.hosts.iter().enumerate() {
            living.extend(host.living().into_iter().map(|l| (l.who.clone(), (h, l))));
            let ready = realm.zones().any(|z| z.id == host.name && z.boot == host.boot && z.ready);
            let owed = host.toy.as_ref().map_or(0, Toy::owed);
            if ready && owed > 3 {
                bad.push(format!("z#{h} doit encore {owed} faits"));
            }
        }
        for z in realm.zones().filter(|z| z.draining) {
            bad.push(format!("{} est encore en vidage", z.id));
        }
        for k in &self.clients {
            let who = k.who();
            let seat = realm.person(who).map(|p| p.seat.clone());
            match (&k.game, living.get(who), &seat) {
                (Some((h, _, conn)), Some((host, l)), Some(Seat::Here { scene })) if h == host && l.body == Some(*conn) && l.scene == *scene => {
                    let (hero, ties) = (books.hero(who), realm.bonds(who));
                    if l.school != hero.school {
                        bad.push(format!("{who} porte l’école {} dans z#{h}, {} au grand livre", l.school, hero.school));
                    }
                    if (l.party, l.leads, l.guild.as_str()) != (ties.party, ties.leads, ties.guild.as_str()) {
                        bad.push(format!("z#{h} croit {who} lié à {} {} {}, le Royaume à {ties:?}", l.party, l.leads, l.guild));
                    }
                }
                (game, body, seat) => {
                    bad.push(format!("{who} n’a pas retrouvé sa place : jeu {game:?}, corps {:?}, Royaume {seat:?}", body.map(|(h, l)| (*h, l.scene, l.body))))
                }
            }
            let other = &k.heroes[1 - k.mine];
            if living.contains_key(other) || realm.person(other).is_some_and(|p| p.seat != Seat::Out) {
                bad.push(format!("{other} est resté dans le monde alors que {who} joue"));
            }
            if !(k.net.up() && k.net.playing() && k.net.placed()) {
                bad.push(format!("le jeu de {who} ne se croit pas en jeu : relié {}, accepté {}, tenu {}", k.net.up(), k.net.playing(), k.net.placed()));
            }
            if k.waiting() > 2 {
                bad.push(format!("{who} attend encore {} réponses", k.waiting()));
            }
            let (told, real) = (
                books.place.get(who),
                seat.as_ref().and_then(Seat::here).and_then(|s| realm.scenes().find(|x| x.id == s)).map(|s| (self.rules.regions[s.region].id.clone(), s.run.clone())),
            );
            if told.cloned() != real.or(Some(Default::default())) {
                bad.push(format!("le grand livre croit {who} ailleurs : {told:?}"));
            }
            if books.party.get(who).copied().unwrap_or(0) != realm.bonds(who).party {
                bad.push(format!("le grand livre a un autre groupe pour {who}"));
            }
        }
        if let Some(ask) = self.orders.first() {
            bad.push(format!("la décision {ask} de l’équipe attend encore sa réponse"));
        }
        if realm.expecting() > 0 && self.wasteful(realm) {
            bad.push(format!("{} groupes attendent encore que leur donjon s’ouvre", realm.expecting()));
        }
        if let Some((deed, n)) = books.deeds.iter().find(|(_, n)| **n != 1) {
            bad.push(format!("{deed} compté {n} fois"));
        }
        if let Some(deed) = self.acked.iter().find(|d| !self.recorded.contains(*d)) {
            bad.push(format!("{deed} annoncé fait sans l’être"));
        }
        if let Some(deed) = self.refused.iter().find(|d| books.deeds.contains_key(*d)) {
            bad.push(format!("{deed} annoncé refusé alors qu’il est fait"));
        }
        // Un fait constaté par un serveur qui n'est jamais mort est toujours enregistré, même après une longue coupure. Un double
        // que personne n'écoute plus garde les siens.
        let late = self.hosts.iter().filter_map(|h| h.toy.as_ref()).map(Toy::owed).sum::<usize>();
        let missing: Vec<&String> = self.owed.keys().filter(|d| !self.recorded.contains(*d)).collect();
        if missing.len() > late {
            bad.push(format!("{} faits perdus alors que leur serveur n’est jamais tombé, dont {}", missing.len() - late, missing[0]));
        }
        self.voice_unsettled(&mut bad);
        bad
    }

    /// Une vue d'ensemble pour comprendre un échec : serveurs, couches et leur remplissage.
    pub fn picture(&self) -> String {
        let Some(r) = &self.realm else { return "pas de Royaume".into() };
        let mut text = String::new();
        for z in r.zones() {
            text += &format!("{} prêt {} en vidage {} boude {}\n", z.id, z.ready, z.draining, z.sulk_until.saturating_sub(self.now));
            for s in r.scenes().filter(|s| s.zone == z.id) {
                let name = &self.rules.regions[s.region].id;
                text += &format!(
                    "   {name} {} {} ouverte {} en vidage {} ferme {} : {} dedans, {} retenues {}\n",
                    s.layer,
                    s.id,
                    s.open,
                    s.draining,
                    s.closing,
                    s.people.len(),
                    s.booked.len(),
                    s.run
                );
            }
        }
        text + &format!("en file : {}\n", r.waiting())
    }
}
