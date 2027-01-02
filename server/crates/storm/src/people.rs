//! Les joueurs : chacun a un compte et deux personnages, dont un seul à la fois dans le monde. Ce qui les relie au Royaume est le
//! vrai lien du jeu ; ici vivent la personne, qui appuie partout, et son écran, qui fait ce que le lien demande.
use super::*;
use aelyra_link::{Event as News, Link as Net};

pub(crate) struct Client {
    pub account: String,
    pub heroes: [String; 2],
    /// Celui que la personne veut jouer.
    pub mine: usize,
    pub net: Net,
    /// La connexion au Royaume que son lien a demandée.
    pub link: Option<Link>,
    /// Elle veut jouer, ou elle se repose jusqu'à cette heure.
    pub want: bool,
    rest_until: Ms,
    /// Le lien s'est arrêté pour de bon, ou a rendu la main : elle réessaie à cette heure.
    retry_at: Ms,
    /// Connexion de jeu : (processus, sa vie, numéro).
    pub game: Option<(usize, u32, u32)>,
    pub login: Option<u32>,
    /// Numéro que le lien a donné à la dernière place, et connexion de jeu qui s'en sert.
    seat: u64,
    region: String,
    /// Demandes sans réponse, et ce que chacune veut faire.
    acts: BTreeMap<String, String>,
    invited: Option<String>,
    pub headset: air::Headset,
}
impl Client {
    pub fn new(c: usize, rng: &mut Rng) -> Self {
        Self {
            account: format!("compte {c}"),
            heroes: [format!("c:p{c}"), format!("c:q{c}")],
            mine: 0,
            net: fresh(rng),
            link: None,
            want: true,
            rest_until: 0,
            retry_at: 0,
            game: None,
            login: None,
            seat: 0,
            region: String::new(),
            acts: BTreeMap::new(),
            invited: None,
            headset: air::Headset::default(),
        }
    }
    pub fn who(&self) -> &String {
        &self.heroes[self.mine]
    }
    /// Réponses encore attendues.
    pub fn waiting(&self) -> usize {
        self.acts.len()
    }
}
/// Un jeu qui vient d'être lancé.
fn fresh(rng: &mut Rng) -> Net {
    let (a, b) = (rng.draw().to_le_bytes(), rng.draw().to_le_bytes());
    Net::new(&std::array::from_fn(|i| if i < 8 { a[i] } else { b[i - 8] }))
}
pub(crate) fn account_of(who: &str) -> String {
    format!("compte {}", &who[3..])
}
pub(crate) fn sibling(who: &str) -> String {
    format!("c:{}{}", if who.as_bytes()[2] == b'p' { 'q' } else { 'p' }, &who[3..])
}
pub(crate) fn hero_of(who: &str) -> Hero {
    Hero { name: format!("Nom {}", &who[2..]), body: "blade".into(), school: "blade".into(), voie: "kwang".into(), look: vec![], level: 1, seen: Value::Null }
}

