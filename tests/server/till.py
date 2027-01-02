"""Le vrai grand livre, sauf que chaque nouveau venu y reçoit 1 000 or, de quoi compter au sou près ce qu'une panne laisse passer,
et le niveau donné en second argument : aucune zone ne peut le donner."""
import sys

from server.ledger import __main__ as program
from server.ledger.books import Books

GIFT = 1000


class Till(Books):
    level = 1

    def _online(self, who):
        if who not in self.days:
            self.w.grant(who, GIFT)
        super()._online(who)

    def _tell_hero(self, who):
        self.w.levels[who] = max(self.level, self.w.levels.get(who, 1))
        super()._tell_hero(who)


if __name__ == "__main__":
    program.Books = Till
    Till.level = int(sys.argv[2])
    program.main(sys.argv[1])
