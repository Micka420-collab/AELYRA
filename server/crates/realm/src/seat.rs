//! Places : entrer dans le monde, passer d'un serveur de zone à l'autre, revenir après une coupure.
//!
//! Un passage suit toujours le même chemin : une place est retenue à l'arrivée, puis la zone de départ rend le
//! personnage, puis la zone d'arrivée se prépare, et seulement alors la personne reçoit son ticket. À aucun moment
//! deux zones ne tiennent le même personnage, et à aucun moment personne ne le tient sans copie de secours.
use crate::{Ms, SceneId, realm::*, rules::*};
use aelyra_wire::*;

/// Au-delà, on arrête de chercher une autre couche et on laisse la personne réessayer.
const TRIES: u8 = 3;
const WAKING: &str = "Le royaume se réveille. Les portes rouvrent dans un instant.";
const NO_ROOM: &str = "Aucune place pour ton donjon en ce moment. Réessaie dans une minute.";

impl Realm {
    fn scene_zone(&self, scene: SceneId) -> Option<&str> {
        self.scenes.get(&scene).map(|s| s.zone.as_str())
    }
    /// Vrai si cette zone tient, ou attend, cette personne.
    pub(crate) fn sits_in(&self, zone: &str, who: &str) -> bool {
        self.people.get(who).and_then(|p| p.seat.scene()).and_then(|s| self.scene_zone(s)) == Some(zone)
    }

    // -- entrer ---------------------------------------------------------------------
    pub(crate) fn enter(&mut self, who: &str) {
        if let Some(p) = self.people.get_mut(who) {
            p.eager = true;
            p.tries = 0;
        }
        self.seat_eager(who);
    }

    /// Sert une personne qui attend une place, si c'est possible maintenant.
    pub(crate) fn seat_eager(&mut self, who: &str) {
        if !self.awake() {
            self.tell(who, &ClientDown::Wait { why: Delay::Waking, place: 0 });
            return;
        }
        let Some(p) = self.people.get(who).filter(|p| p.eager && p.client.is_some()) else { return };
        match p.seat.clone() {
            Seat::Out => {
                let region = p.region;
                match p.run.clone().filter(|r| self.run_open_to(r, who)) {
                    Some(run) => self.go_to_run(who, &run),
                    None => self.go_in(who, region, ""),
                }
            }
            Seat::Queued { region, .. } => self.tell_queue(who, region),
            // Son corps est là-bas, ou peut y être : un ticket est sorti. On rattache la nouvelle connexion, sans rien déplacer.
            Seat::Here { scene } | Seat::Coming { scene, sure: true, .. } => {
                if self.scene_zone(scene).and_then(|z| self.zones.get(z)).is_some_and(|z| z.ready) {
                    self.expect(who, scene, "", true);
                } else {
                    self.tell(who, &ClientDown::Wait { why: Delay::Opening, place: 0 });
                }
            }
            Seat::Coming { .. } | Seat::Going { .. } => {} // la réponse de la zone est en route
        }
    }

    pub(crate) fn run_open_to(&self, run: &str, who: &str) -> bool {
        self.runs.get(run).is_some_and(|r| !r.over && r.members.contains(who))
    }
    fn go_to_run(&mut self, who: &str, run: &str) {
        let scene = self.runs.get(run).and_then(|r| r.scene).filter(|s| self.scenes.get(s).is_some_and(|s| s.open));
        match scene {
            Some(scene) => self.expect(who, scene, "run", false),
            None if self.open_run(run) => self.tell(who, &ClientDown::Wait { why: Delay::Opening, place: 0 }),
            None => {
                // Aucun serveur n'a de place pour cette salle : on joue en attendant, la porte du donjon restera là.
                let region = self.people.get(who).map_or(self.rules.start, |p| p.region);
                self.notice(who, Tone::Travel, NO_ROOM);
                self.go_in(who, region, "");
            }
        }
    }

    /// Une place dans cette région, ou une place dans la file.
    pub(crate) fn go_in(&mut self, who: &str, region: RegionId, door: &str) {
        if let Some(scene) = self.choose(region, who) {
            self.expect(who, scene, door, false);
            return;
        }
        if let Some(p) = self.people.get_mut(who) {
            p.seat = Seat::Queued { region, door: door.to_owned() };
            self.queues[region].push_back(who.to_owned());
        }
        self.want_layer(region);
        self.tell_queue(who, region);
    }

