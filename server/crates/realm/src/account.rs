//! Comptes : une connexion par compte, un seul personnage en jeu, et des débits qui suivent le compte d'une connexion à l'autre.
use crate::{Link, Ms, rate::Bucket, realm::*, rules::Rate, seal::Deed, voice::Permit};
use aelyra_wire::*;
use std::collections::BTreeMap;

pub(crate) const EXPELLED: &str = "L’équipe a fermé l’accès à ce personnage pour un temps.";
const SHUT_OUT: &str = "L’équipe a fermé l’accès à ce compte pour un temps.";
const SIBLING: &str = "Ton autre personnage quitte encore le monde. Réessaie dans un instant.";
const NOBODY: &str = "Choisis d’abord un personnage.";
const IN_WORLD: &str = "Ce personnage est encore dans le monde. Réessaie dans un instant.";

#[derive(Clone, Debug)]
pub struct Account {
    pub owner: Deed,
    pub link: Option<Link>,
    pub seen: Ms,
    /// Personnage en jeu sur cette connexion.
    pub who: Option<String>,
    /// Personnage demandé, dont le grand livre n'a pas encore dit s'il est à ce compte.
    pub wish: Option<String>,
    pub in_flight: u32,
    buckets: [Bucket; Class::ALL],
}

/// Classes de débit, dans l'ordre des seaux d'un compte.
#[derive(Clone, Copy, Debug)]
pub(crate) enum Class {
    Act,
    Ask,
    Say,
    Trade,
    Party,
    Enter,
    Join,
    Report,
    Ping,
    Name,
    Create,
    Voice,
    Strike,
}
impl Class {
    const ALL: usize = Class::Strike as usize + 1;

    fn of(msg: &ClientUp) -> Option<Self> {
        Some(match msg {
            ClientUp::Hello { .. } | ClientUp::Leave => return None,
            ClientUp::Enter { .. } => Class::Enter,
            ClientUp::Join => Class::Join,
            ClientUp::Act { command, .. } if command == "hero.create" => Class::Create,
            ClientUp::Act { .. } => Class::Act,
            ClientUp::Ask { view, .. } if view == "hero.name" => Class::Name,
            ClientUp::Ask { .. } => Class::Ask,
            ClientUp::Say { channel: Channel::Trade, .. } => Class::Trade,
            ClientUp::Say { .. } => Class::Say,
            ClientUp::Party { .. } => Class::Party,
            ClientUp::Report { .. } => Class::Report,
            ClientUp::Ping { .. } => Class::Ping,
            ClientUp::Voice { .. } => Class::Voice,
        })
    }
}

/// Une demande qui parle des personnages du compte, et non au nom de l'un d'eux.
pub(crate) fn of_account(command: &str) -> bool {
    command == "heroes" || command.starts_with("hero.")
}

impl Realm {
    fn rates(&self) -> [Rate; Class::ALL] {
        let (l, strikes) = (&self.rules.limits, self.rules.strikes as f64);
        let strike = Rate { per_s: strikes / 60.0, burst: strikes };
        [l.act, l.ask, l.say, l.trade, l.party, l.enter, l.join, l.report, l.ping, l.name, l.create, l.voice, strike]
    }
    /// Prend un jeton. Sinon, rend le nombre de secondes à attendre.
    fn allow(&mut self, account: &str, class: Class) -> Result<(), u64> {
        let (rate, now) = (self.rates()[class as usize], self.now);
        let Some(a) = self.accounts.get_mut(account) else { return Err(1) };
        let b = &mut a.buckets[class as usize];
        if b.take(&rate, now) { Ok(()) } else { Err(b.wait_s(&rate).max(1)) }
    }

    pub(crate) fn tell_account(&mut self, account: &str, msg: &ClientDown) {
        if let Some(link) = self.accounts.get(account).and_then(|a| a.link) {
            self.send(link, msg, false);
        }
    }
    fn shut(&mut self, link: Link, why: End, text: &str) {
        self.send(link, &ClientDown::Closed { why, text: text.into() }, false);
        self.cut(link);
    }

