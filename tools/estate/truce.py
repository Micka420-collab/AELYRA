"""Trêves : qui peut blesser qui entre joueurs.

Deux verrous indépendants. La zone d'abord : jamais de dégâts entre joueurs en
zone sûre ou en frontière. Le lien ensuite : deux coéquipiers ou deux membres
d'une guilde ne se blessent que si chacun a coupé sa propre protection.
"""
from .world import need

SECOND = 1 / 3600


class Truces:
    def __init__(self, world, guilds):
        self.w, self.guilds, self.r = world, guilds, world.rules.estate["truce"]
        self.party_of = {}       # personnage -> groupe, tenu par le serveur de groupes
        self.parted = {}         # personnage -> {groupe: heure de départ}
        self.open = {}           # (personnage, portée) -> heure où la protection tombe
        self.entered = {}        # personnage -> (zone, heure, a attaqué)
        self.fighting = {}       # personnage -> heure du dernier coup

    # -- état tenu par le serveur ----------------------------------------------
    def set_party(self, who, party):
        old = self.party_of.get(who)
        if old == party:
            return
        if old is not None:
            self.parted[who] = {**self._fresh(self.parted, who), old: self.w.now}
        if party is None:
            self.party_of.pop(who, None)
        else:
            self.party_of[who] = party

    def enter(self, who, zone_id, confirmed=False):
        zone = self.w.rules.zones.get(zone_id)
        need(zone is not None, "Zone inconnue")
        need(confirmed is True or self.r["zone_rules"][zone["risk"]] == "never", "Cette zone autorise le combat entre joueurs : confirme ton entrée")
        self.entered[who] = (zone_id, self.w.now, False)

    def struck(self, who):
        """Un coup donné met en combat et retire la protection d'arrivée."""
        self.fighting[who] = self.w.now
        if who in self.entered:
            zone, at, _ = self.entered[who]
            self.entered[who] = (zone, at, True)

    # -- choix du joueur ------------------------------------------------------
    def set_damage(self, actor, scope, on):
        """Autorise (True) ou refuse (False) les dégâts avec son équipe ou sa guilde."""
        need(scope in self.r["scopes"] and type(on) is bool, "Réglage inconnu")
        if not on:
            self.open.pop((actor, scope), None)
            return
        need(self.w.now - self.fighting.get(actor, -9) >= self.r["enable_delay_s"] * SECOND, "Impossible en combat")
        self.open.setdefault((actor, scope), self.w.now + self.r["enable_delay_s"] * SECOND)

    def _open(self, who, scope):
        return self.w.now >= self.open.get((who, scope), float("inf"))

    def _fresh(self, log, who):
        """Groupes quittés depuis trop peu de temps pour se retourner contre eux."""
        limit = self.r["former_ally_s"] * SECOND
        return {g: at for g, at in log.get(who, {}).items() if self.w.now - at < limit}

    def _recent(self, log, a, b, groups):
        """Alliés il y a un instant : l'un des deux, ou les deux, viennent de partir."""
        ga, gb = ({groups.get(x), *self._fresh(log, x)} - {None} for x in (a, b))
        return bool(ga & gb)

    def may_hurt(self, a, b):
        """Décision unique, symétrique, demandée par le moteur de combat."""
        if a == b or a not in self.entered or b not in self.entered:
            return False
        (za, ta, fa), (zb, tb, fb) = self.entered[a], self.entered[b]
        if za != zb or self.r["zone_rules"][self.w.rules.zones[za]["risk"]] != "consent":
            return False
        grace = self.r["entry_protection_s"] * SECOND
        if (self.w.now - ta < grace and not fa) or (self.w.now - tb < grace and not fb):
            return False
        links = self.links(a, b)
        if links:
            # Tous les liens doivent être ouverts des deux côtés : le plus protecteur gagne.
            return all(self._open(who, scope) for scope in links for who in (a, b))
        return not (self._recent(self.parted, a, b, self.party_of) or self._recent(self.guilds.left, a, b, self.guilds.of))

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
