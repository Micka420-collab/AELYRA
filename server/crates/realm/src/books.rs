//! Le grand livre vu du Royaume : relayer les demandes et les faits, sans jamais décider d'une pièce d'or.
//!
//! Le Royaume ne garde rien d'irremplaçable. Une demande porte une clé, un fait porte un identifiant : renvoyés après
//! une panne, ils n'ont d'effet qu'une fois. Seul le grand livre sait si une demande a déjà été faite. Le Royaume ne dit donc
//! « refusé » de lui-même que si elle ne peut jamais l'avoir été ; sinon il répond « renvoie », ou transmet la question.
use crate::{Link, Ms, realm::*};
use aelyra_wire::*;

/// Avance permise à l'horloge du grand livre. Une naissance venue du futur ferait renvoyer longtemps tous les suivants.
const AHEAD: Ms = 120_000;

/// Clé d'une demande : « jour:suite ». Le jour permet au grand livre d'oublier les vieilles clés sans risque de rejeu.
pub fn good_key(key: &str) -> bool {
    let Some((day, rest)) = key.split_once(':') else { return false };
    (1..=6).contains(&day.len())
        && day.bytes().all(|b| b.is_ascii_digit())
        && (1..=32).contains(&rest.len())
        && rest.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_')
}

impl Realm {
    // -- demandes des joueurs ------------------------------------------------------------
    pub(crate) fn act(&mut self, who: &str, key: String, command: String, args: Vec<Value>) {
        let never = if !good_key(&key) {
            "Clé de demande invalide"
        } else if self.rules.attested.contains(&command) {
            "Cette action se fait sur place, dans le jeu."
        } else if self.rules.relayed.contains(&command) {
            "La parole passe par le relais vocal."
        } else {
            ""
        };
        if !never.is_empty() {
            self.tally.refused += 1;
            self.tell(who, &ClientDown::Done { key, ok: false, result: Value::Null, why: never.into() });
            return;
        }
        let Some(p) = self.people.get(who) else { return };
        // Avant le réveil, nous ne savons pas encore si elle est dans le monde : elle redemandera.
        let (Some(ledger), true) = (self.ledger, self.awake() && p.in_flight < self.rules.in_flight) else {
            self.again(who, key, self.rules.resend_ms());
            return;
        };
        // Hors du monde, rien de neuf ne se fait. Mais c'est peut-être la suite d'une demande faite avant une coupure.
        let outside = p.seat.here().is_none() && !matches!(p.seat, Seat::Coming { again: true, .. });
        let blamed = if command == "voice.report" { self.receipt(who, &args) } else { None };
        let (args, recall) = match command.as_str() {
            // Sans reçu valable, rien de neuf non plus.
            "voice.report" => blamed.as_ref().map_or((args, true), |b| (vec![Value::Text(b.speaker.clone()), Value::Int(b.at as i64)], false)),
            // Un groupe s'entend depuis la file d'attente : on doit pouvoir y couper quelqu'un.
            "voice.set" | "voice.mute" | "voice.block" => (args, false),
            _ => (args, outside),
        };
        self.tally.acts += 1;
        let n = self.ask(Asker::Act { who: who.to_owned(), key: key.clone(), blamed });
        self.send(ledger, &LedgerDown::Act { n, who: who.to_owned(), key, command, args, recall }, false);
    }
    pub(crate) fn again(&mut self, who: &str, key: String, wait_ms: u64) {
        self.tell(who, &ClientDown::Again { key, wait_ms: wait_ms.min(60_000) as u32 });
    }

    pub(crate) fn view(&mut self, who: &str, n: u32, view: String, args: Vec<Value>) {
        let full = self.people.get(who).is_none_or(|p| p.in_flight >= self.rules.in_flight);
        let (Some(ledger), false) = (self.ledger, full) else {
            self.tell(who, &ClientDown::Answer { n, ok: false, result: Value::Null, why: "Le grand livre ne répond pas. Réessaie.".into() });
            return;
        };
        let id = self.ask(Asker::View { who: who.to_owned(), n });
        self.send(ledger, &LedgerDown::Ask { n: id, who: who.to_owned(), view, args }, false);
    }

    fn ask(&mut self, from: Asker) -> u64 {
        if let Asker::Act { who, .. } | Asker::View { who, .. } = &from
            && let Some(p) = self.people.get_mut(who)
        {
            p.in_flight += 1;
        }
        let n = self.next();
        self.asks.insert(n, from);
        self.arm(self.rules.times.ledger, Timer::Ask { n });
        n
    }
    fn answered(&mut self, n: u64) -> Option<Asker> {
        let from = self.asks.remove(&n)?;
        if let Asker::Act { who, .. } | Asker::View { who, .. } = &from
            && let Some(p) = self.people.get_mut(who)
        {
            p.in_flight = p.in_flight.saturating_sub(1);
        }
        Some(from)
    }

