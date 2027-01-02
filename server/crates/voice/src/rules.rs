//! Les règles de la voix, lues dans `design/data` : portées, dangers des zones, murs, cris.
//!
//! Rien n'est écrit en dur. Une donnée incohérente empêche de démarrer, et une donnée qui demanderait d'enregistrer aussi.
use crate::Ms;
use aelyra_wire::VoiceMode;
use serde_json::Value as Json;
use std::collections::BTreeMap;

/// Une façon de parler : à plein volume jusqu'à `full` mètres, inaudible à `reach`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Mode {
    pub full: f64,
    pub reach: f64,
    /// Attente entre deux débuts, et durée d'une seule fois. Zéro : sans limite.
    pub cooldown: Ms,
    pub longest: Ms,
}
/// Ce qu'une zone change à la voix.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Place {
    pub mult: f64,
    pub shout: bool,
    /// On s'y bat entre joueurs : deux adversaires ne s'entendent que si chacun l'a voulu.
    pub consent: bool,
}
#[derive(Clone, Debug)]
pub struct Rules {
    pub modes: [Mode; 3],
    pub zones: BTreeMap<String, Place>,
    /// Pour qui aucune zone n'a encore présenté : un lieu sûr, comme dans `Voice._risk`.
    pub unknown: Place,
    pub wall_mult: f64,
    /// Un volume plus faible ne s'envoie pas : ni la voix, ni le nom.
    pub faintest: f64,
    pub speakers_max: usize,
    /// Places que le groupe et la guilde laissent toujours aux voix proches.
    pub near_min: usize,
    /// Une voix déjà entendue garde sa place, sauf devant une voix plus forte d'autant.
    pub hysteresis: f64,
    /// Temps entre deux positions.
    pub update: Ms,
}

type Load<T> = Result<T, String>;

fn real(j: &Json, key: &str) -> Load<f64> {
    j[key].as_f64().filter(|v| v.is_finite()).ok_or(format!("voice.json : nombre attendu dans « {key} »"))
}
fn need(ok: bool, why: &str) -> Load<()> {
    if ok { Ok(()) } else { Err(why.into()) }
}

impl Rules {
    pub fn read(folder: &std::path::Path) -> Load<Self> {
        let open = |name: &str| std::fs::read_to_string(folder.join(name)).map_err(|e| format!("{name} : {e}"));
        Self::load(&open("voice.json")?, &open("zones.json")?, &open("estate.json")?)
    }

