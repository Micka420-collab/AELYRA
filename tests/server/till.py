"""Le vrai grand livre, sauf que chaque nouveau venu y reçoit 1 000 or : de quoi compter au sou près ce qu'une panne laisse passer."""
import sys

from server.ledger import __main__ as program
from server.ledger.books import Books

GIFT = 1000


class Till(Books):
    def _online(self, who, name, account):
        if who not in self.names:
            self.w.grant(who, GIFT)
        super()._online(who, name, account)


if __name__ == "__main__":
    program.Books = Till
    program.main(sys.argv[1])
