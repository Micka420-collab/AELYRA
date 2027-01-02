//! Ce que les joueurs simulés ont attendu et vu, et les promesses que le serveur leur aurait rompues.
use hdrhistogram::Histogram;
use serde_json::{Value as Json, json};
use std::{
    collections::BTreeMap,
    sync::{
        Mutex, MutexGuard,
        atomic::{AtomicU64, Ordering::Relaxed},
    },
    time::Duration,
};

#[derive(Default)]
pub struct Tally {
    waits: Mutex<BTreeMap<&'static str, Histogram<u64>>>,
    counts: Mutex<BTreeMap<String, u64>>,
    broken: Mutex<Vec<String>>,
    images: (AtomicU64, AtomicU64),
}
fn hold<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}
impl Tally {
    pub fn wait(&self, what: &'static str, d: Duration) {
        let mut waits = hold(&self.waits);
        let us = (d.as_micros() as u64).clamp(1, 600_000_000);
        match waits.get_mut(what) {
            Some(h) => h.saturating_record(us),
            None => {
                if let Ok(mut h) = Histogram::new_with_bounds(1, 600_000_000, 3) {
                    h.saturating_record(us);
                    waits.insert(what, h);
                }
            }
        }
    }
    pub fn count(&self, what: impl Into<String>) {
        *hold(&self.counts).entry(what.into()).or_default() += 1;
    }
    /// Un datagramme du serveur de zone, avec sa taille.
    pub fn heard(&self, bytes: usize) {
        self.images.0.fetch_add(1, Relaxed);
        self.images.1.fetch_add(bytes as u64, Relaxed);
    }
    pub fn broken(&self, what: String) {
        let mut b = hold(&self.broken);
        if b.len() < 100 {
            b.push(what);
        }
    }
    /// Durées en millisecondes.
    pub fn report(&self) -> Json {
        let ms = |us: u64| (us as f64 / 10.0).round() / 100.0;
        let waits: BTreeMap<_, _> = hold(&self.waits)
            .iter()
            .map(|(k, h)| {
                let q = |x| ms(h.value_at_quantile(x));
                (*k, json!({"n": h.len(), "p50": q(0.5), "p95": q(0.95), "p99": q(0.99), "max": ms(h.max())}))
            })
            .collect();
        json!({"waits_ms": waits, "counts": *hold(&self.counts), "broken": *hold(&self.broken),
               "zone": {"datagrams": self.images.0.load(Relaxed), "bytes": self.images.1.load(Relaxed)}})
    }
}
