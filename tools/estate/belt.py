"""Ceinture : la fiole, le remède et la garde choisis avant un combat, et ce qui se boit sur la route.

Au début d'un combat de donjon, ce qui est à la ceinture quitte le sac et attend
dans l'expédition. À la fin, ce qui a été bu disparaît et le reste revient. On ne
peut donc ni boire deux fois la même fiole, ni la vendre pendant qu'on la boit.
Les effets de combat appartiennent au moteur ; les nombres sont dans `combat.json`.
"""
from .world import need

SECOND = 1 / 3600
SLOTS = ("flask", "remedy")


class Belt:
    def __init__(self, world, truces, combat):
        self.w, self.truces = world, truces
        self.r = combat["potion"]
        self.rows = {r["id"]: r for r in self.r["belt"]}
        self.picked = {}                           # (personnage, emplacement) -> objet
        self.ward = {}                             # personnage -> (affinité, heure de fin)
        self.used = {}                             # (personnage, fiole limitée) -> heure
        self.gifts = {}                            # personnage -> heure de la dernière dose offerte
        self.lasting = {}                          # (personnage, objet de route) -> heure de fin
        self.refuge = {}                           # personnage -> dernière zone sûre traversée
        self.leaving = {}                          # personnage -> heure où il a retourné le sablier
        self.returned = {}                         # personnage -> heure du dernier retour
        self.busy = lambda who: False              # posé par Game : est-il dans un donjon ?

    # -- demandes du joueur -------------------------------------------------------
    def pick(self, actor, slot, item_id):
        """Choisit la fiole ou le remède du prochain combat. Rien remet l'Infusion de Sève, qui ne coûte rien en donjon."""
        need(slot in SLOTS, "Emplacement inconnu")
        if item_id is not None:
            need(self.rows.get(item_id, {}).get("slot") == slot, "Cela ne va pas là")
            self.w.grown(actor, item_id)
            need(item_id == self.r["item_id"] or self.w.count(actor, item_id) > 0, "Tu n’en as pas")
        self.w.assign(self.picked, (actor, slot), None if item_id == self.r["item_id"] else item_id)

    def use(self, actor, item_id):
        """Boit une garde ou un objet de route."""
        ward, road = self.r["wards"]["items"].get(item_id), self.r["travel"].get(item_id)
        need(ward or road, "Cela ne s’utilise pas ainsi")
        self.w.grown(actor, item_id)
        need(self.truces.calm(actor, 10), "Impossible en combat")
        need(self.w.count(actor, item_id) > 0, "Tu n’en as pas")
        if road and "channel_s" in road:
            self._may_return(actor, road)
            self.w.assign(self.leaving, actor, self.w.now)      # le sable ne se perd qu'à l'arrivée
            return
        self.w.move(actor, None, item_id, 1, "drink")
        if ward:
            self.w.assign(self.ward, actor, (ward, self.w.now + self.r["wards"]["minutes"] / 60))
        else:
            self.w.assign(self.lasting, (actor, item_id), self.w.now + road["minutes"] / 60)

    def _may_return(self, who, road):
        need(not self.busy(who), "Impossible depuis un donjon")
        need(self._peaceful(who), "Impossible là où l’on se bat entre joueurs")
        need(self.refuge.get(who) not in (None, self._zone(who)), "Tu es déjà au refuge")
        need(self.w.now - self.returned.get(who, float("-inf")) >= road["every_h"] - 1e-9, "Le sable n’est pas encore redescendu")

    def arrive(self, actor):
        """Finit le retour. Rend la zone où le serveur doit poser le personnage."""
        road, since = self.r["travel"]["way_back"], self.leaving.get(actor)
        need(since is not None, "Le sablier n’est pas retourné")
        need(self.w.now - since >= road["channel_s"] * SECOND - 1e-9, "Le sable remonte encore")
        need(self.truces.fighting.get(actor, float("-inf")) < since, "Le combat t’a interrompu")
        self._may_return(actor, road)
        self.w.move(actor, None, "way_back", 1, "drink")
        self.w.assign(self.leaving, actor, None)
        self.w.assign(self.returned, actor, self.w.now)
        return self.refuge[actor]

    # -- faits du serveur ---------------------------------------------------------
    def crossed(self, who, zone_id):
        """Changement de zone : un refuge se retient, un retour commencé s'annule."""
        self.w.assign(self.leaving, who, None)
        if self.w.rules.zones[zone_id]["risk"] == "safe":
            self.w.assign(self.refuge, who, zone_id)

    def stirred(self, who):
        """Le personnage a bougé : le retour s'annule."""
        self.w.note(self.leaving, who, None)

    def offer(self, who, chapter):
        """Soignerude donne une dose par semaine à qui a fini son chapitre. On n'en porte qu'une."""
        rule, item_id = self.r["once"]["sela_dose"], "sela_dose"
        need(type(chapter) is int and chapter >= rule["after_chapter"], "Soignerude ne te connaît pas encore")
        need(self.w.count(who, item_id) == 0, "Tu en as déjà une")
        need(self.w.now - self.gifts.get(who, float("-inf")) >= rule["gift_every_h"], "Reviens la semaine prochaine")
        self.w.assign(self.gifts, who, self.w.now)
        self.w.move(None, who, item_id, 1, "sela")

    # -- ce que le combat reçoit ----------------------------------------------------
    def _zone(self, who):
        return self.truces.entered.get(who, (None,))[0]

    def _peaceful(self, who):
        zone = self.w.rules.zones.get(self._zone(who))
        return zone is not None and self.truces.r["zone_rules"][zone["risk"]] == "never"

    def _rested(self, who, item_id):
        return self.w.now - self.used.get((who, item_id), float("-inf")) >= self.r["once"].get(item_id, {}).get("every_h", 0)

    def carried(self, who):
        """Ce que cette personne porte vraiment en ce moment, hors donjon. Entre joueurs, seule l'Infusion de Sève marche."""
        out = {s: self.picked.get((who, s)) for s in SLOTS} if self._peaceful(who) else dict.fromkeys(SLOTS)
        return {s: i if i and self.w.count(who, i) > 0 and self._rested(who, i) and self.r["once"].get(i, {}).get("per") != "run" else None for s, i in out.items()}

    def drank(self, who, item_id):
        """Une fiole bue hors donjon, constatée par le serveur de zone."""
        need(item_id == self.r["item_id"] or item_id in self.carried(who).values(), "Cette fiole n’était pas à sa ceinture")
        self.w.move(who, None, item_id, 1, "drink")
        self._mark(who, item_id)

    def _mark(self, who, item_id):
        if "every_h" in self.r["once"].get(item_id, {}):
            self.w.assign(self.used, (who, item_id), self.w.now)

    def pack(self, holder, people, dosed):
        """Sort du sac ce que chacun porte, le temps d'un combat. `dosed` : la dose de ce donjon est déjà bue."""
        out = {}
        for who in people:
            mine = {}
            for slot in SLOTS:
                item_id = self.picked.get((who, slot))
                once = self.r["once"].get(item_id, {}).get("per") == "run"
                if item_id is None or self.w.count(who, item_id) < 1 or not self._rested(who, item_id) or (once and dosed):
                    continue
                dosed = dosed or once              # une seule personne du groupe la porte
                self.w.move(who, holder, item_id, 1, "belt")
                mine[slot] = item_id
            if mine:
                out[who] = mine
        return out

    def unpack(self, holder, who, items, drunk):
        """Rend le reste. Vrai si la dose du donjon a été bue."""
        dosed = False
        for item_id in items.values():
            gone = item_id in drunk
            self.w.move(holder, None if gone else who, item_id, 1, "drink" if gone else "belt")
            if gone:
                self._mark(who, item_id)
                dosed = dosed or self.r["once"].get(item_id, {}).get("per") == "run"
        return dosed

    def prepare(self, who, stats):
        """Applique la garde aux statistiques rendues par Reference.character."""
        affinity, until = self.ward.get(who, (None, 0))
        if affinity is None or self.w.now >= until or not (self.busy(who) or self._peaceful(who)):
            return dict(stats)                     # là où l'on se bat entre joueurs, la garde dort
        taken = dict(stats.get("affinity_taken") or {})
        taken[affinity] = taken.get(affinity, 1) * self.r["wards"]["taken"]
        return {**stats, "affinity_taken": taken}

    def active(self, who, item_id):
        """Vrai tant que dure cet objet de route."""
        return self.w.now < self.lasting.get((who, item_id), 0)
