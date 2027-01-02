//! La voix, vue du Royaume : qui a une place chez le relais vocal, et tout ce que le relais doit savoir d'elle.
//!
//! Aucun son ne passe ici. Une seule fonction décide, [`Realm::tune`] : elle refait la fiche d'une personne à partir de l'état du
//! moment, et ne l'envoie que si elle a changé. Elle passe à la fin de chaque événement, pour ceux qu'il a touchés : le relais ne
//! voit jamais un état à moitié changé, et `audit` retrouve toute fiche qu'on aurait oublié de redire.
//!
//! Une clé ne sert qu'à une vie du relais. Il compte les paquets de chaque place ; s'il oubliait son compte en gardant la clé, un
//! vieux paquet serait repris pour un neuf. Dès que son lien tombe, des deux côtés, toutes les places se ferment.
use crate::{Link, Ms, realm::*, seal::Deed};
use aelyra_voice::receipt;
use aelyra_wire::*;
use aws_lc_rs::hmac;
use std::collections::{BTreeMap, BTreeSet};

/// Ni un passeport ni un permis ne valent plus longtemps que cela après leur signature.
pub const LONGEST: Ms = 48 * 3_600_000;
/// Un signalement se retient ici plus longtemps que le grand livre ne le redit : un jour, chez lui.
const BLAMED: Ms = 48 * 3_600_000;

/// Permis de voix, vérifié par la coquille : les canaux ouverts à un compte, signés à cette heure et valables jusqu'à l'autre. Il ne
/// dit pas pourquoi.
#[derive(Clone, Debug, PartialEq)]
pub struct Permit {
    pub account: String,
    pub open: VoiceOpen,
    pub issued: Ms,
    pub until: Ms,
}

/// Une place chez le relais.
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct Post {
    pub seat: u32,
    pub key: [u8; 32],
}

/// Ce que le Royaume sait de la voix d'une personne.
#[derive(Clone, Debug, Default)]
pub struct Singer {
    /// Réglages et silence, tenus par le grand livre. Fermée tant qu'il n'a rien dit.
    pub on: bool,
    pub foes: bool,
    pub silent: Ms,
    /// Montré par son jeu, et valable pour cette connexion seulement.
    pub(crate) permit: Option<Permit>,
    pub(crate) asked: bool,
    pub(crate) post: Option<Post>,
    /// La dernière fiche envoyée au relais, et la raison donnée au jeu s'il n'a pas de place.
    pub(crate) card: Vec<u8>,
    pub(crate) told: Option<VoiceOff>,
    /// Ce que sa zone croit : doit-elle dire ses positions au relais ?
    pub(crate) aired: bool,
}
impl Singer {
    /// Elle a une place chez le relais.
    pub fn open(&self) -> bool {
        self.post.is_some()
    }
    /// Sa connexion est finie. Sa place se fermera avec l'événement en cours.
    pub(crate) fn hang_up(&mut self) {
        (self.permit, self.asked, self.told) = (None, false, None);
    }
}

/// Le relais écouté, et les places des serveurs de zone.
#[derive(Clone)]
pub(crate) struct Relay {
    pub link: Option<Link>,
    pub boot: u64,
    pub ready: bool,
    /// Où l'écoutent les joueurs, et où l'écoutent les serveurs de zone, souvent par un autre chemin.
    address: (String, u16),
    inner: (String, u16),
    pub seen: Ms,
    /// Clé des reçus : la même tant que vit ce Royaume, pour qu'un signalement survive à une reprise du relais.
    proof: [u8; 32],
    check: hmac::Key,
    /// Les places des serveurs de zone, et tous les numéros en service.
    pub posts: BTreeMap<String, Post>,
    seats: BTreeSet<u32>,
    /// Heure de signature du dernier permis montré par chaque compte : un plus ancien ne vaut plus rien.
    issued: BTreeMap<Deed, Ms>,
    /// Signalements déjà remis à l'équipe : quand, par qui, et qui.
    blamed: BTreeSet<(Ms, String, String)>,
    /// Personnes dont la fiche est à refaire à la fin de l'événement.
    pub untuned: BTreeSet<String>,
}
impl Relay {
    pub fn new(proof: [u8; 32]) -> Self {
        Self {
            link: None,
            boot: 0,
            ready: false,
            address: Default::default(),
            inner: Default::default(),
            seen: 0,
            check: receipt::key(&proof),
            proof,
            posts: BTreeMap::new(),
            seats: BTreeSet::new(),
            issued: BTreeMap::new(),
            blamed: BTreeSet::new(),
            untuned: BTreeSet::new(),
        }
    }
}

