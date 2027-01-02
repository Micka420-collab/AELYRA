"""Donjons côté serveur : entrée, points de reprise, butin et mode récit.

Le client demande seulement d'entrer ou de sortir. Le combat appartient au
moteur : le serveur le crée, le fait tourner et lit lui-même son issue. Aucun
message de client ne peut donc annoncer une victoire.
"""
from copy import deepcopy

from ..combat.engine import Combat
from ..combat.loot import LootLedger
from .firsts import Firsts
from .world import need


READY_H = 5 / 60                           # un accord vaut cinq minutes


class Run:
    def __init__(self, rid, dungeon, members, story, at, rooms, zone):
        self.rooms = rooms                 # rencontres, fixées à l'entrée
        self.zone = zone                   # zone de l'entrée : la quitter, c'est quitter le donjon
        self.id, self.dungeon, self.members, self.story, self.at = rid, dungeon, members, story, at
        self.present = frozenset(members)
        self.index = 0                     # prochaine rencontre
        self.checkpoint = 0
        self.fight, self.uids = None, {}
        self.fighters = frozenset()        # personnes présentes au début du dernier combat
        self.belts, self.dosed = {}, False  # personnage -> fiole et remède sortis du sac pour ce combat ; dose du donjon déjà bue
        self.paid = frozenset()            # personnes qui touchent le butin de cette expédition
        self.over = None                   # « cleared », « left » ou « lost »
        self.began = at                    # heure du combat en cours
        self.fallen, self.drunk = {}, {}   # personnage -> chutes, et fioles bues, Infusion comprise, depuis l'entrée ; None dès qu'un combat joué dehors ne l'a pas dit
        self.fought = 0.0                  # secondes de combat depuis l'entrée, défaites comprises ; None dès qu'une panne en a caché une partie
        self.begun = 0                     # combats commencés depuis l'entrée, même fuis ou coupés par une panne
        self.oath = None                   # serment juré par tout le groupe à la porte
        self.defeats = 0                   # défaites de cette expédition : le donjon finit par rejeter le groupe


