#!/usr/bin/env bash
# Fabrique l'archive d'un programme à partir d'un commit propre : ./fabriquer-livraison.sh jeu|voix <dossier de sortie>
# À lancer sur Debian 13 ou plus ancien : le programme ne tourne pas sur une Debian plus ancienne que celle qui le fabrique.
set -euo pipefail
ROLE=${1:-}; SORTIE=${2:-}
case $ROLE in
  jeu) PAQUET=aelyra-realmd; CHEMINS=(design/data server/contract.json) ;;
  voix) PAQUET=aelyra-voiced; CHEMINS=(design/data server/contract.json) ;;
  *) echo "Usage : fabriquer-livraison.sh jeu|voix <dossier de sortie>" >&2; exit 2 ;;
esac
[[ -d $SORTIE ]] || { echo "Dossier de sortie absent : $SORTIE" >&2; exit 2; }
SORTIE=$(cd "$SORTIE" && pwd)
cd "$(git -C "${AELYRA_DEPOT:-$(dirname "$0")}" rev-parse --show-toplevel)"
[[ -z $(git status --porcelain) ]] || { echo "Refus : le dépôt a des modifications non enregistrées." >&2; exit 1; }
[[ -f server/Cargo.toml ]] || { echo "Refus : le serveur n'est pas encore dans ce commit." >&2; exit 1; }
COMMIT=$(git rev-parse HEAD); DATE=$(git log -1 --format=%ct)
(cd server && cargo build --release --locked -p "$PAQUET")
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
if [[ $ROLE == jeu ]]; then # le grand livre dit lui-même quelles règles il appelle : une nouvelle entre seule dans le paquet
  LISTE=$(python3 -B -m server.parcel)
  mapfile -t LIVRE <<< "$LISTE"
  CHEMINS+=("${LIVRE[@]}")
fi
# Seulement des fichiers suivis par Git : un oubli d'enregistrement arrête tout ici.
git archive "$COMMIT" "${CHEMINS[@]}" | tar -x -C "$d"
install -D -m 0755 "server/target/release/$PAQUET" "$d/bin/$PAQUET"
strip --strip-debug "$d/bin/$PAQUET"
CONTRAT=$(sha256sum server/contract.json | cut -d' ' -f1)
printf '{"role": "%s", "commit": "%s", "contrat": "%s"}\n' "$ROLE" "$COMMIT" "$CONTRAT" > "$d/livraison.json"
A="$SORTIE/aelyra-$ROLE-${COMMIT:0:12}.tar.gz"
tar --sort=name --mtime="@$DATE" --owner=0 --group=0 --numeric-owner -C "$d" -c . | gzip -n > "$A"
sha256sum "$A"
