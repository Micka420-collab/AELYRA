//! Les grands livres d'essai. Comme le vrai : une clé n'a d'effet qu'une fois, rien n'est écrit sur un disque, et chaque
//! naissance se note à côté du verrou de la machine. Il y a deux machines, et une seule banque.
use super::*;
use people::{account_of, hero_of};

#[derive(Default)]
pub(crate) struct Bank {
    alive: bool,
    pub life: u32,
    pub link: Option<Link>,
    /// Le lien où il a dit qui il est : avant, il ne dit rien d'autre.
    pub here: Option<Link>,
    /// Naissance donnée par le Royaume, et toutes celles de cette machine avant elle.
    boot: Option<u64>,
    past: Vec<u64>,
    /// Le Royaume lui a déjà confié la banque dans cette vie.
    trusted: bool,
    pub paused: Option<Vec<Ev>>,
    pub books: Books,
}

#[derive(Default)]
pub(crate) struct Books {
    done: HashMap<(String, String), String>,
    /// Demandes refusées : elles le restent, même si la même clé revient quand elle aurait pu passer.
    turned: BTreeSet<(String, String)>,
    pub deeds: BTreeMap<String, u32>,
    pub party: HashMap<String, u64>,
    pub place: HashMap<String, (String, String)>,
    runs: BTreeMap<String, BTreeSet<String>>,
    over: BTreeSet<String>,
    /// Écoles changées en jeu, qu'un autre grand livre ne peut apprendre que du Royaume.
    schools: HashMap<String, String>,
    /// Guilde, sourdines, blocages et réglages de voix. Un autre grand livre n'en saura rien.
    pub moods: HashMap<String, air::Mood>,
    /// Voix signalées que l'équipe n'a pas encore jugées, redites à chaque nouveau lien.
    blames: Vec<LedgerUp>,
    count: u64,
}
impl Books {
    fn record(&mut self, who: String, key: String, deed: &str) {
        if self.done.insert((who, key), deed.to_owned()).is_none() {
            *self.deeds.entry(deed.to_owned()).or_default() += 1;
        }
    }
    pub fn hero(&self, who: &str) -> Hero {
        let hero = hero_of(who);
        Hero { school: self.schools.get(who).cloned().unwrap_or(hero.school), ..hero }
    }
    pub fn mood(&mut self, who: &str) -> &mut air::Mood {
        self.moods.entry(who.to_owned()).or_insert_with(|| air::Mood::first(who))
    }
    fn run(&self, run: &str) -> LedgerUp {
        let members = self.runs.get(run).into_iter().flatten().cloned().collect();
        LedgerUp::Run { run: run.to_owned(), dungeon: "essai".into(), members, fresh: false }
    }
}

