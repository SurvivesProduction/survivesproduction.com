#!/usr/bin/env python3
"""Pick the hold frame of every scene from the extract tables (stdlib only). Not run by the crew that wrote it.
Usage: python3 tools/pick_hold_frames.py EDGE_CSV MOTION_CSV      (both written by tools/extract_hold_frames.sh)
  edge.csv    scene,time,edge,in_zoom    every 0.1 s over the whole scene; in_zoom = 1 in the last 0.85 s before the cut
  motion.csv  scene,time,motion          per 24 fps frame, only over the last 1.5 s before the cut (motion = mean luma change to the previous frame)
RULE (per scene 0..8): candidates = frames OUTSIDE the zoom with edge >= 0.5 x the scene's maximum edge (readable).
  Of those that have motion data (time matched to the nearest motion sample within 0.06 s), keep the ones whose motion is in the LOWEST THIRD of the scene's non-zoom motion values
  (the lowest third of all non-zoom motion samples of the scene). The hold frame = the LATEST kept candidate.
  FALLBACK when no candidate has motion data (the motion table does not reach that far back): the latest readable candidate, marked 'no motion data'.
  NONE when the scene has no readable frame outside the zoom.
Prints per scene: chosen time, its edge, its motion, the scene's max edge, and the REST[] line to paste into assets/home/narrator.js."""
import csv, sys

def load(path):
    with open(path) as f: return list(csv.DictReader(f))

def main():
    if len(sys.argv) != 3: print(__doc__); sys.exit(2)
    edge, motion = load(sys.argv[1]), load(sys.argv[2])
    rest = []
    for sc in range(9):
        e = [(float(r["time"]), float(r["edge"]), int(r["in_zoom"])) for r in edge if int(r["scene"]) == sc]
        m = [(float(r["time"]), float(r["motion"])) for r in motion if int(r["scene"]) == sc]
        if not e: print("scene %d | no rows in the edge table" % sc); rest.append(None); continue
        emax = max(x[1] for x in e)
        read = [x for x in e if not x[2] and x[1] >= 0.5 * emax]
        if not read: print("scene %d | NONE: no readable frame outside the zoom (max edge %.1f)" % (sc, emax)); rest.append(None); continue
        zoom_start = min([x[0] for x in e if x[2]] or [float("inf")])
        mv = sorted(v for t, v in m if t < zoom_start)
        thr = mv[max(0, len(mv) // 3 - 1)] if mv else None      # value at the end of the lowest third
        def mot(t):
            best = min(m, key=lambda p: abs(p[0] - t)) if m else None
            return best[1] if best and abs(best[0] - t) <= 0.06 else None
        with_m = [(x, mot(x[0])) for x in read]; with_m = [(x, v) for x, v in with_m if v is not None]
        keep = [(x, v) for x, v in with_m if thr is not None and v <= thr]
        if keep: (t, ed, _), v = max(keep, key=lambda p: p[0][0]); note = "lowest-third motion (<= %.2f)" % thr
        elif with_m: (t, ed, _), v = max(with_m, key=lambda p: p[0][0]); note = "no frame in the lowest third (<= %.2f): latest readable with motion data" % thr
        else: (t, ed, _), v = max(read, key=lambda p: p[0]), None; note = "no motion data for any readable frame: latest readable frame"
        print("scene %d | hold %.2f | edge %.1f | motion %s | scene max edge %.1f | %s" % (sc, t, ed, "%.2f" % v if v is not None else "n/a", emax, note))
        rest.append(t)
    print("REST = [" + ", ".join("null" if t is None else "%.2f" % t for t in rest) + "]   // scenes 0..8")

if __name__ == "__main__": main()