    fn tell_queue(&mut self, who: &str, region: RegionId) {
        let place = self.queues[region].iter().position(|w| w == who).map_or(0, |i| i as u32 + 1);
        let opening = self.scenes.values().any(|s| s.region == region && !s.open && !s.closing);
        self.tell(who, &ClientDown::Wait { why: if opening { Delay::Opening } else { Delay::Full }, place });
    }

    /// La couche où envoyer cette personne : son groupe d'abord, puis la couche qu'elle vient de quitter, puis la plus
    /// remplie qui respire encore. Remplir plutôt qu'étaler : un monde paraît vivant, et les couches vides peuvent se fermer.
    pub(crate) fn choose(&self, region: RegionId, who: &str) -> Option<SceneId> {
        if region == self.rules.instance {
            return None; // la salle d'une autre expédition n'est jamais un choix
        }
        let r = &self.rules.regions[region];
        let free: Vec<&Scene> = self
            .scenes
            .values()
            .filter(|s| s.region == region && s.open && !s.draining && s.count() < r.hard && self.zones.get(&s.zone).is_some_and(|z| z.ready && !z.draining))
            .collect();
        let p = self.people.get(who)?;
        let friends = |s: &Scene| {
            let party = p.party.and_then(|id| self.parties.get(&id));
            party.map_or(0, |party| party.members.iter().filter(|m| *m != who && s.people.contains(*m)).count())
        };
        if let Some(s) = free.iter().max_by_key(|s| (friends(s), std::cmp::Reverse(s.id))).filter(|s| friends(s) > 0) {
            return Some(s.id);
        }
        if let Some((last, at)) = p.last
            && self.now < at + self.rules.times.parked
            && free.iter().any(|s| s.id == last)
        {
            return Some(last);
        }
        let under = free.iter().filter(|s| s.count() < r.soft).max_by_key(|s| (s.count(), std::cmp::Reverse(s.id)));
        under.or_else(|| free.iter().min_by_key(|s| (s.count(), s.id))).map(|s| s.id)
    }

    /// Fait avancer la file d'une région tant qu'il y a de la place.
    pub(crate) fn pump(&mut self, region: RegionId) {
        if !self.awake() {
            return;
        }
        while let Some(who) = self.queues[region].front().cloned() {
            let door = match self.people.get(&who).map(|p| &p.seat) {
                Some(Seat::Queued { region: r, door }) if *r == region => door.clone(),
                _ => {
                    self.queues[region].pop_front();
                    continue;
                }
            };
            let Some(scene) = self.choose(region, &who) else {
                self.want_layer(region);
                break;
            };
            self.queues[region].pop_front();
            self.expect(&who, scene, &door, false);
        }
    }

    /// Donne une place : nouvelle époque, nouveau ticket, et la zone est prévenue avant la personne.
    pub(crate) fn expect(&mut self, who: &str, scene: SceneId, door: &str, again: bool) {
        let (epoch, ticket, key) = (self.next(), self.dice.ticket(), self.dice.block());
        let Some(p) = self.people.get_mut(who) else { return };
        p.epoch = epoch;
        p.seat = Seat::Coming { scene, ticket, key, sure: false, again };
        if let Some(s) = self.scenes.get_mut(&scene) {
            s.people.insert(who.to_owned());
        }
        self.retune(who);
        self.send_expect(who, door);
    }

    /// Toute place de passage a une échéance : personne ne peut rester coincé entre deux serveurs.
    pub(crate) fn await_answer(&mut self, who: &str, after: Ms) {
        let due = self.now + after;
        let Some(p) = self.people.get_mut(who) else { return };
        p.due = due;
        let epoch = p.epoch;
        self.arm(after, Timer::Answer { who: who.to_owned(), epoch });
    }

    /// Envoie, ou renvoie, l'annonce d'une arrivée telle qu'elle est notée.
    pub(crate) fn send_expect(&mut self, who: &str, door: &str) {
        let ties = self.bonds(who);
        let Some(p) = self.people.get_mut(who) else { return };
        let Seat::Coming { scene, ticket, key, .. } = p.seat else { return };
        p.voice.aired = ties.voice;
        let (epoch, name, state_epoch, state) = (p.epoch, p.name.clone(), p.state_epoch, p.state.clone());
        let Some(zone) = self.scene_zone(scene).map(str::to_owned) else { return };
        let lives_ms = self.rules.times.ticket as u32;
        self.await_answer(who, self.rules.times.answer);
        self.to_zone(&zone, &ZoneDown::Expect { who: who.to_owned(), name, epoch, scene, ticket, key, lives_ms, door: door.to_owned(), ties, state_epoch, state });
    }

