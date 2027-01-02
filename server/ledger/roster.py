"""Les personnages de chaque compte : les montrer, juger un nom, créer, supprimer.

Le pseudo se juge avec `tools/look/name.py` et l'apparence avec `tools/look/codec.py`, les mêmes règles que l'écran. Ici s'ajoute
ce que seul le serveur sait : quels noms sont portés, gardés ou refusés.

Ces tables ne changent que dans une transaction de `World`, comme l'or et le marché, et restent comme eux en mémoire : rien ne
s'écrit sur un disque pour l'instant. Une sauvegarde n'aura qu'à les ranger avec celles de `World`.
"""
from base64 import b32encode
from hashlib import sha256
import hmac
import json
import math

from tools.estate.world import Refused
from tools.look.codec import Looks, from_hex
from tools.look.name import flaw, skeleton, tidy

FLAWS = {"short": ("short", "Un nom compte au moins 3 signes."), "long": ("long", "Un nom compte au plus 20 signes."),
         "sign": ("letters", "Lettres, chiffres, espace, apostrophe et trait d’union seulement."), "first": ("letters", "Un nom commence par une lettre."),
         "twice": ("letters", "Un seul espace, trait d’union ou apostrophe à la fois."), "end": ("letters", "Un nom finit par une lettre ou un chiffre."),
         "letters": ("letters", "Il faut au moins trois lettres.")}
LONG_WORD, INVENTED = 5, 6                         # à partir de cette longueur, un mot se reconnaît sans ses voisins
STAFF = {skeleton(w) for w in ("admin", "administrateur", "administratrice", "aelyra", "gamemaster", "gm", "mj", "modo", "modérateur", "modératrice", "modération", "moderator", "officiel", "officielle", "official", "staff")}
CARD = ("name", "body", "school", "voie", "look")  # ce que ce fichier tient d'une fiche ; le reste s'y ajoute au moment de la dire


class Turned(Refused):
    """Un refus que l'écran reconnaît à son code, avec la phrase à lire."""

    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


def need(ok, code, text):
    if not ok:
        raise Turned(code, text)


class Words:
    """Noms que personne ne porte. Deux listes : l'histoire et l'équipe, dans le dépôt ; les mots refusés, dans un fichier du serveur.

    Un mot refusé par ligne, reconnu n'importe où dans le nom ; « =mot » pour le mot entier seulement ; « # » pour un commentaire."""

    def __init__(self, folder, reserved, refused=()):
        self.names, self.words = set(), {skeleton(w) for w in reserved["words"]}
        for table in reserved["tables"]:
            for row in json.loads((folder / table).read_text("utf-8"))["records"]:
                self.names.add(skeleton(row["name"]))
                if table == "name_origins.json":
                    self.names |= {skeleton(w) for w in row["name"].split() if len(w) >= INVENTED}
        self.names |= {skeleton(p) for p in reserved["phrases"]}
        lines = [line.partition("#")[0].strip() for line in refused]
        self.whole = {skeleton(line[1:]) for line in lines if line.startswith("=")} - {""}
        self.parts = {skeleton(line) for line in lines if line and not line.startswith("=")} - {""}

    def reserved(self, name):
        shape = skeleton(name)
        return shape in self.names or any(skeleton(w) in self.words for w in self._split(name)) or any(
            len(w) >= LONG_WORD and (shape.startswith(w) or shape.endswith(w)) for w in self.words)

    def refused(self, name):
        shape = skeleton(name)
        return shape in self.whole or any(skeleton(w) in self.whole for w in self._split(name)) or any(part in shape for part in self.parts)

    def decent(self, name):
        """Pour un nom de guilde, de maison ou d'animal : ni mot refusé, ni faux air d'appartenir à l'équipe."""
        return not self.refused(name) and not any(skeleton(w) in STAFF for w in self._split(name))

    @staticmethod
    def _split(name):
        return name.replace("-", " ").replace("'", " ").split()