fn unhex(text: &str) -> Option<Vec<u8>> {
    let digit = |b: u8| (b as char).to_digit(16).map(|d| d as u8);
    text.as_bytes().chunks(2).map(|two| Some(digit(two[0])? << 4 | digit(*two.get(1)?)?)).collect()
}

impl Realm {
    /// Personnes qui ont une place chez le relais.
    pub fn voices(&self) -> usize {
        self.people.values().filter(|p| p.voice.open()).count()
    }
    pub fn has_relay(&self) -> bool {
        self.relay.ready
    }
    /// Les canaux ouverts à cette personne en ce moment. Aucun si sa voix est fermée, quelle qu'en soit la raison.
    pub fn voice_open(&self, who: &str) -> Option<VoiceOpen> {
        self.heard_on(self.people.get(who)?).ok()
    }
    /// Le relais est là, et nous savons où est chacun.
    fn on_air(&self) -> bool {
        self.relay.ready && self.awake()
    }

    // -- le relais ---------------------------------------------------------------------------
    pub(crate) fn relay_up(&mut self, link: Link) {
        self.links.insert(link, Peer::Voice);
        self.arm(self.rules.times.zone_silence, Timer::Silence { link });
        self.send(link, &VoiceDown::Hello { contract: CONTRACT, server_ms: self.now, proof: self.relay.proof }, false);
    }

    /// Dernière nouvelle de ce lien. Celui qui ne s'est pas encore présenté n'en a donné aucune.
    pub(crate) fn relay_seen(&self, link: Link) -> Ms {
        if self.relay.link == Some(link) { self.relay.seen } else { 0 }
    }

    pub(crate) fn from_relay(&mut self, link: Link, msg: VoiceUp) {
        match msg {
            VoiceUp::Here { contract, boot, address, port, inner, inner_port } => {
                // Un seul relais à la fois : deux moitiés du monde ne s'entendraient pas. Le dernier démarré reste.
                let why = if contract != CONTRACT {
                    "Le relais vocal parle une autre version du contrat"
                } else if self.relay.link.is_some_and(|l| l != link) && boot < self.relay.boot {
                    "Un relais vocal plus récent tient déjà la voix"
                } else {
                    ""
                };
                if !why.is_empty() {
                    self.signal("", "relais vocal", why);
                    self.send(link, &VoiceDown::Away { why: why.into() }, false);
                    self.cut(link);
                    return;
                }
                if let Some(old) = self.relay.link.filter(|old| *old != link) {
                    self.send(old, &VoiceDown::Away { why: "Un relais vocal plus récent prend la voix".into() }, false);
                    self.cut(old);
                }
                self.silent_air(); // « me voici » veut dire « je ne tiens rien », même dit deux fois sur le même lien
                let r = &mut self.relay;
                (r.link, r.boot, r.ready, r.seen) = (Some(link), boot, true, self.now);
                (r.address, r.inner) = ((address, port), (inner, inner_port));
                self.air();
            }
            VoiceUp::Beat { n } if self.relay.link == Some(link) => {
                self.relay.seen = self.now;
                self.send(link, &VoiceDown::Beat { n, server_ms: self.now }, false);
            }
            VoiceUp::Beat { .. } => {}
        }
    }

    pub(crate) fn relay_down(&mut self, link: Link) {
        if self.relay.link == Some(link) {
            (self.relay.link, self.relay.ready) = (None, false);
            self.silent_air();
        }
    }

