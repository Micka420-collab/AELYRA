"""Registre de la boutique : tout ou rien, une seule fois, et un journal qu'on ne réécrit pas sans que cela se voie.

Séparé du grand livre du jeu : il tient les commandes, les euros et les pièces, jamais l'or. Voir `till.py`.
"""
from copy import deepcopy
from hashlib import sha256
import re

from .catalog import DAY, need

MAX_REQUESTS = 300                         # demandes réussies par compte et par jour : borne la mémoire qu'un client peut occuper
KEY = re.compile(r"([0-9]{1,6}):[!-~]{1,60}")
ACCOUNT = re.compile(r"a:[0-9A-Za-z_-]{1,40}")


def moment(now):
    return type(now) is int and 0 <= now < 2 ** 37


class Ledger:
    def __init__(self, now):
        need(moment(now), "Heure invalide")
        self.now = now
        self.log, self.marks = [], []      # journal, ajout seul ; chaque empreinte contient la précédente
        self.done = {}                     # jour de la clé -> compte -> clé -> (empreinte de la demande, résultat)
        self.oldest_day = 0
        self._undo = None

    # -- demandes ---------------------------------------------------------------
    def run(self, key, account, action, *args):
        """Exécute `action(account, *args)` une seule fois pour cette clé ; la rejouer rend le même résultat.

        La clé s'écrit « jour:suite ». Elle est rangée par compte : personne ne peut occuper ni deviner celle d'un autre."""
        dated = KEY.fullmatch(key) if type(key) is str else None
        need(dated, "Clé de demande invalide")
        need(type(account) is str and ACCOUNT.fullmatch(account), "Compte invalide")
        day, print_ = int(dated[1]), sha256(repr((action.__qualname__, args)).encode()).digest()
        mine = self.done.get(day, {}).get(account, {})
        if key in mine:
            need(mine[key][0] == print_, "Clé déjà utilisée pour une autre demande")
            return deepcopy(mine[key][1])
        need(self.oldest_day <= day <= self.now // DAY + 1, "Demande trop ancienne ou datée du futur")
        need(len(mine) < MAX_REQUESTS, "Trop de demandes aujourd’hui")
        result = self.apply(action, account, *args)
        self.done.setdefault(day, {}).setdefault(account, {})[key] = (print_, deepcopy(result))
        return result

    def apply(self, action, *args):
        """Réussit en entier ou ne laisse aucune trace. Sert aussi aux faits que le serveur constate."""
        if self._undo is not None:
            raise RuntimeError("Transaction imbriquée")
        self._undo, mark = [], len(self.log)
        try:
            return action(*args)
        except BaseException:
            for step in reversed(self._undo):
                step()
            del self.log[mark:], self.marks[mark:]
            raise
        finally:
            self._undo = None

    # -- modifications --------------------------------------------------------------
    def _back(self, step):
        if self._undo is None:
            raise RuntimeError("Modification hors transaction")
        self._undo.append(step)

    def change(self, obj, **values):
        """Modifie des attributs en gardant de quoi revenir en arrière."""
        old = {name: getattr(obj, name) for name in values}
        self._back(lambda: obj.__dict__.update(old))
        obj.__dict__.update(values)

    def assign(self, table, key, value):
        """Même chose pour une entrée de dictionnaire ; None la retire."""
        had, old = key in table, table.get(key)
        self._back(lambda: table.__setitem__(key, old) if had else table.pop(key, None))
        if value is None:
            table.pop(key, None)
        else:
            table[key] = value

    # -- journal -------------------------------------------------------------------
    @staticmethod
    def _chain(last, row):
        return sha256((last + repr(row)).encode()).hexdigest()

    def write(self, kind, *facts):
        if self._undo is None:
            raise RuntimeError("Écriture hors transaction")
        self.log.append((self.now, kind, *facts))
        self.marks.append(self._chain(self.marks[-1] if self.marks else "", self.log[-1]))

    def head(self):
        """Longueur et dernière empreinte du journal, à copier chaque jour hors de ce serveur."""
        return len(self.marks), self.marks[-1] if self.marks else ""

    def follows(self, head):
        """Vrai si le journal prolonge une tête copiée plus tôt : le passé n'a pas été réécrit depuis."""
        count, mark = head
        return count <= len(self.marks) and (self.marks[count - 1] if count else "") == mark and self.sealed()

    def sealed(self):
        last = ""
        for row, mark in zip(self.log, self.marks):
            last = self._chain(last, row)
            if last != mark:
                return False
        return len(self.log) == len(self.marks)
