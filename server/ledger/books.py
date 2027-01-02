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
from tools.diamonds import desk
from tools.estate import game
from tools.estate.game import CHECKS, Game
from tools.estate.world import DATA, Refused, World, need
from tools.world.ronde import Ronde

from ..wire import Bad, Contract
from .roster import Roster, Turned
from .screens import Wanted                        # ses pages s'ajoutent à celles de `views`
from .town import Town
from .views import VIEWS, Board, Follower, Watched, call, table
from .voices import Voices

COMMANDS = {**game.COMMANDS, **desk.COMMANDS}      # tout ce qu'un personnage peut demander

HOUR = 3_600_000                                   # une heure du monde, en millisecondes
SEAL_H, SUMS_H = 1 / 12, 1 / 60                    # un sceau toutes les cinq minutes, un compte des soldes et un rangement chaque minute
KEEP_DAYS = 1                                      # au-delà, une demande ou un fait renvoyé est refusé, jamais rejoué. Un jeu n'insiste que quelques minutes
SEAL_ROWS, MAX_ROWS = 2000, 200_000                # lignes du journal sous un sceau, et gardées en mémoire : environ 60 Mo
REFUSALS = 64                                      # derniers refus gardés par personne : bien plus qu'un jeu n'en a en route à la fois
ORIGINS = 64                                       # serveurs de zone dont on retient le dernier fait, par personne
STROLL = 60                                        # battements pour revoir tout le monde présent, une personne après l'autre
TOO_OLD = "Cette demande est trop ancienne pour être retrouvée. Vérifie ton sac et ton or."
PERSON = re.compile(r"c:[A-Za-z0-9_-]{1,22}")      # comme `keys::good_who` du Royaume
LETTERS = {**CHECKS, "f": lambda v: type(v) in (int, float) and math.isfinite(v) and 0 <= v < 1e6,
           "w": lambda v: type(v) is str and PERSON.fullmatch(v) is not None, "p": lambda v: type(v) is list and len(v) <= 100 and all(LETTERS["w"](x) for x in v),
           "t": lambda v: type(v) is list and len(v) <= 40 and all(CHECKS["s"](x) for x in v), "v": lambda v: type(v) is list and len(v) <= 8,
           "m": lambda v: type(v) is dict and len(v) <= 100 and all(LETTERS["w"](p) and LETTERS["t"](items) for p, items in v.items()),
           "x": lambda v: type(v) is str and len(v) <= 128,              # texte libre, vide compris : la fiche dira ce qui ne va pas
           "P": lambda v: type(v) is list and len(v) == 3 and all(type(x) in (int, float) and math.isfinite(x) and abs(x) < 1e7 for x in v),      # un point, en mètres
           "T": lambda v: type(v) is dict and len(v) <= 100 and all(LETTERS["w"](p) and type(row) is list and len(row) == 2 and all(type(n) is int and 0 <= n < 10000 for n in row) for p, row in v.items())}
# Ce qu'un compte demande pour lui-même, hors de tout personnage : (lettres, méthode de la fiche).
DEEDS = {"hero.create": ("xxxx", Roster.create), "hero.delete": ("xx", Roster.delete)}
PAGES = {"heroes": ("", Roster.list), "hero.name": ("x", lambda roster, account, text: {"name": roster.judge(account, text)})}
# Ce que l'équipe décide et que seul ce livre peut faire : (lettres, méthode).
NAMED = {"guild.create": 0, "animal.name": 1, "home.name": 1}      # commande -> rang du nom que d'autres liront
ORDERS = {"first.annul": ("sss", lambda b, dungeon, run, why: b.x.firsts.annul(dungeon, run, why)), "hero.rename": ("wx", lambda b, who, text: b.roster.rename(who, text)),
          "vow.annul": ("ss", lambda b, feat, why: b.desk.vows.annul(feat, why)), "vow.restore": ("ss", lambda b, feat, why: b.desk.vows.restore(feat, why)),
          "voice.decide": ("wi", lambda b, who, hours: b.voices.decide(who, hours))}