    /// Plus aucune place : le relais les a oubliées, ou va les oublier.
    fn silent_air(&mut self) {
        for zone in std::mem::take(&mut self.relay.posts).into_keys() {
            self.to_zone(&zone, &ZoneDown::Voiceless {});
        }
        self.relay.seats.clear();
        for (who, p) in self.people.iter_mut().filter(|(_, p)| p.voice.open()) {
            p.voice.post = None;
            self.relay.untuned.insert(who.clone());
        }
    }
    /// Donne une place à tous ceux qui en attendent une. Appelée quand le relais arrive, ou quand le Royaume se réveille.
    pub(crate) fn air(&mut self) {
        if !self.on_air() {
            return;
        }
        for zone in self.zones.keys().filter(|id| !self.relay.posts.contains_key(*id)).cloned().collect::<Vec<_>>() {
            self.give_post(&zone);
        }
        self.relay.untuned.extend(self.people.iter().filter(|(_, p)| p.voice.asked).map(|(who, _)| who.clone()));
    }

    // -- places ------------------------------------------------------------------------------
    /// Un numéro et une clé que personne ne peut deviner. Le numéro n'est pas un secret, mais il ne dit rien non plus.
    fn draw(&mut self) -> Post {
        loop {
            let (seat, key) = (self.dice.number() as u32, self.dice.block());
            if seat != 0 && self.relay.seats.insert(seat) {
                return Post { seat, key };
            }
        }
    }
    /// Le relais oublie cette place.
    fn leave(&mut self, post: &Post) {
        self.relay.seats.remove(&post.seat);
        if let Some(link) = self.relay.link {
            self.send(link, &VoiceDown::Leave { seat: post.seat }, false);
        }
    }

    /// Donne à un serveur de zone sa place, ou la lui redit : le message a pu se perdre avec le lien.
    pub(crate) fn give_post(&mut self, id: &str) {
        if !self.on_air() {
            self.to_zone(id, &ZoneDown::Voiceless {}); // elle garde peut-être une place d'avant la coupure
            return;
        }
        if !self.relay.posts.contains_key(id) {
            let post = self.draw();
            if let Some(link) = self.relay.link {
                self.send(link, &VoiceDown::Post { seat: post.seat, key: post.key }, false);
            }
            self.relay.posts.insert(id.to_owned(), post);
            self.relay.untuned.extend(self.scenes.values().filter(|s| s.zone == id).flat_map(|s| s.people.iter().cloned()));
        }
        if let Some(Post { seat, key }) = self.relay.posts.get(id).cloned() {
            let (address, port) = self.relay.inner.clone();
            self.to_zone(id, &ZoneDown::Voice { seat, key, address, port });
        }
    }
    /// Ce serveur de zone est mort. Le suivant aura une autre clé, même s'il porte le même nom.
    pub(crate) fn drop_post(&mut self, id: &str) {
        if let Some(post) = self.relay.posts.remove(id) {
            self.leave(&post);
        }
    }

    /// Quelque chose a changé pour cette personne : sa fiche sera refaite à la fin de l'événement.
    pub(crate) fn retune(&mut self, who: &str) {
        self.relay.untuned.insert(who.to_owned());
    }
    pub(crate) fn tune_up(&mut self) {
        while let Some(who) = self.relay.untuned.pop_first() {
            self.tune(&who);
        }
    }

    /// Ce personnage n'existe plus : sa place non plus.
    pub(crate) fn forget_voice(&mut self, who: &str) {
        if let Some(post) = self.people.get_mut(who).and_then(|p| p.voice.post.take()) {
            self.leave(&post);
        }
    }

    /// Ce permis est le dernier que ce compte nous ait montré. L'accord d'un parent, une fois retiré, ne revient pas avec une vieille
    /// feuille encore valable.
    fn latest(&mut self, owner: Deed, permit: &Permit) -> bool {
        let now = self.now;
        let last = self.relay.issued.get(&owner).copied().unwrap_or(0);
        if permit.issued > last {
            self.relay.issued.retain(|_, at| *at + LONGEST > now); // tout ce qui fut signé avant est périmé
            self.relay.issued.insert(owner, permit.issued);
        }
        permit.issued >= last
    }

