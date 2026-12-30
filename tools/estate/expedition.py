"""Donjons côté serveur : entrée, points de reprise, butin et mode récit.

Le client demande seulement d'entrer ou de sortir. Le combat appartient au
moteur : le serveur le crée, le fait tourner et lit lui-même son issue. Aucun
message de client ne peut donc annoncer une victoire.
"""
from ..combat.engine import Combat
from ..combat.loot import LootLedger
from .world import need


class Run:
    def __init__(self, rid, dungeon, members, story, at):
        self.id, self.dungeon, self.members, self.story, self.at = rid, dungeon, members, story, at
        self.present = frozenset(members)
        self.index = 0                     # prochaine rencontre
        self.checkpoint = 0
        self.fight, self.uids = None, {}
        self.paid = frozenset()            # personnes qui touchent le butin de cette expédition
        self.over = None                   # « cleared » ou « left »


class Expeditions:
    def __init__(self, world, truces, ref):
        self.w, self.truces, self.ref = world, truces, ref
        self.runs, self.inside = {}, {}
        self.locks, self.failures = {}, {}
        self.cleared, self.recited = {}, {}        # personnage -> donjons finis ; finis en mode récit
        self.ledger = LootLedger(ref, world.rng)
        self.hunt = None                           # usure et réparation, posé par Game
        self.sheet = None                          # posé par le serveur : personnage -> statistiques validées par Reference.character

    def _party(self, who):
        party = self.truces.party_of.get(who)
        return [who] if party is None else sorted(p for p, g in self.truces.party_of.items() if g == party)

    def locked(self, who, dungeon_id):
        return self.w.now < self.locks.get((who, dungeon_id), 0)

    # -- demandes du client -----------------------------------------------------
    def enter(self, actor, dungeon_id, story):
        d = self.ref.dungeons.get(dungeon_id)
        need(d is not None, "Donjon inconnu")
        zone = self.truces.entered.get(actor, (None,))[0]
        need(zone in d["entrance_zone_ids"], "L’entrée n’est pas dans cette zone")
        need(self.w.now - self.truces.fighting.get(actor, -9) >= 10 / 3600, "Impossible en combat")
        if story:
            mode = d["story_mode"]
            need(mode is not None, "Ce donjon n’a pas de mode récit")
            need(self.failures.get((actor, dungeon_id), 0) >= mode["after_failures"], "Le mode récit s’ouvre après %d échecs" % mode["after_failures"])
            members = [actor]
        else:
            members = self._party(actor)
        need(all(p not in self.inside for p in members), "Quelqu’un est déjà dans un donjon")
        need(all(self.hunt.fit(p) for p in members), "Il faut d’abord réparer l’équipement")
        need(d["group_min"] <= len(members) <= d["group_max"], "Il faut être de %d à %d" % (d["group_min"], d["group_max"]))
        need(all(self.truces.entered.get(p, (None,))[0] == zone for p in members), "Tout le groupe doit être devant l’entrée")
        run = Run(self.w.serial("d"), dungeon_id, tuple(members), story, self.w.now)
        # Le butin se décide à l'entrée : on peut aider tous les jours, être payé une fois.
        run.paid = frozenset() if story else frozenset(p for p in members if not self.locked(p, dungeon_id))
        self.w.assign(self.runs, run.id, run)
        for p in members:
            self.w.assign(self.inside, p, run.id)
        return run.id

    def leave(self, actor):
        rid = self.inside.get(actor)
        need(rid is not None, "Tu n’es dans aucun donjon")
        run = self.runs[rid]
        need(run.fight is None, "Impossible pendant un combat")
        self.w.touch(run)
        self.w.assign(self.inside, actor, None)
        run.present = run.present - {actor}
        if not run.present and run.over is None:
            run.over = "left"

    # -- faits du serveur -------------------------------------------------------
    def begin(self, rid):
        """Crée le combat suivant. Le serveur y joue les intentions reçues."""
        run = self.runs[rid]
        need(run.over is None and run.fight is None and run.present, "Cette expédition ne peut pas continuer")
        d = self.ref.dungeons[run.dungeon]
        hp = power = 1.0
        if run.story:
            hp, power = d["story_mode"]["hp_mult"], d["story_mode"]["power_mult"]
        else:
            extra = max(0, len(run.members) - d["group_target"])    # compté à l'entrée : partir n'allège rien
            hp += d["scaling"]["above_target_hp"] * extra
            power += d["scaling"]["above_target_power"] * extra
        fight = Combat(self.ref, 1 + int(self.w.rng.next() * 2 ** 31), arena=d["arena_radius_m"])
        self.w.touch(run)
        run.uids = {}
        for i, who in enumerate(sorted(run.present)):
            u = fight.add_player(self.sheet(who), -9, (i - (len(run.present) - 1) / 2) * 2, potions=d["potions_per_encounter"])
            run.uids[u.uid] = who
        n = 0
        for row in d["encounters"][run.index]["spawn"]:
            for _ in range(row["count"]):
                n += 1
                fight.add_creature(self.ref.creature(row["creature_id"], hp_mult=hp, power_mult=power), 3 + n % 2, (n // 2) * (3 if n % 2 else -3))
        run.fight = fight
        return fight

    def settle(self, rid):
        """Lit l'issue dans le moteur, puis avance, recule ou récompense."""
        run = self.runs[rid]
        need(run.fight is not None and run.fight.outcome() is not None, "Le combat n’est pas fini")
        d, won = self.ref.dungeons[run.dungeon], run.fight.outcome() == "victory"
        self.w.touch(run)
        spawn = d["encounters"][run.index]["spawn"]
        for p in run.present:
            self.hunt.wear(p, run.fight.now / 3600, 0 if won else 1)
        run.fight, run.uids = None, {}
        if not won:
            run.index = run.checkpoint
            for p in run.present:
                key = (p, run.dungeon)
                self.w.assign(self.failures, key, self.failures.get(key, 0) + 1)
            return {}
        found, slot = {}, 0
        for row in spawn:
            for _ in range(row["count"]):
                slot += 1
                for p in sorted(run.paid & run.present):
                    key = "%s:%d:%d" % (run.id, run.index, slot)
                    if (key, p) in self.ledger.claims:          # rejouée après une défaite : déjà payée
                        continue
                    gold, items = self.ledger.claim(key, p, row["creature_id"], self.sheet(p)["class_id"])
                    self.w.pay(None, p, gold, "dungeon")
                    for item_id, qty in items:
                        self.w.move(None, p, item_id, qty, "dungeon")
                    old_gold, old = found.get(p, (0, ()))
                    found[p] = (old_gold + gold, old + items)
        run.index += 1
        if run.index == len(d["encounters"]):
            run.over = "cleared"
            for p in run.present:
                table = self.recited if run.story else self.cleared
                self.w.assign(table, p, table.get(p, frozenset()) | {run.dungeon})
                self.w.assign(self.inside, p, None)
        elif d["encounters"][run.index]["checkpoint"]:
            run.checkpoint = run.index
        # Le premier butin pose le verrou : sortir avant le boss ne le contourne pas.
        for p in run.paid & run.present:
            if not self.locked(p, run.dungeon):
                self.w.assign(self.locks, (p, run.dungeon), self.w.now + d["loot_lock_h"])
        return found
