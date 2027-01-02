//! Ce que le Royaume écrit sur le disque. Aucun personnage n'y est sauvegardé : seulement de quoi redémarrer proprement
//! (serveurs vivants, date d'ouverture du monde, portes fermées par l'équipe) et ce qu'une personne de l'équipe doit relire.
//!
//! Un seul fil écrit. Le Royaume lui confie ses états et n'attend jamais : un disque lent ou plein ne fige pas le monde. Ce qui
//! doit survivre à une panne est annoncé en retour, une fois vraiment écrit ; le Royaume ne compte dessus qu'à ce moment-là.
use crate::{
    core::{Line, Told},
    keys, say,
    stats::Stats,
};
use aelyra_realm::{Event, Ms, rules::Promise};
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use serde_json::{Value as Json, json};
use std::{
    collections::{BTreeMap, HashMap, VecDeque},
    fs::{File, OpenOptions},
    io::{Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
    sync::{Arc, Condvar, Mutex, MutexGuard, atomic::Ordering::Relaxed},
    thread::JoinHandle,
    time::{Duration, Instant},
};
use tokio::sync::oneshot;

/// Un signalement contient des phrases de joueurs : on ne les garde pas plus longtemps que nécessaire.
const KEEP_DAYS: u64 = 30;
const DAY: Ms = 86_400_000;
const BEAT: Ms = 60_000;
/// Une horloge en retard de plus que cela n'est pas un petit écart : le calendrier du jeu serait faux.
const LATE: Ms = 120_000;
/// Après un refus du disque, attente avant le prochain essai.
const AGAIN: Duration = Duration::from_secs(1);
/// Ce qu'un arrêt propre laisse au disque pour finir.
const FAREWELL: Duration = Duration::from_secs(5);
/// Lignes de journal qui attendent le disque. Au-delà, elles sont perdues et comptées.
const LINES: usize = 4096;
/// Taille d'un journal pour un jour, et lignes qu'une même cause peut y prendre : un serveur de zone malade, ou une personne
/// acharnée, ne remplit pas le disque et n'enterre pas les signalements des autres.
const DAILY: u64 = 64 << 20;
const SAME: u32 = 200;

#[derive(Clone, Copy)]
enum State {
    World,
    Zones,
    Ledger,
    Barred,
}
impl State {
    const ALL: [Self; 4] = [Self::World, Self::Zones, Self::Ledger, Self::Barred];
    fn file(self) -> &'static str {
        ["world.json", "zones.json", "ledger.json", "expulsions.json"][self as usize]
    }
}
struct Row {
    book: &'static str,
    cause: String,
    at: Ms,
    row: Json,
}
#[derive(Default)]
struct Todo {
    /// Par fichier, le dernier état voulu : un plus neuf remplace celui qui attendait encore.
    states: [Option<Json>; 4],
    /// La plus récente écriture dont le Royaume attend la fin, et les commandes qui n'ont de réponse qu'à ce moment-là.
    n: u64,
    told: Vec<oneshot::Sender<Told>>,
    lines: VecDeque<Row>,
    stop: bool,
}
#[derive(Default)]
struct Desk {
    todo: Mutex<Todo>,
    bell: Condvar,
}
impl Desk {
    fn todo(&self) -> MutexGuard<'_, Todo> {
        self.todo.lock().unwrap_or_else(|e| e.into_inner())
    }
    fn ask(&self, change: impl FnOnce(&mut Todo)) {
        change(&mut self.todo());
        self.bell.notify_one();
    }
    /// Attend du travail. Quand le disque refuse, pas plus d'un essai par seconde, quoi qu'on demande entre-temps.
    fn next(&self, refused: bool) -> Todo {
        let mut todo = self.todo();
        if refused {
            todo = self.bell.wait_timeout_while(todo, AGAIN, |t| !t.stop).unwrap_or_else(|e| e.into_inner()).0;
        }
        let idle = |t: &mut Todo| !t.stop && t.lines.is_empty() && t.states.iter().all(Option::is_none);
        todo = self.bell.wait_while(todo, idle).unwrap_or_else(|e| e.into_inner());
        let stop = todo.stop;
        std::mem::replace(&mut *todo, Todo { stop, ..Todo::default() })
    }
    /// Rend ce que le disque a refusé. Un état demandé depuis l'emporte sur celui qui revient.
    fn give_back(&self, job: Todo) {
        let mut todo = self.todo();
        for (kept, back) in todo.states.iter_mut().zip(job.states) {
            *kept = kept.take().or(back);
        }
        todo.n = todo.n.max(job.n);
        todo.told.extend(job.told);
    }
}

