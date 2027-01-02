//! Les joueurs : chacun a un compte et deux personnages, dont un seul à la fois dans le monde.
use super::*;

pub(crate) struct Act {
    deed: String,
    /// Personnage au nom de qui elle est faite. Aucun : elle parle du compte.
    hero: Option<usize>,
}

#[derive(Default)]
pub(crate) struct Client {
    pub account: String,
    pub heroes: [String; 2],
    /// Celui que la personne veut jouer.
    pub mine: usize,
    pub link: Option<Link>,
    pub dial_at: Ms,
    enter_at: Ms,
    /// Le Royaume a dit sur cette connexion que ce personnage est en jeu.
    playing: bool,
    pub want: bool,
    rest_until: Ms,
    /// Connexion de jeu : (processus, sa vie, numéro).
    pub game: Option<(usize, u32, u32)>,
    pub login: Option<u32>,
    region: String,
    pub acts: BTreeMap<String, Act>,
    invited: Option<String>,
}
impl Client {
    pub fn new(c: usize) -> Self {
        Self { account: format!("compte {c}"), heroes: [format!("c:p{c}"), format!("c:q{c}")], want: true, ..Self::default() }
    }
    pub fn who(&self) -> &String {
        &self.heroes[self.mine]
    }
    /// Réponses encore attendues par ce qui est en jeu.
    pub fn waiting(&self) -> usize {
        self.acts.values().filter(|a| a.hero.is_none_or(|h| h == self.mine)).count()
    }
}
pub(crate) fn account_of(who: &str) -> String {
    format!("compte {}", &who[3..])
}
pub(crate) fn sibling(who: &str) -> String {
    format!("c:{}{}", if who.as_bytes()[2] == b'p' { 'q' } else { 'p' }, &who[3..])
}
pub(crate) fn hero_of(who: &str) -> Hero {
    Hero { name: format!("Nom {}", &who[2..]), body: "blade".into(), school: "blade".into(), voie: "kwang".into(), look: vec![] }
}

impl Storm {
    pub(crate) fn tell(&mut self, c: usize, msg: ClientUp) {
        if let (Some(link), Ok(bytes)) = (self.clients[c].link, msg.encode()) {
            self.up_send(link, bytes);
        }
    }
    fn new_act(&mut self, c: usize, hero: Option<usize>) {
        self.deeds += 1;
        self.score.acts += 1;
        let key = format!("{}:{}", (self.now - OPENED) / 86_400_000, self.deeds);
        self.clients[c].acts.insert(key.clone(), Act { deed: format!("a{}", self.deeds), hero });
        self.resend(c, key);
    }
    /// Une demande ne part qu'au nom du personnage qui l'a faite : reprise par l'autre, elle compterait deux fois.
    pub(crate) fn resend(&mut self, c: usize, key: String) {
        let k = &self.clients[c];
        let Some(act) = k.acts.get(&key).filter(|a| a.hero.is_none_or(|h| h == k.mine && k.playing)) else { return };
        let (command, args) = (if act.hero.is_some() { "essai" } else { "hero.create" }, vec![act.deed.as_str().into()]);
        self.tell(c, ClientUp::Act { key, command: command.into(), args });
    }
    /// Tout ce qui n'a pas eu de réponse repart avec la même clé.
    fn resend_all(&mut self, c: usize, of_hero: bool) {
        let keys: Vec<String> = self.clients[c].acts.iter().filter(|(_, a)| a.hero.is_some() == of_hero).map(|(k, _)| k.clone()).collect();
        keys.into_iter().for_each(|k| self.resend(c, k));
    }
    fn hang_up(&mut self, c: usize, low: Ms, high: Ms, politely: bool) {
        if let Some((h, life, conn)) = self.clients[c].game.take() {
            let lag = self.rng.within(low, high);
            self.push(lag, Ev::HangUp { h, life, conn, politely });
        }
    }
    /// Retour au salon pour jouer l'autre personnage : une nouvelle connexion, jamais un changement en cours de partie.
    fn swap(&mut self, c: usize) {
        self.score.swaps += 1;
        if self.rng.chance(0.7) {
            self.tell(c, ClientUp::Leave);
        }
        if let Some(link) = self.clients[c].link.take() {
            self.peer_closes(link);
        }
        let at = self.now + self.rng.within(200, 3000);
        let k = &mut self.clients[c];
        (k.mine, k.dial_at, k.playing, k.login, k.invited) = (1 - k.mine, at, false, None, None);
    }