class Roster:
    def __init__(self, world, folder, secret, refused=()):
        raw = json.loads((folder / "heroes.json").read_text("utf-8"))
        classes = json.loads((folder / "classes.json").read_text("utf-8"))
        self.w, self.r, self.secret, self.words = world, raw["rules"], secret, Words(folder, raw["reserved"], refused)
        self.schools, self.voies = {c["id"] for c in classes["records"]}, {v["id"] for v in classes["voies"]}
        looks = folder / "looks.json"
        self.looks = Looks(json.loads(looks.read_text("utf-8"))) if looks.exists() else None      # sans cette table, seule l'apparence d'origine
        self.top = world.rules.raw["experience"]["rules"]["cap_level"]
        self.cards = {}                            # personnage -> sa fiche : ce que dit `CARD`, dans la forme du contrat
        self.owner = {}                            # personnage -> compte, vide tant que personne ne l'a dit
        self.of = {}                               # compte -> ses personnages, du plus ancien au plus récent
        self.names = {}                            # forme d'un nom -> personnage qui le porte, ou (compte à qui il est gardé, jusqu'à quand)
        self.gone = {}                             # personnage supprimé -> heure
        self.made = {}                             # compte -> (jour, personnages créés ce jour-là)
        self.zone = lambda who: ""                 # dernière zone vue, posée par le grand livre
        self.busy = lambda who: ""                 # ce qui empêche de le supprimer, en une phrase
        self.farewell = lambda who: None           # ce qui disparaît avec lui

    # -- lire ------------------------------------------------------------------------
    def name(self, who):
        return self.cards[who]["name"] if who in self.cards else ""

    def sheet(self, who):
        """Ce que l'écran montre d'un personnage. `hero` est le corps, choisi une fois ; `school`, l'école d'armes du moment."""
        c = self.cards[who]
        return {"id": who, "name": c["name"], "hero": c["body"], "school": c["school"], "voie": c["voie"], "level": self.w.levels.get(who, 1), "look": c["look"].hex(), "zone": self.zone(who)}

    def list(self, account):
        return {"heroes": [self.sheet(who) for who in self.of.get(account, ())], "max": self.r["max"], "kept": self.r["persistent_save"]}

    def judge(self, account, text):
        """Rend le nom tel que tout le monde le verra, ou dit pourquoi il ne va pas. Ne réserve rien : seule la création tranche."""
        name = tidy(text)
        bad = flaw(name)
        need(not bad, *FLAWS.get(bad, ("letters", "")))
        need(not self.words.reserved(name), "reserved", "Ce nom appartient à l’histoire ou à l’équipe d’AELYRA.")
        need(not self.words.refused(name), "refused", "Ce nom n’est pas accepté. Choisis-en un autre.")
        held = self.names.get(skeleton(name))
        free = held is None or type(held) is tuple and (held[0] == account or held[1] <= self.w.now)
        need(free, "taken", "Ce nom est déjà porté, ou trop proche d’un autre.")
        return name

    # -- changer, toujours dans une transaction ------------------------------------------
    def create(self, _, account, text, school, voie, look):
        mine, today = self.of.get(account, ()), int(self.w.now // 24)
        day, count = self.made.get(account, (today, 0))
        count = count if day == today else 0
        need(len(mine) < self.r["max"], "full", "Tu as déjà %d personnages." % self.r["max"])
        need(count < self.r["created_per_day"], "slow", "Tu as créé beaucoup de personnages aujourd’hui. Reviens demain.")
        need(school in self.schools, "school", "École d’armes inconnue.")
        need(voie in self.voies, "voie", "Voie inconnue.")
        name, raw = self.judge(account, text), from_hex(look)
        need(raw == b"" or raw and self.looks is not None and self.looks.valid(school, school, raw), "look", "Cette apparence n’existe pas pour ce héros.")
        mark = hmac.new(self.secret, b"personnage|" + self.w.serial("").encode(), sha256).digest()
        who = "c:" + b32encode(mark)[:16].decode().lower()             # ne dit ni quand, ni le combien il est
        self.w.assign(self.made, account, (today, count + 1))
        self._keep(who, account, {"name": name, "body": school, "school": school, "voie": voie, "look": raw})
        return {"hero": self.sheet(who)}

    def delete(self, _, account, who, text):
        need(who in self.cards and self.owner.get(who) == account, "gone", "Ce personnage n’existe plus.")
        need(tidy(text) == self.name(who), "name", "Ce n’est pas son nom. Retape-le exactement.")
        why = self.busy(who)
        need(not why, "busy", why)
        self.farewell(who)
        w, shape = self.w, skeleton(self.name(who))
        if self.names.get(shape) == who:
            w.assign(self.names, shape, (account, w.now + 24 * self.r["kept_days"]))
        w.assign(self.of, account, tuple(x for x in self.of[account] if x != who) or None)
        w.assign(self.gone, who, w.now)
        w.assign(self.cards, who, None)
        w.assign(self.owner, who, None)

    def rename(self, who, text):
        """Décision de l'équipe. Le nouveau nom passe les mêmes règles ; l'ancien ne sera plus à personne."""
        need(who in self.cards, "gone", "Ce personnage n’existe plus.")
        card = self.cards[who]
        old, mine = skeleton(card["name"]), self.names.get(skeleton(card["name"])) == who
        if mine:
            self.w.assign(self.names, old, None)
        name = self.judge(self.owner.get(who, ""), text)
        if mine:
            self.w.assign(self.names, old, ("", math.inf))
        self.w.assign(self.names, skeleton(name), who)
        self.w.assign(self.cards, who, {**card, "name": name})

    def learn(self, who, account, card):
        """Un personnage que le Royaume connaît et pas nous : ce livre vient de naître. Rend vrai si son nom est déjà porté ici."""
        held = self.names.get(skeleton(card["name"]))
        self._keep(who, account, card)
        self.w.assign(self.w.levels, who, max(self.w.levels[who], min(card["level"], self.top)))      # son niveau a survécu avec sa fiche
        if type(held) is str and held != who:
            self.w.assign(self.names, skeleton(card["name"]), held)     # le premier garde le nom ; l'équipe tranchera
            return True
        return False

    def _keep(self, who, account, card):
        self.w.assign(self.cards, who, {key: card[key] for key in CARD})
        self.w.assign(self.names, skeleton(card["name"]), who)
        self.claim(who, account)
        if who not in self.w.levels:               # dès lors on peut lui écrire
            self.w.assign(self.w.levels, who, 1)

    def claim(self, who, account):
        self.w.assign(self.owner, who, account)
        if account:
            self.w.assign(self.of, account, (*self.of.get(account, ()), who))

    def change(self, who, school, voie):
        """Une autre arme en main, ou une autre voie. La personne ne change pas ; avec l'arme, la tenue redevient celle d'origine de
        cette école."""
        card = self.cards[who]
        look = card["look"]
        if school != card["school"]:
            look = self.looks.reschool(look) if self.looks is not None else b""
        self.w.assign(self.cards, who, {**card, "school": school, "voie": voie, "look": look})

    # -- ménage -------------------------------------------------------------------------------
    def tidy(self, days):
        """Oublie les noms rendus, les créations des jours passés et les départs de plus de `days` jours."""
        now, today = self.w.now, int(self.w.now // 24)
        self.names = {shape: held for shape, held in self.names.items() if type(held) is str or held[1] > now}
        self.made = {account: row for account, row in self.made.items() if row[0] == today}
        self.gone = {who: at for who, at in self.gone.items() if now - at < 24 * days}