#[derive(Serialize, Deserialize)]
struct World {
    opened_ms: Ms,
    last_ms: Ms,
    lease_ms: Ms,
}
/// Ce que la dernière vie du Royaume a laissé.
pub struct Past {
    pub opened: Ms,
    pub last: Ms,
    pub awaited: Vec<(String, u64)>,
    /// Le plus long bail qu'un de ces serveurs puisse encore tenir.
    pub lease: Ms,
    pub ledger_boot: u64,
    pub barred: Vec<(String, Ms)>,
    /// Signe les titres que les zones présentent. Il traverse les redémarrages, sinon plus aucun titre ne vaudrait rien.
    pub secret: [u8; 32],
}
pub struct Journal {
    desk: Arc<Desk>,
    hand: Option<JoinHandle<()>>,
    opened: Ms,
    lease: Promise,
    beat: Ms,
    stats: Arc<Stats>,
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

/// Un fichier que son seul propriétaire peut lire : les journaux citent des personnes.
fn private() -> OpenOptions {
    let mut open = OpenOptions::new();
    open.create(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut open, 0o600);
    open
}
/// Ouvre le dossier du monde, ou le crée, et le ferme aux autres comptes de la machine.
fn own(folder: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(folder)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let mode = std::fs::metadata(folder)?.permissions().mode();
        if mode & 0o077 != 0 {
            std::fs::set_permissions(folder, std::fs::Permissions::from_mode(0o700))?;
        }
    }
    Ok(())
}
/// Remplace un fichier d'un seul coup : après une panne, on relit l'ancien ou le nouveau, jamais un morceau.
fn replace(path: &Path, row: &Json) -> std::io::Result<()> {
    let next = path.with_extension("json.new");
    let mut f = private().write(true).truncate(true).open(&next)?;
    f.write_all(row.to_string().as_bytes())?;
    f.sync_all()?;
    std::fs::rename(next, path)?;
    path.parent().map_or(Ok(()), |folder| File::open(folder)?.sync_all()) // sans quoi une coupure de courant peut défaire l'échange
}
/// Un état illisible empêche de démarrer : deviner ce qu'il disait pourrait doubler un personnage ou rouvrir une porte fermée.
fn read<T: DeserializeOwned>(folder: &Path, state: State) -> Result<Option<T>, String> {
    let path = folder.join(state.file());
    let say = |e: &dyn std::fmt::Display| format!("{} : {e}. Le Royaume ne démarre pas sur un état qu’il ne comprend pas", path.display());
    match std::fs::read_to_string(&path) {
        Ok(text) => serde_json::from_str(&text).map(Some).map_err(|e| say(&e)),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(e) => Err(say(&e)),
    }
}

