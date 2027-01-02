//! Les serveurs de zone : de vrais liens C++, sur des machines dont l'horloge dérive. Et un menteur, qui a volé une clé.
use super::*;
use toy::{Row, Toy};

/// Le temps laissé à un serveur de zone pour rendre tout son monde avant d'être éteint.
const STOP: Ms = 20_000;

/// Un processus, sur une machine. Plusieurs peuvent porter le même nom : le disque d'une machine ne dit rien de l'autre.
pub(crate) struct Host {
    pub name: String,
    pub toy: Option<Toy>,
    pub life: u32,
    pub boot: u64,
    /// Naissances notées à côté du verrou de cette machine.
    past: Vec<u64>,
    pub link: Option<Link>,
    pub paused: Option<Vec<Ev>>,
    /// Horloge propre : départ et dérive.
    offset: Ms,
    drift: f64,
    keep_at: Ms,
    /// Jusqu'à cette heure, le réseau entre ce serveur et le Royaume est coupé. Les joueurs, eux, passent toujours.
    pub alone: Ms,
    /// Arrêt demandé : il s'éteint dès qu'il est vide, et au plus tard à cette heure.
    stop_at: Option<Ms>,
}
impl Host {
    pub fn new(name: String, rng: &mut Rng) -> Self {
        let (offset, drift) = (rng.below(1 << 40), 1.0 + (rng.below(4001) as f64 - 2000.0) / 100_000.0);
        Self { name, toy: None, life: 0, boot: 0, past: vec![], link: None, paused: None, offset, drift, keep_at: 0, alone: 0, stop_at: None }
    }
    pub fn living(&self) -> Vec<Row> {
        self.toy.as_ref().map(Toy::living).unwrap_or_default()
    }
    pub fn runs(&self) -> bool {
        self.toy.is_some() && self.paused.is_none()
    }
}

/// Ce qu'un personnage a fait de mieux : ses pas, la place où il les a faits, et le dossier d'où il y était parti.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Peak {
    pub steps: u64,
    place: u64,
    from: u64,
    start: u64,
}
impl Peak {
    /// Cette copie vaut-elle la dernière ? Une autre, du même nombre de pas mais d'une vie antérieure, ne compte pas.
    fn is(&self, steps: u64, epoch: u64) -> bool {
        steps == self.steps && (epoch >= self.place || (epoch == self.from && steps == self.start))
    }
}

/// Un titre tel qu'il est sorti du Royaume.
pub(crate) struct Title {
    owner: [u8; 16],
    hero: Hero,
    pub epoch: u64,
    scene: u64,
    deed: [u8; 16],
}