    pub(crate) fn client_step(&mut self, c: usize) {
        let calm = self.now >= self.calm_at;
        let pause = if calm { self.rng.within(300, 1500) } else { self.rng.within(100, 2500) };
        self.push(pause, Ev::Step { c });
        if self.clients[c].link.is_none() {
            if self.now >= self.clients[c].dial_at && self.realm.is_some() {
                let link = self.pipe(Peer::Client(c));
                let k = &mut self.clients[c];
                (k.link, k.enter_at, k.playing) = (Some(link), 0, false);
                let account = k.account.clone();
                self.realm_event(Event::Client { link, account });
            }
            return;
        }
        if !self.clients[c].want {
            if calm || self.now >= self.clients[c].rest_until {
                self.clients[c].want = true;
                if !calm && self.rng.chance(0.4) {
                    self.swap(c);
                    return;
                }
            }
            self.tell(c, ClientUp::Ping { t: 0 });
            return;
        }
        // Sans connexion de jeu, il faut une place. Avec, il faut redire qui joue : cette connexion au Royaume est peut-être neuve.
        let k = &self.clients[c];
        let lost = k.game.is_none() && k.login.is_none();
        if (lost || !k.playing) && self.now >= k.enter_at {
            self.clients[c].enter_at = self.now + self.rng.within(4000, 9000);
            // De temps en temps, le personnage d'un autre : la porte doit rester fermée.
            let who = if !calm && self.rng.chance(0.03) { format!("c:p{}", (c + 1) % self.clients.len()) } else { self.clients[c].who().clone() };
            self.tell(c, ClientUp::Enter { who });
            return;
        }
        let Some((h, life, conn)) = self.clients[c].game else {
            self.tell(c, ClientUp::Ping { t: 0 });
            return;
        };
        if self.hosts[h].life != life || self.hosts[h].paused.is_some() {
            self.tell(c, ClientUp::Ping { t: 0 });
            return; // son jeu ne reçoit plus rien ; il le saura bientôt
        }
        let fighting = !calm && self.rng.chance(0.2);
        self.host(h, |t, _| t.work(conn, fighting));
        let who = self.clients[c].who().clone();
        if let Some(l) = self.hosts[h].living().into_iter().find(|l| l.who == who && l.body == Some(conn)) {
            let peak = self.peak.entry(who.clone()).or_default();
            peak.steps = peak.steps.max(l.steps);
        }
        let quiet = self.now >= self.calm_at + self.cfg.calm / 2;
        match self.rng.below(if quiet { 12 } else { 100 }) {
            0..12 => self.tell(c, ClientUp::Ping { t: 1 }),
            12..38 => {
                self.deeds += 1;
                let deed = format!("f{}", self.deeds);
                if self.host(h, |t, now| t.fact(now, conn, "slain", &deed)).is_some_and(|n| n > 0) {
                    self.score.facts += 1;
                    self.owed.insert(deed, (who, h, life));
                }
            }
            38..40 => {
                let school = ["blade", "axe", "staff", "necromancer", "bow"][self.rng.below(5) as usize];
                self.host(h, |t, now| t.fact(now, conn, "school", school));
            }
            40..58 => self.through_a_door(c, h, conn),
            58..71 if self.clients[c].waiting() < self.rules.in_flight as usize => {
                let mine = self.clients[c].mine;
                self.new_act(c, Some(mine));
            }
            71 if self.clients[c].waiting() < 4 => self.new_act(c, None),
            72..76 => {
                let other = self.rng.below(self.clients.len() as u64) as usize;
                let name = format!("nom {}", self.clients[other].who()[2..].to_uppercase());
                self.tell(c, ClientUp::Party { act: PartyAct::Invite, who: name });
            }
            76..79 => {
                if let Some(from) = self.clients[c].invited.take() {
                    let act = if self.rng.chance(0.8) { PartyAct::Accept } else { PartyAct::Decline };
                    self.tell(c, ClientUp::Party { act, who: from });
                }
            }
            79 => self.tell(c, ClientUp::Party { act: PartyAct::Leave, who: String::new() }),
            80 => self.tell(c, ClientUp::Join),
            81..86 => {
                let channel = [Channel::Near, Channel::Zone, Channel::Party, Channel::Guild, Channel::Trade][self.rng.below(5) as usize];
                self.tell(c, ClientUp::Say { channel, to: String::new(), text: "Bonjour à toutes et à tous".into() });
            }
            86 => {
                self.host(h, |t, now| t.fact(now, conn, "enter", "essai"));
            }
            87..89 if !calm => {
                // Quitte le jeu proprement, puis revient plus tard.
                self.clients[c].want = false;
                self.clients[c].rest_until = self.now + self.rng.within(1000, 90_000);
                self.hang_up(c, 1, 100, true);
            }
            89..92 if !calm => self.hang_up(c, 1, 12_000, false), // la connexion de jeu tombe seule : le serveur l'apprend plus tard
            92 if !calm => {
                if let Some(link) = self.clients[c].link {
                    self.cut(link);
                }
            }
            93 if !calm => {
                // Le jeu plante : tout tombe d'un coup.
                self.hang_up(c, 1000, 15_000, false);
                if let Some(link) = self.clients[c].link {
                    self.cut(link);
                }
            }
            94 => self.tell(c, ClientUp::Enter { who }), // redemande une place alors qu'il en a une
            95 if !calm => {
                // Change de personnage sans rien attendre : l'autre ne doit entrer qu'une fois celui-ci sorti du monde.
                let politely = self.rng.chance(0.7);
                self.hang_up(c, 1, if politely { 100 } else { 12_000 }, politely);
                self.swap(c);
            }
            _ => {}
        }
    }
    fn through_a_door(&mut self, c: usize, h: usize, conn: u32) {
        let here = self.clients[c].region.clone();
        let Some(r) = self.rules.region(&here) else { return };
        let mut doors: Vec<String> = self.rules.doors.iter().filter(|d| d.a == r || d.b == r).map(|d| d.id.clone()).collect();
        doors.push("run".into());
        if r == self.rules.instance {
            doors = vec!["exit".into()];
        }
        if self.rules.regions[r].walker.is_some() {
            doors.extend(self.rules.regions.iter().filter(|x| x.walker.is_some() && x.id != here).map(|x| format!("hand:{}", x.id)));
        }
        if let Some(door) = self.rng.pick(&doors).cloned() {
            self.host(h, |t, now| t.door(now, conn, &door));
        }
    }