impl Journal {
    pub fn open(folder: &Path, wall: Ms, lease: Ms, stats: Arc<Stats>, line: Line) -> Result<(Self, Past), String> {
        let at = |e: &dyn std::fmt::Display| format!("{} : {e}", folder.display());
        own(folder).map_err(|e| at(&e))?;
        // Deux Royaumes sur le même monde le déchireraient. Le verrou tombe avec le processus, même tué net.
        let lock = private().write(true).open(folder.join("verrou")).map_err(|e| at(&e))?;
        lock.try_lock().map_err(|_| at(&"un autre Royaume tient déjà ce dossier"))?;

        let awaited: Vec<(String, u64)> = read(folder, State::Zones)?.unwrap_or_default();
        let (opened, last, older) = match read::<World>(folder, State::World)? {
            Some(w) => (w.opened_ms, w.last_ms, w.lease_ms),
            None if awaited.is_empty() => (wall, wall.saturating_sub(1), 0),
            None => return Err(at(&"zones.json attend des serveurs, mais world.json a disparu : on ne sait plus combien de temps les attendre")),
        };
        if wall + LATE < last {
            return Err(format!("L’horloge de la machine retarde de {} s sur la dernière vie du Royaume. Remets-la à l’heure.", (last - wall) / 1000));
        }
        let ledger_boot = read(folder, State::Ledger)?.unwrap_or(0);
        let barred: BTreeMap<String, Ms> = read(folder, State::Barred)?.unwrap_or_default();
        let seal = folder.join("sceau.key");
        if !seal.exists() {
            keys::write_secret(&seal, &keys::random::<32>()?)?;
        }
        let secret = keys::read_secret(&seal)?.try_into().map_err(|_| at(&"sceau.key : il faut 32 octets"))?;

        let now = wall.max(last);
        let (desk, lease) = (Arc::new(Desk::default()), Promise::new(older, lease, now));
        let world = json!(World { opened_ms: opened, last_ms: now, lease_ms: lease.longest(now) });
        replace(&folder.join(State::World.file()), &world).map_err(|e| at(&e))?;
        let hand =
            Hand { desk: desk.clone(), line, stats: stats.clone(), book: Book { folder: folder.to_owned(), day: String::new(), pages: BTreeMap::new() }, _lock: lock };
        let hand = std::thread::Builder::new().name("journal".into()).spawn(move || hand.run()).map_err(|e| e.to_string())?;
        let past = Past { opened, last, awaited, lease: older, ledger_boot, barred: barred.into_iter().collect(), secret };
        Ok((Self { desk, hand: Some(hand), opened, lease, beat: now, stats }, past))
    }

    fn state(&self, state: State, row: Json, n: u64, told: Option<oneshot::Sender<Told>>) {
        self.desk.ask(|t| {
            t.states[state as usize] = Some(row);
            t.n = t.n.max(n);
            t.told.extend(told);
        });
    }
    /// Le Royaume n'accepte un nouveau serveur qu'une fois cette liste écrite : c'est elle qui empêche de placer deux fois un
    /// personnage après une mort brutale.
    pub fn zones(&self, n: u64, rows: &[(String, u64)]) {
        self.state(State::Zones, json!(rows), n, None);
    }
    /// De même pour la naissance du grand livre : un plus ancien ne reprendra pas la banque au prochain démarrage.
    pub fn ledger(&self, n: u64, boot: u64) {
        self.state(State::Ledger, json!(boot), n, None);
    }
    /// Et des portes que l'équipe a fermées : un redémarrage ne les rouvre pas. `told` n'a sa réponse qu'une fois la liste écrite.
    pub fn barred(&self, rows: &[(String, Ms)], told: Option<oneshot::Sender<Told>>) {
        self.state(State::Barred, json!(rows.iter().cloned().collect::<BTreeMap<_, _>>()), 0, told);
    }
    fn world(&self, now: Ms) {
        self.state(State::World, json!(World { opened_ms: self.opened, last_ms: now, lease_ms: self.lease.longest(now) }), 0, None);
    }
    pub fn heartbeat(&mut self, now: Ms) {
        if now >= self.beat + BEAT {
            self.beat = now;
            self.world(now);
        }
    }
    /// Une ligne du journal `book`. `cause` : qui ou quoi la fait écrire, pour que personne n'y prenne toute la place.
    pub fn line(&self, book: &'static str, cause: String, row: Json) {
        let at = crate::clock::wall() as Ms;
        self.desk.ask(|t| {
            if t.lines.len() < LINES {
                t.lines.push_back(Row { book, cause, at, row });
            } else {
                self.stats.journal_lost.one();
            }
        });
    }
    /// Arrêt propre : tout ce qui attendait part sur le disque, s'il veut bien.
    pub fn close(mut self, now: Ms) {
        self.world(now);
        self.desk.ask(|t| t.stop = true);
        let Some(hand) = self.hand.take() else { return };
        let end = Instant::now() + FAREWELL;
        while !hand.is_finished() && Instant::now() < end {
            std::thread::sleep(Duration::from_millis(5));
        }
    }
}
impl Drop for Journal {
    fn drop(&mut self) {
        self.desk.ask(|t| t.stop = true);
    }
}