    /// Pas de réponse : on ne sait pas si la demande a été faite. La même clé, renvoyée, le dira.
    pub(crate) fn ask_late(&mut self, n: u64) {
        let from = self.answered(n);
        self.tally.late += from.is_some() as u64;
        match from {
            Some(Asker::Act { who, key, .. }) => self.again(&who, key, self.rules.resend_ms()),
            Some(Asker::View { who, n }) => {
                self.tell(&who, &ClientDown::Answer { n, ok: false, result: Value::Null, why: "Le grand livre ne répond pas. Réessaie.".into() })
            }
            Some(Asker::Fact { link, n, .. }) if self.links.contains_key(&link) => self.send(link, &ZoneDown::Later { n }, false),
            _ => {}
        }
    }

    // -- faits constatés par une zone ---------------------------------------------------------
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn fact(&mut self, zone: &str, link: Link, n: u64, id: String, who: String, epoch: u64, kind: String, args: Vec<Value>) {
        if !self.sits_in(zone, &who) {
            // Cette zone ne tient plus ce personnage : son fait ne vaut rien, et elle doit lâcher le corps.
            self.send(link, &ZoneDown::Noted { n, ok: false, result: Value::Null, why: "époque".into() }, false);
            self.stale(zone, &who, epoch);
            return;
        }
        let Some(ledger) = self.ledger.filter(|_| self.people.get(&who).is_some_and(|p| p.epoch == epoch)) else {
            self.send(link, &ZoneDown::Later { n }, false); // rattachement en cours, ou grand livre absent
            return;
        };
        let mut entered = None;
        if kind == "zone" {
            let region = self.people.get(&who).and_then(|p| p.seat.scene()).and_then(|s| self.scenes.get(&s)).map(|s| s.region);
            let to = args.first().and_then(Value::text).unwrap_or_default();
            if self.rules.zone_region.get(to).copied() != region {
                self.send(link, &ZoneDown::Noted { n, ok: false, result: Value::Null, why: "Cette zone n’est pas dans cette région".into() }, false);
                return;
            }
            entered = Some(to.to_owned());
        }
        self.tally.facts += 1;
        let ask = self.ask(Asker::Fact { link, n, who: who.clone(), zone: entered });
        self.send(ledger, &LedgerDown::Fact { n: ask, id, who, kind, args }, false);
    }

    // -- le grand livre ---------------------------------------------------------------------
    pub(crate) fn ledger_up(&mut self, link: Link) {
        self.links.insert(link, Peer::Ledger);
        self.send(link, &LedgerDown::Hello { contract: CONTRACT, server_ms: self.now, opened_ms: self.opened }, false);
    }
    pub(crate) fn ledger_down(&mut self, link: Link) {
        if self.ledger == Some(link) {
            self.ledger = None;
            for n in self.asks.keys().copied().collect::<Vec<_>>() {
                self.ask_late(n);
            }
        }
    }

