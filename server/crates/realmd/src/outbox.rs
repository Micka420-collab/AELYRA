//! Ce qui attend d'être envoyé à une connexion. Borné en octets : une personne au réseau lent ne coûte rien aux autres.
use bytes::Bytes;
use std::{
    collections::VecDeque,
    sync::{Mutex, MutexGuard},
};
use tokio::sync::Notify;

/// Octets rendus d'un coup à l'écriture : de quoi remplir quelques paquets, sans vider toute la réserve.
const BATCH: usize = 64 * 1024;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Push {
    Kept,
    /// Bavardage jeté : la personne ne suit pas.
    Dropped,
    /// La connexion se ferme : plus personne n'écoute.
    Closed,
    /// Trop de retard sur des messages qui comptent : la connexion doit se refermer, et la reprise tout redire.
    Overflow,
}

#[derive(Default)]
struct State {
    queue: VecDeque<Bytes>,
    bytes: usize,
    closing: bool,
}
pub struct Outbox {
    state: Mutex<State>,
    bell: Notify,
    soft: usize,
    hard: usize,
}
impl Outbox {
    pub fn new(soft: usize, hard: usize) -> Self {
        Self { state: Mutex::default(), bell: Notify::new(), soft, hard }
    }
    fn state(&self) -> MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(|e| e.into_inner())
    }
    pub fn push(&self, bytes: Bytes, soft: bool) -> Push {
        let mut s = self.state();
        if s.closing {
            return Push::Closed;
        }
        let size = s.bytes + bytes.len();
        if soft && size > self.soft {
            return Push::Dropped;
        }
        if size > self.hard {
            s.closing = true;
            s.queue.clear();
            s.bytes = 0;
            drop(s);
            self.bell.notify_one();
            return Push::Overflow;
        }
        s.bytes = size;
        s.queue.push_back(bytes);
        drop(s);
        self.bell.notify_one();
        Push::Kept
    }
    /// Fermer une fois tout envoyé. Rien de neuf n'entre plus.
    pub fn close(&self) {
        self.state().closing = true;
        self.bell.notify_one();
    }
    /// Le dernier mot, puis fermer. Le fil du Royaume écrit ici aussi : rien ne doit se glisser après.
    pub fn last(&self, bytes: Bytes) {
        let mut s = self.state();
        if !s.closing {
            s.closing = true;
            s.bytes += bytes.len();
            s.queue.push_back(bytes);
        }
        drop(s);
        self.bell.notify_one();
    }
    pub fn waiting(&self) -> usize {
        self.state().bytes
    }
    /// Attend de quoi écrire. Rend faux quand tout est parti et qu'il faut fermer.
    pub async fn take(&self, into: &mut Vec<Bytes>) -> bool {
        loop {
            {
                let mut s = self.state();
                let mut n = 0;
                while n < BATCH
                    && let Some(b) = s.queue.pop_front()
                {
                    n += b.len();
                    into.push(b);
                }
                s.bytes -= n;
                if n > 0 {
                    return true;
                }
                if s.closing {
                    return false;
                }
            }
            self.bell.notified().await;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn le_bavardage_cede_la_place_et_le_reste_a_une_limite() {
        let (o, mut got) = (Outbox::new(100, 200), vec![]);
        let line = |n: usize| Bytes::from(vec![0; n]);
        assert_eq!(o.push(line(90), true), Push::Kept);
        assert_eq!(o.push(line(20), true), Push::Dropped);
        assert_eq!(o.push(line(100), false), Push::Kept);
        assert!(o.take(&mut got).await && got.len() == 2 && o.waiting() == 0);
        assert_eq!(o.push(line(201), false), Push::Overflow);
        assert_eq!(o.push(line(1), false), Push::Closed);
        assert!(!o.take(&mut got).await && got.len() == 2);
    }

    #[tokio::test]
    async fn fermer_laisse_partir_ce_qui_attendait() {
        let (o, mut got) = (Outbox::new(100, 200), vec![]);
        o.push(Bytes::from_static(b"adieu"), false);
        o.close();
        assert_eq!(o.push(Bytes::from_static(b"trop tard"), false), Push::Closed);
        assert!(o.take(&mut got).await && !o.take(&mut got).await && got == [Bytes::from_static(b"adieu")]);
        // Même ordre quand le dernier mot et la fermeture vont ensemble, et un seul dernier mot.
        let (o, mut got) = (Outbox::new(100, 200), vec![]);
        o.last(Bytes::from_static(b"adieu"));
        assert_eq!(o.push(Bytes::from_static(b"trop tard"), false), Push::Closed);
        o.last(Bytes::from_static(b"encore"));
        assert!(o.take(&mut got).await && !o.take(&mut got).await && got == [Bytes::from_static(b"adieu")]);
    }
}