/// Le fil qui écrit.
struct Hand {
    desk: Arc<Desk>,
    line: Line,
    stats: Arc<Stats>,
    book: Book,
    _lock: File,
}
impl Hand {
    fn run(mut self) {
        let mut tries = 0;
        loop {
            let refused = self.stats.disk_refuses.load(Relaxed);
            let job = self.desk.next(refused);
            let stop = job.stop;
            self.work(job);
            if stop {
                tries += 1;
                if tries > 3 || !self.stats.disk_refuses.load(Relaxed) {
                    return;
                }
                std::thread::sleep(AGAIN / 4);
            }
        }
    }
    fn work(&mut self, mut job: Todo) {
        let mut refused = None;
        for state in State::ALL {
            let wanted = &mut job.states[state as usize];
            if let Some(row) = wanted {
                match replace(&self.book.folder.join(state.file()), row) {
                    Ok(()) => *wanted = None,
                    Err(e) => refused = Some(format!("{} : {e}", state.file())),
                }
            }
        }
        for row in job.lines.drain(..) {
            if !self.book.write(row).unwrap_or(false) {
                self.stats.journal_lost.one();
            }
        }
        let before = self.stats.disk_refuses.swap(refused.is_some(), Relaxed);
        match refused {
            None => {
                if before {
                    say("Le disque accepte de nouveau les écritures.");
                }
                if job.n > 0 {
                    self.line.blocking(Event::Written { n: job.n });
                }
                job.told.drain(..).for_each(|told| _ = told.send(Ok(())));
            }
            Some(why) => {
                if !before {
                    say(format!("Le disque refuse d’écrire {why}. Nouvel essai chaque seconde ; d’ici là, aucun nouveau serveur n’est accepté."));
                }
                self.desk.give_back(job);
            }
        }
    }
}

struct Page {
    file: File,
    bytes: u64,
    same: HashMap<String, u32>,
}
/// Les journaux du jour, une ligne JSON par fait.
struct Book {
    folder: PathBuf,
    day: String,
    pages: BTreeMap<&'static str, Page>,
}
impl Book {
    fn page(&mut self, book: &'static str) -> std::io::Result<&mut Page> {
        if !self.pages.contains_key(book) {
            let mut file = private().append(true).read(true).open(self.folder.join(format!("{book}-{}.jsonl", self.day)))?;
            let mut bytes = file.metadata()?.len();
            // Une coupure de courant a pu laisser une ligne à moitié écrite : la suivante ne s'y colle pas.
            let mut last = *b"\n";
            if bytes > 0 {
                file.seek(SeekFrom::End(-1))?;
                file.read_exact(&mut last)?;
            }
            if last != *b"\n" {
                file.write_all(b"\n")?;
                bytes += 1;
            }
            self.pages.insert(book, Page { file, bytes, same: HashMap::new() });
        }
        self.pages.get_mut(book).ok_or(std::io::ErrorKind::NotFound.into())
    }
    /// Rend faux si la ligne dépasse la part de sa cause, ou celle du jour.
    fn write(&mut self, r: Row) -> std::io::Result<bool> {
        let today = day(r.at);
        if today != self.day {
            self.pages.clear();
            self.forget(r.at);
            self.day = today;
        }
        let page = self.page(r.book)?;
        if page.same.len() > 20_000 {
            page.same.clear();
        }
        let same = page.same.entry(r.cause.clone()).or_default();
        *same = same.saturating_add(1);
        let mut row = r.row;
        if *same == SAME + 1 {
            row = json!({ "plafond": r.cause, "lignes_par_jour": SAME });
        } else if *same > SAME {
            return Ok(false);
        }
        let whole = *same <= SAME;
        row["at"] = json!(r.at);
        let text = format!("{row}\n");
        if page.bytes + text.len() as u64 > DAILY {
            return Ok(false);
        }
        page.bytes += text.len() as u64;
        if let Err(e) = page.file.write_all(text.as_bytes()) {
            self.pages.remove(r.book); // rouvert à la prochaine ligne, sans se coller au morceau qui a pu passer
            return Err(e);
        }
        Ok(whole)
    }
    /// Efface les journaux trop vieux. Seuls les noms que nous écrivons sont touchés.
    fn forget(&self, now: Ms) {
        let oldest = day(now.saturating_sub(KEEP_DAYS * DAY));
        for entry in std::fs::read_dir(&self.folder).into_iter().flatten().flatten() {
            let name = entry.file_name().to_string_lossy().into_owned();
            let date = ["signaux-", "signalements-", "equipe-"].iter().find_map(|p| name.strip_prefix(p)?.strip_suffix(".jsonl"));
            if date.is_some_and(|d| d.len() == 10 && d < oldest.as_str()) {
                let _ = std::fs::remove_file(entry.path());
            }
        }
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::expect_used, clippy::panic, clippy::type_complexity)]
mod tests {
    use super::*;
    use crate::core::{Msg, Post};
    use tokio::sync::mpsc;

