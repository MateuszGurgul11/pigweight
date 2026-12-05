import csv, json, sys, collections
from pathlib import Path
import cv2, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
ROOT = Path(sys.argv[1]); SP = Path(sys.argv[2]); FIG = SP / "fig"
sys.path.insert(0, str(ROOT))
import detector as D, display as DS
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans"})
cal = json.load(open(ROOT / "calibration.example.json")); coeffs = json.load(open(ROOT / "weight_coeff.json"))

def frame(video, idx):
    c = cv2.VideoCapture(str(ROOT / video)); c.set(1, idx); ok, f = c.read(); return f

def annotate(f, info=True):
    s = D.scale_for_width(cal, f.shape[1])
    best, allp, src = D.detect_best_pig(f, s)
    out = f.copy(); ov = f.copy()
    for m in allp:
        mask = D._contour_mask(m["contour"], f.shape)
        col = (0, 200, 0) if m is best else (0, 160, 255)
        ov[mask > 0] = col
    out = cv2.addWeighted(ov, 0.35, out, 0.65, 0)
    for m in allp:
        cv2.drawContours(out, [m["contour"]], -1, (0,255,0) if m is best else (0,180,255), 4 if m is best else 2)
    if best is not None:
        cv2.line(out, best["axis_p1"], best["axis_p2"], (0,0,255), 4); cv2.line(out, best["width_p1"], best["width_p2"], (255,0,0), 4)
        w = D.estimate_weight(best, coeffs); cx, cy = best["center"]
        lab = f"{w:.1f} kg"; (tw, th), _ = cv2.getTextSize(lab, 0, 2.0, 5)
        cv2.rectangle(out, (cx-tw//2-12, cy-th-20), (cx+tw//2+12, cy+16), (0,0,0), -1)
        cv2.putText(out, lab, (cx-tw//2, cy), 0, 2.0, (0,255,255), 5, cv2.LINE_AA)
        lines = [f"L = {best['length_cm']} cm", f"W = {best['width_cm']} cm", f"A = {best['area_cm2']} cm2", f"zrodlo: {src}"]
        for i, t in enumerate(lines if info else []):
            cv2.putText(out, t, (30, 130 + i*55), 0, 1.5, (0,0,0), 8, cv2.LINE_AA); cv2.putText(out, t, (30, 130 + i*55), 0, 1.5, (255,255,255), 3, cv2.LINE_AA)
    return out, best, allp, src

# 1. przykłady detekcji (4 klatki) -> siatka 2x2
picks = [("rgb_video.mp4", 150), ("rgb_video_1.mp4", 120), ("rgb_video_5.mp4", 200), ("rgb_video_8.mp4", 180)]
ims = [cv2.resize(annotate(frame(v, i))[0], (960, 540)) for v, i in picks]
grid = np.vstack([np.hstack(ims[:2]), np.hstack(ims[2:])])
cv2.imwrite(str(FIG / "det_grid.jpg"), grid, [cv2.IMWRITE_JPEG_QUALITY, 90])
# pojedyncza duża
cv2.imwrite(str(FIG / "det_single.jpg"), annotate(frame("rgb_video.mp4", 150))[0], [cv2.IMWRITE_JPEG_QUALITY, 90])
# surowa klatka
cv2.imwrite(str(FIG / "raw_frame.jpg"), frame("rgb_video_2.mp4", 100), [cv2.IMWRITE_JPEG_QUALITY, 90])

# 2. Otsu vs YOLO na tej samej klatce
f = frame("rgb_video_2.mp4", 100)
gray = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); bl = cv2.GaussianBlur(gray, (11, 11), 0)
_, otsu = cv2.threshold(bl, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)); otsu = cv2.morphologyEx(cv2.morphologyEx(otsu, cv2.MORPH_CLOSE, k), cv2.MORPH_OPEN, k)
yolo = D.segment_pigs_yolo(f); ym = np.zeros(f.shape[:2], np.uint8)
for c, m in yolo: ym = cv2.bitwise_or(ym, m)
fig, ax = plt.subplots(3, 1, figsize=(8.27, 11.2))
ax[0].imshow(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)); ax[0].set_title("a) klatka z nagrania (1920×1080)")
ax[1].imshow(otsu, cmap="gray"); ax[1].set_title("b) progowanie Otsu po filtracji morfologicznej")
ax[2].imshow(ym, cmap="gray"); ax[2].set_title(f"c) maski YOLOv8n-seg (wykryte świnie: {len(yolo)})")
for a in ax: a.axis("off")
plt.tight_layout(); plt.savefig(FIG / "otsu_vs_yolo.png", dpi=150); plt.close()

# 3. PCA na masce
best = annotate(f)[1]
mask = D._contour_mask(best["contour"], f.shape)
x, y, w0, h0 = cv2.boundingRect(best["contour"]); pad = 80
crop = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
cv2.line(crop, best["axis_p1"], best["axis_p2"], (0,0,255), 6); cv2.line(crop, best["width_p1"], best["width_p2"], (255,0,0), 6)
cv2.circle(crop, best["center"], 12, (0,200,0), -1)
crop = crop[max(0,y-pad):y+h0+pad, max(0,x-pad):x+w0+pad]
cv2.imwrite(str(FIG / "pca_mask.png"), crop)

# 4. szereg czasowy wag
rows = list(csv.DictReader(open(SP / "data" / "frames.csv")))
by = collections.defaultdict(list)
for r in rows: by[r["video"]].append(r)
fig, axs = plt.subplots(5, 1, figsize=(8.27, 11.0), sharex=False)
for a, (v, rs) in zip(axs, by.items()):
    t = [float(r["t_s"]) for r in rs if r["w_raw"]]; wr = [float(r["w_raw"]) for r in rs if r["w_raw"]]; ws = [float(r["w_smooth"]) for r in rs if r["w_raw"]]
    a.plot(t, wr, ".", ms=4, color="#999999", label="pojedyncza klatka"); a.plot(t, ws, "-", lw=2, color="#c0392b", label="po wygładzaniu (WeightSmoother)")
    a.set_ylabel("masa [kg]"); a.set_title(f"Nagranie {v}", loc="left", fontsize=11); a.set_ylim(0, 220); a.grid(alpha=.3)
axs[-1].set_xlabel("czas nagrania [s]"); axs[0].legend(loc="upper right", fontsize=9)
plt.tight_layout(); plt.savefig(FIG / "weights_time.png", dpi=150); plt.close()

# 5. boxplot
fig, a = plt.subplots(figsize=(8, 4.5))
data = [[float(r["w_raw"]) for r in rs if r["w_raw"] and r["source"] == "yolo"] for rs in by.values()]
a.boxplot(data, tick_labels=list(by.keys()), showfliers=True); a.set_ylabel("szacowana masa [kg]"); a.set_xlabel("nagranie"); a.grid(alpha=.3)
a.set_title("Rozrzut szacowanej masy w obrębie jednego nagrania (tylko detekcje YOLO)")
plt.tight_layout(); plt.savefig(FIG / "weights_box.png", dpi=150); plt.close()

# 6. czas inferencji
fig, a = plt.subplots(figsize=(8, 4))
a.hist([float(r["t_yolo_ms"]) for r in rows], bins=40, color="#2c7fb8"); a.set_xlabel("czas segmentacji YOLO jednej klatki [ms]"); a.set_ylabel("liczba klatek"); a.grid(alpha=.3)
a.set_title("Czas segmentacji na komputerze deweloperskim (Mac, CPU), klatki 1920×1080")
plt.tight_layout(); plt.savefig(FIG / "time_hist.png", dpi=150); plt.close()

# 7. pole vs masa
fig, a = plt.subplots(figsize=(8, 4.5))
ar = np.array([float(r["area"]) for r in rows if r["w_raw"]]); L = np.array([float(r["L"]) for r in rows if r["w_raw"]]); W = np.array([float(r["W"]) for r in rows if r["w_raw"]])
a.scatter(ar, coeffs["coeff_area"]*ar, s=8, label="metoda area: m = C·A"); a.scatter(ar, coeffs["coeff_volume"]*L*W*W, s=8, alpha=.5, label="metoda volume: m = C·L·W²")
a.set_xlabel("pole rzutu świni A [cm²]"); a.set_ylabel("szacowana masa [kg]"); a.legend(); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig(FIG / "area_vs_mass.png", dpi=150); plt.close()

# 8. krzywe treningu
tr = list(csv.DictReader(open(ROOT / "models/pig_seg/results.csv"))); g = lambda k: [float(r[k]) for r in tr]; ep = g("epoch")
fig, axs = plt.subplots(2, 2, figsize=(8.27, 7))
axs[0,0].plot(ep, g("train/box_loss"), label="trening"); axs[0,0].plot(ep, g("val/box_loss"), label="walidacja"); axs[0,0].set_title("strata ramki (box loss)")
axs[0,1].plot(ep, g("train/seg_loss"), label="trening"); axs[0,1].plot(ep, g("val/seg_loss"), label="walidacja"); axs[0,1].set_title("strata maski (seg loss)")
axs[1,0].plot(ep, g("metrics/precision(M)"), label="precyzja"); axs[1,0].plot(ep, g("metrics/recall(M)"), label="czułość"); axs[1,0].set_title("precyzja i czułość (maski)")
axs[1,1].plot(ep, g("metrics/mAP50(M)"), label="mAP50"); axs[1,1].plot(ep, g("metrics/mAP50-95(M)"), label="mAP50-95"); axs[1,1].set_title("mAP (maski)")
for a in axs.flat: a.set_xlabel("epoka"); a.grid(alpha=.3); a.legend(fontsize=9)
plt.tight_layout(); plt.savefig(FIG / "train_curves.png", dpi=150); plt.close()

# 9. ekran urządzenia w 3 stanach
f = frame("rgb_video.mp4", 150); ann = annotate(f, info=False)[0]
s1 = DS.compose_portrait(f, "idle", height_cm=131.0)
s2 = DS.compose_portrait(ann, "measuring", height_cm=131.0, weight_kg=97.6, remaining_s=2.0)
s3 = DS.compose_portrait(ann, "result", height_cm=131.0, result={"mean": 98.2, "median": 98.0})
gap = np.full((1024, 30, 3), 255, np.uint8)
cv2.imwrite(str(FIG / "ui_states.png"), np.hstack([s1, gap, s2, gap, s3]))

# 10. diagram architektury
def box(a, x, y, w, h, t, c="#dfe8f6"):
    a.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02", fc=c, ec="#333")); a.text(x+w/2, y+h/2, t, ha="center", va="center", fontsize=10)
def arr(a, x1, y1, x2, y2, t=""):
    a.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, color="#333"))
    if t: a.text((x1+x2)/2+0.1, (y1+y2)/2, t, fontsize=8, color="#444")
