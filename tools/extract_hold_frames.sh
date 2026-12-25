#!/bin/bash
# Candidate REST frames for the hold variants (?hold=A / ?hold=B). NOT RUN by the crew that wrote it: the integrator runs it.
# Reads media/phone.mp4 (never writes to media/). Writes only under OUT (default: a new folder in the current directory).
# For every scene it does two things:
#   1. frames/sNN/tXX.XX.png   a small frame every 0.10 s from 1.5 s before the cut to the cut (the window where a hold is placed)
#   2. motion.csv              scene,time,motion   motion = average luma of |frame - previous frame| at 24 fps (0 = identical picture).
#      Candidate rest frame = the LOWEST motion near the cut, at least 0.3 s before it. Pick by eye from the png, then write the second into
#      REST[] in assets/home/narrator.js and run test/t_sp_hold_frames.py --hold A,B.
# 3. edge.csv     scene,time,edge,in_zoom   EDGE MEASURE for every 0.1 s over the WHOLE scene (scenes 0..8): mean Sobel magnitude of the luma at 180x320 (ffmpeg `sobel`, signalstats YAVG;
#      same idea as the hold check's mean(|dx|+|dy|), a different scale: compare within this file only; blank frame ~0, readable frames high). in_zoom = 1 for the last 0.85 s before the cut.
#      HOLD FRAME for REST[i] = the row with the highest edge among in_zoom=0 rows (and at least half the scene's maximum), preferably with low motion in motion.csv.
# Usage: tools/extract_hold_frames.sh [FILM] [OUT]      requires ffmpeg on PATH.
set -eu
FILM="${1:-media/phone.mp4}"
OUT="${2:-hold-frames-out}"
CUTS=(0 4 10.36 14.05 16.65 22.55 23.8 27.78 31.25 37.5 41)   # copied from assets/home/story.js `cuts`; scene i = CUTS[i]..CUTS[i+1]
command -v ffmpeg >/dev/null || { echo "ffmpeg not found" >&2; exit 1; }
[ -f "$FILM" ] || { echo "missing $FILM" >&2; exit 1; }
mkdir -p "$OUT/frames"
echo "scene,time,motion" > "$OUT/motion.csv"
for i in 0 1 2 3 4 5 6 7 8; do
  START="${CUTS[$i]}"; END="${CUTS[$((i+1))]}"
  FROM=$(awk -v s="$START" -v e="$END" 'BEGIN{f=e-1.5; if(f<s)f=s; printf "%.2f", f}')
  LEN=$(awk -v f="$FROM" -v e="$END" 'BEGIN{printf "%.2f", e-f}')
  D="$OUT/frames/s$(printf %02d "$i")"; mkdir -p "$D"
  # frames on a 0.1 s grid, numbered from 1; file n is at time FROM + (n-1)*0.1
  ffmpeg -v error -y -ss "$FROM" -t "$LEN" -i "$FILM" -vf "fps=10,scale=240:-1" "$D/f%03d.png"
  n=0; for f in "$D"/f*.png; do
    T=$(awk -v a="$FROM" -v n="$n" 'BEGIN{printf "%.2f", a+n*0.1}'); mv "$f" "$D/t$T.png"; n=$((n+1))
  done
  # motion score per frame at the film's own 24 fps (difference to the previous frame)
  ffmpeg -v error -ss "$FROM" -t "$LEN" -i "$FILM" -vf "fps=24,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-" -f null - \
   | awk -v s="$i" -v from="$FROM" '/pts_time:/{match($0,/pts_time:[0-9.]+/); t=substr($0,RSTART+9,RLENGTH-9)} /YAVG=/{split($0,b,"="); printf "%d,%.2f,%.3f\n", s, from+t, b[2]}' >> "$OUT/motion.csv"
done
echo "scene,time,edge,in_zoom" > "$OUT/edge.csv"
for i in 0 1 2 3 4 5 6 7 8; do
  START="${CUTS[$i]}"; END="${CUTS[$((i+1))]}"; LEN=$(awk -v s="$START" -v e="$END" 'BEGIN{printf "%.2f", e-s}')
  ffmpeg -v error -ss "$START" -t "$LEN" -i "$FILM" -vf "fps=10,scale=180:320,format=gray,sobel,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-" -f null - \
   | awk -v s="$i" -v from="$START" -v end="$END" '/pts_time:/{match($0,/pts_time:[0-9.]+/); t=substr($0,RSTART+9,RLENGTH-9)} /YAVG=/{split($0,b,"="); tt=from+t; printf "%d,%.2f,%.2f,%d\n", s, tt, b[2], (tt>=end-0.85)?1:0}' >> "$OUT/edge.csv"
done
echo "done: look at $OUT/frames/sNN/ and $OUT/motion.csv (a hold frame = highest edge outside the zoom, see the header)"
