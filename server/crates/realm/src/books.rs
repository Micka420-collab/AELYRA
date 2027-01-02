//! Le grand livre vu du Royaume : relayer les demandes et les faits, sans jamais décider d'une pièce d'or.
//!
//! Le Royaume ne garde rien d'irremplaçable. Une demande porte une clé, un fait porte un identifiant : renvoyés après
//! une panne, ils n'ont d'effet qu'une fois. Seul le grand livre sait si une demande a déjà été faite. Le Royaume ne dit donc
//! « refusé » de lui-même que si elle ne peut jamais l'avoir été ; sinon il répond « renvoie », ou transmet la question.
use crate::{
    Link, Ms,
    account::{code, of_account},
    realm::*,
};
use aelyra_wire::*;

const NO_LEDGER: &str = "Le grand livre ne répond pas. Réessaie.";
const NO_WORD: &str = "Le grand livre n’a pas répondu : c’est peut-être fait. Relis avant de le redire.";
/// Le temps de prendre la route qu'une règle vient d'ouvrir : sablier écoulé, réveil au refuge, lumière d'une fusée.
const REFUGE: Ms = 60_000;

/// Clé d'une demande : « jour:suite ». Le jour permet au grand livre d'oublier les vieilles clés sans risque de rejeu.
pub fn good_key(key: &str) -> bool {
    let Some((day, rest)) = key.split_once(':') else { return false };
    (1..=6).contains(&day.len())
        && day.bytes().all(|b| b.is_ascii_digit())
        && (1..=32).contains(&rest.len())
        && rest.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_')
}

/// Identifiant d'un fait : « jour:f:zone:naissance:numéro ». Une zone n'écrit que sous son nom et sa naissance : elle ne peut ni
/// épuiser d'avance les numéros d'une autre, ni refaire passer les siens d'une vie précédente.
fn own_fact(id: &str, zone: &str, boot: u64) -> bool {
    let parts: Vec<&str> = id.split(':').collect();
    let [day, "f", from, born, n] = parts[..] else { return false };
    (1..=6).contains(&day.len())
        && day.bytes().all(|b| b.is_ascii_digit())
        && from == zone
        && u64::from_str_radix(born, 36) == Ok(boot)
        && u64::from_str_radix(n, 36).is_ok()
}