fig, a = plt.subplots(figsize=(8.27, 11)); a.set_xlim(0, 10); a.set_ylim(0, 14); a.axis("off")
box(a, 0.3, 12.3, 3, 1.2, "Kamera OAK-D S2\n(RGB + głębia)", "#fde2c8"); box(a, 6.7, 12.3, 3, 1.2, "Spust (GPIO12)\nWłącznik I/O (GPIO27)", "#fde2c8")
box(a, 6.7, 10.2, 3, 1.4, "przyciski.py\n(gpiozero)", "#e3f1df"); arr(a, 8.2, 12.3, 8.2, 11.6)
box(a, 0.3, 10.2, 5.4, 1.4, "live.py — pętla główna\n(odczyt klatek, sygnały, okno)", "#e3f1df"); arr(a, 1.8, 12.3, 1.8, 11.6, "USB 3")
arr(a, 6.7, 10.9, 5.7, 10.9, "SIGUSR1/2")
box(a, 0.3, 8.0, 5.4, 1.5, "WeighingSession — maszyna stanów\nIDLE → KALIBRACJA → POMIAR → WYNIK"); arr(a, 3, 10.2, 3, 9.5)
box(a, 0.3, 5.9, 2.6, 1.4, "estimate_floor_cm()\nwysokość z głębi"); box(a, 3.1, 5.9, 2.6, 1.4, "detector.py\ndetect_best_pig()")
arr(a, 1.6, 8.0, 1.6, 7.3); arr(a, 4.4, 8.0, 4.4, 7.3)
box(a, 3.1, 3.9, 2.6, 1.3, "YOLOv8n-seg\n(fallback: Otsu)", "#f6f0d0"); arr(a, 4.4, 5.9, 4.4, 5.2)
box(a, 0.3, 3.9, 2.6, 1.3, "measure_pig()\nPCA → L, W, A", "#f6f0d0"); arr(a, 3.1, 4.55, 2.9, 4.55)
box(a, 0.3, 1.9, 2.6, 1.3, "estimate_weight()\n+ WeightSmoother", "#f6f0d0"); arr(a, 1.6, 3.9, 1.6, 3.2)
box(a, 6.7, 5.9, 3, 1.4, "display.py\nekran 600×1024", "#e8def3"); arr(a, 5.7, 8.7, 8.2, 7.3)
box(a, 6.7, 3.9, 3, 1.3, "Monitor 7\"\n(HDMI)", "#fde2c8"); arr(a, 8.2, 5.9, 8.2, 5.2)
box(a, 6.7, 1.9, 3, 1.3, "calibration.json\nweight_coeff.json", "#eeeeee"); arr(a, 2.9, 2.55, 6.7, 2.55, "współczynniki")
box(a, 3.1, 0.2, 6.6, 1.1, "start_live.sh — autostart, git pull, restart po awarii", "#eeeeee")
plt.savefig(FIG / "architecture.png", dpi=150, bbox_inches="tight"); plt.close()