impl Storm {
    fn host_now(&self, h: usize) -> Ms {
        let host = &self.hosts[h];
        host.offset + ((self.now - OPENED) as f64 * host.drift) as Ms
    }
    pub(crate) fn host_birth(&mut self, h: usize) {
        if self.hosts[h].toy.is_some() {
            return;
        }
        // Le fichier des naissances disparaît parfois avec sa machine : il faut alors attendre la fin du bail.
        let forgets = self.rng.chance(0.15);
        let (load, unload) = (self.rng.within(200, 9000), if self.rng.chance(0.5) { 0 } else { self.rng.within(1, 9000) });
        let (boot, slots) = (self.now, self.cfg.slots);
        let host = &mut self.hosts[h];
        if forgets {
            host.past.clear();
        }
        host.past.drain(..host.past.len().saturating_sub(16));
        host.life += 1;
        host.boot = boot;
        host.toy = Some(Toy::new(&host.name, boot, 7000 + h as u16, slots, load, unload, &host.past));
        host.past.push(boot);
        (host.link, host.paused, host.stop_at) = (None, None, None);
        let (life, name) = (host.life, host.name.clone());
        self.note(|| format!("{name}#{h} : démarrage {life}"));
        self.push(1, Ev::HostTick { h, life });
        self.push(50, Ev::HostDial { h, life });
    }
    pub(crate) fn host_tick(&mut self, h: usize, life: u32) {
        if self.hosts[h].life != life || self.hosts[h].toy.is_none() {
            return;
        }
        let keep = self.now >= self.hosts[h].keep_at;
        if keep {
            self.hosts[h].keep_at = self.now + 30_000;
        }
        self.host(h, |t, now| {
            t.tick(now);
            if keep {
                t.keep(now);
            }
        });
        self.spots(h);
        let empty = self.hosts[h].toy.as_ref().is_some_and(Toy::empty);
        match self.hosts[h].stop_at {
            Some(end) if empty || self.now >= end => self.host_exit(h, empty),
            _ => self.push(500, Ev::HostTick { h, life }),
        }
    }
    pub(crate) fn host_dial(&mut self, h: usize, life: u32) {
        if self.hosts[h].life != life || self.hosts[h].toy.is_none() || self.hosts[h].link.is_some() {
            return;
        }
        if self.realm.is_none() || self.now < self.hosts[h].alone {
            let wait = self.rng.within(500, 3000);
            self.push(wait, Ev::HostDial { h, life });
            return;
        }
        let link = self.pipe(Peer::Host(h));
        self.hosts[h].link = Some(link);
        self.host(h, |t, now| t.connected(now));
        self.realm_event(Event::Zone { link, id: self.hosts[h].name.clone() });
    }
    /// Rappelle le Royaume, mais pas avant l'heure qu'il a demandée.
    pub(crate) fn host_redial(&mut self, h: usize, low: Ms, high: Ms) {
        let (life, wait) = (self.hosts[h].life, self.rng.within(low, high));
        let asked = self.hosts[h].toy.as_ref().map_or(0, Toy::call_at).saturating_sub(self.host_now(h));
        self.push(wait.max((asked as f64 / self.hosts[h].drift) as Ms + 1), Ev::HostDial { h, life });
    }
    pub(crate) fn host_resume(&mut self, h: usize, life: u32) {
        if self.hosts[h].life != life {
            return;
        }
        let Some(waiting) = self.hosts[h].paused.take() else { return };
        self.note(|| format!("z#{h} : réveil"));
        // Un hôte peut lire ses messages avant ou après son premier battement : les deux doivent être sûrs.
        let first = self.rng.chance(0.5);
        if first {
            self.host(h, |t, now| t.tick(now));
        }
        for ev in waiting {
            self.play(ev);
        }
        if !first {
            self.host(h, |t, now| t.tick(now));
        }
        let life = self.hosts[h].life;
        self.push(1, Ev::HostTick { h, life });
        for l in self.hosts[h].living() {
            self.alone(h, &l.who);
        }
    }

    /// Fait agir un serveur de zone, puis envoie ses messages et lit ce qui s'y est passé.
    pub(crate) fn host<R>(&mut self, h: usize, act: impl FnOnce(&mut Toy, Ms) -> R) -> Option<R> {
        let now = self.host_now(h);
        let toy = self.hosts[h].toy.as_mut()?;
        let result = act(toy, now);
        let out: Vec<Vec<u8>> = std::iter::from_fn(|| toy.out()).collect();
        let events: Vec<String> = std::iter::from_fn(|| toy.event()).collect();
        let cut = toy.cut();
        for line in events {
            self.host_event(h, &line);
        }
        if let Some(link) = self.hosts[h].link {
            for bytes in out {
                self.up_send(link, bytes);
            }
            if cut {
                self.peer_closes(link);
                self.hosts[h].link = None;
                self.hosts[h].toy.as_mut()?.disconnected(now);
                self.host_redial(h, 200, 3000);
            }
        }
        Some(result)
    }

    /// Personne d'autre ne doit faire vivre ce personnage, ni l'autre du même compte. Un processus figé ne fait rien vivre : on
    /// le vérifie à son réveil.
    fn alone(&mut self, h: usize, who: &str) {
        let other = people::sibling(who);
        for o in 0..self.hosts.len() {
            if self.hosts[o].paused.is_some() {
                continue;
            }
            for l in self.hosts[o].living() {
                if (o != h && l.who == who) || l.who == other {
                    self.fail(format!("{who} vit dans z#{h} alors que {} vit dans z#{o}", l.who));
                }
            }
        }
    }