    /// La zone est prête : la personne peut recevoir son adresse, son ticket et sa clé.
    pub(crate) fn ready(&mut self, zone: &str, who: &str, epoch: u64) {
        if !self.sits_in(zone, who) {
            return;
        }
        let Some(p) = self.people.get_mut(who).filter(|p| p.epoch == epoch) else { return };
        let Seat::Coming { scene, ticket, key, sure, .. } = &mut p.seat else { return };
        *sure = true;
        let (scene, ticket, key) = (*scene, *ticket, *key);
        let (Some(s), Some(z)) = (self.scenes.get(&scene), self.zones.get(zone)) else { return };
        let msg = ClientDown::Seat {
            region: self.rules.regions[s.region].id.clone(),
            layer: s.layer,
            address: z.address.clone(),
            port: z.port,
            ticket,
            key,
            lives_ms: self.rules.times.ticket as u32,
        };
        self.tell(who, &msg);
        // La zone dira « arrivée » ou « ticket périmé ». Si elle ne dit rien, on lui redemandera tout.
        self.await_answer(who, self.rules.times.ticket + self.rules.times.answer);
    }

    /// La personne joue. La copie laissée derrière elle peut disparaître.
    pub(crate) fn arrived(&mut self, zone: &str, who: &str, epoch: u64) {
        let sits = self.sits_in(zone, who);
        let now = self.now;
        let Some(p) = self.people.get_mut(who) else { return };
        let Seat::Coming { scene, .. } = p.seat else {
            if p.epoch != epoch {
                self.stale(zone, who, epoch);
            }
            return;
        };
        if p.epoch != epoch || !sits {
            self.stale(zone, who, epoch);
            return;
        }
        p.seat = Seat::Here { scene };
        p.eager = false;
        p.tries = 0;
        p.last = Some((scene, now));
        let parked = p.parked.take();
        if let Some(s) = self.scenes.get(&scene) {
            if s.run.is_empty() {
                p.region = s.region;
                p.run = None;
            } else {
                p.run = Some(s.run.clone());
            }
        }
        if let Some((zone, epoch)) = parked {
            self.to_zone(&zone, &ZoneDown::Forget { who: who.to_owned(), epoch });
        }
        self.tally.arrivals += 1;
        self.retune(who);
        self.tell_placed(who, scene);
        self.tell_place(who);
        self.party_changed_for(who);
    }

    /// Une zone parle d'une époque révolue : elle doit lâcher ce corps.
    pub(crate) fn stale(&mut self, zone: &str, who: &str, epoch: u64) {
        self.tally.stale += 1;
        self.to_zone(zone, &ZoneDown::Drop { who: who.to_owned(), epoch });
    }

    pub(crate) fn tell_placed(&mut self, who: &str, scene: SceneId) {
        if let Some(s) = self.scenes.get(&scene) {
            let (region, layer) = (self.rules.regions[s.region].id.clone(), s.layer);
            self.tell(who, &ClientDown::Placed { region, layer });
        }
    }

    // -- partir ----------------------------------------------------------------------
    /// Retire une personne de sa place, sans rien décider de la suite.
    pub(crate) fn unseat(&mut self, who: &str) -> Seat {
        let now = self.now;
        let Some(p) = self.people.get_mut(who) else { return Seat::Out };
        let seat = std::mem::replace(&mut p.seat, Seat::Out);
        self.relay.untuned.insert(who.to_owned());
        if let Seat::Queued { region, .. } = &seat {
            self.queues[*region].retain(|w| w != who);
        }
        if let Seat::Going { to: Some(to), .. } = &seat
            && let Some(s) = self.scenes.get_mut(to)
        {
            s.booked.remove(who);
            s.empty_since = now;
        }
        if let Some(s) = seat.scene().and_then(|s| self.scenes.get_mut(&s)) {
            s.people.remove(who);
            s.empty_since = now;
            let region = s.region;
            self.arm(0, Timer::Retry { region }); // quelqu'un attendait peut-être cette place
        }
        seat
    }

