#!/usr/bin/env bash
# Prépare une machine AELYRA : ./preparer.sh ressources|jeu|voix [--appliquer] [--garder-ssh] [--reseau-local=RÉSEAU] [--voisin=ROLE:ADRESSE]
# À lancer en root DANS la machine, jamais sur l'hyperviseur. Sans --appliquer, montre les commandes sans rien changer.
# Peut être relancé : chaque étape remet la machine dans l'état voulu, sans toucher aux données ni aux secrets.
# --garder-ssh : pour une machine qui existait déjà, garde SSH ouvert depuis le réseau de la maison.
# --reseau-local : pas de Tailscale. La bibliothèque s'ouvre à ce réseau IPv4 et la surveillance passe d'une machine à l'autre par --voisin.
set -euo pipefail
umask 022
export LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l

ROLE=${1:-}; shift || true
case $ROLE in ressources|jeu|voix) ;; *) echo "Usage : preparer.sh ressources|jeu|voix [--appliquer] [--garder-ssh]" >&2; exit 2 ;; esac
APPLIQUER=false; GARDER_SSH=false; RESEAU_LOCAL=; declare -A VOISIN=()
IP='[0-9]{1,3}(\.[0-9]{1,3}){3}'
for a in "$@"; do
  case $a in --appliquer) APPLIQUER=true ;; --garder-ssh) GARDER_SSH=true ;;
    --reseau-local=*) RESEAU_LOCAL=${a#*=}; [[ $RESEAU_LOCAL =~ ^$IP/(1[6-9]|2[0-9]|3[0-2])$ ]] || { echo "Réseau refusé : $a" >&2; exit 2; } ;;
    --voisin=*) [[ $a =~ ^--voisin=(ressources|jeu|voix):($IP)$ ]] || { echo "Voisine refusée : $a" >&2; exit 2; }; VOISIN[${BASH_REMATCH[1]}]=${BASH_REMATCH[2]} ;;
    *) echo "Option inconnue : $a" >&2; exit 2 ;;
  esac
done
ICI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# Empreinte publiée de la clé qui signe les paquets Tailscale.
CLE_TAILSCALE=2596A99EAAB33821893C0A79458CA832957F5868

etape() { printf '\n== %s\n' "$*"; }
faire() { printf '+'; printf ' %q' "$@"; printf '\n'; if $APPLIQUER; then "$@"; fi; }
poser() { faire install -D -o root -g root -m "${3:-0644}" "$ICI/$1" "$2"; }
ecrire() { # chemin, mode, contenu sur l'entrée
  local t; t=$(cat); printf '+ écrire %s\n' "$1"
  if $APPLIQUER; then
    mkdir -p "$(dirname "$1")" # et pas install -d, qui rouvrirait un dossier fermé
    printf '%s\n' "$t" > "$1.neuf"; chmod "$2" "$1.neuf"; mv "$1.neuf" "$1"
  fi
}

# shellcheck disable=SC1091
. /etc/os-release
if [[ -d /etc/pve && -z ${AELYRA_SIMULATION:-} ]]; then
  echo "Refus : cette machine est un hyperviseur Proxmox. Utiliser une machine dédiée." >&2; exit 1
fi
if $APPLIQUER; then
  [[ $EUID -eq 0 ]] || { echo "Lancer en root." >&2; exit 1; }
  # AELYRA_ESSAI ne sert qu'aux essais du dépôt, sur Ubuntu, sans dépôt Tailscale.
  if [[ $ROLE == ressources ]]; then MINI=12; else MINI=13; fi # le jeu demande Python 3.12
  [[ ($ID == debian && ${VERSION_ID%%.*} -ge $MINI) || -n ${AELYRA_ESSAI:-} ]] || { echo "Refus : il faut Debian $MINI ou plus récente." >&2; exit 1; }
fi

etape "IPv4 d'abord : le pare-feu refuse l'IPv6 en sortie"
ecrire /etc/gai.conf 0644 <<'F'
# AELYRA : sans cela, chaque téléchargement attendrait l'échec de l'IPv6 avant de passer en IPv4.
precedence ::ffff:0:0/96  100
F

etape "Paquets et mises à jour de sécurité automatiques"
faire apt-get update -q
faire apt-get install -yq --no-install-recommends ca-certificates curl gnupg nftables unattended-upgrades prometheus-node-exporter python3 xz-utils openssl qemu-guest-agent
ecrire /etc/apt/apt.conf.d/52aelyra 0644 <<'F'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "05:00";
F

