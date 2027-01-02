"""Tout ce que l'on peut dire au grand livre, et ce qu'il annonce : lu dans le code, écrit pour qui fait un écran ou un serveur de zone.

python3 -m server.calls            écrit server/APPELS.md
python3 -m server.calls --check    échoue si cette page a vieilli
"""
import inspect
from pathlib import Path
import re
import sys

from .ledger import books, views

PAGE = Path(__file__).resolve().parent / "APPELS.md"
LETTERS = {"s": "texte", "x": "texte libre", "i": "entier", "n": "entier ou rien", "o": "texte ou rien", "b": "vrai ou faux", "f": "nombre", "w": "personne", "p": "liste de personnes",
           "l": "liste", "t": "liste de textes", "v": "liste de valeurs", "P": "point `[x, y, hauteur]`", "m": "ce que chacun a bu", "T": "coups donnés et reçus par chacun"}


def row(name, form, method, note=""):
    must, kinds = len(form.partition("/")[0]), form.replace("/", "")
    names = [x for p in inspect.signature(method).parameters.values() for x in [p.name] * (len(kinds) if p.kind is p.VAR_POSITIONAL else 1)]
    names = names[len(names) - len(kinds):]       # les premiers, comme la personne elle-même, ne sont pas donnés par l'appelant
    args = [f"{arg} : {LETTERS[kind]}" + ("" if at < must else ", facultatif") for at, (arg, kind) in enumerate(zip(names, kinds, strict=True))]
    said = " ".join((inspect.getdoc(method) or "").split("\n\n")[0].split())
    said = re.split(r"(?<=[.;]) (?=[A-ZÀÉÊÎ`«])", said)[0].rstrip(".")
    return "| `%s` | %s | %s |" % (name, " ; ".join(args) or "rien", (note + said).replace("|", "\\|"))


def table(title, notes, head, rows):
    return ["", "## " + title, "", notes, "", head, "|---|---|---|" if head.count("|") == 4 else "|---|---|", *rows]


def page():
    b = books.Books(seed=1, secret=bytes(32))
    owner = lambda name: getattr(b.game, name, None) or getattr(b.desk, name)
    acts = [row(name, form, getattr(owner(part), method), "**Par le serveur de zone.** " if name in b.attested else "") for name, (part, method, form) in books.COMMANDS.items()]
    return "\n".join((
        "# Pages, demandes et faits", "",
        "Écrit par `python3 -m server.calls` depuis le code du grand livre : ne pas modifier à la main. Une ligne sans phrase dit tout dans son nom. Un argument facultatif s'omet, il ne se donne jamais vide.",
        *table("Ce qu'un joueur demande à lire", "`ClientLink::ask(page, arguments)`. La réponse revient dans `Answer`.", "| Page | Arguments | Ce qu'elle montre |",
               [row(name, form, method) for name, (form, method) in {**views.VIEWS, **books.PAGES}.items()]),
        *table("Ce qu'un joueur demande à faire", "`ClientLink::act(demande, arguments)`. La réponse revient dans `Done`, une seule fois. Une demande marquée « par le serveur de zone » se refuse à un joueur : le serveur de zone la transmet par le fait `do`, après avoir vérifié la distance.",
               "| Demande | Arguments | Ce qu'elle fait |", [row(name, form, method) for name, (form, method) in books.DEEDS.items()] + acts),
        *table("Ce qu'un serveur de zone constate", "`ZoneLink::fact(personne, fait, arguments)`. La réponse revient dans l'ordre `Noted`.", "| Fait | Arguments | Ce qu'il fait |",
               [row(name, form, method) for name, (form, method, _) in books.FACTS.items()]),
        *table("Ce que le grand livre annonce de lui-même", "L'événement `News` du jeu. Le nom du genre est dans `what`, le contenu dans `value`.", "| Genre | Ce qui vient d'arriver |",
               ["| `%s` | %s |" % (kind, said) for kind, said in books.NEWS.items()] + ["| `%s` | À tout le monde : %s |" % (kind, said) for kind, said in books.CRIES.items()]),
    )) + "\n"


def main(args):
    text = page()
    if "--check" in args:
        if not PAGE.exists() or PAGE.read_text("utf-8") != text:
            print("server/APPELS.md a vieilli : lancer python3 -m server.calls")
            return 1
        print("server/APPELS.md est à jour.")
        return 0
    PAGE.write_text(text, "utf-8", newline="\n")
    print("server/APPELS.md écrit.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