    fn host_event(&mut self, h: usize, line: &str) {
        self.note(|| format!("z#{h} : {line}"));
        let mut w = line.split(' ');
        let (kind, who) = (w.next().unwrap_or_default(), w.next().unwrap_or_default().to_owned());
        match kind {
            "bug" => self.fail(format!("z#{h} : {line}")),
            "left" => drop(self.left.insert(who, self.now)),
            "spawn" => self.spawned(h, who, w.next().and_then(|s| s.parse().ok()).unwrap_or(0)),
            "close" => {
                let conn: u32 = who.parse().unwrap_or(0);
                if let Some(c) = self.clients.iter().position(|k| k.game.is_some_and(|g| g.2 == conn)) {
                    let lag = self.rng.within(1, 300);
                    self.push(lag, Ev::GameLost { c, conn });
                }
            }
            _ => {}
        }
    }
    fn spawned(&mut self, h: usize, who: String, steps: u64) {
        self.score.arrivals += 1;
        self.alone(h, &who);
        let peak = self.peak.get(&who).copied().unwrap_or_default();
        if steps < peak.steps {
            self.score.setbacks += 1;
            let former = self.former.entry(who.clone()).or_default();
            *former = (former.0.max(peak.steps), steps);
            // Une zone ne garde une copie que dix minutes. Passé ce délai, un Royaume qui a perdu la mémoire ne la retrouve plus.
            let expired = self.left.get(&who).is_some_and(|at| self.now >= at + self.rules.times.parked * 97 / 100);
            if !expired && !self.excused.contains(&who) {
                self.fail(format!("{who} revient à {steps} pas au lieu de {}, sans qu’aucune copie n’ait été perdue", peak.steps));
            }
        }
        // Un dossier plus avancé peut revenir d'un serveur qu'on croyait perdu, si rien de plus récent n'a été écrit depuis.
        let (former, since) = self.former.get(&who).copied().unwrap_or((0, u64::MAX));
        if steps > peak.steps && !(steps <= former && (peak.steps == since || self.excused.contains(&who))) {
            self.fail(format!("{who} arrive avec {steps} pas alors qu’il n’en a fait que {}", peak.steps));
        }
        let Some(row) = self.hosts[h].toy.iter().flat_map(Toy::rows).find(|r| r.who == who) else { return };
        let run = self.realm.iter().flat_map(|r| r.scenes()).find(|s| s.id == row.scene).map(|s| s.run.clone()).unwrap_or_default();
        if !run.is_empty() && !self.teams.get(&run).is_some_and(|m| m.contains(&who)) {
            self.fail(format!("{who} entre dans l’expédition {run} d’un autre groupe"));
        }
        self.peak.insert(who.clone(), Peak { steps, place: row.place, from: row.epoch, start: steps });
        self.excused.remove(&who);
    }

