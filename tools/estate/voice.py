"""Voix de proximité : qui entend qui, et à quel volume.

Le serveur vocal ne transmet un paquet qu'aux personnes rendues par `listeners`.
Un client modifié ne peut donc pas écouter à travers la carte : il ne reçoit
rien. Aucune fonction de ce module n'enregistre ni ne transporte de son.
"""
from bisect import insort
from math import floor, hypot, isfinite

from .world import need

SECOND = 1 / 3600


class Places(dict):
    """Personnage -> (instance, x, y), rangé en cases pour ne regarder que les voisins.

    Une position illisible reste notée, mais n'entre dans aucune case : cette personne n'entend rien et n'est pas entendue."""

    def __init__(self, size):
        super().__init__()
        self.size, self.cells = size, {}

    def cell(self, spot):
        instance, x, y = spot
        return (instance, floor(x / self.size), floor(y / self.size)) if isfinite(x) and isfinite(y) else None

    def _drop(self, who):
        cell = self.cell(dict.__getitem__(self, who)) if who in self else None
        if cell is not None:
            rows = self.cells[cell]
            rows.discard(who)
            if not rows:
                del self.cells[cell]

    def __setitem__(self, who, spot):
        cell = self.cell(spot)
        self._drop(who)
        super().__setitem__(who, spot)
        if cell is not None:
            self.cells.setdefault(cell, set()).add(who)

    def __delitem__(self, who):
        self._drop(who)
        super().__delitem__(who)

    def pop(self, who, *default):
        self._drop(who)
        return super().pop(who, *default)

    def update(self, rows):
        for who, spot in dict(rows).items():
            self[who] = spot

    def clear(self):
        super().clear()
        self.cells.clear()

    def setdefault(self, *_):
        raise TypeError("Écris la position avec place[personne] = (instance, x, y)")

    popitem = __ior__ = setdefault

    def around(self, who):
        """Groupes de personnes dans la case de `who` et les huit autour."""
        cell = self.cell(self[who]) if who in self else None
        if cell is None:
            return ()
        instance, cx, cy = cell
        return [rows for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (rows := self.cells.get((instance, cx + dx, cy + dy)))]


