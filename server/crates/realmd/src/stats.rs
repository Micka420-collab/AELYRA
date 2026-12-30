//! Mesures au format Prometheus. Des compteurs seuls : aucun nom de personne n'y figure.
use aelyra_realm::Realm;
use std::{
    fmt::Write,
    sync::{
        Mutex,
        atomic::{AtomicU64, Ordering::Relaxed},
    },
    time::Duration,
};

#[derive(Default)]
pub struct Count(AtomicU64);
impl Count {
    pub fn add(&self, n: u64) {
        self.0.fetch_add(n, Relaxed);
    }
    pub fn one(&self) {
        self.add(1);
    }
    pub fn get(&self) -> u64 {
        self.0.load(Relaxed)
    }
}

/// Bornes des durées, en microsecondes.
const STEPS: [u64; 16] = [5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10_000, 20_000, 50_000, 100_000, 500_000, 1_000_000];
#[derive(Default)]
pub struct Spread {
    steps: [AtomicU64; STEPS.len() + 1],
    total_ns: AtomicU64,
}
impl Spread {
    pub fn add(&self, d: Duration) {
        let us = d.as_micros() as u64;
        self.steps[STEPS.partition_point(|s| *s < us)].fetch_add(1, Relaxed);
        self.total_ns.fetch_add(d.as_nanos() as u64, Relaxed);
    }
    pub fn write(&self, name: &str, help: &str, out: &mut String) {
        let _ = writeln!(out, "# HELP {name} {help}\n# TYPE {name} histogram");
        let mut n = 0;
        for (step, count) in STEPS.iter().zip(&self.steps) {
            n += count.load(Relaxed);
            let _ = writeln!(out, "{name}_bucket{{le=\"{}\"}} {n}", *step as f64 / 1e6);
        }
        n += self.steps[STEPS.len()].load(Relaxed);
        let _ = writeln!(out, "{name}_bucket{{le=\"+Inf\"}} {n}\n{name}_sum {}\n{name}_count {n}", self.total_ns.load(Relaxed) as f64 / 1e9);
    }
}

#[derive(Default)]
pub struct Stats {
    pub opened: Count,
    /// Connexions refusées avant d'avoir dit un mot : trop nombreuses, ou trop rapprochées.
    pub turned_away: Count,
    pub bad_hello: Count,
    pub bad_passport: Count,
    pub bad_permit: Count,
    pub bad_key: Count,
    pub malformed: Count,
    pub flooded: Count,
    pub heard: Count,
    pub heard_bytes: Count,
    pub sent: Count,
    pub sent_bytes: Count,
    /// Bavardage jeté pour des connexions trop lentes, et connexions fermées parce que l'essentiel ne passait plus.
    pub dropped: Count,
    pub overflowed: Count,
    pub journal_lost: Count,
    pub waited: Spread,
    pub worked: Spread,
    /// État du monde, réécrit chaque seconde par le fil du Royaume.
    pub world: Mutex<String>,
}
impl Stats {
    pub fn render(&self) -> String {
        let mut out = String::with_capacity(8192);
        for (name, help, c) in [
            ("connections_opened", "Connexions acceptées", &self.opened),
            ("connections_turned_away", "Connexions refusées à l’entrée, trop nombreuses ou trop rapprochées", &self.turned_away),
            ("hello_bad", "Poignées de main ratées", &self.bad_hello),
            ("passport_bad", "Passeports refusés", &self.bad_passport),
            ("voice_permit_bad", "Permis de voix refusés", &self.bad_permit),
            ("service_key_bad", "Preuves de service refusées", &self.bad_key),
            ("malformed", "Connexions fermées pour un message illisible", &self.malformed),
            ("flooded", "Connexions fermées pour un débit de messages anormal", &self.flooded),
            ("messages_in", "Messages reçus", &self.heard),
            ("bytes_in", "Octets de messages reçus", &self.heard_bytes),
            ("messages_out", "Messages envoyés", &self.sent),
            ("bytes_out", "Octets de messages envoyés", &self.sent_bytes),
            ("chat_dropped", "Bavardage jeté pour des connexions trop lentes", &self.dropped),
            ("overflowed", "Connexions fermées parce qu’elles ne suivaient plus", &self.overflowed),
            ("journal_lost", "Lignes de journal perdues", &self.journal_lost),
        ] {
            let _ = writeln!(out, "# HELP aelyra_{name}_total {help}\n# TYPE aelyra_{name}_total counter\naelyra_{name}_total {}", c.get());
        }
        self.waited.write("aelyra_queue_seconds", "Attente d’un message avant que le Royaume le lise", &mut out);
        self.worked.write("aelyra_handle_seconds", "Temps de traitement d’un message par le Royaume", &mut out);
        out + &self.world.lock().unwrap_or_else(|e| e.into_inner())
    }

