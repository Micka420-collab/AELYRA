# shellcheck shell=bash
# Bibliothèque de ressources et surveillance. Chargé par preparer.sh.
etape "Disque des données"
DISQUE=/dev/disk/by-id/scsi-SQEMU_QEMU_HARDDISK_aelyra-donnees
[[ -e $DISQUE ]] || DISQUE=/dev/disk/by-id/scsi-0QEMU_QEMU_HARDDISK_aelyra-donnees
if [[ -e $DISQUE ]]; then
  # Formaté seulement s'il est vraiment vide : ni partition, ni système de fichiers, ni signature.
  # Sur sa propre ligne : si la lecture échoue, tout s'arrête ici, au lieu de prendre une erreur pour un disque vide.
  signatures=$(wipefs --noheadings "$DISQUE")
  if [[ -z $signatures ]]; then
    faire mkfs.ext4 -q -L aelyra-donnees -m 1 "$DISQUE"
  fi
  if ! grep -q '^LABEL=aelyra-donnees ' /etc/fstab; then
    faire install -d -m 0755 /srv/aelyra-assets
    faire sh -c 'echo "LABEL=aelyra-donnees /srv/aelyra-assets ext4 defaults,nodev,nosuid,noexec,nofail 0 2" >> /etc/fstab'
    faire systemctl daemon-reload
  fi
  if ! mountpoint -q /srv/aelyra-assets; then faire mount /srv/aelyra-assets; fi
else
  echo "Pas de disque séparé : la bibliothèque ira sur le disque du système."
fi

etape "Partage de la bibliothèque"
# Pas encore reliée à Tailscale : aelyra-tailscale ouvrira le partage juste après la connexion.
if [[ -n $RESEAU_LOCAL ]]; then OPTIONS_VM=("--reseau-local=$RESEAU_LOCAL")
elif tailscale status >/dev/null 2>&1; then OPTIONS_VM=(); else OPTIONS_VM=(--sans-tailscale); fi
if $APPLIQUER; then "$ICI/../asset-library/preparer-vm.sh" --appliquer "${OPTIONS_VM[@]}"; else echo "+ asset-library/preparer-vm.sh --appliquer"; fi

etape "Surveillance"
faire apt-get install -yq --no-install-recommends prometheus
poser ../surveillance/alertes.yml /etc/prometheus/alertes.yml
{
  if [[ -z $RESEAU_LOCAL ]]; then cat "$ICI/../surveillance/prometheus.yml"
  else # les noms viennent de Tailscale : sans lui, des adresses, et aucune ligne pour une machine qui n'existe pas
    for r in jeu voix; do
      if [[ -n ${VOISIN[$r]:-} ]]; then echo "s/aelyra-$r:9100/${VOISIN[$r]}:9100/"; else echo "/aelyra-$r:9100/d"; fi
    done | sed -f - "$ICI/../surveillance/prometheus.yml"
  fi
} | ecrire /etc/prometheus/prometheus.yml 0644
if $APPLIQUER; then promtool check config /etc/prometheus/prometheus.yml; fi
ecrire /etc/default/prometheus 0644 <<'F'
# Consultable de cette machine seulement.
ARGS="--web.listen-address=127.0.0.1:9090 --storage.tsdb.retention.time=30d --storage.tsdb.retention.size=4GB"
F
faire install -o root -g root -m 0755 "$ICI/../surveillance/etat.py" /usr/local/sbin/aelyra-etat
for f in aelyra-etat.service aelyra-etat.timer; do poser "systemd/$f" "/etc/systemd/system/$f"; done
if ! id aelyra-etat >/dev/null 2>&1; then faire useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin aelyra-etat; fi
faire install -d -o aelyra-etat -g aelyra-etat -m 0755 /srv/aelyra-etat
faire systemctl daemon-reload
faire systemctl enable prometheus
faire systemctl restart prometheus
faire systemctl enable --now aelyra-etat.timer
