#!/bin/bash
# Juge des passages avec CLAP. Usage : juger.sh "phrase a|phrase b" [coupe_bas_hz] fichier@debut:duree …
P="$1"; shift; CB=60; [[ "$1" =~ ^[0-9]+$ ]] && { CB="$1"; shift; }
T=$(mktemp -d); k=0
for s in "$@"; do f="${s%@*}"; r="${s##*@}"; if [ "$r" = "$s" ]; then d=0; n=30; else d="${r%%:*}"; n="${r##*:}"; fi
  k=$((k+1)); b=$(basename "${f%.*}"); ffmpeg -v error -nostdin -y -ss "$d" -i "$f" -t "$n" -ac 1 -ar 48000 -af "highpass=f=$CB" "$T/$(printf %03d $k)_${b:0:18}_${d}.wav"; done
venv-torch/bin/python -I outils-mesure/ressemble.py --modele=modeles/clap --phrases="$P" "$T"/*.wav 2>/dev/null; rm -r "$T"
