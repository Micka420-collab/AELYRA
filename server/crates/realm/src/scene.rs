//! Serveurs de zone, scènes et couches : qui tient quoi, quand ouvrir une copie, quand en fermer une.
//!
//! Après toute coupure, la zone envoie la liste complète de ce qu'elle tient (voir `knock.rs`). Le Royaume compare et règle
//! les différences. Le même chemin sert à une coupure d'une seconde et à un redémarrage du Royaume.
use crate::{Link, Ms, SceneId, realm::*, rules::*};
use aelyra_wire::*;
use std::collections::BTreeSet;

/// Personnes déplacées à chaque battement quand on vide un serveur de zone.
const EVICT: usize = 20;

/// État d'une région, en places : ce qu'il y a, et ce qu'on veut garder de libre.
struct Need {
    live: usize,
    total: usize,
    /// Places libres jusqu'au confort, puis jusqu'à la limite.
    room: f64,
    free: f64,
    wanted: f64,
    /// Deux villes vont se toucher : du monde arrive.
    crowd: bool,
}

impl Realm {
    // -- lien ------------------------------------------------------------------------
    pub(crate) fn zone_down(&mut self, id: &str, link: Link) {
        let Some(z) = self.zones.get_mut(id).filter(|z| z.link == Some(link)) else { return };
        (z.link, z.ready) = (None, false);
        let (boot, stopping) = (z.boot, z.stopping);
        // Il avait dit qu'il s'arrêtait, et il a tout rendu : rien ne vit plus chez lui, son nom est libre.
        if stopping && !self.scenes.values().any(|s| s.zone == id) {
            self.forget_zone(id);
            return;
        }
        // Ses joueurs jouent peut-être encore : on ne donne leur place à personne avant la fin du bail, plus une marge.
        let over = z.lease_at + self.rules.times.lease + self.rules.times.lease_margin;
        self.arm(over.saturating_sub(self.now), Timer::Lease { zone: id.to_owned(), boot });
    }

    pub(crate) fn lease_over(&mut self, id: &str, boot: u64) {
        let lease = self.rules.times.lease + self.rules.times.lease_margin;
        if self.zones.get(id).is_some_and(|z| z.link.is_none() && z.boot == boot && self.now >= z.lease_at + lease) {
            self.signal("", "zone", format!("{id} n’a pas repris avant la fin de son bail"));
            self.forget_zone(id);
        }
    }
    fn forget_zone(&mut self, id: &str) {
        self.bury(id);
        self.zones.remove(id);
        self.tell_zones();
        self.wake();
    }
    /// Ce serveur s'arrête de lui-même : plus personne n'y va, plus rien ne s'y ouvre, et ceux qu'il tient vont être rendus.
    fn stopping(&mut self, id: &str) {
        if let Some(z) = self.zones.get_mut(id) {
            z.stopping = true;
        }
        for r in self.runs.values_mut().filter(|r| r.scene.and_then(|s| self.scenes.get(&s)).is_some_and(|s| s.zone == id)) {
            r.scene = None; // un donjon en cours reprendra dans une autre salle
        }
        self.drain(id, true);
    }

    /// Oublie tout ce qu'un serveur de zone mort tenait. S'il revient, il dira lui-même ce qu'il doit encore.
    pub(crate) fn bury(&mut self, id: &str) {
        let scenes: Vec<SceneId> = self.scenes.values().filter(|s| s.zone == id).map(|s| s.id).collect();
        let mut people = vec![];
        for scene in scenes {
            people.extend(self.remove_scene(scene));
        }
        for p in self.people.values_mut().filter(|p| p.parked.as_ref().is_some_and(|(zone, ..)| zone == id)) {
            p.parked = None;
        }
        self.owing.retain(|(_, zone, _)| zone != id);
        for who in people {
            self.lost(&who);
        }
        self.drop_post(id);
    }

    /// Retire une scène. Rend les personnes qui s'y trouvaient, à replacer.
    fn remove_scene(&mut self, id: SceneId) -> Vec<String> {
        let Some(s) = self.scenes.get(&id) else { return vec![] };
        let (people, booked, region, run) = (s.people.clone(), s.booked.clone(), s.region, s.run.clone());
        for who in booked {
            if let Some(Seat::Going { to, .. }) = self.people.get_mut(&who).map(|p| &mut p.seat) {
                *to = None; // le départ continue ; une autre couche sera choisie à l'arrivée du dossier
            }
        }
        if let Some(r) = self.runs.get_mut(&run).filter(|r| r.scene == Some(id)) {
            r.scene = None;
            if r.over {
                self.runs.remove(&run);
            }
        }
        self.arm(0, Timer::Retry { region });
        for who in &people {
            self.unseat(who);
        }
        self.scenes.remove(&id);
        people.into_iter().collect()
    }

