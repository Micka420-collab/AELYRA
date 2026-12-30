//! Messages entre services : le pendant Rust de `server/wire.py`.
//!
//! Aucune dépendance, aucune panique : une donnée hostile est refusée, jamais réparée.
//! Toute longueur annoncée est vérifiée avant de réserver la mémoire.

#[rustfmt::skip]
mod contract;
pub use contract::*;

/// Bornes d'une valeur libre, identiques dans les trois langages.
pub const DEPTH: usize = 8;
pub const NODES: usize = 4096;
pub const TEXT: usize = 4096;
pub const KEY: usize = 64;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Bad {
    Short,
    Long,
    Extra,
    Choice,
    Text,
    Number,
}
impl std::fmt::Display for Bad {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        f.write_str(match self {
            Bad::Short => "message tronqué",
            Bad::Long => "champ trop long",
            Bad::Extra => "octets en trop",
            Bad::Choice => "étiquette inconnue",
            Bad::Text => "texte illisible",
            Bad::Number => "nombre invalide",
        })
    }
}
impl std::error::Error for Bad {}

pub struct Reader<'a> {
    left: &'a [u8],
}
impl<'a> Reader<'a> {
    pub fn new(bytes: &'a [u8]) -> Self {
        Self { left: bytes }
    }
    fn cut(&mut self, n: usize) -> Result<&'a [u8], Bad> {
        let (head, tail) = self.left.split_at_checked(n).ok_or(Bad::Short)?;
        self.left = tail;
        Ok(head)
    }
    pub fn raw<const N: usize>(&mut self) -> Result<[u8; N], Bad> {
        self.cut(N)?.try_into().map_err(|_| Bad::Short)
    }
    pub fn u8(&mut self) -> Result<u8, Bad> {
        Ok(self.raw::<1>()?[0])
    }
    /// Longueur d'une suite : un octet si la borne tient dans 255, sinon deux.
    pub fn len(&mut self, limit: usize) -> Result<usize, Bad> {
        let n = if limit < 256 { self.u8()? as usize } else { u16::from_le_bytes(self.raw()?) as usize };
        if n <= limit { Ok(n) } else { Err(Bad::Long) }
    }
    pub fn is_empty(&self) -> bool {
        self.left.is_empty()
    }
    pub fn bytes(&mut self, limit: usize) -> Result<Vec<u8>, Bad> {
        let n = self.len(limit)?;
        Ok(self.cut(n)?.to_vec())
    }
    pub fn str(&mut self, limit: usize) -> Result<String, Bad> {
        let n = self.len(limit)?;
        std::str::from_utf8(self.cut(n)?).map(str::to_owned).map_err(|_| Bad::Text)
    }
}

pub fn put_len(o: &mut Vec<u8>, n: usize, limit: usize) -> Result<(), Bad> {
    if n > limit {
        return Err(Bad::Long);
    }
    if limit < 256 {
        o.push(n as u8)
    } else {
        o.extend_from_slice(&u16::try_from(n).map_err(|_| Bad::Long)?.to_le_bytes())
    }
    Ok(())
}
pub fn put_bytes(o: &mut Vec<u8>, v: &[u8], limit: usize) -> Result<(), Bad> {
    put_len(o, v.len(), limit)?;
    o.extend_from_slice(v);
    Ok(())
}
pub fn put_str(o: &mut Vec<u8>, v: &str, limit: usize) -> Result<(), Bad> {
    put_bytes(o, v.as_bytes(), limit)
}

/// Raccourcit un texte destiné à l'écran, sans couper un caractère.
pub fn clip(text: &str, limit: usize) -> String {
    let mut n = text.len().min(limit);
    while !text.is_char_boundary(n) {
        n -= 1;
    }
    text[..n].to_owned()
}

pub trait Wire: Sized {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad>;
    fn get(r: &mut Reader) -> Result<Self, Bad>;

    fn encode(&self) -> Result<Vec<u8>, Bad> {
        let mut o = Vec::with_capacity(64);
        self.put(&mut o)?;
        Ok(o)
    }
    /// Lit un message entier. Un octet en trop le fait refuser.
    fn decode(bytes: &[u8]) -> Result<Self, Bad> {
        let mut r = Reader::new(bytes);
        let v = Self::get(&mut r)?;
        if r.is_empty() { Ok(v) } else { Err(Bad::Extra) }
    }
}

macro_rules! scalar {
    ($($t:ty),*) => {$(
        impl Wire for $t {
            fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.extend_from_slice(&self.to_le_bytes()); Ok(()) }
            fn get(r: &mut Reader) -> Result<Self, Bad> { Ok(<$t>::from_le_bytes(r.raw()?)) }
        }
    )*};
}
scalar!(u8, u16, u32, u64, i64);
macro_rules! real {
    ($($t:ty),*) => {$(
        impl Wire for $t {
            fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
                if !self.is_finite() { return Err(Bad::Number); }
                o.extend_from_slice(&self.to_le_bytes());
                Ok(())
            }
            fn get(r: &mut Reader) -> Result<Self, Bad> {
                let v = <$t>::from_le_bytes(r.raw()?);
                if v.is_finite() { Ok(v) } else { Err(Bad::Number) }
            }
        }
    )*};
}
real!(f32, f64);
impl Wire for bool {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        o.push(*self as u8);
        Ok(())
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        match r.u8()? {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(Bad::Choice),
        }
    }
}