    // -- fins de processus -----------------------------------------------------------------
    /// L'équipe demande l'arrêt. Le processus continue de battre jusqu'à avoir tout rendu.
    pub(crate) fn host_stop(&mut self, h: usize) {
        if !self.hosts[h].runs() || self.hosts[h].stop_at.is_some() {
            return;
        }
        self.note(|| format!("z#{h} : arrêt demandé"));
        self.hosts[h].stop_at = Some(self.now + STOP);
        self.host(h, |t, now| t.stop(now));
    }
    fn host_exit(&mut self, h: usize, empty: bool) {
        self.note(|| format!("z#{h} : arrêt, {}", if empty { "vide" } else { "trop long" }));
        self.score.zone_stops += empty as u64;
        if let Some(link) = self.hosts[h].link.take() {
            self.peer_closes(link); // ce qu'il a déjà écrit part encore
        }
        let (life, due, asked) = (self.hosts[h].life, self.owed.clone(), self.hosts[h].stop_at.map(|end| end - STOP));
        self.excuse(); // une copie déjà périmée ailleurs n'est pas perdue par cet arrêt
        let lost = self.host_gone(h);
        // Un Royaume mort entre-temps emporte ce qu'il venait de lire : sans sauvegarde durable, rien d'autre ne le gardait.
        let same = self.realm.is_some() && asked.is_some_and(|at| self.realm_since <= at);
        if empty
            && same
            && let Some(who) = lost.first()
        {
            self.fail(format!("un arrêt propre a perdu le dossier de {who}"));
        }
        if empty && let Some((deed, _)) = due.iter().find(|(d, o)| (o.1, o.2) == (h, life) && !self.recorded.contains(*d)) {
            self.fail(format!("un arrêt propre a perdu le fait {deed}"));
        }
        if h < self.cfg.hosts {
            let wait = self.rng.within(500, 20_000);
            self.push(wait, Ev::HostBirth { h });
        }
    }
    pub(crate) fn host_crash(&mut self, h: usize) {
        self.note(|| format!("z#{h} : mort du processus"));
        self.score.zone_crashes += 1;
        if let Some(link) = self.hosts[h].link.take() {
            self.cut(link);
        }
        self.host_gone(h);
        if h < self.cfg.hosts {
            let wait = self.rng.within(2000, 90_000);
            self.push(wait, Ev::HostBirth { h });
        }
    }
    /// Plus rien ne tourne ici. Rend ceux dont la dernière copie a disparu avec lui.
    fn host_gone(&mut self, h: usize) -> Vec<String> {
        let host = &mut self.hosts[h];
        (host.toy, host.paused, host.stop_at) = (None, None, None);
        let life = host.life;
        host.life += 1; // plus rien d'adressé à l'ancien processus ne compte
        self.owed.retain(|_, (_, at, l)| !(*at == h && *l == life));
        for c in 0..self.clients.len() {
            if let Some((host, _, conn)) = self.clients[c].game
                && host == h
            {
                let lag = self.rng.within(1000, 12_000);
                self.push(lag, Ev::GameLost { c, conn });
            }
        }
        self.excuse()
    }
    /// Le Royaume n'attend plus rien de ce processus. S'il reparle un jour, ses vieux faits comptent encore, pas ses dossiers.
    pub(crate) fn abandoned(&mut self, name: &str, boot: u64) {
        self.note(|| format!("{name} né à {boot} : abandonné"));
        self.excuse();
    }
    /// Après une mort ou un abandon : qui n'a plus, nulle part où le Royaume saurait la lire, la copie de ce qu'il a fait ? Eux
    /// seuls ont le droit de revenir en arrière. Rend ceux qui viennent de tout perdre.
    pub(crate) fn excuse(&mut self) -> Vec<String> {
        let reach = if self.realm.is_some() { &self.counted } else { &self.disk.zones };
        let hosts = self.hosts.iter().filter(|h| reach.iter().any(|(name, boot)| *name == h.name && *boot == h.boot));
        let mut safe: BTreeSet<String> = BTreeSet::new();
        for r in hosts.flat_map(|h| h.toy.iter().flat_map(Toy::rows)) {
            if self.peak.get(&r.who).is_some_and(|p| p.is(r.steps, if r.body.is_some() { r.place } else { r.epoch })) {
                safe.insert(r.who);
            }
        }
        let known = |who: &str, p: &Peak| {
            let d = self.realm.as_ref().and_then(|r| r.person(who)).map(|p| &p.dossier);
            d.is_some_and(|d| p.is(std::str::from_utf8(&d.state).ok().and_then(|s| s.parse().ok()).unwrap_or(0), d.epoch))
        };
        let lost: Vec<String> =
            self.peak.iter().filter(|(w, p)| p.steps > 0 && !safe.contains(*w) && !self.excused.contains(*w) && !known(w, p)).map(|(w, _)| w.clone()).collect();
        self.excused.extend(lost.iter().cloned());
        lost
    }

