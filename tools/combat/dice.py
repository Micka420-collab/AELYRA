"""Hasard du serveur : butin, robes, portées, graines de combat.

Le générateur du moteur (`engine.Rng`) est rapide et rejouable, donc aussi
devinable par qui observe assez de résultats. Il ne sert qu'à l'intérieur d'un
combat. Tout ce qui a de la valeur se tire ici : chaque nombre est une empreinte
calculée avec un secret que seul le serveur connaît. En connaître mille n'apprend
rien sur le suivant.
"""
from hashlib import sha256
import hmac


class Dice:
    """`next` donne le tirage suivant, `at` une suite à part, toujours la même pour la même étiquette."""

    def __init__(self, secret, label):
        self.key = hmac.new(secret, ("dice|%s" % (label,)).encode(), sha256).digest()
        self.state = 0                             # tirages déjà faits : revenir en arrière rend les mêmes nombres

    def next(self):
        self.state += 1
        return (int.from_bytes(hmac.new(self.key, b"%d" % self.state, sha256).digest()[:7], "big") >> 3) / 2 ** 53      # 53 bits : jamais arrondi à 1

    def at(self, label):
        """Tirages liés à un fait précis. Les demander plus tôt, plus tard ou deux fois n'y change rien."""
        return Dice(self.key, label)

    def seed(self):
        """Graine d'un combat : la connaître ne dit rien des autres tirages."""
        return 1 + int(self.next() * 2 ** 31)