    /// Le jeu montre le permis de son compte. `None` : la coquille n'y a reconnu aucune signature valable.
    pub(crate) fn permit(&mut self, who: &str, permit: Option<Permit>) {
        let Some(owner) = self.people.get(who).map(|p| p.owner) else { return };
        let permit = permit.filter(|m| self.latest(owner, m));
        let Some(p) = self.people.get_mut(who) else { return };
        // Un permis signé plus tard prolonge la place qui tient : personne n'est coupé au milieu d'une phrase parce qu'une feuille
        // change. Le même, remontré, dit que la place ne marche plus : il en faut une neuve.
        let longer = permit.as_ref().is_some_and(|new| p.voice.permit.as_ref().is_some_and(|old| new.issued > old.issued));
        p.voice.permit = permit;
        (p.voice.asked, p.voice.told) = (true, None);
        let until = p.voice.permit.as_ref().map_or(0, |m| m.until);
        if let Some(old) = p.voice.post.take_if(|_| !longer) {
            self.leave(&old);
        }
        if let Some(left) = until.checked_sub(self.now) {
            self.arm(left, Timer::Permit { who: who.to_owned() });
        }
        self.retune(who);
    }

    /// Les canaux ouverts à cette personne en ce moment, ou ce qui lui manque.
    fn heard_on(&self, p: &Person) -> Result<VoiceOpen, VoiceOff> {
        let permit = p.voice.permit.as_ref().filter(|m| m.until > self.now).ok_or(VoiceOff::Closed)?;
        let open = &permit.open;
        if !(open.near || open.party || open.guild) {
            Err(VoiceOff::Closed)
        } else if !p.voice.on {
            Err(VoiceOff::Off)
        } else if !self.on_air() {
            Err(VoiceOff::Away)
        } else {
            Ok(open.clone())
        }
    }

    /// Tout ce que le relais doit savoir d'une personne. L'époque et le lieu viennent du Royaume, jamais de la zone.
    fn card(&self, p: &Person, open: VoiceOpen, post: &Post) -> VoiceDown {
        let scene = p.seat.here().and_then(|s| self.scenes.get(&s));
        let at = scene.and_then(|s| Some((s, self.relay.posts.get(&s.zone)?)));
        VoiceDown::Person {
            seat: post.seat,
            key: post.key,
            who: p.who.clone(),
            account: p.number,
            open,
            ties: Bonds { voice: true, ..self.bonds(&p.who) },
            foes: p.voice.foes,
            silent_ms: p.voice.silent,
            post: at.map_or(0, |(_, post)| post.seat),
            epoch: at.map_or(0, |_| p.epoch),
            scene: at.map_or(0, |(s, _)| s.id),
            zone: p.zone.clone(),
            muted: p.muted.iter().copied().collect(),
            blocked: p.blocked.iter().copied().collect(),
        }
    }

    /// Accorde la place d'une personne avec ce que nous savons d'elle : l'ouvre, la redit, ou la ferme.
    fn tune(&mut self, who: &str) {
        let Some(p) = self.people.get(who) else { return };
        match self.heard_on(p) {
            Ok(open) => {
                let (post, fresh) = match &p.voice.post {
                    Some(post) => (post.clone(), false),
                    None => (self.draw(), true),
                };
                let Some(p) = self.people.get(who) else { return };
                let msg = self.card(p, open, &post);
                let card = msg.encode().unwrap_or_default();
                if fresh || card != p.voice.card {
                    if let Some(link) = self.relay.link {
                        self.send(link, &msg, false);
                    }
                    if let Some(p) = self.people.get_mut(who) {
                        (p.voice.card, p.voice.told) = (card, None);
                        p.voice.post = Some(post.clone());
                    }
                }
                if fresh {
                    let (address, port) = self.relay.address.clone();
                    self.tell(who, &ClientDown::Voice { seat: post.seat, key: post.key, address, port });
                }
            }
            Err(why) => {
                let Some(p) = self.people.get_mut(who) else { return };
                let (old, asked) = (p.voice.post.take(), p.voice.asked);
                let news = asked && p.voice.told.replace(why) != Some(why);
                if let Some(old) = old {
                    self.leave(&old);
                }
                if news {
                    self.tell(who, &ClientDown::Voiceless { why });
                }
            }
        }
        if self.people.get(who).is_some_and(|p| p.voice.aired != p.voice.open()) {
            let ties = self.bonds(who); // la zone ne dit au relais que les positions de ceux qui ont ouvert leur voix
            self.tell_ties(who, ties);
        }
    }

