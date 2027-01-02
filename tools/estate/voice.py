"""Voix de proximité, de groupe et de guilde : qui entend qui, et à quel volume.

Le relais vocal (`server/crates/voice`) n'envoie une voix qu'aux personnes que
`mix` désigne. Un client modifié ne peut donc pas écouter à travers la carte :
il ne reçoit rien. Aucune fonction de ce module n'enregistre ni ne transporte
de son. `tests/voice` compare ce module et le relais, cas par cas.
"""
from bisect import insort
from math import floor, hypot, isfinite

from .world import need

SECOND = 1 / 3600


def opened(rules, age=None, parent=()):
    """Canaux de voix ouverts à un compte.

    Seul le service des comptes appelle cette règle : il en tire un permis signé, et le reste du jeu ne connaît jamais l'âge.
    `parent` : les canaux qu'un parent accepte, quand son accord est nécessaire. Un âge inconnu ferme tout."""
    known = type(age) is int and age >= 0
    return tuple(c for c in rules["channels"] if known and (age >= rules["minors"]["open_from"] or c in parent))


class Places(dict):
    """Personnage -> (instance, x, y), ou (instance, x, y, z), rangé en cases pour ne regarder que les voisins.

    Une position illisible reste notée, mais n'entre dans aucune case : cette personne n'entend rien et n'est pas entendue."""

    def __init__(self, size):
        super().__init__()
        self.size, self.cells = size, {}

    def cell(self, spot):
        instance, x, y, *_ = spot
        return (instance, floor(x / self.size), floor(y / self.size)) if all(map(isfinite, spot[1:])) else None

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
        self.channel = {}                          # personnage qui parle à son groupe ou à sa guilde -> lequel ; absent = autour de lui
        self.kept = {}                             # personne qui écoute -> voix proches de la dernière passe
        self.shouted = {}
        self.heard = {}                            # personne qui écoute -> {voix: dernière heure}
        self.reports = {}                          # compte signalé -> signalements encore récents
        self.filed = {}                            # compte qui signale -> heures de ses signalements
        self.silenced = {}                         # compte -> heure où sa voix revient
        self.account = lambda who: who             # posé par Game : personnage -> compte
        self.allowed = lambda who: self.r["channels"]      # canaux que le permis de ce compte ouvre, tenu par le serveur : `opened`
        self.walls = lambda a, b: 0                # murs entre deux personnes, compté par le serveur

    # -- réglages du joueur -----------------------------------------------------
    def set_voice(self, actor, on, foes):
        need(not on or self.w.levels.get(actor, 1) >= self.r["new_character_level"], "La voix s’ouvre au niveau %d" % self.r["new_character_level"])
        self.w.assign(self.on, actor, on or None)
        self.w.assign(self.foes, actor, (on and foes) or None)
        if not on:
            self.hush(actor)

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

    def talk(self, actor, mode, channel="near"):
        """Commence à parler, autour de soi, à son groupe ou à sa guilde. Entre soi, on ne crie ni ne murmure.

        Une voix coupée après des signalements garde son groupe et sa guilde : des inconnus n'y décident rien."""
        need(mode in self.modes and channel in self.r["channels"], "Voix inconnue")
        need(channel in self.allowed(actor), "La voix n’est pas disponible sur ce compte")
        if channel != "near":
            need(self.on.get(actor), "Active d’abord la voix")
            need(self.circle(actor, channel) is not None, "Tu n’as pas de groupe" if channel == "party" else "Tu n’as pas de guilde")
            mode = "speech"
        else:
            need(self.on.get(actor) and actor in self.place, "Active d’abord la voix")
            need(not self._silent(actor), "Ta voix est coupée pour le moment")
            row = self.modes[mode]
            if "cooldown_s" in row:
                need(self._risk(actor) in self.r["shout_zones"], "On ne crie pas ici")
                need(self.w.now - self.shouted.get(actor, -9) >= row["cooldown_s"] * SECOND, "Reprends ton souffle")
                self.w.assign(self.shouted, actor, self.w.now)
        self.w.assign(self.talking, actor, (mode, self.w.now))
        self.w.assign(self.channel, actor, channel if channel != "near" else None)

    def hush(self, actor):
        self.w.assign(self.talking, actor, None)
        self.w.assign(self.channel, actor, None)

    def circle(self, who, channel):
        """Groupe ou guilde de cette personne, relu à chaque passe : un départ coupe tout de suite."""
        return (self.truces.party_of if channel == "party" else self.truces.guilds.of).get(who)

    def _silent(self, who):
        return self.w.now < self.silenced.get(self.account(who), 0)

    def _risk(self, who):
        zone = self.truces.entered.get(who)
        return self.w.rules.zones[zone[0]]["risk"] if zone else "safe"

    # -- acheminement ----------------------------------------------------------------
    def _source(self, speaker):
        """D'où vient cette voix et jusqu'où elle porte, ou None si personne autour ne peut l'entendre."""
        talk = self.talking.get(speaker)
        spot = talk and self.place.get(speaker)
        if not spot or speaker in self.channel or "near" not in self.allowed(speaker) or not self.on.get(speaker) or self._silent(speaker):
            return None
        mode, since = talk
        if "max_s" in self.modes[mode] and self.w.now - since > self.modes[mode]["max_s"] * SECOND:
            return None
        return (*spot, *self.spans[mode, self._risk(speaker)])

    @staticmethod
    def _loud(source, here):
        """Volume dû à la seule distance, et distance. C'est le plus fort que cette voix puisse être."""
        instance, x, y, *z, reach, full = source
        far = hypot(x - here[1], y - here[2], *(a - b for a, b in zip(z, here[3:])))
        if instance != here[0] or not far < reach:         # une distance illisible n'est jamais plus petite
            return 0.0, far
        return (1.0 if far <= full else round(((reach - far) / (reach - full)) ** 2, 4)), far

    def _accepts(self, speaker, listener):
        """Réglages de la personne qui écoute, et blocages : ils valent sur tous les canaux."""
        if speaker == listener or not self.on.get(listener):
            return False
        return not (speaker in self.muted.get(listener, ()) or speaker in self.blocked.get(listener, ()) or listener in self.blocked.get(speaker, ()))

    def _permits(self, speaker, listener):
        """Réglages, blocages et camps, pour une voix proche."""
        if "near" not in self.allowed(listener) or not self._accepts(speaker, listener):
            return False
        return bool(self.foes.get(speaker) and self.foes.get(listener)) or not self.truces.opponents(speaker, listener)

    def _together(self, speaker, listener):
        """Vrai si cette voix de groupe ou de guilde est pour cette personne. Ni distance, ni mur, ni camp."""
        channel = self.channel.get(speaker)
        if channel is None or speaker not in self.talking or not self.on.get(speaker):
            return False
        circle = self.circle(speaker, channel)
        return (circle is not None and circle == self.circle(listener, channel) and channel in self.allowed(speaker)
                and channel in self.allowed(listener) and self._accepts(speaker, listener))

    def gain(self, speaker, listener):
        """Volume de 0 à 1. Zéro veut dire : aucun paquet envoyé."""
        if speaker in self.channel:
            return float(self._together(speaker, listener))
        here, source = self.place.get(listener), self._source(speaker)
        loud = self._loud(source, here)[0] if here and source else 0.0
        return round(loud * self.r["wall_mult"] ** self.walls(speaker, listener), 4) if loud and self._permits(speaker, listener) else 0.0

    def mixes(self, listeners):
        """Une passe complète : la portée de chaque voix n'est calculée qu'une fois."""
        sources = {}
        return {who: self.mix(who, sources) for who in listeners}

    def mix(self, listener, sources=None):
        """Voix envoyées à cette personne : son groupe, sa guilde, puis les plus fortes autour, en nombre limité.

        À volume égal, les plus proches. Quand il y a trop de monde, une voix déjà entendue garde sa place tant qu'aucune autre
        n'est nettement plus forte : sans cela, deux voix voisines se couperaient la parole à chaque pas.
        Les droits et les murs coûtent cher : on ne les regarde que pour les voix qui peuvent encore compter."""
        if not self.on.get(listener):
            self.kept.pop(listener, None)
            return []
        together = sorted((self.r["channels"].index(c), self.talking[s][1], s) for s, c in self.channel.items() if self._together(s, listener))
        rows = [(s, 1.0) for _, _, s in together][:self.r["speakers_max"]]
        here, near, sources = self.place.get(listener), [], {} if sources is None else sources
        kept, bonus = self.kept.get(listener, ()), self.r["hysteresis"]
        for around in self.place.around(listener):
            for s in (around if len(around) <= len(self.talking) else self.talking.keys() & around):
                if s not in sources:
                    sources[s] = self._source(s)
                if sources[s] is None:
                    continue
                loud, far = self._loud(sources[s], here)
                if loud > .01:
                    near.append((-loud * (bonus if s in kept else 1), far, s, loud))
        near.sort()
        room, found = self.r["speakers_max"] - len(rows), []
        for bound, far, s, loud in near:
            if len(found) >= room and (not room or (bound, far, s) >= found[room - 1][:3]):
                break                              # même sans mur, celle-ci ne passerait pas devant les voix gardées
            if self._permits(s, listener):
                volume = round(loud * self.r["wall_mult"] ** self.walls(s, listener), 4)
                if volume > .01:
                    insort(found, (-volume * (bonus if s in kept else 1), far, s, volume))
        found = sorted((-volume, far, s) for _, far, s, volume in found[:room])
        if found:
            self.kept[listener] = frozenset(s for _, _, s in found)
        else:
            self.kept.pop(listener, None)
        rows += [(s, -volume) for volume, _, s in found]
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
            if who not in self.channel:            # la coupure ne vaut qu'autour de soi
                self.w.assign(self.talking, who, None)
            return True                            # une personne de l'équipe doit relire
        return False

    def decide(self, who, hours):
        """Une personne de l'équipe a relu : voix coupée autour de ce compte pour tant d'heures, ou rendue avec zéro.

        Les signalements relus ne comptent plus. Sinon, le suivant recouperait aussitôt une voix qu'on vient de rendre."""
        need(0 <= hours <= self.r["team_silence_max_h"], "Durée hors des limites")
        them = self.account(who)
        self.w.assign(self.reports, them, None)
        self.w.assign(self.silenced, them, self.w.now + hours if hours else None)
        if hours and who not in self.channel:
            self.w.assign(self.talking, who, None)

    def forget(self):
        """À lancer une fois par jour : un signalement ou une coupure qui ne compte plus s'efface. Ces traces parlent de personnes.

        Une coupure finie reste tant que les signalements qu'elle a usés sont là : sans elle, ils recompteraient."""
        limit = self.w.now - self.r["reports_window_h"]
        for table, at in ((self.filed, lambda row: row), (self.reports, lambda row: row[2])):
            for account, rows in list(table.items()):
                self.w.assign(table, account, tuple(r for r in rows if at(r) > limit) or None)
        for account, until in list(self.silenced.items()):
            if until <= self.w.now and account not in self.reports:
                self.w.assign(self.silenced, account, None)


def independent(rows):
    """Signalements sans groupe ni guilde en commun, choisis dans l'ordre d'arrivée."""
    seen, kept = set(), []
    for row in rows:
        if not seen & row[1]:
            kept.append(row)
            seen |= row[1]
    return kept
