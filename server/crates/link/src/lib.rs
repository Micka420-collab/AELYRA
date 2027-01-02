//! Le vrai lien du jeu, écrit en C++ pour Unreal (`native/net/client_link`) : le simulateur de pannes et les robots de charge
//! jouent à travers lui, et non à travers une copie.
use aelyra_wire::*;

#[repr(C)]
struct Raw {
    _opaque: [u8; 0],
}
unsafe extern "C" {
    fn link_new(seed: *const u8) -> *mut Raw;
    fn link_free(l: *mut Raw);
    fn link_open(l: *mut Raw, now: u64);
    fn link_close(l: *mut Raw, now: u64);
    fn link_passport(l: *mut Raw, now: u64, p: *const u8, n: usize, lives: u64);
    fn link_voice(l: *mut Raw, now: u64, p: *const u8, n: usize);
    fn link_dial(l: *mut Raw, now: u64) -> bool;
    fn link_connected(l: *mut Raw, now: u64);
    fn link_disconnected(l: *mut Raw, now: u64);
    fn link_receive(l: *mut Raw, now: u64, p: *const u8, n: usize);
    fn link_tick(l: *mut Raw, now: u64);
    fn link_enter(l: *mut Raw, now: u64, p: *const u8, n: usize);
    fn link_lobby(l: *mut Raw, now: u64);
    fn link_game(l: *mut Raw, now: u64, seat: u64, up: bool);
    fn link_act(l: *mut Raw, now: u64, c: *const u8, cn: usize, a: *const u8, an: usize, out: *mut u8, cap: usize) -> usize;
    fn link_ask(l: *mut Raw, now: u64, v: *const u8, vn: usize, a: *const u8, an: usize) -> u32;
    fn link_say(l: *mut Raw, now: u64, channel: u8, to: *const u8, tn: usize, p: *const u8, n: usize) -> bool;
    fn link_party(l: *mut Raw, now: u64, act: u8, who: *const u8, n: usize) -> bool;
    fn link_join(l: *mut Raw, now: u64) -> bool;
    fn link_out(l: *mut Raw, p: *mut u8, cap: usize) -> usize;
    fn link_event(l: *mut Raw, p: *mut u8, cap: usize) -> usize;
    fn link_cut(l: *const Raw) -> bool;
    fn link_state(l: *const Raw) -> u8;
    fn link_pending(l: *const Raw) -> usize;
    fn link_rtt(l: *const Raw) -> u32;
    fn link_server_now(l: *const Raw, now: u64) -> u64;
    fn link_rate(c: u8, every: *mut u32, burst: *mut u32);
}