    /// La zone a rendu le personnage : tous ses faits sont enregistrés et son dossier est ici.
    pub(crate) fn gone(&mut self, zone: &str, who: &str, epoch: u64, exit: Exit, state: Vec<u8>) {
        let sits = self.sits_in(zone, who);
        let Some(p) = self.people.get(who) else { return };
        if p.epoch != epoch || !sits {
            self.old_parked(zone, who, epoch, state);
            return;
        }
        let client = p.client.is_some();
        self.keep_parked(zone, who, epoch, state);
        let seat = self.unseat(who);
        match seat {
            Seat::Going { region, to, door, .. } if client => {
                self.tally.transfers += 1;
                if let Some(p) = self.people.get_mut(who) {
                    p.eager = true;
                }
                match to.filter(|to| self.can_take(*to)) {
                    Some(to) => self.expect(who, to, &door, false),
                    None if region == self.rules.instance => self.seat_eager(who), // la salle a disparu : retour sur ses pas
                    None => self.go_in(who, region, &door),
                }
            }
            Seat::Coming { .. } if exit == Exit::Asked => {
                // La zone n'a pas pu recevoir la personne : une autre couche, sans tourner en rond.
                let Some(p) = self.people.get_mut(who) else { return };
                p.tries += 1;
                p.last = None;
                if p.tries < TRIES { self.seat_eager(who) } else { self.outside(who) }
            }
            // Rendue sans l'avoir demandé, après une demande que nous avions crue sans réponse.
            Seat::Here { .. } if exit == Exit::Asked && client => {
                if let Some(p) = self.people.get_mut(who) {
                    p.eager = true;
                }
                self.seat_eager(who);
            }
            _ => {
                self.tally.departures += 1;
                self.outside(who);
            }
        }
    }

    /// Une zone rend un dossier alors que nous n'attendions plus rien d'elle. On ne le lui fait oublier que si une copie plus
    /// récente existe ailleurs que dans notre mémoire : nous pouvons mourir à la ligne suivante.
    pub(crate) fn old_parked(&mut self, zone: &str, who: &str, epoch: u64, state: Vec<u8>) {
        let Some(p) = self.people.get(who) else { return };
        if p.seat.here().is_some() || p.parked.as_ref().is_some_and(|(at, e)| *e > epoch && at != zone) {
            self.tally.stale += 1;
            self.to_zone(zone, &ZoneDown::Forget { who: who.to_owned(), epoch });
        } else {
            self.keep_parked(zone, who, epoch, state);
        }
    }

    pub(crate) fn keep_parked(&mut self, zone: &str, who: &str, epoch: u64, state: Vec<u8>) {
        self.write(who, epoch, state);
        if let Some(p) = self.people.get_mut(who) {
            p.parked = Some((zone.to_owned(), epoch));
        }
    }
    /// Note un dossier venu d'une zone. Un dossier vide ne dit rien : le personnage n'a pas encore été écrit.
    pub(crate) fn write(&mut self, who: &str, epoch: u64, state: Vec<u8>) {
        if let Some(p) = self.people.get_mut(who).filter(|p| !state.is_empty() && epoch >= p.state_epoch) {
            (p.state, p.state_epoch) = (state, epoch);
        }
    }

    fn outside(&mut self, who: &str) {
        if let Some(p) = self.people.get_mut(who) {
            p.eager = false;
        }
        self.tell_place(who);
        self.tell(who, &ClientDown::Wait { why: Delay::Outside, place: 0 });
        self.party_changed_for(who);
    }

    /// Le serveur de zone est mort avec ce personnage : on repart de la dernière copie de son dossier.
    pub(crate) fn lost(&mut self, who: &str) {
        self.unseat(who);
        self.tally.lost += 1;
        self.tell_place(who);
        let Some(p) = self.people.get_mut(who) else { return };
        p.last = None;
        if p.client.is_some() {
            p.eager = true;
            self.notice(who, Tone::Travel, "Ton serveur s’est arrêté. Tu reviens tout de suite.");
            self.seat_eager(who);
        }
    }

    // -- passer d'une zone à l'autre ----------------------------------------------------
    pub(crate) fn can_take(&self, scene: SceneId) -> bool {
        self.scenes
            .get(&scene)
            .is_some_and(|s| s.open && !s.draining && s.count() < self.rules.regions[s.region].hard && self.zones.get(&s.zone).is_some_and(|z| z.ready && !z.draining))
    }

