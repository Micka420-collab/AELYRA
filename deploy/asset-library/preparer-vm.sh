#!/usr/bin/env bash
# À lancer une fois, en root, DANS la VM dédiée (jamais sur l'hyperviseur Proxmox).
# Prérequis : Debian ou Ubuntu, Tailscale installé et connecté avec l'étiquette tag:aelyra-assets,
# ou bien --reseau-local=RÉSEAU pour ouvrir le partage au seul réseau IPv4 de la maison, sans Tailscale.
# Sans --appliquer, le script affiche les commandes sans rien changer.
set -euo pipefail

RACINE=/srv/aelyra-assets
COMPTE=aelyra-publication
APPLIQUER=false
[[ "${1:-}" == "--appliquer" ]] && APPLIQUER=true
# Machine pas encore reliée à Tailscale : le partage HTTPS s'ouvrira après la connexion.
TAILSCALE=true
RESEAU_LOCAL=
case "${2:-}" in
  '') ;;
  --sans-tailscale) TAILSCALE=false ;;
  --reseau-local=*) TAILSCALE=false; RESEAU_LOCAL=${2#*=}
    [[ $RESEAU_LOCAL =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}/(1[6-9]|2[0-9]|3[0-2])$ ]] || { echo "Réseau refusé : $RESEAU_LOCAL" >&2; exit 2; } ;;
  *) echo "Option inconnue : $2" >&2; exit 2 ;;
esac

faire() {
  printf '+ %q' "$1"; printf ' %q' "${@:2}"; printf '\n'
  if $APPLIQUER; then "$@"; fi
}

if [[ -d /etc/pve ]]; then
  echo "Refus : cette machine est un hyperviseur Proxmox. Utiliser une VM dédiée." >&2
  exit 1
fi
if $APPLIQUER; then
  [[ $EUID -eq 0 ]] || { echo "Lancer en root." >&2; exit 1; }
  if $TAILSCALE && ! command -v tailscale >/dev/null; then echo "Tailscale absent." >&2; exit 1; fi
fi

# Les deux barrages, Samba et systemd, n'acceptent qu'un réseau : celui de Tailscale, ou celui de la maison.
SAMBA=$(dirname "$0")/smb.conf; SYSTEMD=$(dirname "$0")/smbd-reseau.conf
if [[ -n $RESEAU_LOCAL ]]; then
  d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
  sed "s#100\.64\.0\.0/10 fd7a:115c:a1e0::/48#$RESEAU_LOCAL#" "$SAMBA" > "$d/smb.conf"
  sed "s#=100\.64\.0\.0/10#=$RESEAU_LOCAL#; /=fd7a:/d" "$SYSTEMD" > "$d/smbd-reseau.conf"
  SAMBA=$d/smb.conf; SYSTEMD=$d/smbd-reseau.conf
  if ! grep -qxF "   hosts allow = 127. ::1 $RESEAU_LOCAL" "$SAMBA" || ! grep -qxF "IPAddressAllow=$RESEAU_LOCAL" "$SYSTEMD"; then
    echo "Refus : réseau de la maison mal écrit dans les réglages de Samba." >&2; exit 1
  fi
fi

# nmbd annonce la machine au réseau local par NetBIOS : inutile ici. Masqué avant l'installation, car son premier
# démarrage échoue derrière notre pare-feu après une minute et demie, et laisse la machine en erreur.
faire systemctl mask nmbd.service
if systemctl is-active --quiet nmbd.service; then faire systemctl stop nmbd.service; fi
if systemctl is-failed --quiet nmbd.service; then faire systemctl reset-failed nmbd.service; fi
faire apt-get install --yes --no-install-recommends samba
if ! id "$COMPTE" >/dev/null 2>&1; then
  faire useradd --system --no-create-home --shell /usr/sbin/nologin "$COMPTE"
fi
faire install -d -o "$COMPTE" -g "$COMPTE" -m 0755 "$RACINE"
if [[ -f /etc/samba/smb.conf ]] && ! cmp -s "$SAMBA" /etc/samba/smb.conf; then
  faire cp --backup=numbered /etc/samba/smb.conf /etc/samba/smb.conf.avant-aelyra
fi
faire install -o root -g root -m 0644 "$SAMBA" /etc/samba/smb.conf
faire testparm --suppress-prompt
faire install -D -o root -g root -m 0644 "$SYSTEMD" \
  /etc/systemd/system/smbd.service.d/aelyra-reseau.conf
faire systemctl daemon-reload
faire systemctl enable --now smbd
faire systemctl restart smbd
# Lecture seule en HTTPS, visible du seul réseau Tailscale. Ne jamais remplacer « serve » par « funnel ».
if $TAILSCALE; then
  faire tailscale serve --bg --https=443 "$RACINE"
  faire tailscale serve status
fi

cat <<FIN

Reste à faire à la main :
  smbpasswd -a $COMPTE        mot de passe choisi par Micka, jamais écrit dans le dépôt
FIN
if [[ -z $RESEAU_LOCAL ]]; then cat <<'FIN'
  appliquer tailscale-grants.hujson dans la console Tailscale
  depuis un poste du réseau local, hors Tailscale, vérifier que le port 445 de la VM ne répond pas
FIN
fi
$APPLIQUER || echo "Simulation terminée, rien n'a été modifié."