    pub fn load(voice: &str, zones: &str, estate: &str) -> Load<Self> {
        let parse = |name: &str, text: &str| serde_json::from_str::<Json>(text).map_err(|e| format!("{name} : {e}"));
        let (voice, zones, estate) = (parse("voice.json", voice)?, parse("zones.json", zones)?, parse("estate.json", estate)?);
        let r = &voice["rules"];
        need(r["default_on"] == false && r["push_to_talk"] == true, "voice.json : la voix est coupée par défaut, et il faut appuyer pour parler")?;
        need(r["recording"] == "never", "voice.json : ce relais ne sait pas enregistrer, et ne doit pas l’apprendre")?;
        need(r["opponents"] == "both_opt_in", "voice.json : entre adversaires, il faut l’accord des deux")?;

        let ms = |j: &Json, key: &str| if j[key].is_null() { Ok(0) } else { real(j, key).map(|s| (s * 1000.0).round() as Ms) };
        let mode = |m: VoiceMode| {
            let row = r["modes"].as_array().and_then(|rows| rows.iter().find(|row| row["id"] == m.name()));
            let row = row.ok_or(format!("voice.json : la voix « {} » manque", m.name()))?;
            let mode = Mode { full: real(row, "full_m")?, reach: real(row, "range_m")?, cooldown: ms(row, "cooldown_s")?, longest: ms(row, "max_s")? };
            need(0.0 < mode.full && mode.full < mode.reach, "voice.json : portée de voix impossible")?;
            need((mode.cooldown > 0) == (mode.longest > 0) && mode.cooldown >= mode.longest, "voice.json : durée de cri impossible")?;
            Ok::<_, String>(mode)
        };
        let shout: Vec<&str> = r["shout_zones"].as_array().ok_or("voice.json : « shout_zones » manque")?.iter().filter_map(Json::as_str).collect();
        let place = |risk: &str| {
            let mult = real(&r["zone_mult"], risk)?;
            let rule = estate["truce"]["zone_rules"][risk].as_str().ok_or(format!("estate.json : le danger « {risk} » n’a pas de règle de trêve"))?;
            need(mult > 0.0, "voice.json : une zone ne peut pas rendre muet")?;
            Ok::<_, String>(Place { mult, shout: shout.contains(&risk), consent: rule == "consent" })
        };
        let mut known = BTreeMap::new();
        for z in zones["records"].as_array().ok_or("zones.json : liste attendue")? {
            let (Some(id), Some(risk)) = (z["id"].as_str(), z["risk"].as_str()) else { return Err("zones.json : zone sans nom ou sans danger".into()) };
            known.insert(id.to_owned(), place(risk)?);
        }
        let hz = real(r, "update_hz")?;
        let rules = Self {
            modes: [mode(VoiceMode::Whisper)?, mode(VoiceMode::Speech)?, mode(VoiceMode::Shout)?],
            zones: known,
            unknown: place("safe")?,
            wall_mult: real(r, "wall_mult")?,
            faintest: real(r, "faintest")?,
            speakers_max: r["speakers_max"].as_u64().unwrap_or(0) as usize,
            near_min: r["near_min"].as_u64().unwrap_or(0) as usize,
            hysteresis: real(r, "hysteresis")?,
            update: (1000.0 / hz).round() as Ms,
        };
        need((1.0..=20.0).contains(&hz), "voice.json : entre une et vingt positions par seconde")?;
        need((1..=12).contains(&rules.speakers_max), "voice.json : de une à douze voix à la fois")?;
        need((1..rules.speakers_max).contains(&rules.near_min), "voice.json : des places pour les voix proches, mais pas toutes")?;
        need(rules.wall_mult > 0.0 && rules.wall_mult <= 1.0 && rules.hysteresis >= 1.0, "voice.json : mur ou marge impossible")?;
        need((0.001..=0.1).contains(&rules.faintest), "voice.json : la voix la plus faible s’arrête entre un millième et un dixième")?;
        Ok(rules)
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;
    const DATA: [&str; 3] =
        [include_str!("../../../../design/data/voice.json"), include_str!("../../../../design/data/zones.json"), include_str!("../../../../design/data/estate.json")];

    #[test]
    fn les_vraies_donnees_se_lisent() {
        let r = Rules::load(DATA[0], DATA[1], DATA[2]).unwrap();
        assert_eq!(r.modes[VoiceMode::Speech as usize], Mode { full: 4.0, reach: 16.0, cooldown: 0, longest: 0 });
        assert_eq!(r.modes[VoiceMode::Shout as usize], Mode { full: 9.0, reach: 34.0, cooldown: 20_000, longest: 5000 });
        assert_eq!(r.zones["orea_refuge"], Place { mult: 0.75, shout: false, consent: false });
        assert_eq!(r.zones["halmyre_roofs"], Place { mult: 1.0, shout: true, consent: true });
        assert_eq!((r.speakers_max, r.near_min, r.update, r.unknown), (12, 4, 250, r.zones["orea_refuge"]));
    }

    #[test]
    fn une_donnee_dangereuse_empeche_de_demarrer() {
        for (from, to) in [
            ("\"recording\": \"never\"", "\"recording\": \"on_report\""),
            ("\"default_on\": false", "\"default_on\": true"),
            ("\"push_to_talk\": true", "\"push_to_talk\": false"),
            ("\"both_opt_in\"", "\"always\""),
            ("\"range_m\": 16", "\"range_m\": 4"),
            ("\"max_s\": 5", "\"max_s\": 0"),
            ("\"wall_mult\": 0.35", "\"wall_mult\": 1.5"),
            ("\"faintest\": 0.02", "\"faintest\": 0"),
            ("\"speakers_max\": 12", "\"speakers_max\": 13"),
            ("\"near_min\": 4", "\"near_min\": 0"),
            ("\"near_min\": 4", "\"near_min\": 12"),
            ("\"update_hz\": 4", "\"update_hz\": 0"),
            ("\"hysteresis\": 1.15", "\"hysteresis\": 0.5"),
            ("\"safe\": 0.75", "\"calm\": 0.75"),
        ] {
            assert!(DATA[0].contains(from), "{from} n’est plus dans voice.json");
            assert!(Rules::load(&DATA[0].replace(from, to), DATA[1], DATA[2]).is_err(), "{to} accepté");
        }
        assert!(Rules::load(DATA[0], &DATA[1].replace("\"safe\"", "\"odd\""), DATA[2]).is_err());
    }
}
