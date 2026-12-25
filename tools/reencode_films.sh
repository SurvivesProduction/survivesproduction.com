#!/bin/bash
# Re-encode copies of the story films with a denser keyframe interval, to compare seek time on scroll.
# NEVER touches media/phone.mp4 or media/wide.mp4 (read only). Outputs go OUTSIDE the repo so nothing large is committed:
#   ~/work/_private/night-1224/sp-films/{phone,wide}-{k12,k24}.mp4
# Unrun at the time of writing. Needs /opt/homebrew/bin/ffmpeg and ffprobe.
# Usage: tools/reencode_films.sh            (prints every command line, then runs it)
#        DRY=1 tools/reencode_films.sh      (prints only)
#        CRF=21 tools/reencode_films.sh     (override the quality number)
set -euo pipefail
FF=/opt/homebrew/bin/ffmpeg; FP=/opt/homebrew/bin/ffprobe
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$HOME/work/_private/night-1224/sp-films}"
CRF="${CRF:-23}"          # see the note below
PRESET="${PRESET:-slow}"
mkdir -p "$OUT"
case "$OUT" in "$HERE"/*) echo "refusing: output folder is inside the repo" >&2; exit 2;; esac

run() { echo "+ $*"; [ -n "${DRY:-}" ] || "$@"; }

# Choose crf from the originals' bitrate. Look first (these commands are printed and run every time):
for f in phone wide; do
  echo "== original $f.mp4: codec, profile, size, fps, pix_fmt, bitrate"
  run "$FP" -v error -select_streams v:0 -show_entries stream=codec_name,profile,level,width,height,r_frame_rate,pix_fmt,bit_rate,nb_frames \
      -show_entries format=size,bit_rate,duration -of default=nw=1 "$HERE/media/$f.mp4"
  echo "== original $f.mp4: keyframe times"
  run "$FP" -v error -select_streams v:0 -skip_frame nokey -show_entries frame=pts_time -of csv=p=0 "$HERE/media/$f.mp4"
done
# Reasoning (numbers are from the advisor's earlier ffprobe: phone 5.5 MB and wide 7.5 MB over 41 s, so about 1.1 and
# 1.5 Mbit/s): that is a modest bitrate for 720x1280 / 1440x810, so the originals are already fairly compressed. A
# re-encode at crf 23 usually lands near that bitrate for screen-style content, but that is NOT verified. Denser keyframes
# cost size. The default is therefore crf 23 with preset slow; tools/film_compare.sh then states the loss by ssim/psnr, and
# CRF=20 or 21 can be tried if ssim is low. Pick the crf by those numbers, not by this comment.

enc() { # in out gop
  local in="$1" out="$2" g="$3"
  # Keep resolution (no scale), fps (no -r: frames are passed through at the source rate), pixel format and faststart.
  local pf fps
  pf="$("$FP" -v error -select_streams v:0 -show_entries stream=pix_fmt -of default=nw=1:nk=1 "$in")"
  fps="$("$FP" -v error -select_streams v:0 -show_entries stream=r_frame_rate -of default=nw=1:nk=1 "$in")"
  echo "== $(basename "$out"): pix_fmt=$pf fps=$fps gop=$g crf=$CRF"
  run "$FF" -y -hide_banner -loglevel error -i "$in" -map 0:v:0 -an \
      -c:v libx264 -preset "$PRESET" -crf "$CRF" -pix_fmt "$pf" -r "$fps" \
      -g "$g" -keyint_min "$g" -sc_threshold 0 -movflags +faststart "$out"
}
for f in phone wide; do
  for g in 12 24; do
    enc "$HERE/media/$f.mp4" "$OUT/$f-k$g.mp4" "$g"
  done
done
echo "== sizes (bytes)"; ls -l "$HERE/media/phone.mp4" "$HERE/media/wide.mp4" "$OUT"/*.mp4 2>/dev/null || true
echo "== new keyframe times (first 8 per file)"
for g in 12 24; do for f in phone wide; do
  [ -f "$OUT/$f-k$g.mp4" ] && { echo "$f-k$g:"; "$FP" -v error -select_streams v:0 -skip_frame nokey -show_entries frame=pts_time -of csv=p=0 "$OUT/$f-k$g.mp4" | head -8 | tr '\n' ' '; echo; }
done; done