/// Argument ou résultat dont la forme dépend de la commande.
#[derive(Clone, Debug, PartialEq, Default)]
pub enum Value {
    #[default]
    Null,
    Bool(bool),
    Int(i64),
    Real(f64),
    Text(String),
    List(Vec<Value>),
    Map(Vec<(String, Value)>),
}
impl Value {
    pub fn text(&self) -> Option<&str> {
        if let Value::Text(t) = self { Some(t) } else { None }
    }
    pub fn int(&self) -> Option<i64> {
        if let Value::Int(n) = self { Some(*n) } else { None }
    }
    pub fn field(&self, key: &str) -> Option<&Value> {
        if let Value::Map(rows) = self { rows.iter().find(|(k, _)| k == key).map(|(_, v)| v) } else { None }
    }
    fn write(&self, o: &mut Vec<u8>, depth: usize, left: &mut usize) -> Result<(), Bad> {
        *left = left.checked_sub(1).ok_or(Bad::Long)?;
        if depth > DEPTH {
            return Err(Bad::Long);
        }
        match self {
            Value::Null => o.push(0),
            Value::Bool(b) => o.push(1 + *b as u8),
            Value::Int(n) => {
                o.push(3);
                let mut v = ((n << 1) ^ (n >> 63)) as u64; // les petits nombres, négatifs compris, tiennent sur un octet
                while v > 127 {
                    o.push(v as u8 | 128);
                    v >>= 7;
                }
                o.push(v as u8);
            }
            Value::Real(x) => {
                o.push(4);
                x.put(o)?;
            }
            Value::Text(t) => {
                o.push(5);
                put_str(o, t, TEXT)?;
            }
            Value::List(rows) => {
                o.push(6);
                put_len(o, rows.len(), NODES)?;
                for x in rows {
                    x.write(o, depth + 1, left)?;
                }
            }
            Value::Map(rows) => {
                o.push(7);
                put_len(o, rows.len(), NODES)?;
                for (i, (k, x)) in rows.iter().enumerate() {
                    if rows[..i].iter().any(|(other, _)| other == k) {
                        return Err(Bad::Choice);
                    }
                    put_str(o, k, KEY)?;
                    x.write(o, depth + 1, left)?;
                }
            }
        }
        Ok(())
    }
    fn read(r: &mut Reader, depth: usize, left: &mut usize) -> Result<Self, Bad> {
        *left = left.checked_sub(1).ok_or(Bad::Long)?;
        if depth > DEPTH {
            return Err(Bad::Long);
        }
        Ok(match r.u8()? {
            0 => Value::Null,
            1 => Value::Bool(false),
            2 => Value::Bool(true),
            3 => {
                let (mut v, mut shift) = (0u64, 0u32);
                loop {
                    let b = r.u8()?;
                    if shift == 63 && b > 1 || shift > 0 && b == 0 {
                        return Err(Bad::Number); // une seule écriture possible, et jamais plus de 64 bits
                    }
                    v |= ((b & 127) as u64) << shift;
                    if b < 128 {
                        break;
                    }
                    shift += 7;
                }
                Value::Int((v >> 1) as i64 ^ -((v & 1) as i64))
            }
            4 => Value::Real(f64::get(r)?),
            5 => Value::Text(r.str(TEXT)?),
            6 => {
                let n = r.len(NODES)?;
                if n > *left {
                    return Err(Bad::Long);
                }
                let mut rows = Vec::with_capacity(n.min(64));
                for _ in 0..n {
                    rows.push(Self::read(r, depth + 1, left)?);
                }
                Value::List(rows)
            }
            7 => {
                let n = r.len(NODES)?;
                if n > *left {
                    return Err(Bad::Long);
                }
                let mut rows: Vec<(String, Value)> = Vec::with_capacity(n.min(64));
                let mut seen = std::collections::BTreeSet::new();
                for _ in 0..n {
                    let k = r.str(KEY)?;
                    if !seen.insert(k.clone()) {
                        return Err(Bad::Choice);
                    }
                    rows.push((k, Self::read(r, depth + 1, left)?));
                }
                Value::Map(rows)
            }
            _ => return Err(Bad::Choice),
        })
    }
}
impl Wire for Value {
    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {
        self.write(o, 0, &mut { NODES })
    }
    fn get(r: &mut Reader) -> Result<Self, Bad> {
        Self::read(r, 0, &mut { NODES })
    }
}
impl From<&str> for Value {
    fn from(v: &str) -> Self {
        Value::Text(v.to_owned())
    }
}
impl From<i64> for Value {
    fn from(v: i64) -> Self {
        Value::Int(v)
    }
}
impl From<bool> for Value {
    fn from(v: bool) -> Self {
        Value::Bool(v)
    }
}