    // -- messages d'une zone ------------------------------------------------------------
    pub(crate) fn from_zone(&mut self, id: &str, link: Link, msg: ZoneUp) {
        let now = self.now;
        let Some(z) = self.zones.get_mut(id).filter(|z| z.link == Some(link)) else { return };
        z.beat_at = now;
        match msg {
            ZoneUp::Here { .. } | ZoneUp::People { .. } => {
                self.signal("", "zone", format!("{id} se présente deux fois"));
                self.cut(link);
            }
            ZoneUp::Opened { scene } => self.opened(id, scene),
            ZoneUp::Closed { scene } => {
                if self.scenes.get(&scene).is_some_and(|s| s.zone == id) {
                    for who in self.remove_scene(scene) {
                        let epoch = self.people.get(&who).map_or(0, |p| p.epoch);
                        self.owing.insert((who.clone(), id.to_owned(), epoch)); // le corps n'est plus, ses derniers faits peut-être encore
                        self.lost(&who);
                    }
                    self.scale(); // quelqu'un attendait peut-être cette place
                }
            }
            ZoneUp::Ready { who, epoch } => self.ready(id, &who, epoch),
            ZoneUp::Arrived { who, epoch } => self.arrived(id, &who, epoch),
            ZoneUp::Door { who, epoch, door } => self.door(id, &who, epoch, &door),
            ZoneUp::Gone { who, epoch, exit, dossier } => self.gone(id, &who, epoch, exit, dossier),
            ZoneUp::Stays { who, epoch, why } => {
                if self.sits_in(id, &who) && self.people.get(&who).is_some_and(|p| p.epoch == epoch) {
                    self.stays(&who, &why);
                }
            }
            ZoneUp::Keep { who, dossier } => {
                if self.sits_in(id, &who) && self.people.get(&who).is_some_and(|p| dossier.epoch == p.epoch) {
                    self.write(&who, dossier);
                }
            }
            ZoneUp::Fact { n, id: key, who, epoch, kind, args } => self.fact(id, link, n, key, who, epoch, kind, args),
            ZoneUp::Ears { n, who } => self.ears(id, n, who),
            ZoneUp::Stop => self.stopping(id),
            ZoneUp::Beat { n, tick_p95_us, players: _ } => {
                (z.tick_us, z.lease_at) = (tick_p95_us, now);
                self.send(link, &ZoneDown::Beat { n, server_ms: now }, false);
            }
            ZoneUp::Signal { who, kind, score, detail } => {
                if who.is_empty() || self.sits_in(id, &who) {
                    self.signal(&who, "zone", format!("{id} {kind} {score:.2} {detail}"));
                }
            }
        }
    }