impl Storm {
    // -- l'écran : il porte ce que dit le lien, et lui rapporte ce qui arrive ------------------------------
    /// Appelle le lien d'un joueur, puis fait ce qu'il demande.
    pub(crate) fn net<T>(&mut self, c: usize, f: impl FnOnce(&mut Net, Ms) -> T) -> T {
        let out = f(&mut self.clients[c].net, self.now);
        self.serve(c);
        out
    }
    fn serve(&mut self, c: usize) {
        loop {
            let now = self.now;
            let k = &mut self.clients[c];
            if let Some(bytes) = k.net.out() {
                if let Some(link) = k.link {
                    self.up_send(link, bytes);
                }
            } else if let Some(news) = k.net.event() {
                self.news(c, news);
            } else if k.net.cut() {
                if let Some(link) = k.link.take() {
                    self.peer_closes(link);
                }
                self.clients[c].net.disconnected(now);
            } else if k.net.dial(now) {
                if self.realm.is_none() {
                    self.clients[c].net.disconnected(now);
                    continue;
                }
                let link = self.pipe(Peer::Client(c));
                let k = &mut self.clients[c];
                k.link = Some(link);
                k.net.connected(now);
                let account = k.account.clone();
                self.realm_event(Event::Client { link, account });
            } else {
                return;
            }
        }
    }
    pub(crate) fn client_pulse(&mut self, c: usize) {
        let pause = self.rng.within(200, 700);
        self.push(pause, Ev::Pulse { c });
        self.net(c, |net, now| net.tick(now));
    }
    fn news(&mut self, c: usize, news: News) {
        match news {
            News::Passport => {
                let lives = if self.rng.chance(0.5) { 0 } else { self.rng.within(60_000, 1_200_000) };
                self.clients[c].net.passport(self.now, b"passeport", lives);
            }
            News::Playing { who, name } => {
                if who != *self.clients[c].who() || name != hero_of(&who).name {
                    self.fail(format!("{} joue {who}, « {name} »", self.clients[c].account));
                }
                self.clients[c].headset.playing = 2 * c + self.clients[c].mine;
            }
            News::Seat { n, port, ticket, .. } => {
                self.conns += 1;
                let conn = self.conns;
                (self.clients[c].login, self.clients[c].seat) = (Some(conn), n);
                let lag = if self.now < self.calm_at && self.rng.chance(0.05) { self.rng.within(1000, 100_000) } else { self.rng.within(20, 400) };
                self.push(lag, Ev::Login { c, port, ticket, conn });
            }
            News::Placed { region, .. } => self.clients[c].region = region,
            News::Lobby { .. } => {
                self.hang_up(c, 1, 100, true);
                let at = self.now + self.rng.within(500, 5000);
                let k = &mut self.clients[c];
                (k.retry_at, k.login, k.invited) = (at, None, None);
            }
            News::Ended { end, .. } => {
                if end != End::Expelled {
                    self.fail(format!("{} renvoyé pour de bon : {end:?}", self.clients[c].account));
                }
                self.clients[c].retry_at = self.now + self.rng.within(500, 20_000);
            }
            News::Done { key, sure, ok, .. } => match self.clients[c].acts.remove(&key) {
                None => self.fail(format!("la demande {key} a deux issues")),
                Some(_) if !sure => {}                     // personne ne sait : ni faite, ni refusée
                Some(deed) if deed.is_empty() && !ok => {} // un signalement refusé : voir `judged`
                Some(deed) if deed.is_empty() => self.reported(&key),
                Some(deed) if ok => drop(self.acked.insert(deed)),
                Some(deed) => drop(self.refused.insert(deed)), // on lui a dit que rien n'avait changé
            },
            News::Invited { who, .. } => self.clients[c].invited = Some(who),
            News::Voice { seat, key, port, .. } => self.voice_place(c, seat, key, port),
            News::Voiceless { why } => self.voiceless(c, why),
            _ => {}
        }
    }
    pub(crate) fn game_lost(&mut self, c: usize, conn: u32) {
        let k = &mut self.clients[c];
        if k.game.is_some_and(|g| g.2 == conn) {
            k.game = None;
        } else if k.login == Some(conn) {
            k.login = None;
        } else {
            return;
        }
        // Une place plus récente attend peut-être déjà : le lien sait que celle-ci ne compte plus.
        let seat = k.seat;
        if k.login.is_none() {
            self.net(c, |net, now| net.game_down(now, seat));
        }
    }

