"""Grand livre : or, objets et opérations atomiques.

Un porteur est une chaîne : « c:nom » pour un personnage, « b:c:nom » pour son
compte, « g:id » pour une guilde, « v:id » pour un coffre, « e:id » pour un
domaine, « s:id » pour une vente et « t:id » pour un envoi. Toute opération
passe par `World.run` : elle réussit en entier ou ne laisse aucune trace, et
rejouer la même demande rend le même résultat sans rien refaire.
"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from ..combat.engine import Rng

DATA = Path(__file__).resolve().parents[2] / "design" / "data"
TABLES = ("items", "zones", "creatures", "recipes")
FILES = ("breeding", "mounts", "food", "estate", "economy", "rarities", "voice", "events", "loot_tables", "quests", "missions")
MAX_AMOUNT = 10 ** 9


class Refused(ValueError):
    """Demande refusée. Le message peut être montré au joueur."""


def need(ok, text):
    if not ok:
        raise Refused(text)


def whole(value, low=1, high=MAX_AMOUNT):
    """Refuse booléens, flottants, négatifs et montants démesurés."""
    need(type(value) is int and low <= value <= high, "Quantité invalide")
    return value


class Rules:
    """Données lues une fois, partagées en lecture seule."""

    def __init__(self, raw):
        self.raw = raw
        for name in TABLES:
            setattr(self, name, {r["id"]: r for r in raw[name]["records"]})
        self.plots = {r["id"]: r for r in raw["estate_plots"]["records"]}
        self.breeding, self.mounts, self.food, self.estate, self.economy, self.rarities, self.voice = (raw[f] for f in FILES[:7])
        self.events = {r["id"]: r for r in raw["events"]["records"]}
        self.skins = {r["id"]: r for r in self.rarities["records"]}
        self.uniques = {r["id"]: r for r in self.rarities["uniques"]}
        self.story_mounts = {r["id"]: r for r in self.rarities["story_mounts"]}
        self.families = {r["id"]: r for r in self.mounts["records"]}
        self.forms = {f["id"]: {**f, "family": r["id"]} for r in self.families.values() for f in r["forms"]}
        self.gear = {r["id"]: r for r in self.mounts["gear"]}
        self.marks = {r["id"]: r for r in self.breeding["marks"]}
        self.objects = {r["id"]: r for r in self.breeding["objects"]}
        self.lures = {r["id"]: r for r in self.breeding["lures"]}
        self.meals = {r["id"]: r for r in self.food["meals"]}
        self.feeds = {r["id"]: r for r in self.food["feeds"]}
        e = self.estate
        self.offers = {r["id"]: {**r, "kind": kind} for kind, rows in
                       (("house", e["houses"]), ("guild_house", [e["guild_house"]]), ("pen", e["pens"]), ("guild_hq", e["headquarters"])) for r in rows}
        self.furniture = {r["id"]: r for r in e["furniture"]}
        self.ranks = {r["id"]: r for r in e["guild"]["ranks"]}

    @classmethod
    def load(cls, folder=DATA):
        return cls({n: json.loads((Path(folder) / (n + ".json")).read_text("utf-8")) for n in (*TABLES, *FILES, "estate_plots")})


class World:
    def __init__(self, rules, seed=1):
        self.rules, self.rng = rules, Rng(seed)
        self.now = 0.0
        self.gold = defaultdict(int)
        self.items = defaultdict(int)          # (porteur, objet) -> quantité
        self.minted = self.burned = 0
        self.made = defaultdict(int)           # objet -> créés moins détruits, pour prouver qu'aucun n'est doublé
        self.seals = [(0, "")]                 # empreintes en chaîne du journal : (lignes couvertes, empreinte)
        self.log = []                          # journal, ajout seul
        self.levels = {}                       # personnage -> niveau, tenu par le serveur
        self.done = {}                         # clé de demande -> (empreinte, résultat)
        self._undo = None
        self._serial = 0

    # -- temps et identifiants ----------------------------------------------
    def advance(self, hours):
        need(type(hours) in (int, float) and 0 <= hours < 10 ** 6, "Durée invalide")
        self.now += hours

    def serial(self, prefix):
        self._serial += 1
        return "%s%d" % (prefix, self._serial)

    # -- transactions -----------------------------------------------------------
    def run(self, key, actor, action, *args):
        """Exécute `action(actor, *args)` une seule fois pour cette clé.

        La clé vient du client ; elle est rangée par acteur pour que personne ne
        puisse deviner ou occuper celle d'un autre.
        """
        need(type(key) is str and 0 < len(key) <= 80, "Clé de demande invalide")
        need(type(actor) is str and actor.startswith("c:"), "Acteur invalide")
        print_ = (getattr(action, "__qualname__", ""), repr(args))
        seen = self.done.get((actor, key))
        if seen:
            need(seen[0] == print_, "Clé déjà utilisée pour une autre demande")
            return seen[1]
        result = self.apply(action, actor, *args)
        self.done[(actor, key)] = (print_, result)
        return result

    def apply(self, action, *args):
        """Même garantie d'atomicité, pour les faits que le serveur constate lui-même."""
        if self._undo is not None:
            raise RuntimeError("Transaction imbriquée")
        self._undo, mark, rng, serial = [], len(self.log), self.rng.state, self._serial
        try:
            return action(*args)
        except BaseException:
            for step in reversed(self._undo):
                step()
            del self.log[mark:]
            self.rng.state, self._serial = rng, serial
            raise
        finally:
            self._undo = None

    def undo(self, step):
        """Déclare comment défaire une modification. Interdit hors transaction."""
        if self._undo is None:
            raise RuntimeError("Modification hors transaction")
        self._undo.append(step)

    def touch(self, obj):
        """Photographie un objet avant de le modifier librement dans la transaction."""
        old = {k: dict(v) if type(v) is dict else v for k, v in obj.__dict__.items()}

        def back():
            obj.__dict__.clear()
            obj.__dict__.update(old)
        self.undo(back)

    def put(self, obj, name, value):
        """Modifie un attribut en gardant de quoi revenir en arrière."""
        old = getattr(obj, name)
        self.undo(lambda: setattr(obj, name, old))
        setattr(obj, name, value)

    def assign(self, table, key, value):
        """Même chose pour une entrée de dictionnaire ; None la retire."""
        had, old = key in table, table.get(key)
        self.undo(lambda: table.__setitem__(key, old) if had else table.pop(key, None))
        if value is None:
            table.pop(key, None)
        else:
            table[key] = value

    # -- mouvements -----------------------------------------------------------
    def _add(self, table, key, delta, text):
        need(table[key] + delta >= 0, text)
        table[key] += delta
        self.undo(lambda: table.__setitem__(key, table[key] - delta))

    def pay(self, source, target, amount, why):
        """Déplace de l'or. `None` désigne le monde : création ou destruction."""
        whole(amount, 0)
        if amount == 0 or source == target:
            return
        if source is None:
            self.minted += amount
            self.undo(lambda: setattr(self, "minted", self.minted - amount))
        else:
            self._add(self.gold, source, -amount, "Or insuffisant")
        if target is None:
            self.burned += amount
            self.undo(lambda: setattr(self, "burned", self.burned - amount))
        else:
            self._add(self.gold, target, amount, "")
        self.log.append((self.now, "gold", source, target, amount, why))

    def move(self, source, target, item_id, qty, why):
        need(type(item_id) is str and item_id in self.rules.items, "Objet inconnu")
        whole(qty)
        if source == target:
            return
        for holder, delta, text in ((source, -qty, "Il manque : " + self.rules.items[item_id]["name"]), (target, qty, "")):
            if holder is not None:
                self._add(self.items, (holder, item_id), delta, text)
        if source is None or target is None:
            self.made[item_id] += (delta := qty if source is None else -qty)
            self.undo(lambda: self.made.__setitem__(item_id, self.made[item_id] - delta))
        self.log.append((self.now, "item", source, target, item_id, qty, why))

    def count(self, holder, item_id):
        return self.items.get((holder, item_id), 0)

    def grant(self, holder, gold=0, items=()):
        """Récompense décidée par le serveur (quête, butin). Jamais appelée par un client."""
        def give():
            self.pay(None, holder, gold, "grant")
            for item_id, qty in items:
                self.move(None, holder, item_id, qty, "grant")
        self.apply(give)

    def audit(self):
        """Invariants du grand livre. Vide si tout est juste."""
        bad = []
        if sum(self.gold.values()) != self.minted - self.burned:
            bad.append("or créé ou perdu hors journal")
        if min(self.gold.values(), default=0) < 0 or min(self.items.values(), default=0) < 0:
            bad.append("solde négatif")
        held = defaultdict(int)
        for (_, item_id), qty in self.items.items():
            held[item_id] += qty
        bad += ["objet doublé ou perdu : " + i for i in sorted(set(held) | set(self.made)) if held[i] != self.made[i]]
        return bad + ([] if self.sealed() else ["journal modifié après coup"])

    def seal(self):
        """Scelle les lignes nouvelles du journal. Chaque empreinte contient la précédente : réécrire le passé se voit."""
        if self._undo is not None:
            raise RuntimeError("Un sceau se pose entre deux transactions")
        at, last = self.seals[-1]
        if at < len(self.log):
            self.seals.append((len(self.log), self._chain(at, len(self.log), last)))
        return self.seals[-1][1]

    def _chain(self, start, end, last):
        h = sha256(last.encode())
        for row in self.log[start:end]:
            h.update(repr(row).encode())
        return h.hexdigest()

    def sealed(self):
        return len(self.log) >= self.seals[-1][0] and all(self._chain(a, b, x) == y for (a, x), (b, y) in zip(self.seals, self.seals[1:]))