    /// Un serveur accepté dit ce qu'il tient. Chaque ligne est comparée à ce que nous savons, puis ce qu'il ne cite pas.
    pub(crate) fn zone_here(&mut self, id: &str, scenes: Vec<SceneRow>, people: Vec<PersonRow>) {
        let (scenes, people) = self.vouched(id, scenes, people);
        // Les dossiers d'abord : personne ne doit repartir d'une copie plus vieille que celle qu'on vient de lire.
        for row in &people {
            self.note(&row.who, row.dossier.clone());
        }
        // Ce qu'il doit encore, il vient de le redire en entier.
        self.owing.retain(|(_, zone, _)| zone != id);

        // Scènes : adopter celles qu'un Royaume précédent avait ouvertes, redemander celles qui manquent.
        let told: BTreeSet<SceneId> = scenes.iter().map(|s| s.scene).collect();
        for row in scenes {
            match self.scenes.get(&row.scene) {
                Some(s) if s.zone != id || s.closing => {
                    self.to_zone(id, &ZoneDown::Close { scene: row.scene });
                }
                Some(s) if row.open && !s.open => self.opened(id, row.scene),
                Some(s) if s.open => {}
                Some(_) => self.await_scene(row.scene), // elle charge encore : son délai repart avec le lien
                None => self.adopt_scene(id, row),
            }
        }
        for s in self.scenes.values().filter(|s| s.zone == id && !told.contains(&s.id)).cloned().collect::<Vec<_>>() {
            if s.open || s.closing {
                for who in self.remove_scene(s.id) {
                    self.lost(&who);
                }
            } else {
                self.send_open(s.id);
            }
        }

        let mut told = BTreeSet::new();
        for row in people {
            let (who, ties, hero, gone) = (row.who.clone(), row.ties.clone(), row.hero.clone(), matches!(row.stage, Stage::Parked | Stage::Owing));
            if self.claim(id, row) {
                if !gone && self.sits_in(id, &who) {
                    self.agree(id, &who, &ties, &hero);
                }
                told.insert(who);
            }
        }
        for who in self.people.keys().filter(|w| !told.contains(*w) && self.sits_in(id, w)).cloned().collect::<Vec<_>>() {
            match self.people.get(&who).map(|p| (p.seat.clone(), p.client.is_some())) {
                Some((Seat::Coming { again: false, .. }, true)) => self.send_expect(&who), // l'annonce s'est perdue avec le lien
                Some((Seat::Coming { again: false, .. }, false)) => {
                    self.unseat(&who);
                }
                _ => self.lost(&who),
            }
        }

        for who in self.all_barred() {
            if self.sits_in(id, &who) {
                self.release_now(&who);
            }
        }

        for (topic, value) in self.world.clone() {
            self.to_zone(id, &ZoneDown::World { topic, value });
        }
        self.awaited.remove(id);
        self.tell_zones();
        self.give_post(id);
        self.wake();
        // Ceux dont le jeu a perdu son serveur de zone pendant la coupure attendent encore.
        for who in self.people.values().filter(|p| p.eager && p.client.is_some() && !matches!(p.seat, Seat::Queued { .. })).map(|p| p.who.clone()).collect::<Vec<_>>() {
            if self.sits_in(id, &who) {
                self.seat_eager(&who);
            }
        }
    }

    /// Groupe, trêves, voix ou fiche ont pu changer pendant que le fil était coupé : la zone applique les nôtres.
    fn agree(&mut self, zone: &str, who: &str, ties: &Bonds, hero: &Hero) {
        self.retune(who);
        let mine = self.bonds(who);
        if mine != *ties {
            self.tell_ties(who, mine);
        } else if let Some(p) = self.people.get_mut(who) {
            p.voice.aired = ties.voice;
        }
        if let Some(mine) = self.people.get(who).map(|p| p.hero.clone()).filter(|h| h != hero) {
            self.to_zone(zone, &ZoneDown::Hero { who: who.to_owned(), hero: mine });
        }
    }

    fn adopt_scene(&mut self, zone: &str, row: SceneRow) {
        let Some(region) = self.rules.region(&row.region) else {
            self.to_zone(zone, &ZoneDown::Close { scene: row.scene });
            return;
        };
        let free = self.scenes.values().all(|s| s.region != region || s.layer != row.layer);
        let layer = if free && row.layer > 0 { row.layer } else { self.free_layer(region) };
        let mut draining = self.zones.get(zone).is_some_and(|z| z.draining);
        if !row.run.is_empty() {
            let run =
                self.runs.entry(row.run.clone()).or_insert_with(|| Run { dungeon: row.map.clone(), members: BTreeSet::new(), scene: None, fetch: false, over: false });
            // Une expédition rouverte ailleurs pendant une coupure a deux salles : la plus récente compte, l'autre se vide.
            match run.scene {
                Some(other) if other > row.scene => draining = true,
                other => {
                    run.scene = Some(row.scene);
                    if let Some(old) = other.and_then(|s| self.scenes.get_mut(&s)) {
                        old.draining = true;
                    }
                }
            }
        }
        let (id, open) = (row.scene, row.open);
        self.scenes.insert(
            id,
            Scene {
                id,
                zone: zone.to_owned(),
                region,
                layer,
                map: row.map,
                run: row.run,
                seed: 0,
                open,
                draining,
                closing: false,
                people: BTreeSet::new(),
                booked: BTreeSet::new(),
                empty_since: self.now,
                due: 0,
            },
        );
        if !open {
            self.await_scene(id);
        }
    }