    pub(crate) fn client_up(&mut self, link: Link, account: String) {
        if self.is_barred(&format!("@{account}")) {
            self.shut(link, End::Expelled, SHUT_OUT);
            return;
        }
        if let Some(old) = self.accounts.get(&account).and_then(|a| a.link) {
            self.shut(old, End::Elsewhere, "Ce compte vient de se connecter ailleurs.");
        }
        let (now, owner, rates) = (self.now, self.seal.owner(&account), self.rates());
        let a = self.accounts.entry(account.clone()).or_insert_with(|| Account {
            owner,
            link: None,
            seen: now,
            who: None,
            wish: None,
            in_flight: 0,
            buckets: rates.map(|r| Bucket::full(&r, now)),
        });
        (a.link, a.seen) = (Some(link), now);
        let account_name = account.clone();
        self.links.insert(link, Peer::Client(account));
        self.arm(self.rules.times.silence, Timer::Silence { link });
        self.send(link, &ClientDown::Welcome { server_ms: now, opened_ms: self.opened }, false);
        // Ses personnages que les zones nous ont cités avant lui : leur compte a enfin un nom. Le grand livre l'apprend tout de suite,
        // pour que la liste que son écran va demander soit déjà juste.
        for who in self.owners.get(&owner).into_iter().flatten().cloned().collect::<Vec<_>>() {
            let Some(p) = self.people.get_mut(&who).filter(|p| p.account.is_empty()) else { continue };
            p.account = account_name.clone();
            if let Some(ledger) = self.ledger {
                self.tell_known(ledger, &who);
            }
        }
    }

    pub(crate) fn client_down(&mut self, account: &str, link: Link) {
        let now = self.now;
        let Some(a) = self.accounts.get_mut(account).filter(|a| a.link == Some(link)) else { return };
        (a.link, a.wish, a.seen) = (None, None, now);
        let who = a.who.take();
        self.arm(self.rules.absent, Timer::Idle { account: account.to_owned() });
        if let Some(who) = who {
            self.stop_playing(&who);
        }
    }
    /// Plus personne derrière ce personnage. Son corps, s'il en a un, reste à sa zone : elle décidera quand il part.
    fn stop_playing(&mut self, who: &str) {
        let now = self.now;
        let Some(p) = self.people.get_mut(who) else { return };
        (p.client, p.eager, p.seen) = (None, false, now);
        p.voice.hang_up(); // la prochaine connexion remontrera son permis
        let queued = if let Seat::Queued { region, .. } = p.seat { Some(region) } else { None };
        if let Some(region) = queued {
            p.seat = Seat::Out;
            self.queues[region].retain(|w| *w != who);
        }
        self.arm(self.rules.absent, Timer::Absent { who: who.to_owned() });
        self.retune(who);
        self.party_changed_for(who);
    }
    /// Un compte parti depuis longtemps ne garde pas ses seaux en mémoire : ils sont pleins à nouveau.
    pub(crate) fn idle(&mut self, account: &str) {
        let after = self.rules.absent;
        match self.accounts.get(account).filter(|a| a.link.is_none()) {
            Some(a) if a.in_flight > 0 => self.arm(after, Timer::Idle { account: account.to_owned() }),
            Some(a) if self.now >= a.seen + after => {
                self.accounts.remove(account);
            }
            _ => {}
        }
    }

    // -- choisir un personnage ------------------------------------------------------------
    fn refuse(&mut self, account: &str, what: &str, why: &str) {
        self.tell_account(account, &ClientDown::Refused { what: what.into(), why: clip(why, 240) });
    }

    fn choose_hero(&mut self, account: &str, who: String) {
        let Some(a) = self.accounts.get_mut(account) else { return };
        match &a.who {
            Some(now) if *now == who => {
                // Chaque demande a sa réponse : qui la répète n'a peut-être pas entendu la première.
                self.confirm(account, &who);
                self.enter(&who);
                return;
            }
            Some(_) => {
                self.refuse(account, "enter", "Tu joues déjà un autre personnage.");
                return;
            }
            None => {}
        }
        a.wish = Some(who.clone());
        let owner = a.owner;
        if self.people.get(&who).is_some_and(|p| p.owner == owner) {
            self.play(account, &who); // vu dans cette vie, ou cité par une zone avec un titre valable : inutile de demander
        } else {
            self.pick(account);
        }
    }
    /// Demande au grand livre si le personnage voulu est bien à ce compte.
    pub(crate) fn pick(&mut self, account: &str) {
        let Some((who, full)) = self.accounts.get(account).and_then(|a| Some((a.wish.clone()?, a.in_flight >= self.rules.in_flight))) else { return };
        match self.ledger {
            Some(ledger) if !full => {
                let n = self.ask(Asker::Pick { account: account.to_owned(), who: who.clone() });
                self.send(ledger, &LedgerDown::Pick { n, account: account.to_owned(), who }, false);
            }
            // Le vœu est gardé : il sera demandé dès que le grand livre reviendra.
            _ => self.tell_account(account, &ClientDown::Wait { why: Delay::Waking, place: 0 }),
        }
    }
    pub(crate) fn picked(&mut self, account: &str, who: &str, ok: bool, why: &str) {
        let Some(a) = self.accounts.get(account).filter(|a| a.wish.as_deref() == Some(who)) else { return };
        let owner = a.owner;
        if ok && self.people.get(who).is_some_and(|p| p.owner == owner) {
            self.play(account, who);
            return;
        }
        if let Some(a) = self.accounts.get_mut(account) {
            a.wish = None;
        }
        self.refuse(account, "enter", if why.is_empty() { "Ce personnage n’est pas à toi." } else { why });
    }

