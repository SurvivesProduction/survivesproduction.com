#!/bin/bash
# Quality loss of each re-encoded film against its original, by number (ssim and psnr from ffmpeg). Unrun.
# Reads media/*.mp4 and $OUT/*.mp4; writes only log files under $OUT/compare/. Usage: tools/film_compare.sh
set -euo pipefail
FF=/opt/homebrew/bin/ffmpeg
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$HOME/work/_private/night-1224/sp-films}"
mkdir -p "$OUT/compare"
printf '%-14s %-12s %-12s\n' file ssim_all psnr_avg_dB
for f in phone wide; do for g in 12 24; do
  n="$f-k$g"; new="$OUT/$n.mp4"
  [ -f "$new" ] || { echo "$n: missing (run tools/reencode_films.sh first)"; continue; }
  # [0]=new, [1]=original; same size, fps and frame count, so frames pair one to one.
  "$FF" -hide_banner -i "$new" -i "$HERE/media/$f.mp4" \
    -lavfi "[0:v][1:v]ssim=stats_file=$OUT/compare/$n.ssim.log;[0:v][1:v]psnr=stats_file=$OUT/compare/$n.psnr.log" \
    -f null - 2> "$OUT/compare/$n.txt" || true
  s=$(grep -o 'SSIM.*All:[0-9.]*' "$OUT/compare/$n.txt" | tail -1 | sed 's/.*All://')
  p=$(grep -o 'average:[0-9.inf]*' "$OUT/compare/$n.txt" | tail -1 | sed 's/average://')
  printf '%-14s %-12s %-12s\n' "$n" "${s:-?}" "${p:-?}"
done; done
echo "Reading: ssim above about 0.98 and psnr above about 40 dB is hard to see; below 0.95 / 35 dB is visible (rule of thumb, not verified for this content)."
