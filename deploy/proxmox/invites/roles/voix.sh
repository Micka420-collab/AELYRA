# shellcheck shell=bash
# Relais vocal : rien ne s'écrit sur le disque, ni échange, ni vidage mémoire. Chargé par preparer.sh.
etape "Dossiers et tampons réseau"
faire install -d -m 0755 /opt/aelyra/voix/versions
faire install -d -m 0700 /etc/aelyra/voix
ecrire /etc/sysctl.d/60-aelyra-voix.conf 0644 <<'F'
net.core.rmem_max = 8388608
net.core.wmem_max = 8388608
kernel.core_pattern = |/bin/false
F
faire sysctl --quiet --load=/etc/sysctl.d/60-aelyra-voix.conf
if [[ -n $(swapon --noheadings --show 2>/dev/null) ]]; then faire swapoff --all; fi

etape "Service, démarré à la première livraison"
poser systemd/aelyra-voix.service /etc/systemd/system/aelyra-voix.service
