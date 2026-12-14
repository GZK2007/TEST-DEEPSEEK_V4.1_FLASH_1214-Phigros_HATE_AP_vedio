#!/usr/bin/env python
"""Build a contact sheet from the final video for the delivery preview."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
VIDEO = ROOT / "output/hate_AT_handcam_2560x1440_30fps.mp4"
OUT = ROOT / "output/preview_contact_sheet.jpg"
FRAMES = [0, 163, 620, 1649, 2910, 3179, 3363, 5249]


def main():
    cap = cv2.VideoCapture(str(VIDEO))
    if not cap.isOpened():
        raise SystemExit("cannot open " + str(VIDEO))
    tw, th = 800, 450
    rows = []
    for r in range(0, len(FRAMES), 2):
        cells = []
        for f in FRAMES[r:r + 2]:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f)
            ok, img = cap.read()
            if not ok:
                raise SystemExit("cannot read frame %d" % f)
            img = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
            cell = np.zeros((th + 34, tw, 3), np.uint8)
            cell[:34] = (24, 24, 24)
            cell[34:] = img
            label = "f%d  %.3fs" % (f, f / 30.0)
            cv2.putText(cell, label, (14, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.68,
                        (235, 235, 235), 1, cv2.LINE_AA)
            cells.append(cell)
        rows.append(np.hstack(cells))
    cap.release()
    sheet = np.vstack(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 93])
    print("wrote", OUT, sheet.shape)


if __name__ == "__main__":
    main()