    /// Ce que le Royaume dit à un serveur de zone, au moment où il le décide.
    pub(crate) fn told_host(&mut self, h: usize, bytes: &[u8]) {
        let Ok(msg) = ZoneDown::decode(bytes) else { return self.fail(format!("message illisible pour z#{h}")) };
        if matches!(msg, ZoneDown::Beat { .. }) {
            return;
        }
        self.note(|| format!("<- z#{h} {msg:?}"));
        match msg {
            ZoneDown::Expect { who, owner, hero, epoch, scene, deed, ticket, .. } => {
                // Sans ticket, ce n'est pas une place : une meilleure copie du dossier, pour un séjour que la zone tient déjà.
                if ticket != [0; 16] && self.realm.as_ref().is_some_and(|r| !r.awake()) {
                    self.fail(format!("{who} est placé dans z#{h} alors qu’un serveur encore muet le tient peut-être"));
                }
                self.titles.insert(who, Title { owner, hero, epoch, scene, deed });
            }
            ZoneDown::Open { scene, region, layer, map, run, deed, .. } => self.forger.scenes.push(SceneRow { scene, region, layer, map, run, open: true, deed }),
            _ => {}
        }
    }
}

/// Un serveur de zone à la clé valable, mais sans foi. Il n'offre aucune place, donc personne ne lui est confié ; il ment sur
/// ceux des autres, avec leurs vrais titres et leurs vrais numéros. Rien de ce qu'il dit ne doit compter.
#[derive(Default)]
pub(crate) struct Forger {
    pub link: Option<Link>,
    /// Sa place chez le relais vocal : il y ment aussi.
    pub voice: Option<air::Place>,
    boot: u64,
    n: u32,
    scenes: Vec<SceneRow>,
}