    /// Ce que le Royaume dit à un joueur, au moment où il le décide.
    pub(crate) fn told_client(&mut self, c: usize, bytes: &[u8]) {
        let shut = |who: &str| self.shut.get(who).is_some_and(|(until, _)| *until > self.now);
        let account = &self.clients[c].account;
        let let_in = match ClientDown::decode(bytes) {
            Ok(ClientDown::Welcome { .. }) if shut(&format!("@{account}")) => account.clone(),
            Ok(ClientDown::Playing { who, .. }) if shut(&who) => who,
            _ => return,
        };
        self.fail(format!("{let_in} entre alors que l’équipe lui ferme la porte"));
    }
    pub(crate) fn to_client(&mut self, c: usize, link: Link, bytes: &[u8]) {
        if self.clients[c].link != Some(link) {
            return;
        }
        let Ok(msg) = ClientDown::decode(bytes) else {
            self.fail("message illisible pour un joueur".into());
            return;
        };
        match msg {
            ClientDown::Welcome { .. } => self.resend_all(c, false),
            ClientDown::Playing { who, name } => {
                if who != *self.clients[c].who() || name != hero_of(&who).name {
                    self.fail(format!("{} joue {who}, « {name} »", self.clients[c].account));
                }
                self.clients[c].playing = true;
                self.resend_all(c, true);
            }
            ClientDown::Refused { what, .. } if what == "enter" => self.clients[c].enter_at = self.now + self.rng.within(1000, 3000),
            ClientDown::Seat { port, ticket, .. } if self.clients[c].want => {
                self.conns += 1;
                let conn = self.conns;
                self.clients[c].login = Some(conn);
                let lag = if self.now < self.calm_at && self.rng.chance(0.05) { self.rng.within(1000, 100_000) } else { self.rng.within(20, 400) };
                self.push(lag, Ev::Login { c, port, ticket, conn });
            }
            ClientDown::Placed { region, .. } => self.clients[c].region = region,
            ClientDown::Done { key, ok, .. } => {
                if let Some(act) = self.clients[c].acts.remove(&key) {
                    if ok {
                        self.acked.insert(act.deed);
                    } else {
                        self.refused.insert(act.deed); // on lui a dit que rien n'avait changé
                    }
                }
            }
            ClientDown::Again { key, wait_ms } => self.push(wait_ms.into(), Ev::Resend { c, key }),
            ClientDown::Invited { who, .. } => self.clients[c].invited = Some(who),
            ClientDown::Closed { why: End::Flood, .. } => self.fail(format!("{} pris pour un robot", self.clients[c].account)),
            _ => {}
        }
    }
    pub(crate) fn login(&mut self, c: usize, port: u16, ticket: [u8; 16], conn: u32) {
        if self.clients[c].login != Some(conn) {
            return; // un ticket plus récent est arrivé entre-temps
        }
        self.clients[c].login = None;
        let h = (port - 7000) as usize;
        if !self.clients[c].want || !self.hosts[h].runs() || self.rng.chance(0.04) {
            return;
        }
        if self.host(h, |t, now| t.login(now, &ticket, conn)) != Some(true) {
            return;
        }
        self.clients[c].game = Some((h, self.hosts[h].life, conn));
        self.clients[c].enter_at = self.now + 5000;
        // Le même ticket ne doit jamais servir deux fois, ni ouvrir le personnage d'un autre.
        if self.host(h, |t, now| t.login(now, &ticket, u32::MAX)) == Some(true) {
            self.fail("un ticket a servi deux fois".into());
        }
        if let Some(l) = self.hosts[h].living().into_iter().find(|l| l.body == Some(conn) && l.who != *self.clients[c].who()) {
            self.fail(format!("le ticket de {} ouvre {}", self.clients[c].who(), l.who));
        }
    }
}
