// Produit par `python -m server.contract` à partir de server/contract.json. Ne pas modifier à la main.
use crate::*;

pub const VERSION: u32 = 1;
/// Empreinte du contrat : deux programmes qui ne parlent pas la même version se le disent d’emblée.
pub const CONTRACT: u64 = 0x41371c0669c52048;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Role { Zone, Ledger, Voice }
impl Role {
    pub const ALL: [Self; 3] = [Self::Zone, Self::Ledger, Self::Voice];
    pub fn name(self) -> &'static str { ["zone", "ledger", "voice"][self as usize] }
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
pub enum Stage { Expected, Held, Parked }
impl Stage {
    pub const ALL: [Self; 3] = [Self::Expected, Self::Held, Self::Parked];
    pub fn name(self) -> &'static str { ["expected", "held", "parked"][self as usize] }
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
pub enum Blame { Insult, Spam, Cheat, Name, Other, Voice }
impl Blame {
    pub const ALL: [Self; 6] = [Self::Insult, Self::Spam, Self::Cheat, Self::Name, Self::Other, Self::Voice];
    pub fn name(self) -> &'static str { ["insult", "spam", "cheat", "name", "other", "voice"][self as usize] }
}
impl Wire for Blame {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum VoiceChannel { Near, Party, Guild }
impl VoiceChannel {
    pub const ALL: [Self; 3] = [Self::Near, Self::Party, Self::Guild];
    pub fn name(self) -> &'static str { ["near", "party", "guild"][self as usize] }
}
impl Wire for VoiceChannel {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum VoiceMode { Whisper, Speech, Shout }
impl VoiceMode {
    pub const ALL: [Self; 3] = [Self::Whisper, Self::Speech, Self::Shout];
    pub fn name(self) -> &'static str { ["whisper", "speech", "shout"][self as usize] }
}
impl Wire for VoiceMode {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum VoiceOff { Closed, Off, Away }
impl VoiceOff {
    pub const ALL: [Self; 3] = [Self::Closed, Self::Off, Self::Away];
    pub fn name(self) -> &'static str { ["closed", "off", "away"][self as usize] }
}
impl Wire for VoiceOff {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum VoiceHeld { Free, Silenced, Breath, Place, Nowhere, Alone, Closed }
impl VoiceHeld {
    pub const ALL: [Self; 7] = [Self::Free, Self::Silenced, Self::Breath, Self::Place, Self::Nowhere, Self::Alone, Self::Closed];
    pub fn name(self) -> &'static str { ["free", "silenced", "breath", "place", "nowhere", "alone", "closed"][self as usize] }
}
impl Wire for VoiceHeld {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }
    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }
}

#[derive(Clone, Debug, PartialEq, Eq)]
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

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Bonds { pub party: u64, pub leads: bool, pub guild: String, pub party_open_ms: u64, pub guild_open_ms: u64, pub voice: bool }
impl Wire for Bonds {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.party.put(o)?;
        self.leads.put(o)?;
        put_str(o, &self.guild, 24)?;
        self.party_open_ms.put(o)?;
        self.guild_open_ms.put(o)?;
        self.voice.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            party: u64::get(r)?,
            leads: bool::get(r)?,
            guild: r.str(24)?,
            party_open_ms: u64::get(r)?,
            guild_open_ms: u64::get(r)?,
            voice: bool::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SceneRow { pub scene: u64, pub region: String, pub layer: u16, pub map: String, pub run: String, pub open: bool }
impl Wire for SceneRow {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.scene.put(o)?;
        put_str(o, &self.region, 24)?;
        self.layer.put(o)?;
        put_str(o, &self.map, 32)?;
        put_str(o, &self.run, 24)?;
        self.open.put(o)?;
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
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PersonRow { pub who: String, pub name: String, pub epoch: u64, pub scene: u64, pub stage: Stage, pub zone: String, pub ties: Bonds, pub state: Vec<u8> }
impl Wire for PersonRow {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        put_str(o, &self.who, 24)?;
        put_str(o, &self.name, 40)?;
        self.epoch.put(o)?;
        self.scene.put(o)?;
        self.stage.put(o)?;
        put_str(o, &self.zone, 32)?;
        self.ties.put(o)?;
        put_bytes(o, &self.state, 16384)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            who: r.str(24)?,
            name: r.str(40)?,
            epoch: u64::get(r)?,
            scene: u64::get(r)?,
            stage: Stage::get(r)?,
            zone: r.str(32)?,
            ties: Bonds::get(r)?,
            state: r.bytes(16384)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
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

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct VoiceOpen { pub near: bool, pub party: bool, pub guild: bool }
impl Wire for VoiceOpen {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.near.put(o)?;
        self.party.put(o)?;
        self.guild.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            near: bool::get(r)?,
            party: bool::get(r)?,
            guild: bool::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct VoiceClip { pub voice: u8, pub gain: u8, pub at: u16, pub end: bool, pub opus: Vec<u8> }
impl Wire for VoiceClip {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.voice.put(o)?;
        self.gain.put(o)?;
        self.at.put(o)?;
        self.end.put(o)?;
        put_bytes(o, &self.opus, 200)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            voice: u8::get(r)?,
            gain: u8::get(r)?,
            at: u16::get(r)?,
            end: bool::get(r)?,
            opus: r.bytes(200)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct VoiceName { pub voice: u8, pub who: String, pub channel: VoiceChannel, pub mode: VoiceMode, pub at_ms: u64, pub proof: [u8; 16] }
impl Wire for VoiceName {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.voice.put(o)?;
        put_str(o, &self.who, 24)?;
        self.channel.put(o)?;
        self.mode.put(o)?;
        self.at_ms.put(o)?;
        o.extend_from_slice(&self.proof);
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            voice: u8::get(r)?,
            who: r.str(24)?,
            channel: VoiceChannel::get(r)?,
            mode: VoiceMode::get(r)?,
            at_ms: u64::get(r)?,
            proof: r.raw()?,
        })
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct VoiceSpot { pub epoch: u64, pub x: f32, pub y: f32, pub z: f32 }
impl Wire for VoiceSpot {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.epoch.put(o)?;
        self.x.put(o)?;
        self.y.put(o)?;
        self.z.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            epoch: u64::get(r)?,
            x: f32::get(r)?,
            y: f32::get(r)?,
            z: f32::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct VoicePair { pub a: u64, pub b: u64 }
impl Wire for VoicePair {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.a.put(o)?;
        self.b.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            a: u64::get(r)?,
            b: u64::get(r)?,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct VoiceWall { pub a: u64, pub b: u64, pub walls: u8 }
impl Wire for VoiceWall {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.a.put(o)?;
        self.b.put(o)?;
        self.walls.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self {
            a: u64::get(r)?,
            b: u64::get(r)?,
            walls: u8::get(r)?,
        })
    }
}

/// Poignée de main d'un service, dans les deux sens, avant tout autre message. `passport` ne voyage pas seul : c'est ce que contient le champ du même nom, signé par le service des comptes. `permit`, de même : les canaux de voix ouverts à un compte, sans dire pourquoi. Aucun âge n'y figure.
#[derive(Clone, Debug, PartialEq)]
pub enum Gate {
    Challenge { nonce: [u8; 32] },
    Proof { role: Role, id: String, nonce: [u8; 32], mac: [u8; 32] },
    Accept { mac: [u8; 32] },
    Passport { account: String, who: String, name: String, expires_ms: u64, signature: [u8; 64] },
    Permit { account: String, open: VoiceOpen, expires_ms: u64, signature: [u8; 64] },
}
impl Gate {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Challenge { .. } => "challenge",
            Self::Proof { .. } => "proof",
            Self::Accept { .. } => "accept",
            Self::Passport { .. } => "passport",
            Self::Permit { .. } => "permit",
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
            Self::Passport { account, who, name, expires_ms, signature } => {
                o.push(3);
                put_str(o, account, 64)?;
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
                expires_ms.put(o)?;
                o.extend_from_slice(signature);
            }
            Self::Permit { account, open, expires_ms, signature } => {
                o.push(4);
                put_str(o, account, 64)?;
                open.put(o)?;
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
            3 => Self::Passport { account: r.str(64)?, who: r.str(24)?, name: r.str(40)?, expires_ms: u64::get(r)?, signature: r.raw()? },
            4 => Self::Permit { account: r.str(64)?, open: VoiceOpen::get(r)?, expires_ms: u64::get(r)?, signature: r.raw()? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du jeu vers le Royaume, par la WebSocket chiffrée.
#[derive(Clone, Debug, PartialEq)]
pub enum ClientUp {
    Hello { contract: u64, passport: Vec<u8> },
    Enter,
    Join,
    Leave,
    Act { key: String, command: String, args: Vec<Value> },
    Ask { n: u32, view: String, args: Vec<Value> },
    Say { channel: Channel, to: String, text: String },
    Party { act: PartyAct, who: String },
    Report { who: String, blame: Blame, text: String },
    Ping { t: u32 },
    Voice { permit: Vec<u8> },
}
impl ClientUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Hello { .. } => "hello",
            Self::Enter => "enter",
            Self::Join => "join",
            Self::Leave => "leave",
            Self::Act { .. } => "act",
            Self::Ask { .. } => "ask",
            Self::Say { .. } => "say",
            Self::Party { .. } => "party",
            Self::Report { .. } => "report",
            Self::Ping { .. } => "ping",
            Self::Voice { .. } => "voice",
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
            Self::Enter => o.push(1),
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
            Self::Voice { permit } => {
                o.push(10);
                put_bytes(o, permit, 256)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Hello { contract: u64::get(r)?, passport: r.bytes(512)? },
            1 => Self::Enter,
            2 => Self::Join,
            3 => Self::Leave,
            4 => Self::Act { key: r.str(40)?, command: r.str(32)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            5 => Self::Ask { n: u32::get(r)?, view: r.str(32)?, args: { let n = r.len(4)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            6 => Self::Say { channel: Channel::get(r)?, to: r.str(40)?, text: r.str(960)? },
            7 => Self::Party { act: PartyAct::get(r)?, who: r.str(40)? },
            8 => Self::Report { who: r.str(24)?, blame: Blame::get(r)?, text: r.str(400)? },
            9 => Self::Ping { t: u32::get(r)? },
            10 => Self::Voice { permit: r.bytes(256)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du Royaume vers le jeu. Une demande n'a que deux issues sûres : `done`, qui est définitif, et rien d'autre. `again`, ou une connexion perdue, veut dire « peut-être faite » : renvoyer la même clé après `wait_ms`, elle ne comptera qu'une fois. Un jeu garde au plus 16 demandes sans réponse. `voice` : place chez le relais vocal, une clé neuve à chaque fois ; `voiceless` : pourquoi il n'y en a pas.
#[derive(Clone, Debug, PartialEq)]
pub enum ClientDown {
    Welcome { server_ms: u64, opened_ms: u64, who: String, name: String },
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
    Refused { what: String, why: String },
    Pong { t: u32, server_ms: u64 },
    Closed { why: End, text: String },
    Voice { seat: u32, key: [u8; 32], address: String, port: u16 },
    Voiceless { why: VoiceOff },
}
impl ClientDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Welcome { .. } => "welcome",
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
            Self::Refused { .. } => "refused",
            Self::Pong { .. } => "pong",
            Self::Closed { .. } => "closed",
            Self::Voice { .. } => "voice",
            Self::Voiceless { .. } => "voiceless",
        }
    }
}
impl Wire for ClientDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Welcome { server_ms, opened_ms, who, name } => {
                o.push(0);
                server_ms.put(o)?;
                opened_ms.put(o)?;
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
            }
            Self::Seat { region, layer, address, port, ticket, key, lives_ms } => {
                o.push(1);
                put_str(o, region, 24)?;
                layer.put(o)?;
                put_str(o, address, 64)?;
                port.put(o)?;
                o.extend_from_slice(ticket);
                o.extend_from_slice(key);
                lives_ms.put(o)?;
            }
            Self::Wait { why, place } => {
                o.push(2);
                why.put(o)?;
                place.put(o)?;
            }
            Self::Placed { region, layer } => {
                o.push(3);
                put_str(o, region, 24)?;
                layer.put(o)?;
            }
            Self::Done { key, ok, result, why } => {
                o.push(4);
                put_str(o, key, 40)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Again { key, wait_ms } => {
                o.push(5);
                put_str(o, key, 40)?;
                wait_ms.put(o)?;
            }
            Self::Answer { n, ok, result, why } => {
                o.push(6);
                n.put(o)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Heard { channel, who, name, to, text, at_ms } => {
                o.push(7);
                channel.put(o)?;
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
                put_str(o, to, 40)?;
                put_str(o, text, 960)?;
                at_ms.put(o)?;
            }
            Self::Party { leader, members } => {
                o.push(8);
                put_str(o, leader, 24)?;
                put_len(o, members.len(), 8)?; for x in members { x.put(o)?; }
            }
            Self::Invited { who, name } => {
                o.push(9);
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
            }
            Self::Notice { kind, text } => {
                o.push(10);
                kind.put(o)?;
                put_str(o, text, 400)?;
            }
            Self::Refused { what, why } => {
                o.push(11);
                put_str(o, what, 24)?;
                put_str(o, why, 240)?;
            }
            Self::Pong { t, server_ms } => {
                o.push(12);
                t.put(o)?;
                server_ms.put(o)?;
            }
            Self::Closed { why, text } => {
                o.push(13);
                why.put(o)?;
                put_str(o, text, 240)?;
            }
            Self::Voice { seat, key, address, port } => {
                o.push(14);
                seat.put(o)?;
                o.extend_from_slice(key);
                put_str(o, address, 64)?;
                port.put(o)?;
            }
            Self::Voiceless { why } => {
                o.push(15);
                why.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Welcome { server_ms: u64::get(r)?, opened_ms: u64::get(r)?, who: r.str(24)?, name: r.str(40)? },
            1 => Self::Seat { region: r.str(24)?, layer: u16::get(r)?, address: r.str(64)?, port: u16::get(r)?, ticket: r.raw()?, key: r.raw()?, lives_ms: u32::get(r)? },
            2 => Self::Wait { why: Delay::get(r)?, place: u32::get(r)? },
            3 => Self::Placed { region: r.str(24)?, layer: u16::get(r)? },
            4 => Self::Done { key: r.str(40)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            5 => Self::Again { key: r.str(40)?, wait_ms: u32::get(r)? },
            6 => Self::Answer { n: u32::get(r)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            7 => Self::Heard { channel: Channel::get(r)?, who: r.str(24)?, name: r.str(40)?, to: r.str(40)?, text: r.str(960)?, at_ms: u64::get(r)? },
            8 => Self::Party { leader: r.str(24)?, members: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Member::get(r)?); } v } },
            9 => Self::Invited { who: r.str(24)?, name: r.str(40)? },
            10 => Self::Notice { kind: Tone::get(r)?, text: r.str(400)? },
            11 => Self::Refused { what: r.str(24)?, why: r.str(240)? },
            12 => Self::Pong { t: u32::get(r)?, server_ms: u64::get(r)? },
            13 => Self::Closed { why: End::get(r)?, text: r.str(240)? },
            14 => Self::Voice { seat: u32::get(r)?, key: r.raw()?, address: r.str(64)?, port: u16::get(r)? },
            15 => Self::Voiceless { why: VoiceOff::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// D'un serveur de zone vers le Royaume.
#[derive(Clone, Debug, PartialEq)]
pub enum ZoneUp {
    Here { contract: u64, boot: u64, address: String, port: u16, slots: u8, regions: Vec<String>, scenes: Vec<SceneRow>, people: Vec<PersonRow> },
    Opened { scene: u64 },
    Closed { scene: u64 },
    Ready { who: String, epoch: u64 },
    Arrived { who: String, epoch: u64 },
    Door { who: String, epoch: u64, door: String },
    Gone { who: String, epoch: u64, exit: Exit, state: Vec<u8> },
    Stays { who: String, epoch: u64, why: String },
    Keep { who: String, epoch: u64, state: Vec<u8> },
    Fact { n: u64, id: String, who: String, epoch: u64, kind: String, args: Vec<Value> },
    Ears { n: u32, who: Vec<String> },
    Beat { n: u32, tick_p95_us: u32, players: u16 },
    Signal { who: String, kind: String, score: f32, detail: String },
}
impl ZoneUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Here { .. } => "here",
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
            Self::Beat { .. } => "beat",
            Self::Signal { .. } => "signal",
        }
    }
}
impl Wire for ZoneUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Here { contract, boot, address, port, slots, regions, scenes, people } => {
                o.push(0);
                contract.put(o)?;
                boot.put(o)?;
                put_str(o, address, 64)?;
                port.put(o)?;
                slots.put(o)?;
                put_len(o, regions.len(), 32)?; for x in regions { put_str(o, x, 24)?; }
                put_len(o, scenes.len(), 64)?; for x in scenes { x.put(o)?; }
                put_len(o, people.len(), 4096)?; for x in people { x.put(o)?; }
            }
            Self::Opened { scene } => {
                o.push(1);
                scene.put(o)?;
            }
            Self::Closed { scene } => {
                o.push(2);
                scene.put(o)?;
            }
            Self::Ready { who, epoch } => {
                o.push(3);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Arrived { who, epoch } => {
                o.push(4);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Door { who, epoch, door } => {
                o.push(5);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, door, 32)?;
            }
            Self::Gone { who, epoch, exit, state } => {
                o.push(6);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                exit.put(o)?;
                put_bytes(o, state, 16384)?;
            }
            Self::Stays { who, epoch, why } => {
                o.push(7);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Keep { who, epoch, state } => {
                o.push(8);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_bytes(o, state, 16384)?;
            }
            Self::Fact { n, id, who, epoch, kind, args } => {
                o.push(9);
                n.put(o)?;
                put_str(o, id, 64)?;
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, kind, 24)?;
                put_len(o, args.len(), 8)?; for x in args { x.put(o)?; }
            }
            Self::Ears { n, who } => {
                o.push(10);
                n.put(o)?;
                put_len(o, who.len(), 128)?; for x in who { put_str(o, x, 24)?; }
            }
            Self::Beat { n, tick_p95_us, players } => {
                o.push(11);
                n.put(o)?;
                tick_p95_us.put(o)?;
                players.put(o)?;
            }
            Self::Signal { who, kind, score, detail } => {
                o.push(12);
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
            0 => Self::Here { contract: u64::get(r)?, boot: u64::get(r)?, address: r.str(64)?, port: u16::get(r)?, slots: u8::get(r)?, regions: { let n = r.len(32)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v }, scenes: { let n = r.len(64)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(SceneRow::get(r)?); } v }, people: { let n = r.len(4096)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(PersonRow::get(r)?); } v } },
            1 => Self::Opened { scene: u64::get(r)? },
            2 => Self::Closed { scene: u64::get(r)? },
            3 => Self::Ready { who: r.str(24)?, epoch: u64::get(r)? },
            4 => Self::Arrived { who: r.str(24)?, epoch: u64::get(r)? },
            5 => Self::Door { who: r.str(24)?, epoch: u64::get(r)?, door: r.str(32)? },
            6 => Self::Gone { who: r.str(24)?, epoch: u64::get(r)?, exit: Exit::get(r)?, state: r.bytes(16384)? },
            7 => Self::Stays { who: r.str(24)?, epoch: u64::get(r)?, why: r.str(240)? },
            8 => Self::Keep { who: r.str(24)?, epoch: u64::get(r)?, state: r.bytes(16384)? },
            9 => Self::Fact { n: u64::get(r)?, id: r.str(64)?, who: r.str(24)?, epoch: u64::get(r)?, kind: r.str(24)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            10 => Self::Ears { n: u32::get(r)?, who: { let n = r.len(128)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v } },
            11 => Self::Beat { n: u32::get(r)?, tick_p95_us: u32::get(r)?, players: u16::get(r)? },
            12 => Self::Signal { who: r.str(24)?, kind: r.str(24)?, score: f32::get(r)?, detail: r.str(240)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du Royaume vers un serveur de zone. `pace` : les durées que la zone doit tenir, en millisecondes. Écrites aussi dans la zone, elles pourraient différer, et deux corps vivraient en même temps. `world`, sujet « ledger » : naissance du grand livre ; quand elle change, il ne connaît plus personne, et la zone lui redit la fiche et le lieu de chacun. `voice` : où dire les positions de ceux dont `ties.voice` est vrai, et d'eux seuls ; une autre place efface la précédente.
#[derive(Clone, Debug, PartialEq)]
pub enum ZoneDown {
    Hello { contract: u64, server_ms: u64, opened_ms: u64, pace: Pace },
    Open { scene: u64, region: String, layer: u16, seed: u64, map: String, run: String },
    Close { scene: u64 },
    Expect { who: String, name: String, epoch: u64, scene: u64, ticket: [u8; 16], key: [u8; 32], lives_ms: u32, door: String, ties: Bonds, state_epoch: u64, state: Vec<u8> },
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
    Voice { seat: u32, key: [u8; 32], address: String, port: u16 },
    Voiceless,
}
impl ZoneDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Hello { .. } => "hello",
            Self::Open { .. } => "open",
            Self::Close { .. } => "close",
            Self::Expect { .. } => "expect",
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
            Self::Voice { .. } => "voice",
            Self::Voiceless => "voiceless",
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
            Self::Open { scene, region, layer, seed, map, run } => {
                o.push(1);
                scene.put(o)?;
                put_str(o, region, 24)?;
                layer.put(o)?;
                seed.put(o)?;
                put_str(o, map, 32)?;
                put_str(o, run, 24)?;
            }
            Self::Close { scene } => {
                o.push(2);
                scene.put(o)?;
            }
            Self::Expect { who, name, epoch, scene, ticket, key, lives_ms, door, ties, state_epoch, state } => {
                o.push(3);
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
                epoch.put(o)?;
                scene.put(o)?;
                o.extend_from_slice(ticket);
                o.extend_from_slice(key);
                lives_ms.put(o)?;
                put_str(o, door, 32)?;
                ties.put(o)?;
                state_epoch.put(o)?;
                put_bytes(o, state, 16384)?;
            }
            Self::Release { who, epoch, now } => {
                o.push(4);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                now.put(o)?;
            }
            Self::Drop { who, epoch } => {
                o.push(5);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Forget { who, epoch } => {
                o.push(6);
                put_str(o, who, 24)?;
                epoch.put(o)?;
            }
            Self::Refused { who, epoch, door, why } => {
                o.push(7);
                put_str(o, who, 24)?;
                epoch.put(o)?;
                put_str(o, door, 32)?;
                put_str(o, why, 240)?;
            }
            Self::Ties { who, ties } => {
                o.push(8);
                put_str(o, who, 24)?;
                ties.put(o)?;
            }
            Self::Noted { n, ok, result, why } => {
                o.push(9);
                n.put(o)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Later { n } => {
                o.push(10);
                n.put(o)?;
            }
            Self::Listen { n, who } => {
                o.push(11);
                n.put(o)?;
                put_str(o, who, 24)?;
            }
            Self::World { topic, value } => {
                o.push(12);
                put_str(o, topic, 24)?;
                value.put(o)?;
            }
            Self::Beat { n, server_ms } => {
                o.push(13);
                n.put(o)?;
                server_ms.put(o)?;
            }
            Self::Voice { seat, key, address, port } => {
                o.push(14);
                seat.put(o)?;
                o.extend_from_slice(key);
                put_str(o, address, 64)?;
                port.put(o)?;
            }
            Self::Voiceless => o.push(15),
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Hello { contract: u64::get(r)?, server_ms: u64::get(r)?, opened_ms: u64::get(r)?, pace: Pace::get(r)? },
            1 => Self::Open { scene: u64::get(r)?, region: r.str(24)?, layer: u16::get(r)?, seed: u64::get(r)?, map: r.str(32)?, run: r.str(24)? },
            2 => Self::Close { scene: u64::get(r)? },
            3 => Self::Expect { who: r.str(24)?, name: r.str(40)?, epoch: u64::get(r)?, scene: u64::get(r)?, ticket: r.raw()?, key: r.raw()?, lives_ms: u32::get(r)?, door: r.str(32)?, ties: Bonds::get(r)?, state_epoch: u64::get(r)?, state: r.bytes(16384)? },
            4 => Self::Release { who: r.str(24)?, epoch: u64::get(r)?, now: bool::get(r)? },
            5 => Self::Drop { who: r.str(24)?, epoch: u64::get(r)? },
            6 => Self::Forget { who: r.str(24)?, epoch: u64::get(r)? },
            7 => Self::Refused { who: r.str(24)?, epoch: u64::get(r)?, door: r.str(32)?, why: r.str(240)? },
            8 => Self::Ties { who: r.str(24)?, ties: Bonds::get(r)? },
            9 => Self::Noted { n: u64::get(r)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            10 => Self::Later { n: u64::get(r)? },
            11 => Self::Listen { n: u32::get(r)?, who: r.str(24)? },
            12 => Self::World { topic: r.str(24)?, value: Value::get(r)? },
            13 => Self::Beat { n: u32::get(r)?, server_ms: u64::get(r)? },
            14 => Self::Voice { seat: u32::get(r)?, key: r.raw()?, address: r.str(64)?, port: u16::get(r)? },
            15 => Self::Voiceless,
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du grand livre vers le Royaume. `shut` : les comptes que cette personne n'entend plus, et ses réglages de voix ; changer de personnage n'y change rien. `silent_ms`, heure où sa voix revient après des signalements.
#[derive(Clone, Debug, PartialEq)]
pub enum LedgerUp {
    Here { contract: u64, boot: u64 },
    Did { n: u64, ok: bool, result: Value, why: String },
    Ties { who: String, guild: String, party_open_ms: u64, guild_open_ms: u64 },
    Shut { who: String, muted: Vec<String>, blocked: Vec<String>, voice: bool, foes: bool, silent_ms: u64 },
    Run { run: String, dungeon: String, members: Vec<String>, fresh: bool },
    Over { run: String },
    World { topic: String, value: Value },
    Alarm { text: String },
}
impl LedgerUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Here { .. } => "here",
            Self::Did { .. } => "did",
            Self::Ties { .. } => "ties",
            Self::Shut { .. } => "shut",
            Self::Run { .. } => "run",
            Self::Over { .. } => "over",
            Self::World { .. } => "world",
            Self::Alarm { .. } => "alarm",
        }
    }
}
impl Wire for LedgerUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Here { contract, boot } => {
                o.push(0);
                contract.put(o)?;
                boot.put(o)?;
            }
            Self::Did { n, ok, result, why } => {
                o.push(1);
                n.put(o)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Ties { who, guild, party_open_ms, guild_open_ms } => {
                o.push(2);
                put_str(o, who, 24)?;
                put_str(o, guild, 24)?;
                party_open_ms.put(o)?;
                guild_open_ms.put(o)?;
            }
            Self::Shut { who, muted, blocked, voice, foes, silent_ms } => {
                o.push(3);
                put_str(o, who, 24)?;
                put_len(o, muted.len(), 500)?; for x in muted { put_str(o, x, 64)?; }
                put_len(o, blocked.len(), 500)?; for x in blocked { put_str(o, x, 64)?; }
                voice.put(o)?;
                foes.put(o)?;
                silent_ms.put(o)?;
            }
            Self::Run { run, dungeon, members, fresh } => {
                o.push(4);
                put_str(o, run, 24)?;
                put_str(o, dungeon, 32)?;
                put_len(o, members.len(), 8)?; for x in members { put_str(o, x, 24)?; }
                fresh.put(o)?;
            }
            Self::Over { run } => {
                o.push(5);
                put_str(o, run, 24)?;
            }
            Self::World { topic, value } => {
                o.push(6);
                put_str(o, topic, 24)?;
                value.put(o)?;
            }
            Self::Alarm { text } => {
                o.push(7);
                put_str(o, text, 400)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Here { contract: u64::get(r)?, boot: u64::get(r)? },
            1 => Self::Did { n: u64::get(r)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            2 => Self::Ties { who: r.str(24)?, guild: r.str(24)?, party_open_ms: u64::get(r)?, guild_open_ms: u64::get(r)? },
            3 => Self::Shut { who: r.str(24)?, muted: { let n = r.len(500)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(64)?); } v }, blocked: { let n = r.len(500)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(64)?); } v }, voice: bool::get(r)?, foes: bool::get(r)?, silent_ms: u64::get(r)? },
            4 => Self::Run { run: r.str(24)?, dungeon: r.str(32)?, members: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(r.str(24)?); } v }, fresh: bool::get(r)? },
            5 => Self::Over { run: r.str(24)? },
            6 => Self::World { topic: r.str(24)?, value: Value::get(r)? },
            7 => Self::Alarm { text: r.str(400)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du Royaume vers le grand livre. `away` : un autre livre, plus récent, tient déjà la banque ; inutile de rappeler vite. `recall` : la personne n'est pas dans le monde ; redire ce que cette demande a donné si elle a déjà été faite, sinon la refuser. Une clé refusée le reste : sa réponse ne change jamais. `quiet` : une personne de l'équipe a relu ; la voix est coupée autour d'elle pour tant d'heures, zéro la rend.
#[derive(Clone, Debug, PartialEq)]
pub enum LedgerDown {
    Hello { contract: u64, server_ms: u64, opened_ms: u64 },
    Away { why: String },
    Act { n: u64, who: String, key: String, command: String, args: Vec<Value>, recall: bool },
    Fact { n: u64, id: String, who: String, kind: String, args: Vec<Value> },
    Ask { n: u64, who: String, view: String, args: Vec<Value> },
    Party { who: String, party: u64 },
    Online { who: String, name: String, account: String },
    Place { who: String, region: String, run: String },
    Clock { server_ms: u64 },
    Quiet { who: String, hours: u16 },
}
impl LedgerDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Hello { .. } => "hello",
            Self::Away { .. } => "away",
            Self::Act { .. } => "act",
            Self::Fact { .. } => "fact",
            Self::Ask { .. } => "ask",
            Self::Party { .. } => "party",
            Self::Online { .. } => "online",
            Self::Place { .. } => "place",
            Self::Clock { .. } => "clock",
            Self::Quiet { .. } => "quiet",
        }
    }
}
impl Wire for LedgerDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Hello { contract, server_ms, opened_ms } => {
                o.push(0);
                contract.put(o)?;
                server_ms.put(o)?;
                opened_ms.put(o)?;
            }
            Self::Away { why } => {
                o.push(1);
                put_str(o, why, 240)?;
            }
            Self::Act { n, who, key, command, args, recall } => {
                o.push(2);
                n.put(o)?;
                put_str(o, who, 24)?;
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
                put_str(o, who, 24)?;
                put_str(o, view, 32)?;
                put_len(o, args.len(), 4)?; for x in args { x.put(o)?; }
            }
            Self::Party { who, party } => {
                o.push(5);
                put_str(o, who, 24)?;
                party.put(o)?;
            }
            Self::Online { who, name, account } => {
                o.push(6);
                put_str(o, who, 24)?;
                put_str(o, name, 40)?;
                put_str(o, account, 64)?;
            }
            Self::Place { who, region, run } => {
                o.push(7);
                put_str(o, who, 24)?;
                put_str(o, region, 24)?;
                put_str(o, run, 24)?;
            }
            Self::Clock { server_ms } => {
                o.push(8);
                server_ms.put(o)?;
            }
            Self::Quiet { who, hours } => {
                o.push(9);
                put_str(o, who, 24)?;
                hours.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Hello { contract: u64::get(r)?, server_ms: u64::get(r)?, opened_ms: u64::get(r)? },
            1 => Self::Away { why: r.str(240)? },
            2 => Self::Act { n: u64::get(r)?, who: r.str(24)?, key: r.str(40)?, command: r.str(32)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v }, recall: bool::get(r)? },
            3 => Self::Fact { n: u64::get(r)?, id: r.str(64)?, who: r.str(24)?, kind: r.str(24)?, args: { let n = r.len(8)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            4 => Self::Ask { n: u64::get(r)?, who: r.str(24)?, view: r.str(32)?, args: { let n = r.len(4)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(Value::get(r)?); } v } },
            5 => Self::Party { who: r.str(24)?, party: u64::get(r)? },
            6 => Self::Online { who: r.str(24)?, name: r.str(40)?, account: r.str(64)? },
            7 => Self::Place { who: r.str(24)?, region: r.str(24)?, run: r.str(24)? },
            8 => Self::Clock { server_ms: u64::get(r)? },
            9 => Self::Quiet { who: r.str(24)?, hours: u16::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du relais vocal vers le Royaume. `here` donne deux adresses : celle des joueurs, puis `inner`, celle des serveurs de zone, qui passent par le réseau de la maison.
#[derive(Clone, Debug, PartialEq)]
pub enum VoiceUp {
    Here { contract: u64, boot: u64, address: String, port: u16, inner: String, inner_port: u16 },
    Beat { n: u32 },
}
impl VoiceUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Here { .. } => "here",
            Self::Beat { .. } => "beat",
        }
    }
}
impl Wire for VoiceUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Here { contract, boot, address, port, inner, inner_port } => {
                o.push(0);
                contract.put(o)?;
                boot.put(o)?;
                put_str(o, address, 64)?;
                port.put(o)?;
                put_str(o, inner, 64)?;
                inner_port.put(o)?;
            }
            Self::Beat { n } => {
                o.push(1);
                n.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Here { contract: u64::get(r)?, boot: u64::get(r)?, address: r.str(64)?, port: u16::get(r)?, inner: r.str(64)?, inner_port: u16::get(r)? },
            1 => Self::Beat { n: u32::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du Royaume vers le relais vocal. `person` porte tout ce que le relais doit savoir d'une personne : chaque changement la redit en entier, et rien d'autre ne l'efface que `leave`. `post`, une place de serveur de zone ; `person.post`, celle qui tient cette personne, zéro si elle n'est nulle part ; ses positions ne comptent que sous `epoch`. `account`, `muted` et `blocked` : des comptes, sous des nombres tirés par ce Royaume, qui ne disent rien d'autre. `proof` : la clé des reçus, que le Royaume vérifie quand quelqu'un signale une voix.
#[derive(Clone, Debug, PartialEq)]
pub enum VoiceDown {
    Hello { contract: u64, server_ms: u64, proof: [u8; 32] },
    Away { why: String },
    Beat { n: u32, server_ms: u64 },
    Person { seat: u32, key: [u8; 32], who: String, account: u64, open: VoiceOpen, ties: Bonds, foes: bool, silent_ms: u64, post: u32, epoch: u64, scene: u64, zone: String, muted: Vec<u64>, blocked: Vec<u64> },
    Post { seat: u32, key: [u8; 32] },
    Leave { seat: u32 },
}
impl VoiceDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Hello { .. } => "hello",
            Self::Away { .. } => "away",
            Self::Beat { .. } => "beat",
            Self::Person { .. } => "person",
            Self::Post { .. } => "post",
            Self::Leave { .. } => "leave",
        }
    }
}
impl Wire for VoiceDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Hello { contract, server_ms, proof } => {
                o.push(0);
                contract.put(o)?;
                server_ms.put(o)?;
                o.extend_from_slice(proof);
            }
            Self::Away { why } => {
                o.push(1);
                put_str(o, why, 240)?;
            }
            Self::Beat { n, server_ms } => {
                o.push(2);
                n.put(o)?;
                server_ms.put(o)?;
            }
            Self::Person { seat, key, who, account, open, ties, foes, silent_ms, post, epoch, scene, zone, muted, blocked } => {
                o.push(3);
                seat.put(o)?;
                o.extend_from_slice(key);
                put_str(o, who, 24)?;
                account.put(o)?;
                open.put(o)?;
                ties.put(o)?;
                foes.put(o)?;
                silent_ms.put(o)?;
                post.put(o)?;
                epoch.put(o)?;
                scene.put(o)?;
                put_str(o, zone, 32)?;
                put_len(o, muted.len(), 500)?; for x in muted { x.put(o)?; }
                put_len(o, blocked.len(), 500)?; for x in blocked { x.put(o)?; }
            }
            Self::Post { seat, key } => {
                o.push(4);
                seat.put(o)?;
                o.extend_from_slice(key);
            }
            Self::Leave { seat } => {
                o.push(5);
                seat.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Hello { contract: u64::get(r)?, server_ms: u64::get(r)?, proof: r.raw()? },
            1 => Self::Away { why: r.str(240)? },
            2 => Self::Beat { n: u32::get(r)?, server_ms: u64::get(r)? },
            3 => Self::Person { seat: u32::get(r)?, key: r.raw()?, who: r.str(24)?, account: u64::get(r)?, open: VoiceOpen::get(r)?, ties: Bonds::get(r)?, foes: bool::get(r)?, silent_ms: u64::get(r)?, post: u32::get(r)?, epoch: u64::get(r)?, scene: u64::get(r)?, zone: r.str(32)?, muted: { let n = r.len(500)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(u64::get(r)?); } v }, blocked: { let n = r.len(500)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(u64::get(r)?); } v } },
            4 => Self::Post { seat: u32::get(r)?, key: r.raw()? },
            5 => Self::Leave { seat: u32::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du jeu vers le relais vocal, un datagramme scellé par message. `pulse` : je suis là, toutes les cinq secondes, chaque seconde en parlant ; `token` rend celui de `check`, zéro sinon ; `ears`, les canaux que je veux entendre (1 autour, 2 groupe, 4 guilde). `sound` : une trame Opus de vingt millisecondes en mono, toute autre forme est jetée ; `at` compte ces tranches et ne revient jamais en arrière tant que dure la place, même d'une phrase à l'autre ; `before` répète la précédente, vide au début d'une phrase ; `end` la ferme.
#[derive(Clone, Debug, PartialEq)]
pub enum TalkUp {
    Pulse { t: u16, token: u64, ears: u8 },
    Sound { at: u16, channel: VoiceChannel, mode: VoiceMode, end: bool, opus: Vec<u8>, before: Vec<u8> },
}
impl TalkUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Pulse { .. } => "pulse",
            Self::Sound { .. } => "sound",
        }
    }
}
impl Wire for TalkUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Pulse { t, token, ears } => {
                o.push(0);
                t.put(o)?;
                token.put(o)?;
                ears.put(o)?;
            }
            Self::Sound { at, channel, mode, end, opus, before } => {
                o.push(1);
                at.put(o)?;
                channel.put(o)?;
                mode.put(o)?;
                end.put(o)?;
                put_bytes(o, opus, 200)?;
                put_bytes(o, before, 200)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Pulse { t: u16::get(r)?, token: u64::get(r)?, ears: u8::get(r)? },
            1 => Self::Sound { at: u16::get(r)?, channel: VoiceChannel::get(r)?, mode: VoiceMode::get(r)?, end: bool::get(r)?, opus: r.bytes(200)?, before: r.bytes(200)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du relais vocal vers le jeu. `check` : renvoie ce nombre depuis cette adresse, et les voix y viendront. `pulse` répond au pouls : `lost`, part de tes paquets perdus en route, sur 255 ; `held`, ce qui retient ta voix. `mix` : des tranches de voix, chacune sous un numéro propre à cette personne ; `gain`, racine du volume sur 255 ; `names` dit qui porte un numéro et donne le reçu à montrer pour le signaler.
#[derive(Clone, Debug, PartialEq)]
pub enum TalkDown {
    Check { token: u64 },
    Pulse { t: u16, lost: u8, held: VoiceHeld },
    Mix { clips: Vec<VoiceClip>, names: Vec<VoiceName> },
}
impl TalkDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Check { .. } => "check",
            Self::Pulse { .. } => "pulse",
            Self::Mix { .. } => "mix",
        }
    }
}
impl Wire for TalkDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Check { token } => {
                o.push(0);
                token.put(o)?;
            }
            Self::Pulse { t, lost, held } => {
                o.push(1);
                t.put(o)?;
                lost.put(o)?;
                held.put(o)?;
            }
            Self::Mix { clips, names } => {
                o.push(2);
                put_len(o, clips.len(), 12)?; for x in clips { x.put(o)?; }
                put_len(o, names.len(), 12)?; for x in names { x.put(o)?; }
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Check { token: u64::get(r)? },
            1 => Self::Pulse { t: u16::get(r)?, lost: u8::get(r)?, held: VoiceHeld::get(r)? },
            2 => Self::Mix { clips: { let n = r.len(12)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(VoiceClip::get(r)?); } v }, names: { let n = r.len(12)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(VoiceName::get(r)?); } v } },
            _ => return Err(Bad::Choice),
        })
    }
}

