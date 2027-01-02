//! Le seul fil qui touche au Royaume. Il lit des événements, les fait traiter, puis range les réponses dans les boîtes
//! d'envoi. Il n'attend jamais une connexion ni le disque : aucune personne, même au réseau mourant, ne peut ralentir les autres.
use crate::{
    clock::Clock,
    journal::Journal,
    outbox::{Outbox, Push},
    stats::{Stats, World},
};
use aelyra_realm::{Action, Event, Link, Realm};
use bytes::Bytes;
use serde_json::json;
use std::{collections::HashMap, sync::Arc, time::Instant};
use tokio::{
    sync::{OwnedSemaphorePermit, mpsc, oneshot},
    time::sleep_until,
};

pub enum Msg {
    /// Une identité vient d'être prouvée : voici où lui répondre.
    Open {
        link: Link,
        outbox: Arc<Outbox>,
        event: Event,
    },
    Event(Event),
    /// Une commande de l'équipe. « Vrai » une fois faite pour de bon, et sur le disque quand elle doit survivre ; « faux » si elle
    /// vise un serveur inconnu.
    Order {
        event: Event,
        done: oneshot::Sender<bool>,
    },
    /// L'état du monde. Qui n'a pas de réponse sait que ce fil ne tourne plus.
    World {
        to: oneshot::Sender<World>,
    },
    /// Arrêt demandé : tout le monde est prévenu, les serveurs de zone continuent de jouer sans nous.
    Stop,
}
pub struct Post {
    pub at: Instant,
    pub msg: Msg,
    /// La part de file que tient son expéditeur, rendue une fois le message traité.
    pub held: Option<OwnedSemaphorePermit>,
}
/// Vers le fil du Royaume. Une file bornée : quand il est débordé, les lectures s'arrêtent d'elles-mêmes.
#[derive(Clone)]
pub struct Line(pub mpsc::Sender<Post>);
impl Line {
    pub async fn send(&self, msg: Msg) -> bool {
        self.0.send(Post { at: Instant::now(), msg, held: None }).await.is_ok()
    }
    pub async fn event(&self, event: Event, held: Option<OwnedSemaphorePermit>) -> bool {
        self.0.send(Post { at: Instant::now(), msg: Msg::Event(event), held }).await.is_ok()
    }
    /// Depuis un fil ordinaire, hors de tokio.
    pub fn blocking(&self, event: Event) -> bool {
        self.0.blocking_send(Post { at: Instant::now(), msg: Msg::Event(event), held: None }).is_ok()
    }
}

/// Événements traités avant de regarder l'heure de nouveau.
const BATCH: usize = 256;

pub struct Core {
    pub realm: Realm,
    pub clock: Clock,
    pub journal: Journal,
    pub stats: Arc<Stats>,
    pub inbox: mpsc::Receiver<Post>,
}

pub async fn run(mut core: Core) {
    let mut boxes: HashMap<Link, Arc<Outbox>> = HashMap::new();
    let (mut batch, mut out) = (Vec::with_capacity(BATCH), vec![]);
    loop {
        let deadline = core.realm.deadline().map(|at| core.clock.instant(at));
        tokio::select! {
            biased;
            n = core.inbox.recv_many(&mut batch, BATCH) => if n == 0 { break },
            () = async { match deadline { Some(at) => sleep_until(at.into()).await, None => std::future::pending().await } } => {}
        }
        if batch.is_empty() {
            batch.push(Post { at: Instant::now(), msg: Msg::Event(Event::Tick), held: None });
        }
        for Post { at, msg, held: _held } in batch.drain(..) {
            let start = Instant::now();
            core.stats.waited.add(start - at);
            let mut done = None;
            let event = match msg {
                Msg::Open { link, outbox, event } => {
                    boxes.insert(link, outbox);
                    event
                }
                Msg::Event(event) => event,
                Msg::Order { event: Event::Drain { zone, .. }, done } if !core.realm.zones().any(|z| z.id == zone) => {
                    let _ = done.send(false);
                    continue;
                }
                Msg::Order { event, done: to } => {
                    done = Some(to);
                    event
                }
                Msg::World { to } => {
                    let _ = to.send(World::of(&core.realm, core.clock.late()));
                    continue;
                }
                Msg::Stop => {
                    boxes.values().for_each(|b| b.close());
                    core.inbox.close(); // le fil du disque nous parle peut-être : il ne doit pas attendre que nous l'écoutions
                    core.journal.close(core.clock.now());
                    return;
                }
            };
            if let Event::Down { link } = &event {
                boxes.remove(link);
            }
            core.realm.handle(core.clock.now(), event, &mut out);
            for action in out.drain(..) {
                dispatch(&core.journal, &core.stats, &mut boxes, action, &mut done);
            }
            if let Some(done) = done {
                let _ = done.send(true);
            }
            core.stats.worked.add(start.elapsed());
        }
        core.journal.heartbeat(core.clock.now());
    }
}

fn dispatch(journal: &Journal, stats: &Stats, boxes: &mut HashMap<Link, Arc<Outbox>>, action: Action, done: &mut Option<oneshot::Sender<bool>>) {
    match action {
        Action::Send { to, bytes, soft } => {
            let bytes = Bytes::from_owner(bytes);
            for link in to {
                let Some(b) = boxes.get(&link) else { continue };
                match b.push(bytes.clone(), soft) {
                    Push::Kept | Push::Closed => {}
                    Push::Dropped => stats.dropped.one(),
                    Push::Overflow => stats.overflowed.one(), // la lecture s'arrête, et la fin du lien nous reviendra
                }
            }
        }
        Action::Close { link } => {
            if let Some(b) = boxes.remove(&link) {
                b.close();
            }
        }
        Action::Zones { n, rows } => journal.zones(n, &rows),
        Action::Ledger { n, boot } => journal.ledger(n, boot),
        Action::Barred { rows } => journal.barred(&rows, done.take()),
        Action::Signal { who, kind, detail } => journal.line("signaux", format!("{kind} {who}"), json!({ "who": who, "kind": kind, "detail": detail })),
        Action::Report { by, who, blame, text, heard } => {
            journal.line("signalements", by.clone(), json!({ "by": by, "who": who, "blame": blame.name(), "text": text, "heard": heard }));
        }
    }
}