impl Realm {
    // -- demandes des joueurs ------------------------------------------------------------
    pub(crate) fn act(&mut self, account: &str, key: String, command: String, args: Vec<Value>) {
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
            self.tell_account(account, &ClientDown::Done { key, ok: false, result: Value::Null, why: never.into() });
            return;
        }
        let Some(a) = self.accounts.get(account) else { return };
        let who = if of_account(&command) { Some(format!("@{account}")) } else { a.who.clone() };
        // Avant le réveil, nous ne savons pas encore qui est dans le monde, ni quels noms y sont portés. Sans personnage choisi, c'est
        // peut-être la suite d'une demande faite avant une coupure. Dans les deux cas, elle redemandera.
        let (Some(ledger), Some(who), true) = (self.ledger, who, self.awake() && a.in_flight < self.rules.in_flight) else {
            self.again(account, key, self.rules.resend_ms());
            return;
        };
        if command == "hero.delete"
            && let Some(why) = args.first().and_then(Value::text).and_then(|who| self.still_here(who))
        {
            self.tell_account(account, &ClientDown::Done { key, ok: false, result: code("busy"), why: why.into() });
            return;
        }
        // Hors du monde, rien de neuf ne se fait. Mais c'est peut-être la suite d'une demande faite avant une coupure.
        let outside = self.people.get(&who).is_some_and(|p| p.seat.here().is_none() && !matches!(p.seat, Seat::Coming { again: true, .. }));
        let (args, recall) = match command.as_str() {
            // Sans reçu valable, rien de neuf non plus.
            "voice.report" => self.receipt(&who, &args).map_or((args, true), |heard| (heard, false)),
            // Un groupe s'entend depuis la file d'attente : on doit pouvoir y couper quelqu'un.
            "voice.set" | "voice.mute" | "voice.block" => (args, false),
            _ => (args, outside),
        };
        self.tally.acts += 1;
        let n = self.ask(Asker::Act { account: account.to_owned(), key: key.clone() });
        self.send(ledger, &LedgerDown::Act { n, who, key, command, args, recall }, false);
    }
    pub(crate) fn again(&mut self, account: &str, key: String, wait_ms: u64) {
        self.tell_account(account, &ClientDown::Again { key, wait_ms: wait_ms.min(60_000) as u32 });
    }

    pub(crate) fn view(&mut self, account: &str, n: u32, view: String, args: Vec<Value>) {
        let Some(a) = self.accounts.get(account) else { return };
        let who = if of_account(&view) { Some(format!("@{account}")) } else { a.who.clone() };
        let why = match (self.ledger, &who) {
            (_, None) => "Choisis d’abord un personnage.",
            (Some(_), _) if a.in_flight < self.rules.in_flight => "",
            _ => NO_LEDGER,
        };
        let (Some(ledger), Some(who), "") = (self.ledger, who, why) else {
            self.tell_account(account, &ClientDown::Answer { n, ok: false, result: Value::Null, why: why.into() });
            return;
        };
        let id = self.ask(Asker::View { account: account.to_owned(), n });
        self.send(ledger, &LedgerDown::Ask { n: id, who, view, args }, false);
    }

    fn asking(&mut self, from: &Asker) -> Option<&mut u32> {
        match from {
            Asker::Act { account, .. } | Asker::View { account, .. } | Asker::Pick { account, .. } => self.accounts.get_mut(account).map(|a| &mut a.in_flight),
            Asker::Fact { .. } | Asker::Team { .. } => None,
        }
    }
    pub(crate) fn ask(&mut self, from: Asker) -> u64 {
        if let Some(count) = self.asking(&from) {
            *count += 1;
        }
        let n = self.next();
        self.asks.insert(n, from);
        self.arm(self.rules.times.ledger, Timer::Ask { n });
        n
    }
    fn answered(&mut self, n: u64) -> Option<Asker> {
        let from = self.asks.remove(&n)?;
        if let Some(count) = self.asking(&from) {
            *count = count.saturating_sub(1);
        }
        Some(from)
    }

    /// Pas de réponse : on ne sait pas si la demande a été faite. La même clé, renvoyée, le dira.
    pub(crate) fn ask_late(&mut self, n: u64) {
        let from = self.answered(n);
        self.tally.late += from.is_some() as u64;
        match from {
            Some(Asker::Act { account, key, .. }) => self.again(&account, key, self.rules.resend_ms()),
            Some(Asker::View { account, n }) => self.tell_account(&account, &ClientDown::Answer { n, ok: false, result: Value::Null, why: NO_LEDGER.into() }),
            // Grand livre absent : le vœu attend son retour. Présent mais lent : la personne réessaiera.
            Some(Asker::Pick { account, .. }) if self.ledger.is_none() => self.pick(&account),
            Some(Asker::Pick { account, who }) => self.picked(&account, &who, false, NO_LEDGER),
            Some(Asker::Fact { link, n, .. }) if self.links.contains_key(&link) => self.send(link, &ZoneDown::Later { n }, false),
            Some(Asker::Team { ask }) => self.out.push(Action::Ordered { ask, ok: false, why: NO_WORD.into() }),
            Some(Asker::Fact { .. }) | None => {}
        }
    }

    /// Une décision de l'équipe : le grand livre seul sait si elle a un sens, et répond.
    pub(crate) fn order(&mut self, ask: u64, command: String, args: Vec<Value>) {
        let Some(ledger) = self.ledger else {
            self.out.push(Action::Ordered { ask, ok: false, why: NO_LEDGER.into() });
            return;
        };
        let n = self.ask(Asker::Team { ask });
        self.send(ledger, &LedgerDown::Order { n, command, args }, false);
    }

    // -- faits constatés par une zone ---------------------------------------------------------
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn fact(&mut self, zone: &str, link: Link, n: u64, id: String, who: String, epoch: u64, kind: String, args: Vec<Value>) {
        let no = |why: &str| ZoneDown::Noted { n, ok: false, result: Value::Null, why: why.into() };
        let sits = self.sits_in(zone, &who);
        let current = sits && self.people.get(&who).is_some_and(|p| p.epoch == epoch);
        let owed = self.owing.contains(&(who.clone(), zone.to_owned(), epoch));
        if !self.zones.get(zone).is_some_and(|z| own_fact(&id, zone, z.boot)) {
            self.signal(&who, "zone", format!("{zone} écrit un fait sous un autre nom que le sien"));
            self.send(link, &no("identifiant"), false);
            return;
        }
        if !current && !owed && !sits {
            self.send(link, &no("époque"), false);
            self.stranger(zone, &who, epoch);
            return;
        }
        // Rattachement en cours, ou grand livre absent.
        let Some(ledger) = self.ledger.filter(|_| current || owed) else {
            self.send(link, &ZoneDown::Later { n }, false);
            return;
        };
        let mut then = Then::Nothing;
        if kind == "zone" {
            // Ce qu'une place révolue a vécu compte. Où elle se trouvait, non : la personne est ailleurs.
            let region = self.people.get(&who).filter(|_| current).and_then(|p| p.seat.scene()).and_then(|s| self.scenes.get(&s)).map(|s| s.region);
            let to = args.first().and_then(Value::text).unwrap_or_default();
            if region.is_none() || self.rules.zone_region.get(to).copied() != region {
                self.send(link, &no("Cette zone n’est pas dans cette région"), false);
                return;
            }
            then = Then::Moved(to.to_owned());
        } else if current && (kind == "fell" || kind == "do" && matches!(args.first().and_then(Value::text), Some("belt.arrive" | "flare.come"))) {
            then = Then::Refuge;
        }
        self.tally.facts += 1;
        let ask = self.ask(Asker::Fact { link, n, who: who.clone(), then });
        self.send(ledger, &LedgerDown::Fact { n: ask, id, who, kind, args }, false);
    }

    // -- le grand livre ---------------------------------------------------------------------
    pub(crate) fn ledger_down(&mut self, link: Link) {
        self.books.remove(&link);
        if self.suitor.as_ref().is_some_and(|s| s.link == link) {
            self.suitor = None;
        }
        if self.ledger == Some(link) {
            (self.ledger, self.ledger_gone) = (None, self.now);
            for n in self.asks.keys().copied().collect::<Vec<_>>() {
                self.ask_late(n);
            }
        }
    }

    /// Le grand livre que nous écoutons désormais. Il a peut-être redémarré : on lui redit qui existe, qui est là, avec qui et où.
    pub(crate) fn adopt_ledger(&mut self, link: Link, boot: u64) {
        if let Some(old) = self.ledger.filter(|old| *old != link) {
            self.send(old, &LedgerDown::Away { why: "Un grand livre plus récent prend la banque".into() }, false);
            self.cut(old);
        }
        if boot != self.ledger_boot {
            self.ledger_boot = boot;
            self.world.clear(); // ce que l'ancien disait du monde ne vaut plus, le nouveau va tout redire
            for run in self.runs.keys().cloned().collect::<Vec<_>>() {
                self.run_over(&run); // celles qu'il tient vraiment, il va les redire
            }
        }
        self.ledger = Some(link);
        let everyone: Vec<String> = self.people.keys().cloned().collect();
        for who in &everyone {
            self.tell_known(link, who); // tous d'abord : aucun nom ne doit être repris entre-temps
        }
        for who in everyone {
            if self.people.get(&who).is_some_and(|p| p.client.is_some() || p.seat.here().is_some()) {
                let party = self.bonds(&who).party;
                self.send(link, &LedgerDown::Online { who: who.clone() }, false);
                self.send(link, &LedgerDown::Party { who: who.clone(), party }, false);
                self.tell_place(&who, false);
            }
        }
        self.publish("ledger".into(), Value::Int(boot as i64));
        for account in self.accounts.iter().filter(|(_, a)| a.wish.is_some()).map(|(id, _)| id.clone()).collect::<Vec<_>>() {
            self.pick(&account);
        }
    }

    pub(crate) fn from_ledger(&mut self, link: Link, msg: LedgerUp) {
        if let Some(seen) = self.books.get_mut(&link) {
            *seen = self.now;
        }
        if let LedgerUp::Here { contract, boot, past } = msg {
            self.ledger_here(link, contract, boot, past);
            return;
        }
        let Some(msg) = self.hold(link, msg) else { return };
        if self.ledger != Some(link) {
            return; // il n'a pas dit qui il est : rien d'autre n'a de sens
        }
        match msg {
            LedgerUp::Here { .. } | LedgerUp::Beat => {}
            LedgerUp::Did { n, ok, result, why } => match self.answered(n) {
                Some(Asker::Act { account, key }) => self.tell_account(&account, &ClientDown::Done { key, ok, result, why }),
                Some(Asker::View { account, n }) => self.tell_account(&account, &ClientDown::Answer { n, ok, result, why }),
                Some(Asker::Pick { account, who }) => self.picked(&account, &who, ok, &why),
                Some(Asker::Team { ask }) => self.out.push(Action::Ordered { ask, ok, why }),
                Some(Asker::Fact { link, n, who, then }) => {
                    match then {
                        Then::Moved(zone) if ok => self.moved_to(&who, &zone, self.now),
                        Then::Refuge if ok => {
                            let until = self.now + REFUGE;
                            let zone = result.text().or_else(|| result.field("wake").and_then(Value::text));
                            if let (Some(zone), Some(p)) = (zone, self.people.get_mut(&who)) {
                                p.refuge = Some((zone.to_owned(), until));
                            }
                        }
                        _ => {}
                    }
                    if self.links.contains_key(&link) {
                        self.send(link, &ZoneDown::Noted { n, ok, result, why }, false);
                    }
                }
                None => {}
            },
            LedgerUp::Hero { who, account, hero } => self.hero(&who, account, hero),
            LedgerUp::Erased { who } => self.erase(&who),
            LedgerUp::Ties { who, guild, party_open_ms, guild_open_ms } => {
                let Some(p) = self.people.get_mut(&who) else { return };
                (p.party_open, p.guild_open, p.tied) = (party_open_ms, guild_open_ms, true);
                self.join_guild(&who, &guild);
                self.tell_bonds(&who);
            }
            LedgerUp::Shut { who, muted, blocked, voice, foes, silent_ms } => {
                let [muted, blocked] = [muted, blocked].map(|list| list.iter().map(|account| self.number_of(account)).collect());
                if let Some(p) = self.people.get_mut(&who) {
                    (p.muted, p.blocked, p.shut) = (muted, blocked, true);
                    (p.voice.on, p.voice.foes, p.voice.silent) = (voice, foes, silent_ms);
                }
                self.retune(&who);
            }
            LedgerUp::Run { run, dungeon, members, fresh } => {
                let r = self.runs.entry(run.clone()).or_insert_with(|| Run { dungeon, members: Default::default(), scene: None, fetch: fresh, over: false });
                r.members = members.into_iter().collect();
                r.over = false;
                self.usher(&run);
                // Avant le réveil, on attend : un serveur encore muet a peut-être déjà cette salle.
                if fresh && self.awake() && !self.open_run(&run) {
                    for who in self.runs[&run].members.clone() {
                        self.notice(&who, Tone::Travel, "Toutes les salles sont prises. Ton donjon s’ouvrira dès qu’une place se libère.");
                    }
                }
            }
            LedgerUp::Over { run } => self.run_over(&run),
            LedgerUp::World { topic, value } => self.publish(topic, value),
            LedgerUp::Join { who, with } => self.unite(&who, &with),
            LedgerUp::Tell { who, kind, value } => self.tell(&who, &ClientDown::News { kind, value }),
            LedgerUp::Cry { kind, value } => self.cry(&ClientDown::News { kind, value }, true),
            LedgerUp::Alarm { text } => self.signal("", "grand livre", text),
            LedgerUp::Blame { by, who, at_ms, channel } => self.blamed(by, who, at_ms, channel),
        }
    }

    /// Dit une chose du monde à tous les serveurs de zone, et la garde pour ceux qui viendront.
    fn publish(&mut self, topic: String, value: Value) {
        for zone in self.zones.keys().cloned().collect::<Vec<_>>() {
            self.to_zone(&zone, &ZoneDown::World { topic: topic.clone(), value: value.clone() });
        }
        self.world.insert(topic, value);
    }

    /// Qui a quitté l'expédition sans prendre la porte est encore dans sa salle : il en sort, et le combat continue sans lui.
    fn usher(&mut self, run: &str) {
        let Some(r) = self.runs.get(run) else { return };
        let Some(scene) = r.scene.and_then(|s| self.scenes.get(&s)) else { return };
        let strangers: Vec<String> = scene.people.iter().filter(|w| !r.members.contains(*w)).cloned().collect();
        let zone = scene.zone.clone();
        for who in strangers {
            let Some(epoch) = self.people.get(&who).map(|p| p.epoch) else { continue };
            self.door(&zone, &who, epoch, "exit");
        }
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

    /// La fiche d'un personnage, dite par le grand livre : à sa demande, ou parce qu'elle a changé.
    fn hero(&mut self, who: &str, account: String, hero: Hero) {
        let owner = self.seal.owner(&account);
        let p = self.person_or_new(who, owner);
        if p.owner != owner {
            self.signal(who, "grand livre", "ce personnage est déjà connu sous un autre compte");
            return;
        }
        let fresh = p.hero != hero;
        (p.account, p.card) = (account, SAID);
        let zone = p.seat.scene().and_then(|s| self.scenes.get(&s)).map(|s| s.zone.clone());
        self.set_hero(who, hero.clone());
        if let Some(zone) = zone.filter(|_| fresh) {
            self.to_zone(&zone, &ZoneDown::Hero { who: who.to_owned(), hero });
        }
    }
    /// Un grand livre qui vient de naître ne connaît personne. Le compte manque si son jeu n'est pas revenu depuis notre propre
    /// démarrage : il le saura quand il reviendra.
    pub(crate) fn tell_known(&mut self, ledger: Link, who: &str) {
        let Some(p) = self.people.get(who).filter(|p| !p.hero.name.is_empty()) else { return };
        let msg = LedgerDown::Known { who: who.to_owned(), account: p.account.clone(), hero: p.hero.clone() };
        self.send(ledger, &msg, false);
    }

    /// Dit au grand livre où se trouve cette personne, vu du Royaume. Avant le réveil nous n'en savons rien de sûr. `out` : elle
    /// vient de sortir de son donjon par la porte, de son plein gré.
    pub(crate) fn tell_place(&mut self, who: &str, out: bool) {
        let Some(link) = self.ledger.filter(|_| self.awake()) else { return };
        let at = self.people.get(who).and_then(|p| p.seat.here()).and_then(|s| self.scenes.get(&s));
        let (region, run) = at.map_or_else(Default::default, |s| (self.rules.regions[s.region].id.clone(), s.run.clone()));
        self.send(link, &LedgerDown::Place { who: who.to_owned(), region, run, out }, false);
    }
}
