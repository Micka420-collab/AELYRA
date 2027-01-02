# shellcheck shell=bash
# Serveur du jeu : le Royaume et le grand livre. Chargé par preparer.sh.
# Aucun joueur n'est sauvegardé : le Royaume n'écrit que de quoi redémarrer et les signalements, gardés 30 jours.
etape "Comptes et dossiers"
for c in aelyra-royaume aelyra-livre; do
  if ! id "$c" >/dev/null 2>&1; then faire useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$c"; fi
done
faire install -d -m 0755 /opt/aelyra/jeu/versions
faire install -d -o aelyra-royaume -g aelyra-royaume -m 0700 /etc/aelyra/royaume /etc/aelyra/royaume/keys
faire install -d -o aelyra-livre -g aelyra-livre -m 0700 /etc/aelyra/livre /etc/aelyra/livre/keys

etape "Réglages, sans adresse ni secret"
ecrire /etc/aelyra/royaume/royaume.json 0644 <<'F'
{
  "design": "/opt/aelyra/jeu/actuel/design/data",
  "data": "/var/lib/aelyra-royaume",
  "keys": "keys",
  "passports": "passeports.pub",
  "players": {"address": "0.0.0.0:7101", "cert": "cert.pem", "key": "key.pem"},
  "services": {"address": "0.0.0.0:7102", "cert": "cert.pem", "key": "key.pem"},
  "admin": "127.0.0.1:7103"
}
F
ecrire /etc/aelyra/livre/livre.json 0644 <<'F'
{"realm": "127.0.0.1:7102", "name": "aelyra-jeu", "ca": "ca.pem", "id": "livre", "keys": "keys", "design": "/opt/aelyra/jeu/actuel/design/data"}
F

etape "Clés fabriquées sur place, jamais affichées, jamais remplacées"
poser aelyra-cles-jeu /usr/local/sbin/aelyra-cles-jeu 0755
faire /usr/local/sbin/aelyra-cles-jeu

etape "Services, démarrés à la première livraison"
for s in aelyra-royaume aelyra-livre; do poser "systemd/$s.service" "/etc/systemd/system/$s.service"; done