# 11. maszyna stanów
fig, a = plt.subplots(figsize=(8.27, 4.2)); a.set_xlim(0, 10); a.set_ylim(0, 5); a.axis("off")
for x, t in [(0.2, "IDLE\n(podgląd)"), (2.7, "CALIBRATING\n1 s"), (5.2, "MEASURING\n3 s"), (7.7, "RESULT\nśrednia")]: box(a, x, 2.6, 2.1, 1.3, t)
arr(a, 2.3, 3.25, 2.7, 3.25); arr(a, 4.8, 3.25, 5.2, 3.25); arr(a, 7.3, 3.25, 7.7, 3.25)
a.text(2.2, 4.1, "spust / S", fontsize=9); a.text(4.65, 4.1, "po 1 s", fontsize=9); a.text(7.15, 4.1, "po 3 s", fontsize=9)
a.add_patch(FancyArrowPatch((8.75, 2.6), (1.25, 2.6), connectionstyle="arc3,rad=0.35", arrowstyle="-|>", mutation_scale=14))
a.text(3.6, 0.6, "SIGUSR2 (włącznik → O) z każdego stanu → IDLE", fontsize=9); a.text(4.3, 1.25, "spust / S", fontsize=9)
plt.savefig(FIG / "states.png", dpi=150, bbox_inches="tight"); plt.close()