class Voice:
    def __init__(self, world, truces):
        self.w, self.truces, self.r = world, truces, world.rules.voice["rules"]
        self.modes = {m["id"]: m for m in self.r["modes"]}
        self.on, self.foes = {}, {}                # réglages, absents = refus
        self.muted, self.blocked = {}, {}          # personnage -> personnes coupées ; bloquées
        # Portée et plein volume de chaque voix, selon le danger de la zone.
        self.spans = {(m, risk): (row["range_m"] * k, row["full_m"] * k) for m, row in self.modes.items() for risk, k in self.r["zone_mult"].items()}
        self.place = Places(max(reach for reach, _ in self.spans.values()))      # tenu par le serveur
        self.talking = {}                          # personnage -> (mode, depuis)
        self.shouted = {}
        self.heard = {}                            # personne qui écoute -> {voix: dernière heure}
        self.reports = {}                          # compte signalé -> signalements encore récents
        self.filed = {}                            # compte qui signale -> heures de ses signalements
        self.silenced = {}                         # compte -> heure où sa voix revient
        self.account = lambda who: who             # posé par Game : personnage -> compte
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
        need(not self._silent(actor), "Ta voix est coupée pour le moment")
        row = self.modes[mode]
        if "cooldown_s" in row:
            need(self._risk(actor) in self.r["shout_zones"], "On ne crie pas ici")
            need(self.w.now - self.shouted.get(actor, -9) >= row["cooldown_s"] * SECOND, "Reprends ton souffle")
            self.w.assign(self.shouted, actor, self.w.now)
        self.w.assign(self.talking, actor, (mode, self.w.now))

    def hush(self, actor):
        self.w.assign(self.talking, actor, None)

    def _silent(self, who):
        return self.w.now < self.silenced.get(self.account(who), 0)

    def _risk(self, who):
        zone = self.truces.entered.get(who)
        return self.w.rules.zones[zone[0]]["risk"] if zone else "safe"

    # -- acheminement ----------------------------------------------------------------
    def _source(self, speaker):
        """D'où vient cette voix et jusqu'où elle porte, ou None si personne ne peut l'entendre."""
        talk = self.talking.get(speaker)
        spot = talk and self.place.get(speaker)
        if not spot or not self.on.get(speaker) or self._silent(speaker):
            return None
        mode, since = talk
        if "max_s" in self.modes[mode] and self.w.now - since > self.modes[mode]["max_s"] * SECOND:
            return None
        return (*spot, *self.spans[mode, self._risk(speaker)])

    @staticmethod
    def _loud(source, here):
        """Volume dû à la seule distance, et distance. C'est le plus fort que cette voix puisse être."""
        instance, x, y, reach, full = source
        far = hypot(x - here[1], y - here[2])
        if instance != here[0] or not far < reach:         # une distance illisible n'est jamais plus petite
            return 0.0, far
        return (1.0 if far <= full else round(((reach - far) / (reach - full)) ** 2, 4)), far

    def _permits(self, speaker, listener):
        """Réglages de la personne qui écoute, blocages et camps."""
        if speaker == listener or not self.on.get(listener):
            return False
        if speaker in self.muted.get(listener, ()) or speaker in self.blocked.get(listener, ()) or listener in self.blocked.get(speaker, ()):
            return False
        return bool(self.foes.get(speaker) and self.foes.get(listener)) or not self.truces.opponents(speaker, listener)

    def gain(self, speaker, listener):
        """Volume de 0 à 1. Zéro veut dire : aucun paquet envoyé."""
        here, source = self.place.get(listener), self._source(speaker)
        loud = self._loud(source, here)[0] if here and source else 0.0
        return round(loud * self.r["wall_mult"] ** self.walls(speaker, listener), 4) if loud and self._permits(speaker, listener) else 0.0

    def mixes(self, listeners):
        """Une passe complète : la portée de chaque voix n'est calculée qu'une fois."""
        sources = {}
        return {who: self.mix(who, sources) for who in listeners}

    def mix(self, listener, sources=None):
        """Voix envoyées à cette personne : les plus fortes, en nombre limité ; à volume égal, les plus proches.

        Les droits et les murs coûtent cher : on ne les regarde que pour les voix qui peuvent encore compter."""
        if not self.on.get(listener):
            return []
        here, near, sources = self.place.get(listener), [], {} if sources is None else sources
        for rows in self.place.around(listener):
            for s in (rows if len(rows) <= len(self.talking) else self.talking.keys() & rows):
                if s not in sources:
                    sources[s] = self._source(s)
                if sources[s] is None:
                    continue
                loud, far = self._loud(sources[s], here)
                if loud > .01:
                    near.append((-loud, far, s))
        near.sort()
        most, found = self.r["speakers_max"], []
        for bound, far, s in near:
            if len(found) >= most and (bound, far) >= found[most - 1][:2]:
                break                              # même sans mur, celle-ci ne passerait pas devant les voix gardées
            if self._permits(s, listener):
                volume = round(-bound * self.r["wall_mult"] ** self.walls(s, listener), 4)
                if volume > .01:
                    insort(found, (-volume, far, s))
        rows = [(s, -volume) for volume, _, s in found[:most]]
        limit = self.w.now - self.r["report_window_s"] * SECOND
        heard = {s: at for s, at in self.heard.get(listener, {}).items() if at >= limit}
        heard.update((s, self.w.now) for s, _ in rows)
        if heard:
            self.heard[listener] = heard
        else:
            self.heard.pop(listener, None)
        return rows

    # -- signalement -------------------------------------------------------------------
    def report(self, actor, who):
        """Signale une voix entendue. Cinq personnes sans lien suffisent à la couper une heure.

        Tout se compte par compte : changer de personnage n'ajoute pas de voix et ne rend pas la sienne."""
        last = self.heard.get(actor, {}).get(who)
        need(last is not None and self.w.now - last <= self.r["report_window_s"] * SECOND, "Tu ne l’as pas entendue récemment")
        window = self.r["reports_window_h"]
        me, them = self.account(actor), self.account(who)
        need(me != them, "C’est ta propre voix")
        filed = tuple(at for at in self.filed.get(me, ()) if self.w.now - at < window)
        need(len(filed) < self.r["reports_per_day"], "Trop de signalements aujourd’hui")
        rows = tuple(r for r in self.reports.get(them, ()) if self.w.now - r[2] < window)
        need(all(r[0] != me for r in rows), "Tu l’as déjà signalée")
        # Une guilde ou un groupe entier compte pour une seule voix, même s'il vient de se séparer : pas de meute.
        t = self.truces
        ties = frozenset([("p", g) for g in (t.party_of.get(actor), *t.recent(t.parted, actor, window)) if g is not None] +
                         [("g", g) for g in (t.guilds.of.get(actor), *t.recent(t.guilds.left, actor, window)) if g is not None])
        rows += ((me, ties, self.w.now),)
        self.w.assign(self.filed, me, filed + (self.w.now,))
        self.w.assign(self.reports, them, rows)
        # Un signalement ne sert qu'une fois : après une coupure, il en faut cinq nouveaux.
        cut = self.silenced.get(them, float("-inf")) - self.r["silence_h"]
        if len(independent([r for r in rows if r[2] > cut])) >= self.r["reports_to_silence"]:
            self.w.assign(self.silenced, them, self.w.now + self.r["silence_h"])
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
