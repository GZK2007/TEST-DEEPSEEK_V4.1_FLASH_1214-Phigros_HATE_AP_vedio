#!/usr/bin/env python
"""Build the final per-note timeline JSON from decoded chart data and choreography."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from hand_model import FINGER_SPECS, game_to_final  # noqa: E402

FPS = 30
NFR = 5250
TYPE_NAMES = {1: "Tap", 2: "Drag", 3: "Hold", 4: "Flick"}
REC_DT = np.dtype([
    ("x", "<f4"), ("y", "<f4"), ("w", "<f4"), ("h", "<f4"),
    ("rot", "<f4"), ("sub", "u1"), ("pad", "V3"),
])


def load_enabled_noise():
    data = (ROOT / "analysis/enabled_blocks.bin").read_bytes()
    frames = []
    off = 0
    for _ in range(NFR):
        n = int(np.frombuffer(data, dtype="<u4", count=1, offset=off)[0])
        off += 4
        frames.append(np.frombuffer(data, dtype=REC_DT, count=n, offset=off))
        off += n * 24
    return frames


def point_in_active_noise(rec, x, y):
    """True if a game-space point is inside the enabled-block XOR (active noise)."""
    if len(rec) == 0:
        return False
    cx = 720.0 + rec["x"].astype(float)
    cy = 540.0 - rec["y"].astype(float)
    th = np.radians(rec["rot"].astype(float))
    co = np.cos(th)
    si = np.sin(th)
    hw = rec["w"].astype(float) / 2.0
    hh = rec["h"].astype(float) / 2.0
    dx = x - cx
    dy = y - cy
    lx = co * dx - si * dy
    ly = si * dx + co * dy
    inside = (np.abs(lx) <= hw) & (np.abs(ly) <= hh)
    if not inside.any():
        return False
    nfalse = int(np.count_nonzero(inside & (rec["sub"] == 0)))
    ntrue = int(np.count_nonzero(inside & (rec["sub"] == 1)))
    return bool(nfalse) ^ bool(ntrue & 1)


def unit_direction(path):
    if len(path) < 2:
        return None
    dx = path[-1][1] - path[0][1]
    dy = path[-1][2] - path[0][2]
    dist = math.hypot(dx, dy)
    if dist < 1e-9:
        return None
    return {"x": round(dx / dist, 4), "y": round(dy / dist, 4),
            "angle_deg": round(math.degrees(math.atan2(dy, dx)), 2),
            "distance_game_px": round(dist, 2)}


def main():
    targets = json.load(open(ROOT / "analysis/note_targets.json", encoding="utf-8"))
    choreo = json.load(open(ROOT / "analysis/choreography.json", encoding="utf-8"))
    overrides = json.load(open(ROOT / "analysis/choreo_overrides.json", encoding="utf-8-sig"))
    noise = load_enabled_noise()
    assignments = {int(k): int(v) for k, v in choreo["assignments"].items()}

    notes_out = []
    type_counts = {name: 0 for name in TYPE_NAMES.values()}
    noise_hits = 0
    override_count = 0
    for n in sorted(targets, key=lambda z: (int(z["frame"]), int(z["id"]))):
        nid = int(n["id"])
        ntype = int(n["type"])
        raw_path = [[int(f), float(x), float(y)] for f, x, y in n["path"]]
        over = overrides.get(str(nid))
        override_applied = over is not None
        if over is not None:
            override_count += 1
            ox, oy = float(over[0]), float(over[1])
            if ntype == 3:
                game_path = [[f, ox, oy] for f, _, _ in raw_path]
            else:
                base = next(q for q in raw_path if q[0] == int(n["frame"]))
                dx = ox - base[1]
                dy = oy - base[2]
                game_path = [[f, x + dx, y + dy] for f, x, y in raw_path]
        else:
            game_path = raw_path
        final_path = []
        for f, x, y in game_path:
            fx, fy = game_to_final([x, y])
            final_path.append([f, round(float(fx), 3), round(float(fy), 3)])
        hit_frame = int(n["frame"])
        hit_game = next(q for q in game_path if q[0] == hit_frame)
        hit_final = next(q for q in final_path if q[0] == hit_frame)
        finger = assignments[nid]
        side, fname, _, _, _ = FINGER_SPECS[finger]
        in_noise = point_in_active_noise(noise[hit_frame], hit_game[1], hit_game[2]) if 0 <= hit_frame < NFR else False
        noise_hits += int(in_noise)
        type_counts[TYPE_NAMES.get(ntype, str(ntype))] += 1
        direction_final = unit_direction(final_path) if ntype in (2, 4) else None
        direction_game = unit_direction(game_path) if ntype in (2, 4) else None
        notes_out.append({
            "id": nid,
            "type": ntype,
            "type_name": TYPE_NAMES.get(ntype, str(ntype)),
            "judge_frame": hit_frame,
            "judge_time_s": round(hit_frame / FPS, 5),
            "contact_start_frame": int(n["contactStart"]),
            "contact_end_frame": int(n["contactEnd"]),
            "contact_start_time_s": round(int(n["contactStart"]) / FPS, 5),
            "contact_end_time_s": round(int(n["contactEnd"]) / FPS, 5),
            "hold_duration_s": round(float(n.get("holdSec", 0.0)), 5),
            "finger": finger,
            "hand": side,
            "finger_name": fname,
            "game_hit_x": round(hit_game[1], 3),
            "game_hit_y": round(hit_game[2], 3),
            "hit_x": hit_final[1],
            "hit_y": hit_final[2],
            "nominal_game_x": round(float(n["nominalX"]), 3),
            "nominal_game_y": round(float(n["nominalY"]), 3),
            "override_applied": override_applied,
            "hit_active_noise": bool(in_noise),
            "direction": direction_final,
            "direction_game": direction_game,
            "path": final_path,
        })

    doc = {
        "schema": "hate-AT-handcam-timeline/1.0",
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "song": "ハテ",
        "difficulty": "AT Lv.17",
        "source_video": str(next((ROOT / "source").glob("*.mp4")).relative_to(ROOT)),
        "audio_source": "analysis/source_audio.wav",
        "output_video": "output/hate_AT_handcam_2560x1440_30fps.mp4",
        "fps": FPS,
        "total_frames": NFR,
        "duration_s": NFR / FPS,
        "resolution": [2560, 1440],
        "game_resolution": [1440, 1080],
        "screen_rect": {"x": 646.0, "y": 27.0, "w": 1268.0, "h": 951.0, "scale": 1268.0 / 1440.0},
        "notes_total": len(notes_out),
        "type_counts": type_counts,
        "notes_with_overrides": override_count,
        "notes_with_hit_inside_active_noise": noise_hits,
        "choreography": "analysis/choreography.json",
        "coordinate_space": {
            "hit_x_hit_y_path": "2560x1440 final-canvas pixels (top-left origin, X right, Y down)",
            "game_hit_x_game_hit_y_direction_game": "1440x1080 source-game pixels",
            "judge_frame": "30fps frame index; judge_frame == round(judge_time_s*30)",
        },
        "finger_order": [{"id": fid, "hand": v[0], "name": v[1]} for fid, v in FINGER_SPECS.items()],
        "notes": notes_out,
    }
    out = ROOT / "output/note_timeline.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    checks = {
        "notes_total": len(notes_out),
        "unique_ids": len({n["id"] for n in notes_out}),
        "type_counts": type_counts,
        "first_judge_frame": notes_out[0]["judge_frame"],
        "first_judge_time_s": notes_out[0]["judge_time_s"],
        "last_judge_frame": notes_out[-1]["judge_frame"],
        "last_judge_time_s": notes_out[-1]["judge_time_s"],
        "notes_with_overrides": override_count,
        "notes_with_hit_inside_active_noise": noise_hits,
        "max_path_frames": max(len(n["path"]) for n in notes_out),
    }
    json.dump(checks, open(ROOT / "analysis/timeline_checks.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    print("wrote", out)


if __name__ == "__main__":
    main()