    struct Dir(PathBuf);
    impl Dir {
        fn new() -> Self {
            Self(std::env::temp_dir().join(format!("aelyra-journal-{}", keys::hex(&keys::random::<8>().unwrap()))))
        }
        fn open(&self, wall: Ms, lease: Ms) -> Result<(Journal, Past), String> {
            Ok(self.listen(wall, lease)?.0)
        }
        fn listen(&self, wall: Ms, lease: Ms) -> Result<((Journal, Past), mpsc::Receiver<Post>, Arc<Stats>), String> {
            let (to, from) = mpsc::channel(64);
            let stats = Arc::new(Stats::default());
            Ok((Journal::open(&self.0, wall, lease, stats.clone(), Line(to))?, from, stats))
        }
        fn read(&self, name: &str) -> String {
            std::fs::read_to_string(self.0.join(name)).unwrap_or_default()
        }
    }
    impl Drop for Dir {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }
    fn wall() -> Ms {
        crate::clock::wall() as Ms
    }
    fn soon(what: &str, mut ok: impl FnMut() -> bool) {
        let end = Instant::now() + Duration::from_secs(8);
        while !ok() {
            assert!(Instant::now() < end, "{what}");
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    #[test]
    fn les_dates_sont_justes() {
        for (ms, want) in [(0, "1970-01-01"), (951_782_400_000, "2000-02-29"), (1_798_588_800_000, "2026-12-30"), (4_107_542_400_000, "2100-03-01")] {
            assert_eq!(day(ms), want);
        }
    }

    #[test]
    fn redemarre_avec_ce_que_la_vie_d_avant_a_laisse_et_oublie_les_vieux_journaux() {
        let (dir, wall) = (Dir::new(), wall());
        let (j, past) = dir.open(wall, 60_000).unwrap();
        assert_eq!((past.opened, past.awaited.len(), past.lease, past.ledger_boot), (wall, 0, 0, 0));
        let secret = past.secret;
        j.ledger(1, wall - 7);
        j.barred(&[("c:p1".into(), wall + 9000)], None);
        j.zones(2, &[("z1".into(), 77), ("z2".into(), 5)]);
        for name in ["signaux-2001-01-01.jsonl", "autre-2001-01-01.jsonl", &format!("signaux-{}.jsonl", day(wall - DAY))] {
            std::fs::write(dir.0.join(name), "{}\n").unwrap();
        }
        j.line("signaux", String::new(), json!({ "kind": "essai" }));
        j.close(wall + 10);
        assert!(dir.read(&format!("signaux-{}.jsonl", day(wall))).contains("essai"));
        assert!(!dir.0.join("signaux-2001-01-01.jsonl").exists() && dir.0.join("autre-2001-01-01.jsonl").exists());
        // Le bail a été raccourci entre deux vies, puis le Royaume meurt aussitôt : l'ancien court encore, puis plus.
        let (j, past) = dir.open(wall + 5000, 20_000).unwrap();
        assert_eq!((past.opened, past.last, past.lease), (wall, wall + 10, 60_000));
        assert_eq!(past.awaited, [("z1".to_owned(), 77), ("z2".into(), 5)]);
        assert_eq!((past.ledger_boot, past.barred), (wall - 7, vec![("c:p1".to_owned(), wall + 9000)]));
        assert_eq!(past.secret, secret, "le sceau des titres traverse les redémarrages");
        j.close(wall + 5001);
        let (j, past) = dir.open(wall + 6000, 20_000).unwrap();
        assert_eq!(past.lease, 60_000);
        j.close(wall + 66_000);
        let (j, past) = dir.open(wall + 66_001, 20_000).unwrap();
        assert_eq!(past.lease, 20_000);
        j.close(wall + 66_002);
        assert!(dir.open(wall - 600_000, 20_000).is_err_and(|e| e.contains("retarde")));
    }

    #[test]
    fn un_etat_illisible_empeche_de_demarrer() {
        let wall = wall();
        for (name, text) in [
            ("zones.json", r#"["orea-1"]"#),
            ("zones.json", "[[\"orea-1\", 5]"),
            ("expulsions.json", r#"{"c:p1": "demain"}"#),
            ("ledger.json", r#"{"boot": 4}"#),
            ("world.json", "{}"),
            ("sceau.key", "00ff"),
        ] {
            let dir = Dir::new();
            dir.open(wall, 1000).unwrap().0.close(wall);
            std::fs::write(dir.0.join(name), text).unwrap();
            assert!(dir.open(wall, 1000).is_err(), "{name} : {text}");
        }
        // Un dossier à moitié effacé : des serveurs sont attendus, mais on ne sait plus combien de temps.
        let dir = Dir::new();
        let (j, _) = dir.open(wall, 1000).unwrap();
        j.zones(1, &[("z1".into(), 1)]);
        j.close(wall);
        std::fs::remove_file(dir.0.join("world.json")).unwrap();
        assert!(dir.open(wall, 1000).is_err_and(|e| e.contains("world.json a disparu")));
    }

    #[test]
    fn un_seul_royaume_par_dossier_et_personne_d_autre_ne_le_lit() {
        let (dir, wall) = (Dir::new(), wall());
        std::fs::create_dir_all(&dir.0).unwrap();
        let (j, _) = dir.open(wall, 1000).unwrap();
        assert!(dir.open(wall, 1000).is_err_and(|e| e.contains("un autre Royaume")));
        j.line("signalements", "c:p1".into(), json!({ "text": "…" }));
        j.zones(1, &[]);
        j.close(wall);
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = |p: &Path| std::fs::metadata(p).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode(&dir.0), 0o700);
            for entry in std::fs::read_dir(&dir.0).unwrap().flatten() {
                assert_eq!(mode(&entry.path()), 0o600, "{:?}", entry.path());
            }
        }
        dir.open(wall, 1000).unwrap().0.close(wall);
    }

    /// Le disque refuse : rien n'est annoncé comme écrit, le dernier état voulu l'emporte, et tout repart dès qu'il répond.
    #[test]
    fn un_disque_qui_refuse_ne_fait_rien_croire_et_rien_perdre() {
        let (dir, wall) = (Dir::new(), wall());
        let ((j, _), mut heard, stats) = dir.listen(wall, 1000).unwrap();
        let wall_of = dir.0.join("zones.json.new");
        std::fs::create_dir(&wall_of).unwrap(); // un dossier à la place du fichier : même l'administrateur ne peut pas y écrire
        let (told, mut answer) = oneshot::channel();
        j.zones(1, &[("z1".into(), 1)]);
        j.barred(&[("c:p1".into(), 5)], Some(told));
        soon("le refus doit se voir", || stats.disk_refuses.load(Relaxed));
        j.zones(2, &[("z1".into(), 1), ("z2".into(), 1)]);
        j.ledger(3, 9);
        j.line("signaux", String::new(), json!({ "kind": "pendant la panne" }));
        std::thread::sleep(Duration::from_millis(1300));
        assert!(heard.try_recv().is_err() && answer.try_recv().is_err(), "rien n'est encore sûr");
        assert!(dir.read(&format!("signaux-{}.jsonl", day(wall))).contains("pendant la panne"), "les journaux continuent");
        std::fs::remove_dir(&wall_of).unwrap();
        soon("la réponse doit venir", || answer.try_recv() == Ok(Ok(())));
        let Some(Post { msg: Msg::Event(Event::Written { n: 3 }), .. }) = heard.blocking_recv() else { panic!("la dernière écriture doit être annoncée") };
        assert!(!stats.disk_refuses.load(Relaxed));
        assert_eq!((dir.read("zones.json"), dir.read("ledger.json")), (r#"[["z1",1],["z2",1]]"#.into(), "9".into()));
        j.close(wall);
    }

    /// Un état plus neuf demandé pendant que le disque refusait l'ancien : c'est le neuf qui s'écrit.
    #[test]
    fn ce_que_le_disque_rend_n_efface_rien_de_plus_neuf() {
        let desk = Desk::default();
        let want = |v: u64| desk.ask(|t| (t.states[State::Zones as usize], t.n) = (Some(json!(v)), v));
        want(1);
        let refused = desk.next(false);
        want(2);
        desk.give_back(refused);
        let job = desk.next(false);
        assert_eq!((&job.states[State::Zones as usize], job.n), (&Some(json!(2)), 2));
        desk.give_back(job);
        assert_eq!(desk.next(false).states[State::Zones as usize], Some(json!(2)), "et rien ne se perd s’il refuse encore");
    }

    #[test]
    fn personne_ne_remplit_un_journal_a_lui_seul() {
        let (dir, wall) = (Dir::new(), wall());
        let ((j, _), _heard, stats) = dir.listen(wall, 1000).unwrap();
        for n in 0..SAME + 50 {
            j.line("signaux", "zone z1".into(), json!({ "n": n }));
        }
        j.line("signaux", "zone z2".into(), json!({ "n": "celle des autres" }));
        j.close(wall);
        let text = dir.read(&format!("signaux-{}.jsonl", day(wall)));
        assert_eq!(text.lines().count() as u32, SAME + 2, "sa part, l'avis qu'elle est finie, et la ligne de l'autre");
        assert!(text.contains("plafond") && text.contains("celle des autres"));
        assert_eq!(stats.journal_lost.get(), 50);
        // Après une coupure de courant, une ligne à moitié écrite ne gâche pas la suivante.
        std::fs::OpenOptions::new().append(true).open(dir.0.join(format!("signaux-{}.jsonl", day(wall)))).unwrap().write_all(b"{\"coup").unwrap();
        let (j, _) = dir.open(wall, 1000).unwrap();
        j.line("signaux", String::new(), json!({ "n": "entière" }));
        j.close(wall);
        let text = dir.read(&format!("signaux-{}.jsonl", day(wall)));
        assert!(serde_json::from_str::<Json>(text.lines().last().unwrap()).is_ok_and(|j| j["n"] == "entière"), "{text}");
        // Et la taille d'un jour a une limite, qu'un redémarrage ne remet pas à zéro.
        File::create(dir.0.join(format!("signaux-{}.jsonl", day(wall)))).unwrap().set_len(DAILY - 10).unwrap();
        let (j, _) = dir.open(wall, 1000).unwrap();
        j.line("signaux", String::new(), json!({ "n": "de trop" }));
        j.close(wall);
        assert!(std::fs::metadata(dir.0.join(format!("signaux-{}.jsonl", day(wall)))).unwrap().len() <= DAILY);
    }
}
