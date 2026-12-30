"""Donjons côté serveur : entrée, points de reprise, butin et mode récit.

Le client demande seulement d'entrer ou de sortir. Le combat appartient au
moteur : le serveur le crée, le fait tourner et lit lui-même son issue. Aucun
message de client ne peut donc annoncer une victoire.
"""
from ..combat.engine import Combat
from ..combat.loot import LootLedger
from .world import need


class Run:
    def __init__(self, rid, dungeon, members, story, at, rooms):
        self.rooms = rooms                 # rencontres, fixées à l'entrée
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
        self.outcomes = {}                         # choix de serveur -> issue, une fois pour toutes
        self.sheet = None                          # posé par le serveur : personnage -> statistiques validées par Reference.character

    def _party(self, who):
        party = self.truces.party_of.get(who)
        return [who] if party is None else sorted(p for p, g in self.truces.party_of.items() if g == party)

    def locked(self, who, dungeon_id):
        return self.w.now < self.locks.get((who, dungeon_id), 0)

    def rooms(self, dungeon_id):
        """Rencontres du donjon tel que la ville l'a rendu, ou None tant que rien n'est décidé."""
        by = self.ref.dungeons[dungeon_id].get("versions")
        if by and by["choice_id"] not in self.outcomes:
            return None
        return self.ref.encounters(dungeon_id, by and self.outcomes[by["choice_id"]])

    # -- demandes du client -----------------------------------------------------
    def enter(self, actor, dungeon_id, story):
        d = self.ref.dungeons.get(dungeon_id)
        need(d is not None, "Donjon inconnu")
        rooms = self.rooms(dungeon_id)
        need(rooms is not None, "La ville n’a pas encore décidé de ce qu’il y aurait ici")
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
        run = Run(self.w.serial("d"), dungeon_id, tuple(members), story, self.w.now, rooms)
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
    def decide(self, choice_id, outcome):
        """Issue d'un vote de la ville. Elle ne se corrige plus : tout le monde vit dans le même quartier."""
        need(self.outcomes.get(choice_id, outcome) == outcome, "Ce choix est déjà fait")
        for d in self.ref.dungeons.values():
            if d.get("versions", {}).get("choice_id") == choice_id:
                need(outcome in self.ref.versions(d["id"]), "Issue inconnue")
        self.w.assign(self.outcomes, choice_id, outcome)

    def begin(self, rid, outside=False):
        """Crée le combat suivant. Le serveur y joue les intentions reçues.

        `outside` : le combat se joue sur un serveur de zone. Rend ce qu'il doit y créer, et `settle` attendra son issue."""
        run = self.runs[rid]
        need(run.over is None and run.fight is None and run.present, "Cette expédition ne peut pas continuer")
        d = self.ref.dungeons[run.dungeon]
        if run.story:
            hp, power = d["story_mode"]["hp_mult"], d["story_mode"]["power_mult"]
        else:
            hp, power = self.ref.group_scaling(run.dungeon, len(run.members))    # compté à l'entrée : partir n'allège rien
        spawn = run.rooms[run.index]["spawn"]
        if outside:
            self.w.touch(run)
            run.fight, run.uids = self.w.serial("f"), {}
            return {"fight": run.fight, "encounter": run.rooms[run.index]["id"], "arena": d["arena_radius_m"], "potions": d["potions_per_encounter"], "players": sorted(run.present),
                    "spawn": [(row["creature_id"], row["count"]) for row in spawn], "hp_mult": hp, "power_mult": power}
        fight = Combat(self.ref, 1 + int(self.w.rng.next() * 2 ** 31), arena=d["arena_radius_m"])
        self.w.touch(run)
        run.uids = {}
        for i, who in enumerate(sorted(run.present)):
            u = fight.add_player(self.sheet(who), -9, (i - (len(run.present) - 1) / 2) * 2, potions=d["potions_per_encounter"])
            run.uids[u.uid] = who
        n = 0
        for row in spawn:
            for _ in range(row["count"]):
                n += 1
                fight.add_creature(self.ref.creature(row["creature_id"], hp_mult=hp, power_mult=power), 3 + n % 2, (n // 2) * (3 if n % 2 else -3))
        run.fight = fight
        return fight

    def settle(self, rid, fight=None, won=None, seconds=None):
        """Lit l'issue dans le moteur, puis avance, recule ou récompense.

        Pour un combat joué dehors, le serveur de zone donne l'identifiant reçu de `begin`, l'issue et la durée.
        L'identifiant ne sert qu'une fois : un message en double ou en retard est refusé."""
        run = self.runs[rid]
        need(run.fight is not None, "Aucun combat en cours")
        if type(run.fight) is str:
            need(fight == run.fight and type(won) is bool and type(seconds) in (int, float) and 0 <= seconds < 86400, "Issue invalide")
        else:
            need(fight is won is seconds is None and run.fight.outcome() is not None, "Le combat n’est pas fini")
            won, seconds = run.fight.outcome() == "victory", run.fight.now
        d = self.ref.dungeons[run.dungeon]
        self.w.touch(run)
        spawn = run.rooms[run.index]["spawn"]
        for p in run.present:
            self.hunt.wear(p, seconds / 3600, 0 if won else 1)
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
        if run.index == len(run.rooms):
            run.over = "cleared"
            for p in run.present:
                table = self.recited if run.story else self.cleared
                self.w.assign(table, p, table.get(p, frozenset()) | {run.dungeon})
                self.w.assign(self.inside, p, None)
                self.hunt.served(p)
        elif run.rooms[run.index]["checkpoint"]:
            run.checkpoint = run.index
        # Le premier butin pose le verrou : sortir avant le boss ne le contourne pas.
        for p in run.paid & run.present:
            if not self.locked(p, run.dungeon):
                self.w.assign(self.locks, (p, run.dungeon), self.w.now + d["loot_lock_h"])
        return found