    /// Une zone dit tenir quelqu'un, avec un titre valable. Trois cas : elle a raison, elle est en retard, ou c'est nous qui avons
    /// tout oublié. Rend faux si la ligne était périmée : ce que nous attendions de cette zone reste alors à redire.
    fn claim(&mut self, id: &str, row: PersonRow) -> bool {
        let PersonRow { who, owner, hero, epoch, scene, deed: _, stage, zone, ties, dossier } = row;
        let p = self.person_or_new(&who, owner);
        let (mine, seat) = (p.epoch, p.seat.clone());
        if epoch > p.card {
            p.card = epoch;
            self.set_hero(&who, hero);
            if let Some(link) = self.ledger {
                self.tell_known(link, &who); // s'il en a une autre, il la redira
            }
        }
        if epoch > mine {
            self.reclaim(id, &who, epoch, scene, stage, zone, &ties, dossier);
            return true;
        }
        if stage == Stage::Owing && (epoch < mine || seat.scene() != Some(scene)) {
            self.owing.insert((who.clone(), id.to_owned(), epoch));
            self.note(&who, dossier);
            return epoch == mine;
        }
        if epoch < mine {
            if stage == Stage::Parked {
                self.keep_parked(id, &who, epoch, dossier)
            } else {
                self.stale(id, &who, epoch)
            }
            return false;
        }
        // Même époque : un message s'est peut-être perdu avec le lien. L'état de la zone en tient lieu.
        match (&seat, stage) {
            (Seat::Out | Seat::Queued { .. }, Stage::Parked) => self.keep_parked(id, &who, epoch, dossier),
            (Seat::Out | Seat::Queued { .. }, _) => self.stale(id, &who, epoch),
            (_, Stage::Parked) => {
                let exit = if matches!(seat, Seat::Going { .. }) { Exit::Asked } else { Exit::Lost };
                self.gone(id, &who, epoch, exit, dossier);
            }
            // Son corps n'est plus : la zone dira `gone` dès que ses derniers faits seront enregistrés.
            (Seat::Coming { .. } | Seat::Going { .. }, Stage::Owing) => self.await_answer(&who, self.rules.times.leave),
            // Le nouveau ticket de son jeu s'est peut-être perdu avec le lien. Redit deux fois, il ne vaut qu'une fois.
            (Seat::Coming { sure: false, again: true, .. }, _) => self.send_expect(&who),
            (Seat::Coming { .. }, Stage::Expected) => self.ready(id, &who, epoch),
            (Seat::Coming { .. }, _) => self.arrived(id, &who, epoch),
            (Seat::Going { .. }, _) => {
                self.await_answer(&who, self.rules.times.leave);
                self.to_zone(id, &ZoneDown::Release { who, epoch, now: false });
            }
            (Seat::Here { .. }, _) => {}
        }
        true
    }

    /// Nous avons redémarré : la zone fait foi. Une place plus ancienne ailleurs doit être lâchée.
    #[allow(clippy::too_many_arguments)]
    fn reclaim(&mut self, id: &str, who: &str, epoch: u64, scene: SceneId, stage: Stage, zone: String, ties: &Bonds, dossier: Dossier) {
        let (mine, seat) = self.people.get(who).map_or((0, Seat::Out), |p| (p.epoch, p.seat.clone()));
        if let Some(other) = seat.scene().and_then(|s| self.scenes.get(&s)).map(|s| s.zone.clone()) {
            self.stale(&other, who, mine);
        }
        self.unseat(who);
        let known = self.scenes.get(&scene).filter(|s| s.zone == id && !s.closing).map(|s| (s.region, s.run.clone()));
        let instance = self.rules.instance;
        let Some(p) = self.people.get_mut(who) else { return };
        p.epoch = epoch;
        p.zone = zone;
        if let Some((region, run)) = &known {
            if *region != instance {
                p.region = *region;
            }
            p.run = Some(run.clone()).filter(|r| !r.is_empty());
            // Parti un instant ou non, il reste de l'expédition.
            if let Some(run) = self.runs.get_mut(run) {
                run.members.insert(who.to_owned());
            }
        }
        self.adopt_party(who, ties);
        if stage == Stage::Parked {
            self.keep_parked(id, who, epoch, dossier);
        } else if stage == Stage::Owing {
            // Son corps est déjà parti : il ne prend pas de place, seuls ses derniers faits comptent encore.
            self.note(who, dossier);
            self.owing.insert((who.to_owned(), id.to_owned(), epoch));
        } else if known.is_none() || self.outlived(who, epoch) {
            self.note(who, dossier);
            self.stale(id, who, epoch);
        } else {
            if let Some(p) = self.people.get_mut(who) {
                // Un ticket sorti avant notre arrêt est perdu pour nous : il servira peut-être, sinon la personne en redemandera un.
                p.seat = if stage == Stage::Expected { Seat::Coming { scene, pass: None, door: String::new(), sure: true, again: false } } else { Seat::Here { scene } };
            }
            if let Some(s) = self.scenes.get_mut(&scene) {
                s.people.insert(who.to_owned());
            }
            self.write(who, dossier);
            self.await_answer(who, self.rules.times.ticket + self.rules.times.answer);
            self.tell_place(who, false);
        }
    }

