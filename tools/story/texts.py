"""Textes affichés : clés de localisation et règles d'écriture vérifiables."""
import re

from .data import StoryError

MAX_LINE = 180
MAX_SUMMARY = 260
# Longueur maximale des autres textes affichés, selon leur champ.
LIMITS = {"title": 48, "subtitle": 48, "name": 48, "quest_name": 48, "people": 48, "word": 48, "honor": 32, "hook": MAX_SUMMARY, "replay": MAX_SUMMARY, "summary": MAX_SUMMARY} | dict.fromkeys(
    ("solo", "group", "play", "who", "wants", "tell", "echoes", "text", "objective", "twist", "label",
     "stele", "heart", "far", "gait", "custom", "market", "home", "ferry", "secret", "call"), MAX_LINE)
TOKEN = re.compile(r"\{(\w*)\}")
FORBIDDEN = set("{}<>\n\t'\"—–")
# Ni le personnage ni son ami d'enfance (`mahe`) n'ont de genre imposé : on évite les accords qui en supposent un.
# `check.run` refuse que ce nom diffère de la table : sinon la règle ne lirait plus rien, sans le dire.
NEUTRAL = "Vadrille"
ACCORDS = ("arrivé|allé|venu|revenu|parti|reparti|resté|seul|prêt|perdu|tombé|rentré|descendu|monté|remonté|sorti|entré|passé|"
           "mort|né|sûr|certain|fou|content|heureux|curieux|sérieux|premier|dernier|assis|fatigué|trempé|blessé|gelé|"
           "attendu|invité|courageux|têtu|gentil|nouveau|étranger|doué|obligé|forcé|bon|meilleur|grand|petit|vivant")
OBJETS = ("attendu|oublié|reconnu|vu|entendu|cherché|trouvé|retrouvé|inventé|perdu|suivi|choisi|aidé|sauvé|porté|appelé|"
          "invité|connu|aimé|envoyé|accompagné|réveillé|prévenu|remplacé|embauché|ramené|soigné|cru")
REFLECHIS = "tu|trompé|perdu|arrêté|assis|levé|battu|caché|souvenu|endormi|réveillé|penché|retourné|tenu|jeté|mis|assoupi"
ENTRE = r"(?:(?:pas|plus|jamais|bien|déjà|enfin|encore|toujours|même|si|trop|très|le|la|un|une) ){0,2}"
FIN = r"(?:e|s|es|ne|lle)?\b"
AVOIR = "ai|as|a|avons|avez|ont|avais|avait|avaient|aurais|aurait|aura|avoir"
GENDERED = re.compile(
    rf"\b(?:(?:tu (?:n’)?(?:y |en )?(?:es|étais)|t’es|tu seras|tu sembles|tu as l’air|te voilà|te voici|te revoilà|vous êtes|vous étiez|vous voilà|vous revoilà) {ENTRE}(?:{ACCORDS})"
    rf"|t’(?:{AVOIR}) {ENTRE}(?:{OBJETS})|tu (?:ne )?t’(?:es|étais) {ENTRE}(?:{REFLECHIS})){FIN}", re.I)
JE = re.compile(rf"\b(?:(?:je (?:n’)?(?:y |en )?suis|j’(?:y |en )suis|(?:je n’|j’)étais|je (?:serai|reste|me sens|me suis|m’étais)) {ENTRE}(?:{ACCORDS}|{REFLECHIS})"
                rf"|m’(?:{AVOIR}) {ENTRE}(?:{OBJETS})){FIN}", re.I)
# Une note de travail n'est pas un objectif : ces mots-là parlent du jeu, pas du monde.
NOTE = re.compile(r";|\b(?:fictifs?|pvp|pve|solo|duo|joueurs?|démonstration|permissions?|optionnel|repli|événement|chronique ou|attribution unique)\b", re.I)
# Le monde ne sait pas qu'il tourne sur une machine : ce sont les villes, le vote ou les gens du quai qui décident.
MACHINE = re.compile(r"\bserveurs?\b", re.I)
NEUTRAL_SEEN = re.compile(rf"\b{NEUTRAL} (?:est|était|reste|semble|a l’air)? ?{ENTRE}(?:{ACCORDS}){FIN}", re.I)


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
    check(not MACHINE.search(bare), "« serveur » : dans le monde, ce sont les villes, le vote ou les gens qui décident")
    check("  " not in text and "..." not in text, "espaces doubles ou points de suspension en trois signes")
    check(text.count("«") == text.count("»"), "guillemets non fermés")
    shown = TOKEN.sub(lambda m: tokens[m.group(1)], text)
    check(len(shown) <= limit, f"{len(shown)} caractères, maximum {limit}")