    // -- la personne --------------------------------------------------------------------------------------
    /// Un message que le lien n'enverrait pas : un jeu trafiqué, ou un vieil écran.
    pub(crate) fn tamper(&mut self, c: usize, msg: ClientUp) {
        if let (Some(link), Ok(bytes)) = (self.clients[c].link, msg.encode()) {
            self.up_send(link, bytes);
        }
    }
    fn new_act(&mut self, c: usize, command: &str) {
        self.deeds += 1;
        let deed = format!("a{}", self.deeds);
        let args = [deed.as_str().into()];
        self.act(c, command, deed, &args);
    }
    pub(crate) fn act(&mut self, c: usize, command: &str, deed: String, args: &[Value]) -> Option<String> {
        // La clé est notée avant que le lien ne reparle : une issue peut venir tout de suite.
        let key = self.clients[c].net.act(self.now, command, args);
        if let Some(key) = &key {
            self.score.acts += 1;
            self.clients[c].acts.insert(key.clone(), deed);
        }
        self.serve(c);
        key
    }
    fn hang_up(&mut self, c: usize, low: Ms, high: Ms, politely: bool) {
        if let Some((h, life, conn)) = self.clients[c].game.take() {
            let lag = self.rng.within(low, high);
            self.push(lag, Ev::HangUp { h, life, conn, politely });
        }
    }
    /// L'autre personnage, sans attendre que celui-ci soit sorti du monde.
    fn swap(&mut self, c: usize) {
        self.score.swaps += 1;
        if let Some(link) = self.clients[c].link.filter(|_| self.rng.chance(0.3)) {
            self.cut(link); // parti sans dire au revoir
        }
        self.clients[c].mine = 1 - self.clients[c].mine;
        self.play_mine(c);
    }
    fn play_mine(&mut self, c: usize) {
        let who = self.clients[c].who().clone();
        self.net(c, |net, now| {
            net.open(now);
            net.enter(now, &who);
        });
    }

