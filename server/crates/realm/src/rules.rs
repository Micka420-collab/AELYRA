//! Les données lues au démarrage : régions, portes, horaires des Titans, débits et durées.
//!
//! Rien n'est écrit en dur : tout vient de `design/data`. Une donnée incohérente empêche de démarrer, avec une phrase claire.
use crate::Ms;
use aelyra_wire::Pace;
use serde_json::Value as Json;
use std::collections::{BTreeMap, BTreeSet};

pub type RegionId = usize;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Open,
    Titan,
    Instance,
}

#[derive(Clone, Debug)]
pub struct Region {
    pub id: String,
    pub name: String,
    pub kind: Kind,
    pub zones: Vec<String>,
    pub soft: usize,
    pub hard: usize,
    pub min: usize,
    pub max: usize,
    pub walker: Option<usize>,
}

#[derive(Clone, Debug)]
pub struct Door {
    pub id: String,
    pub name: String,
    pub a: RegionId,
    pub b: RegionId,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Rate {
    pub per_s: f64,
    pub burst: f64,
}

/// Un Titan en marche, réduit à ce qui décide de ses croisements : sa piste et son quart de départ.
#[derive(Clone, Debug)]
pub struct Walker {
    pub id: String,
    pub inner: bool,
    pub quarter: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Meeting {
    pub stop: u64,
    pub open: Ms,
    pub close: Ms,
}

#[derive(Clone, Debug, Default)]
pub struct Limits {
    pub act: Rate,
    pub ask: Rate,
    pub say: Rate,
    pub trade: Rate,
    pub party: Rate,
    pub enter: Rate,
    pub join: Rate,
    pub report: Rate,
    pub ping: Rate,
    /// Essayer un pseudo, puis créer un personnage.
    pub name: Rate,
    pub create: Rate,
    pub voice: Rate,
}

#[derive(Clone, Debug, Default)]
pub struct Timings {
    pub silence: Ms,
    pub zone_silence: Ms,
    pub answer: Ms,
    pub leave: Ms,
    pub open: Ms,
    pub ticket: Ms,
    pub lease: Ms,
    pub lease_margin: Ms,
    pub linger: Ms,
    pub linger_fight: Ms,
    pub parked: Ms,
    pub ledger: Ms,
    pub retry: Ms,
}

impl Timings {
    /// Ce qu'un serveur de zone doit tenir. Il renonce à un départ avant que nous ne renoncions à sa réponse.
    pub fn pace(&self) -> Pace {
        let ms = |v: Ms| u32::try_from(v).unwrap_or(u32::MAX);
        Pace {
            lease: ms(self.lease),
            silence: ms(self.zone_silence),
            linger: ms(self.linger),
            linger_fight: ms(self.linger_fight),
            parked: ms(self.parked),
            leave: ms(self.leave * 2 / 3),
        }
    }
}

/// Le plus long bail qu'un serveur de zone puisse encore tenir, à écrire sur le disque.
///
/// Un bail raccourci entre deux vies du Royaume ne raccourcit pas ceux que la vie d'avant a donnés : tant qu'ils courent,
/// c'est l'ancien qu'il faut attendre après une mort brutale.
#[derive(Clone, Copy, Debug)]
pub struct Promise {
    lease: Ms,
    older: Ms,
    until: Ms,
}
impl Promise {
    pub fn new(older: Ms, lease: Ms, now: Ms) -> Self {
        Self { lease, older, until: now + older }
    }
    pub fn longest(&self, now: Ms) -> Ms {
        if now < self.until { self.lease.max(self.older) } else { self.lease }
    }
}

#[derive(Clone, Debug, Default)]
pub struct Scaling {
    pub every: Ms,
    pub spare_share: f64,
    pub merge_share: f64,
    pub merge_hold: Ms,
    pub empty: Ms,
    pub empty_instance: Ms,
    pub crossing_lead: Ms,
    pub crossing_share: f64,
    /// Ce que coûte à son serveur une région ouverte, même vide, compté en personnes.
    pub scene_weight: usize,
}

#[derive(Clone, Debug)]
pub struct Rules {
    pub regions: Vec<Region>,
    pub start: RegionId,
    pub instance: RegionId,
    pub doors: Vec<Door>,
    pub walkers: Vec<Walker>,
    pub lap: Ms,
    pub crossing: Ms,
    pub gangway: Ms,
    pub offset: Ms,
    /// Délai après une zone de combat entre joueurs avant de monter dans une ville en marche.
    pub pvp_lock: Ms,
    /// Zones où les joueurs peuvent se battre entre eux.
    pub pvp_zones: BTreeSet<String>,
    pub zone_region: BTreeMap<String, RegionId>,
    pub limits: Limits,
    pub strikes: u32,
    pub in_flight: u32,
    pub attested: BTreeSet<String>,
    /// Commandes tenues par le relais vocal.
    pub relayed: BTreeSet<String>,
    pub party_max: usize,
    pub invite: Ms,
    pub absent: Ms,
    pub chat_chars: usize,
    pub remember: usize,
    pub remember_ms: Ms,
    pub times: Timings,
    pub scaling: Scaling,
}

type Load<T> = Result<T, String>;

fn text<'a>(j: &'a Json, key: &str, at: &str) -> Load<&'a str> {
    j[key].as_str().filter(|s| !s.is_empty()).ok_or(format!("{at} : texte attendu dans « {key} »"))
}
fn real(j: &Json, key: &str, at: &str) -> Load<f64> {
    j[key].as_f64().filter(|v| v.is_finite() && *v >= 0.0).ok_or(format!("{at} : nombre positif attendu dans « {key} »"))
}
fn whole(j: &Json, key: &str, at: &str) -> Load<u64> {
    j[key].as_u64().ok_or(format!("{at} : entier positif attendu dans « {key} »"))
}
fn rows<'a>(j: &'a Json, key: &str, at: &str) -> Load<&'a Vec<Json>> {
    j[key].as_array().ok_or(format!("{at} : liste attendue dans « {key} »"))
}
fn need(ok: bool, why: impl Into<String>) -> Load<()> {
    if ok { Ok(()) } else { Err(why.into()) }
}
/// Durée écrite en secondes ou en minutes dans une table de jeu, rendue en millisecondes.
fn span(j: &Json, key: &str, unit: f64, at: &str) -> Load<Ms> {
    Ok((real(j, key, at)? * unit).round() as Ms)
}