/// Ce que l'écran apprend : voir `Event` dans client_link.h.
#[derive(Clone, Debug, PartialEq)]
pub enum Event {
    Online,
    Offline { until: u64, why: String },
    Ended { end: End, why: String },
    Passport,
    Playing { who: String, name: String },
    Seat { n: u64, until: u64, region: String, layer: u16, address: String, port: u16, ticket: [u8; 16], key: [u8; 32] },
    Wait { why: Delay, place: u32 },
    Placed { region: String, layer: u16 },
    Lobby { why: String },
    Done { key: String, command: String, sure: bool, ok: bool, result: Value, why: String },
    Answer { n: u32, view: String, sure: bool, ok: bool, result: Value, why: String },
    Heard { channel: Channel, who: String, name: String, to: String, text: String, at_ms: u64 },
    Party { leader: String, members: Vec<Member> },
    Invited { who: String, name: String },
    Notice { tone: Tone, text: String },
    News { kind: String, value: Value },
    Refused { what: String, why: String },
    Voice { seat: u32, key: [u8; 32], address: String, port: u16 },
    Voiceless { why: VoiceOff },
}
impl Event {
    fn read(bytes: &[u8]) -> Result<Self, Bad> {
        const TEXT: usize = 4096;
        let r = &mut Reader::new(bytes);
        let kind = r.u8()?;
        let [id, who, name, what, to, text, region, address] =
            [r.str(TEXT)?, r.str(TEXT)?, r.str(TEXT)?, r.str(TEXT)?, r.str(TEXT)?, r.str(TEXT)?, r.str(TEXT)?, r.str(TEXT)?];
        let (n, until, at_ms, place) = (u64::get(r)?, u64::get(r)?, u64::get(r)?, u32::get(r)?);
        let (layer, port, ok, sure) = (u16::get(r)?, u16::get(r)?, bool::get(r)?, bool::get(r)?);
        let (channel, tone, delay, end, off) = (Channel::get(r)?, Tone::get(r)?, Delay::get(r)?, End::get(r)?, VoiceOff::get(r)?);
        let (ticket, key, value) = (r.raw()?, r.raw()?, Value::get(r)?);
        let members = (0..r.len(8)?).map(|_| Member::get(r)).collect::<Result<_, _>>()?;
        Ok(match kind {
            0 => Event::Online,
            1 => Event::Offline { until, why: text },
            2 => Event::Ended { end, why: text },
            3 => Event::Passport,
            4 => Event::Playing { who, name },
            5 => Event::Seat { n, until, region, layer, address, port, ticket, key },
            6 => Event::Wait { why: delay, place },
            7 => Event::Placed { region, layer },
            8 => Event::Lobby { why: text },
            9 => Event::Done { key: id, command: what, sure, ok, result: value, why: text },
            10 => Event::Answer { n: n as u32, view: what, sure, ok, result: value, why: text },
            11 => Event::Heard { channel, who, name, to, text, at_ms },
            12 => Event::Party { leader: who, members },
            13 => Event::Invited { who, name },
            14 => Event::Notice { tone, text },
            15 => Event::News { kind: what, value },
            16 => Event::Refused { what, why: text },
            17 => Event::Voice { seat: n as u32, key, address, port },
            18 => Event::Voiceless { why: off },
            _ => return Err(Bad::Choice),
        })
    }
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
/// Les paramètres d'une demande, écrits comme le contrat les écrit. Rien s'il ne sait pas les écrire.
fn pack(args: &[Value]) -> Option<Vec<u8>> {
    let mut o = vec![];
    put_len(&mut o, args.len(), 255).ok()?;
    args.iter().try_for_each(|a| a.put(&mut o)).ok()?;
    Some(o)
}

pub struct Link(*mut Raw);
// SAFETY: l'objet C++ ne partage rien avec un autre ; il change seulement de propriétaire.
unsafe impl Send for Link {}
impl Drop for Link {
    fn drop(&mut self) {
        // SAFETY: le pointeur vient de `link_new` et n'est rendu qu'ici.
        unsafe { link_free(self.0) }
    }
}
// SAFETY, pour toutes les méthodes : `self.0` est valide, et les tampons passés vivent pendant l'appel.
impl Link {
    /// `seed` : 16 octets au hasard, neufs à chaque lancement du jeu.
    pub fn new(seed: &[u8; 16]) -> Self {
        Link(unsafe { link_new(seed.as_ptr()) })
    }
    pub fn open(&mut self, now: u64) {
        unsafe { link_open(self.0, now) }
    }
    pub fn close(&mut self, now: u64) {
        unsafe { link_close(self.0, now) }
    }
    pub fn passport(&mut self, now: u64, bytes: &[u8], lives_ms: u64) {
        unsafe { link_passport(self.0, now, bytes.as_ptr(), bytes.len(), lives_ms) }
    }
    pub fn voice(&mut self, now: u64, permit: &[u8]) {
        unsafe { link_voice(self.0, now, permit.as_ptr(), permit.len()) }
    }
    /// Vrai une seule fois : ouvrir une connexion, puis appeler `connected`, ou `disconnected` si elle échoue.
    pub fn dial(&mut self, now: u64) -> bool {
        unsafe { link_dial(self.0, now) }
    }
    pub fn connected(&mut self, now: u64) {
        unsafe { link_connected(self.0, now) }
    }
    pub fn disconnected(&mut self, now: u64) {
        unsafe { link_disconnected(self.0, now) }
    }
    pub fn receive(&mut self, now: u64, bytes: &[u8]) {
        unsafe { link_receive(self.0, now, bytes.as_ptr(), bytes.len()) }
    }
    pub fn tick(&mut self, now: u64) {
        unsafe { link_tick(self.0, now) }
    }
    pub fn enter(&mut self, now: u64, who: &str) {
        unsafe { link_enter(self.0, now, who.as_ptr(), who.len()) }
    }
    pub fn lobby(&mut self, now: u64) {
        unsafe { link_lobby(self.0, now) }
    }
    pub fn game_up(&mut self, now: u64, seat: u64) {
        unsafe { link_game(self.0, now, seat, true) }
    }
    pub fn game_down(&mut self, now: u64, seat: u64) {
        unsafe { link_game(self.0, now, seat, false) }
    }
    /// La clé que `Event::Done` reprendra, ou rien si la demande ne peut pas partir.
    pub fn act(&mut self, now: u64, command: &str, args: &[Value]) -> Option<String> {
        // Une clé tient toujours dans ce tampon : la demande n'est faite qu'une fois.
        let (args, mut key) = (pack(args)?, [0; 64]);
        let n = unsafe { link_act(self.0, now, command.as_ptr(), command.len(), args.as_ptr(), args.len(), key.as_mut_ptr(), key.len()) };
        key.get(..n).filter(|k| !k.is_empty()).map(|k| String::from_utf8_lossy(k).into_owned())
    }
    /// Le numéro que `Event::Answer` reprendra, ou rien si la page ne peut pas être demandée.
    pub fn ask(&mut self, now: u64, view: &str, args: &[Value]) -> Option<u32> {
        let args = pack(args)?;
        Some(unsafe { link_ask(self.0, now, view.as_ptr(), view.len(), args.as_ptr(), args.len()) }).filter(|n| *n > 0)
    }
    pub fn say(&mut self, now: u64, channel: Channel, to: &str, text: &str) -> bool {
        unsafe { link_say(self.0, now, channel as u8, to.as_ptr(), to.len(), text.as_ptr(), text.len()) }
    }
    pub fn party(&mut self, now: u64, act: PartyAct, who: &str) -> bool {
        unsafe { link_party(self.0, now, act as u8, who.as_ptr(), who.len()) }
    }
    pub fn join(&mut self, now: u64) -> bool {
        unsafe { link_join(self.0, now) }
    }
    /// Prochain message à envoyer au Royaume.
    pub fn out(&mut self) -> Option<Vec<u8>> {
        Some(read(|p, n| unsafe { link_out(self.0, p, n) })).filter(|b| !b.is_empty())
    }
    pub fn event(&mut self) -> Option<Event> {
        let bytes = read(|p, n| unsafe { link_event(self.0, p, n) });
        Event::read(&bytes).ok()
    }
    /// Envoyer ce qui reste, fermer la connexion, puis appeler `disconnected`.
    pub fn cut(&self) -> bool {
        unsafe { link_cut(self.0) }
    }
    pub fn up(&self) -> bool {
        unsafe { link_state(self.0) & 1 != 0 }
    }
    pub fn playing(&self) -> bool {
        unsafe { link_state(self.0) & 2 != 0 }
    }
    pub fn placed(&self) -> bool {
        unsafe { link_state(self.0) & 4 != 0 }
    }
    pub fn pending(&self) -> usize {
        unsafe { link_pending(self.0) }
    }
    pub fn rtt(&self) -> u32 {
        unsafe { link_rtt(self.0) }
    }
    pub fn server_now(&self, now: u64) -> u64 {
        unsafe { link_server_now(self.0, now) }
    }
    /// Débit que le jeu s'impose, par limite et dans l'ordre de `ClientLink::Class` : ms entre deux messages, et messages d'affilée.
    pub fn rates() -> [(u32, u32); 12] {
        std::array::from_fn(|c| {
            let (mut every, mut burst) = (0, 0);
            unsafe { link_rate(c as u8, &mut every, &mut burst) };
            (every, burst)
        })
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::panic)]
mod tests {
    use super::*;
    use aelyra_realm::rules::Rules;