impl Storm {
    pub(crate) fn bank_birth(&mut self, b: usize) {
        if self.banks[b].alive {
            return;
        }
        let forgets = self.rng.chance(0.2);
        let bank = &mut self.banks[b];
        if forgets {
            bank.past.clear();
        }
        let past = std::mem::take(&mut bank.past);
        *bank = Bank { alive: true, life: bank.life + 1, past, ..Bank::default() };
        let life = bank.life;
        self.note(|| format!("grand livre {b} : démarrage {life}"));
        self.push(50, Ev::BankDial { b, life });
    }
    pub(crate) fn bank_dial(&mut self, b: usize, life: u32) {
        let bank = &self.banks[b];
        if bank.life != life || !bank.alive || bank.link.is_some() {
            return;
        }
        if self.realm.is_none() {
            self.push(1000, Ev::BankDial { b, life });
            return;
        }
        let link = self.pipe(Peer::Bank(b));
        self.banks[b].link = Some(link);
        self.realm_event(Event::Ledger { link });
    }
    pub(crate) fn bank_redial(&mut self, b: usize, low: Ms, high: Ms) {
        let (life, wait) = (self.banks[b].life, self.rng.within(low, high));
        self.push(wait, Ev::BankDial { b, life });
    }
    pub(crate) fn bank_resume(&mut self, b: usize, life: u32) {
        if self.banks[b].life != life {
            return;
        }
        for ev in self.banks[b].paused.take().into_iter().flatten() {
            self.play(ev);
        }
    }
    pub(crate) fn bank_freeze(&mut self, b: usize, wait: Ms) {
        if self.banks[b].alive && self.banks[b].paused.is_none() {
            self.note(|| format!("grand livre {b} : figé {wait} ms"));
            self.score.ledger_pauses += 1;
            self.banks[b].paused = Some(vec![]);
            let life = self.banks[b].life;
            self.push(wait, Ev::BankResume { b, life });
        }
    }
    /// Il meurt avec tout ce qu'il savait.
    pub(crate) fn bank_crash(&mut self, b: usize) {
        if !self.banks[b].alive {
            return;
        }
        self.note(|| format!("grand livre {b} : mort du processus"));
        if let Some(link) = self.banks[b].link.take() {
            self.cut(link);
        }
        self.twice(b);
        let bank = &mut self.banks[b];
        *bank = Bank { life: bank.life + 1, past: std::mem::take(&mut bank.past), ..Bank::default() };
    }
    /// Un même geste compté deux fois dans les livres d'une même vie.
    pub(crate) fn twice(&mut self, b: usize) {
        if let Some((deed, n)) = self.banks[b].books.deeds.iter().find(|(_, n)| **n != 1) {
            let why = format!("{deed} compté {n} fois");
            self.fail(why);
        }
    }

    /// Ce que le Royaume dit à un grand livre, au moment où il le décide. S'il lui confie la banque, l'autre doit être mort, ou
    /// muet depuis plus longtemps que le plus court des baux.
    pub(crate) fn told_bank(&mut self, b: usize, bytes: &[u8]) {
        let Ok(msg) = LedgerDown::decode(bytes) else { return self.fail("message illisible pour le grand livre".into()) };
        if matches!(msg, LedgerDown::Hello { .. } | LedgerDown::Away { .. } | LedgerDown::Clock { .. }) {
            return;
        }
        if let LedgerDown::Act { who, key, command, args, recall, .. } = &msg
            && command == "voice.report"
        {
            self.judged(who, key, args, *recall);
        }
        let me = (b, self.banks[b].life);
        if self.charge == Some(me) {
            return;
        }
        if let Some((old, life)) = self.charge {
            // Sur une même machine, le verrou n'a qu'un porteur : l'ancien est mort.
            if old != b && self.now < self.heard_at + 30_000 {
                self.fail(format!("la banque passe de {old} à {b} alors que le premier parlait il y a {} ms : {msg:?}", self.now - self.heard_at));
            }
            self.note(|| format!("la banque passe de {old} (vie {life}) à {b}"));
            self.score.ledger_changes += 1;
            self.refused.clear(); // ce que l'ancien avait refusé, le nouveau ne le sait pas
        }
        (self.charge, self.heard_at) = (Some(me), self.now);
    }