    pub fn note_world(&self, r: &Realm) {
        let mut out = String::with_capacity(4096);
        let mut gauge = |name: &str, help: &str, kind: &str, rows: &[(String, f64)]| {
            let _ = writeln!(out, "# HELP aelyra_{name} {help}\n# TYPE aelyra_{name} {kind}");
            for (label, v) in rows {
                let _ = writeln!(out, "aelyra_{name}{label} {v}");
            }
        };
        let one = |v: usize| [(String::new(), v as f64)];
        gauge("clients", "Joueurs reliés au Royaume", "gauge", &one(r.clients()));
        gauge("waiting", "Joueurs en file", "gauge", &one(r.waiting()));
        gauge("awake", "1 quand tous les serveurs attendus ont parlé", "gauge", &one(r.awake() as usize));
        gauge("ledger_up", "1 quand le grand livre répond", "gauge", &one(r.has_ledger() as usize));
        gauge("voice_up", "1 quand le relais vocal est là", "gauge", &one(r.has_relay() as usize));
        gauge("voices", "Joueurs qui ont ouvert leur voix", "gauge", &one(r.voices()));
        let zones: Vec<_> = r.zones().map(|z| (format!("{{zone=\"{}\"}}", z.id), z)).collect();
        gauge("zone_up", "1 quand ce serveur de zone est prêt", "gauge", &zones.iter().map(|(l, z)| (l.clone(), z.ready as u8 as f64)).collect::<Vec<_>>());
        gauge(
            "zone_tick_p95_seconds",
            "Battement du serveur de zone, 95e centile",
            "gauge",
            &zones.iter().map(|(l, z)| (l.clone(), z.tick_us as f64 / 1e6)).collect::<Vec<_>>(),
        );
        let (mut layers, mut people) = (vec![(0usize, 0usize); r.rules.regions.len()], vec![]);
        for s in r.scenes().filter(|s| s.open) {
            layers[s.region].0 += 1;
            layers[s.region].1 += s.people.len();
        }
        let named = |i: usize| format!("{{region=\"{}\"}}", r.rules.regions[i].id);
        gauge("layers", "Couches ouvertes", "gauge", &layers.iter().enumerate().map(|(i, l)| (named(i), l.0 as f64)).collect::<Vec<_>>());
        people.extend(layers.iter().enumerate().map(|(i, l)| (named(i), l.1 as f64)));
        gauge("people", "Joueurs dans le monde", "gauge", &people);
        let t = &r.tally;
        for (name, help, v) in [
            ("arrivals_total", "Arrivées dans une zone", t.arrivals),
            ("departures_total", "Départs du monde", t.departures),
            ("transfers_total", "Passages d’un serveur à l’autre", t.transfers),
            ("refused_total", "Demandes refusées", t.refused),
            ("stale_total", "Messages d’une époque révolue", t.stale),
            ("lost_total", "Personnes replacées après la mort d’un serveur", t.lost),
            ("chat_total", "Phrases entendues", t.chat),
            ("acts_total", "Demandes au grand livre", t.acts),
            ("facts_total", "Faits de jeu relayés", t.facts),
            ("late_total", "Demandes et faits sans réponse du grand livre à temps", t.late),
            ("resets_total", "Liens repris parce qu’un serveur se taisait", t.resets),
            ("full_total", "Scènes voulues sans serveur libre", t.full),
            ("broken_total", "Messages impossibles à écrire", t.broken),
        ] {
            gauge(name, help, "counter", &[(String::new(), v as f64)]);
        }
        *self.world.lock().unwrap_or_else(|e| e.into_inner()) = out;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn les_durees_tombent_dans_la_bonne_case() {
        let s = Spread::default();
        for us in [1, 5, 6, 1000, 2_000_000] {
            s.add(Duration::from_micros(us));
        }
        let mut out = String::new();
        s.write("x", "essai", &mut out);
        for line in
            ["x_bucket{le=\"0.000005\"} 2", "x_bucket{le=\"0.00001\"} 3", "x_bucket{le=\"0.001\"} 4", "x_bucket{le=\"1\"} 4", "x_bucket{le=\"+Inf\"} 5", "x_count 5"]
        {
            assert!(out.lines().any(|l| l == line), "{line} manque dans\n{out}");
        }
    }
}
