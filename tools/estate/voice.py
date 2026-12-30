"""Voix de proximité : qui entend qui, et à quel volume.

Le serveur vocal ne transmet un paquet qu'aux personnes rendues par `listeners`.
Un client modifié ne peut donc pas écouter à travers la carte : il ne reçoit
rien. Aucune fonction de ce module n'enregistre ni ne transporte de son.
"""
from .world import need

SECOND = 1 / 3600


class Voice:
    def __init__(self, world, truces):
        self.w, self.truces, self.r = world, truces, world.rules.voice["rules"]
        self.modes = {m["id"]: m for m in self.r["modes"]}
        self.on, self.foes = {}, {}                # réglages, absents = refus
        self.muted, self.blocked = {}, {}          # personnage -> personnes coupées ; bloquées
        self.place = {}                            # personnage -> (instance, x, y), tenu par le serveur
        self.talking = {}                          # personnage -> (mode, depuis)
        self.shouted = {}
        self.heard = {}                            # personne qui écoute -> {voix: dernière heure}
        self.reports, self.silenced = {}, {}
        self.walls = lambda a, b: 0                # murs entre deux personnes, compté par le serveur

    # -- réglages du joueur -----------------------------------------------------
    def set_voice(self, actor, on, foes):
        need(not on or self.w.levels.get(actor, 1) >= self.r["new_character_level"], "La voix s’ouvre au niveau %d" % self.r["new_character_level"])
        self.w.assign(self.on, actor, on or None)
        self.w.assign(self.foes, actor, (on and foes) or None)
        if not on:
            self.w.assign(self.talking, actor, None)

    def set_mute(self, actor, who, on):
        """Je ne l'entends plus. Lui n'en sait rien."""
        self._mark(self.muted, actor, who, on)

    def set_block(self, actor, who, on):
        """Ni l'un ni l'autre ne s'entend plus."""
        self._mark(self.blocked, actor, who, on)

    def _mark(self, table, actor, who, on):
        need(who.startswith("c:") and who != actor, "Personne inconnue")
        now = table.get(actor, frozenset())
        now = now | {who} if on else now - {who}
        need(len(now) <= 500, "Ta liste est pleine")
        self.w.assign(table, actor, now or None)

    def talk(self, actor, mode):
        need(mode in self.modes, "Voix inconnue")
        need(self.on.get(actor) and actor in self.place, "Active d’abord la voix")
        need(self.w.now >= self.silenced.get(actor, 0), "Ta voix est coupée pour le moment")
        row = self.modes[mode]
        if "cooldown_s" in row:
            need(self._risk(actor) in self.r["shout_zones"], "On ne crie pas ici")
            need(self.w.now - self.shouted.get(actor, -9) >= row["cooldown_s"] * SECOND, "Reprends ton souffle")
            self.w.assign(self.shouted, actor, self.w.now)
        self.w.assign(self.talking, actor, (mode, self.w.now))

    def hush(self, actor):
        self.w.assign(self.talking, actor, None)

    def _risk(self, who):
        zone = self.truces.entered.get(who)
        return self.w.rules.zones[zone[0]]["risk"] if zone else "safe"

    # -- acheminement ----------------------------------------------------------------
    def gain(self, speaker, listener):
        """Volume de 0 à 1. Zéro veut dire : aucun paquet envoyé."""
        if speaker == listener or not (self.on.get(speaker) and self.on.get(listener)) or speaker not in self.talking:
            return 0.0
        if speaker not in self.place or listener not in self.place or self.w.now < self.silenced.get(speaker, 0):
            return 0.0
        if speaker in self.muted.get(listener, ()) or speaker in self.blocked.get(listener, ()) or listener in self.blocked.get(speaker, ()):
            return 0.0
        (ia, xa, ya), (ib, xb, yb) = self.place[speaker], self.place[listener]
        if ia != ib:
            return 0.0
        if self.truces.may_hurt(speaker, listener) and not (self.foes.get(speaker) and self.foes.get(listener)):
            return 0.0
        mode, since = self.talking[speaker]
        row = self.modes[mode]
        if "max_s" in row and self.w.now - since > row["max_s"] * SECOND:
            return 0.0
        scale = self.r["zone_mult"][self._risk(speaker)]
        reach, full = row["range_m"] * scale, row["full_m"] * scale
        far = ((xa - xb) ** 2 + (ya - yb) ** 2) ** .5
        if far >= reach:
            return 0.0
        return round(min(1.0, (reach - far) / (reach - full)) ** 2 * self.r["wall_mult"] ** self.walls(speaker, listener), 4)

    def mix(self, listener):
        """Voix envoyées à cette personne : les plus fortes, en nombre limité."""
        rows = sorted(((self.gain(s, listener), s) for s in self.talking), key=lambda r: (-r[0], r[1]))
        rows = [(s, g) for g, s in rows if g > .01][:self.r["speakers_max"]]
        if rows:
            self.heard[listener] = {**self.heard.get(listener, {}), **{s: self.w.now for s, _ in rows}}
        return rows

    # -- signalement -------------------------------------------------------------------
    def report(self, actor, who):
        """Signale une voix entendue. Cinq personnes sans lien suffisent à la couper une heure."""
        last = self.heard.get(actor, {}).get(who)
        need(last is not None and self.w.now - last <= self.r["report_window_s"] * SECOND, "Tu ne l’as pas entendue récemment")
        limit = self.w.now - self.r["reports_window_h"]
        need(sum(at > limit for rows in self.reports.values() for a, _, at in rows if a == actor) < self.r["reports_per_day"], "Trop de signalements aujourd’hui")
        rows = tuple(r for r in self.reports.get(who, ()) if r[2] > limit)
        need(all(r[0] != actor for r in rows), "Tu l’as déjà signalée")
        # Une guilde ou un groupe entier compte pour une seule voix : pas de meute.
        groups = (("p", self.truces.party_of.get(actor)), ("g", self.truces.guilds.of.get(actor)))
        ties = frozenset(g for g in groups if g[1] is not None)
        rows += ((actor, ties, self.w.now),)
        self.w.assign(self.reports, who, rows)
        if len(independent(rows)) >= self.r["reports_to_silence"]:
            self.w.assign(self.silenced, who, self.w.now + self.r["silence_h"])
            self.w.assign(self.talking, who, None)
            return True                            # une personne de l'équipe doit relire
        return False


def independent(rows):
    """Signalements sans groupe ni guilde en commun, choisis dans l'ordre d'arrivée."""
    seen, kept = set(), []
    for row in rows:
        if not seen & row[1]:
            kept.append(row)
            seen |= row[1]
    return kept
