//! La vraie classe C++ `ZoneLink`, avec un jeu minuscule autour. Seul endroit du projet Rust qui appelle du C++.
use std::ffi::{CString, c_char};

#[repr(C)]
pub struct Raw {
    _opaque: [u8; 0],
}
unsafe extern "C" {
    #[allow(clippy::too_many_arguments)]
    fn toy_new(id: *const c_char, boot: u64, port: u16, slots: u8, load_ms: u64, unload_ms: u64, past: *const u64, n: usize) -> *mut Raw;
    fn toy_free(z: *mut Raw);
    fn toy_connected(z: *mut Raw, now: u64);
    fn toy_disconnected(z: *mut Raw, now: u64);
    fn toy_receive(z: *mut Raw, now: u64, p: *const u8, n: usize);
    fn toy_tick(z: *mut Raw, now: u64);
    fn toy_cut(z: *const Raw) -> bool;
    fn toy_call_at(z: *const Raw) -> u64;
    fn toy_stop(z: *mut Raw, now: u64);
    fn toy_empty(z: *const Raw) -> bool;
    fn toy_login(z: *mut Raw, now: u64, ticket: *const u8, c: u32) -> bool;
    fn toy_hangup(z: *mut Raw, now: u64, c: u32, politely: bool);
    fn toy_door(z: *mut Raw, now: u64, c: u32, door: *const c_char) -> bool;
    fn toy_fact(z: *mut Raw, now: u64, c: u32, kind: *const c_char, arg: *const c_char) -> u64;
    fn toy_work(z: *mut Raw, c: u32, fighting: bool);
    fn toy_keep(z: *mut Raw, now: u64);
    fn toy_out(z: *mut Raw, p: *mut u8, cap: usize) -> usize;
    fn toy_event(z: *mut Raw, p: *mut u8, cap: usize) -> usize;
    fn toy_rows(z: *const Raw, p: *mut u8, cap: usize) -> usize;
    fn toy_voice(z: *const Raw, key: *mut u8, port: *mut u16) -> u32;
    fn toy_owed(z: *const Raw) -> usize;
}

pub struct Toy(*mut Raw);
// SAFETY: l'objet C++ ne partage rien avec un autre ; il change seulement de propriétaire.
unsafe impl Send for Toy {}
impl Drop for Toy {
    fn drop(&mut self) {
        // SAFETY: le pointeur vient de `toy_new` et n'est rendu qu'ici.
        unsafe { toy_free(self.0) }
    }
}
fn c(text: &str) -> CString {
    CString::new(text).unwrap_or_default()
}
/// Lit une suite d'octets en agrandissant le tampon si besoin.
fn read(mut call: impl FnMut(*mut u8, usize) -> usize) -> Vec<u8> {
    let mut buf = vec![0; 512];
    loop {
        let n = call(buf.as_mut_ptr(), buf.len());
        if n <= buf.len() {
            buf.truncate(n);
            return buf;
        }
        buf.resize(n, 0);
    }
}
/// Une personne que la zone connaît, avec ou sans corps.
#[derive(Clone, Debug)]
pub struct Row {
    pub who: String,
    /// Numéro de sa place ici, puis de celle où son dossier a été écrit.
    pub place: u64,
    pub epoch: u64,
    pub scene: u64,
    pub steps: u64,
    /// Un corps vit, et voici la connexion qui le tient : 0 s'il n'y a plus personne au bout du fil.
    pub body: Option<u32>,
    pub school: String,
    pub party: u64,
    pub leads: bool,
    pub guild: String,
    /// Le Royaume demande de dire au relais vocal où elle est.
    pub voice: bool,
}
impl Row {
    fn read(line: &str) -> Option<Self> {
        let w: Vec<&str> = line.split(' ').map(|w| if w == "-" { "" } else { w }).collect();
        let [who, place, epoch, scene, steps, body, school, party, leads, guild, voice] = w[..] else { return None };
        Some(Row {
            who: who.into(),
            place: place.parse().ok()?,
            epoch: epoch.parse().ok()?,
            scene: scene.parse().ok()?,
            steps: if steps.is_empty() { 0 } else { steps.parse().ok()? },
            body: body.parse().ok(),
            school: school.into(),
            party: party.parse().ok()?,
            leads: leads == "1",
            guild: guild.into(),
            voice: voice == "1",
        })
    }
}