# 12. schemat zasilania i połączeń
fig, a = plt.subplots(figsize=(8.27, 5.5)); a.set_xlim(0, 10); a.set_ylim(0, 7); a.axis("off")
box(a, 0.2, 5.3, 2.6, 1.2, "Akumulator\nParkside X20 (20 V)", "#fde2c8"); box(a, 3.6, 5.3, 2.6, 1.2, "Przetwornica\nstep-down → 5 V", "#f6f0d0")
box(a, 7.0, 5.3, 2.8, 1.2, "Raspberry Pi 5", "#e3f1df"); arr(a, 2.8, 5.9, 3.6, 5.9); arr(a, 6.2, 5.9, 7.0, 5.9, "USB-C 5 V")
box(a, 7.0, 3.2, 2.8, 1.1, "OAK-D S2", "#dfe8f6"); arr(a, 8.4, 5.3, 8.4, 4.3, "USB")
box(a, 3.6, 3.2, 2.6, 1.1, "Monitor 7\" 1024×600", "#dfe8f6"); arr(a, 7.0, 5.5, 6.2, 3.9, "HDMI")
box(a, 0.2, 3.2, 2.6, 1.1, "Wentylator\n(obudowa Armor Lite V5)", "#eeeeee")
box(a, 3.6, 1.0, 2.6, 1.1, "Spust: pin 32 / 34", "#fde2c8"); box(a, 7.0, 1.0, 2.8, 1.1, "Włącznik I/O: pin 13 / 14", "#fde2c8")
arr(a, 4.9, 2.1, 7.4, 5.3, "GPIO12"); arr(a, 8.4, 2.1, 8.9, 5.3, "GPIO27")
plt.savefig(FIG / "power.png", dpi=150, bbox_inches="tight"); plt.close()
print("ok")

# 13. dokładność vs masa rzeczywista
summ = json.load(open(SP / "data" / "summary.json")); vids = list(summ)
x = np.arange(len(vids)); wdt = 0.27
fig, a = plt.subplots(figsize=(8.27, 4.8))
a.bar(x - wdt, [summ[v]["true"] for v in vids], wdt, label="masa rzeczywista (waga)", color="#555555")
a.bar(x, [summ[v]["med_all"] for v in vids], wdt, label="system — metoda pola (area)", color="#2c7fb8")
a.bar(x + wdt, [summ[v]["med_vol"] for v in vids], wdt, label="system — metoda L·W² (volume)", color="#fdae61")
for i, v in enumerate(vids):
    e = 100 * (summ[v]["med_all"] - summ[v]["true"]) / summ[v]["true"]
    a.text(i, summ[v]["med_all"] + 2, f"{e:+.1f}%", ha="center", fontsize=9)
a.set_xticks(x, [f"{v}" + chr(10) + f"(świnia {t})" for v, t in zip(vids, ["#4", "#1", "#2", "#5", "#8"])]); a.set_ylabel("masa [kg]"); a.set_ylim(0, 145); a.legend(fontsize=9, loc="lower right"); a.grid(alpha=.3, axis="y")
plt.tight_layout(); plt.savefig(FIG / "accuracy.png", dpi=150); plt.close()
print("ok2")