    /// Un compte n'a qu'un personnage dans le monde. Si deux serveurs en tiennent chacun un, le séjour le plus récent est le vrai :
    /// l'autre avait fini, et sa zone ne l'a jamais su.
    fn outlived(&mut self, who: &str, epoch: u64) -> bool {
        let Some(other) = self.sibling(who) else { return false };
        let Some((theirs, seat)) = self.people.get(&other).map(|p| (p.epoch, p.seat.clone())) else { return false };
        if theirs > epoch {
            return true;
        }
        if let Some(zone) = seat.scene().and_then(|s| self.scene_zone(s)).map(str::to_owned) {
            self.stale(&zone, &other, theirs);
        }
        self.unseat(&other);
        self.tell_place(&other, false);
        self.refuse_sibling(&other);
        false
    }

    // -- couches ---------------------------------------------------------------------------
    fn free_layer(&self, region: RegionId) -> u16 {
        let taken: BTreeSet<u16> = self.scenes.values().filter(|s| s.region == region).map(|s| s.layer).collect();
        (1..u16::MAX).find(|n| !taken.contains(n)).unwrap_or(u16::MAX)
    }

    /// Ce que porte un serveur : ses joueurs, et ce que coûte chacune de ses scènes même vide.
    fn weight(&self, zone: &str) -> usize {
        self.scenes.values().filter(|s| s.zone == zone).map(|s| self.rules.scaling.scene_weight + s.count()).sum()
    }
    /// Le serveur le moins chargé qui peut ouvrir cette région.
    fn freest(&self, region: RegionId) -> Option<&Zone> {
        let slots = |z: &Zone| self.scenes.values().filter(|s| s.zone == z.id).count();
        self.zones
            .values()
            .filter(|z| z.ready && !z.draining && z.sulk_until <= self.now && z.regions.contains(&region) && slots(z) < z.slots)
            .min_by_key(|z| (self.weight(&z.id), z.tick_us, z.id.clone()))
    }

    /// Demande à un serveur de zone libre d'ouvrir une scène. Rend son numéro, ou rien si aucun n'a de place.
    fn open_scene(&mut self, region: RegionId, map: &str, run: &str) -> Option<SceneId> {
        let Some(zone) = self.freest(region).map(|z| z.id.clone()) else {
            self.tally.full += 1;
            self.make_room(region);
            return None;
        };
        let (id, layer, seed) = (self.next(), self.free_layer(region), self.dice.number());
        self.scenes.insert(
            id,
            Scene {
                id,
                zone,
                region,
                layer,
                map: map.to_owned(),
                run: run.to_owned(),
                seed,
                open: false,
                draining: false,
                closing: false,
                people: BTreeSet::new(),
                booked: BTreeSet::new(),
                empty_since: self.now,
                due: 0,
            },
        );
        self.send_open(id);
        Some(id)
    }
    /// Toute scène qui s'ouvre ou se ferme a une échéance : aucune ne peut bloquer sa région, ni une place de serveur, pour toujours.
    fn await_scene(&mut self, id: SceneId) {
        let due = self.now + self.rules.times.open;
        if let Some(s) = self.scenes.get_mut(&id) {
            s.due = due;
            self.arm(self.rules.times.open, Timer::Open { scene: id });
        }
    }
    fn send_open(&mut self, id: SceneId) {
        self.await_scene(id);
        let Some(s) = self.scenes.get(&id).cloned() else { return };
        let region = self.rules.regions[s.region].id.clone();
        let deed = self.seal.scene(&s.zone, id, &region, &s.map, &s.run);
        self.to_zone(&s.zone, &ZoneDown::Open { scene: id, region, layer: s.layer, seed: s.seed, map: s.map, run: s.run, deed });
    }
    pub(crate) fn open_failed(&mut self, id: SceneId) {
        let Some(s) = self.scenes.get(&id).filter(|s| (!s.open || s.closing) && self.now >= s.due) else { return };
        if !self.zones.get(&s.zone).is_some_and(|z| z.ready) {
            return; // lien coupé : la reprise refera la demande, avec une nouvelle échéance
        }
        let (zone, region, closing) = (s.zone.clone(), s.region, s.closing);
        if closing {
            self.signal_once(&format!("close {id}"), "zone", format!("{zone} n’a pas fermé {}", self.rules.regions[region].id));
            self.close_scene(id);
            return;
        }
        self.signal("", "zone", format!("{zone} n’a pas ouvert {}", self.rules.regions[region].id));
        if let Some(z) = self.zones.get_mut(&zone) {
            z.sulk_until = self.now + self.rules.times.open / 2;
        }
        // La place du serveur reste comptée jusqu'à ce qu'il dise `closed` : il charge peut-être encore.
        self.close_scene(id);
        self.want_layer(region);
        self.scale();
    }

