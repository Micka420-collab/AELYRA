"""Textes affichés : clés de localisation et règles d'écriture vérifiables."""
import re

from .data import StoryError

MAX_LINE = 180
MAX_SUMMARY = 260
TOKEN = re.compile(r"\{(\w*)\}")
FORBIDDEN = set("{}<>\n\t'\"—–")
# Ni le personnage ni Mahé n'ont de genre imposé : on évite les accords qui en supposent un.
ACCORDS = ("arrivé|venu|revenu|parti|reparti|resté|seul|prêt|perdu|tombé|rentré|descendu|monté|remonté|sorti|entré|passé|"
           "mort|né|sûr|certain|fou|content|heureux|curieux|sérieux|premier|dernier|assis|fatigué|trempé|blessé|gelé|"
           "attendu|invité|courageux|têtu|gentil|nouveau|étranger|doué|obligé|forcé|bon|meilleur|grand|petit|vivant")
OBJETS = ("attendu|oublié|reconnu|vu|entendu|cherché|trouvé|retrouvé|inventé|perdu|suivi|choisi|aidé|sauvé|porté|appelé|"
          "invité|connu|aimé|envoyé|accompagné|réveillé|prévenu|remplacé|embauché|ramené|soigné|cru")
REFLECHIS = "tu|trompé|perdu|arrêté|assis|levé|battu|caché|souvenu|endormi|réveillé|penché|retourné|tenu|jeté|mis|assoupi"
ENTRE = r"(?:(?:pas|plus|jamais|bien|déjà|enfin|encore|toujours|même|si|trop|très|le|la|un|une) ){0,2}"
FIN = r"(?:e|s|es|ne|lle)?\b"
AVOIR = "ai|as|a|avons|avez|ont|avais|avait|avaient|aurais|aurait|aura|avoir"
GENDERED = re.compile(
    rf"\b(?:(?:tu es|t’es|tu n’es|tu étais|tu seras|tu sembles|tu as l’air|te voilà|te voici|te revoilà|vous êtes|vous étiez|vous voilà|vous revoilà) {ENTRE}(?:{ACCORDS})"
    rf"|t’(?:{AVOIR}) {ENTRE}(?:{OBJETS})|tu (?:ne )?t’(?:es|étais) {ENTRE}(?:{REFLECHIS})){FIN}", re.I)
JE = re.compile(rf"\b(?:je (?:suis|étais|serai|reste|me sens|me suis|m’étais) {ENTRE}(?:{ACCORDS}|{REFLECHIS})"
                rf"|m’(?:{AVOIR}) {ENTRE}(?:{OBJETS})){FIN}", re.I)
MAHE_VU = re.compile(rf"\bMahé (?:est|était|reste|semble|a l’air)? ?{ENTRE}(?:{ACCORDS}){FIN}", re.I)


def lines(script):
    """Répliques d'un script avec leur clé stable."""
    for step in script["steps"]:
        for line in step["dialogue"]:
            yield f'{script["id"]}.{step["id"]}.{line["id"]}', line
        for option in step["options"]:
            for line in option["reply"]:
                yield f'{script["id"]}.{step["id"]}.{option["id"]}.{line["id"]}', line


def strings(scripts):
    """Clé stable vers texte, pour la localisation."""
    out = {}

    def put(key, text):
        if key in out:
            raise StoryError(f"Clé de texte en double : {key}")
        out[key] = text
    for script in scripts.values():
        name = script["id"]
        put(f"{name}.summary", script["summary"])
        for n, note in enumerate(script["summary_after"], 1):
            put(f"{name}.journal.{n:02d}", note["text"])
        for step in script["steps"]:
            put(f'{name}.{step["id"]}.objective', step["objective"])
            for option in step["options"]:
                put(f'{name}.{step["id"]}.{option["id"]}.label', option["label"])
        for key, line in lines(script):
            put(key, line["text"])
    return out


def check_text(key, text, tokens, limit=MAX_LINE):
    def check(ok, message):
        if not ok:
            raise StoryError(f"{key} : {message}")
    check(type(text) is str and text and text.strip() == text, "texte vide ou mal bordé")
    check(set(TOKEN.findall(text)) <= set(tokens), "jeton inconnu")
    bare = TOKEN.sub("", text)
    check(not FORBIDDEN & set(bare), "caractère interdit")
    check("  " not in text and "..." not in text, "espaces doubles ou points de suspension en trois signes")
    check(text.count("«") == text.count("»"), "guillemets non fermés")
    shown = TOKEN.sub(lambda m: tokens[m.group(1)], text)
    check(len(shown) <= limit, f"{len(shown)} caractères, maximum {limit}")


def check_scripts(scripts, tokens):
    for key, text in strings(scripts).items():
        voice = JE if key.endswith(".label") else GENDERED if key.endswith((".objective", ".summary")) else None
        if voice and (hit := voice.search(text) or MAHE_VU.search(text)):
            raise StoryError(f"{key} : accord qui suppose un genre, « {hit.group(0)} »")
        check_text(key, text, tokens, MAX_SUMMARY if key.endswith(".summary") or ".journal." in key else MAX_LINE)
    heard = {}
    for script in scripts.values():
        for key, line in lines(script):
            text = line["text"]
            yin = ["Yin"] in [(x["when"] or {}).get("voie") for x in (script, line)]
            if not yin and (hit := GENDERED.search(text)):
                raise StoryError(f"{key} : accord qui suppose le genre du personnage, « {hit.group(0)} »")
            if hit := MAHE_VU.search(text) or (line["speaker"] == "mahe" and JE.search(text)):
                raise StoryError(f"{key} : accord qui suppose le genre de Mahé, « {hit.group(0)} »")
            if len(text) >= 30 and heard.setdefault(text, key) != key:
                raise StoryError(f"{key} : même réplique que {heard[text]}")
