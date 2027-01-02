"""Ce que le grand livre fait de chaque message du Royaume, sans réseau ni horloge : on lui dit l'heure et on lit ses réponses.

Trois sortes de messages changent quelque chose :
- `act`, la demande d'un joueur : `Game.do`, donc la liste fermée de `COMMANDS`, une seule fois par clé. Ce qui touche aux
  personnages eux-mêmes se demande au nom du compte : la liste fermée `DEEDS`, dans la même sorte de transaction ;
- `fact`, ce qu'un serveur de zone a vu : la liste fermée `FACTS` ci-dessous, une seule fois par numéro ;
- `clock`, l'heure : envois de la banque, marées, votes, sceaux.

Une règle peut refuser : sa phrase va au joueur. Une panne inattendue ne sort jamais telle quelle : tout est défait, la
personne lit « erreur interne », l'équipe lit le reste.
"""
from hashlib import sha256
import hmac
import json
import math
import re

from tools.combat.reference import RuleError
from tools.estate.game import CHECKS, COMMANDS, Game
from tools.estate.world import DATA, Refused, World, need
from tools.world.ronde import Ronde

from ..wire import Bad, Contract
from .roster import Roster, Turned
from .town import Town
from .views import VIEWS, Board, Follower

HOUR = 3_600_000                                   # une heure du monde, en millisecondes
SEAL_H, SUMS_H = 1 / 12, 1 / 60                    # un sceau toutes les cinq minutes, un compte des soldes chaque minute
KEEP_DAYS = 3                                      # au-delà, une demande ou un fait renvoyé est refusé, jamais rejoué
REFUSALS = 64                                      # derniers refus gardés par personne : bien plus qu'un jeu n'en a en route à la fois
ORIGINS = 64                                       # serveurs de zone dont on retient le dernier fait, par personne
TOO_OLD = "Cette demande est trop ancienne pour être retrouvée. Vérifie ton sac et ton or."
PERSON = re.compile(r"c:[A-Za-z0-9_-]{1,22}")      # comme `keys::good_who` du Royaume
LETTERS = {**CHECKS, "f": lambda v: type(v) in (int, float) and math.isfinite(v) and 0 <= v < 1e6,
           "w": lambda v: type(v) is str and PERSON.fullmatch(v) is not None, "p": lambda v: type(v) is list and len(v) <= 100 and all(LETTERS["w"](x) for x in v),
           "t": lambda v: type(v) is list and len(v) <= 40 and all(CHECKS["s"](x) for x in v), "v": lambda v: type(v) is list and len(v) <= 8,
           "m": lambda v: type(v) is dict and len(v) <= 100 and all(LETTERS["w"](p) and LETTERS["t"](items) for p, items in v.items()),
           "x": lambda v: type(v) is str and len(v) <= 128}              # texte libre, vide compris : la fiche dira ce qui ne va pas
# Ce qu'un compte demande pour lui-même, hors de tout personnage : (lettres, méthode de la fiche).
DEEDS = {"hero.create": ("xxxx", Roster.create), "hero.delete": ("xx", Roster.delete)}
PAGES = {"heroes": ("", Roster.list), "hero.name": ("x", lambda roster, account, text: {"name": roster.judge(account, text)})}
FACTS = {}                                         # genre -> (lettres, méthode, clé d'une vie ou None)


def fact(form, once=None):
    """Déclare un fait. `once` : ce qui ne doit arriver qu'une fois dans la vie d'un personnage, quel que soit son dossier."""
    def keep(method):
        FACTS[method.__name__.removeprefix("on_")] = (form, method, once)
        return method
    return keep


def fits(form, args):
    need_, letters = len(form.partition("/")[0]), form.replace("/", "")
    return need_ <= len(args) <= len(letters) and all(LETTERS[c](v) for c, v in zip(letters, args))


def clip(text, limit):
    """Coupe entre deux lettres, jamais au milieu."""
    raw = text.encode("utf-8", "replace")
    return raw[:limit].decode("utf-8", "ignore")


def plain(v, depth=6):
    """Valeur qu'un message sait porter."""
    if v is None or type(v) in (bool, int, float, str):
        return v
    if depth and isinstance(v, (list, tuple)):
        return [plain(x, depth - 1) for x in v]
    if depth and isinstance(v, (set, frozenset)):
        return sorted(plain(x, depth - 1) for x in v)
    if depth and isinstance(v, dict):
        return {str(k): plain(x, depth - 1) for k, x in v.items()}
    return clip(str(v), 200)


