"""La voix, vue du grand livre : réglages, sourdines, blocages, signalements et silences. Jamais un son, jamais qui a entendu qui.

La règle juge (`tools/estate/voice.py`). Ici s'ajoute ce que seul un serveur sait : à quel compte est un personnage, même supprimé, et
ce que le Royaume, l'équipe et le disque doivent encore apprendre.

Une voix coupée se garde sur le disque, sous un pseudonyme, avec son heure de fin. Comme une porte fermée par l'équipe, elle protège
les autres ; ce n'est pas la sauvegarde d'un joueur. Rien d'autre ne s'y écrit.
"""
from tools.estate.world import need

from .views import Watched

HOUR = 3_600_000


class Voices:
    def __init__(self, books, silent=None, keep=None):
        """`silent` : voix encore coupées à l'arrêt du livre précédent, {compte sous pseudonyme: heure de fin en ms}. `keep` les écrit."""
        self.b, self.w, self.v = books, books.w, books.game.voice
        self.silent, self.keep = dict(silent or {}), keep or (lambda rows: None)
        self.unkept = False                        # le disque a refusé : nouvel essai à chaque battement
        # Un compte s'écrit ici sous son pseudonyme, comme partout dans les règles.
        self.buried = {}                           # personnage supprimé -> son compte, tant que quelqu'un peut encore le nommer
        self.seen = {}                             # compte -> ce même compte, tel que le Royaume le nomme
        self.blames = {}                           # compte signalé -> ce que l'équipe doit relire : (par qui, qui, heure en ms, canal)
        self.cuts = {}                             # compte coupé par la règle, et pas encore relu -> (personnage, jusqu'à quand)
        v = self.v
        v.on, v.foes, v.muted, v.blocked, v.silenced = (Watched(table) for table in (v.on, v.foes, v.muted, v.blocked, v.silenced))
        v.account, v.folk = self.account, self.folk

    # -- à qui est ce personnage ---------------------------------------------------------
    def owner(self, who):
        """Compte de ce personnage, même supprimé. Sinon, il suffirait d'en créer un autre pour échapper à un blocage."""
        return self.b.roster.owner.get(who) or self.buried.get(who, "")

    def account(self, who):
        return self.b.pseudonym(self.buried.get(who) or who)

    def folk(self, who):
        """Tous les personnages de son compte."""
        return self.b.roster.of.get(self.owner(who)) or (who,)

    def known(self, who):
        return who in self.b.roster.cards or who in self.buried

    def bury(self, who):
        """Ce personnage disparaît. Ses réglages aussi ; ce que d'autres ont décidé contre son compte, non."""
        self.w.assign(self.buried, who, self.b.roster.owner.get(who))
        for table in (self.v.on, self.v.foes):
            self.w.assign(table, who, None)

    def claimed(self, who):
        """On apprend à qui est ce personnage : celles qui l'avaient déjà coupé ou bloqué n'entendent plus aucun des siens."""
        v = self.v
        people = {p for table in (v.muted, v.blocked) for me, listed in table.items() if who in listed for p in self._people(me)}
        for p in sorted(people | ({who} & self.b.present)):
            self._tell(p)

    # -- ce que le Royaume doit savoir -----------------------------------------------------
    def hello(self):
        """Le Royaume revient, ou un autre prend sa place : ce que l'équipe n'a pas encore relu s'est peut-être perdu avec le lien."""
        v, now = self.v, self.w.now
        if not self.b.trusted:                     # les heures se comptent depuis l'ouverture de ce monde-ci
            v.silenced.clear()
            dict.update(v.silenced, {me: at for me, until in self.silent.items() if (at := (until - self.b.opened) / HOUR) > now})
        self._forget()
        for rows in self.blames.values():
            for row in rows:
                self._blame(row)
        for who, until in self.cuts.values():
            self._alarm(who, until)

    def online(self, who):
        self.seen[self.account(who)] = self.owner(who) or who
        self._tell(who)

    def stir(self):
        """Ce qui vient de bouger se dit à tous les personnages concernés, quelle que soit la demande ou l'horloge qui l'a bougé."""
        v = self.v
        people, cut = dict.fromkeys(who for table in (v.on, v.foes) for who, _, _ in table.drain()), v.silenced.drain()
        for me, _, _ in (*v.muted.drain(), *v.blocked.drain(), *cut):
            people.update(dict.fromkeys(self._people(me)))
        for who in people:
            if who in self.b.roster.cards:         # un personnage qu'on vient de supprimer n'a plus rien à entendre
                self._tell(who)
        if cut:
            self._keep()

    def _people(self, me):
        """Les personnages de ce compte. Aucun tant que personne n'y a joué : il saura tout en arrivant."""
        account = self.seen.get(me)
        return self.b.roster.of.get(account) or (account,) * (account in self.b.roster.cards)

    def _tell(self, who):
        """Les comptes que cette personne n'entend pas, et ce qu'il faut savoir de sa voix : ouverte ou non, aux adversaires, coupée
        jusqu'à quand."""
        v, me = self.v, self.account(who)
        lists = {name: sorted({owner for p in table.get(me, ()) if (owner := self.owner(p))}) for name, table in (("muted", v.muted), ("blocked", v.blocked))}
        self.b.say("shut", who=who, **lists, voice=who in v.on, foes=who in v.foes, silent_ms=self.b._ms(v.silenced.get(me)))

    # -- signaler, relire --------------------------------------------------------------------
    def report(self, key, who, speaker=None, at_ms=None, channel=None, *_):
        """Le Royaume a vérifié le reçu du relais vocal : cette voix a bien été envoyée à cette personne, à cette heure. La règle le lit
        comme sa propre note, puis tout est oublié : personne ne tient la liste de qui a entendu qui.

        Qui signale n'apprend pas qu'elle était la cinquième. L'équipe, elle, apprend tout, avant même que la demande soit dite faite."""
        b, v = self.b, self.v
        need(type(speaker) is str and self.known(speaker) and type(at_ms) is int and channel in v.r["channels"], "Demande mal formée")
        me, them = self.account(who), self.account(speaker)
        filed, v.heard[who] = v.filed.get(me), {speaker: min(self.w.now, (at_ms - b.opened) / HOUR)}
        try:
            cut = b.game.do(key, who, "voice.report", speaker)
        finally:
            v.heard.pop(who, None)
        if v.filed.get(me) is filed:
            return                                 # la même demande, renvoyée : elle a déjà compté
        row = (who, speaker, at_ms, channel)
        self.blames.setdefault(them, []).append(row)
        self._blame(row)
        if cut:
            self.cuts[them] = (speaker, v.silenced[them])
            self._alarm(*self.cuts[them])

    def _blame(self, row):
        self.b.say("blame", **dict(zip(("by", "who", "at_ms", "channel"), row)))

    def _alarm(self, who, until):
        self.b.say("alarm", text="Voix de %s coupée autour d’elle encore %d min, après des signalements sans lien entre eux. Une personne doit relire." % (who, round((until - self.w.now) * 60)))

    def decide(self, who, hours):
        """Décision d'une personne de l'équipe, pour tout le compte : voix coupée autour d'elle pour tant d'heures, ou rendue avec zéro."""
        need(self.known(who), "Ce personnage n’existe plus.")
        self.v.decide(who, hours)
        for table in (self.blames, self.cuts):     # relu
            self.w.assign(table, self.account(who), None)

    # -- garder, oublier -----------------------------------------------------------------------
    def _keep(self):
        """Un redémarrage ne rend pas une voix. Si le disque refuse, la coupure tient quand même, et l'équipe le sait."""
        now, before = self.w.now, self.unkept
        try:
            self.keep({me: self.b._ms(until) for me, until in self.v.silenced.items() if until > now})
            self.unkept = False
        except OSError as e:
            self.unkept = True
            if not before:
                self.b.log("disque", why=str(e))
                self.b.say("alarm", text="Les voix coupées ne s’écrivent plus sur le disque : un redémarrage du grand livre les rendrait.")
        if before and not self.unkept:
            self.b.log("disque", why="les voix coupées s’écrivent de nouveau")

    def again(self):
        if self.unkept:
            self._keep()

    def _forget(self):
        """Ce qui ne compte plus pour la règle n'est plus à relire."""
        oldest, now = self.b._ms(self.w.now - self.v.r["reports_window_h"]), self.w.now
        self.blames = {me: left for me, rows in self.blames.items() if (left := [row for row in rows if row[2] > oldest])}
        self.cuts = {me: row for me, row in self.cuts.items() if row[1] > now}

    def tidy(self):
        """Une fois par jour."""
        v = self.v
        self.w.apply(v.forget)
        self._forget()
        named = {p for table in (v.muted, v.blocked) for listed in table.values() for p in listed}
        self.buried = {p: owner for p, owner in self.buried.items() if p in named or p in self.b.roster.gone}
        self.seen = {me: account for me, account in self.seen.items() if account in self.b.roster.of or account in self.b.roster.cards}


__all__ = ["Voices"]
