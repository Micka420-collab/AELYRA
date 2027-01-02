// Produit par `python -m server.contract` à partir de server/contract.json. Ne pas modifier à la main.
use crate::*;

pub const VERSION: u32 = 1;
/// Empreinte du contrat : deux programmes qui ne parlent pas la même version se le disent d’emblée.
pub const CONTRACT: u64 = 0x001926ce43e91166;
pub const SERVICE_MESSAGE: usize = 8388608;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Role { Zone, Ledger }
impl Role {
    pub const ALL: [Self; 2] = [Self::Zone, Self::Ledger];
    pub fn name(self) -> &'static str { ["zone", "ledger"][self as usize] }
}
impl Wire for Role {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Channel { Near, Zone, Party, Guild, Trade, Whisper }
impl Channel {
    pub const ALL: [Self; 6] = [Self::Near, Self::Zone, Self::Party, Self::Guild, Self::Trade, Self::Whisper];
    pub fn name(self) -> &'static str { ["near", "zone", "party", "guild", "trade", "whisper"][self as usize] }
}
impl Wire for Channel {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum PartyAct { Invite, Accept, Decline, Leave, Kick, Lead }
impl PartyAct {
    pub const ALL: [Self; 6] = [Self::Invite, Self::Accept, Self::Decline, Self::Leave, Self::Kick, Self::Lead];
    pub fn name(self) -> &'static str { ["invite", "accept", "decline", "leave", "kick", "lead"][self as usize] }
}
impl Wire for PartyAct {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Delay { Waking, Full, Opening, Outside }
impl Delay {
    pub const ALL: [Self; 4] = [Self::Waking, Self::Full, Self::Opening, Self::Outside];
    pub fn name(self) -> &'static str { ["waking", "full", "opening", "outside"][self as usize] }
}
impl Wire for Delay {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum End { Contract, Passport, Elsewhere, Flood, Silent, Closing, Malformed, Bye, Expelled }
impl End {
    pub const ALL: [Self; 9] = [Self::Contract, Self::Passport, Self::Elsewhere, Self::Flood, Self::Silent, Self::Closing, Self::Malformed, Self::Bye, Self::Expelled];
    pub fn name(self) -> &'static str { ["contract", "passport", "elsewhere", "flood", "silent", "closing", "malformed", "bye", "expelled"][self as usize] }
}
impl Wire for End {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Stage { Expected, Held, Parked, Owing }
impl Stage {
    pub const ALL: [Self; 4] = [Self::Expected, Self::Held, Self::Parked, Self::Owing];
    pub fn name(self) -> &'static str { ["expected", "held", "parked", "owing"][self as usize] }
}
impl Wire for Stage {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Exit { Asked, Lost, Quit }
impl Exit {
    pub const ALL: [Self; 3] = [Self::Asked, Self::Lost, Self::Quit];
    pub fn name(self) -> &'static str { ["asked", "lost", "quit"][self as usize] }
}
impl Wire for Exit {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Tone { Info, Travel, Party, Event, Warning }
impl Tone {
    pub const ALL: [Self; 5] = [Self::Info, Self::Travel, Self::Party, Self::Event, Self::Warning];
    pub fn name(self) -> &'static str { ["info", "travel", "party", "event", "warning"][self as usize] }
}
impl Wire for Tone {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Blame { Insult, Spam, Cheat, Name, Other }
impl Blame {
    pub const ALL: [Self; 5] = [Self::Insult, Self::Spam, Self::Cheat, Self::Name, Self::Other];
    pub fn name(self) -> &'static str { ["insult", "spam", "cheat", "name", "other"][self as usize] }
}
impl Wire for Blame {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct Member { pub who: String, pub name: String, pub online: bool, pub region: String, pub layer: u16 }
impl Wire for Member {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        put_str(o, &self.who, 24)?;
        put_str(o, &self.name, 40)?;
        self.online.put(o)?;
        put_str(o, &self.region, 24)?;
        self.layer.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            who: r.str(24)?,
            name: r.str(40)?,
            online: bool::get(r)?,
            region: r.str(24)?,
            layer: u16::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct Bonds { pub party: u64, pub leads: bool, pub guild: String, pub party_open_ms: u64, pub guild_open_ms: u64 }
impl Wire for Bonds {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.party.put(o)?;
        self.leads.put(o)?;
        put_str(o, &self.guild, 24)?;
        self.party_open_ms.put(o)?;
        self.guild_open_ms.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            party: u64::get(r)?,
            leads: bool::get(r)?,
            guild: r.str(24)?,
            party_open_ms: u64::get(r)?,
            guild_open_ms: u64::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Default)]
pub struct Hero { pub name: String, pub body: String, pub school: String, pub voie: String, pub look: Vec<u8>, pub level: u16, pub seen: Value }
impl Wire for Hero {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        put_str(o, &self.name, 40)?;
        put_str(o, &self.body, 16)?;
        put_str(o, &self.school, 16)?;
        put_str(o, &self.voie, 16)?;
        put_bytes(o, &self.look, 64)?;
        self.level.put(o)?;
        self.seen.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            name: r.str(40)?,
            body: r.str(16)?,
            school: r.str(16)?,
            voie: r.str(16)?,
            look: r.bytes(64)?,
            level: u16::get(r)?,
            seen: Value::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct Dossier { pub epoch: u64, pub rev: u32, pub state: Vec<u8> }
impl Wire for Dossier {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.epoch.put(o)?;
        self.rev.put(o)?;
        put_bytes(o, &self.state, 16384)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            epoch: u64::get(r)?,
            rev: u32::get(r)?,
            state: r.bytes(16384)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct SceneRow { pub scene: u64, pub region: String, pub layer: u16, pub map: String, pub run: String, pub open: bool, pub deed: [u8; 16] }
impl Wire for SceneRow {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.scene.put(o)?;
        put_str(o, &self.region, 24)?;
        self.layer.put(o)?;
        put_str(o, &self.map, 32)?;
        put_str(o, &self.run, 24)?;
        self.open.put(o)?;
        o.extend_from_slice(&self.deed);
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            scene: u64::get(r)?,
            region: r.str(24)?,
            layer: u16::get(r)?,
            map: r.str(32)?,
            run: r.str(24)?,
            open: bool::get(r)?,
            deed: r.raw()?,
        })
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct PersonRow { pub who: String, pub owner: [u8; 16], pub hero: Hero, pub epoch: u64, pub scene: u64, pub deed: [u8; 16], pub stage: Stage, pub zone: String, pub ties: Bonds, pub dossier: Dossier }
impl Wire for PersonRow {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        put_str(o, &self.who, 24)?;
        o.extend_from_slice(&self.owner);
        self.hero.put(o)?;
        self.epoch.put(o)?;
        self.scene.put(o)?;
        o.extend_from_slice(&self.deed);
        self.stage.put(o)?;
        put_str(o, &self.zone, 32)?;
        self.ties.put(o)?;
        self.dossier.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            who: r.str(24)?,
            owner: r.raw()?,
            hero: Hero::get(r)?,
            epoch: u64::get(r)?,
            scene: u64::get(r)?,
            deed: r.raw()?,
            stage: Stage::get(r)?,
            zone: r.str(32)?,
            ties: Bonds::get(r)?,
            dossier: Dossier::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct Pace { pub lease: u32, pub silence: u32, pub linger: u32, pub linger_fight: u32, pub parked: u32, pub leave: u32 }
impl Wire for Pace {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.lease.put(o)?;
        self.silence.put(o)?;
        self.linger.put(o)?;
        self.linger_fight.put(o)?;
        self.parked.put(o)?;
        self.leave.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            lease: u32::get(r)?,
            silence: u32::get(r)?,
            linger: u32::get(r)?,
            linger_fight: u32::get(r)?,
            parked: u32::get(r)?,
            leave: u32::get(r)?,
        })
    }
}

/// Poignée de main d'un service, dans les deux sens, avant tout autre message. `passport` ne voyage pas seul : c'est ce que contient le champ du même nom, signé par le service des comptes. Il dit quel compte joue, jamais quel personnage.
#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage
#[derive(Clone, Debug, PartialEq)]
pub enum Gate {
    Challenge { nonce: [u8; 32] },
    Proof { role: Role, id: String, nonce: [u8; 32], mac: [u8; 32] },
    Accept { mac: [u8; 32] },
    Passport { account: String, expires_ms: u64, signature: [u8; 64] },
}
impl Gate {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Challenge { .. } => "challenge",
            Self::Proof { .. } => "proof",
            Self::Accept { .. } => "accept",
            Self::Passport { .. } => "passport",
        }
    }
}
impl Wire for Gate {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Challenge { nonce } => {
                o.push(0);
                o.extend_from_slice(nonce);
            }
            Self::Proof { role, id, nonce, mac } => {
                o.push(1);
                role.put(o)?;
                put_str(o, id, 24)?;
                o.extend_from_slice(nonce);
                o.extend_from_slice(mac);
            }
            Self::Accept { mac } => {
                o.push(2);
                o.extend_from_slice(mac);
            }
            Self::Passport { account, expires_ms, signature } => {
                o.push(3);
                put_str(o, account, 64)?;
                expires_ms.put(o)?;
                o.extend_from_slice(signature);
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Challenge { nonce: r.raw()? },
            1 => Self::Proof { role: Role::get(r)?, id: r.str(24)?, nonce: r.raw()?, mac: r.raw()? },
            2 => Self::Accept { mac: r.raw()? },
            3 => Self::Passport { account: r.str(64)?, expires_ms: u64::get(r)?, signature: r.raw()? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du jeu vers le Royaume, par la WebSocket chiffrée. `hello`, redit pendant la partie avec un passeport neuf du même compte, prolonge la connexion. Avant `enter`, seules comptent les demandes `heroes` et `hero.*`, qui parlent des personnages du compte.
#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage
#[derive(Clone, Debug, PartialEq)]
pub enum ClientUp {
    Hello { contract: u64, passport: Vec<u8> },
    Enter { who: String },
    Join,
    Leave,
    Act { key: String, command: String, args: Vec<Value> },
    Ask { n: u32, view: String, args: Vec<Value> },
    Say { channel: Channel, to: String, text: String },
    Party { act: PartyAct, who: String },
    Report { who: String, blame: Blame, text: String },
    Ping { t: u32 },
}
impl ClientUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Hello { .. } => "hello",
            Self::Enter { .. } => "enter",
            Self::Join => "join",
            Self::Leave => "leave",
            Self::Act { .. } => "act",
            Self::Ask { .. } => "ask",
            Self::Say { .. } => "say",
            Self::Party { .. } => "party",
            Self::Report { .. } => "report",
            Self::Ping { .. } => "ping",
        }
    }
}
impl Wire for ClientUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Hello { contract, passport } => {
                o.push(0);
                contract.put(o)?;
                put_bytes(o, passport, 512)?;
            }
            Self::Enter { who } => {
                o.push(1);
                put_str(o, who, 24)?;
            }
            Self::Join => o.push(2),
            Self::Leave => o.push(3),
            Self::Act { key, command, args } => {
                o.push(4);
                put_str(o, key, 40)?;
                put_str(o, command, 32)?;
                put_len(o, args.len(), 8)?; for x in args { x.put(o)?; }
            }
            Self::Ask { n, view, args } => {
                o.push(5);
                n.put(o)?;
                put_str(o, view, 32)?;
                put_len(o, args.len(), 4)?; for x in args { x.put(o)?; }
            }
            Self::Say { channel, to, text } => {
                o.push(6);
                channel.put(o)?;
                put_str(o, to, 40)?;
                put_str(o, text, 960)?;
            }
            Self::Party { act, who } => {
                o.push(7);
                act.put(o)?;
                put_str(o, who, 40)?;
            }
            Self::Report { who, blame, text } => {
                o.push(8);
                put_str(o, who, 24)?;
                blame.put(o)?;
                put_str(o, text, 400)?;
            }
            Self::Ping { t } => {
                o.push(9);
                t.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Hello { contract: u64::get(r)?, passport: r.bytes(512)? },
            1 => Self::Enter { who: r.str(24)? },
            2 => Self::Join,
            3 => Self::Leave,
            4 => Self::Act { key: r.str(40)?, command: r.str(32)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            5 => Self::Ask { n: u32::get(r)?, view: r.str(32)?, args: { let n = r.len(4)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            6 => Self::Say { channel: Channel::get(r)?, to: r.str(40)?, text: r.str(960)? },
            7 => Self::Party { act: PartyAct::get(r)?, who: r.str(40)? },
            8 => Self::Report { who: r.str(24)?, blame: Blame::get(r)?, text: r.str(400)? },
            9 => Self::Ping { t: u32::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du Royaume vers le jeu. Une demande n'a que deux issues sûres : `done`, qui est définitif, et rien d'autre. `again`, ou une connexion perdue, veut dire « peut-être faite » : renvoyer la même clé après `wait_ms`, elle ne comptera qu'une fois. Un jeu garde au plus 16 demandes sans réponse. `playing` : ce personnage est choisi, sa place arrive. `news` : quelque chose vient de changer pour cette personne ou pour tout le monde, d'après le grand livre ; `value` est la page à jour, ou de quoi la redemander. Il peut se perdre avec la connexion : au retour, le jeu relit ses pages.
#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage
#[derive(Clone, Debug, PartialEq)]
pub enum ClientDown {
    Welcome { server_ms: u64, opened_ms: u64 },
    Playing { who: String, name: String },
    Seat { region: String, layer: u16, address: String, port: u16, ticket: [u8; 16], key: [u8; 32], lives_ms: u32 },
    Wait { why: Delay, place: u32 },
    Placed { region: String, layer: u16 },
    Done { key: String, ok: bool, result: Value, why: String },
    Again { key: String, wait_ms: u32 },
    Answer { n: u32, ok: bool, result: Value, why: String },
    Heard { channel: Channel, who: String, name: String, to: String, text: String, at_ms: u64 },
    Party { leader: String, members: Vec<Member> },
    Invited { who: String, name: String },
    Notice { kind: Tone, text: String },
    News { kind: String, value: Value },
    Refused { what: String, why: String },
    Pong { t: u32, server_ms: u64 },
    Closed { why: End, text: String },
}
impl ClientDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Welcome { .. } => "welcome",
            Self::Playing { .. } => "playing",
            Self::Seat { .. } => "seat",
            Self::Wait { .. } => "wait",
            Self::Placed { .. } => "placed",
            Self::Done { .. } => "done",
            Self::Again { .. } => "again",
            Self::Answer { .. } => "answer",
            Self::Heard { .. } => "heard",
            Self::Party { .. } => "party",
            Self::Invited { .. } => "invited",
            Self::Notice { .. } => "notice",
            Self::News { .. } => "news",
            Self::Refused { .. } => "refused",
            Self::Pong { .. } => "pong",
            Self::Closed { .. } => "closed",
        }
    }
}
impl Wire for ClientDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Welcome { server_ms, opened_ms } => {
                o.push(0);
                server_ms.put(o)?;
                opened_ms.put(o)?;
            }
            Self::Playing { who, name } => {
                o.push(1);
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
            }
            Self::Seat { region, layer, address, port, ticket, key, lives_ms } => {
                o.push(2);
                put_str(o, region, 24)?;
                layer.put(o)?;
                put_str(o, address, 64)?;
                port.put(o)?;
                o.extend_from_slice(ticket);
                o.extend_from_slice(key);
                lives_ms.put(o)?;
            }
            Self::Wait { why, place } => {
                o.push(3);
                why.put(o)?;
                place.put(o)?;
            }
            Self::Placed { region, layer } => {
                o.push(4);
                put_str(o, region, 24)?;
                layer.put(o)?;
            }
            Self::Done { key, ok, result, why } => {
                o.push(5);
                put_str(o, key, 40)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Again { key, wait_ms } => {
                o.push(6);
                put_str(o, key, 40)?;
                wait_ms.put(o)?;
            }
            Self::Answer { n, ok, result, why } => {
                o.push(7);
                n.put(o)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Heard { channel, who, name, to, text, at_ms } => {
                o.push(8);
                channel.put(o)?;
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
                put_str(o, to, 40)?;
                put_str(o, text, 960)?;
                at_ms.put(o)?;
            }
            Self::Party { leader, members } => {
                o.push(9);
                put_str(o, leader, 24)?;
                put_len(o, members.len(), 8)?; for x in members { x.put(o)?; }
            }
            Self::Invited { who, name } => {
                o.push(10);
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
            }
            Self::Notice { kind, text } => {
                o.push(11);
                kind.put(o)?;
                put_str(o, text, 400)?;
            }
            Self::News { kind, value } => {
                o.push(12);
                put_str(o, kind, 24)?;
                value.put(o)?;
            }
            Self::Refused { what, why } => {
                o.push(13);
                put_str(o, what, 24)?;
                put_str(o, why, 240)?;
            }
            Self::Pong { t, server_ms } => {
                o.push(14);
                t.put(o)?;
                server_ms.put(o)?;
            }
            Self::Closed { why, text } => {
                o.push(15);
                why.put(o)?;
                put_str(o, text, 240)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Welcome { server_ms: u64::get(r)?, opened_ms: u64::get(r)? },
            1 => Self::Playing { who: r.str(24)?, name: r.str(40)? },
            2 => Self::Seat { region: r.str(24)?, layer: u16::get(r)?, address: r.str(64)?, port: u16::get(r)?, ticket: r.raw()?, key: r.raw()?, lives_ms: u32::get(r)? },
            3 => Self::Wait { why: Delay::get(r)?, place: u32::get(r)? },
            4 => Self::Placed { region: r.str(24)?, layer: u16::get(r)? },
            5 => Self::Done { key: r.str(40)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            6 => Self::Again { key: r.str(40)?, wait_ms: u32::get(r)? },
            7 => Self::Answer { n: u32::get(r)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            8 => Self::Heard { channel: Channel::get(r)?, who: r.str(24)?, name: r.str(40)?, to: r.str(40)?, text: r.str(960)?, at_ms: u64::get(r)? },
            9 => Self::Party { leader: r.str(24)?, members: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Member::get(r)?); } v } },
            10 => Self::Invited { who: r.str(24)?, name: r.str(40)? },
            11 => Self::Notice { kind: Tone::get(r)?, text: r.str(400)? },
            12 => Self::News { kind: r.str(24)?, value: Value::get(r)? },
            13 => Self::Refused { what: r.str(24)?, why: r.str(240)? },
            14 => Self::Pong { t: u32::get(r)?, server_ms: u64::get(r)? },
            15 => Self::Closed { why: End::get(r)?, text: r.str(240)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// D'un serveur de zone vers le Royaume. `here` ouvre la présentation : `people` annonce combien de lignes suivent, en autant de messages `people` qu'il en faut ; le Royaume ne croit rien avant la dernière. `past` : naissances des serveurs qui ont tenu le même verrou que celui-ci, mortes à coup sûr. `deed` : le titre reçu avec la scène ou la place, rendu tel quel ; sans titre valable, une ligne ne vaut rien. Un corps à qui l'on dit `expect` ou `drop` finit toujours par un `gone`. `owing` : plus de corps, seulement des faits à faire enregistrer.
#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage
#[derive(Clone, Debug, PartialEq)]
pub enum ZoneUp {
    Here { contract: u64, boot: u64, past: Vec<u64>, address: String, port: u16, slots: u8, regions: Vec<String>, scenes: Vec<SceneRow>, people: u32 },
    People { rows: Vec<PersonRow> },
    Opened { scene: u64 },
    Closed { scene: u64 },
    Ready { who: String, epoch: u64 },
    Arrived { who: String, epoch: u64 },
    Door { who: String, epoch: u64, door: String },
    Gone { who: String, epoch: u64, exit: Exit, dossier: Dossier },
    Stays { who: String, epoch: u64, why: String },
    Keep { who: String, dossier: Dossier },
    Fact { n: u64, id: String, who: String, epoch: u64, kind: String, args: Vec<Value> },
    Ears { n: u32, who: Vec<String> },
    Stop,
    Beat { n: u32, tick_p95_us: u32, players: u16 },
    Signal { who: String, kind: String, score: f32, detail: String },
}
impl ZoneUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Here { .. } => "here",
            Self::People { .. } => "people",
            Self::Opened { .. } => "opened",
            Self::Closed { .. } => "closed",
            Self::Ready { .. } => "ready",
            Self::Arrived { .. } => "arrived",
            Self::Door { .. } => "door",
            Self::Gone { .. } => "gone",
            Self::Stays { .. } => "stays",
            Self::Keep { .. } => "keep",
            Self::Fact { .. } => "fact",
            Self::Ears { .. } => "ears",
            Self::Stop => "stop",
            Self::Beat { .. } => "beat",
            Self::Signal { .. } => "signal",
        }
    }
}
impl Wire for ZoneUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Here { contract, boot, past, address, port, slots, regions, scenes, people } => {
                o.push(0);
                contract.put(o)?;
                boot.put(o)?;
                put_len(o, past.len(), 16)?; for x in past { x.put(o)?; }
                put_str(o, address, 64)?;
                port.put(o)?;
                slots.put(o)?;
                put_len(o, regions.len(), 32)?; for x in regions { put_str(o, x, 24)?; }
                put_len(o, scenes.len(), 64)?; for x in scenes { x.put(o)?; }
                people.put(o)?;
            }
            Self::People { rows } => {
                o.push(1);
                put_len(o, rows.len(), 256)?; for x in rows { x.put(o)?; }
            }
            Self::Opened { scene } => {
                o.push(2);
                scene.put(o)?;
            }
            Self::Closed { scene } => {
                o.push(3);
                scene.put(o)?;
            }
            Self::Ready { who, epoch } => {
                o.push(4);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Arrived { who, epoch } => {
                o.push(5);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Door { who, epoch, door } => {
                o.push(6);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, door, 32)?;
            }
            Self::Gone { who, epoch, exit, dossier } => {
                o.push(7);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                exit.put(o)?;
                dossier.put(o)?;
            }
            Self::Stays { who, epoch, why } => {
                o.push(8);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Keep { who, dossier } => {
                o.push(9);
                put_str(o, who, 24)?;
                dossier.put(o)?;
            }
            Self::Fact { n, id, who, epoch, kind, args } => {
                o.push(10);
                n.put(o)?;
                put_str(o, id, 64)?;
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, kind, 24)?;
                put_len(o, args.len(), 8)?; for x in args { x.put(o)?; }
            }
            Self::Ears { n, who } => {
                o.push(11);
                n.put(o)?;
                put_len(o, who.len(), 128)?; for x in who { put_str(o, x, 24)?; }
            }
            Self::Stop => o.push(12),
            Self::Beat { n, tick_p95_us, players } => {
                o.push(13);
                n.put(o)?;
                tick_p95_us.put(o)?;
                players.put(o)?;
            }
            Self::Signal { who, kind, score, detail } => {
                o.push(14);
                put_str(o, who, 24)?;
                put_str(o, kind, 24)?;
                score.put(o)?;
                put_str(o, detail, 240)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Here { contract: u64::get(r)?, boot: u64::get(r)?, past: { let n = r.len(16)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(u64::get(r)?); } v }, address: r.str(64)?, port: u16::get(r)?, slots: u8::get(r)?, regions: { let n = r.len(32)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v }, scenes: { let n = r.len(64)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(SceneRow::get(r)?); } v }, people: u32::get(r)? },
            1 => Self::People { rows: { let n = r.len(256)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(PersonRow::get(r)?); } v } },
            2 => Self::Opened { scene: u64::get(r)? },
            3 => Self::Closed { scene: u64::get(r)? },
            4 => Self::Ready { who: r.str(24)?, epoch: u64::get(r)? },
            5 => Self::Arrived { who: r.str(24)?, epoch: u64::get(r)? },
            6 => Self::Door { who: r.str(24)?, epoch: u64::get(r)?, door: r.str(32)? },
            7 => Self::Gone { who: r.str(24)?, epoch: u64::get(r)?, exit: Exit::get(r)?, dossier: Dossier::get(r)? },
            8 => Self::Stays { who: r.str(24)?, epoch: u64::get(r)?, why: r.str(240)? },
            9 => Self::Keep { who: r.str(24)?, dossier: Dossier::get(r)? },
            10 => Self::Fact { n: u64::get(r)?, id: r.str(64)?, who: r.str(24)?, epoch: u64::get(r)?, kind: r.str(24)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            11 => Self::Ears { n: u32::get(r)?, who: { let n = r.len(128)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v } },
            12 => Self::Stop,
            13 => Self::Beat { n: u32::get(r)?, tick_p95_us: u32::get(r)?, players: u16::get(r)? },
            14 => Self::Signal { who: r.str(24)?, kind: r.str(24)?, score: f32::get(r)?, detail: r.str(240)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du Royaume vers un serveur de zone. `pace` : les durées que la zone doit tenir, en millisecondes. Écrites aussi dans la zone, elles pourraient différer, et deux corps vivraient en même temps. `hero` : la fiche vient de changer ; la zone joue avec ce niveau et montre `seen` à ceux qui regardent. `world`, sujet « ledger » : naissance du grand livre ; quand elle change, il ne connaît plus personne, et la zone lui redit la fiche et le lieu de chacun. `away` : un autre serveur porte ce nom et vit peut-être encore ; rappeler plus tard. `dossier` : la dernière copie connue, datée par la place où elle fut écrite (`epoch`) et son rang (`rev`) ; entre deux copies, la plus grande date gagne. `owner` : le compte, sous une forme que seul le Royaume sait reconnaître.
#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage
#[derive(Clone, Debug, PartialEq)]
pub enum ZoneDown {
    Hello { contract: u64, server_ms: u64, opened_ms: u64, pace: Pace },
    Away { why: String },
    Open { scene: u64, region: String, layer: u16, seed: u64, map: String, run: String, deed: [u8; 16] },
    Close { scene: u64 },
    Expect { who: String, owner: [u8; 16], hero: Hero, epoch: u64, scene: u64, deed: [u8; 16], ticket: [u8; 16], key: [u8; 32], lives_ms: u32, door: String, ties: Bonds, dossier: Dossier },
    Hero { who: String, hero: Hero },
    Release { who: String, epoch: u64, now: bool },
    Drop { who: String, epoch: u64 },
    Forget { who: String, epoch: u64 },
    Refused { who: String, epoch: u64, door: String, why: String },
    Ties { who: String, ties: Bonds },
    Noted { n: u64, ok: bool, result: Value, why: String },
    Later { n: u64 },
    Listen { n: u32, who: String },
    World { topic: String, value: Value },
    Beat { n: u32, server_ms: u64 },
}
impl ZoneDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Hello { .. } => "hello",
            Self::Away { .. } => "away",
            Self::Open { .. } => "open",
            Self::Close { .. } => "close",
            Self::Expect { .. } => "expect",
            Self::Hero { .. } => "hero",
            Self::Release { .. } => "release",
            Self::Drop { .. } => "drop",
            Self::Forget { .. } => "forget",
            Self::Refused { .. } => "refused",
            Self::Ties { .. } => "ties",
            Self::Noted { .. } => "noted",
            Self::Later { .. } => "later",
            Self::Listen { .. } => "listen",
            Self::World { .. } => "world",
            Self::Beat { .. } => "beat",
        }
    }
}
impl Wire for ZoneDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Hello { contract, server_ms, opened_ms, pace } => {
                o.push(0);
                contract.put(o)?;
                server_ms.put(o)?;
                opened_ms.put(o)?;
                pace.put(o)?;
            }
            Self::Away { why } => {
                o.push(1);
                put_str(o, why, 240)?;
            }
            Self::Open { scene, region, layer, seed, map, run, deed } => {
                o.push(2);
                scene.put(o)?;
                put_str(o, region, 24)?;
                layer.put(o)?;
                seed.put(o)?;
                put_str(o, map, 32)?;
                put_str(o, run, 24)?;
                o.extend_from_slice(deed);
            }
            Self::Close { scene } => {
                o.push(3);
                scene.put(o)?;
            }
            Self::Expect { who, owner, hero, epoch, scene, deed, ticket, key, lives_ms, door, ties, dossier } => {
                o.push(4);
                put_str(o, who, 24)?;
                o.extend_from_slice(owner);
                hero.put(o)?;
                epoch.put(o)?;
                scene.put(o)?;
                o.extend_from_slice(deed);
                o.extend_from_slice(ticket);
                o.extend_from_slice(key);
                lives_ms.put(o)?;
                put_str(o, door, 32)?;
                ties.put(o)?;
                dossier.put(o)?;
            }
            Self::Hero { who, hero } => {
                o.push(5);
                put_str(o, who, 24)?;
                hero.put(o)?;
            }
            Self::Release { who, epoch, now } => {
                o.push(6);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                now.put(o)?;
            }
            Self::Drop { who, epoch } => {
                o.push(7);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Forget { who, epoch } => {
                o.push(8);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Refused { who, epoch, door, why } => {
                o.push(9);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, door, 32)?;
                put_str(o, why, 240)?;
            }
            Self::Ties { who, ties } => {
                o.push(10);
                put_str(o, who, 24)?;
                ties.put(o)?;
            }
            Self::Noted { n, ok, result, why } => {
                o.push(11);
                n.put(o)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Later { n } => {
                o.push(12);
                n.put(o)?;
            }
            Self::Listen { n, who } => {
                o.push(13);
                n.put(o)?;
                put_str(o, who, 24)?;
            }
            Self::World { topic, value } => {
                o.push(14);
                put_str(o, topic, 24)?;
                value.put(o)?;
            }
            Self::Beat { n, server_ms } => {
                o.push(15);
                n.put(o)?;
                server_ms.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Hello { contract: u64::get(r)?, server_ms: u64::get(r)?, opened_ms: u64::get(r)?, pace: Pace::get(r)? },
            1 => Self::Away { why: r.str(240)? },
            2 => Self::Open { scene: u64::get(r)?, region: r.str(24)?, layer: u16::get(r)?, seed: u64::get(r)?, map: r.str(32)?, run: r.str(24)?, deed: r.raw()? },
            3 => Self::Close { scene: u64::get(r)? },
            4 => Self::Expect { who: r.str(24)?, owner: r.raw()?, hero: Hero::get(r)?, epoch: u64::get(r)?, scene: u64::get(r)?, deed: r.raw()?, ticket: r.raw()?, key: r.raw()?, lives_ms: u32::get(r)?, door: r.str(32)?, ties: Bonds::get(r)?, dossier: Dossier::get(r)? },
            5 => Self::Hero { who: r.str(24)?, hero: Hero::get(r)? },
            6 => Self::Release { who: r.str(24)?, epoch: u64::get(r)?, now: bool::get(r)? },
            7 => Self::Drop { who: r.str(24)?, epoch: u64::get(r)? },
            8 => Self::Forget { who: r.str(24)?, epoch: u64::get(r)? },
            9 => Self::Refused { who: r.str(24)?, epoch: u64::get(r)?, door: r.str(32)?, why: r.str(240)? },
            10 => Self::Ties { who: r.str(24)?, ties: Bonds::get(r)? },
            11 => Self::Noted { n: u64::get(r)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            12 => Self::Later { n: u64::get(r)? },
            13 => Self::Listen { n: u32::get(r)?, who: r.str(24)? },
            14 => Self::World { topic: r.str(24)?, value: Value::get(r)? },
            15 => Self::Beat { n: u32::get(r)?, server_ms: u64::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du grand livre vers le Royaume. `past` : naissances des livres qui ont tenu le même verrou que celui-ci, morts à coup sûr. `beat` : réponse à chaque `clock`. `hero` : la fiche d'un personnage, à sa demande ou quand elle change ; le livre seul décide du niveau (`level`) et de ce que les autres voient (`seen` : plaques, titre, tenue gagnée, guilde, ancienneté) ; `erased` : ce personnage n'existe plus. `join` : la règle vient de mettre ces deux personnes dans le même groupe ; le Royaume, qui tient les groupes, le fait ou redit le vrai. `tell` et `cry` : une nouvelle, pour une personne ou pour tout le monde.
#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage
#[derive(Clone, Debug, PartialEq)]
pub enum LedgerUp {
    Here { contract: u64, boot: u64, past: Vec<u64> },
    Beat,
    Did { n: u64, ok: bool, result: Value, why: String },
    Hero { who: String, account: String, hero: Hero },
    Erased { who: String },
    Ties { who: String, guild: String, party_open_ms: u64, guild_open_ms: u64 },
    Shut { who: String, muted: Vec<String>, blocked: Vec<String> },
    Run { run: String, dungeon: String, members: Vec<String>, fresh: bool },
    Over { run: String },
    World { topic: String, value: Value },
    Join { who: String, with: String },
    Tell { who: String, kind: String, value: Value },
    Cry { kind: String, value: Value },
    Alarm { text: String },
}
impl LedgerUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Here { .. } => "here",
            Self::Beat => "beat",
            Self::Did { .. } => "did",
            Self::Hero { .. } => "hero",
            Self::Erased { .. } => "erased",
            Self::Ties { .. } => "ties",
            Self::Shut { .. } => "shut",
            Self::Run { .. } => "run",
            Self::Over { .. } => "over",
            Self::World { .. } => "world",
            Self::Join { .. } => "join",
            Self::Tell { .. } => "tell",
            Self::Cry { .. } => "cry",
            Self::Alarm { .. } => "alarm",
        }
    }
}
impl Wire for LedgerUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Here { contract, boot, past } => {
                o.push(0);
                contract.put(o)?;
                boot.put(o)?;
                put_len(o, past.len(), 16)?; for x in past { x.put(o)?; }
            }
            Self::Beat => o.push(1),
            Self::Did { n, ok, result, why } => {
                o.push(2);
                n.put(o)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Hero { who, account, hero } => {
                o.push(3);
                put_str(o, who, 24)?;
                put_str(o, account, 64)?;
                hero.put(o)?;
            }
            Self::Erased { who } => {
                o.push(4);
                put_str(o, who, 24)?;
            }
            Self::Ties { who, guild, party_open_ms, guild_open_ms } => {
                o.push(5);
                put_str(o, who, 24)?;
                put_str(o, guild, 24)?;
                party_open_ms.put(o)?;
                guild_open_ms.put(o)?;
            }
            Self::Shut { who, muted, blocked } => {
                o.push(6);
                put_str(o, who, 24)?;
                put_len(o, muted.len(), 500)?; for x in muted { put_str(o, x, 24)?; }
                put_len(o, blocked.len(), 500)?; for x in blocked { put_str(o, x, 24)?; }
            }
            Self::Run { run, dungeon, members, fresh } => {
                o.push(7);
                put_str(o, run, 24)?;
                put_str(o, dungeon, 32)?;
                put_len(o, members.len(), 8)?; for x in members { put_str(o, x, 24)?; }
                fresh.put(o)?;
            }
            Self::Over { run } => {
                o.push(8);
                put_str(o, run, 24)?;
            }
            Self::World { topic, value } => {
                o.push(9);
                put_str(o, topic, 24)?;
                value.put(o)?;
            }
            Self::Join { who, with } => {
                o.push(10);
                put_str(o, who, 24)?;
                put_str(o, with, 24)?;
            }
            Self::Tell { who, kind, value } => {
                o.push(11);
                put_str(o, who, 24)?;
                put_str(o, kind, 24)?;
                value.put(o)?;
            }
            Self::Cry { kind, value } => {
                o.push(12);
                put_str(o, kind, 24)?;
                value.put(o)?;
            }
            Self::Alarm { text } => {
                o.push(13);
                put_str(o, text, 400)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Here { contract: u64::get(r)?, boot: u64::get(r)?, past: { let n = r.len(16)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(u64::get(r)?); } v } },
            1 => Self::Beat,
            2 => Self::Did { n: u64::get(r)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            3 => Self::Hero { who: r.str(24)?, account: r.str(64)?, hero: Hero::get(r)? },
            4 => Self::Erased { who: r.str(24)? },
            5 => Self::Ties { who: r.str(24)?, guild: r.str(24)?, party_open_ms: u64::get(r)?, guild_open_ms: u64::get(r)? },
            6 => Self::Shut { who: r.str(24)?, muted: { let n = r.len(500)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v }, blocked: { let n = r.len(500)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v } },
            7 => Self::Run { run: r.str(24)?, dungeon: r.str(32)?, members: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v }, fresh: bool::get(r)? },
            8 => Self::Over { run: r.str(24)? },
            9 => Self::World { topic: r.str(24)?, value: Value::get(r)? },
            10 => Self::Join { who: r.str(24)?, with: r.str(24)? },
            11 => Self::Tell { who: r.str(24)?, kind: r.str(24)?, value: Value::get(r)? },
            12 => Self::Cry { kind: r.str(24)?, value: Value::get(r)? },
            13 => Self::Alarm { text: r.str(400)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du Royaume vers le grand livre. `birth` : numéro de naissance offert à un livre qui n'en a pas encore ; celui qui en a un garde le sien. `away` : un autre livre tient la banque ; rappeler plus tard. `who`, dans `act` et `ask` : un personnage, ou « @compte » pour les demandes `hero.*`. `recall` : la personne n'est pas dans le monde ; redire ce que cette demande a donné si elle a déjà été faite, sinon la refuser. Une clé refusée le reste : sa réponse ne change jamais. Un fait sur un personnage supprimé est refusé. `pick` : ce personnage est-il à ce compte ? Répondre `hero`, puis `did`. `known` : un personnage que le Royaume connaît, à reprendre s'il manque. `out` : cette personne vient de sortir du donjon par la porte ; une panne, elle, ne fait sortir personne. `order` : une décision de l'équipe, prise par la porte d'administration ; répondre `did`.
#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage
#[derive(Clone, Debug, PartialEq)]
pub enum LedgerDown {
    Hello { contract: u64, server_ms: u64, opened_ms: u64, birth: u64 },
    Away { why: String },
    Act { n: u64, who: String, key: String, command: String, args: Vec<Value>, recall: bool },
    Fact { n: u64, id: String, who: String, kind: String, args: Vec<Value> },
    Ask { n: u64, who: String, view: String, args: Vec<Value> },
    Pick { n: u64, account: String, who: String },
    Party { who: String, party: u64 },
    Known { who: String, account: String, hero: Hero },
    Online { who: String },
    Place { who: String, region: String, run: String, out: bool },
    Order { n: u64, command: String, args: Vec<Value> },
    Clock { server_ms: u64 },
}
impl LedgerDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Hello { .. } => "hello",
            Self::Away { .. } => "away",
            Self::Act { .. } => "act",
            Self::Fact { .. } => "fact",
            Self::Ask { .. } => "ask",
            Self::Pick { .. } => "pick",
            Self::Party { .. } => "party",
            Self::Known { .. } => "known",
            Self::Online { .. } => "online",
            Self::Place { .. } => "place",
            Self::Order { .. } => "order",
            Self::Clock { .. } => "clock",
        }
    }
}
impl Wire for LedgerDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Hello { contract, server_ms, opened_ms, birth } => {
                o.push(0);
                contract.put(o)?;
                server_ms.put(o)?;
                opened_ms.put(o)?;
                birth.put(o)?;
            }
            Self::Away { why } => {
                o.push(1);
                put_str(o, why, 240)?;
            }
            Self::Act { n, who, key, command, args, recall } => {
                o.push(2);
                n.put(o)?;
                put_str(o, who, 66)?;
                put_str(o, key, 40)?;
                put_str(o, command, 32)?;
                put_len(o, args.len(), 8)?; for x in args { x.put(o)?; }
                recall.put(o)?;
            }
            Self::Fact { n, id, who, kind, args } => {
                o.push(3);
                n.put(o)?;
                put_str(o, id, 64)?;
                put_str(o, who, 24)?;
                put_str(o, kind, 24)?;
                put_len(o, args.len(), 8)?; for x in args { x.put(o)?; }
            }
            Self::Ask { n, who, view, args } => {
                o.push(4);
                n.put(o)?;
                put_str(o, who, 66)?;
                put_str(o, view, 32)?;
                put_len(o, args.len(), 4)?; for x in args { x.put(o)?; }
            }
            Self::Pick { n, account, who } => {
                o.push(5);
                n.put(o)?;
                put_str(o, account, 64)?;
                put_str(o, who, 24)?;
            }
            Self::Party { who, party } => {
                o.push(6);
                put_str(o, who, 24)?;
                party.put(o)?;
            }
            Self::Known { who, account, hero } => {
                o.push(7);
                put_str(o, who, 24)?;
                put_str(o, account, 64)?;
                hero.put(o)?;
            }
            Self::Online { who } => {
                o.push(8);
                put_str(o, who, 24)?;
            }
            Self::Place { who, region, run, out } => {
                o.push(9);
                put_str(o, who, 24)?;
                put_str(o, region, 24)?;
                put_str(o, run, 24)?;
                out.put(o)?;
            }
            Self::Order { n, command, args } => {
                o.push(10);
                n.put(o)?;
                put_str(o, command, 32)?;
                put_len(o, args.len(), 8)?; for x in args { x.put(o)?; }
            }
            Self::Clock { server_ms } => {
                o.push(11);
                server_ms.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Hello { contract: u64::get(r)?, server_ms: u64::get(r)?, opened_ms: u64::get(r)?, birth: u64::get(r)? },
            1 => Self::Away { why: r.str(240)? },
            2 => Self::Act { n: u64::get(r)?, who: r.str(66)?, key: r.str(40)?, command: r.str(32)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v }, recall: bool::get(r)? },
            3 => Self::Fact { n: u64::get(r)?, id: r.str(64)?, who: r.str(24)?, kind: r.str(24)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            4 => Self::Ask { n: u64::get(r)?, who: r.str(66)?, view: r.str(32)?, args: { let n = r.len(4)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            5 => Self::Pick { n: u64::get(r)?, account: r.str(64)?, who: r.str(24)? },
            6 => Self::Party { who: r.str(24)?, party: u64::get(r)? },
            7 => Self::Known { who: r.str(24)?, account: r.str(64)?, hero: Hero::get(r)? },
            8 => Self::Online { who: r.str(24)? },
            9 => Self::Place { who: r.str(24)?, region: r.str(24)?, run: r.str(24)?, out: bool::get(r)? },
            10 => Self::Order { n: u64::get(r)?, command: r.str(32)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            11 => Self::Clock { server_ms: u64::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}