class Books:
    def __init__(self, contract=None, rules=None, seed=None, secret=None, folder=DATA, log=None, past=(), born=None, refused=()):
        """`seed` rend une partie rejouable : pour les essais. Un vrai serveur donne seulement `secret`, ses 32 octets à lui.

        `past` : naissances des livres morts qui ont tenu le même verrou. `born` note la nôtre avant que nous la disions.
        `refused` : lignes du fichier des noms refusés."""
        self.c = contract or Contract()
        self.game = g = Game(rules, seed, secret)
        self.w, self.x = g.world, g.expeditions
        self.town = Town(self.w, self.x, folder)
        self.ronde = Ronde.load(folder / "world" / "ronde.json")
        self.secret = secret or b""
        self.log = log or (lambda kind, **row: None)
        self.attested = frozenset(json.loads((folder / "network.json").read_text("utf-8"))["attested"])
        self.boot, self.past, self.born = None, list(past), born or (lambda birth: None)    # le Royaume donne le numéro de naissance
        self.trusted = False                       # le Royaume nous a déjà confié la banque : ce que nous savons compte
        self.opened = None                         # heure d'ouverture du monde, donnée par le Royaume
        self.stopped = ""                          # raison pour laquelle plus rien ne s'écrit
        self.away = ""                             # raison pour laquelle le Royaume ne veut pas de ce livre-ci
        self.out = []                              # messages pour le Royaume, déjà écrits, dans l'ordre

        self.roster = r = Roster(self.w, folder, sha256(b"personnages|" + self.secret).digest(), refused)
        r.zone = lambda who: g.truces.entered.get(who, ("",))[0]
        r.busy, r.farewell = self._busy, self._farewell
        self.sheets = {}                           # personnage -> {"class_id", "level"}, dit par la zone
        self.days = {}                             # personnage -> dernier jour où on l'a vu
        self.present = set()                       # personnages dans le monde en ce moment
        self.told = {}                             # personnage -> derniers liens envoyés au Royaume
        self.noted = {}                            # personnage -> origine d'un fait -> (numéro, jour, réponse)
        self.turned = {}                           # personnage -> clé -> réponse, pour ses derniers refus
        self.origin = ""                           # serveur de zone dont on traite un fait
        self.fights = {}                           # expédition -> (serveur qui joue le combat ouvert, ce qu'il doit y créer)
        self.gifts = {}                            # personnage -> montures de l'histoire qui attendent une place à l'écurie
        self.shown, self.member = {}, {}           # expédition -> équipiers annoncés ; personnage -> son expédition annoncée
        self.visited, self.ended = set(), set()    # expéditions où quelqu'un est entré ; celles dont la fin a été dite
        self.board, self.follower, self.kept = Board(g.market), Follower(self.w), {}
        self.near = None                           # équipiers proches, dits par la zone pendant une commande faite sur place
        self.topics, self.unsaid = {}, {}          # sujet -> dernière valeur diffusée ; dernière valeur impossible à écrire
        self.count = dict.fromkeys(("acts", "facts", "asks", "refused", "errors", "again"), 0)
        self.day, self.sealed_h, self.summed_h, self.proved = -1, 0.0, 0.0, 0

        self.x.sheet = lambda who: self.sheets.get(who) or need(False, "La zone n’a pas encore présenté ce personnage")
        g.kitchen.near = lambda a, b, metres: self.near is not None and b in self.near
        g.tides.near = lambda who, anchor, metres: self.near is not None      # la zone a mesuré la distance avant de transmettre
        g.trails.account = self.pseudonym

    # -- messages --------------------------------------------------------------------
    def hear(self, name, m):
        """Traite un message du Royaume. Les réponses s'ajoutent à `out`. L'heure se donne à tous les livres qui attendent ; le
        reste, seulement à celui qui tient la banque."""
        self.trusted = self.trusted or name not in ("hello", "away", "clock")
        getattr(self, "_" + name)(**m)

    def drain(self):
        out, self.out = self.out, []
        return out

    def say(self, name, **fields):
        """Un message qui ne s'écrit pas se signale et se jette : il ne coupe pas le fil de toute la ville."""
        try:
            self.out.append(self.c.encode("ledger_up", name, fields))
            return True
        except Bad as e:
            self.count["errors"] += 1
            self.log("message impossible", name=name, why=str(e))
            return False

    def _hello(self, contract, server_ms, opened_ms, birth):
        if contract != self.c.hash:
            raise Bad("le Royaume parle une autre version du contrat")
        if self.trusted and self.opened != opened_ms:
            raise Bad("ce Royaume tient un autre monde que le nôtre : arrête ce grand livre pour qu’il reparte avec lui")
        self.opened = opened_ms
        if not self.trusted:
            self.w.now = 0.0                       # rien n'y est encore écrit : seule l'heure de ce Royaume-ci compte
        if self.boot is None:
            self.boot = birth
            self.born(birth)                       # noté avant d'être dit : le prochain livre saura que celui-ci est mort
            self.past.append(birth)
        # L'heure du Royaume ne recule jamais, même d'une de ses vies à l'autre : une vente ou un donjon ne reprend donc pas le nom
        # d'un autre, même d'avant l'arrêt du livre précédent.
        self.w._serial = max(self.w._serial, server_ms)
        self.say("here", contract=self.c.hash, boot=self.boot, past=[b for b in self.past if b != self.boot][-16:])
        for table in (self.present, self.told, self.shown, self.ended):
            table.clear()                          # la dernière annonce s'est peut-être perdue avec le lien
        for who in list(self.game.truces.party_of):
            self.game.truces.set_party(who, None)  # le Royaume tient les groupes : il redit ceux qui existent encore
        for run in self.x.runs.values():
            self._tell_run(run)
        for topic, value in self.topics.items():
            self.say("world", topic=topic, value=value)
        self._advance(server_ms)

    def _away(self, why):
        """Un autre livre tient la banque. Si le nôtre n'a jamais servi, un numéro plus récent lui donnera sa chance plus tard."""
        self.away = why
        if not self.trusted:
            self.boot = None

    def _act(self, n, who, key, command, args, recall):
        """Une réponse ne change plus. Une demande faite le redit, même quand rien de neuf n'est permis. Une demande refusée le
        reste : sa copie, partie avant que la personne lise « refusé », pourrait sinon passer un instant plus tard."""
        self.count["acts"] += 1
        actor, job = self._deed(who, key, command, args)
        day = World.day_of(key)
        known = key in self.w.done.get(day, {}).get(actor, {})
        turned = self.turned.setdefault(actor, {})
        if not known and key not in turned and day is not None and day < self.w.oldest_day:
            answer = (False, None, TOO_OLD)        # faite ou non, plus personne ne le sait
        elif known or not (recall or self.stopped or key in turned):
            answer = self._try(command, job)
            self._after(command, who, args, answer)
        else:
            answer = turned.get(key) or (False, None, "Entre d’abord dans le monde." if recall else "Le comptoir est fermé un moment, pour vérification.")
        if not (answer[0] or known):
            turned[key] = answer
            if len(turned) > REFUSALS:
                del turned[next(iter(turned))]
        self._did(n, answer)

    def _deed(self, who, key, command, args):
        """Qui agit, et comment. « @compte » ne touche qu'à ses personnages ; un personnage, à tout le reste."""
        if not who.startswith("@"):
            return who, lambda: self.game.do(key, who, command, *args)
        account, actor = who[1:], "c:@" + sha256(who[1:].encode()).hexdigest()[:20]

        def job():
            form, method = DEEDS.get(command) or need(False, "Action inconnue")
            need(fits(form, args) and World.day_of(key) is not None, "Demande mal formée")
            return self.w.run(key, actor, method.__get__(self.roster), account, *args)
        return actor, job

    def _ask(self, n, who, view, args):
        self.count["asks"] += 1
        table, one, subject = (PAGES, self.roster, who[1:]) if who.startswith("@") else (VIEWS, self, who)

        def read():
            form, method = table.get(view) or need(False, "Page inconnue")
            need(fits(form, args), "Demande mal formée")
            return method(one, subject, *args)
        self._did(n, self._try(view, read))

    def _fact(self, n, id, who, kind, args):
        """Un fait est renvoyé tant qu'il n'a pas de réponse. Chaque zone les numérote et n'en a qu'un en route par personne :
        le dernier numéro et sa réponse suffisent donc pour ne jamais compter deux fois."""
        if self.stopped:
            return                                 # sans réponse, la zone le garde et le renverra
        day, origin, number = self._number(id)
        last, today = self.noted.get(who, {}).get(origin), int(self.w.now // 24)
        if day is None or not today - KEEP_DAYS <= day <= today + 1:
            answer = (False, None, "Fait sans date valable")
        elif last and number <= last[0]:
            self.count["again"] += 1
            answer = last[2] if number == last[0] else (True, None, "")
        else:
            self.count["facts"] += 1
            errors = self.count["errors"]
            self.origin = origin
            answer = self._try("fait " + kind, lambda: self._apply(id, who, kind, args))
            if self.count["errors"] > errors:
                self.log("fait perdu", id=id, who=who, fact=kind, args=args)     # la zone ne le renverra pas : à reprendre à la main
            rows = self.noted.setdefault(who, {})
            rows.pop(origin, None)                 # le plus ancien d'abord : c'est lui qu'on oublie
            rows[origin] = (number, day, answer)
            if len(rows) > ORIGINS:
                del rows[next(iter(rows))]
            self._after(kind, who, args, answer)
        self._did(n, answer)

    @staticmethod
    def _number(text):
        """« jour:f:zone:démarrage:numéro » : sa date permet de l'oublier, son origine de le reconnaître."""
        parts = text.split(":")
        if len(parts) != 5 or parts[1] != "f" or not text.isascii() or not parts[0].isdigit() or not parts[4].isalnum():
            return None, "", 0
        return int(parts[0]), parts[2] + ":" + parts[3], int(parts[4], 36)

    def _apply(self, id, who, kind, args):
        form, method, once = FACTS.get(kind) or need(False, "Fait inconnu")
        need(fits(form, args), "Fait mal formé")
        if once:
            key = once(self, *args)
            paid = self.w.done.get(None, {}).get(who, {}).get(key)
            # Un dossier revenu en arrière peut finir la même quête par un autre chemin : la première fois compte seule.
            return paid[1] if paid else self.w.run(key, who, lambda actor, *a: method(self, actor, *a), *args)
        if kind == "do":
            return self.on_do(id, who, *args)      # `Game.do` ouvre lui-même la transaction
        return self.w.apply(method, self, who, *args)

    def _party(self, who, party):
        self.game.truces.set_party(who, party or None)

    def _known(self, who, account, hero):
        """Un personnage que le Royaume connaît. Notre fiche fait foi ; s'il n'y en a pas, la sienne devient la nôtre : ce livre
        vient de naître, et personne ne doit prendre ce nom entre-temps."""
        r = self.roster
        if who in r.gone:
            self.say("erased", who=who)
        elif who not in r.cards:
            twin = self.w.apply(r.learn, who, account, hero)
            if twin:
                self.say("alarm", text=clip("Deux personnages portent le nom « %s » : %s garde le sien, à trancher" % (hero["name"], who), 400))
        else:
            if account and not r.owner.get(who):
                self.w.apply(r.claim, who, account)
            elif account and r.owner[who] != account:
                self.log("compte différent", who=who)
            if r.cards[who] != hero:
                self._tell_hero(who)

    def _pick(self, n, account, who):
        ok = bool(account) and self.roster.owner.get(who) == account
        if ok:
            self._tell_hero(who)
        self._did(n, (ok, None, "" if ok else "Ce personnage n’existe plus."))

    def _online(self, who):
        self.w.levels.setdefault(who, 1)
        self.days[who] = int(self.w.now // 24)
        guild = self.game.guilds.of.get(who)
        for holder in (who, guild and "g:" + guild):
            if holder:
                self._try("garde", lambda holder=holder: self.w.apply(self.game.bank.keep, holder))
        self._gift(who)
        self.told.pop(who, None)
        self._tell_ties(who)
        self._tell_shut(who)

    def _place(self, who, region, run, out):
        """Où se trouve cette personne, vu du Royaume. `out` : elle vient de sortir de son donjon à pied, l'expédition est finie pour
        elle. Une panne, non."""
        if region:
            self.present.add(who)
        else:
            self.present.discard(who)
        if run:
            self.visited.add(run)
        if out and who in self.x.inside:
            self._try("sortie", lambda: self.w.apply(self.x.moved, who, None))      # aucune zone : dehors, même si les autres se battent encore
            self._tell_team(who)

    def _clock(self, server_ms):
        """`beat` d'abord : il dit que nous vivons, même si la suite prend du temps, et même si nous ne faisons qu'attendre."""
        self.say("beat")
        self._advance(server_ms)
        if self.trusted:
            self._work(server_ms)

    # -- réponses ----------------------------------------------------------------------
    def _did(self, n, answer):
        ok, result, why = answer
        try:
            self.out.append(self.c.encode("ledger_up", "did", {"n": n, "ok": ok, "result": result, "why": why}))
        except Bad:                                # c'est fait, mais le résultat ne tient pas dans un message
            self.log("réponse trop longue", n=n)
            self.say("did", n=n, ok=ok, result=None, why=why)

    def _try(self, what, job):
        """Exécute, et rend (réussi, résultat, raison). Rien d'inattendu ne remonte plus haut."""
        try:
            return True, plain(job()), ""
        except (Refused, RuleError) as e:
            self.count["refused"] += 1
            return False, {"code": e.code} if isinstance(e, Turned) else None, clip(str(e), 240)
        except Exception as e:                     # une panne : la transaction est défaite, la suite continue
            self.count["errors"] += 1
            self.log("panne", what=what, error=type(e).__name__, text=clip(str(e), 400))
            self.say("alarm", text=clip("Le grand livre a refusé « %s » par erreur : %s" % (what, type(e).__name__), 400))
            return False, None, "Erreur interne. Rien n’a changé."

    # -- suites d'un changement ------------------------------------------------------------
    def _after(self, what, who, args, answer):
        """Prévient le Royaume de ce qu'un changement réussi modifie ailleurs."""
        ok, result, _ = answer
        if not ok:
            return
        if what == "do":                           # la commande que la zone a transmise
            what, args = args[0], args[1]
        g = self.game
        if what.startswith("guild.") or what == "truce.damage":
            for p in {who, *(a for a in args if type(a) is str and a in self.roster.cards)}:
                self._tell_ties(p)
        elif what in ("voice.mute", "voice.block"):
            self._tell_shut(who)
        elif what.startswith("market.sell_"):
            self.board.touch(result)
            self._gift(who)                        # un animal en vente a quitté l'écurie
        elif what in ("market.buy", "market.cancel"):
            self.board.touch(args[0])
        elif what == "dungeon.enter":
            self._tell_run(self.x.runs[result])
        elif what in ("dungeon.leave", "settle", "zone"):      # quitter la zone de l'entrée fait aussi quitter le donjon
            self._tell_team(who)
        elif what in ("animal.move", "animal.release"):
            self._gift(who)
        elif what == "sheet" and who in self.roster.cards and result:
            self._tell_hero(who)
        elif what == "hero.delete":
            self.say("erased", who=args[0])
        elif what.startswith("tide."):
            self._topic("tide", self._nests())
        elif what in ("works.give", "quest"):
            self._news(g)

    def lately(self, name, seconds, job):
        """Une lecture coûteuse se refait au plus toutes les `seconds` : la demander en boucle ne ralentit personne."""
        at, value = self.kept.get(name, (-math.inf, None))
        if self.w.now - at >= seconds / 3600:
            value = job()
            self.kept[name] = (self.w.now, value)
        return value

    def _ms(self, hour):
        return self.opened + int(hour * HOUR) if hour is not None else 0

    def _tell_ties(self, who):
        g = self.game
        guild = g.guilds.of.get(who)
        opened = [self._ms(g.truces.open.get((who, scope))) for scope in ("party", "guild")]
        ties = {"guild": "g:" + guild if guild else "", "party_open_ms": opened[0], "guild_open_ms": opened[1]}
        if self.told.get(who) != ties:
            self.told[who] = ties
            self.say("ties", who=who, **ties)

    def _tell_shut(self, who):
        v = self.game.voice
        self.say("shut", who=who, **{name: sorted(p for p in table.get(who, ()) if PERSON.fullmatch(p)) for name, table in (("muted", v.muted), ("blocked", v.blocked))})

    def _tell_hero(self, who):
        account = self.roster.owner.get(who)
        if account:                                # sans compte, le Royaume ne saurait pas à qui le donner
            self.say("hero", who=who, account=account, hero=self.roster.cards[who])

    def _tell_run(self, run):
        """Dit une expédition quand elle s'ouvre, quand quelqu'un la quitte, puis quand elle finit. `fresh` : personne n'y est encore
        entré, la salle est à ouvrir et tout le monde à y conduire. Quittée sans la finir, elle n'a plus personne : qui s'y trouve
        encore est reconduit dehors ; finie, on s'y attarde autant qu'on veut."""
        team = [] if run.over == "left" else sorted(run.present)
        if run.id not in self.ended and self.shown.get(run.id) != team:
            for who in self.shown.get(run.id, ()):
                self.member.pop(who, None)
            self.shown[run.id] = team
            if run.over is None:
                self.member.update(dict.fromkeys(team, run.id))
            self.say("run", run=run.id, dungeon=run.dungeon, members=team, fresh=run.over is None and run.id not in self.visited)
        if run.over is not None and run.id not in self.ended:
            self.ended.add(run.id)
            self.say("over", run=run.id)

    def _tell_team(self, who):
        """L'expédition de cette personne a peut-être perdu quelqu'un, ou fini."""
        run = self.x.runs.get(self.member.get(who))
        if run is not None:
            self._tell_run(run)

    def _topic(self, topic, value):
        value = plain(value)
        if value != self.topics.get(topic) and value != self.unsaid.get(topic):
            if self.say("world", topic=topic, value=value):
                self.topics[topic] = value
            else:
                self.unsaid[topic] = value         # inutile de réessayer chaque seconde : il faut qu'elle change

    def pseudonym(self, who):
        """Compte d'un personnage, sans le nommer : la preuve d'un tirage est publique, le compte de quelqu'un ne l'est pas."""
        account = self.roster.owner.get(who) or who
        return "a:" + hmac.new(self.secret, b"compte|" + account.encode(), sha256).hexdigest()[:20]

    # -- supprimer un personnage -----------------------------------------------------------------
    def _busy(self, who):
        """Ce qui lie encore ce personnage à d'autres, ou à un bien qui se vend. À régler en jeu avant de le supprimer."""
        g = self.game
        guild = g.guilds.guild_of(who)
        if guild is not None:
            return "Donne d’abord la tête de ta guilde à quelqu’un, ou dissous-la." if guild.ranks[who] == "founder" else "Quitte d’abord ta guilde."
        if who in self.present:
            return "Ce personnage est encore dans le monde. Réessaie dans un instant."
        if any(e.owner == who and e.offer != "nook" for e in g.estates.owned.values()):
            return "Vends d’abord ses maisons et ses enclos."
        if g.market.listed.get(who):
            return "Retire d’abord ses ventes du marché."
        if any(who in (row["from"], row["to"]) for row in g.bank.pending.values()):
            return "De l’or est encore en route par la banque. Attends qu’il arrive."
        if any(a.unique for a in g.herd.of(who)):
            return "Il n’y a qu’une monture comme la sienne au monde : elle reste avec lui."
        return ""

    def _farewell(self, who):
        """Tout ce qui n'était qu'à lui disparaît avec lui. Le journal garde chaque pièce et chaque objet, donc les comptes tombent juste."""
        g, w = self.game, self.w
        if who in self.x.inside:
            self.x.moved(who, None)
        coffers, herd = g.bank.of(who), g.herd
        for holder in (who, g.bank.account(who), *(c.holder for c in coffers)):
            w.pay(holder, None, w.gold.get(holder, 0), "farewell")
            for item_id in w.rules.items:
                if qty := w.count(holder, item_id):
                    w.move(holder, None, item_id, qty, "farewell")
        for c in coffers:
            w.assign(g.bank.coffers, c.id, None)
        for a in herd.of(who):
            w.touch(a)
            herd.settle(a)
            a.pen = None
            herd.book.write(a, "owner", a.owner, None)     # comme `Herd.release` : une annulation rétablit ses deux lignes
            w.assign(herd.animals, a.id, None)
        for eid in [eid for eid, e in g.estates.owned.items() if e.owner == who]:
            w.assign(g.estates.owned, eid, None)
            w.assign(herd.pens, eid, None)
        for table in (w.levels, self.sheets, self.days, self.gifts):
            w.assign(table, who, None)             # sans niveau, plus personne ne peut lui envoyer d'or ni l'inviter

    def _gift(self, who):
        """Les montures de l'histoire qui attendaient une place rejoignent l'écurie."""
        if who in self.gifts:
            self._try("cadeau", lambda: self.w.apply(self._welcome, who))

    def _welcome(self, who):
        """Chacune entre si elle a la place ; les autres attendent encore."""
        left = tuple(gift for gift in self.gifts[who] if self._mount(who, gift) is None)
        self.w.assign(self.gifts, who, left or None)

    def _mount(self, who, gift):
        family = self.w.rules.story_mounts[gift]["family"]
        if self.game.herd._room(who) < self.w.rules.families[family]["places"]:
            return None
        return self.game.wardrobe.story_mount(who, gift)

    # -- faits d'un serveur de zone -----------------------------------------------------------
    @fact("si")
    def on_sheet(self, who, class_id, level):
        """École et niveau, présentés à chaque arrivée, à chaque progrès et à chaque changement d'arme. Rend vrai si l'école de sa
        fiche vient de changer : la zone n'en laisse changer que hors combat."""
        need(class_id in self.x.ref.classes and 1 <= level <= 100, "Fiche invalide")
        self.w.assign(self.sheets, who, {"class_id": class_id, "level": level})
        self.w.assign(self.w.levels, who, level)
        changed = who in self.roster.cards and self.roster.cards[who]["school"] != class_id
        if changed:
            self.roster.reschool(who, class_id)
        return changed

    @fact("sb")
    def on_zone(self, who, zone_id, confirmed):
        """Entrée dans une zone. Le Royaume a vérifié qu'elle est bien dans la région où vit cette personne."""
        self.game.truces.enter(who, zone_id, confirmed)
        if zone_id != self.game.tides.r["zone_id"]:
            self.game.tides.bank(who)              # quitter les toits met les nacres à l'abri

    @fact("b")
    def on_struck(self, who, gave):
        """Un coup donné, ou reçu, met cette personne en combat. La zone le redit toutes les quelques secondes, pas à chaque coup."""
        self.game.truces.struck(*((who, None) if gave else (None, who)))

    @fact("ss/f")
    def on_slain(self, who, creature_id, instance, seconds=None):
        """Une créature vaincue paie une fois chaque personne qui l'a combattue. `instance` est daté, comme un fait. `seconds` :
        temps de combat de cette personne depuis sa dernière prise, pour l'usure."""
        need(World.day_of(instance) is not None, "Créature sans date")
        gold, items = self.game.hunt.slain(who, self.x.sheet(who)["class_id"], creature_id, instance, seconds)
        return {"gold": gold, "items": items}

    @fact("si")
    def on_gather(self, who, item_id, qty):
        return self.game.hunt.gather(who, item_id, qty)

    @fact("")
    def on_fell(self, who):
        """À terre hors d'un donjon. Dans un donjon, `settle` compte déjà la défaite."""
        self.game.hunt.fell(who)

    @fact("s/it", once=lambda self, quest_id, *_: self.town.quests[quest_id]["reward_key"] if quest_id in self.town.quests else need(False, "Quête inconnue"))
    def on_quest(self, who, quest_id, variant=-1, picks=()):
        found = self.town.finish(who, quest_id, variant, picks)
        self.game.hunt.served(who)
        gift = self.town.quests[quest_id]["special_reward"]
        if gift in self.w.rules.story_mounts:
            need((who, gift) not in self.game.wardrobe.mounts and gift not in self.gifts.get(who, ()), "Il t’a déjà suivi")
            found["mount"] = self._mount(who, gift)
            if found["mount"] is None:             # écurie pleine : la quête est payée, la monture attend
                self.w.assign(self.gifts, who, (*self.gifts.get(who, ()), gift))
        if quest_id == self.game.tides.r["story_quest_id"] and self.w.now < 365 * 24:
            self.game.tides.lisane(who)
        return found

    @fact("si")
    def on_mission(self, who, mission_id, size):
        return self.game.missions.finish(who, mission_id, size)

    @fact("ss")
    def on_vote(self, who, choice_id, option):
        self.town.vote(who, choice_id, option)

    @fact("s")
    def on_prepare(self, who, choice_id):
        self.town.prepare(who, choice_id)

    @fact("ss")
    def on_trail(self, who, uid, zone_id):
        return self.game.trails.follow(who, uid, zone_id)

    @fact("s")
    def on_event(self, who, event_id):
        return self.game.wardrobe.attended(who, event_id)

    @fact("sf")
    def on_ride(self, who, aid, hours):
        need(hours <= 24, "Durée impossible")
        self.game.herd.rode(who, aid, hours)

    @fact("ssi")
    def on_lived(self, who, aid, deed, count):
        self.game.herd.mine(who, aid)
        self.game.herd.lived(aid, deed, count)

    @fact("/w")
    def on_defeat(self, who, winner=None):
        """Défaite sur les toits de Halmyre : une nacre change de bourse."""
        self.game.tides.defeated(who, winner)

    @fact("sspf")
    def on_victory(self, who, encounter, boss, members, seconds):
        need(who in members, "Relevé invalide")
        return self.game.guilds.record_victory(encounter, boss, members, seconds)

    @fact("sv/p")
    def on_do(self, id, who, command, args, near=()):
        """Commande d'un joueur qui dépend d'un lieu : la zone l'a vu au bon endroit, avec qui, et la transmet."""
        need(command in self.attested, "Cette commande ne passe pas par une zone")
        self.near = frozenset(near)
        try:
            return self.game.do(id, who, command, *args)
        finally:
            self.near = None

    # -- repas, fioles et sablier, hors donjon ------------------------------------------------------
    def _effects(self, who):
        """Ce que le repas et la garde changent, en facteurs : les règles les calculent, la zone les multiplie à ses statistiques."""
        return self.game.prepare(who, dict.fromkeys(self.game.kitchen.effects(who), 1.0))

    @fact("")
    def on_belt(self, who):
        """À demander quand un combat commence : ce que cette personne porte vraiment ici, et ses effets du moment."""
        return {**self.game.belt.carried(who), "effects": self._effects(who)}

    @fact("s")
    def on_drank(self, who, item_id):
        self.game.belt.drank(who, item_id)

    @fact("")
    def on_stirred(self, who):
        """A bougé pendant que son sablier coulait : le retour s'annule."""
        self.game.belt.stirred(who)

    @fact("i")
    def on_offer(self, who, chapter):
        """Soignerude donne sa dose de la semaine. `chapter` : dernier chapitre fini, selon le dossier."""
        self.game.belt.offer(who, chapter)

    # -- donjons --------------------------------------------------------------------------------
    def _run(self, who, rid):
        need(self.x.inside.get(who) == rid and rid in self.x.runs, "Cette personne n’est pas de cette expédition")
        return self.x.runs[rid]

    @fact("s")
    def on_fight(self, who, rid):
        """Le combat suivant : ce que la zone doit créer. Redemandé par le même serveur, c'est le même combat. Demandé par un autre, le
        premier est mort : son combat n'a pas eu lieu, et rien de ce qu'on y portait n'a été bu. `effects` : ce que le repas et la
        garde changent à chacun."""
        run = self._run(who, rid)
        if run.fight is not None:
            origin, found = self.fights.get(rid, ("", {}))
            if origin == self.origin:
                here = [p for p in found["players"] if p in run.present]       # qui a quitté l'expédition depuis n'y est plus
                return {**found, "players": here, "belts": {p: b for p, b in found["belts"].items() if p in here}}
            self.w.touch(run)
            for p, items in sorted(run.belts.items()):
                self.x.belt.unpack(self.x.holder(run), p, items, ())
            run.fight, run.belts = None, {}
        found = self.x.begin(rid, True)
        found["effects"] = {p: self._effects(p) for p in found["players"]}
        self.w.assign(self.fights, rid, (self.origin, found))
        return found

    @fact("ssbfp/m")
    def on_settle(self, who, rid, fight_id, won, seconds, present, drunk=None):
        """L'issue d'un combat. `present` : les corps qui s'y trouvaient. Être ailleurs ne paie pas, mais on peut revenir. `drunk` :
        ce que chacun a bu de sa ceinture, {personnage: [objets]}, à dire dès que quelqu'un en portait une, même si rien n'a été bu."""
        run = self._run(who, rid)
        here = run.present & frozenset(present)
        need(who in here, "Relevé invalide")
        away, boss = run.present - here, [r["creature_id"] for r in run.rooms[run.index]["spawn"]]
        self.w.touch(run)
        run.present = here
        found = self.x.settle(rid, fight_id, won, seconds, drunk)
        if run.over is None:
            run.present = here | away
        for p in away if run.over else ():
            self.w.assign(self.x.inside, p, None)
        self.w.assign(self.fights, rid, None)
        for creature_id in boss if won and seconds > 0 else ():
            if self.w.rules.creatures[creature_id]["disposition"] in ("boss", "raid"):
                self.game.guilds.record_victory("%s:%s" % (rid, fight_id), creature_id, sorted(here), seconds)
                break
        return {"over": run.over, "next": run.index, "loot": {p: {"gold": g, "items": i} for p, (g, i) in found.items()}}

    # -- horloge --------------------------------------------------------------------------------
    def _advance(self, server_ms):
        hours = (server_ms - self.opened) / HOUR - self.w.now
        if hours > 0:
            self.w.advance(hours)

    def _work(self, server_ms):
        """Ce que le serveur fait de lui-même. Chaque tâche échoue seule."""
        if self.stopped:
            return
        g, w = self.game, self.w
        jobs = [("envois", lambda: w.apply(g.bank.deliver)), ("croisements", lambda: self._crossings(server_ms / 1000)), ("marée", self._tide),
                ("pistes", self._trails), ("chantier", self._works), ("votes", self.town.close), ("nouvelles", lambda: self._news(g))]
        today = int(w.now // 24)
        if today != self.day:
            self.day = today
            jobs.append(("ménage", self._tidy))
        if w.now - self.sealed_h >= SEAL_H:
            self.sealed_h = w.now
            jobs.append(("sceau", w.seal))
        jobs.append(("contrôle", self._prove))
        for name, job in jobs:
            self._try(name, job)

    def _crossings(self, now_s):
        """Quand deux villes se croisent, leurs marchés se touchent : même table que la carte et que le Royaume."""
        for m in self.ronde.meetings(now_s, now_s + 1):
            until = (m.end * 1000 - self.opened) / HOUR
            if until > self.w.now and not self.game.cities.touching(m.a, m.b):
                self.w.apply(self.game.cities.meet, m.a, m.b, until)

    def _active(self, days, level=1):
        limit = self.w.now // 24 - days
        return sum(day > limit and self.w.levels.get(who, 1) >= level for who, day in self.days.items())

    def _tide(self):
        t = self.game.tides
        now = t.water()
        if now is not None and now not in t.opened:
            t.active = self._active(t.r["every_days"], t.r["min_level"])
            self.w.apply(t.rise)
        self._topic("tide", self._nests())

    def _nests(self):
        """Nids en place, pour les serveurs de zone : eux seuls disent à un joueur ceux qui sont à sa portée."""
        t = self.game.tides
        now = t.water()
        return {"water": now, "nests": [[token, anchor] for token, (n, k, anchor) in t.nests.items() if (n, k) == now]}

    def _trails(self):
        t = self.game.trails
        for uid in self.w.rules.uniques:
            _, during, after = t._open(uid)
            if during and uid not in t.published:
                self.w.apply(t.announce, uid)
            elif after and uid in t.published and "winner" not in t.published[uid]:
                self.w.apply(t.draw, uid)
        for uid, proof in t.published.items():
            self._topic("trails:" + uid, self.trail(uid))

    def trail(self, uid):
        """Ce que tout le monde peut savoir d'une piste. La liste complète se lit page par page, et son empreinte est dans le tirage."""
        proof = self.game.trails.published[uid]
        names = proof.get("entrants")
        return {**{k: v for k, v in proof.items() if k != "entrants"}, "count": len(self.game.trails.entrants.get(uid, {})),
                "entrants_sha256": None if names is None else sha256("\n".join(names).encode()).hexdigest()}

    def _works(self):
        p = self.game.works.current()
        if p is not None and p["id"] not in self.game.works.goal:
            self.w.apply(self.game.works.open, self._active(30))

    def _news(self, g):
        p = g.works.current()
        if p is not None and p["id"] in g.works.goal:
            self._topic("works", {"id": p["id"], "goal": g.works.goal[p["id"]], "raised": g.works.raised.get(p["id"], 0)})
        self._topic("story", self.town.public())

    def _tidy(self):
        """Une fois par jour : ce qui ne peut plus resservir s'oublie, pour tourner des mois sans grossir."""
        w, old = self.w, int(self.w.now // 24) - KEEP_DAYS
        w.forget(KEEP_DAYS)
        self.follower.catch_up()
        gone = w.archive(30)                       # à ranger ailleurs le jour où l'on gardera quelque chose
        self.follower.shorter(len(gone["rows"]))
        self.log("archive", rows=len(gone["rows"]), seal=gone["seals"][-1][1])
        self.kept.clear()
        self.turned = {who: rows for who, rows in self.turned.items() if rows and who in self.present}
        for who, rows in list(self.noted.items()):
            self.noted[who] = rows = {o: r for o, r in rows.items() if r[1] >= old}
            if not rows:
                del self.noted[who]
        for rid in [r for r, run in self.x.runs.items() if run.over is not None and w.now - run.at > 24 * KEEP_DAYS]:
            del self.x.runs[rid]
            self.ended.discard(rid)
            self.shown.pop(rid, None)
        self.visited &= self.x.runs.keys()
        self.member = {who: rid for who, rid in self.member.items() if rid in self.x.runs}
        # Prises de butin : « w:jour:… » pour une créature du monde, « donjon:salle:place » pour une d'expédition.
        claims = self.x.ledger.claims
        for key in [k for k in claims if ((World.day_of(k[0][2:]) or 0) < old if k[0].startswith("w:") else k[0].partition(":")[0] not in self.x.runs)]:
            del claims[key]
        self.roster.tidy(KEEP_DAYS)
        watched = self.game.bank.signals()
        if watched:
            self.log("à regarder", accounts=watched)    # reste ici : ni les zones ni les joueurs ne doivent le savoir

    def _prove(self):
        """Relit le journal scellé, un morceau par battement, et compte tout l'or chaque minute. Au moindre écart, plus rien ne s'écrit."""
        w, bad = self.w, []
        if len(w.seals) > 1:
            at = self.proved % (len(w.seals) - 1)
            (a, mark), (b, after) = w.seals[at], w.seals[at + 1]
            self.proved = at + 1
            if World._hash(w.log[a:b], mark) != after:
                bad.append("journal modifié après coup")
        if w.now - self.summed_h >= SUMS_H:
            self.summed_h = w.now
            bad += self.sums() + self.game.tides.audit()
        if bad:
            self.stopped = " ; ".join(bad)
            self.log("arrêt", why=self.stopped)
            self.say("alarm", text=clip("Le grand livre ne s’écrit plus : " + self.stopped, 400))

    def sums(self):
        """Les invariants de `World.audit`, sans relire tout le journal : l'or et les objets se retrouvent tous."""
        w, held, bad = self.w, {}, []
        if sum(w.gold.values()) != w.minted - w.burned or min(w.gold.values(), default=0) < 0:
            bad.append("or créé ou perdu hors journal")
        for (_, item_id), qty in w.items.items():
            held[item_id] = held.get(item_id, 0) + qty
        if min(w.items.values(), default=0) < 0 or any(held.get(i, 0) != w.made.get(i, 0) for i in {*held, *w.made}):
            bad.append("objet doublé ou perdu")
        return bad


__all__ = ["Books", "COMMANDS", "FACTS"]