    pub(crate) fn to_bank(&mut self, b: usize, link: Link, bytes: &[u8]) {
        if self.banks[b].link != Some(link) {
            return;
        }
        let Ok(msg) = LedgerDown::decode(bytes) else { return };
        let poor = self.rng.within(0, 9) == 0; // comme une bourse vide : la même demande passerait peut-être un instant plus tard
        // Comme une fusée qui trouve son renfort : la règle réunit deux personnes, même si l'une vient de partir.
        let friend = self.rng.chance(0.03).then(|| self.rng.below(self.clients.len() as u64) as usize).map(|c| self.clients[c].who().clone());
        let mut out = vec![];
        let mut bad = None;
        let bank = &mut self.banks[b];
        let k = &mut bank.books;
        bank.trusted |= !matches!(msg, LedgerDown::Hello { .. } | LedgerDown::Away { .. } | LedgerDown::Clock { .. });
        match msg {
            LedgerDown::Hello { birth, .. } => {
                let boot = *bank.boot.get_or_insert(birth);
                let past: Vec<u64> = bank.past.iter().copied().filter(|p| *p != boot).collect();
                if !bank.past.contains(&boot) {
                    bank.past.push(boot);
                    bank.past.drain(..bank.past.len().saturating_sub(16));
                }
                out.push(LedgerUp::Here { contract: CONTRACT, boot, past: past[past.len().saturating_sub(16)..].to_vec() });
                bank.here = Some(link);
                // Ce qu'il sait déjà des expéditions, sans rouvrir ce qui est fini.
                out.extend(k.runs.keys().map(|run| k.run(run)));
                out.extend(k.over.iter().map(|run| LedgerUp::Over { run: run.clone() }));
                out.extend(k.blames.iter().cloned());
            }
            LedgerDown::Away { .. } => {
                // Refusé sans avoir jamais servi : un autre numéro, plus récent, passera peut-être. Sinon, il reste à l'écart.
                let (low, high) = if bank.trusted { (60_000, 65_000) } else { (5000, 15_000) };
                if !bank.trusted {
                    bank.boot = None;
                }
                bank.link = None;
                self.peer_closes(link);
                self.bank_redial(b, low, high);
                return;
            }
            LedgerDown::Act { n, who, key, command, args, recall } if command == "voice.report" => {
                let one = (who, key);
                let known = k.done.contains_key(&one);
                let ok = known || !(recall || poor || k.turned.contains(&one));
                if let ([Value::Text(him), Value::Int(at), Value::Text(on), ..], true) = (args.as_slice(), ok && !known) {
                    let channel = VoiceChannel::ALL.into_iter().find(|c| c.name() == on).unwrap_or(VoiceChannel::Near);
                    let blame = LedgerUp::Blame { by: one.0.clone(), who: him.clone(), at_ms: *at as Ms, channel };
                    k.blames.push(blame.clone());
                    out.push(blame); // avant la réponse : « c'est signalé » ne se dit pas avant que ce soit vrai
                }
                if ok {
                    k.done.insert(one, String::new());
                } else {
                    k.turned.insert(one);
                }
                out.push(LedgerUp::Did { n, ok, result: Value::Null, why: String::new() });
            }
            LedgerDown::Act { n, who, key, args, recall, .. } => {
                let deed = args.first().and_then(Value::text).unwrap_or_default().to_owned();
                let one = (who, key);
                let ok = k.done.contains_key(&one) || !(recall || poor || k.turned.contains(&one));
                if ok {
                    if let Some(friend) = friend {
                        out.push(LedgerUp::Join { who: friend, with: one.0.clone() });
                    }
                    self.recorded.insert(deed.clone());
                    k.record(one.0, one.1, &deed);
                } else {
                    k.turned.insert(one);
                }
                out.push(LedgerUp::Did { n, ok, result: Value::Null, why: String::new() });
            }
            LedgerDown::Fact { n, id, who, kind, args } => {
                let word = args.first().and_then(Value::text).unwrap_or_default().to_owned();
                let mut ok = true;
                let mut then = vec![];
                match kind.as_str() {
                    _ if word == FORGED => bad = Some(format!("un fait inventé arrive au grand livre : {kind} de {who}")),
                    "slain" => {
                        self.recorded.insert(word.clone());
                        k.record(who, id, &word);
                    }
                    "school" => {
                        if k.done.insert((who.clone(), id), word.clone()).is_none() {
                            k.schools.insert(who.clone(), word);
                            then.push(LedgerUp::Hero { account: account_of(&who), hero: k.hero(&who), who });
                        }
                    }
                    "enter" => {
                        let party = k.party.get(&who).copied().unwrap_or(0);
                        let mut team: BTreeSet<String> = k.party.iter().filter(|(_, p)| party != 0 && **p == party).map(|(w, _)| w.clone()).take(8).collect();
                        team.insert(who.clone());
                        ok = !k.done.contains_key(&(who.clone(), id.clone())) && !k.runs.values().any(|m| m.iter().any(|w| team.contains(w)));
                        if ok {
                            k.count += 1;
                            // La naissance dans le nom : un grand livre qui a tout oublié ne redonne pas le nom d'une salle encore ouverte.
                            let run = format!("r{}-{}", bank.boot.unwrap_or(0) % 1_000_000, k.count);
                            k.done.insert((who, id), run.clone());
                            k.runs.insert(run.clone(), team.clone());
                            self.teams.insert(run.clone(), team.clone());
                            self.score.runs += 1;
                            then.push(LedgerUp::Run { run, dungeon: "essai".into(), members: team.into_iter().collect(), fresh: true });
                        }
                    }
                    _ => bad = Some(format!("fait inconnu : {kind}")),
                }
                out.push(LedgerUp::Did { n, ok, result: Value::Null, why: String::new() });
                out.append(&mut then);
            }
            LedgerDown::Ask { n, .. } => out.push(LedgerUp::Did { n, ok: true, result: Value::Null, why: String::new() }),
            LedgerDown::Pick { n, account, who } => {
                let ok = account_of(&who) == account;
                if ok {
                    out.push(LedgerUp::Hero { hero: k.hero(&who), who, account });
                }
                out.push(LedgerUp::Did { n, ok, result: Value::Null, why: String::new() });
            }
            LedgerDown::Party { who, party } => {
                k.party.insert(who, party);
            }
            LedgerDown::Place { who, region, run, out: left } => {
                k.place.insert(who.clone(), (region, run.clone()));
                // Ressorti par la porte, de son plein gré : l'expédition est finie pour cette personne.
                let over: Vec<String> = k.runs.iter().filter(|(r, m)| left && **r != run && m.contains(&who)).map(|(r, _)| r.clone()).collect();
                for r in over {
                    k.runs.entry(r.clone()).or_default().remove(&who);
                    out.push(k.run(&r));
                    if k.runs[&r].is_empty() {
                        k.runs.remove(&r);
                        k.over.insert(r.clone());
                        out.push(LedgerUp::Over { run: r });
                    }
                }
            }
            LedgerDown::Known { who, account, hero } => {
                if hero.name != hero_of(&who).name || !(account.is_empty() || account == account_of(&who)) {
                    bad = Some(format!("{who} est présenté au grand livre comme {account:?} {hero:?}"));
                }
                // La fiche du grand livre fait foi. Si l'arme en main n'est pas de cette école, le serveur de zone le redira.
                match k.schools.get(&who) {
                    None => drop(k.schools.insert(who, hero.school)),
                    Some(mine) if *mine == hero.school => {}
                    Some(mine) => out.push(LedgerUp::Hero { account: account_of(&who), hero: Hero { school: mine.clone(), ..hero }, who }),
                }
            }
            LedgerDown::Online { who } => {
                let m = k.mood(&who);
                out.extend([m.ties(&who), m.shut(&who)]);
            }
            LedgerDown::Order { n, args, .. } => {
                // « voice.decide » : qui, combien d'heures de silence, puis ce qui nomme la décision. Les autres n'ont que leur nom.
                if let [Value::Text(who), Value::Int(hours), _] = args.as_slice()
                    && !poor
                {
                    let m = k.mood(who);
                    m.silent = if *hours == 0 { 0 } else { self.now + *hours as Ms * 3_600_000 };
                    out.push(m.shut(who));
                    k.blames.retain(|b| !matches!(b, LedgerUp::Blame { who: him, .. } if account_of(him) == account_of(who)));
                }
                let deed = args.last().and_then(Value::text).unwrap_or_default().to_owned();
                *k.deeds.entry(deed.clone()).or_default() += 1; // sans clé : le Royaume ne la dit qu'une fois
                self.recorded.insert(deed);
                out.push(LedgerUp::Did { n, ok: !poor, result: Value::Null, why: String::new() });
            }
            LedgerDown::Clock { .. } => out.push(LedgerUp::Beat),
        }
        if let Some(why) = bad {
            self.fail(why);
        }
        for m in out {
            match m.encode() {
                Ok(bytes) => self.up_send(link, bytes),
                Err(why) => self.fail(format!("grand livre : {why}")),
            }
        }
    }
}
