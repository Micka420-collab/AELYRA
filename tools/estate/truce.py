"""Trêves : qui peut blesser qui entre joueurs.

Deux verrous indépendants. La zone d'abord : jamais de dégâts entre joueurs en
zone sûre ou en frontière. Le lien ensuite : deux coéquipiers ou deux membres
d'une guilde ne se blessent que si chacun a coupé sa propre protection.
"""
from .world import need

SECOND = 1 / 3600
MEMORY_H = 24                    # temps pendant lequel on se souvient d'un groupe quitté


class Truces:
    def __init__(self, world, guilds):
        self.w, self.guilds, self.r = world, guilds, world.rules.estate["truce"]
        self.party_of = {}       # personnage -> groupe, tenu par le serveur de groupes
        self.parted = {}         # personnage -> {groupe: heure de départ}
        self.open = {}           # (personnage, portée) -> heure où la protection tombe
        self.entered = {}        # personnage -> (zone, heure)
        self.shields = {}        # personnage -> (heure où la protection d'arrivée a été donnée, heure où elle tombe)
        self.fighting = {}       # personnage -> heure du dernier coup, donné ou reçu
        self.moved = lambda who, zone: None      # posé par Game : quitter la zone fait quitter le donjon

    # -- état tenu par le serveur ----------------------------------------------
    def set_party(self, who, party):
        old = self.party_of.get(who)
        if old == party:
            return
        if old is not None:
            self.parted[who] = {**self.recent(self.parted, who, MEMORY_H), old: self.w.now}
        if party is None:
            self.party_of.pop(who, None)
        else:
            self.party_of[who] = party

    def enter(self, who, zone_id, confirmed=False):
        zone = self.w.rules.zones.get(zone_id)
        need(zone is not None, "Zone inconnue")
        need(confirmed is True or self.r["zone_rules"][zone["risk"]] == "never", "Cette zone autorise le combat entre joueurs : confirme ton entrée")
        self.w.within(self._enter, who, zone_id, self.r["zone_rules"][zone["risk"]] == "consent")

    def _enter(self, who, zone_id, dangerous):
        old = self.entered.get(who, (None,))[0]
        self.w.assign(self.entered, who, (zone_id, self.w.now))
        if dangerous and old != zone_id:           # une protection par arrivée, pas une par aller-retour
            given = self.shields.get(who, (float("-inf"),))[0]
            if self.w.now - given >= self.r["entry_protection_every_s"] * SECOND and self.calm(who, self.r["entry_protection_calm_s"]):
                self.w.assign(self.shields, who, (self.w.now, self.w.now + self.r["entry_protection_s"] * SECOND))
        if old != zone_id:
            self.moved(who, zone_id)

    def calm(self, who, seconds):
        """Vrai si cette personne n'a ni donné ni reçu de coup depuis ce temps."""
        return self.w.now - self.fighting.get(who, float("-inf")) >= seconds * SECOND - 1e-9

    def struck(self, who=None, target=None):
        """Un coup met les deux en combat. Il retire la protection d'arrivée de qui le donne, jamais de qui le reçoit.

        Une créature n'est pas un personnage : le serveur met None à sa place."""
        for one in (who, target):
            if one is not None:
                self.w.note(self.fighting, one, self.w.now)
        if who is not None and who in self.shields:
            self.w.note(self.shields, who, (self.shields[who][0], float("-inf")))

    def watch(self, events, names):
        """Lit les coups dans les événements du moteur : `names` associe chaque uid à son personnage, les créatures n'y sont pas."""
        for e in events:
            if e["kind"] in ("damage", "guard", "evade") and e["uid"] != e["source"]:
                self.struck(names.get(e["source"]), names.get(e["uid"]))

    # -- choix du joueur ------------------------------------------------------
    def set_damage(self, actor, scope, on):
        """Autorise (True) ou refuse (False) les dégâts avec son équipe ou sa guilde."""
        need(scope in self.r["scopes"] and type(on) is bool, "Réglage inconnu")
        if not on:
            self.open.pop((actor, scope), None)
            return
        need(self.calm(actor, self.r["enable_delay_s"]), "Impossible en combat")
        self.open.setdefault((actor, scope), self.w.now + self.r["enable_delay_s"] * SECOND)

    def _open(self, who, scope):
        return self.w.now >= self.open.get((who, scope), float("inf"))

    def recent(self, log, who, hours):
        """Groupes quittés depuis moins de ce temps."""
        return {g: at for g, at in log.get(who, {}).items() if self.w.now - at < hours}

    def _recent(self, log, a, b, groups):
        """Alliés il y a un instant : l'un des deux, ou les deux, viennent de partir."""
        ga, gb = ({groups.get(x), *self.recent(log, x, self.r["former_ally_s"] * SECOND)} - {None} for x in (a, b))
        return bool(ga & gb)

    def may_hurt(self, a, b):
        """Décision unique, symétrique, demandée par le moteur de combat."""
        if a == b or a not in self.entered or b not in self.entered:
            return False
        if self.entered[a][0] != self.entered[b][0] or not self.opponents(a, b):
            return False
        if any(self.w.now < self.shields.get(x, (0, 0))[1] - 1e-9 for x in (a, b)):
            return False
        return bool(self.links(a, b)) or not (self._recent(self.parted, a, b, self.party_of) or self._recent(self.guilds.left, a, b, self.guilds.of))

    def opponents(self, a, b):
        """Vrai si l'un des deux est là où l'on se bat entre joueurs et que rien ne les protège l'un de l'autre.

        La protection d'arrivée n'y change rien : elle retarde les coups, pas l'adversité."""
        zones = [self.entered[x][0] for x in (a, b) if x in self.entered]
        if all(self.r["zone_rules"][self.w.rules.zones[z]["risk"]] != "consent" for z in zones):
            return False
        # Tous les liens doivent être ouverts des deux côtés : le plus protecteur gagne.
        return all(self._open(who, scope) for scope in self.links(a, b) for who in (a, b))

    def links(self, a, b):
        """Ce qui lie deux personnages en ce moment : équipe, guilde, les deux ou rien."""
        links = []
        if self.party_of.get(a) is not None and self.party_of.get(a) == self.party_of.get(b):
            links.append("party")
        if self.guilds.of.get(a) is not None and self.guilds.of.get(a) == self.guilds.of.get(b):
            links.append("guild")
        return links

    def bind(self, fight, names):
        """Relie un combat : `names` associe chaque uid au personnage qui le possède."""
        fight.versus = lambda x, y: self.may_hurt(names[x], names[y])
        fight.friends = lambda x, y: bool(self.links(names[x], names[y]))