    pub(crate) fn client_step(&mut self, c: usize) {
        let calm = self.now >= self.calm_at;
        let pause = if calm { self.rng.within(300, 1500) } else { self.rng.within(100, 2500) };
        self.push(pause, Ev::Step { c });
        self.voice_step(c);
        if !self.clients[c].want {
            if calm || self.now >= self.clients[c].rest_until {
                self.clients[c].want = true;
                if !calm && self.rng.chance(0.4) {
                    self.swap(c);
                }
            }
            return;
        }
        // Rendue au choix du personnage, ou jamais entrée : elle appuie à nouveau sur « jouer ». Le lien ignore un doublon.
        if self.now >= self.clients[c].retry_at {
            self.play_mine(c);
        }
        // De temps en temps, le personnage d'un autre : la porte doit rester fermée.
        if !calm && self.rng.chance(0.002) {
            let who = format!("c:p{}", (c + 1) % self.clients.len());
            self.tamper(c, ClientUp::Enter { who });
        }
        let Some((h, life, conn)) = self.clients[c].game else { return };
        if self.hosts[h].life != life || self.hosts[h].paused.is_some() {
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
            0..12 => {}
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
            58..71 => self.new_act(c, "essai"),
            71 => self.new_act(c, "hero.create"),
            72..76 => {
                let other = self.rng.below(self.clients.len() as u64) as usize;
                let name = format!("nom {}", self.clients[other].who()[2..].to_uppercase());
                self.net(c, |net, now| net.party(now, PartyAct::Invite, &name));
            }
            76..79 => {
                if let Some(from) = self.clients[c].invited.take() {
                    let act = if self.rng.chance(0.8) { PartyAct::Accept } else { PartyAct::Decline };
                    self.net(c, |net, now| net.party(now, act, &from));
                }
            }
            79 => drop(self.net(c, |net, now| net.party(now, PartyAct::Leave, ""))),
            80 => drop(self.net(c, |net, now| net.join(now))),
            81..86 => {
                let channel = [Channel::Near, Channel::Zone, Channel::Party, Channel::Guild, Channel::Trade][self.rng.below(5) as usize];
                self.net(c, |net, now| net.say(now, channel, "", "Bonjour à toutes et à tous"));
                self.net(c, |net, now| net.ask(now, "bank", &[]));
            }
            86 => {
                self.host(h, |t, now| t.fact(now, conn, "enter", "essai"));
            }
            87..89 if !calm => {
                // Quitte le jeu proprement, ou retourne au choix du personnage. Elle reviendra plus tard.
                self.clients[c].want = false;
                self.clients[c].rest_until = self.now + self.rng.within(1000, 90_000);
                self.hang_up(c, 1, 100, true);
                let home = self.rng.chance(0.5);
                self.net(c, |net, now| if home { net.lobby(now) } else { net.close(now) });
            }
            89..92 if !calm => {
                // La connexion de jeu tombe seule : son jeu le voit, le serveur l'apprend plus tard.
                self.hang_up(c, 1, 12_000, false);
                let seat = self.clients[c].seat;
                self.net(c, |net, now| net.game_down(now, seat));
            }
            92 if !calm => {
                if let Some(link) = self.clients[c].link {
                    self.cut(link);
                }
            }
            93 if !calm => {
                // Le jeu plante : tout tombe d'un coup, et rien de ce qu'il attendait ne lui survit. Elle le relance.
                self.hang_up(c, 1000, 15_000, false);
                if let Some(link) = self.clients[c].link.take() {
                    self.cut(link);
                }
                let net = fresh(&mut self.rng);
                let at = self.now + self.rng.within(1000, 20_000);
                let k = &mut self.clients[c];
                (k.net, k.retry_at, k.login, k.invited, k.headset) = (net, at, None, None, air::Headset::fresh(at));
                k.acts.clear();
            }
            94 => self.tamper(c, ClientUp::Enter { who }), // redemande une place alors qu'il en a une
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

    // -- ce que dit le Royaume -----------------------------------------------------------------------------
    /// Au moment où il le décide.
    pub(crate) fn told_client(&mut self, c: usize, bytes: &[u8]) {
        let msg = ClientDown::decode(bytes);
        self.note(|| {
            let text = format!("{msg:?}");
            if text.contains("Pong") { String::new() } else { format!("<- compte {c} {}", text.chars().take(300).collect::<String>()) }
        });
        let shut = |who: &str| self.shut.get(who).is_some_and(|(until, _)| *until > self.now);
        let account = &self.clients[c].account;
        let let_in = match msg {
            Ok(ClientDown::Closed { why: End::Flood, .. }) => return self.fail(format!("{account} pris pour un robot")),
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
        if ClientDown::decode(bytes).is_err() {
            self.fail("message illisible pour un joueur".into());
            return;
        }
        self.net(c, |net, now| net.receive(now, bytes));
    }
    pub(crate) fn login(&mut self, c: usize, port: u16, ticket: [u8; 16], conn: u32) {
        if self.clients[c].login != Some(conn) {
            return; // un ticket plus récent est arrivé entre-temps
        }
        self.clients[c].login = None;
        let (h, seat) = ((port - 7000) as usize, self.clients[c].seat);
        let lost = !self.hosts[h].runs() || self.rng.chance(0.04);
        if lost || self.host(h, |t, now| t.login(now, &ticket, conn)) != Some(true) {
            // Le plus souvent, le jeu voit que la porte est restée fermée. Sinon, le lien finit par redemander.
            if self.rng.chance(0.8) {
                self.net(c, |net, now| net.game_down(now, seat));
            }
            return;
        }
        // L'ancienne connexion de jeu, s'il en restait une, tombe quand la nouvelle s'ouvre.
        self.hang_up(c, 1, 50, false);
        self.clients[c].game = Some((h, self.hosts[h].life, conn));
        self.net(c, |net, now| net.game_up(now, seat));
        // Le même ticket ne doit jamais servir deux fois, ni ouvrir le personnage d'un autre.
        if self.host(h, |t, now| t.login(now, &ticket, u32::MAX)) == Some(true) {
            self.fail("un ticket a servi deux fois".into());
        }
        if let Some(l) = self.hosts[h].living().into_iter().find(|l| l.body == Some(conn) && l.who != *self.clients[c].who()) {
            self.fail(format!("le ticket de {} ouvre {}", self.clients[c].who(), l.who));
        }
    }
}