    fn opened(&mut self, zone: &str, id: SceneId) {
        let Some(s) = self.scenes.get_mut(&id).filter(|s| s.zone == zone && !s.closing) else {
            self.to_zone(zone, &ZoneDown::Close { scene: id });
            return;
        };
        s.open = true;
        s.empty_since = self.now;
        let (region, run) = (s.region, s.run.clone());
        if run.is_empty() { self.pump(region) } else { self.gather(&run) }
    }
    /// Appelle dans la salle ouverte d'une expédition ceux qui y sont attendus : une seule fois, à sa naissance, puis selon leur demande.
    fn gather(&mut self, run: &str) {
        let region = self.rules.instance;
        let Some(id) = self.runs.get(run).and_then(|r| r.scene) else { return };
        if !self.awake() || !self.scenes.get(&id).is_some_and(|s| s.open) {
            return;
        }
        let Some(r) = self.runs.get_mut(run) else { return };
        let fetch = std::mem::take(&mut r.fetch);
        for who in r.members.clone() {
            match self.people.get(&who).map(|p| (p.seat.here().is_some(), p.eager)) {
                Some((true, _)) if fetch => {
                    if let Err(why) = self.travel(&who, region, Some(id), "run") {
                        self.notice(&who, Tone::Travel, &why);
                    }
                }
                Some((false, true)) => self.seat_eager(&who),
                _ => {}
            }
        }
    }

    /// Ouvre la salle d'une expédition si elle n'en a pas. Rend faux si aucun serveur n'a de place.
    pub(crate) fn open_run(&mut self, run: &str) -> bool {
        let Some(r) = self.runs.get(run).filter(|r| !r.over) else { return false };
        if r.scene.is_some() {
            return true;
        }
        let map = r.dungeon.clone();
        let scene = self.open_scene(self.rules.instance, &map, run);
        if let Some(r) = self.runs.get_mut(run) {
            r.scene = scene;
        }
        scene.is_some()
    }

    /// Plus de place nulle part : ferme tout de suite une scène vide dont personne n'a plus besoin, sans attendre son délai.
    /// Quand des gens attendent pour de bon, une région garde sa marge jusqu'à sa limite, et non plus jusqu'à son confort.
    fn make_room(&mut self, region: RegionId) {
        let urgent = region == self.rules.instance || !self.queues[region].is_empty() || self.need(region).free < 1.0;
        let spare = |s: &Scene| {
            let (need, r) = (self.need(s.region), &self.rules.regions[s.region]);
            let left = if urgent { need.free - r.hard as f64 } else { need.room - r.soft as f64 };
            s.run.is_empty() && need.live > r.min && left >= need.wanted
        };
        let useless = |s: &&Scene| {
            let host = self.zones.get(&s.zone).is_some_and(|z| z.ready && !z.draining && z.regions.contains(&region));
            host && s.open && !s.closing && s.count() == 0 && (s.draining || self.runs.get(&s.run).is_some_and(|r| r.over) || spare(s))
        };
        if let Some(id) = self.scenes.values().find(useless).map(|s| s.id) {
            self.close_scene(id);
        }
    }
    /// Demande à la zone de décharger une scène. Plus personne n'y entre, et sa place reste prise jusqu'à ce qu'elle dise `closed`.
    fn close_scene(&mut self, id: SceneId) {
        let Some(s) = self.scenes.get_mut(&id) else { return };
        s.closing = true;
        let (zone, run) = (s.zone.clone(), s.run.clone());
        if let Some(r) = self.runs.get_mut(&run).filter(|r| r.scene == Some(id)) {
            r.scene = None;
            if r.over {
                self.runs.remove(&run);
            }
        }
        self.await_scene(id);
        self.to_zone(&zone, &ZoneDown::Close { scene: id });
    }