    /// Commence un passage : la place d'arrivée est retenue d'abord, la zone de départ est priée de rendre la personne ensuite.
    pub(crate) fn travel(&mut self, who: &str, region: RegionId, to: Option<SceneId>, door: &str) -> Result<(), String> {
        if !self.awake() {
            return Err(WAKING.into()); // un serveur encore muet tient peut-être un corps plus récent de cette personne
        }
        let Some(p) = self.people.get(who) else { return Err("Inconnu".into()) };
        let Seat::Here { scene } = p.seat else { return Err("Un passage est déjà en cours.".into()) };
        let epoch = p.epoch;
        let to = match to {
            Some(to) if self.can_take(to) => Some(to),
            Some(_) => None,
            None => self.choose(region, who).filter(|s| *s != scene),
        };
        let Some(to) = to else {
            self.want_layer(region);
            return Err(format!("{} est pleine pour l’instant. Une place se prépare.", self.rules.regions[region].name));
        };
        let zone = self.scene_zone(scene).unwrap_or_default().to_owned();
        if !self.zones.get(&zone).is_some_and(|z| z.ready) {
            return Err("Ton serveur ne répond pas.".into());
        }
        if let Some(s) = self.scenes.get_mut(&to) {
            s.booked.insert(who.to_owned());
        }
        if let Some(p) = self.people.get_mut(who) {
            p.seat = Seat::Going { scene, region, to: Some(to), door: door.to_owned() };
        }
        self.await_answer(who, self.rules.times.leave);
        self.to_zone(&zone, &ZoneDown::Release { who: who.to_owned(), epoch, now: false });
        Ok(())
    }

    /// Annule un passage : la personne reste où elle est.
    pub(crate) fn stays(&mut self, who: &str, why: &str) {
        let Some(p) = self.people.get_mut(who) else { return };
        let Seat::Going { scene, region, to, .. } = p.seat.clone() else { return };
        p.seat = Seat::Here { scene };
        if let Some(s) = to.and_then(|to| self.scenes.get_mut(&to)) {
            s.booked.remove(who);
        }
        self.arm(0, Timer::Retry { region });
        self.notice(who, Tone::Travel, why);
    }

    /// Un serveur de zone n'a pas répondu à temps.
    pub(crate) fn no_answer(&mut self, who: &str, epoch: u64) {
        let Some(p) = self.people.get(who).filter(|p| p.epoch == epoch && self.now >= p.due) else { return };
        let Some(zone) = p.seat.scene().and_then(|s| self.scene_zone(s)).map(str::to_owned) else { return };
        if !self.zones.get(&zone).is_some_and(|z| z.ready) {
            return; // lien coupé : la reprise ou la fin du bail décidera
        }
        match p.seat.clone() {
            Seat::Going { .. } => self.stays(who, "Le passage n’a pas abouti. Réessaie."),
            Seat::Coming { sure: false, again: false, .. } => {
                // Aucun ticket n'est sorti : personne ne peut arriver là-bas. On oublie cette place et on en cherche une autre.
                self.signal("", "zone", format!("{zone} n’a pas répondu à une arrivée"));
                self.to_zone(&zone, &ZoneDown::Drop { who: who.to_owned(), epoch });
                if let Some(z) = self.zones.get_mut(&zone) {
                    z.sulk_until = self.now + self.rules.times.open / 2;
                }
                self.unseat(who);
                let Some(p) = self.people.get_mut(who) else { return };
                p.tries += 1;
                p.last = None;
                if p.tries < TRIES { self.seat_eager(who) } else { self.outside(who) }
            }
            // Un corps est peut-être là-bas et la zone se tait : seule une reprise complète du lien peut nous remettre d'accord.
            Seat::Coming { .. } => {
                self.signal("", "zone", format!("{zone} ne dit pas ce qu’est devenue une arrivée"));
                if let Some(link) = self.zones.get(&zone).and_then(|z| z.link) {
                    self.tally.resets += 1;
                    self.cut(link);
                }
            }
            _ => {}
        }
    }

    // -- portes -------------------------------------------------------------------------
    pub(crate) fn door(&mut self, zone: &str, who: &str, epoch: u64, door: &str) {
        let here = self.sits_in(zone, who) && self.people.get(who).is_some_and(|p| p.epoch == epoch && matches!(p.seat, Seat::Here { .. }));
        if !here {
            return; // déjà en route, ou époque révolue : le reste du protocole s'en charge
        }
        let done = self.through(who, door).and_then(|(region, to)| self.travel(who, region, to, door));
        if let Err(why) = done {
            self.notice(who, Tone::Travel, &why);
            self.to_zone(zone, &ZoneDown::Refused { who: who.to_owned(), epoch, door: clip(door, 32), why: clip(&why, 240) });
        }
    }