// SAFETY, pour toutes les méthodes : `self.0` est valide, et les tampons passés vivent pendant l'appel.
impl Toy {
    pub fn new(id: &str, boot: u64, port: u16, slots: u8, load_ms: u64, unload_ms: u64, past: &[u64]) -> Self {
        Toy(unsafe { toy_new(c(id).as_ptr(), boot, port, slots, load_ms, unload_ms, past.as_ptr(), past.len()) })
    }
    pub fn connected(&mut self, now: u64) {
        unsafe { toy_connected(self.0, now) }
    }
    pub fn disconnected(&mut self, now: u64) {
        unsafe { toy_disconnected(self.0, now) }
    }
    pub fn receive(&mut self, now: u64, bytes: &[u8]) {
        unsafe { toy_receive(self.0, now, bytes.as_ptr(), bytes.len()) }
    }
    pub fn tick(&mut self, now: u64) {
        unsafe { toy_tick(self.0, now) }
    }
    pub fn cut(&self) -> bool {
        unsafe { toy_cut(self.0) }
    }
    /// Pas de rappel avant cette heure, à l'horloge de l'hôte.
    pub fn call_at(&self) -> u64 {
        unsafe { toy_call_at(self.0) }
    }
    pub fn stop(&mut self, now: u64) {
        unsafe { toy_stop(self.0, now) }
    }
    pub fn empty(&self) -> bool {
        unsafe { toy_empty(self.0) }
    }
    pub fn login(&mut self, now: u64, ticket: &[u8; 16], connection: u32) -> bool {
        unsafe { toy_login(self.0, now, ticket.as_ptr(), connection) }
    }
    pub fn hangup(&mut self, now: u64, connection: u32, politely: bool) {
        unsafe { toy_hangup(self.0, now, connection, politely) }
    }
    pub fn door(&mut self, now: u64, connection: u32, door: &str) -> bool {
        unsafe { toy_door(self.0, now, connection, c(door).as_ptr()) }
    }
    pub fn fact(&mut self, now: u64, connection: u32, kind: &str, arg: &str) -> u64 {
        unsafe { toy_fact(self.0, now, connection, c(kind).as_ptr(), c(arg).as_ptr()) }
    }
    pub fn work(&mut self, connection: u32, fighting: bool) {
        unsafe { toy_work(self.0, connection, fighting) }
    }
    pub fn keep(&mut self, now: u64) {
        unsafe { toy_keep(self.0, now) }
    }
    pub fn out(&mut self) -> Option<Vec<u8>> {
        Some(read(|p, n| unsafe { toy_out(self.0, p, n) })).filter(|b| !b.is_empty())
    }
    pub fn event(&mut self) -> Option<String> {
        Some(read(|p, n| unsafe { toy_event(self.0, p, n) })).filter(|b| !b.is_empty()).map(|b| String::from_utf8_lossy(&b).into_owned())
    }
    pub fn owed(&self) -> usize {
        unsafe { toy_owed(self.0) }
    }
    /// Sa place chez le relais vocal : numéro, clé, port.
    pub fn voice(&self) -> Option<(u32, [u8; 32], u16)> {
        let (mut key, mut port) = ([0; 32], 0);
        let seat = unsafe { toy_voice(self.0, key.as_mut_ptr(), &mut port) };
        (seat != 0).then_some((seat, key, port))
    }
    /// Personnes que cette zone connaît, corps vivant ou non.
    pub fn rows(&self) -> Vec<Row> {
        String::from_utf8_lossy(&read(|p, n| unsafe { toy_rows(self.0, p, n) })).lines().filter_map(Row::read).collect()
    }
    /// Celles dont un corps vit ici.
    pub fn living(&self) -> Vec<Row> {
        self.rows().into_iter().filter(|r| r.body.is_some()).collect()
    }
}