/// D'un serveur de zone vers le relais vocal, un datagramme scellé par message. Une personne n'y est désignée que par son époque. `sees` : cette zone sait compter les murs.
#[derive(Clone, Debug, PartialEq)]
pub enum PostUp {
    Pulse { token: u64 },
    Spots { sees: bool, rows: Vec<VoiceSpot> },
    Walls { rows: Vec<VoiceWall> },
}
impl PostUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Pulse { .. } => "pulse",
            Self::Spots { .. } => "spots",
            Self::Walls { .. } => "walls",
        }
    }
}
impl Wire for PostUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Pulse { token } => {
                o.push(0);
                token.put(o)?;
            }
            Self::Spots { sees, rows } => {
                o.push(1);
                sees.put(o)?;
                put_len(o, rows.len(), 56)?; for x in rows { x.put(o)?; }
            }
            Self::Walls { rows } => {
                o.push(2);
                put_len(o, rows.len(), 64)?; for x in rows { x.put(o)?; }
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Pulse { token: u64::get(r)? },
            1 => Self::Spots { sees: bool::get(r)?, rows: { let n = r.len(56)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(VoiceSpot::get(r)?); } v } },
            2 => Self::Walls { rows: { let n = r.len(64)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(VoiceWall::get(r)?); } v } },
            _ => return Err(Bad::Choice),
        })
    }
}

/// Du relais vocal vers un serveur de zone. `look` : combien de murs entre ces deux personnes ?
#[derive(Clone, Debug, PartialEq)]
pub enum PostDown {
    Check { token: u64 },
    Look { pairs: Vec<VoicePair> },
}
impl PostDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Check { .. } => "check",
            Self::Look { .. } => "look",
        }
    }
}
impl Wire for PostDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Check { token } => {
                o.push(0);
                token.put(o)?;
            }
            Self::Look { pairs } => {
                o.push(1);
                put_len(o, pairs.len(), 64)?; for x in pairs { x.put(o)?; }
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Check { token: u64::get(r)? },
            1 => Self::Look { pairs: { let n = r.len(64)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(VoicePair::get(r)?); } v } },
            _ => return Err(Bad::Choice),
        })
    }
}
