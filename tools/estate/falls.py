"""Tomber : le baluchon laissé sur place, et comment on le reprend.

Un personnage garde toujours son niveau, ses techniques, son or et ce qui dort
dans un coffre. Ce qu'il portait reste là où il est tombé, noué chez « k:id ».
En frontière, lui seul peut le dénouer. Là où l'on se bat entre joueurs, le
baluchon est à qui le dénoue le premier.

Rien ici n'est annoncé par un client : la mort, l'endroit et la distance sont
des faits du serveur. Chaque mort porte un numéro, et ne compte qu'une fois.
"""
from .world import need

SECOND = 1 / 3600


class NoOutfits:
    """Tant que les tenues gagnées n'existent pas : personne n'en porte. Leur module prend cette place, avec ces quatre appels."""
    worn = staticmethod(lambda who: None)          # la tenue gagnée portée, qui tomberait. Ne change rien
    fall = staticmethod(lambda who: None)          # elle tombe : rend son identifiant, ou None
    recover = staticmethod(lambda who, outfit: None)   # son propriétaire l'a reprise
    lose = staticmethod(lambda who, outfit: None)  # le temps est passé, ou quelqu'un d'autre a pris le baluchon


class Falls:
    def __init__(self, world, truces, belt):
        self.w, self.truces, self.belt = world, truces, belt
        self.r = world.rules.falls["fall"]
        self.bundles = {}                          # baluchon -> propriétaire, endroit, contenu, heure limite
        self.hands = {}                            # personnage -> (baluchon, heure où il a commencé, heure où il sera dénoué)
        self.seen = {}                             # numéro de mort -> (heure, ce qui en a été rendu)
        self.kept = set()                          # tenues de départ : prêtées, jamais perdues. Posé par Game
        self.near = lambda who, place, metres: False       # posé par le serveur : est-il à côté ?
        self.wear = lambda who: None               # posé par Game : l'équipement s'use
        self.room = lambda who: None               # posé par Game : (donjon, salle atteinte) hors combat, ou None
        self.gift = lambda a, b, worth: None       # posé par Game : garde la trace de ce qui change de mains
        self.outfits = NoOutfits                   # posé par Game quand les tenues existent
        self.worth = lambda goods: 0               # posé par Game : valeur de référence

    # -- ce que l'on risque --------------------------------------------------------
    def falls(self, item_id):
        """Vrai pour ce qui peut quitter une personne qui tombe. Un achat en argent réel est « protégé » : il ne tombe jamais."""
        row = self.w.rules.items[item_id]
        return row["risk_policy"] == self.r["risk_policy"] and row["tradable"] and item_id not in self.kept

    def carried(self, who):
        return tuple((i, q) for i in self.w.rules.items if (q := self.w.count(who, i)) and self.falls(i))

    def _rule(self, who, zone_id):
        """Règle de la zone pour cette personne, ou None si elle n'y perd rien."""
        zone = self.w.rules.zones.get(zone_id)
        row = zone and self.r["zones"][zone["risk"]]
        return row if row and self.w.levels.get(who, 1) >= row["from_level"] else None

    def risk(self, who, zone_id):
        """Ce que l'écran montre avant de franchir une frontière."""
        need(zone_id in self.w.rules.zones, "Zone inconnue")
        rule, goods = self._rule(who, zone_id), self.carried(who)
        outfit = self.outfits.worn(who) if rule else None
        young = rule is None and self.r["zones"][self.w.rules.zones[zone_id]["risk"]] is not None
        return {"loses": rule is not None and bool(goods or outfit), "goods": goods if rule else (), "outfit": outfit, "worth": self.worth(goods) if rule else 0, "young": young, "others": bool(rule and rule["others"]),
                "keep_h": rule["keep_h"] if rule else 0, "seals": self.w.count(who, self.r["seal_item"]), "waiting": self.of(who)}

    def of(self, who):
        """Baluchons de cette personne, le plus ancien d'abord."""
        return [{"id": k, "place": b["place"], "goods": b["goods"], "outfit": b["outfit"], "until": b["until"], "others": b["others"]} for k, b in self.bundles.items() if b["owner"] == who and self.w.now < b["until"]]

    # -- tomber -------------------------------------------------------------------
    def fallen(self, death, who, spot):
        """Fait du serveur : cette personne est morte hors donjon et personne ne l'a relevée. `death` : numéro unique de cette mort.

        Rend où elle se réveille. Le même numéro rend la même réponse sans rien reprendre."""
        need(type(death) is str and 0 < len(death) <= 80, "Numéro de mort invalide")
        if death in self.seen:
            return self.seen[death][1]
        return self.w.within(self._fallen, death, who, spot)

    def _fallen(self, death, who, spot):
        zone = self.truces.entered.get(who, (None,))[0]
        need(zone is not None, "Personnage introuvable")
        need(self.room(who) is None, "Dans un donjon, c’est l’expédition qui décide")
        self.wear(who)
        rule = self._rule(who, zone)
        out = {"wake": self.belt.refuge.get(who) or self.r["default_refuge"], **self.drop(who, rule, ("zone", zone, spot))} if rule else {"wake": self.belt.refuge.get(who) or self.r["default_refuge"], "bundle": None, "sealed": False}
        self.w.assign(self.seen, death, (self.w.now, out))
        return out

    def defeated(self, people, dungeon_id, zone_id, room):
        """Fait du serveur : le donjon rejette ces personnes. Leurs affaires attendent devant la salle."""
        return {p: self.drop(p, self._rule(p, zone_id), ("room", dungeon_id, room)) for p in people}

    def drop(self, who, rule, place):
        goods = self.carried(who) if rule else ()
        out = {"bundle": None, "sealed": False}
        if not goods and (rule is None or self.outfits.worn(who) is None):
            return out
        seal = self.r["seal_item"]
        if self.w.count(who, seal):
            self.w.move(who, None, seal, 1, "seal")
            return {**out, "sealed": True}
        mine = [k for k, b in self.bundles.items() if b["owner"] == who]
        for old in mine[:max(0, len(mine) - self.r["open_max"] + 1)]:  # le plus vieux s'en va
            self._gone(old)
        bid = self.w.serial("k")
        for item_id, qty in goods:
            self.w.move(who, "k:" + bid, item_id, qty, "fall")
        self.w.assign(self.bundles, bid, {"owner": who, "place": place, "goods": goods, "outfit": self.outfits.fall(who), "others": rule["others"] and place[0] == "zone", "until": self.w.now + rule["keep_h"]})
        return {**out, "bundle": bid}

    # -- dénouer --------------------------------------------------------------------
    def _reach(self, actor, bid):
        b = self.bundles.get(bid)
        need(b is not None and self.w.now < b["until"] and (b["others"] or b["owner"] == actor), "Il n’y a rien ici pour toi")
        kind, where, spot = b["place"]
        if kind == "room":                         # il faut être revenu jusqu'à cette salle, donc avoir passé les précédentes
            at = self.room(actor)
            need(at is not None and at[0] == where and at[1] >= spot, "Il t’attend plus loin dans le donjon")
        else:
            need(self.room(actor) is None and self.truces.entered.get(actor, (None,))[0] == where and self.near(actor, b["place"], self.r["near_m"]), "Approche-toi")
        return b

    def reach(self, actor, bid):
        """Commence à dénouer. Un coup reçu ou donné interrompt."""
        self._reach(actor, bid)
        need(self.truces.calm(actor, self.r["calm_s"]), "Impossible en combat")
        self.w.assign(self.hands, actor, (bid, self.w.now, self.w.now + self.r["untie_s"] * SECOND))

    def untie(self, actor, bid):
        """Prend tout le baluchon d'un bloc. Le premier qui finit l'emporte ; pour les autres, il n'y a plus rien."""
        held, since, end = self.hands.get(actor, (None, 0, 0))
        b = self._reach(actor, bid)
        need(held == bid, "Commence par dénouer")
        need(self.w.now >= end - 1e-9, "Le nœud tient encore")
        need(self.truces.fighting.get(actor, float("-inf")) < since, "Le combat t’a interrompu")
        for item_id, qty in b["goods"]:
            self.w.move("k:" + bid, actor, item_id, qty, "untie")
        if actor != b["owner"]:
            self.gift(b["owner"], actor, self.worth(b["goods"]))
        if b["outfit"] is not None:                # une tenue est liée à qui l'a gagnée : personne d'autre ne la porte
            (self.outfits.recover if actor == b["owner"] else self.outfits.lose)(b["owner"], b["outfit"])
        self.w.assign(self.hands, actor, None)
        self.w.assign(self.bundles, bid, None)
        return b["goods"]

    # -- faits du serveur -------------------------------------------------------------
    def stirred(self, who):
        """Le personnage a bougé, changé de zone ou perdu connaissance : ses mains lâchent le nœud."""
        self.w.note(self.hands, who, None)

    def lingers(self, who):
        """Heures pendant lesquelles un personnage déconnecté doit rester dans le monde. Couper sa connexion n'est pas une fuite."""
        zone = self.truces.entered.get(who, (None,))[0]
        if zone is None or self.r["zones"][self.w.rules.zones[zone]["risk"]] is None:
            return 0.0
        return max(0.0, self.truces.fighting.get(who, float("-inf")) + self.r["linger_s"] * SECOND - self.w.now)

    def _gone(self, bid):
        """Le temps est passé. Une chose unique revient à son propriétaire : le monde n'en a pas d'autre."""
        b = self.bundles[bid]
        for item_id, qty in b["goods"]:
            back = self.w.rules.items[item_id]["rarity"] in self.r["returns_when_lost"]
            self.w.move("k:" + bid, b["owner"] if back else None, item_id, qty, "fall_back" if back else "fall_lost")
        if b["outfit"] is not None:
            self.outfits.lose(b["owner"], b["outfit"])
        self.w.assign(self.bundles, bid, None)

    def sweep(self):
        """Chaque heure ou plus souvent."""
        for bid in [k for k, b in self.bundles.items() if self.w.now >= b["until"]]:
            self.w.within(self._gone, bid)
        for death in [k for k, (at, _) in self.seen.items() if self.w.now - at > 24]:
            self.w.note(self.seen, death, None)