def check_voice(key, text, speaker=None, heard=None):
    """Règles d'une phrase dite ou lue en jeu : aucun genre imposé, et jamais deux fois la même."""
    if hit := GENDERED.search(text):
        raise StoryError(f"{key} : accord qui suppose le genre du personnage, « {hit.group(0)} »")
    if hit := NEUTRAL_SEEN.search(text) or ((speaker == "mahe" or key.endswith(".label")) and JE.search(text)):
        raise StoryError(f"{key} : accord qui suppose un genre, « {hit.group(0)} »")
    if heard is not None and len(text) >= 30 and heard.setdefault(text, key) != key:
        raise StoryError(f"{key} : même réplique que {heard[text]}")


def check_scripts(scripts, tokens):
    """Rend les répliques déjà entendues, pour que les autres tables ne les répètent pas."""
    for key, text in strings(scripts).items():
        voice = JE if key.endswith(".label") else GENDERED if key.endswith((".objective", ".summary")) else None
        if voice and (hit := voice.search(text) or NEUTRAL_SEEN.search(text)):
            raise StoryError(f"{key} : accord qui suppose un genre, « {hit.group(0)} »")
        check_text(key, text, tokens, MAX_SUMMARY if key.endswith(".summary") or ".journal." in key else MAX_LINE)
    heard = {}
    for script in scripts.values():
        for key, line in lines(script):
            check_voice(key, line["text"], line["speaker"], heard)
    return heard


def check_notices(rows, tokens, name, *promises):
    """Ce qu'on lit avant d'agir : titre et objectif d'une quête, nom et effet d'un événement, titre, résumé et question d'un chapitre.

    Rend le nombre de textes lus."""
    for row in rows.values():
        for field in (name, *promises):
            key = f'{row["id"]}.{field}'
            check_text(key, row[field], tokens, LIMITS.get(field, MAX_LINE))
            check_voice(key, row[field])
            if field != name and (hit := NOTE.search(row[field])):
                raise StoryError(f"{key} : une note de travail, « {hit.group(0)} », là où le joueur lit une phrase")
    return (1 + len(promises)) * len(rows)


def check_ballots(choices, tokens):
    """Ce qu'on lit avant de voter et après : la question, les options, et ce que chaque issue change, donne, coûte et répare."""
    read = [(f'{c["id"]}.{field}', c[field]) for c in choices.values() for field in ("title", "question")]
    read += [(f'{c["id"]}.{o["id"]}.label', o["label"]) for c in choices.values() for o in c["options"]]
    read += [(f'{c["id"]}.{o["id"]}.tasks', x) for c in choices.values() for o in c["options"] for x in o["tasks"]]
    read += [(f'{c["id"]}.{o["id"]}.{field}', o[field]) for c in choices.values() for o in c["outcomes"] for field in ("name", "world_change", "gain", "loss", "repair")]
    for key, text in read:
        check_text(key, text, tokens)
        check_voice(key, text)
        if hit := NOTE.search(text):
            raise StoryError(f"{key} : une note de travail, « {hit.group(0)} », là où le joueur lit une phrase")
    return len(read)


def written(value, key):
    """Textes affichés d'une ligne de table, à tous ses étages : clé stable, texte, limite, personnage qui parle."""
    for field, inner in value.items():
        rows = inner if isinstance(inner, list) else [inner]
        for n, x in enumerate(rows, 1):
            at = f"{key}.{field}" + (f".{n:02d}" if isinstance(inner, list) else "")
            if isinstance(x, dict) and field != "when":
                yield from written(x, f'{key}.{field}.{x["id"]}' if "id" in x else at)
            elif isinstance(x, str) and field in LIMITS:
                yield at, x, LIMITS[field], value.get("speaker")


def check_table(rows, tokens, heard):
    """Mêmes exigences d'écriture que pour les quêtes. Rend le nombre de textes lus."""
    found = [x for row in rows.values() for x in written(row, row["id"])]
    for key, text, limit, speaker in found:
        check_text(key, text, tokens, limit)
        check_voice(key, text, speaker, heard=heard)
    return len(found)