    /// Prépare une couche de plus, si une n'est pas déjà en route.
    pub(crate) fn want_layer(&mut self, region: RegionId) {
        // Une salle de donjon ne s'ouvre que pour une expédition, par `open_run`.
        if region == self.rules.instance || !self.awake() || self.scenes.values().any(|s| s.region == region && !s.open && !s.closing) {
            return;
        }
        // Rouvrir une couche qui se vidait coûte moins cher qu'en charger une neuve.
        let back =
            self.scenes.values().find(|s| s.region == region && s.open && s.draining && !s.closing && self.zones.get(&s.zone).is_some_and(|z| z.ready && !z.draining));
        if let Some(id) = back.map(|s| s.id) {
            if let Some(s) = self.scenes.get_mut(&id) {
                s.draining = false;
            }
            self.arm(0, Timer::Retry { region });
            return;
        }
        if self.scenes.values().filter(|s| s.region == region && !s.closing).count() < self.rules.regions[region].max {
            self.open_scene(region, "", "");
        }
    }

    /// Personnes attendues d'ici quelques minutes parce que deux villes vont se toucher. L'heure suffit à le savoir.
    fn expected_crowd(&self, region: RegionId) -> f64 {
        let r = &self.rules;
        let Some(me) = r.regions[region].walker else { return 0.0 };
        let mut crowd = 0.0;
        for (i, other) in r.regions.iter().enumerate() {
            let Some(w) = other.walker.filter(|w| *w != me) else { continue };
            if r.meeting(me, w, self.now).is_some_and(|m| m.open.saturating_sub(r.scaling.crossing_lead) <= self.now) {
                crowd += self.scenes.values().filter(|s| s.region == i).map(Scene::count).sum::<usize>() as f64 * r.scaling.crossing_share;
            }
        }
        crowd
    }

    /// Où en est une région. Quand personne n'y est ni n'y va, son minimum de couches suffit : une marge gardée pour personne
    /// prendrait la place d'un donjon.
    fn need(&self, region: RegionId) -> Need {
        let r = &self.rules.regions[region];
        let counts = || self.scenes.values().filter(|s| s.region == region && !s.draining && !s.closing).map(Scene::count);
        let (total, queue, crowd) = (counts().sum::<usize>(), self.queues[region].len(), self.expected_crowd(region));
        let quiet = total + queue == 0 && crowd == 0.0;
        Need {
            live: counts().count(),
            total,
            room: counts().map(|n| r.soft.saturating_sub(n)).sum::<usize>() as f64,
            free: counts().map(|n| r.hard.saturating_sub(n)).sum::<usize>() as f64,
            wanted: if quiet { 0.0 } else { (r.soft as f64 * self.rules.scaling.spare_share).max(crowd) + queue as f64 },
            crowd: crowd > 0.0,
        }
    }

    /// Battement régulier : ouvrir avant que ce soit plein, vider ce qui ne sert plus, fermer ce qui est vide. Quand les places
    /// manquent, l'ordre compte : le minimum de chaque région, puis les gens qui attendent, puis les marges.
    pub(crate) fn scale(&mut self) {
        if !self.awake() {
            return;
        }
        let rules = self.rules.clone();
        for (region, r) in rules.regions.iter().enumerate() {
            if self.need(region).live < r.min {
                self.want_layer(region);
            }
        }
        // Une place a pu se rouvrir sans bruit, par exemple à la fin d'une mise à jour : personne n'attend pour rien.
        for region in 0..self.queues.len() {
            if !self.queues[region].is_empty() {
                self.pump(region);
            }
        }
        // Une salle qui n'a pas pu s'ouvrir, ou dont le serveur est mort, se rouvre tant que quelqu'un l'attend.
        let eager = |who: &String| self.people.get(who).is_some_and(|p| p.eager && p.client.is_some() && p.seat == Seat::Out && p.run.is_some());
        let waiting: Vec<String> =
            self.runs.iter().filter(|(_, r)| !r.over && (r.fetch || r.scene.is_none() && r.members.iter().any(eager))).map(|(id, _)| id.clone()).collect();
        for run in waiting {
            self.open_run(&run);
            self.gather(&run);
        }
        for (region, r) in rules.regions.iter().enumerate() {
            if r.kind == Kind::Instance {
                continue;
            }
            let Need { live, total, room, wanted, crowd, .. } = self.need(region);
            if room < wanted {
                self.low_since[region] = None;
                self.want_layer(region);
            } else if live > r.min && !crowd && total as f64 <= rules.scaling.merge_share * (r.soft * (live - 1)) as f64 {
                let since = *self.low_since[region].get_or_insert(self.now);
                if self.now >= since + rules.scaling.merge_hold {
                    // La moins remplie n'accueille plus personne. Personne n'est déplacé de force : elle se vide d'elle-même.
                    let least = self.scenes.values_mut().filter(|s| s.region == region && !s.draining && !s.closing).min_by_key(|s| (s.count(), std::cmp::Reverse(s.id)));
                    if let Some(s) = least {
                        s.draining = true;
                    }
                    self.low_since[region] = None;
                }
            } else {
                self.low_since[region] = None;
            }
        }
        self.evict();
        let old = |s: &Scene, after: Ms| s.count() == 0 && self.now >= s.empty_since + after;
        let empty: Vec<SceneId> = self
            .scenes
            .values()
            .filter(|s| s.open && !s.closing)
            .filter(|s| if s.run.is_empty() { s.draining && old(s, rules.scaling.empty) } else { old(s, rules.scaling.empty_instance) })
            .map(|s| s.id)
            .collect();
        for id in empty {
            self.close_scene(id);
        }
        self.spread();
    }

