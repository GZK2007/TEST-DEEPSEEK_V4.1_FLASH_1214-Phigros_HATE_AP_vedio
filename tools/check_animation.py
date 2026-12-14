#!/usr/bin/env python
"""Independent checks of the final fingertip animation against the chart timeline."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from hand_model import FINGER_SPECS, game_to_final  # noqa: E402

FPS = 30
NFR = 5250


def main():
    targets = json.load(open(ROOT / "analysis/note_targets.json", encoding="utf-8"))
    choreo = json.load(open(ROOT / "analysis/choreography.json", encoding="utf-8"))
    overrides = json.load(open(ROOT / "analysis/choreo_overrides.json", encoding="utf-8-sig"))
    meta = json.load(open(ROOT / "analysis/hand_animation_meta.json", encoding="utf-8"))
    anim = np.load(ROOT / "analysis/hand_animation.npz")
    tips = anim["tips"]
    contact = anim["contact"]
    contact_note = anim["contact_note"]
    assignments = {int(k): int(v) for k, v in choreo["assignments"].items()}

    missing_assign = [int(n["id"]) for n in targets if int(n["id"]) not in assignments]
    bad_finger = sorted({int(v) for v in assignments.values() if int(v) not in FINGER_SPECS})
    occupancy = {}
    max_pos_err = 0.0
    max_time_err_frames = 0
    min_lead_frames = 10**9
    bad_contacts = []
    checked_contact_frames = 0
    for n in targets:
        nid = int(n["id"])
        fid = assignments[nid]
        cs, ce = int(n["contactStart"]), int(n["contactEnd"])
        jf = int(n["frame"])
        for f in range(cs, ce + 1):
            if not contact[f, fid] or int(contact_note[f, fid]) != nid:
                bad_contacts.append([nid, f])
            occupancy.setdefault((fid, f), []).append(nid)
            checked_contact_frames += 1
        # target path after override, in final coords
        raw = [[int(f), float(x), float(y)] for f, x, y in n["path"]]
        if str(nid) in overrides:
            ox, oy = overrides[str(nid)]
            if int(n["type"]) == 3:
                game_path = [[f, float(ox), float(oy)] for f, _, _ in raw]
            else:
                base = next(q for q in raw if q[0] == jf)
                dx, dy = float(ox) - base[1], float(oy) - base[2]
                game_path = [[f, x + dx, y + dy] for f, x, y in raw]
        else:
            game_path = raw
        pmap = {f: game_to_final([x, y]) for f, x, y in game_path}
        for f in range(cs, ce + 1):
            if f not in pmap:
                bad_contacts.append([nid, "missing_path", f])
                continue
            err = float(np.linalg.norm(tips[f, fid] - pmap[f]))
            max_pos_err = max(max_pos_err, err)
        if not contact[jf, fid]:
            max_time_err_frames = max(max_time_err_frames, 1)
    double_occ = {f"{k[0]}@{k[1]}": v for k, v in occupancy.items() if len(v) > 1}
    res = {
        "notes": len(targets),
        "assignments": len(assignments),
        "frames": NFR,
        "fps": FPS,
        "duration_s": NFR / FPS,
        "unique_assigned_ids": len(set(assignments)),
        "missing_assignments": missing_assign,
        "invalid_fingers": bad_finger,
        "finger_occupancy_collisions": len(double_occ),
        "contact_frames_checked": checked_contact_frames,
        "contact_flag_or_note_errors": bad_contacts[:20],
        "max_contact_position_error_px": round(max_pos_err, 6),
        "max_timing_error_frames": max_time_err_frames,
        "finger_counts": {str(k): sum(1 for v in assignments.values() if v == k) for k in range(10)},
        "palm_max_active_violation_px": meta["max_palm_violation"],
        "n_palm_active_violations": meta["n_active_violations"],
        "max_tip_step_px_per_frame": meta["max_tip_step"],
        "n_tip_steps_over_100px": meta["n_tip_steps_over100"],
        "noise_stats_from_build": meta["noise"],
        "source_video": str(next((ROOT / "source").glob("*.mp4")).relative_to(ROOT)),
    }
    out = ROOT / "analysis/verification_checks.json"
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print("wrote", out)
    if missing_assign or bad_finger or double_occ or bad_contacts or max_pos_err > 1e-3 or max_time_err_frames:
        raise SystemExit("verification failed")


if __name__ == "__main__":
    main()