class Expeditions:
    def __init__(self, world, truces, ref):
        self.w, self.truces, self.ref = world, truces, ref
        self.runs, self.inside = {}, {}
        self.consents = {}                         # personnage -> (donjon, groupe, heure limite, serment ou None)
        truces.moved = self.moved
        self.locks, self.failures = {}, {}
        self.cleared, self.recited = {}, {}        # personnage -> donjons finis ; finis en mode récit
        self.ledger = LootLedger(ref, world.rng)
        self.ledger.assign = lambda table, key, value: world.assign(table, key, value)
        self.hunt = None                           # usure et réparation, posé par Game
        self.belt = None                           # fioles et remèdes, posé par Game
        self.falls = self.flares = None            # baluchons et fusées, posés par Game
        self.outcomes = {}                         # choix de serveur -> issue, une fois pour toutes
        self.firsts = Firsts(world, ref)
        self.ended = lambda run: None              # posé par Game : donjon fini, une fois, dans la même opération que la récompense
        self.oaths = lambda dungeon_id: ()         # posé par Game : serments qu'on peut jurer devant cette porte
        self.temper = lambda run, stats: stats     # posé par Game : statistiques avec lesquelles on se bat dans cette expédition
        self.entering = lambda who: None           # posé par Game : ferme ce qu'on ne fait pas dans un donjon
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

    def companion(self, dungeon_id):
        """Qui accompagne une personne seule en mode récit, dans le donjon tel que la ville l'a rendu. None : personne, ou rien n'est décidé."""
        d = self.ref.dungeons[dungeon_id]
        if d["story_mode"] is None or self.rooms(dungeon_id) is None:
            return None
        by = d.get("versions")
        version = by["others"].get(self.outcomes[by["choice_id"]], {}) if by else {}
        return version.get("companion_npc_id", d["story_mode"]["companion_npc_id"])

    # -- demandes du client -----------------------------------------------------
    def ready(self, actor, dungeon_id, oath=None):
        """Accepte d'entrer avec son groupe actuel, sous ce serment ou sans serment. Sans cet accord, personne ne peut y emmener quelqu'un."""
        need(dungeon_id in self.ref.dungeons, "Donjon inconnu")
        need(oath is None or oath in self.oaths(dungeon_id), "Personne ne peut jurer cela ici")
        party = self.truces.party_of.get(actor)
        need(party is not None, "Tu n’as pas de groupe")
        self.w.assign(self.consents, actor, (dungeon_id, party, self.w.now + READY_H, oath))

    def unready(self, actor):
        """Retire son accord."""
        self.w.assign(self.consents, actor, None)

    def _agrees(self, who, dungeon_id):
        dungeon, party, until, _ = self.consents.get(who, (None, None, 0, None))
        return dungeon == dungeon_id and party == self.truces.party_of.get(who) and self.w.now < until

    def enter(self, actor, dungeon_id, story, oath=None):
        d = self.ref.dungeons.get(dungeon_id)
        need(d is not None, "Donjon inconnu")
        rooms = self.rooms(dungeon_id)
        need(rooms is not None, "La ville n’a pas encore décidé de ce qu’il y aurait ici")
        members = [actor] if story else self._party(actor)
        need(not self.barred(dungeon_id, members), "Cette porte demande le niveau %d à chaque personne" % d["door"].get("min_level", 0))
        need(oath is None or not story and oath in self.oaths(dungeon_id), "Personne ne peut jurer cela ici")
        zone = self.truces.entered.get(actor, (None,))[0]
        need(zone in d["entrance_zone_ids"], "L’entrée n’est pas dans cette zone")
        need(self.truces.calm(actor, 10), "Impossible en combat")
        if story:
            mode = d["story_mode"]
            need(mode is not None, "Ce donjon n’a pas de mode récit")
            need(self.failures.get((actor, dungeon_id), 0) >= mode["after_failures"], "Le mode récit s’ouvre après %d échecs" % mode["after_failures"])
        need(all(p not in self.inside for p in members), "Quelqu’un est déjà dans un donjon")
        need(all(self.hunt.fit(p) for p in members), "Il faut d’abord réparer l’équipement")
        need(d["group_min"] <= len(members) <= d["group_max"], "Il faut être de %d à %d" % (d["group_min"], d["group_max"]))
        need(all(self.truces.entered.get(p, (None,))[0] == zone for p in members), "Tout le groupe doit être devant l’entrée")
        need(all(self._agrees(p, dungeon_id) for p in members if p != actor), "Chaque personne du groupe doit se dire prête")
        need(all(self.consents[p][3] == oath for p in members if p != actor), "Le groupe n’a pas juré la même chose")
        need(all(self.truces.calm(p, 10) for p in members), "Quelqu’un du groupe est encore en combat")
        run = Run(self.w.serial("d"), dungeon_id, tuple(members), story, self.w.now, rooms, zone)
        run.oath = oath
        # Le butin se décide à l'entrée : on peut aider tous les jours, être payé une fois.
        run.paid = frozenset() if story else frozenset(p for p in members if not self.locked(p, dungeon_id))
        self.w.assign(self.runs, run.id, run)
        for p in members:
            self.w.assign(self.inside, p, run.id)
            self.w.assign(self.consents, p, None)
            self.entering(p)
        self.flares.entered(run)
        return run.id

    def barred(self, dungeon_id, members):
        """Personnes trop jeunes pour une porte scellée. Une porte ouverte laisse entrer n'importe qui, à ses risques."""
        door = self.ref.dungeons[dungeon_id]["door"]
        return [p for p in members if door["kind"] == "sealed" and self.w.levels.get(p, 1) < door["min_level"]]

    def danger(self, dungeon_id, members):
        """De 0 (à ta portée) à 4 (sans retour), et les rôles qui manquent. Un avertissement honnête, jamais une interdiction."""
        d = self.ref.dungeons[dungeon_id]
        roles = {role for p in members for role in self.ref.classes[self.sheet(p)["class_id"]]["roles"]}
        missing = [role for role in ("protection", "healing") if role not in roles]
        short = d["recommended_level"] - sum(self.w.levels.get(p, 1) for p in members) / len(members)
        score = max(0, 2 * (d["group_target"] - len(members)) - 1)
        # Poids lus dans les combats simulés : sans soin, presque personne ne passe ; sans protection, rarement ; très au-dessus du niveau, une personne seule a sa chance.
        score += (3 * ("healing" in missing) + 2 * ("protection" in missing) if len(members) > 1 else 1) + (short if short > 0 else short / 3)
        return max(0, min(4, int(score + .5))), missing

    def omen(self, actor, dungeon_id):
        """Tout ce que montre la porte avant d'entrer : annonce, exigences, danger pour ce groupe-ci, et la stèle."""
        d = self.ref.dungeons.get(dungeon_id)
        need(d is not None, "Donjon inconnu")
        members = self._party(actor)
        danger, missing = self.danger(dungeon_id, members)
        return {"dungeon": dungeon_id, "door": d["door"], "level": d["recommended_level"], "size": (d["group_min"], d["group_target"], d["group_max"]),
                "herald": d["herald"], "danger": danger, "warning": self.ref.raw["dungeons"]["danger"][danger], "missing": missing, "barred": self.barred(dungeon_id, members), "open": self.rooms(dungeon_id) is not None, "oaths": tuple(self.oaths(dungeon_id)),
                "party": [{"who": p, "level": self.w.levels.get(p, 1), "class": self.sheet(p)["class_id"], "ready": p == actor or self._agrees(p, dungeon_id), "oath": self.consents[p][3] if self._agrees(p, dungeon_id) else None,
                           "paid": not self.locked(p, dungeon_id)} for p in members],
                "stone": self.firsts.stone(dungeon_id), "breaths": self.falls.r["dungeon_breaths"], "risk": self.falls.risk(actor, d["zone_id"])}

    def leave(self, actor):
        rid = self.inside.get(actor)
        need(rid is not None, "Tu n’es dans aucun donjon")
        need(self.runs[rid].fight is None, "Impossible pendant un combat")
        self._out(actor)

    def room(self, who):
        """Donjon et salle atteinte. Pendant un combat, aucune salle : on ne ramasse rien."""
        run = self.runs.get(self.inside.get(who))
        return run and (run.dungeon, run.index if run.fight is None else -1)

    @staticmethod
    def holder(run):
        return "d:" + run.id

    def _out(self, who):
        """Une personne n'est plus dans le donjon : ni victoire, ni butin, ni place pour elle."""
        run = self.runs[self.inside[who]]
        self.w.touch(run)
        self.w.assign(self.inside, who, None)
        self.flares.left(run, who)
        fighting = run.fight is not None
        run.present = run.present - {who}
        if who in run.belts:                       # partir en plein combat perd ce qu'on portait
            items = run.belts.pop(who)
            run.dosed = self.belt.unpack(self.holder(run), who, items, tuple(items.values())) or run.dosed
        if fighting and not run.story:             # fuir par la porte de derrière, c'est tomber
            self.falls.defeated([who], run.dungeon, run.zone, run.index)
        if not run.present and run.over is None:
            run.over, run.fight, run.uids = "left", None, {}

    # -- faits du serveur -------------------------------------------------------
    def moved(self, who, zone_id):
        """Appelé par les trêves à chaque changement de zone. Partir en plein combat s'use comme une défaite."""
        rid = self.inside.get(who)
        if rid is None or self.runs[rid].zone == zone_id:
            return
        run = self.runs[rid]
        if run.fight is not None:
            self.hunt.wear(who, 0, 1)
            if type(run.fight) is not str:
                for uid in [u for u, name in run.uids.items() if name == who]:
                    self.w.after(lambda fight=run.fight, uid=uid: fight.withdraw(uid))      # le moteur ne sait pas revenir en arrière
        self._out(who)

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
        hp *= run.rooms[run.index].get("hp_mult", 1)
        self.w.touch(run)
        run.began = self.w.now
        run.begun += 1
        run.fighters = run.present
        run.belts = self.belt.pack(self.holder(run), sorted(run.present), run.dosed)
        if outside:
            run.fight, run.uids = self.w.serial("f"), {}
            return {"fight": run.fight, "encounter": run.rooms[run.index]["id"], "arena": d["arena_radius_m"], "potions": d["potions_per_encounter"], "players": sorted(run.present), "belts": {p: dict(b) for p, b in run.belts.items()},
                    "spawn": [(row["creature_id"], row["count"]) for row in spawn], "hp_mult": hp, "power_mult": power, "rule": deepcopy(run.rooms[run.index].get("rule"))}
        fight = Combat(self.ref, self.w.rng.seed(), arena=d["arena_radius_m"])
        fight.set_room(run.rooms[run.index].get("rule"), hp, power)
        run.uids = {}
        for i, who in enumerate(sorted(run.present)):
            u = fight.add_player(self.temper(run, self.sheet(who)), -9, (i - (len(run.present) - 1) / 2) * 2, potions=1 if "flask" in run.belts.get(who, {}) else d["potions_per_encounter"], **run.belts.get(who, {}))
            run.uids[u.uid] = who
        n = 0
        for row in spawn:
            for _ in range(row["count"]):
                n += 1
                fight.add_creature(self.ref.creature(row["creature_id"], hp_mult=hp, power_mult=power), 3 + n % 2, (n // 2) * (3 if n % 2 else -3))
        run.fight = fight
        return fight

    def broken(self, rid, fight=None):
        """Le combat s'est arrêté sans issue : serveur de zone perdu, moteur refermé. Appelé par le serveur, jamais par un client.
        Chacun retrouve sa ceinture, sans usure ni défaite, et la même rencontre se rejoue. Ce qui s'y est passé reste inconnu."""
        run = self.runs[rid]
        need(run.fight is not None and (type(run.fight) is not str or run.fight == fight), "Aucun combat en cours")
        self.w.touch(run)
        for p, items in sorted(run.belts.items()):
            self.belt.unpack(self.holder(run), p, items, ())
        run.fight, run.uids, run.belts = None, {}, {}
        run.fallen = run.drunk = run.fought = None

    def settle(self, rid, fight=None, won=None, seconds=None, drunk=None, tally=None):
        """Lit l'issue dans le moteur, puis avance, recule ou récompense.

        Pour un combat joué dehors, le serveur de zone donne l'identifiant reçu de `begin`, l'issue et la durée.
        L'identifiant ne sert qu'une fois : un message en double ou en retard est refusé. `drunk` : ce que chacun a bu de sa
        ceinture, {personnage: [objets]}. Obligatoire dès que quelqu'un portait quelque chose, même vide.
        `tally` : {personnage: [chutes, fioles bues]} pour chaque personne encore là, Infusion comprise. Facultatif ; sans lui,
        l'expédition ne sait plus dire que personne n'est tombé ou n'a bu.
        Qui est parti pendant le combat peut y figurer : ses chutes comptent, et sa ceinture a déjà été réglée à son départ."""
        run = self.runs[rid]
        need(run.fight is not None, "Aucun combat en cours")
        if type(run.fight) is str:
            need(fight == run.fight and type(won) is bool and type(seconds) in (int, float) and 0 <= seconds < 86400, "Issue invalide")
            need(drunk is not None or not run.belts, "Il manque ce qui a été bu")
            drunk = {} if drunk is None else drunk
            need(tally is None or type(tally) is dict and run.present <= set(tally) <= run.fighters and all(type(row) in (list, tuple) and len(row) == 2 and all(type(n) is int and 0 <= n < 10000 for n in row) for row in tally.values()), "Issue invalide")
            need(type(drunk) is dict and all(type(items) in (list, tuple) for items in drunk.values()), "Issue invalide")
            drunk = {p: items for p, items in drunk.items() if p not in run.fighters - run.present}
            need(all(p in run.belts and set(items) <= set(run.belts[p].values()) for p, items in drunk.items()), "Issue invalide")
            need(tally is None or all(tally[p][1] >= len(items) for p, items in drunk.items() if p in tally), "Issue invalide")
        else:
            need(fight is won is seconds is drunk is tally is None and run.fight.outcome() is not None, "Le combat n’est pas fini")
            won, seconds = run.fight.outcome() == "victory", run.fight.now
            units = {who: run.fight.units[uid] for uid, who in run.uids.items() if who in run.belts}
            tally = {who: (run.fight.units[uid].falls, run.fight.units[uid].drinks) for uid, who in run.uids.items()}
            drunk = {who: [i for i, left in ((u.flask, u.potions), (u.remedy, u.remedies)) if left < 1] for who, u in units.items()}
        d = self.ref.dungeons[run.dungeon]
        self.w.touch(run)
        if run.fought is not None:
            run.fought += seconds
        if tally is None:
            run.fallen = run.drunk = None
        elif run.fallen is not None:
            run.fallen, run.drunk = ({p: old.get(p, 0) + tally.get(p, (0, 0))[i] for p in {*old, *tally}} for i, old in enumerate((run.fallen, run.drunk)))
        spawn = run.rooms[run.index]["spawn"]
        for p in run.present:
            self.hunt.wear(p, seconds / 3600, 0 if won else 1)
        for p, items in sorted(run.belts.items()):
            run.dosed = self.belt.unpack(self.holder(run), p, items, drunk.get(p, ())) or run.dosed
        run.fight, run.uids, run.belts = None, {}, {}
        if not won:
            run.defeats += 1
            for p in run.present:
                key = (p, run.dungeon)
                self.w.assign(self.failures, key, self.failures.get(key, 0) + 1)
            if not run.story and run.defeats >= self.falls.r["dungeon_breaths"]:
                run.over = "lost"
                self.falls.defeated(sorted(run.present), run.dungeon, run.zone, run.index)
                self.flares.over(run, False)
                for p in run.present:
                    self.w.assign(self.inside, p, None)
            run.index = run.checkpoint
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
            if not run.story:              # l'heure du dernier coup, et non celle du message : un serveur lent ne vole la place de personne
                self.firsts.record(run, min(self.w.now, run.began + seconds / 3600), {p: self.sheet(p)["class_id"] for p in run.present})
            self.flares.over(run, True)
            for p in run.present:
                table = self.recited if run.story else self.cleared
                self.w.assign(table, p, table.get(p, frozenset()) | {run.dungeon})
                self.w.assign(self.inside, p, None)
                self.hunt.served(p)
            self.ended(run)
        elif run.rooms[run.index]["checkpoint"]:
            run.checkpoint = run.index
        # Le premier butin pose le verrou : sortir avant le boss ne le contourne pas.
        for p in run.paid & run.present:
            if not self.locked(p, run.dungeon):
                self.w.assign(self.locks, (p, run.dungeon), self.w.now + d["loot_lock_h"])
        return found