    /// Une région où il n'y a personne quitte un serveur chargé pour un autre qui l'est moins : ainsi, un serveur qui arrive prend sa
    /// part, et personne n'est déplacé. Une seule à la fois : la suivante attend que celle-ci soit rouverte.
    fn spread(&mut self) {
        if self.scenes.values().any(|s| s.closing || !s.open) {
            return;
        }
        let step = self.rules.scaling.scene_weight;
        let idle = |s: &&Scene| !s.draining && s.run.is_empty() && s.count() == 0 && self.queues[s.region].is_empty();
        let gain = |s: &Scene| (self.weight(&s.zone) + 1).checked_sub(self.weight(&self.freest(s.region)?.id) + 2 * step).filter(|g| *g > 0);
        let best = self.scenes.values().filter(idle).filter_map(|s| Some((gain(s)?, s.id, s.region))).max();
        // Hors de son minimum, une couche vide se ferme d'elle-même. Et l'on ne ferme pas une ville où la foule va passer.
        if let Some((_, id, region)) = best
            && let Need { live, crowd: false, .. } = self.need(region)
            && live <= self.rules.regions[region].min
        {
            self.close_scene(id);
            self.want_layer(region);
        }
    }

    // -- mise à jour sans coupure ------------------------------------------------------------
    pub(crate) fn drain(&mut self, zone: &str, on: bool) {
        let Some(z) = self.zones.get_mut(zone) else { return };
        let on = on || z.stopping;
        z.draining = on;
        for s in self.scenes.values_mut().filter(|s| s.zone == zone) {
            let replaced = !s.run.is_empty() && self.runs.get(&s.run).and_then(|r| r.scene) != Some(s.id);
            s.draining = on || replaced;
        }
        self.scale();
    }
    /// Mène doucement ailleurs les personnes d'un serveur qu'on vide. La zone refuse tant que quelqu'un se bat.
    fn evict(&mut self) {
        let leaving = |from: &str| -> Vec<(String, RegionId)> {
            let inside = self.scenes.values().filter(|s| s.run.is_empty() && self.zones.get(&s.zone).is_some_and(|z| z.draining && z.ready));
            let all = inside.flat_map(|s| s.people.iter().map(move |who| (who.clone(), s.region)));
            let mut all: Vec<_> = all.filter(|(who, _)| who.as_str() > from && self.people.get(who).is_some_and(|p| matches!(p.seat, Seat::Here { .. }))).collect();
            all.sort();
            all
        };
        // On reprend après la dernière personne priée de partir : quelques-unes qui se battent ne retiennent pas les autres.
        let mut next = leaving(&self.evicted);
        if next.is_empty() {
            next = leaving("");
        }
        self.evicted = String::new();
        let mut full = BTreeSet::new();
        for (who, region) in next.into_iter().take(EVICT) {
            if !full.contains(&region) && self.travel(&who, region, None, "layer").is_err() {
                full.insert(region); // pas encore de place ailleurs : au prochain battement
            }
            self.evicted = who;
        }
    }
}
