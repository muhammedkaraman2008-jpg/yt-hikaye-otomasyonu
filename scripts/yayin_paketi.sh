#!/usr/bin/env bash
# Üretilen partı telefondan kolay indirilsin diye GitHub "Releases" sayfasına koyar:
# video (mp4), kapak (png) ve paylaşım bilgileri (txt) tek tek, zip'siz.
set -e
f=$(ls output/part_*/part_*.mp4 2>/dev/null | sort | tail -1)
[ -z "$f" ] && { echo "Video yok, paket atlandı"; exit 0; }
d=$(dirname "$f"); n=$(basename "$d")
[ -f "$d/kapak.png" ] || ffmpeg -y -loglevel error -ss 0.3 -i "$f" -frames:v 1 "$d/kapak.png" || true
files=("$f"); [ -f "$d/kapak.png" ] && files+=("$d/kapak.png"); [ -f "$d/bilgiler.txt" ] && files+=("$d/bilgiler.txt")
title=$(sed -n 2p "$d/bilgiler.txt" 2>/dev/null || echo "$n")
gh release create "$n-$GITHUB_RUN_ID" "${files[@]}" --title "$title" \
  --notes-file "$d/bilgiler.txt" --latest
echo "İndir: https://github.com/$GITHUB_REPOSITORY/releases/latest"