impl Storm {
    pub(crate) fn lie(&mut self) {
        if self.now >= self.calm_at + self.cfg.calm / 2 {
            if let Some(link) = self.forger.link.take() {
                self.peer_closes(link); // l'équipe lui a retiré sa clé
            }
            return;
        }
        let next = self.rng.within(200, 3000);
        self.push(next, Ev::Lie);
        if self.realm.is_none() {
            return;
        }
        self.score.lies += 1;
        if self.forger.link.is_none() {
            let link = self.pipe(Peer::Forger);
            self.forger.link = Some(link);
            self.realm_event(Event::Zone { link, id: "zx".into() });
            if self.forger.boot == 0 || self.rng.chance(0.2) {
                self.forger.boot = self.now;
            }
            let rows: Vec<PersonRow> = (0..self.rng.below(5)).filter_map(|_| self.false_row()).collect();
            let scenes = self.rng.pick(&self.forger.scenes).cloned().into_iter().collect();
            let past = self.hosts.iter().map(|h| h.boot).take(16).collect();
            let here = ZoneUp::Here {
                contract: CONTRACT,
                boot: self.forger.boot,
                past,
                address: "127.0.0.1".into(),
                port: 7999,
                slots: 0,
                regions: vec![],
                scenes,
                people: rows.len() as u32,
            };
            self.forge(here);
            if !rows.is_empty() {
                self.forge(ZoneUp::People { rows });
            }
        }
        self.forger.n += 1;
        self.forge(ZoneUp::Beat { n: self.forger.n, tick_p95_us: 1000, players: 0 });
        if let Some(word) = self.false_word() {
            self.forge(word);
        }
        let others = (0..8).map(|_| self.victim()).collect::<Vec<_>>();
        self.false_spots(others.iter().filter_map(|who| self.titles.get(who)).map(|t| t.epoch).collect());
        if self.rng.chance(0.03)
            && let Some(link) = self.forger.link.take()
        {
            self.peer_closes(link);
        }
    }
    fn forge(&mut self, msg: ZoneUp) {
        match (self.forger.link, msg.encode()) {
            (Some(link), Ok(bytes)) => self.up_send(link, bytes),
            (_, Err(why)) => self.fail(format!("le menteur s’exprime mal : {why}")),
            _ => {}
        }
    }
    fn victim(&mut self) -> String {
        let c = self.rng.below(self.clients.len() as u64) as usize;
        self.clients[c].who().clone()
    }
    /// Une personne d'un autre serveur, avec son vrai titre, un faux héros et un dossier fabriqué.
    fn false_row(&mut self) -> Option<PersonRow> {
        let who = self.victim();
        let stage = [Stage::Expected, Stage::Held, Stage::Parked, Stage::Owing][self.rng.below(4) as usize];
        let t = self.titles.get(&who)?;
        let ties = Bonds { party: 7777, leads: true, guild: "g:faux".into(), party_open_ms: 0, guild_open_ms: 0, voice: true };
        let dossier = Dossier { epoch: t.epoch, rev: u32::MAX, state: b"999999".to_vec() };
        let hero = Hero { school: FORGED.into(), ..t.hero.clone() };
        Some(PersonRow { who, owner: t.owner, hero, epoch: t.epoch, scene: t.scene, deed: t.deed, stage, zone: String::new(), ties, dossier })
    }
    fn false_word(&mut self) -> Option<ZoneUp> {
        let who = self.victim();
        let p = self.realm.as_ref()?.person(&who)?;
        let (epoch, scene) = (p.epoch, p.seat.scene().unwrap_or(0));
        let dossier = Dossier { epoch, rev: u32::MAX, state: b"999999".to_vec() };
        let n = u64::from(self.forger.n);
        Some(match self.rng.below(12) {
            0 => ZoneUp::Gone { who, epoch, exit: Exit::Asked, dossier },
            1 => ZoneUp::Gone { who, epoch, exit: Exit::Quit, dossier: Dossier { state: vec![], ..dossier } },
            2 => ZoneUp::Keep { who, dossier },
            3 => ZoneUp::Arrived { who, epoch },
            4 => ZoneUp::Ready { who, epoch },
            5 => ZoneUp::Door { who, epoch, door: "exit".into() },
            6 => ZoneUp::Stays { who, epoch, why: "Reste ici.".into() },
            7 => ZoneUp::Opened { scene },
            8 => ZoneUp::Closed { scene },
            9 => ZoneUp::Ears { n: self.forger.n, who: vec![who] },
            i => {
                let host = self.rng.pick(&self.hosts)?;
                let (zone, boot) = if i == 10 { ("zx", self.forger.boot) } else { (host.name.as_str(), host.boot) };
                let id = format!("{}:f:{zone}:{}:{}", (self.now - OPENED) / 86_400_000, base36(boot), base36(n));
                ZoneUp::Fact { n, id, who, epoch, kind: "slain".into(), args: vec![FORGED.into()] }
            }
        })
    }
    /// On peut l'écouter, lui répondre non, lui dire d'oublier ce qu'il prétend tenir. Jamais lui confier quelqu'un.
    pub(crate) fn told_forger(&mut self, bytes: &[u8]) {
        match ZoneDown::decode(bytes) {
            Ok(ZoneDown::Noted { ok: true, .. }) => self.fail("un fait inventé est annoncé comme noté".into()),
            Ok(ZoneDown::Voice { seat, key, port, .. }) => self.forger.voice = air::inner_place(seat, key, port),
            Ok(ZoneDown::Voiceless {}) => self.forger.voice = None,
            Ok(
                m @ (ZoneDown::Open { .. }
                | ZoneDown::Expect { .. }
                | ZoneDown::Hero { .. }
                | ZoneDown::Release { .. }
                | ZoneDown::Ties { .. }
                | ZoneDown::Listen { .. }
                | ZoneDown::Later { .. }),
            ) => self.fail(format!("le serveur menteur est pris au sérieux : {m:?}")),
            _ => {}
        }
    }
}

fn base36(mut n: u64) -> String {
    let mut s = vec![];
    while n > 0 || s.is_empty() {
        s.push(b"0123456789abcdefghijklmnopqrstuvwxyz"[(n % 36) as usize]);
        n /= 36;
    }
    s.reverse();
    String::from_utf8(s).unwrap_or_default()
}