    fn confirm(&mut self, account: &str, who: &str) {
        if let Some(name) = self.people.get(who).map(|p| p.hero.name.clone()) {
            self.tell_account(account, &ClientDown::Playing { who: who.to_owned(), name });
        }
    }
    fn play(&mut self, account: &str, who: &str) {
        if let Some(a) = self.accounts.get_mut(account) {
            a.wish = None;
        }
        if self.is_barred(who) {
            self.refuse(account, "enter", EXPELLED);
            return;
        }
        if self.sibling(who).is_some() {
            self.refuse(account, "enter", SIBLING);
            return;
        }
        let now = self.now;
        let Some(a) = self.accounts.get_mut(account) else { return };
        let Some(link) = a.link else { return };
        a.who = Some(who.to_owned());
        let Some(p) = self.people.get_mut(who) else { return };
        let told = p.card == SAID;
        (p.client, p.seen, p.account) = (Some(link), now, account.to_owned());
        self.confirm(account, who);
        if let Some(ledger) = self.ledger {
            if !told {
                self.tell_known(ledger, who);
            }
            self.send(ledger, &LedgerDown::Online { who: who.to_owned() }, false);
        }
        // Son corps est déjà dans le monde : son jeu y est peut-être encore relié. Sinon, il redemandera une place.
        match self.people.get(who).and_then(|p| p.seat.here()) {
            Some(scene) => self.tell_placed(who, scene),
            None => self.enter(who),
        }
        self.party_changed_for(who);
    }
    /// Un compte n'a qu'un personnage à la fois dans le monde.
    pub(crate) fn sibling(&self, who: &str) -> Option<String> {
        let mine = self.owners.get(&self.people.get(who)?.owner)?;
        mine.iter().find(|w| *w != who && self.people.get(*w).is_some_and(|p| p.seat != Seat::Out)).cloned()
    }
    /// Pourquoi ce personnage ne peut pas être supprimé maintenant, vu du Royaume.
    pub(crate) fn still_here(&self, who: &str) -> Option<&'static str> {
        self.people.get(who).is_some_and(|p| p.seat != Seat::Out || p.client.is_some()).then_some(IN_WORLD)
    }
    pub(crate) fn refuse_sibling(&mut self, who: &str) {
        if let Some(p) = self.people.get_mut(who) {
            p.eager = false;
        }
        self.tell(who, &ClientDown::Refused { what: "enter".into(), why: SIBLING.into() });
    }

    // -- portes fermées par l'équipe ----------------------------------------------------------
    /// La personne sort tout de suite, mais son dossier et ses derniers gains sont enregistrés : une erreur se répare. La porte
    /// se ferme aussi à quelqu'un que nous n'avons pas encore vu. « @compte » la ferme à tous les personnages d'un compte.
    pub(crate) fn expel(&mut self, who: &str, until: Ms) {
        let now = self.now;
        self.barred.retain(|w, end| *end > now && w != who);
        if until > now {
            self.barred.insert(who.to_owned(), until);
        }
        self.outcasts = self.outcast();
        self.out.push(Action::Barred { rows: self.barred.iter().map(|(w, end)| (w.clone(), *end)).collect() });
        if until <= now {
            return;
        }
        let (link, text) = match who.strip_prefix('@') {
            Some(account) => (self.accounts.get(account).and_then(|a| a.link), SHUT_OUT),
            None => (self.people.get(who).and_then(|p| p.client), EXPELLED),
        };
        if let Some(link) = link {
            self.shut(link, End::Expelled, text);
        }
        for who in self.all_barred() {
            self.release_now(&who);
        }
    }
    /// Les comptes à la porte, sous la forme que portent leurs personnages.
    pub(crate) fn outcast(&self) -> BTreeMap<Deed, Ms> {
        self.barred.iter().filter_map(|(w, end)| Some((self.seal.owner(w.strip_prefix('@')?), *end))).collect()
    }
    pub(crate) fn is_barred(&self, who: &str) -> bool {
        let shut = |until: Option<&Ms>| until.is_some_and(|until| *until > self.now);
        shut(self.barred.get(who)) || shut(self.people.get(who).and_then(|p| self.outcasts.get(&p.owner)))
    }
    /// Personnages connus à qui la porte est fermée.
    pub(crate) fn all_barred(&self) -> Vec<String> {
        let kin = self.outcasts.keys().filter_map(|owner| self.owners.get(owner)).flatten();
        self.barred.keys().filter(|w| self.people.contains_key(*w)).chain(kin).filter(|w| self.is_barred(w)).cloned().collect()
    }
    /// Prie la zone de rendre une personne à qui la porte est fermée, même au milieu d'un combat.
    pub(crate) fn release_now(&mut self, who: &str) {
        let Some(p) = self.people.get(who).filter(|_| self.is_barred(who)) else { return };
        let epoch = p.epoch;
        let Some(zone) = p.seat.scene().and_then(|s| self.scenes.get(&s)).map(|s| s.zone.clone()) else { return };
        if matches!(p.seat, Seat::Coming { sure: false, again: false, .. }) {
            self.stale(&zone, who, epoch); // aucun ticket n'est sorti : il n'y a personne à rendre
            self.unseat(who);
            self.tell_place(who, false);
        } else {
            self.to_zone(&zone, &ZoneDown::Release { who: who.to_owned(), epoch, now: true });
        }
    }

    // -- demandes ----------------------------------------------------------------------------
    pub(crate) fn from_client(&mut self, account: &str, link: Link, msg: ClientUp) {
        if let Some(a) = self.accounts.get_mut(account) {
            a.seen = self.now;
        }
        if let Some(class) = Class::of(&msg)
            && !self.admit(account, link, class, &msg)
        {
            return;
        }
        // Ce qui parle au nom du compte d'abord : ces demandes se passent d'un personnage.
        let (msg, who) = match msg {
            ClientUp::Hello { .. } => return, // la coquille a déjà lu le nouveau passeport
            ClientUp::Leave => return self.shut(link, End::Bye, "À bientôt."),
            ClientUp::Ping { t } => return self.send(link, &ClientDown::Pong { t, server_ms: self.now }, false),
            ClientUp::Enter { who } => return self.choose_hero(account, who),
            ClientUp::Act { key, command, args } => return self.act(account, key, command, args),
            ClientUp::Ask { n, view, args } => return self.view(account, n, view, args),
            msg => match self.accounts.get(account).and_then(|a| a.who.clone()) {
                Some(who) => (msg, who),
                None => return self.refuse(account, msg.name(), NOBODY),
            },
        };
        match msg {
            ClientUp::Join => self.join(&who),
            ClientUp::Say { channel, to, text } => self.say(&who, channel, &to, &text),
            ClientUp::Party { act, who: other } => self.party(&who, act, &other),
            ClientUp::Report { who: other, blame, text } => self.report(&who, &other, blame, &text),
            _ => {}
        }
    }

    /// Le jeu montre son permis de voix, que la coquille a déjà lu. La voix est celle d'un personnage : il en faut un.
    pub(crate) fn show_permit(&mut self, account: &str, link: Link, permit: Option<Permit>) {
        if let Some(a) = self.accounts.get_mut(account) {
            a.seen = self.now;
        }
        if !self.admit(account, link, Class::Voice, &ClientUp::Voice { permit: vec![] }) {
            return;
        }
        match self.accounts.get(account).and_then(|a| a.who.clone()) {
            Some(who) => self.permit(&who, permit.filter(|p| p.account == account)),
            None => self.refuse(account, "voice", NOBODY),
        }
    }

    /// Une réponse par demande refusée, sinon l'interface attendrait pour rien. Une demande au grand livre a pu être faite avant
    /// une coupure : pour elle, « renvoie », jamais « refusé ».
    pub(crate) fn admit(&mut self, account: &str, link: Link, class: Class, msg: &ClientUp) -> bool {
        let Err(wait) = self.allow(account, class) else { return true };
        self.tally.refused += 1;
        // Au sortir d'un arrêt de notre propre processus, tout ce qui attendait arrive d'un coup : ce n'est la faute de personne.
        if self.now >= self.deaf_until && self.allow(account, Class::Strike).is_err() {
            let who = self.accounts.get(account).and_then(|a| a.who.clone()).unwrap_or_default();
            self.signal(&who, "débit", format!("{} demandes refusées en une minute", self.rules.strikes));
            self.shut(link, End::Flood, "Trop de demandes à la fois.");
            return false;
        }
        let why = format!("Doucement : réessaie dans {wait} s.");
        match msg {
            ClientUp::Act { key, .. } => self.again(account, key.clone(), wait * 1000),
            ClientUp::Ask { n, .. } => self.tell_account(account, &ClientDown::Answer { n: *n, ok: false, result: code("slow"), why }),
            _ => self.refuse(account, msg.name(), &why),
        }
        false
    }
}

/// Un refus que le jeu reconnaît sans lire la phrase.
pub(crate) fn code(code: &str) -> Value {
    Value::Map(vec![("code".into(), Value::Text(code.into()))])
}