    fn told(l: &mut Link) -> (Vec<ClientUp>, Vec<Event>) {
        (std::iter::from_fn(|| l.out()).map(|b| ClientUp::decode(&b).unwrap()).collect(), std::iter::from_fn(|| l.event()).collect())
    }
    fn hear(l: &mut Link, now: u64, msg: ClientDown) {
        l.receive(now, &msg.encode().unwrap());
    }

    /// Si l'équipe resserre une limite, le jeu doit ralentir aussi : sinon ses joueurs passeraient pour des robots.
    #[test]
    fn le_jeu_parle_moins_vite_que_la_limite_du_royaume() {
        let rules = Rules::read(&std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")).unwrap();
        let l = &rules.limits;
        for (i, (limit, (every, burst))) in
            [l.act, l.ask, l.say, l.trade, l.party, l.enter, l.join, l.report, l.ping, l.name, l.create, l.voice].iter().zip(Link::rates()).enumerate()
        {
            assert!(every as f64 * limit.per_s >= 1050.0 && burst as f64 <= limit.burst, "limite {i} : {every} ms et {burst} d’affilée pour {limit:?}");
        }
        assert!(rules.in_flight >= 16 && rules.times.silence >= 45_000, "le jeu garde 16 demandes et se tait jusqu’à 10 s");
    }

    #[test]
    fn tout_ce_que_dit_le_lien_se_lit_en_rust() {
        let mut l = Link::new(&[5; 16]);
        l.open(1000);
        assert_eq!(told(&mut l), (vec![], vec![Event::Passport]));
        l.passport(1000, b"passeport", 0);
        assert!(l.dial(1000) && !l.dial(1000));
        l.connected(1000);
        assert_eq!(told(&mut l).0, [ClientUp::Hello { contract: CONTRACT, passport: b"passeport".to_vec() }]);
        hear(&mut l, 1000, ClientDown::Welcome { server_ms: 90_000_000, opened_ms: 1 });
        assert_eq!(told(&mut l), (vec![ClientUp::Ping { t: 1000 }], vec![Event::Online]));
        assert!(l.up() && !l.playing() && l.server_now(1500) == 90_000_500);
        l.enter(1000, "c:a");
        assert_eq!(told(&mut l).0, [ClientUp::Enter { who: "c:a".into() }]);
        hear(&mut l, 1000, ClientDown::Playing { who: "c:a".into(), name: "Éole".into() });
        let seat = ClientDown::Seat { region: "orea".into(), layer: 3, address: "::1".into(), port: 7200, ticket: [1; 16], key: [2; 32], lives_ms: 500 };
        hear(&mut l, 1000, seat);
        let seat = Event::Seat { n: 1, until: 1500, region: "orea".into(), layer: 3, address: "::1".into(), port: 7200, ticket: [1; 16], key: [2; 32] };
        assert_eq!(told(&mut l).1, [Event::Playing { who: "c:a".into(), name: "Éole".into() }, seat]);
        l.game_up(1000, 1);
        assert!(l.playing() && l.placed());

        let args = vec![Value::from("lait"), Value::Map(vec![("prix".into(), Value::from(-3))])];
        let key = l.act(1000, "market.buy", &args).unwrap();
        let n = l.ask(1000, "bank", &[]).unwrap();
        assert!(l.say(1000, Channel::Whisper, "Nom", "Ça va ?") && l.party(1000, PartyAct::Kick, "c:b") && l.join(1000) && l.pending() == 2);
        let sent = told(&mut l).0;
        assert!(
            sent.contains(&ClientUp::Act { key: key.clone(), command: "market.buy".into(), args })
                && sent.contains(&ClientUp::Ask { n, view: "bank".into(), args: vec![] })
        );
        assert!(sent.contains(&ClientUp::Say { channel: Channel::Whisper, to: "Nom".into(), text: "Ça va ?".into() }));
        assert!(sent.contains(&ClientUp::Party { act: PartyAct::Kick, who: "c:b".into() }) && sent.contains(&ClientUp::Join) && sent.len() == 5);

        let member = Member { who: "c:b".into(), name: "B".into(), online: true, region: "orea".into(), layer: 1 };
        let long = "é".repeat(480);
        hear(&mut l, 1100, ClientDown::Done { key: key.clone(), ok: true, result: Value::from(7), why: "ok".into() });
        hear(&mut l, 1100, ClientDown::Answer { n, ok: false, result: Value::Null, why: "non".into() });
        hear(&mut l, 1100, ClientDown::Heard { channel: Channel::Guild, who: "c:b".into(), name: "B".into(), to: "".into(), text: long.clone(), at_ms: 9 });
        hear(&mut l, 1100, ClientDown::Party { leader: "c:b".into(), members: vec![member.clone()] });
        hear(&mut l, 1100, ClientDown::Invited { who: "c:b".into(), name: "B".into() });
        hear(&mut l, 1100, ClientDown::Notice { kind: Tone::Warning, text: "Attention".into() });
        hear(&mut l, 1100, ClientDown::News { kind: "sold".into(), value: Value::from(12) });
        hear(&mut l, 1100, ClientDown::Refused { what: "say".into(), why: "Doucement".into() });
        hear(&mut l, 1100, ClientDown::Placed { region: "orea".into(), layer: 3 });
        hear(&mut l, 1100, ClientDown::Wait { why: Delay::Full, place: 4 });
        l.voice(1100, b"permis");
        assert_eq!(l.out().and_then(|b| ClientUp::decode(&b).ok()), Some(ClientUp::Voice { permit: b"permis".to_vec() }));
        hear(&mut l, 1100, ClientDown::Voiceless { why: VoiceOff::Off });
        hear(&mut l, 1100, ClientDown::Voice { seat: u32::MAX, key: [7; 32], address: "voix.test".into(), port: 7300 });
        hear(&mut l, 1100, ClientDown::Closed { why: End::Elsewhere, text: "ailleurs".into() });
        let why = |s: &str| s.to_owned();
        let all = [
            Event::Done { key, command: why("market.buy"), sure: true, ok: true, result: Value::from(7), why: why("ok") },
            Event::Answer { n, view: why("bank"), sure: true, ok: false, result: Value::Null, why: why("non") },
            Event::Heard { channel: Channel::Guild, who: why("c:b"), name: why("B"), to: why(""), text: long, at_ms: 9 },
            Event::Party { leader: why("c:b"), members: vec![member] },
            Event::Invited { who: why("c:b"), name: why("B") },
            Event::Notice { tone: Tone::Warning, text: why("Attention") },
            Event::News { kind: why("sold"), value: Value::from(12) },
            Event::Refused { what: why("say"), why: why("Doucement") },
            Event::Placed { region: why("orea"), layer: 3 },
            Event::Wait { why: Delay::Full, place: 4 },
            Event::Voiceless { why: VoiceOff::Off },
            Event::Voice { seat: u32::MAX, key: [7; 32], address: why("voix.test"), port: 7300 },
            Event::Voiceless { why: VoiceOff::Away },
            Event::Lobby { why: why("ailleurs") },
            Event::Ended { end: End::Elsewhere, why: why("ailleurs") },
        ];
        assert_eq!(told(&mut l).1, all);
        assert!(l.cut());
        l.disconnected(1200);
        assert!(!l.up() && told(&mut l).1.is_empty() && !l.dial(900_000));
    }
}