etape "Pare-feu de la machine : tout fermé, sauf les ports voulus"
{ $GARDER_SSH || [[ -e /etc/aelyra/garder-ssh ]]; } && SSH_MAISON=true || SSH_MAISON=false
if $SSH_MAISON; then faire install -D /dev/null /etc/aelyra/garder-ssh; fi
{
  if [[ -z $RESEAU_LOCAL ]]; then
    cat "$ICI/parefeu/debut.nft" "$ICI/parefeu/$ROLE.nft"
  else # rien pour Tailscale, qui n'est pas là
    cat "$ICI/parefeu/debut.nft" "$ICI/parefeu/$ROLE.nft" | sed '/tailscale0/d; /dport 41641/d'
    if [[ $ROLE == ressources ]]; then echo "    ip saddr $RESEAU_LOCAL tcp dport 445 accept"
    elif [[ -n ${VOISIN[ressources]:-} ]]; then echo "    ip saddr ${VOISIN[ressources]} tcp dport 9100 accept"; fi
  fi
  if $SSH_MAISON; then echo '    ip saddr { 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16 } tcp dport 22 accept'; fi
  printf '  }\n}\n'
} | ecrire /etc/aelyra/parefeu.nft 0644
if $APPLIQUER; then nft --check --file /etc/aelyra/parefeu.nft; fi
poser systemd/aelyra-parefeu.service /etc/systemd/system/aelyra-parefeu.service
faire systemctl daemon-reload
faire systemctl enable aelyra-parefeu.service
# Avant d'installer un service qui écoute. Et pas « restart », qui couperait aussi le jeu et la voix, liés à ce service.
faire systemctl reload-or-restart aelyra-parefeu.service

etape "Journaux courts, horloge, SSH par clé seulement"
ecrire /etc/systemd/journald.conf.d/aelyra.conf 0644 <<'F'
[Journal]
SystemMaxUse=500M
MaxRetentionSec=14day
F
if $SSH_MAISON; then
  echo "SSH gardé tel quel : c'est peut-être le seul accès de cette machine."
else
  ecrire /etc/ssh/sshd_config.d/10-aelyra.conf 0644 <<'F'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
F
fi

etape "Tailscale, depuis son dépôt officiel, clé contrôlée"
if [[ -n $RESEAU_LOCAL ]]; then
  echo "Pas utilisé : réseau de la maison seulement."
  if systemctl cat tailscaled.service >/dev/null 2>&1; then faire systemctl disable --now tailscaled; fi
elif [[ -n ${AELYRA_ESSAI:-} ]]; then
  echo "Essai du dépôt : Tailscale non installé."
else
  echo "+ télécharger la clé de Tailscale et refuser toute autre que $CLE_TAILSCALE"
  if $APPLIQUER; then
    d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
    curl -fsS --proto '=https' --max-time 60 "https://pkgs.tailscale.com/stable/$ID/$VERSION_CODENAME.noarmor.gpg" -o "$d/cle.gpg"
    lue=$(gpg --homedir "$d" --batch --with-colons --show-keys "$d/cle.gpg" | awk -F: '$1 == "pub" {p = 1} $1 == "fpr" && p {print $10; p = 0}')
    [[ $lue == "$CLE_TAILSCALE" ]] || { echo "Refus : la clé reçue n'est pas celle de Tailscale." >&2; exit 1; }
    install -o root -g root -m 0644 "$d/cle.gpg" /usr/share/keyrings/tailscale-archive-keyring.gpg
  fi
  echo "deb [signed-by=/usr/share/keyrings/tailscale-archive-keyring.gpg] https://pkgs.tailscale.com/stable/$ID ${VERSION_CODENAME:-} main" \
    | ecrire /etc/apt/sources.list.d/tailscale.list 0644
  faire apt-get update -q
  faire apt-get install -yq --no-install-recommends tailscale
  faire systemctl enable --now tailscaled
fi

etape "Contrôle de santé, chaque minute"
faire install -d -o root -g root -m 0755 /etc/aelyra
echo "$ROLE" | ecrire /etc/aelyra/role 0644
for f in aelyra-tailscale aelyra-controle aelyra-livrer; do poser "$f" "/usr/local/sbin/$f" 0755; done
poser systemd/aelyra-controle.service /etc/systemd/system/aelyra-controle.service
poser systemd/aelyra-controle.timer /etc/systemd/system/aelyra-controle.timer

# shellcheck source=/dev/null
. "$ICI/roles/$ROLE.sh"

etape "Démarrage"
faire systemctl daemon-reload
faire systemctl restart systemd-journald
faire systemctl enable --now aelyra-controle.timer prometheus-node-exporter.service
faire systemctl start aelyra-controle.service
if systemctl is-active --quiet ssh 2>/dev/null; then faire systemctl reload ssh; fi

if $APPLIQUER; then echo; echo "Machine « $ROLE » prête."; else echo; echo "Simulation terminée, rien n'a été modifié."; fi
