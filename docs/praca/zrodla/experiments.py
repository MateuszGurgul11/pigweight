"""Eksperymenty do pracy: detekcja + waga na nagraniach, wizualizacje."""
import csv, json, sys, time
from pathlib import Path
import cv2, numpy as np
ROOT = Path(sys.argv[1]); OUT = Path(sys.argv[2])
sys.path.insert(0, str(ROOT))
import detector as D
cal = json.load(open(ROOT / "calibration.example.json"))
coeffs = json.load(open(ROOT / "weight_coeff.json"))
videos = ["rgb_video.mp4", "rgb_video_1.mp4", "rgb_video_2.mp4", "rgb_video_5.mp4", "rgb_video_8.mp4"]
STEP = 3
rows = []
D._get_model()
for vi, name in enumerate(videos):
    cap = cv2.VideoCapture(str(ROOT / name)); n = int(cap.get(7)); idx = 0
    sm = D.WeightSmoother(30, 2.0)
    while True:
        ok, f = cap.read()
        if not ok: break
        if idx % STEP == 0:
            s = D.scale_for_width(cal, f.shape[1])
            t0 = time.perf_counter(); yolo = D.segment_pigs_yolo(f); t_yolo = (time.perf_counter() - t0) * 1000
            t0 = time.perf_counter(); best, allp, src = D.detect_best_pig(f, s); t_all = (time.perf_counter() - t0) * 1000
            r = dict(video=f"N{vi+1}", frame=idx, t_s=idx / 15.0, yolo_n=len(yolo), source=src, n=len(allp), t_yolo_ms=round(t_yolo, 1), t_total_ms=round(t_all, 1))
            if best is not None:
                w = D.estimate_weight(best, coeffs)
                x, y, bw, bh = cv2.boundingRect(best["contour"]); H, Wd = f.shape[:2]
                r["border"] = int(x <= 2 or y <= 2 or x + bw >= Wd - 3 or y + bh >= H - 3)
                r.update(area=best["area_cm2"], L=float(best["length_cm"]), W=float(best["width_cm"]), w_raw=round(w, 2), w_smooth=round(sm.add(w), 2),
                         w_vol=round(D.estimate_weight(best, {**coeffs, "method": "volume"}), 2))
            rows.append(r)
        idx += 1
    print(name, "done", flush=True)
keys = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0].keys()).index(k) if k in rows[0] else 99)
with open(OUT / "frames.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["video","frame","t_s","yolo_n","source","n","t_yolo_ms","t_total_ms","area","L","W","w_raw","w_smooth","w_vol","border"]); w.writeheader(); w.writerows(rows)
print("rows", len(rows))
