//! Le seul fil qui touche au Royaume. Il lit des événements, les fait traiter, puis range les réponses dans les boîtes
//! d'envoi. Il n'attend jamais une connexion : aucune personne, même au réseau mourant, ne peut ralentir les autres.
use crate::{
    clock::Clock,
    journal::Journal,
    outbox::{Outbox, Push},
    stats::Stats,
};
use aelyra_realm::{Action, Event, Link, Realm};
use bytes::Bytes;
use serde_json::json;
use std::{collections::HashMap, sync::Arc, time::Instant};
use tokio::{sync::mpsc, time::sleep_until};

pub enum Msg {
    /// Une identité vient d'être prouvée : voici où lui répondre.
    Open {
        link: Link,
        outbox: Arc<Outbox>,
        event: Event,
    },
    Event(Event),
    /// Arrêt demandé : tout le monde est prévenu, les serveurs de zone continuent de jouer sans nous.
    Stop,
}
pub struct Post {
    pub at: Instant,
    pub msg: Msg,
}
/// Vers le fil du Royaume. Une file bornée : quand il est débordé, les lectures s'arrêtent d'elles-mêmes.
#[derive(Clone)]
pub struct Line(pub mpsc::Sender<Post>);
impl Line {
    pub async fn send(&self, msg: Msg) -> bool {
        self.0.send(Post { at: Instant::now(), msg }).await.is_ok()
    }
    pub async fn event(&self, event: Event) -> bool {
        self.send(Msg::Event(event)).await
    }
}

/// Événements traités avant de regarder l'heure de nouveau.
const BATCH: usize = 256;
const NOTE_EVERY: u64 = 1000;

pub struct Core {
    pub realm: Realm,
    pub clock: Clock,
    pub journal: Journal,
    pub stats: Arc<Stats>,
    pub inbox: mpsc::Receiver<Post>,
}

pub async fn run(mut core: Core) {
    let mut boxes: HashMap<Link, Arc<Outbox>> = HashMap::new();
    let (mut batch, mut out, mut noted) = (Vec::with_capacity(BATCH), vec![], 0);
    loop {
        let deadline = core.realm.deadline().map(|at| core.clock.instant(at));
        tokio::select! {
            biased;
            n = core.inbox.recv_many(&mut batch, BATCH) => if n == 0 { break },
            () = async { match deadline { Some(at) => sleep_until(at.into()).await, None => std::future::pending().await } } => {}
        }
        if batch.is_empty() {
            batch.push(Post { at: Instant::now(), msg: Msg::Event(Event::Tick) });
        }
        for Post { at, msg } in batch.drain(..) {
            let start = Instant::now();
            core.stats.waited.add(start - at);
            let event = match msg {
                Msg::Open { link, outbox, event } => {
                    boxes.insert(link, outbox);
                    event
                }
                Msg::Event(event) => event,
                Msg::Stop => {
                    core.journal.last_words(&core.realm, core.clock.now());
                    boxes.values().for_each(|b| b.close());
                    return;
                }
            };
            if let Event::Down { link } = &event {
                boxes.remove(link);
            }
            core.realm.handle(core.clock.now(), event, &mut out);
            for action in out.drain(..) {
                dispatch(&mut core.journal, &core.stats, &mut boxes, action);
            }
            core.stats.worked.add(start.elapsed());
        }
        let now = core.clock.now();
        if now >= noted + NOTE_EVERY {
            noted = now;
            core.stats.note_world(&core.realm);
            core.journal.heartbeat(now);
        }
    }
}

fn dispatch(journal: &mut Journal, stats: &Stats, boxes: &mut HashMap<Link, Arc<Outbox>>, action: Action) {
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
        Action::Zones { ids } => journal.zones(&ids),
        Action::Ledger { boot } => journal.ledger(boot),
        Action::Barred { rows } => journal.barred(&rows),
        Action::Signal { who, kind, detail } => journal.line("signaux", json!({ "who": who, "kind": kind, "detail": detail })),
        Action::Report { by, who, blame, text, heard } => {
            journal.line("signalements", json!({ "by": by, "who": who, "blame": blame.name(), "text": text, "heard": heard }));
        }
    }
}