FACTS = {}                                         # genre -> (lettres, méthode, clé d'une vie ou None)
# Ce que l'on dit à une personne dès que cela change, puis ce que tout le monde entend (`cry`). Les essais refusent un genre absent d'ici.
NEWS = {"hero": "ce que les autres voient d'elle a changé", "level": "elle monte de niveau", "outfit": "une tenue ou un titre vient de s'ouvrir",
        "barter": "sa table de troc a changé, ou s'est fermée", "swap": "une de ses annonces de troc a trouvé preneur, ou a expiré", "sold": "une de ses ventes est partie",
        "order": "une commande lui est adressée, ou la sienne avance", "flare": "sa fusée a changé ; vide quand elle est éteinte", "welcome": "sa réponse à une fusée est acceptée"}
CRIES = {"sky": "une fusée s'allume ou s'éteint", "first": "un donjon vient d'être fini pour la première fois", "engraved": "un nom de plus sur une stèle d'artisan"}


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
    def __init__(self, contract=None, rules=None, seed=None, secret=None, folder=DATA, log=None, past=(), born=None, refused=(), silent=None, keep=None):
        """`seed` rend une partie rejouable : pour les essais. Un vrai serveur donne seulement `secret`, ses 32 octets à lui.

        `past` : naissances des livres morts qui ont tenu le même verrou. `born` note la nôtre avant que nous la disions.
        `refused` : lignes du fichier des noms refusés. `silent` et `keep` : voix coupées à garder d'une vie à l'autre, voir `voices.py`."""
        self.c = contract or Contract()
        self.game = g = Game(rules, seed, secret)
        self.w, self.x = g.world, g.expeditions
        self.town = Town(self.w, self.x, folder)
        self.ronde = Ronde.load(folder / "world" / "ronde.json")
        self.secret = secret or b""
        self.log = log or (lambda kind, **row: None)
        network = json.loads((folder / "network.json").read_text("utf-8"))
        self.attested = frozenset(network["attested"])
        self.boot, self.past, self.born = None, list(past), born or (lambda birth: None)    # le Royaume donne le numéro de naissance
        self.trusted = False                       # le Royaume nous a déjà confié la banque : ce que nous savons compte
        self.opened = None                         # heure d'ouverture du monde, donnée par le Royaume
        self.stopped = ""                          # raison pour laquelle plus rien ne s'écrit
        self.away = ""                             # raison pour laquelle le Royaume ne veut pas de ce livre-ci
        self.out = []                              # messages pour le Royaume, déjà écrits, dans l'ordre

        self.roster = r = Roster(self.w, folder, sha256(b"personnages|" + self.secret).digest(), refused)
        r.zone = lambda who: g.truces.entered.get(who, ("",))[0]
        r.busy, r.farewell = self._busy, self._farewell
        self.sheets = {}                           # personnage -> école d'armes en main, dite par la zone
        self.faces = {}                            # personnage -> son niveau et ce que les autres voient de lui, comme le Royaume le sait
        self.rounds = []                           # présents qu'il reste à revoir, voir `_stroll`
        self.met = {}                              # croisement en cours -> personnes qui l'ont déjà vécu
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
        self.crew = ()                             # expédition dont une voix vient de dire l'issue d'un combat
        self.near = self.spot = None               # équipiers proches et endroit exact, dits par la zone pendant une commande faite sur place
        self.number = ""                           # numéro du fait en cours
        self.legends = {}                          # personnage supprimé -> son nom, s'il est gravé sur une stèle
        self.lying = {}                            # zone -> baluchons qui y attendent
        self.swaps = {}                            # objet -> propositions de troc qui le donnent ou le cherchent
        self.cried = ()                            # premières victoires déjà annoncées
        self.topics, self.unsaid = {}, {}          # sujet -> dernière valeur diffusée ; dernière valeur impossible à écrire
        self.count = dict.fromkeys(("acts", "facts", "asks", "refused", "errors", "again"), 0)
        self.day, self.sealed_h, self.summed_h, self.swept_h, self.proved = -1, 0.0, 0.0, 0.0, 0
        # Ce qui bouge dans ces tables se dit à qui cela concerne, quelle que soit la commande ou l'horloge qui l'a bougé.
        g.barter.tables, g.barter.asked, g.barter.board = Watched(g.barter.tables), Watched(g.barter.asked), Watched(g.barter.board)
        g.flares.calls, g.falls.bundles = Watched(g.flares.calls), Watched(g.falls.bundles)
        g.orders.open, g.outfits.fresh, g.workshop.firsts = Watched(g.orders.open), Watched(g.outfits.fresh), Watched(g.workshop.firsts)
        self.wanted = Wanted(g.orders)

        # Les diamants se posent par-dessus le jeu. Une parole limite la force de chacun : tant que les serveurs de zone ne savent pas
        # l'appliquer, aucune ne se donne, sinon elle se tiendrait trop facilement.
        self.desk, self.oaths = desk.Desk(g), network["oaths"]
        offered, self.x.oaths = self.x.oaths, lambda dungeon_id: offered(dungeon_id) if self.oaths else ()
        self.crossing = {frozenset(row["titans"]): row["id"] for row in self.w.rules.raw["crossings"]["records"]}
        self.x.sheet = lambda who: {"class_id": self.sheets.get(who) or need(False, "La zone n’a pas encore présenté ce personnage"), "level": self.w.levels.get(who, 1)}
        g.kitchen.near = lambda a, b, metres: self.near is not None and b in self.near
        g.tides.near = lambda who, anchor, metres: self.near is not None      # la zone a mesuré la distance avant de transmettre
        g.falls.near = lambda who, place, metres: self.spot is not None and math.dist(self.spot, place[2]) <= metres
        g.trails.account = self.pseudonym
        self.voices = Voices(self, silent, keep)

    # -- messages --------------------------------------------------------------------
    def hear(self, name, m):
        """Traite un message du Royaume. Les réponses s'ajoutent à `out`. L'heure se donne à tous les livres qui attendent ; le
        reste, seulement à celui qui tient la banque."""
        self.trusted = self.trusted or name not in ("hello", "away", "clock")
        getattr(self, "_" + name)(**m)
        self._stir()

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
        self.voices.hello()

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
        closed = self.stopped and not command.startswith("voice.")      # couper ou signaler quelqu'un ne touche ni à l'or ni aux objets
        if not known and key not in turned and day is not None and day < self.w.oldest_day:
            answer = (False, None, TOO_OLD)        # faite ou non, plus personne ne le sait
        elif known or not (recall or closed or key in turned):
            answer = self._try(command, job)
            self._after(command, who, args, answer)
        else:
            far = "Tu ne l’as pas entendue récemment" if command == "voice.report" else "Entre d’abord dans le monde."
            answer = turned.get(key) or (False, None, far if recall else "Le comptoir est fermé un moment, pour vérification.")
        if not (answer[0] or known):
            turned[key] = answer
            if len(turned) > REFUSALS:
                del turned[next(iter(turned))]
        self._did(n, answer)

    def _deed(self, who, key, command, args):
        """Qui agit, et comment. « @compte » ne touche qu'à ses personnages ; un personnage, à tout le reste."""
        if command == "voice.report" and not who.startswith("@"):
            return who, lambda: self.voices.report(key, who, *args)
        if not who.startswith("@"):
            at = NAMED.get(command, len(args))
            text = args[at] if at < len(args) else None

            def ask():
                need(type(text) is not str or self.roster.words.decent(text), "Ce nom n’est pas accepté. Choisis-en un autre.")
                return (self.desk if command in desk.COMMANDS else self.game).do(key, who, command, *args)
            return who, ask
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
            self.origin, self.number = origin, id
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
        need(who in self.roster.cards, "Ce personnage n’existe plus")     # supprimé pendant que sa dernière zone était coupée de nous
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
            return self.say("erased", who=who)
        if who not in r.cards:
            twin = self.w.apply(r.learn, who, account, hero)
            if twin:
                self.say("alarm", text=clip("Deux personnages portent le nom « %s » : %s garde le sien, à trancher" % (hero["name"], who), 400))
            self.voices.claimed(who)
        else:
            if account and not r.owner.get(who):
                self.w.apply(r.claim, who, account)
                self.voices.claimed(who)
            elif account and r.owner[who] != account:
                self.log("compte différent", who=who)
        face = self._face(who)
        if {**r.cards[who], **face} == hero:
            self.faces[who] = face
        else:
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
        self.voices.online(who)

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
        if not (region or out):
            self._try("absence", lambda: self.game.absent(who))     # ni troc ni fusée en son absence

    def _order(self, n, command, args):
        """Une décision de l'équipe. Elle n'a pas de clé : le Royaume ne la dit qu'une fois."""
        def job():
            form, method = ORDERS.get(command) or need(False, "Commande inconnue")
            need(fits(form, args), "Demande mal formée")
            need(not self.stopped or command.startswith("voice."), "Le grand livre ne s’écrit plus : " + self.stopped)
            return self.w.apply(method, self, *args)
        answer = self._try("ordre " + command, job)
        self.log("ordre", command=command, args=args, ok=answer[0], why=answer[2])
        if answer[0] and command == "hero.rename":
            self._tell_hero(args[0])
            self.say("tell", who=args[0], kind="hero", value=plain(self.roster.sheet(args[0])))
        self.voices.stir()                         # « c'est fait » se dit après que ce soit vrai
        self._did(n, answer)

    def _clock(self, server_ms):
        """`beat` d'abord : il dit que nous vivons, même si la suite prend du temps, et même si nous ne faisons qu'attendre."""
        self.say("beat")
        self._advance(server_ms)
        self.voices.again()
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
        self.voices.stir()                         # avant la réponse : qui lit « bloqué » n'entend déjà plus
        if what.startswith("guild.") or what == "truce.damage":
            for p in {who, *(a for a in args if type(a) is str and a in self.roster.cards)}:
                self._tell_ties(p)
                self._seen(p)
        elif what.startswith("market.sell_"):
            self.board.touch(result)
            self._gift(who)                        # un animal en vente a quitté l'écurie
        elif what in ("market.buy", "market.cancel"):
            kind, _, owner = self.board.known.get(args[0], ("", 0, ""))
            self.board.touch(args[0])
            if what == "market.buy":
                self.say("tell", who=owner, kind="sold", value={"id": args[0], "kind": kind, "price": args[1]})
        elif what == "dungeon.enter":
            self._tell_run(self.x.runs[result])
        elif what in ("dungeon.leave", "settle", "zone"):      # quitter la zone de l'entrée fait aussi quitter le donjon
            self._tell_team(who)
        elif what in ("animal.move", "animal.release"):
            self._gift(who)
        elif what == "sheet" and who in self.roster.cards and result:
            self._tell_hero(who)
        elif what == "hero.delete":
            self.faces.pop(args[0], None)
            self.say("erased", who=args[0])
        elif what.startswith("tide."):
            self._topic("tide", self._nests())
        elif what in ("works.give", "quest"):
            self._news(g)
        elif what in ("barter.take", "barter.agree"):
            self._stir(done=True)
        for p in self.crew if what == "settle" else (who,):     # une seule voix dit l'issue d'un combat, et il change tout le groupe
            self._seen(p)

    def _stir(self, done=False):
        """Ce qui vient de bouger dans les tables suivies. `done` : un troc vient d'aboutir, il n'a été ni rompu ni repris."""
        g, out = self.game, lambda who, kind, value: self.say("tell", who=who, kind=kind, value=plain(value))
        people = {}                                # dans l'ordre, et chacun une fois
        for _, old, now in g.barter.tables.drain():
            people.update(dict.fromkeys((now or old)["sides"], done and now is None))
        for who, old, now in g.barter.asked.drain():
            for p in (who, *(row[0] for row in (old, now) if row)):
                people.setdefault(p, False)
        for who, dealt in people.items():
            out(who, "barter", {**table(self, who), "done": dealt})
        for lid, old, now in g.barter.board.drain():
            for item_id, _ in ((now or old)["give"], (now or old)["want"]):
                if now is not None:
                    self.swaps.setdefault(item_id, {})[lid] = None
                else:
                    self.swaps[item_id].pop(lid, None)
            if now is None:
                out(old["owner"], "swap", {"id": lid, "give": old["give"], "want": old["want"], "done": done})
        for qid, old, now in g.flares.calls.drain():
            if old is None or now is None:         # sans nom : la page du ciel dit le reste à qui le regarde
                self.say("cry", kind="sky", value=self._flare(qid, now))
            if now is None:
                out(old["who"], "flare", None)
            elif old is not None:
                out(now["who"], "flare", call(self, qid))
                for friend in now["friends"]:
                    if friend not in old["friends"]:
                        self.say("join", who=friend, **{"with": now["who"]})
                        out(friend, "welcome", self._flare(qid, now))
        for oid, old, now in g.orders.open.drain():
            self.wanted.touch(oid)
            if old is None and "to" in now:
                out(now["to"], "order", {"id": oid, "asked": True})      # quelqu'un compte sur elle, avant de demander à tout le monde
            elif old is not None and now is not None and now["qty"] < old["qty"]:
                out(now["owner"], "order", {"id": oid, "asked": False, "arrived": old["qty"] - now["qty"], "left": now["qty"]})
        for who, old, now in g.outfits.fresh.drain():
            if fresh := (now or frozenset()) - (old or frozenset()):
                out(who, "outfit", {"fresh": sorted(fresh)})
        for feat, _, (who, hour) in g.workshop.firsts.drain():
            self.say("cry", kind="engraved", value={"feat": feat, "name": self.name(who), "at_ms": self._ms(hour)})
        for bid, old, now in g.falls.bundles.drain():
            kind, where, _ = (now or old)["place"]
            if kind == "zone" and now is not None:
                self.lying.setdefault(where, {})[bid] = now
            elif kind == "zone":
                self.lying[where].pop(bid, None)
        news = self.x.firsts.news
        if news is not self.cried:
            for row in news:
                if not any(row is known for known in self.cried):
                    self.say("cry", kind="first", value={"dungeon": row["dungeon"], "sure": row["fact"] == "dungeon.engraved", "at_ms": self._ms(row["at"]),
                                                         "names": [self.name(p) for p in row["names"]], "guild": self.guild(row["guild"])})
                    self.log("première victoire", **row, runs=[x["run"] for x in self.x.firsts.teams.get(row["dungeon"], ()) if x["names"] == row["names"]])
            self.cried = news
        self.voices.stir()

    def _flare(self, qid, c):
        if c is None:
            return {"id": qid, "until_ms": 0}
        tube = self.game.flares.r["tubes"][c["item"]]
        return {"id": qid, "dungeon": c["dungeon"], "zone": c["zone"], "item": c["item"], "seen": tube["seen"], "carries": tube["carries"], "until_ms": self._ms(c["until"])}

    def name(self, who):
        """Nom à montrer. Celui d'un personnage supprimé reste sur la stèle où il est gravé, et nulle part ailleurs."""
        return self.roster.name(who) or self.legends.get(who, "")

    def guild(self, gid):
        found = self.game.guilds.guilds.get(gid)
        return found.name if found else ""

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

    def _face(self, who):
        """Ce que sa fiche emporte jusqu'aux zones, et que tout le monde voit : niveau, plaques, titre, tenue gagnée, guilde."""
        seen = self.game.evolution.seen(who)
        return {"level": seen["level"], "seen": plain({key: value for key, value in seen.items() if key not in ("name", "level")})}

    def _tell_hero(self, who):
        account = self.roster.owner.get(who)
        if account:                                # sans compte, le Royaume ne saurait pas à qui le donner
            self.faces[who] = face = self._face(who)
            self.say("hero", who=who, account=account, hero={**self.roster.cards[who], **face})

    def _seen(self, who):
        """Redit sa fiche dès que les autres doivent voir autre chose, et annonce à la personne le niveau qu'elle vient de gagner."""
        old = self.faces.get(who)
        if old is None or who not in self.roster.cards or self._face(who) == old:
            return
        self._tell_hero(who)
        level = self.faces[who]["level"]
        if level > old["level"]:
            self.say("tell", who=who, kind="level", value={"level": level, "from": old["level"]})

    def _stroll(self):
        """Une plaque qui pousse, un titre qui change de main, une guilde dissoute : ce qui change sans que la personne ne fasse rien se
        voit en une minute, sans jamais relire tout le monde d'un coup."""
        if not self.rounds:
            self.rounds = list(self.present)
            self.pace = len(self.rounds) // STROLL + 1
        for who in self.rounds[-self.pace:]:
            self._seen(who)
        del self.rounds[-self.pace:]

    def _tell_run(self, run):
        """Dit une expédition quand elle s'ouvre, quand quelqu'un la quitte, puis quand elle finit. `fresh` : personne n'y est encore
        entré, la salle est à ouvrir et tout le monde à y conduire. Quittée sans la finir, ou perdue trois fois, elle n'a plus
        personne : qui s'y trouve encore est reconduit dehors ; gagnée, on s'y attarde autant qu'on veut."""
        team = [] if run.over in ("left", "lost") else sorted(run.present)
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
        if g.barter.posted.get(who):
            return "Retire d’abord ses propositions du tableau de troc."
        if any(g.orders.open[oid]["owner"] == who for oid in g.orders.mine.get(self.pseudonym(who), ())):
            return "Reprends d’abord ses commandes au comptoir."
        if any(who in (row["from"], row["to"]) for row in g.bank.pending.values()):
            return "De l’or est encore en route par la banque. Attends qu’il arrive."
        if any(a.unique for a in g.herd.of(who)):
            return "Il n’y a qu’une monture comme la sienne au monde : elle reste avec lui."
        mine = [who, *(c.holder for c in g.bank.of(who)), *("k:" + b["id"] for b in g.falls.of(who))]
        if any(self.w.count(holder, item_id) for item_id, row in self.w.rules.items.items() if row["rarity"] == "mythic" for holder in mine):
            return "Il garde un objet que le monde ne reverra pas. Confie-le d’abord à quelqu’un."
        if any(who == heir for rows in self.x.firsts.teams.values() for t in rows for heir, _ in t["heirs"]):
            return "Une première victoire sèche encore sur sa stèle, et une relique l’y attend. Attends qu’elle soit gravée."
        return ""

    def _farewell(self, who):
        """Tout ce qui n'était qu'à lui disparaît avec lui. Le journal garde chaque pièce et chaque objet, donc les comptes tombent juste."""
        g, w = self.game, self.w
        if who in self.x.inside:
            self.x.moved(who, None)
        for bundle in g.falls.of(who):
            g.falls._gone(bundle["id"])
        firsts, stones = self.x.firsts, self.x.firsts.stones.values()
        if any(who in t["names"] for rows in (*(s["teams"] for s in stones), *firsts.teams.values()) for t in rows) or any(row and who in row for row in (*(s["alone"] for s in stones), *firsts.alone.values())) or \
                any(row[0] == who for row in g.workshop.firsts.values()):
            w.assign(self.legends, who, self.roster.name(who))
        for e in g.estates.owned.values():         # ni sa signature, ni ses encoches ne restent chez les autres
            if any(who in row for row in (*e.book, *e.notches, *e.journal, *(row for rows in e.shown.values() for row in rows))):
                g.keepsakes.erase(who, e.id, who)
        if who in g.careful.open:                  # l'ouvrage commencé se perd avec les mains qui le tenaient
            work = g.careful.open[who]
            for row in w.rules.recipes[work["recipe"]]["inputs"]:
                w.move("m:" + work["id"], None, row["item_id"], row["qty"] * work["count"], "farewell")
            w.assign(g.careful.open, who, None)
        w.assign(g.signs.hung, who, None)
        for key in [key for key in g.evolution.solo if key[1] == who]:
            w.assign(g.evolution.solo, key, None)  # une personne absente ne tient pas la marée à la place d'une autre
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
        self.voices.bury(who)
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
    @fact("si/s")
    def on_sheet(self, who, class_id, level, voie=None):
        """École et voie en main, présentées à chaque arrivée et à chaque changement : la zone n'en laisse changer que hors combat. Rend
        vrai si sa fiche est à redire : elle vient de changer, ou cette zone joue avec un autre niveau que le sien. Le niveau se gagne
        et se tient ici : aucune zone ne peut le donner."""
        need(class_id in self.x.ref.classes and 1 <= level <= 100 and (voie is None or voie in self.roster.voies), "Fiche invalide")
        self.w.assign(self.sheets, who, class_id)
        card = self.roster.cards.get(who)
        changed = card is not None and (card["school"], card["voie"]) != (class_id, voie or card["voie"])
        if changed:
            self.roster.change(who, class_id, voie or card["voie"])
        return changed or level != self.w.levels.get(who, 1)

    @fact("sb")
    def on_zone(self, who, zone_id, confirmed):
        """Entrée dans une zone. Le Royaume a vérifié qu'elle est bien dans la région où vit cette personne. Rend les baluchons qu'elle
        peut y dénouer, les siens d'abord."""
        self.game.truces.enter(who, zone_id, confirmed)
        if zone_id != self.game.tides.r["zone_id"]:
            self.game.tides.bank(who)              # quitter les toits met les nacres à l'abri
        rows = [(b["owner"] != who, bid, b) for bid, b in reversed(self.lying.get(zone_id, {}).items()) if b["others"] or b["owner"] == who]
        rows.sort(key=lambda row: row[0])
        return {"bundles": [{"id": bid, "mine": not other, "others": b["others"], "spot": b["place"][2], "until_ms": self._ms(b["until"])} for other, bid, b in rows[:200]]}

    @fact("b")
    def on_struck(self, who, gave):
        """Un coup donné, ou reçu, met cette personne en combat. La zone le redit toutes les quelques secondes, pas à chaque coup."""
        self.game.truces.struck(*((who, None) if gave else (None, who)))

    @fact("ss/ssf")
    def on_slain(self, who, creature_id, instance, variant="base", age="adult", seconds=None):
        """Une créature vaincue paie une fois chaque personne qui l'a combattue. `instance` est daté, comme un fait : un jour oublié ne
        se paie plus. `variant`, `age` : ceux qu'avait cette créature, qui changent son butin. `seconds` : temps de combat de cette
        personne depuis sa dernière prise, pour l'usure."""
        day, today = World.day_of(instance), int(self.w.now // 24)
        need(day is not None and today - KEEP_DAYS <= day <= today + 1, "Créature sans date valable")
        gold, items = self.game.hunt.slain(who, self.x.sheet(who)["class_id"], creature_id, instance, seconds, variant, age)
        return {"gold": gold, "items": items}

    @fact("si")
    def on_gather(self, who, item_id, qty):
        return self.game.hunt.gather(who, item_id, qty)

    @fact("P")
    def on_fell(self, who, spot):
        """Morte hors d'un donjon, et personne ne l'a relevée à temps. `spot` : où reste son baluchon. Rend la zone où elle se réveille,
        et ce que la scène montre aux autres. Dans un donjon, `settle` compte déjà la défaite."""
        found = self.game.falls.fallen(self.number, who, tuple(spot))
        left = self.game.falls.bundles.get(found["bundle"])
        return {**found, "others": left is not None and left["others"], "until_ms": self._ms(left["until"]) if left else None}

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
        self.game.evolution.tell(who, "quest", quest_id)
        return found

    @fact("si")
    def on_mission(self, who, mission_id, size):
        return self.game.missions.finish(who, mission_id, size)

    @fact("ss")
    def on_vote(self, who, choice_id, option):
        self.town.vote(who, choice_id, option)
        self.game.evolution.tell(who, "vote", choice_id)

    @fact("s")
    def on_ruin(self, who, ruin_id):
        """A lu la stèle d'une ruine, sur place."""
        self.game.evolution.tell(who, "ruin", ruin_id)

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

    @fact("sv/pP")
    def on_do(self, id, who, command, args, near=(), spot=None):
        """Commande d'un joueur qui dépend d'un lieu : la zone l'a vu au bon endroit, avec qui, et la transmet."""
        need(command in self.attested, "Cette commande ne passe pas par une zone")
        self.near, self.spot = frozenset(near), spot
        try:
            return self.game.do(id, who, command, *args)
        finally:
            self.near = self.spot = None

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
        """A bougé pendant que son sablier coulait, ou que ses mains dénouaient un baluchon : tout s'arrête."""
        self.game.belt.stirred(who)
        self.game.falls.stirred(who)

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
        garde changent à chacun. `oath` : la parole donnée à la porte ; personne ne s'y bat plus fort que `strength` fois quelqu'un de
        ce niveau, voir `tempered` dans tools/diamonds/vows.py."""
        run = self._run(who, rid)
        if run.fight is not None:
            origin, found = self.fights.get(rid, ("", {}))
            if origin == self.origin:
                here = [p for p in found["players"] if p in run.present]       # qui a quitté l'expédition depuis n'y est plus
                return {**found, "players": here, "belts": {p: b for p, b in found["belts"].items() if p in here}}
            self.x.broken(rid, run.fight)
        found = self.x.begin(rid, True)
        found["effects"] = {p: self._effects(p) for p in found["players"]}
        d = self.x.ref.dungeons[run.dungeon]
        found["oath"] = run.oath and {"word": run.oath, "level": d["recommended_level"], "strength": self.desk.c.doors[run.dungeon]["strength_percent"] / 100}
        self.w.assign(self.fights, rid, (self.origin, found))
        return found

    @fact("ssbfp/mT")
    def on_settle(self, who, rid, fight_id, won, seconds, present, drunk=None, tally=None):
        """L'issue d'un combat. `present` : les corps qui s'y trouvaient. Être ailleurs ne paie pas, mais on peut revenir. `drunk` :
        ce que chacun a bu de sa ceinture, {personnage: [objets]}, à dire dès que quelqu'un en portait une, même si rien n'a été bu.
        `tally` : {personnage: [chutes, fioles bues]} de tous ceux-là. Un compte incomplet ne vaut rien, mais ne retient pas l'issue.
        À la troisième défaite (« lost »), le donjon rejette tout le monde et garde ce qu'on y portait."""
        run = self._run(who, rid)
        self.crew = sorted(run.present)
        here = run.present & frozenset(present)
        need(who in here, "Relevé invalide")
        away, boss = run.present - here, [r["creature_id"] for r in run.rooms[run.index]["spawn"]]
        self.w.touch(run)
        run.present = here
        tally = tally and {p: row for p, row in tally.items() if p in run.fighters}
        if not (tally and here <= tally.keys() and all(tally[p][1] >= len(items) for p, items in (drunk or {}).items() if p in tally)):
            tally = None
        found = self.x.settle(rid, fight_id, won, seconds, drunk, tally)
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
                ("pistes", self._trails), ("chantier", self._works), ("votes", self.town.close), ("nouvelles", lambda: self._news(g)), ("fiches", self._stroll)]
        today = int(w.now // 24)
        if today != self.day:
            self.day = today
            jobs.append(("ménage", self._tidy))
        if w.now - self.sealed_h >= SEAL_H or len(w.log) - w.seals[-1][0] >= SEAL_ROWS:
            self.sealed_h = w.now
            jobs.append(("sceau", self._seal))
        if w.now - self.swept_h >= SUMS_H:
            self.swept_h = w.now
            jobs += [("rangement", g.hourly), ("paroles", self.desk.hourly)]
        jobs.append(("contrôle", self._prove))
        for name, job in jobs:
            self._try(name, job)

    def _crossings(self, now_s):
        """Quand deux villes se croisent, leurs marchés se touchent : même table que la carte et que le Royaume."""
        for m in self.ronde.meetings(now_s, now_s + 1):
            until = (m.end * 1000 - self.opened) / HOUR
            if until > self.w.now and not self.game.cities.touching(m.a, m.b):
                self.w.apply(self.game.cities.meet, m.a, m.b, until)
            self._lived(m.a, m.b)
        self.met = {pair: people for pair, people in self.met.items() if self.game.cities.touching(*pair)}

    def _lived(self, a, b):
        """Être dans l'une des deux villes pendant qu'elles se croisent compte une fois par croisement, pour chacun."""
        cities, told = self.game.cities, self.met.setdefault((a, b), set())
        scene = self.crossing.get(frozenset(cities.r[city]["titan_id"] for city in (a, b)))
        for who in [who for who in self.present if who not in told and cities.of(who) in (a, b)] if scene else ():
            told.add(who)
            self._try("croisement", lambda who=who: self.game.evolution.tell(who, "crossing", scene))
            self._seen(who)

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
        self.voices.tidy()
        for what, rows in (("comptes", self.game.bank.signals()), ("paroles", self.desk.vows.watch())):
            if rows:
                self.log("à regarder", what=what, rows=rows)        # reste ici : ni les zones ni les joueurs ne doivent le savoir

    def _seal(self):
        """Scelle les lignes nouvelles du journal, et laisse partir les plus vieilles quand il y en a trop : les soldes, eux, restent
        entiers. Le jour où l'on gardera quelque chose, c'est ici qu'elles iront sur le disque, avec leur sceau."""
        w = self.w
        w.seal()
        self.follower.catch_up()                   # à chaque sceau : peu de lignes à la fois
        if len(w.log) <= MAX_ROWS:
            return
        at, mark = next(seal for seal in w.seals if len(w.log) - seal[0] <= MAX_ROWS * 3 // 4)
        w.seals, w.log = [(end - at, x) for end, x in w.seals if end >= at], w.log[at:]
        self.follower.shorter(at)
        self.log("archive", rows=at, seal=mark)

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
            bad += self.sums() + self.game.tides.audit() + self.desk.audit()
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


__all__ = ["Books", "COMMANDS", "CRIES", "FACTS", "NEWS"]
