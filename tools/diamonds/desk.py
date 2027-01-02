"""Comptoir des diamants : les demandes d'un client, ce que lisent les écrans, et le branchement sur le jeu.

`Desk(game)` se pose par-dessus un `Game` sans rien y changer : il s'ajoute à la
suite de ce que le jeu fait déjà à l'entrée et à la fin d'un donjon. Donner sa
parole n'a pas de commande ici, elle se donne avec `dungeon.ready` et
`dungeon.enter`. Les bons de la boutique n'en ont pas non plus : aucun client ne
peut demander des diamants.

Toutes les durées rendues sont des secondes restantes, avec l'instant du serveur.
"""
from math import ceil

from ..estate.game import CHECKS
from ..estate.world import need
from .catalog import Catalog
from .purse import KINDS, Purse
from .showcase import Showcase
from .vows import Vows, tempered

# Mêmes lettres que tools/estate/game.py : s texte, i entier, b booléen ; après « / », facultatif.
COMMANDS = {"gem.buy": ("showcase", "buy", "sii/b"), "gem.return": ("showcase", "give_back", "s")}


class Desk:
    def __init__(self, game, catalog=None):
        self.g, self.w, self.c = game, game.world, catalog or Catalog.load()
        x = self.x = game.expeditions
        self.purse = Purse(self.w, self.c.rules)
        self.vows = Vows(self.w, x, self.purse, self.c)
        self.showcase = Showcase(self.w, game.truces, self.purse, self.c)
        # Un seul branchement donne le compte d'un personnage, comme dans Game.
        self.account = self.vows.account = self.showcase.account = lambda who: game.trails.account(who)
        self.showcase.busy, self.showcase.engraving = (lambda who: who in x.inside), self.vows.engraving
        x.oaths = self.vows.offered
        x.entering, x.ended, x.temper = then(x.entering, self.vows.entering), then(x.ended, self.vows.ended), self.temper

    def temper(self, run, stats):
        """Statistiques de combat sous une parole. `Expeditions.begin` l'appelle pour chacun, que le combat se joue ici ou sur un serveur de zone."""
        return stats if run.oath is None else tempered(self.x.ref, stats, self.x.ref.dungeons[run.dungeon]["recommended_level"], self.c.doors[run.dungeon]["strength_percent"] / 100)

    def hourly(self):
        self.vows.sweep()

    def do(self, key, actor, command, *args):
        """Demande d'un client : même porte que `Game.do`, forme vérifiée, clé datée, exécution atomique et unique."""
        need(type(key) is str and self.w.day_of(key) is not None, "Clé de demande sans date")
        need(type(command) is str and command in COMMANDS, "Action inconnue")
        part, method, form = COMMANDS[command]
        letters = form.replace("/", "")
        need(len(form.partition("/")[0]) <= len(args) <= len(letters) and all(CHECKS[c](v) for c, v in zip(letters, args)), "Demande mal formée")
        return self.w.run(key, actor, getattr(getattr(self, part), method), *args)

    def audit(self):
        return self.purse.audit() + self.vows.audit() + self.showcase.audit()

    # -- lecture : ce que montrent les écrans ------------------------------------------------
    def _in(self, hour):
        return None if hour is None else max(0, ceil((hour - self.w.now) * 3600 - 1e-6))

    def euros(self, diamonds):
        """Prix en centimes d'euro, toujours montré à côté du prix en diamants : d'où que viennent les diamants, la valeur reste lisible."""
        return diamonds * self.c.rules["price_cents"]

    def bourse(self, who):
        """Page « Bourse » : gagnés, achetés, et ceux qui sèchent encore."""
        account = self.account(who)
        b = self.purse.balance(account)
        return {"at": self.w.now, **{kind: b[kind] for kind in KINDS}, "drying": [{"count": n, "in_s": self._in(at)} for at, n in b["drying"]],
                "gems": [{"lot": lot, "kind": x["kind"], "count": x["count"], "left": x["left"], "at": x["at"],
                          "engraving": self.vows.engraving(x["from"]) if x["kind"] == "earned" else None, "names": self.vows.feats[x["from"]]["names"] if x["kind"] == "earned" else (), "struck": x["struck"]}
                         for lot, x in ((lot, self.purse.lots[lot]) for lot in self.purse.of.get(account, ()))]}

    def window(self, who):
        """Page « Vitrine » : chaque objet, ce qui manque au diamant près, et ce que l'on possède déjà."""
        account, b = self.account(who), self.bourse(who)
        rows = []
        for i, x in self.c.objects.items():
            earned = min(b["earned"], x["price"])
            bought = 0 if x["earned_only"] else min(b["bought"], x["price"] - earned)
            mine = self.showcase.owned.get((account, i))
            rows.append({"id": i, "name": x["name"], "text": x["text"], "kind": x["kind"], "price": x["price"], "cents": self.euros(x["price"]), "earned_only": x["earned_only"], "state": x["state"], "on_sale": self.c.on_sale(i),
                         "pay": {"earned": earned, "bought": bought, "missing": x["price"] - earned - bought}, "final": i in self.showcase.returned.get(account, ()),
                         "mine": mine and {"label": "Mérité" if self.showcase.deserved(account, i) else "Acheté", "engravings": self.showcase.engravings(account, i),
                                           "return_in_s": self._in(mine["at"] + 24 * self.c.rules["return_days"]) if self.showcase.returnable(mine) else None}})
        here = self.showcase.near(who)
        return {"at": self.w.now, "open": self.c.open, "place": {k: self.c.place[k] for k in ("id", "name", "zone_id", "npc_id", "text")}, "bar": None if here else "Il faut être devant la vitrine", "objects": rows}

    def words(self, who):
        """Page « Paroles » : ce que l'on a tenu, ce qui reste à tenir. Une porte jamais finie garde son nom pour elle."""
        account = self.account(who)
        self.vows.sweep()
        n, next_at = self.vows.reserve(account)
        known, rows = self.x.cleared.get(who, ()), []
        for door in self.c.doors:
            seen = door in known
            for word in self.vows.offered(door):
                feat = self.vows.held.get((account, door, word))
                rows.append({"door": door if seen else None, "door_name": self.x.ref.dungeons[door]["name"] if seen else "Une porte que tu n’as pas encore passée", "word": word, "name": self.c.words[word]["name"],
                             "text": self.vows.text(door, word), "diamonds": self.c.pays[door][word], "weekly": self.c.words[word]["weekly"], "held": feat, "at": feat and self.vows.feats[feat]["at"], "names": self.vows.feats[feat]["names"] if feat else ()})
        given, kept, helped = self.vows.record.get(account, (0, 0, 0))
        return {"at": self.w.now, "reserve": n, "most": self.c.rules["words_kept"], "next_in_s": self._in(next_at), "given": given, "kept": kept, "for_others": helped, "words": rows}

    def door(self, who, dungeon_id):
        """À l'entrée d'un donjon, sous l'annonce : ce que ce groupe-ci peut promettre, ce que cela rapporte, et à qui il en reste à gagner."""
        need(dungeon_id in self.x.ref.dungeons, "Donjon inconnu")
        self.vows.sweep()
        people = self.x._party(who)
        size = "full" if len(people) >= self.x.ref.dungeons[dungeon_id]["group_target"] else "less"
        return {"at": self.w.now, "door": dungeon_id, "words": [
            {"id": word, "name": self.c.words[word]["name"], "text": self.vows.text(dungeon_id, word, size), "diamonds": self.c.pays[dungeon_id][word], "weekly": self.c.words[word]["weekly"],
             "bar": self.vows.bar(dungeon_id, word, people), "held_by": [p for p in people if (self.account(p), dungeon_id, word) in self.vows.held]} for word in self.vows.offered(dungeon_id)],
            "party": [{"who": p, "reserve": self.vows.reserve(self.account(p))[0], "next_in_s": self._in(self.vows.reserve(self.account(p))[1]), "has_finished": dungeon_id in self.x.cleared.get(p, ())} for p in people]}

    def watching(self, who):
        """Pendant l'expédition : chaque partie de la parole, tenue jusqu'ici ou rompue. Jamais par qui."""
        run = self.x.runs.get(self.x.inside.get(who))
        if run is None or run.id not in self.vows.given:
            return None
        facts = self.vows.facts(run)
        return {"at": self.w.now, "word": run.oath, "name": self.c.words[run.oath]["name"], "text": self.vows.text(run.dungeon, run.oath, "full" if len(run.members) >= self.x.ref.dungeons[run.dungeon]["group_target"] else "less"),
                "parts": facts, "broken": False in facts.values(), "fight_s_left": max(0, int(self.vows.limit(run) - run.fought)) if facts.get("in_time") is not None else None}


def then(first, second):
    """Fait les deux, dans l'ordre. Ce que le jeu faisait déjà passe avant."""
    def both(*args):
        first(*args)
        second(*args)
    return both