    pub(crate) fn from_ledger(&mut self, link: Link, msg: LedgerUp) {
        match msg {
            LedgerUp::Here { contract, boot } => {
                // Deux livres en même temps, ce serait deux banques. Le dernier démarré reste. Un plus ancien est renvoyé même
                // quand le fil du bon est coupé : il ne sait rien de ce que l'autre a déjà payé.
                let why = if contract != CONTRACT {
                    "Le grand livre parle une autre version du contrat"
                } else if boot > self.now + AHEAD {
                    "L’horloge de la machine du grand livre avance"
                } else if boot < self.ledger_boot {
                    "Un grand livre plus récent tient déjà la banque"
                } else {
                    ""
                };
                if !why.is_empty() {
                    self.signal("", "grand livre", why);
                    self.send(link, &LedgerDown::Away { why: why.into() }, false);
                    self.cut(link);
                    return;
                }
                if let Some(old) = self.ledger.filter(|old| *old != link) {
                    self.send(old, &LedgerDown::Away { why: "Un grand livre plus récent prend la banque".into() }, false);
                    self.cut(old);
                }
                if boot != self.ledger_boot {
                    self.ledger_boot = boot;
                    self.out.push(Action::Ledger { boot });
                    self.world.clear(); // ce que l'ancien disait du monde ne vaut plus, le nouveau va tout redire
                    for run in self.runs.keys().cloned().collect::<Vec<_>>() {
                        self.run_over(&run); // celles qu'il tient vraiment, il va les redire
                    }
                }
                self.ledger = Some(link);
                // Il a peut-être redémarré : on lui redit qui est là, avec qui et où.
                for who in self.people.keys().cloned().collect::<Vec<_>>() {
                    if !self.people.get(&who).is_some_and(|p| p.client.is_some() || p.seat.here().is_some()) {
                        continue;
                    }
                    let party = self.bonds(&who).party;
                    self.tell_online(link, &who);
                    self.send(link, &LedgerDown::Party { who: who.clone(), party }, false);
                    self.tell_place(&who);
                }
                self.publish("ledger".into(), Value::Int(boot as i64));
            }
            LedgerUp::Did { n, ok, result, why } => match self.answered(n) {
                Some(Asker::Act { who, key, blamed: None }) => self.tell(&who, &ClientDown::Done { key, ok, result, why }),
                Some(Asker::Act { who, key, blamed: Some(b) }) => {
                    // Le grand livre dit seulement si ce signalement est neuf : l'équipe le lira. Qui signale n'apprend rien de plus.
                    if ok && result == Value::Bool(true) {
                        self.out.push(Action::Report {
                            by: who.clone(),
                            who: b.speaker,
                            blame: Blame::Voice,
                            text: String::new(),
                            heard: vec![(b.at, b.channel.name().into())],
                        });
                    }
                    self.tell(&who, &ClientDown::Done { key, ok, result: Value::Null, why });
                }
                Some(Asker::View { who, n }) => self.tell(&who, &ClientDown::Answer { n, ok, result, why }),
                Some(Asker::Fact { link, n, who, zone }) => {
                    if let Some(zone) = zone.filter(|_| ok) {
                        self.moved_to(&who, &zone, self.now);
                    }
                    if self.links.contains_key(&link) {
                        self.send(link, &ZoneDown::Noted { n, ok, result, why }, false);
                    }
                }
                None => {}
            },
            LedgerUp::Ties { who, guild, party_open_ms, guild_open_ms } => {
                let Some(p) = self.people.get_mut(&who) else { return };
                (p.tied, p.party_open, p.guild_open) = (true, party_open_ms, guild_open_ms);
                self.join_guild(&who, &guild);
                self.tell_bonds(&who);
            }
            LedgerUp::Shut { who, muted, blocked, voice, foes, silent_ms } => {
                let [muted, blocked] = [muted, blocked].map(|list| list.iter().map(|account| self.number(account)).collect());
                if let Some(p) = self.people.get_mut(&who) {
                    (p.muted, p.blocked) = (muted, blocked);
                    (p.voice.on, p.voice.foes, p.voice.silent) = (voice, foes, silent_ms);
                }
                self.retune(&who);
            }
            LedgerUp::Run { run, dungeon, members, fresh } => {
                let r = self.runs.entry(run.clone()).or_insert_with(|| Run { dungeon, members: Default::default(), scene: None, fetch: fresh, over: false });
                r.members = members.into_iter().collect();
                r.over = false;
                // Avant le réveil, on attend : un serveur encore muet a peut-être déjà cette salle.
                if fresh && self.awake() && !self.open_run(&run) {
                    for who in self.runs[&run].members.clone() {
                        self.notice(&who, Tone::Travel, "Toutes les salles sont prises. Ton donjon s’ouvrira dès qu’une place se libère.");
                    }
                }
            }
            LedgerUp::Over { run } => self.run_over(&run),
            LedgerUp::World { topic, value } => self.publish(topic, value),
            LedgerUp::Alarm { text } => self.signal("", "grand livre", text),
        }
    }

    /// Dit une chose du monde à tous les serveurs de zone, et la garde pour ceux qui viendront.
    fn publish(&mut self, topic: String, value: Value) {
        for zone in self.zones.keys().cloned().collect::<Vec<_>>() {
            self.to_zone(&zone, &ZoneDown::World { topic: topic.clone(), value: value.clone() });
        }
        self.world.insert(topic, value);
    }

    /// L'expédition est finie : sa salle se fermera quand elle sera vide.
    fn run_over(&mut self, run: &str) {
        if let Some(r) = self.runs.get_mut(run) {
            r.over = true;
            if r.scene.is_none() {
                self.runs.remove(run);
            }
        }
    }

    pub(crate) fn tell_online(&mut self, ledger: Link, who: &str) {
        let Some(p) = self.people.get(who) else { return };
        let msg = LedgerDown::Online { who: who.to_owned(), name: p.name.clone(), account: p.account.clone() };
        self.send(ledger, &msg, false);
    }

    /// Dit au grand livre où se trouve cette personne, vu du Royaume. Avant le réveil nous n'en savons rien de sûr : une
    /// vieille copie dirait qu'elle est sortie de son donjon.
    pub(crate) fn tell_place(&mut self, who: &str) {
        let Some(link) = self.ledger.filter(|_| self.awake()) else { return };
        let at = self.people.get(who).and_then(|p| p.seat.here()).and_then(|s| self.scenes.get(&s));
        let (region, run) = at.map_or_else(Default::default, |s| (self.rules.regions[s.region].id.clone(), s.run.clone()));
        self.send(link, &LedgerDown::Place { who: who.to_owned(), region, run }, false);
    }
}
