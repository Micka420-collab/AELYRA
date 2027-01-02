//! Un chemin long et mauvais entre un joueur et les serveurs : chaque envoi attend son heure, et certains se perdent.
//! C'est le joueur simulé qui le fait lui-même : il n'y a donc besoin ni de droits ni d'un réglage de la machine.
use serde::Deserialize;
use std::{collections::BTreeMap, time::Duration};
use tokio::time::Instant;

/// Le temps qu'il fait sur ce chemin. `lag_ms` : aller et retour. `jitter_ms` : ce que chaque envoi peut attendre en plus.
/// `loss` : part des envois perdus, dans chaque sens.
#[derive(Clone, Copy, Default, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Weather {
    pub lag_ms: f64,
    pub jitter_ms: f64,
    pub loss: f64,
}
impl Weather {
    pub fn fair(&self) -> bool {
        self.lag_ms <= 0.0 && self.jitter_ms <= 0.0 && self.loss <= 0.0
    }
    pub fn round_trip(&self) -> Duration {
        secs(self.lag_ms / 1000.0)
    }
}

/// Ce qui est en route : vers le Royaume, du Royaume, vers la zone, de la zone.
#[derive(Debug, PartialEq)]
pub enum Load {
    Say(Vec<u8>),
    Said(Vec<u8>),
    Play(Vec<u8>),
    Game(Vec<u8>),
}
impl Load {
    fn line(&self) -> bool {
        matches!(self, Load::Say(_) | Load::Said(_))
    }
}

pub struct Road {
    weather: Weather,
    late: BTreeMap<(Instant, u64), Load>,
    n: u64,
    /// La connexion au Royaume garde l'ordre : rien n'y double ce qui est parti avant.
    last: [Instant; 2],
}
impl Road {
    pub fn new(weather: Weather, now: Instant) -> Self {
        Self { weather, late: BTreeMap::new(), n: 0, last: [now; 2] }
    }
    /// Met un envoi en route. `luck` : deux nombres au hasard entre 0 et 1, pour la perte et pour le retard.
    pub fn send(&mut self, now: Instant, load: Load, luck: [f64; 2]) {
        let w = self.weather;
        let (lost, mut due) = (luck[0] < w.loss, now + secs((w.lag_ms / 2.0 + w.jitter_ms * luck[1]) / 1000.0));
        if load.line() {
            // Une connexion ne perd rien : elle renvoie, un aller et retour et une garde plus tard, et tout ce qui suit attend.
            if lost {
                due += secs((w.lag_ms + 200.0) / 1000.0);
            }
            let last = &mut self.last[usize::from(matches!(load, Load::Said(_)))];
            due = due.max(*last);
            *last = due;
        } else if lost {
            return;
        }
        self.n += 1;
        self.late.insert((due, self.n), load);
    }
    pub fn due(&self) -> Option<Instant> {
        self.late.keys().next().map(|k| k.0)
    }
    pub fn arrived(&mut self, now: Instant) -> Option<Load> {
        self.due().filter(|t| *t <= now)?;
        self.late.pop_first().map(|(_, load)| load)
    }
    /// La connexion au Royaume est finie : ce qui y était en route, dans l'ordre. Ou la partie est quittée : rien n'en arrivera.
    pub fn clear(&mut self, line: bool, now: Instant) -> Vec<Load> {
        if line {
            self.last = [now; 2];
        }
        let (gone, kept) = std::mem::take(&mut self.late).into_iter().partition(|(_, load)| load.line() == line);
        self.late = kept;
        let gone: BTreeMap<(Instant, u64), Load> = gone;
        gone.into_values().collect()
    }
}
fn secs(s: f64) -> Duration {
    Duration::from_secs_f64(s.max(0.0))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn une_connexion_garde_l_ordre_et_ne_perd_rien() {
        let now = Instant::now();
        let mut r = Road::new(Weather { lag_ms: 100.0, jitter_ms: 20.0, loss: 0.5 }, now);
        for (i, luck) in [[0.9, 1.0], [0.1, 0.0], [0.9, 0.0]].into_iter().enumerate() {
            r.send(now, Load::Say(vec![i as u8]), luck);
        }
        assert_eq!(r.due(), Some(now + secs(0.07)));
        assert_eq!(r.arrived(now + secs(0.069)), None);
        assert_eq!(r.arrived(now + secs(0.07)), Some(Load::Say(vec![0])));
        assert_eq!(r.arrived(now + secs(0.3)), None, "perdu puis renvoyé : 50 + 100 + 200 ms, et le suivant attend derrière");
        assert_eq!([r.arrived(now + secs(0.35)), r.arrived(now + secs(0.35))], [Some(Load::Say(vec![1])), Some(Load::Say(vec![2]))]);
    }

    #[test]
    fn un_datagramme_se_perd_ou_se_fait_doubler() {
        let now = Instant::now();
        let mut r = Road::new(Weather { lag_ms: 100.0, jitter_ms: 20.0, loss: 0.02 }, now);
        r.send(now, Load::Play(vec![0]), [0.01, 0.0]);
        r.send(now, Load::Play(vec![1]), [0.5, 1.0]);
        r.send(now, Load::Game(vec![2]), [0.5, 0.0]);
        r.send(now, Load::Said(vec![3]), [0.5, 0.5]);
        assert_eq!(r.arrived(now + secs(1.0)), Some(Load::Game(vec![2])));
        assert_eq!(r.clear(false, now), vec![Load::Play(vec![1])], "la partie quittée, le Royaume parle encore");
        assert_eq!(r.clear(true, now), vec![Load::Said(vec![3])]);
        assert_eq!(r.due(), None);
    }
}
