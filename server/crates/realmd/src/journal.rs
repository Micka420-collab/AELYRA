//! Ce que le Royaume écrit sur le disque. Aucun personnage n'y est sauvegardé : seulement de quoi redémarrer proprement
//! (serveurs vivants, date d'ouverture du monde, portes fermées par l'équipe) et ce qu'une personne de l'équipe doit relire.
use crate::stats::Stats;
use aelyra_realm::{Ms, Realm, rules::Promise};
use serde_json::{Value as Json, json};
use std::{
    fs::{File, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
    sync::{
        Arc,
        mpsc::{SyncSender, sync_channel},
    },
};

/// Un signalement contient des phrases de joueurs : on ne les garde pas plus longtemps que nécessaire.
const KEEP_DAYS: u64 = 30;
const DAY: Ms = 86_400_000;
const BEAT: Ms = 60_000;
/// Une horloge en retard de plus que cela n'est pas un petit écart : le calendrier du jeu serait faux.
const LATE: Ms = 120_000;

enum Order {
    Line { kind: &'static str, row: Json },
    World(Json),
}
pub struct Journal {
    folder: PathBuf,
    opened: Ms,
    lease: Promise,
    beat: Ms,
    to: SyncSender<Order>,
    stats: Arc<Stats>,
}
/// Ce que la dernière vie du Royaume a laissé.
pub struct Past {
    pub opened: Ms,
    pub last: Ms,
    pub awaited: Vec<String>,
    /// Le plus long bail qu'un de ces serveurs puisse encore tenir.
    pub lease: Ms,
    pub ledger_boot: u64,
    pub barred: Vec<(String, Ms)>,
}

fn day(ms: Ms) -> String {
    // Des jours depuis 1970 à une date civile, par ères de quatre cents ans.
    let z = (ms / DAY) as i64 + 719_468;
    let (era, doe) = (z.div_euclid(146_097), z.rem_euclid(146_097));
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let (d, m) = (doy - (153 * mp + 2) / 5 + 1, if mp < 10 { mp + 3 } else { mp - 9 });
    format!("{:04}-{m:02}-{d:02}", yoe + era * 400 + i64::from(m <= 2))
}

/// Remplace un fichier d'un seul coup : après une panne, on relit l'ancien ou le nouveau, jamais un morceau.
fn replace(path: &Path, row: &Json) -> std::io::Result<()> {
    let next = path.with_extension("json.new");
    let mut f = File::create(&next)?;
    f.write_all(row.to_string().as_bytes())?;
    f.sync_all()?;
    std::fs::rename(next, path)?;
    path.parent().map_or(Ok(()), |folder| File::open(folder)?.sync_all()) // sans quoi une coupure de courant peut défaire l'échange
}
fn read(path: &Path) -> Result<Option<Json>, String> {
    match std::fs::read_to_string(path) {
        Ok(text) => serde_json::from_str(&text).map(Some).map_err(|e| format!("{} : {e}", path.display())),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(e) => Err(format!("{} : {e}", path.display())),
    }
}

impl Journal {
    pub fn open(folder: &Path, wall: Ms, lease: Ms, stats: Arc<Stats>) -> Result<(Self, Past), String> {
        std::fs::create_dir_all(folder).map_err(|e| format!("{} : {e}", folder.display()))?;
        let number = |j: &Json, key: &str| j[key].as_u64().ok_or(format!("world.json : « {key} » manque"));
        let (opened, last, older) = match read(&folder.join("world.json"))? {
            Some(j) => (number(&j, "opened_ms")?, number(&j, "last_ms")?, number(&j, "lease_ms")?),
            None => (wall, wall.saturating_sub(1), 0),
        };
        if wall + LATE < last {
            return Err(format!("L’horloge de la machine retarde de {} s sur la dernière vie du Royaume. Remets-la à l’heure.", (last - wall) / 1000));
        }
        let awaited = match read(&folder.join("zones.json"))? {
            Some(Json::Array(rows)) => rows.iter().filter_map(|r| r.as_str()).map(str::to_owned).collect(),
            _ => vec![],
        };
        let ledger_boot = read(&folder.join("ledger.json"))?.and_then(|j| j["boot"].as_u64()).unwrap_or(0);
        let barred = match read(&folder.join("expulsions.json"))? {
            Some(Json::Object(rows)) => rows.into_iter().filter_map(|(who, until)| Some((who, until.as_u64()?))).collect(),
            _ => vec![],
        };
        let (to, from) = sync_channel::<Order>(4096);
        let (home, lost) = (folder.to_owned(), stats.clone());
        std::thread::Builder::new()
            .name("journal".into())
            .spawn(move || {
                let mut files = Files { folder: home, day: String::new(), open: vec![] };
                while let Ok(order) = from.recv() {
                    if files.write(order).is_err() {
                        lost.journal_lost.one();
                    }
                }
            })
            .map_err(|e| e.to_string())?;
        let mut j = Self { folder: folder.to_owned(), opened, lease: Promise::new(older, lease, wall.max(last)), beat: 0, to, stats };
        j.save(wall.max(last)).map_err(|e| format!("{} : {e}", folder.display()))?;
        Ok((j, Past { opened, last, awaited, lease: older, ledger_boot, barred }))
    }
    fn world(&self, now: Ms) -> Json {
        json!({ "opened_ms": self.opened, "last_ms": now, "lease_ms": self.lease.longest(now) })
    }
    fn save(&mut self, now: Ms) -> std::io::Result<()> {
        self.beat = now;
        replace(&self.folder.join("world.json"), &self.world(now))
    }
    fn order(&self, order: Order) {
        if self.to.try_send(order).is_err() {
            self.stats.journal_lost.one();
        }
    }
    pub fn line(&self, kind: &'static str, row: Json) {
        self.order(Order::Line { kind, row });
    }
    /// Écrit tout de suite, avant que quiconque ne soit confié à un nouveau serveur : c'est cette liste qui empêche de
    /// placer deux fois un personnage après une mort brutale du Royaume.
    pub fn zones(&self, ids: &[String]) {
        self.now("zones.json", &json!(ids));
    }
    /// De même pour la naissance du grand livre : un plus ancien ne reprendra pas la banque au prochain démarrage.
    pub fn ledger(&self, boot: u64) {
        self.now("ledger.json", &json!({ "boot": boot }));
    }
    /// Et des portes que l'équipe a fermées : un redémarrage ne les rouvre pas.
    pub fn barred(&self, rows: &[(String, Ms)]) {
        self.now("expulsions.json", &rows.iter().map(|(who, until)| (who.clone(), json!(until))).collect::<serde_json::Map<_, _>>().into());
    }
    fn now(&self, name: &str, row: &Json) {
        if let Err(e) = replace(&self.folder.join(name), row) {
            eprintln!("{name} : {e}");
            self.stats.journal_lost.one();
        }
    }
    pub fn heartbeat(&mut self, now: Ms) {
        if now >= self.beat + BEAT {
            self.beat = now;
            self.order(Order::World(self.world(now)));
        }
    }
    pub fn last_words(&mut self, realm: &Realm, now: Ms) {
        let ids: Vec<String> = realm.zones().map(|z| z.id.clone()).collect();
        self.zones(&ids);
        if let Err(e) = self.save(now) {
            eprintln!("world.json : {e}");
        }
    }
}

struct Files {
    folder: PathBuf,
    day: String,
    open: Vec<(&'static str, File)>,
}
impl Files {
    fn write(&mut self, order: Order) -> std::io::Result<()> {
        let (kind, mut row) = match order {
            Order::World(row) => return replace(&self.folder.join("world.json"), &row),
            Order::Line { kind, row } => (kind, row),
        };
        let now = crate::clock::wall() as Ms;
        let today = day(now);
        if today != self.day {
            self.open.clear();
            self.forget(now);
            self.day = today;
        }
        row["at"] = json!(now);
        let ix = match self.open.iter().position(|(k, _)| *k == kind) {
            Some(ix) => ix,
            None => {
                let f = OpenOptions::new().create(true).append(true).open(self.folder.join(format!("{kind}-{}.jsonl", self.day)))?;
                self.open.push((kind, f));
                self.open.len() - 1
            }
        };
        self.open[ix].1.write_all(format!("{row}\n").as_bytes())
    }
    /// Efface les journaux trop vieux. Seuls les noms que nous écrivons sont touchés.
    fn forget(&self, now: Ms) {
        let oldest = day(now.saturating_sub(KEEP_DAYS * DAY));
        for entry in std::fs::read_dir(&self.folder).into_iter().flatten().flatten() {
            let name = entry.file_name().to_string_lossy().into_owned();
            let date = ["signaux-", "signalements-"].iter().find_map(|p| name.strip_prefix(p)?.strip_suffix(".jsonl"));
            if date.is_some_and(|d| d.len() == 10 && d < oldest.as_str()) {
                let _ = std::fs::remove_file(entry.path());
            }
        }
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;

    #[test]
    fn les_dates_sont_justes() {
        for (ms, want) in [(0, "1970-01-01"), (951_782_400_000, "2000-02-29"), (1_798_588_800_000, "2026-12-30"), (4_107_542_400_000, "2100-03-01")] {
            assert_eq!(day(ms), want);
        }
    }

    #[test]
    fn redemarre_avec_ce_que_la_vie_d_avant_a_laisse_et_oublie_les_vieux_journaux() {
        let dir = std::env::temp_dir().join(format!("aelyra-journal-{}", crate::keys::hex(&crate::keys::random::<8>().unwrap())));
        let wall = crate::clock::wall() as Ms;
        let (j, past) = Journal::open(&dir, wall, 60_000, Arc::default()).unwrap();
        assert_eq!((past.opened, past.awaited.len(), past.lease, past.ledger_boot), (wall, 0, 0, 0));
        j.ledger(wall - 7);
        j.barred(&[("c:p1".into(), wall + 9000)]);
        j.zones(&["z1".into(), "z2".into()]);
        for name in ["signaux-2001-01-01.jsonl", "autre-2001-01-01.jsonl", &format!("signaux-{}.jsonl", day(wall - DAY))] {
            std::fs::write(dir.join(name), "{}\n").unwrap();
        }
        j.line("signaux", json!({ "kind": "essai" }));
        let today = dir.join(format!("signaux-{}.jsonl", day(wall)));
        for _ in 0..200 {
            if std::fs::read_to_string(&today).is_ok_and(|t| t.ends_with('\n')) {
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(10));
        }
        assert!(std::fs::read_to_string(&today).unwrap().contains("essai"));
        assert!(!dir.join("signaux-2001-01-01.jsonl").exists() && dir.join("autre-2001-01-01.jsonl").exists());
        // Le bail a été raccourci entre deux vies, puis le Royaume meurt aussitôt : l'ancien court encore, puis plus.
        let (mut j, past) = Journal::open(&dir, wall + 5000, 20_000, Arc::default()).unwrap();
        assert_eq!((past.opened, past.last, past.lease, past.awaited), (wall, wall, 60_000, vec!["z1".to_owned(), "z2".into()]));
        assert_eq!((past.ledger_boot, past.barred), (wall - 7, vec![("c:p1".to_owned(), wall + 9000)]));
        assert_eq!(Journal::open(&dir, wall + 6000, 20_000, Arc::default()).unwrap().1.lease, 60_000);
        j.save(wall + 65_000).unwrap();
        assert_eq!(Journal::open(&dir, wall + 65_001, 20_000, Arc::default()).unwrap().1.lease, 20_000);
        assert!(Journal::open(&dir, wall - 600_000, 20_000, Arc::default()).is_err_and(|e| e.contains("retarde")));
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