impl Rules {
    /// Attente avant de renvoyer une demande restée sans réponse. Un jeu qui la respecte, et n'a jamais plus de `in_flight`
    /// demandes en attente, reste sous le débit permis aussi longtemps que dure la panne.
    pub fn resend_ms(&self) -> u64 {
        (1000.0 * self.in_flight as f64 / self.limits.act.per_s).ceil() as u64
    }
    pub fn read(folder: &std::path::Path) -> Load<Self> {
        let open = |name: &str| std::fs::read_to_string(folder.join(name)).map_err(|e| format!("{name} : {e}"));
        Self::load(&open("network.json")?, &open("world/ronde.json")?, &open("zones.json")?, &open("dungeons.json")?)
    }

    pub fn load(network: &str, ronde: &str, zones: &str, dungeons: &str) -> Load<Self> {
        let parse = |name: &str, text: &str| serde_json::from_str::<Json>(text).map_err(|e| format!("{name} : {e}"));
        let (net, ronde, zones, dungeons) =
            (parse("network.json", network)?, parse("ronde.json", ronde)?, parse("zones.json", zones)?, parse("dungeons.json", dungeons)?);
        let at = "network.json";
        let base = &net["layers"];

        let mut walkers = vec![];
        for w in rows(&ronde, "walkers", "ronde.json")? {
            let lane = text(w, "lane", "ronde.json")?;
            need(lane == "inner" || lane == "outer", "ronde.json : piste inconnue")?;
            walkers.push(Walker { id: text(w, "id", "ronde.json")?.into(), inner: lane == "inner", quarter: whole(w, "quarter", "ronde.json")? % 4 });
        }

        let mut risk = BTreeMap::new();
        for z in rows(&zones, "records", "zones.json")? {
            risk.insert(text(z, "id", "zones.json")?.to_owned(), text(z, "risk", "zones.json")?.to_owned());
        }
        let (mut regions, mut zone_region, mut start, mut instance) = (vec![], BTreeMap::new(), None, None);
        for r in rows(&net, "regions", at)? {
            let id = text(r, "id", at)?;
            let kind = match text(r, "kind", at)? {
                "open" => Kind::Open,
                "titan" => Kind::Titan,
                "instance" => Kind::Instance,
                other => return Err(format!("{at} : genre de région inconnu « {other} »")),
            };
            let pick = |key: &str| if r[key].is_null() { whole(base, key, at) } else { whole(r, key, at) };
            let ix = regions.len();
            let mut inside = vec![];
            for z in rows(r, "zones", at)? {
                let z = z.as_str().unwrap_or_default().to_owned();
                need(risk.contains_key(&z), format!("{at} : la zone « {z} » n'existe pas"))?;
                need(z.len() <= 24, format!("{at} : le nom de la zone « {z} » est trop long"))?;
                need(zone_region.insert(z.clone(), ix).is_none(), format!("{at} : la zone « {z} » est dans deux régions"))?;
                inside.push(z);
            }
            let walker = match kind {
                Kind::Titan => {
                    let id = text(r, "titan", at)?;
                    Some(walkers.iter().position(|w| w.id == id).ok_or(format!("{at} : « {id} » ne marche pas dans ronde.json"))?)
                }
                _ => None,
            };
            if r["start"].as_bool() == Some(true) {
                need(start.replace(ix).is_none(), format!("{at} : deux régions de départ"))?;
            }
            if kind == Kind::Instance {
                need(instance.replace(ix).is_none(), format!("{at} : deux régions d'instance"))?;
            }
            let region = Region {
                id: id.into(),
                name: text(r, "name", at)?.into(),
                kind,
                zones: inside,
                soft: pick("soft")? as usize,
                hard: pick("hard")? as usize,
                min: pick("min")? as usize,
                max: pick("max")? as usize,
                walker,
            };
            need(0 < region.soft && region.soft <= region.hard && region.min <= region.max && region.max > 0, format!("{at} : places impossibles dans « {id} »"))?;
            need(id.len() <= 24 && regions.iter().all(|x: &Region| x.id != id), format!("{at} : région « {id} » en double ou trop longue"))?;
            regions.push(region);
        }
        for z in risk.keys() {
            need(zone_region.contains_key(z), format!("{at} : la zone « {z} » n'est dans aucune région"))?;
        }
        let start = start.ok_or(format!("{at} : aucune région de départ"))?;
        let instance = instance.ok_or(format!("{at} : aucune région d'instance"))?;

        let find = |id: &str| regions.iter().position(|r| r.id == id).ok_or(format!("{at} : région « {id} » inconnue"));
        let mut doors: Vec<Door> = vec![];
        for d in rows(&net, "doors", at)? {
            let door = Door { id: text(d, "id", at)?.into(), name: text(d, "name", at)?.into(), a: find(text(d, "a", at)?)?, b: find(text(d, "b", at)?)? };
            need(
                door.a != door.b && door.id.len() <= 32 && !door.id.contains(':') && doors.iter().all(|x| x.id != door.id),
                format!("{at} : porte « {} » invalide", door.id),
            )?;
            doors.push(door);
        }
        // Toute région ouverte doit pouvoir être atteinte, et quittée, sans attendre un croisement.
        let mut seen = BTreeSet::from([start]);
        while let Some(d) = doors.iter().find(|d| seen.contains(&d.a) != seen.contains(&d.b)) {
            seen.extend([d.a, d.b]);
        }
        for (i, r) in regions.iter().enumerate() {
            need(r.kind == Kind::Instance || seen.contains(&i), format!("{at} : aucune porte ne mène à « {} »", r.id))?;
        }

        let l = &net["limits"];
        let rate = |key: &str| {
            let r = Rate { per_s: real(&l[key], "per_s", key)?, burst: real(&l[key], "burst", key)? };
            need(r.per_s > 0.0 && r.burst >= 1.0, format!("limits : le débit de « {key} » ne laisserait rien passer"))?;
            Ok::<_, String>(r)
        };
        let t = &net["timings_ms"];
        let ms = |key: &str| whole(t, key, "timings_ms");
        let s = &net["scaling"];
        let clock = &ronde["clock"];
        let rules = Rules {
            regions,
            start,
            instance,
            doors,
            walkers,
            lap: span(clock, "lap_min", 60_000.0, "ronde.json")?,
            crossing: span(clock, "crossing_min", 60_000.0, "ronde.json")?,
            gangway: span(clock, "gangway_s", 1000.0, "ronde.json")?,
            offset: span(clock, "start_offset_min", 60_000.0, "ronde.json")?,
            pvp_lock: span(&ronde["rules"], "boarding_blocked_after_pvp_s", 1000.0, "ronde.json")?,
            pvp_zones: risk.iter().filter(|(_, r)| *r == "opt_in_pvp").map(|(z, _)| z.clone()).collect(),
            zone_region,
            limits: Limits {
                act: rate("act")?,
                ask: rate("ask")?,
                say: rate("say")?,
                trade: rate("trade")?,
                party: rate("party")?,
                enter: rate("enter")?,
                join: rate("join")?,
                report: rate("report")?,
                ping: rate("ping")?,
                name: rate("name")?,
                create: rate("create")?,
                voice: rate("voice")?,
            },
            strikes: whole(&net, "strikes", at)? as u32,
            in_flight: whole(&net, "in_flight", at)? as u32,
            attested: rows(&net, "attested", at)?.iter().filter_map(|v| v.as_str()).map(str::to_owned).collect(),
            relayed: rows(&net, "relayed", at)?.iter().filter_map(|v| v.as_str()).map(str::to_owned).collect(),
            party_max: whole(&net["party"], "max", at)? as usize,
            invite: whole(&net["party"], "invite_ms", at)?,
            absent: whole(&net["party"], "absent_ms", at)?,
            chat_chars: whole(&net["chat"], "max_chars", at)? as usize,
            remember: whole(&net["chat"], "remember", at)? as usize,
            remember_ms: whole(&net["chat"], "remember_ms", at)?,
            times: Timings {
                silence: ms("silence")?,
                zone_silence: ms("zone_silence")?,
                answer: ms("answer")?,
                leave: ms("leave")?,
                open: ms("open")?,
                ticket: ms("ticket")?,
                lease: ms("lease")?,
                lease_margin: ms("lease_margin")?,
                linger: ms("linger")?,
                linger_fight: ms("linger_fight")?,
                parked: ms("parked")?,
                ledger: ms("ledger")?,
                retry: ms("retry")?,
            },
            scaling: Scaling {
                every: whole(s, "every_ms", "scaling")?,
                spare_share: real(s, "spare_share", "scaling")?,
                merge_share: real(s, "merge_share", "scaling")?,
                merge_hold: whole(s, "merge_hold_ms", "scaling")?,
                empty: whole(s, "empty_ms", "scaling")?,
                empty_instance: whole(s, "empty_instance_ms", "scaling")?,
                crossing_lead: whole(s, "crossing_lead_ms", "scaling")?,
                crossing_share: real(s, "crossing_share", "scaling")?,
                scene_weight: whole(s, "scene_weight", "scaling")? as usize,
            },
        };
        need(rules.lap >= 4 && rules.crossing > 2 * rules.gangway && rules.crossing <= rules.lap / 4, "ronde.json : horaires impossibles")?;
        let t = &rules.times;
        need(t.lease_margin > 0 && t.ticket + t.answer < Ms::MAX / 2, "timings_ms : durées impossibles")?;
        need(rules.in_flight > 0, format!("{at} : « in_flight » ne peut pas être nul"))?;
        // Une zone bat toutes les deux secondes : il lui faut le temps de manquer un battement sans perdre tout le monde.
        need(t.zone_silence >= 3000 && t.lease >= 2 * t.zone_silence && t.lease < 1 << 31, "timings_ms : un bail doit durer au moins deux silences de zone")?;
        need(rules.scaling.every > 0, "scaling : « every_ms » ne peut pas être nul")?;
        // Le plus grand donjon doit pouvoir accueillir un groupe entier, et une instance ce même groupe.
        let biggest = rows(&dungeons, "records", "dungeons.json")?.iter().filter_map(|d| d["group_max"].as_u64()).max().unwrap_or(0) as usize;
        need(rules.party_max >= biggest && rules.regions[instance].hard >= biggest, format!("{at} : un donjon demande {biggest} personnes"))?;
        Ok(rules)
    }