    /// Où mène cette porte, pour cette personne, à cette heure.
    fn through(&mut self, who: &str, door: &str) -> Result<(RegionId, Option<SceneId>), String> {
        let rules = self.rules.clone();
        let p = self.people.get(who).ok_or("Inconnu")?;
        let from = p.seat.here().and_then(|s| self.scenes.get(&s)).ok_or("Tu n’es nulle part.")?.region;
        if door == "exit" {
            return if from == rules.instance { Ok((p.region, None)) } else { Err("Il n’y a rien à quitter ici.".into()) };
        }
        if door == "run" {
            let run = self.runs.iter().find(|(id, _)| self.run_open_to(id, who)).map(|(id, r)| (id.clone(), r.scene));
            let (id, scene) = run.ok_or("Tu ne participes à aucun donjon.")?;
            return match scene.filter(|s| self.scenes.get(s).is_some_and(|s| s.open)) {
                Some(scene) => Ok((rules.instance, Some(scene))),
                None if self.open_run(&id) => Err("Le donjon s’ouvre. Encore un instant.".into()),
                None => Err(NO_ROOM.into()),
            };
        }
        let to = if let Some(city) = door.strip_prefix("hand:") {
            let to = rules.region(city).ok_or("Cette ville n’existe pas.")?;
            let (Some(a), Some(b)) = (rules.regions[from].walker, rules.regions[to].walker) else { return Err("Cette ville ne marche pas.".into()) };
            // Les horaires ne regardent que l'heure du Royaume : un client ou une zone en avance n'ouvre rien.
            let open = rules.meeting(a, b, self.now).is_some_and(|m| m.open <= self.now && self.now <= m.close);
            if !open {
                return Err(format!("La main n’est pas tendue vers {} en ce moment.", rules.regions[to].name));
            }
            to
        } else {
            let d = rules.doors.iter().find(|d| d.id == door).ok_or("Cette porte n’existe pas.")?;
            if d.a == from {
                d.b
            } else if d.b == from {
                d.a
            } else {
                return Err("Cette porte n’est pas ici.".into());
            }
        };
        if rules.regions[to].kind == Kind::Titan {
            let at = if rules.pvp_zones.contains(&p.zone) { Some(self.now) } else { p.pvp_at };
            if let Some(left) = at.and_then(|at| (at + rules.pvp_lock).checked_sub(self.now)).filter(|left| *left > 0) {
                return Err(format!("Tu sors d’une zone de combat : encore {} s avant de monter.", left.div_ceil(1000)));
            }
        }
        Ok((to, None))
    }

    /// Rejoindre la couche de son groupe, dans la même région.
    pub(crate) fn join(&mut self, who: &str) {
        let done = (|| {
            let p = self.people.get(who).ok_or("Inconnu")?;
            let mine = p.seat.here().ok_or("Entre d’abord dans le monde.")?;
            let party = p.party.and_then(|id| self.parties.get(&id)).ok_or("Tu n’es dans aucun groupe.")?;
            let place = |m: &String| self.people.get(m).and_then(|p| p.seat.here());
            let other =
                std::iter::once(&party.leader).chain(&party.members).filter(|m| *m != who).find_map(place).ok_or("Personne de ton groupe n’est dans le monde.")?;
            if other == mine {
                return Err("Vous êtes déjà ensemble.".to_owned());
            }
            let (a, b) = (self.scenes.get(&mine).ok_or("Inconnu")?, self.scenes.get(&other).ok_or("Inconnu")?);
            if a.region != b.region {
                return Err(format!("Ton groupe est ailleurs : {}.", self.rules.regions[b.region].name));
            }
            if !b.run.is_empty() && !self.run_open_to(&b.run, who) {
                return Err("Ton groupe fait un autre donjon.".to_owned());
            }
            Ok((b.region, other))
        })();
        let done = done.and_then(|(region, scene)| self.travel(who, region, Some(scene), "layer"));
        if let Err(why) = done {
            self.tell(who, &ClientDown::Refused { what: "join".into(), why: clip(&why, 240) });
        }
    }

    /// Heure du dernier passage dans une zone de combat entre joueurs.
    pub(crate) fn moved_to(&mut self, who: &str, zone: &str, now: Ms) {
        let rules = self.rules.clone();
        if let Some(p) = self.people.get_mut(who) {
            if rules.pvp_zones.contains(&p.zone) || rules.pvp_zones.contains(zone) {
                p.pvp_at = Some(now);
            }
            p.zone = zone.to_owned();
        }
        self.retune(who);
    }
}
