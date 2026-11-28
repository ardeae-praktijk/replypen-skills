#!/bin/bash
# Shrink site assets in place: images to ≤1600 px on the longest side, recompressed; PDFs to screen quality.
# A file is replaced only when the result is ≥10% smaller. Needs ImageMagick + Ghostscript (brew install imagemagick ghostscript).
#   shrink_assets.sh FILE...              keep format and name (no reference changes)
#   shrink_assets.sh --webp FILE...       write NAME.webp next to each png/jpg (update references, delete the old file yourself)
set -uo pipefail
MAX=1600; webp=0
[ "${1:-}" = "--webp" ] && { webp=1; shift; }
saved=0
for f in "$@"; do
  [ -f "$f" ] || continue
  ext=$(echo "${f##*.}" | tr A-Z a-z); tmp="$(mktemp -d)/out.$ext"; dest=$f
  case $ext in
    png) if [ $webp = 1 ]; then dest="${f%.*}.webp"; tmp="${tmp%.*}.webp"
           magick "$f" -resize "${MAX}x${MAX}>" -strip -quality 80 "$tmp"
         else magick "$f" -resize "${MAX}x${MAX}>" -strip -define png:compression-level=9 "$tmp"; fi ;;
    jpg|jpeg) if [ $webp = 1 ]; then dest="${f%.*}.webp"; tmp="${tmp%.*}.webp"
           magick "$f" -resize "${MAX}x${MAX}>" -strip -quality 80 "$tmp"
         else magick "$f" -resize "${MAX}x${MAX}>" -strip -quality 82 -interlace Plane "$tmp"; fi ;;
    webp) magick "$f" -resize "${MAX}x${MAX}>" -strip -quality 80 "$tmp" ;;
    pdf) gs -q -dNOPAUSE -dBATCH -dSAFER -sDEVICE=pdfwrite -dPDFSETTINGS=/ebook -sOutputFile="$tmp" "$f" >/dev/null 2>&1 ;;
    *) echo "skip $f (gif/svg/video: convert by hand)"; continue ;;
  esac
  [ -s "$tmp" ] || { echo "FAIL $f"; continue; }
  a=$(stat -f %z "$f"); b=$(stat -f %z "$tmp")
  if [ $((b * 10)) -le $((a * 9)) ]; then
    mv "$tmp" "$dest"; saved=$((saved + a - b))
    printf "%-60s %7.1f → %6.1f KiB%s\n" "$f" "$(echo "$a/1024" | bc -l)" "$(echo "$b/1024" | bc -l)" "$([ "$dest" != "$f" ] && echo "  ($dest)")"
  fi
done
printf "saved %.1f MiB\n" "$(echo "$saved/1048576" | bc -l)"
