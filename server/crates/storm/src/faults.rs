//! Les pannes, et les gestes de l'équipe qui y ressemblent.
use super::*;

impl Storm {
    pub(crate) fn fault(&mut self) {
        if self.now >= self.calm_at {
            return;
        }
        let next = self.rng.within(1, 2 * self.cfg.fault_every);
        self.push(next, Ev::Fault);
        // Les doubles sont souvent éteints : tirer au hasard parmi les processus allumés, sinon parmi tous.
        let up: Vec<usize> = (0..self.hosts.len()).filter(|h| self.hosts[*h].runs()).collect();
        let h = self.rng.pick(&up).copied().unwrap_or(0);
        match self.rng.below(100) {
            0..22 => {
                if self.rng.chance(0.3) {
                    let wait = if self.rng.chance(0.5) { self.rng.within(20_000, 90_000) } else { self.rng.within(500, 20_000) };
                    self.note(|| format!("z#{h} : réseau coupé pendant {wait} ms"));
                    self.score.splits += 1;
                    self.hosts[h].alone = self.now + wait;
                }
                if let Some(link) = self.hosts[h].link {
                    self.note(|| format!("z#{h} : lien coupé"));
                    self.cut(link);
                }
            }
            22..34 if self.hosts[h].runs() => {
                let wait = if self.rng.chance(0.4) { self.rng.within(20_000, 120_000) } else { self.rng.within(200, 14_000) };
                self.note(|| format!("z#{h} : figé {wait} ms"));
                self.score.zone_pauses += 1;
                self.hosts[h].paused = Some(vec![]);
                let life = self.hosts[h].life;
                self.push(wait, Ev::HostResume { h, life });
            }
            34..43 if self.hosts[h].toy.is_some() => self.host_crash(h),
            43..51 => self.host_stop(h),
            51..55 => {
                let twin = self.cfg.hosts + self.rng.below(self.cfg.twins.max(1) as u64) as usize;
                if twin < self.hosts.len() && self.hosts[twin].toy.is_none() {
                    self.score.twins += 1;
                    self.host_birth(twin);
                }
            }
            55..62 => self.realm_crash(),
            62..66 if self.realm.is_some() && self.asleep.is_none() => {
                let wait = if self.rng.chance(0.2) { self.rng.within(15_000, 90_000) } else { self.rng.within(300, 14_000) };
                self.note(|| format!("Royaume : figé {wait} ms"));
                self.score.realm_pauses += 1;
                self.asleep = Some(vec![]);
                let life = self.life;
                self.push(wait, Ev::RealmResume { life });
            }
            66..70 => {
                let wait = self.rng.within(1000, 40_000);
                self.note(|| format!("disque du Royaume : rien ne s’écrit pendant {wait} ms"));
                self.score.disk_stalls += 1;
                self.disk.stuck = self.now + wait;
            }
            70..79 => {
                let b = self.rng.below(2) as usize;
                if let Some(link) = self.banks[b].link {
                    self.note(|| format!("grand livre {b} : lien coupé"));
                    self.score.ledger_cuts += 1;
                    self.cut(link);
                }
            }
            79..82 => {
                let b = if self.rng.chance(0.7) { 0 } else { 1 };
                self.bank_crash(b);
                self.score.ledger_crashes += 1;
                if b == 0 {
                    let wait = if self.rng.chance(0.4) { self.rng.within(60_000, 150_000) } else { self.rng.within(500, 30_000) };
                    self.push(wait, Ev::BankBirth { b });
                }
            }
            82..85 => {
                let (b, wait) = (self.rng.below(2) as usize, if self.rng.chance(0.3) { self.rng.within(60_000, 110_000) } else { self.rng.within(300, 25_000) });
                self.bank_freeze(b, wait);
            }
            85..87 => self.bank_birth(1),
            87..91 => {
                let c = self.rng.below(self.clients.len() as u64) as usize;
                if let Some(link) = self.clients[c].link {
                    self.cut(link);
                }
            }
            91..95 => {
                let (on, zone) = (self.rng.chance(0.6), self.hosts[h].name.clone());
                let boot = self.realm.as_ref().and_then(|r| r.zones().find(|z| z.id == zone)).map(|z| z.boot);
                if self.asleep.is_none()
                    && let Some(boot) = boot
                {
                    if on {
                        self.drained.insert(zone.clone(), boot);
                    } else {
                        self.drained.remove(&zone);
                    }
                    self.realm_event(Event::Drain { zone, on });
                }
            }
            95..97 if self.realm.is_some() && self.asleep.is_none() => {
                self.decided += 1;
                let ask = self.decided;
                self.orders.insert(ask);
                self.realm_event(Event::Order { ask, command: "essai".into(), args: vec![Value::Text(format!("décision {ask}"))] });
            }
            97.. if self.realm.is_some() && self.asleep.is_none() => {
                let c = self.rng.below(self.clients.len() as u64) as usize;
                let until = self.now + if self.rng.chance(0.2) { 0 } else { self.rng.within(1, 60_000) };
                let who = if self.rng.chance(0.4) { format!("@{}", self.clients[c].account) } else { self.clients[c].who().clone() };
                self.note(|| format!("expulsion de {who}"));
                self.shut.insert(who.clone(), (until, false));
                self.realm_event(Event::Expel { who, until });
            }
            _ => {}
        }
    }
    fn realm_crash(&mut self) {
        if self.realm.take().is_none() {
            return;
        }
        self.note(|| "Royaume : mort du processus".into());
        self.score.realm_crashes += 1;
        self.asleep = None;
        // Ce qui était en route vers le disque y est arrivé, ou pas. Ce que l'équipe croyait fermé et ne l'est pas, elle le saura.
        let made = self.rng.below(self.disk.todo.len() as u64 + 1) as usize;
        self.disk.flush(made);
        self.disk.todo.clear();
        self.orders.clear(); // l'équipe voit sa commande échouer, sans savoir si elle a eu le temps d'être faite
        self.shut = self.disk.barred.iter().map(|(w, until)| (w.clone(), (*until, true))).collect();
        self.excuse();
        self.witness();
        for link in self.pipes.iter().filter(|(_, p)| !p.dead).map(|(l, _)| *l).collect::<BTreeSet<_>>() {
            self.cut(link);
        }
        let wait = self.rng.within(500, 25_000);
        self.push(wait, Ev::RealmBirth);
    }

    /// L'équipe a fini ses mises à jour : les serveurs vidés accueillent de nouveau, et les doubles allumés par erreur s'arrêtent.
    /// Un serveur redémarré depuis n'a pas besoin d'elle : c'est un nouveau processus, qui accueille.
    pub(crate) fn quiet(&mut self) {
        for (zone, boot) in std::mem::take(&mut self.drained) {
            if self.realm.as_ref().is_some_and(|r| r.zones().any(|z| z.id == zone && z.boot == boot)) {
                self.realm_event(Event::Drain { zone, on: false });
            }
        }
        (self.cfg.hosts..self.hosts.len()).for_each(|h| self.host_stop(h));
        let spare = 1 - self.charge.map_or(0, |(b, _)| b);
        if spare == 1 {
            self.bank_crash(spare);
        }
    }
}
