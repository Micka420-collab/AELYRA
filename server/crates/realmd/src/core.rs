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

/// Réponse à une commande de l'équipe : faite pour de bon, et sur le disque quand elle doit survivre ; ou la raison du refus.
pub type Told = Result<(), String>;

pub enum Msg {
    /// Une identité vient d'être prouvée : voici où lui répondre.
    Open {
        link: Link,
        outbox: Arc<Outbox>,
        event: Event,
    },
    Event(Event),
    /// Une commande de l'équipe, et ce qui a été tapé, pour le journal.
    Order {
        event: Event,
        done: oneshot::Sender<Told>,
        note: String,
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
    let (mut orders, mut last) = (HashMap::new(), 0);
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
                Msg::Order { mut event, done: to, note } => {
                    core.journal.line("equipe", "équipe".into(), json!({ "order": note }));
                    match &mut event {
                        // Une faute de frappe dirait « fait », et quelqu'un arrêterait un serveur encore plein.
                        Event::Drain { zone, .. } if !core.realm.zones().any(|z| z.id == *zone) => {
                            let _ = to.send(Err("serveur de zone inconnu".into()));
                            continue;
                        }
                        Event::Order { ask, .. } => {
                            last += 1;
                            *ask = last;
                            orders.insert(last, to);
                        }
                        _ => done = Some(to),
                    }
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
                match action {
                    Action::Ordered { ask, ok, why } => _ = orders.remove(&ask).map(|to| to.send(if ok { Ok(()) } else { Err(why) })),
                    _ => dispatch(&core.journal, &core.stats, &mut boxes, action, &mut done),
                }
            }
            if let Some(done) = done {
                let _ = done.send(Ok(()));
            }
            core.stats.worked.add(start.elapsed());
        }
        core.journal.heartbeat(core.clock.now());
    }
}

fn dispatch(journal: &Journal, stats: &Stats, boxes: &mut HashMap<Link, Arc<Outbox>>, action: Action, done: &mut Option<oneshot::Sender<Told>>) {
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
        Action::Ordered { .. } => {}
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;
    use aelyra_realm::{Birth, rules::Rules};
    use std::{path::Path, time::Duration};

    /// À l'arrêt, le fil du disque a un dernier mot à nous dire, derrière une foule qui écrit encore. L'attendre sans l'écouter
    /// prendrait tout le délai d'adieu, et le système tuerait peut-être le programme avant la fin.
    #[tokio::test(flavor = "multi_thread")]
    async fn un_arret_n_attend_pas_derriere_une_file_pleine() {
        let dir = std::env::temp_dir().join(format!("aelyra-arret-{}", crate::keys::hex(&crate::keys::random::<8>().unwrap())));
        let rules = Rules::read(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")).unwrap();
        let (to, inbox) = mpsc::channel(4);
        let (line, stats) = (Line(to), Arc::new(Stats::default()));
        let (journal, past) = Journal::open(&dir, crate::clock::wall() as u64, 1000, stats.clone(), line.clone()).unwrap();
        let mut clock = Clock::new(past.last);
        let birth = Birth { now: clock.now(), opened: past.opened, seed: [1; 32], secret: past.secret, awaited: vec![], lease: 0, ledger_boot: 0, barred: vec![] };
        line.send(Msg::Stop).await;
        for _ in 0..1000 {
            let line = line.clone();
            tokio::spawn(async move { line.event(Event::Tick, None).await });
        }
        tokio::time::sleep(Duration::from_millis(200)).await;
        journal.zones(1, &[("z1".into(), 1)]);
        tokio::time::sleep(Duration::from_millis(200)).await;
        let start = Instant::now();
        run(Core { realm: Realm::new(Arc::new(rules), birth), clock, journal, stats, inbox }).await;
        assert!(start.elapsed() < Duration::from_secs(2), "{:?}", start.elapsed());
        assert_eq!(std::fs::read_to_string(dir.join("zones.json")).unwrap(), r#"[["z1",1]]"#);
        std::fs::remove_dir_all(dir).unwrap();
    }
}
