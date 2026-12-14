#!/usr/bin/env python
"""Render all 5250 frames in parallel chunks, then concatenate + mux audio."""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
FFMPEG = ROOT / "tools/ffmpeg.exe"
AUDIO = ROOT / "analysis/source_audio.wav"
FPS = 30
NFR = 5250


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--preset", default="fast")
    ap.add_argument("--out", default=str(ROOT / "output/hate_AT_handcam_2560x1440_30fps.mp4"))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    chunk_dir = ROOT / "output/chunks"; chunk_dir.mkdir(parents=True, exist_ok=True)
    log_dir = ROOT / "analysis/render_logs"; log_dir.mkdir(parents=True, exist_ok=True)

    workers = max(1, min(args.workers, 12))
    bounds = [round(NFR * i / workers) for i in range(workers + 1)]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "tools/pylibs") + os.pathsep + env.get("PYTHONPATH", "")

    procs = []
    t0 = time.time()
    for i in range(workers):
        s, e = bounds[i], bounds[i + 1]
        chunk = chunk_dir / ("chunk_%02d.mp4" % i)
        log = open(log_dir / ("chunk_%02d.log" % i), "w", encoding="utf-8")
        if chunk.exists() and not args.force:
            # check it at least has non-trivial size; still re-render would be safer
            if chunk.stat().st_size > 10000:
                print("chunk %d exists, skipping (use --force to redo)" % i, flush=True)
                log.close()
                continue
        cmd = [PY, str(ROOT / "tools/render_video.py"),
               "--start", str(s), "--end", str(e), "--no-audio",
               "--out", str(chunk), "--crf", str(args.crf), "--preset", args.preset]
        print("launch chunk %d: %d..%d" % (i, s, e), flush=True)
        p = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
        procs.append((i, p, log, s, e, chunk))

    # monitor
    while any(p.poll() is None for _, p, *_ in procs):
        time.sleep(10)
        for i, p, log, s, e, chunk in procs:
            if p.poll() is None:
                # tail log
                try:
                    txt = (log_dir / ("chunk_%02d.log" % i)).read_text(encoding="utf-8", errors="ignore").strip().splitlines()
                    tail = txt[-1] if txt else ""
                except Exception:
                    tail = ""
                print("[%6.1fs] chunk %d running: %s" % (time.time() - t0, i, tail[-100:]), flush=True)
    for i, p, log, s, e, chunk in procs:
        log.close()
    bad = []
    for i, p, log, s, e, chunk in procs:
        if p.returncode != 0:
            bad.append((i, p.returncode))
        print("chunk %d rc=%s size=%s" % (i, p.returncode, chunk.stat().st_size if chunk.exists() else None), flush=True)
    if bad:
        raise SystemExit("chunk render failed: %s" % bad)

    # concat list
    concat_txt = ROOT / "output/chunks/concat.txt"
    lines = []
    for i in range(workers):
        chunk = chunk_dir / ("chunk_%02d.mp4" % i)
        if not chunk.exists():
            raise SystemExit("missing " + str(chunk))
        lines.append("file '%s'" % chunk.as_posix())
    concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cmd = [str(FFMPEG), "-y", "-hide_banner", "-loglevel", "error",
           "-f", "concat", "-safe", "0", "-i", str(concat_txt),
           "-i", str(AUDIO),
           "-map", "0:v:0", "-map", "1:a:0",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "320k",
           "-movflags", "+faststart", str(out)]
    print("concatenating:", " ".join(cmd), flush=True)
    rc = subprocess.call(cmd)
    if rc != 0:
        raise SystemExit("concat failed %d" % rc)
    meta = dict(width=2560, height=1440, fps=FPS, frames=NFR, duration=NFR / FPS,
                audio=str(AUDIO), source=str(next((ROOT / "source").glob("*.mp4"))),
                output=str(out), chunks=workers, crf=args.crf, preset=args.preset,
                generated=time.strftime("%Y-%m-%d %H:%M:%S"),
                note="final video is 6 parallel chunks concatenated losslessly; audio muxed from source_audio.wav")
    (ROOT / "analysis/render_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL DONE", out, "%.1fs" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