    // -- signaler une voix ---------------------------------------------------------------------
    /// Un signalement montre un reçu : qui, quand, sur quel canal, et la signature du relais. S'il est vrai, rend ce que le grand
    /// livre a besoin de savoir ; il jugera du temps écoulé et du reste.
    pub(crate) fn receipt(&self, who: &str, args: &[Value]) -> Option<Vec<Value>> {
        let [Value::Text(speaker), Value::Int(at), Value::Text(channel), Value::Text(proof)] = args else { return None };
        let channel = VoiceChannel::ALL.into_iter().find(|c| c.name() == channel)?;
        let (at_ms, proof) = (u64::try_from(*at).ok()?, unhex(proof)?);
        receipt::good(&self.relay.check, who, speaker, at_ms, channel, &proof).then(|| args[..3].to_vec())
    }

    /// Une voix signalée, que l'équipe doit relire. Aucun son n'a été gardé. Le grand livre la redit à chaque nouveau lien, au cas où
    /// elle se serait perdue : l'équipe ne la reçoit qu'une fois.
    pub(crate) fn blamed(&mut self, by: String, who: String, at: Ms, channel: VoiceChannel) {
        let told = &mut self.relay.blamed;
        told.retain(|(at, ..)| self.now.saturating_sub(*at) < BLAMED);
        if told.insert((at, by.clone(), who.clone())) {
            self.out.push(Action::Report { by, who, blame: Blame::Voice, text: String::new(), heard: vec![(at, channel.name().into())] });
        }
    }

    /// Voir `audit`.
    pub(crate) fn audit_voice(&self, bad: &mut Vec<String>) {
        let mut seats = BTreeSet::new();
        for post in self.relay.posts.values().chain(self.people.values().filter_map(|p| p.voice.post.as_ref())) {
            if post.seat == 0 || !seats.insert(post.seat) {
                bad.push(format!("la place de voix {} est donnée deux fois", post.seat));
            }
        }
        if seats != self.relay.seats {
            bad.push("les numéros de voix en service ne sont pas ceux des places".into());
        }
        for p in self.people.values() {
            let want = self.heard_on(p).ok();
            if want.is_some() != p.voice.open() {
                bad.push(format!("{} : une place de voix, ou non ?", p.who));
            }
            if p.voice.permit.is_some() && p.client.is_none() {
                bad.push(format!("{} : un permis de voix sans connexion", p.who));
            }
            if p.number != self.number(&p.owner) {
                bad.push(format!("{} porte le nombre d’un autre compte", p.who));
            }
            if p.voice.aired != p.voice.open() && p.seat.scene().is_some() {
                bad.push(format!("la zone de {} ne sait pas si elle doit dire où", p.who));
            }
            if let (Some(open), Some(post)) = (want, &p.voice.post)
                && self.card(p, open, post).encode().ok().as_ref() != Some(&p.voice.card)
            {
                bad.push(format!("le relais vocal a une vieille fiche de {}", p.who));
            }
        }
        for z in self.zones.values() {
            if self.relay.posts.contains_key(&z.id) != self.on_air() {
                bad.push(format!("{} : une place chez le relais, ou non ?", z.id));
            }
        }
        if !self.relay.posts.keys().all(|id| self.zones.contains_key(id)) {
            bad.push("un serveur de zone oublié a gardé sa place chez le relais".into());
        }
        if !self.relay.untuned.is_empty() {
            bad.push("des fiches de voix attendent encore".into());
        }
    }
}
