// Produit par `python -m server.contract` à partir de tests/net/play.json. Ne pas modifier à la main.
use aelyra_wire::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Kin {
    Hero,
    Beast,
    Summon,
}
impl Kin {
    pub const ALL: [Self; 3] = [Self::Hero, Self::Beast, Self::Summon];
    pub fn name(self) -> &'static str {
        ["hero", "beast", "summon"][self as usize]
    }
}
impl Wire for Kin {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        o.push(*self as u8);
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice)
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct Door {
    pub id: String,
    pub x: f32,
    pub y: f32,
}
impl Wire for Door {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        put_str(o, &self.id, 32)?;
        self.x.put(o)?;
        self.y.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self { id: r.str(32)?, x: f32::get(r)?, y: f32::get(r)? })
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct Seen {
    pub id: u32,
    pub kin: Kin,
    pub x: f32,
    pub y: f32,
    pub hp: u8,
}
impl Wire for Seen {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.id.put(o)?;
        self.kin.put(o)?;
        self.x.put(o)?;
        self.y.put(o)?;
        self.hp.put(o)?;
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(Self { id: u32::get(r)?, kin: Kin::get(r)?, x: f32::get(r)?, y: f32::get(r)?, hp: u8::get(r)? })
    }
}

/// Du joueur simulé vers l'hôte. Le ticket voyage en clair ; `mac` prouve que l'on tient aussi sa clé. Ensuite, `token` désigne la connexion.
#[derive(Clone, Debug, PartialEq)]
pub enum PlayUp {
    Enter { ticket: [u8; 16], nonce: [u8; 16], mac: [u8; 32], class_id: String },
    Move { token: u64, seq: u32, dx: f32, dy: f32, sprint: bool },
    Cast { token: u64, slot: u8, target: u32 },
    Ask { token: u64, n: u32, verb: String, args: Vec<Value> },
    Bye { token: u64 },
}
impl PlayUp {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Enter { .. } => "enter",
            Self::Move { .. } => "move",
            Self::Cast { .. } => "cast",
            Self::Ask { .. } => "ask",
            Self::Bye { .. } => "bye",
        }
    }
}
impl Wire for PlayUp {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Enter { ticket, nonce, mac, class_id } => {
                o.push(0);
                o.extend_from_slice(ticket);
                o.extend_from_slice(nonce);
                o.extend_from_slice(mac);
                put_str(o, class_id, 24)?;
            }
            Self::Move { token, seq, dx, dy, sprint } => {
                o.push(1);
                token.put(o)?;
                seq.put(o)?;
                dx.put(o)?;
                dy.put(o)?;
                sprint.put(o)?;
            }
            Self::Cast { token, slot, target } => {
                o.push(2);
                token.put(o)?;
                slot.put(o)?;
                target.put(o)?;
            }
            Self::Ask { token, n, verb, args } => {
                o.push(3);
                token.put(o)?;
                n.put(o)?;
                put_str(o, verb, 24)?;
                put_len(o, args.len(), 4)?;
                for x in args {
                    x.put(o)?;
                }
            }
            Self::Bye { token } => {
                o.push(4);
                token.put(o)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Enter { ticket: r.raw()?, nonce: r.raw()?, mac: r.raw()?, class_id: r.str(24)? },
            1 => Self::Move { token: u64::get(r)?, seq: u32::get(r)?, dx: f32::get(r)?, dy: f32::get(r)?, sprint: bool::get(r)? },
            2 => Self::Cast { token: u64::get(r)?, slot: u8::get(r)?, target: u32::get(r)? },
            3 => Self::Ask {
                token: u64::get(r)?,
                n: u32::get(r)?,
                verb: r.str(24)?,
                args: {
                    let n = r.len(4)?;
                    let mut v = Vec::with_capacity(n.min(64));
                    for _ in 0..n {
                        v.push(Value::get(r)?);
                    }
                    v
                },
            },
            4 => Self::Bye { token: u64::get(r)? },
            _ => return Err(Bad::Choice),
        })
    }
}

/// De l'hôte vers le joueur simulé. `state` part à chaque pas ; `told` répond à `ask`, et se redit si on le redemande.
#[derive(Clone, Debug, PartialEq)]
pub enum PlayDown {
    Inside { token: u64, id: u32, region: String, run: String, doors: Vec<Door> },
    Refused { why: String },
    State { tick: u32, seq: u32, x: f32, y: f32, hp: u8, fighting: bool, zone: String, seen: Vec<Seen> },
    Told { n: u32, ok: bool, result: Value, why: String },
    Out { why: String },
}
impl PlayDown {
    pub fn name(&self) -> &'static str {
        match self {
            Self::Inside { .. } => "inside",
            Self::Refused { .. } => "refused",
            Self::State { .. } => "state",
            Self::Told { .. } => "told",
            Self::Out { .. } => "out",
        }
    }
}
impl Wire for PlayDown {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        match self {
            Self::Inside { token, id, region, run, doors } => {
                o.push(0);
                token.put(o)?;
                id.put(o)?;
                put_str(o, region, 24)?;
                put_str(o, run, 24)?;
                put_len(o, doors.len(), 24)?;
                for x in doors {
                    x.put(o)?;
                }
            }
            Self::Refused { why } => {
                o.push(1);
                put_str(o, why, 120)?;
            }
            Self::State { tick, seq, x, y, hp, fighting, zone, seen } => {
                o.push(2);
                tick.put(o)?;
                seq.put(o)?;
                x.put(o)?;
                y.put(o)?;
                hp.put(o)?;
                fighting.put(o)?;
                put_str(o, zone, 32)?;
                put_len(o, seen.len(), 48)?;
                for x in seen {
                    x.put(o)?;
                }
            }
            Self::Told { n, ok, result, why } => {
                o.push(3);
                n.put(o)?;
                ok.put(o)?;
                result.put(o)?;
                put_str(o, why, 240)?;
            }
            Self::Out { why } => {
                o.push(4);
                put_str(o, why, 120)?;
            }
        }
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Ok(match r.u8()? {
            0 => Self::Inside {
                token: u64::get(r)?,
                id: u32::get(r)?,
                region: r.str(24)?,
                run: r.str(24)?,
                doors: {
                    let n = r.len(24)?;
                    let mut v = Vec::with_capacity(n.min(64));
                    for _ in 0..n {
                        v.push(Door::get(r)?);
                    }
                    v
                },
            },
            1 => Self::Refused { why: r.str(120)? },
            2 => Self::State {
                tick: u32::get(r)?,
                seq: u32::get(r)?,
                x: f32::get(r)?,
                y: f32::get(r)?,
                hp: u8::get(r)?,
                fighting: bool::get(r)?,
                zone: r.str(32)?,
                seen: {
                    let n = r.len(48)?;
                    let mut v = Vec::with_capacity(n.min(64));
                    for _ in 0..n {
                        v.push(Seen::get(r)?);
                    }
                    v
                },
            },
            3 => Self::Told { n: u32::get(r)?, ok: bool::get(r)?, result: Value::get(r)?, why: r.str(240)? },
            4 => Self::Out { why: r.str(120)? },
            _ => return Err(Bad::Choice),
        })
    }
}
