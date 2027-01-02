//! L'heure du Royaume : celle de la machine, sans ses sauts.
//!
//! Baux, tickets et horaires des Titans se comptent en différences. Une horloge remise à l'heure d'un coup ferait expirer
//! tous les baux ou les gèlerait. On avance donc avec l'horloge monotone, et on rattrape l'heure exacte tout doucement.
use aelyra_realm::Ms;
use std::time::{Duration, Instant, SystemTime};

/// Rattrapage : une demi-milliseconde par seconde, comme le fait NTP. Vingt fois plus vite quand l'écart se voit, après une
/// machine virtuelle mise en pause par exemple : un bail de soixante secondes n'y perd que six dixièmes, sur cinq de marge.
const SLEW: f64 = 0.0005;
const HASTE: f64 = 0.01;
const FAR: f64 = 2000.0;

pub struct Clock {
    start: Instant,
    base: f64,
    drift: f64,
    seen: Instant,
}
impl Clock {
    /// Ne repart jamais avant `last`, la dernière heure notée.
    pub fn new(last: Ms) -> Self {
        let now = Instant::now();
        Self { start: now, base: wall().max(last as f64 + 1.0), drift: 0.0, seen: now }
    }
    pub fn now(&mut self) -> Ms {
        self.read(Instant::now(), wall())
    }
    fn read(&mut self, now: Instant, wall: f64) -> Ms {
        let here = self.base + (now - self.start).as_secs_f64() * 1000.0;
        let gap = wall - here - self.drift;
        let step = (now - self.seen).as_secs_f64() * 1000.0 * if gap.abs() > FAR { HASTE } else { SLEW };
        self.seen = now;
        self.drift += gap.clamp(-step, step);
        (here + self.drift) as Ms
    }
    /// Retard sur l'heure de la machine, en millisecondes.
    pub fn late(&mut self) -> f64 {
        wall() - self.now() as f64
    }
    /// L'instant où l'heure du Royaume vaudra `at`.
    pub fn instant(&mut self, at: Ms) -> Instant {
        Instant::now() + Duration::from_millis(at.saturating_sub(self.now()))
    }
}
pub fn wall() -> f64 {
    SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map_or(0.0, |d| d.as_secs_f64() * 1000.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn une_horloge_remise_a_l_heure_ne_fait_ni_bond_ni_recul() {
        let mut c = Clock::new(0);
        let (t0, w0) = (c.start, c.base);
        let mut last = 0;
        for s in 1..=2000u64 {
            // L'horloge de la machine saute d'une minute en avant, puis de deux en arrière.
            let jump = if s < 500 {
                0.0
            } else if s < 1000 {
                60_000.0
            } else {
                -60_000.0
            };
            let now = c.read(t0 + Duration::from_secs(s), w0 + s as f64 * 1000.0 + jump);
            assert!(now > last && now - last.max(w0 as Ms) <= 1011, "à {s} s : {last} puis {now}");
            last = now;
        }
        // Une erreur d'une demi-seconde finit par être rattrapée.
        let mut c = Clock::new(0);
        let (t0, w0) = (c.start, c.base);
        let mut now = 0;
        for s in 1..=1200u64 {
            now = c.read(t0 + Duration::from_secs(s), w0 + s as f64 * 1000.0 + 500.0);
        }
        assert!((now as f64 - (w0 + 1_200_500.0)).abs() < 2.0);
        // Dix minutes de pause aussi, en moins d'un jour. Et jamais assez vite pour finir un bail avant la zone qui le tient.
        let mut c = Clock::new(0);
        let (t0, w0) = (c.start, c.base);
        let (mut minute, mut last) = (c.read(t0, w0), 0);
        for m in 1..=1100u64 {
            last = c.read(t0 + Duration::from_secs(60 * m), w0 + m as f64 * 60_000.0 + 600_000.0);
            assert!(last - minute <= 60_601, "{} ms en une minute", last - minute);
            minute = last;
        }
        assert!((last as f64 - (w0 + 1100.0 * 60_000.0 + 600_000.0)).abs() < 2001.0);
    }

    #[test]
    fn repart_au_dessus_de_la_derniere_heure_notee() {
        let later = wall() as Ms + 5000;
        assert!(Clock::new(later).now() > later);
    }
}
