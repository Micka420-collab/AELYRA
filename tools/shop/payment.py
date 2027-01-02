"""Ce que dit le prestataire de paiement : signé, exact, et compté une seule fois.

Aucun prestataire n'est branché. Une notification est lue ici sous une forme à
nous ; un adaptateur devra traduire celle du prestataire choisi. Les états portent
les noms de l'interface Steam, qui sont les plus détaillés.
"""
import hmac

from .catalog import between, matches, need, one_of, shape, strict_json

# Un état ne revient jamais en arrière : une notification en retard ou en double a un rang déjà dépassé.
RANK = {"Init": 0, "Approved": 1, "Failed": 2, "Succeeded": 3, "PartialRefund": 4, "Refunded": 5, "Chargedback": 6, "RefundedSuspectedFraud": 6, "RefundedFriendlyFraud": 6}
REVERSED = ("Refunded", "Chargedback", "RefundedSuspectedFraud", "RefundedFriendlyFraud")
TOLERANCE_S = 300                          # une notification signée ne se rejoue pas au-delà de cinq minutes
BODY_MAX = 4096
KEY_MIN = 32
AMOUNT_MAX = 10 ** 7

FACT = {
    "order": matches(r"[1-9][0-9]{0,19}"), "state": one_of(*RANK), "cents": between(0, AMOUNT_MAX),
    "refunded_cents": between(0, AMOUNT_MAX), "currency": matches(r"[A-Z]{3}"),
}
EVENT = {"event": matches(r"[0-9A-Za-z_.-]{8,80}"), **FACT}
stamped, signed = matches(r"[0-9]{1,12}"), matches(r"[0-9a-f]{64}")


def sign(key, stamp, body):
    """HMAC-SHA256 de l'heure, d'un point et du corps : ni l'une ni l'autre ne peut changer seule."""
    return hmac.new(key, stamp.encode("ascii") + b"." + body, "sha256").hexdigest()


class Gate:
    """Vérifie qu'un message vient du prestataire. Les clés sont données par l'appelant : aucune n'est dans le dépôt.

    Deux clés peuvent servir ensemble, le temps d'en changer sans perdre de notification."""

    def __init__(self, *keys):
        need(1 <= len(keys) <= 2, "Il faut une ou deux clés de paiement")
        need(all(type(k) is bytes and len(k) >= KEY_MIN and len(set(k)) >= 12 for k in keys), "Clé de paiement trop courte ou trop simple")
        self._keys = keys

    def __repr__(self):
        return "Gate(%d)" % len(self._keys)

    def read(self, stamp, signature, body, now):
        """Rend le contenu d'une notification authentique et récente. Rien n'est lu avant que la signature soit bonne."""
        need(type(body) is bytes and 0 < len(body) <= BODY_MAX, "Notification vide ou trop longue")
        need(stamped(stamp) and signed(signature), "Signature mal formée")
        same = [hmac.compare_digest(sign(k, stamp, body), signature) for k in self._keys]      # toutes comparées, en temps constant
        need(any(same), "Signature refusée")
        need(abs(now - int(stamp)) <= TOLERANCE_S, "Notification trop ancienne ou datée du futur")
        event = strict_json(body)
        shape(event, EVENT, "notification")
        return event


def money(fact):
    """Cents reçus et cents rendus que cet état annonce."""
    cents, back, state = fact["cents"], fact["refunded_cents"], fact["state"]
    return (0, 0) if RANK[state] < RANK["Succeeded"] else (cents, min(cents, back)) if state == "PartialRefund" else (cents, cents if state in REVERSED else 0)


def coherent(fact):
    """Vrai si le montant rendu correspond à l'état annoncé."""
    cents, back, state = fact["cents"], fact["refunded_cents"], fact["state"]
    return 0 < back < cents if state == "PartialRefund" else back == (cents if state in REVERSED else 0)


def gaps(ours, report):
    """Écarts entre nos commandes et le relevé du prestataire. Chacun attend une personne ; aucun n'est corrigé en silence."""
    mine, theirs, out = {f["order"]: f for f in ours}, {f["order"]: f for f in report}, []
    for order in sorted({*mine, *theirs}, key=int):
        a, b = mine.get(order), theirs.get(order)
        if a is None:
            out.append((order, "inconnue chez nous"))
        elif b is None:
            if money(a) != (0, 0):
                out.append((order, "payée chez nous, absente du relevé"))
        else:
            out += [(order, "%s : %s chez nous, %s au relevé" % (name, a[key], b[key])) for key, name in
                    (("state", "état"), ("cents", "montant"), ("refunded_cents", "remboursé"), ("currency", "monnaie")) if a[key] != b[key]]
    return out