    pub fn region(&self, id: &str) -> Option<RegionId> {
        self.regions.iter().position(|r| r.id == id)
    }

    /// Le croisement de deux Titans : celui qui est ouvert, sinon le prochain. `None` s'ils ne se croisent jamais.
    ///
    /// Fonction pure de l'heure, comme la place des Titans : après un redémarrage, tout le monde retombe d'accord sans rien enregistrer.
    pub fn meeting(&self, a: usize, b: usize, now: Ms) -> Option<Meeting> {
        let (a, b) = (self.walkers.get(a)?, self.walkers.get(b)?);
        let lap_at = (now + self.offset) / self.lap * self.lap; // en heure décalée, pour rester positif
        // Dehors on tourne dans un sens, dedans dans l'autre : le même arrêt n'a pas le même rang.
        let stop = |w: &Walker, i: u64| if w.inner { (4 - (w.quarter + i) % 4) % 4 } else { (w.quarter + i) % 4 };
        (0..8u64)
            .filter(|i| a.inner != b.inner && stop(a, i % 4) == stop(b, i % 4))
            .map(|i| {
                let from = lap_at + i * (self.lap / 4);
                Meeting {
                    stop: stop(a, i % 4),
                    open: (from + self.gangway).saturating_sub(self.offset),
                    close: (from + self.crossing - self.gangway).saturating_sub(self.offset),
                }
            })
            .find(|m| m.close > now)
    }
}
