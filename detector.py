"""
Detekcja i pomiar swini.

Segmentacja: YOLOv8n-seg (models/pig_seg_best.pt)
Fallback:    Otsu threshold (jesli YOLO nic nie znajdzie)
Pomiary:     PCA z momentow konturu -> dlugosc, szerokosc, pole
Waga:        formula empiryczna (area / volume / combined)
Wygładzanie: mediana w oknie + filtr sigma (WeightSmoother)
"""
from __future__ import annotations

import os
from collections import deque
from pathlib import Path

import cv2
import numpy as np

# ── Stale ──────────────────────────────────────────────────────────────────
MODEL_PATH = Path(os.path.abspath(__file__)).parent / "models" / "pig_seg_best.pt"
# Model wyeksportowany do NCNN (szybszy na CPU ARM / Raspberry Pi) — uzywany, jesli istnieje:
#   yolo export model=models/pig_seg_best.pt format=ncnn imgsz=640
NCNN_MODEL_DIR = MODEL_PATH.parent / "pig_seg_best_ncnn_model"
YOLO_IMGSZ = 640
OTSU_WIDTH = 640           # Otsu liczony na pomniejszonym obrazie (szybciej)
MIN_CONTOUR_AREA_PX = 2000
YOLO_CONF = 0.25          # prog pewnosci detekcji
CALIB_REF_WIDTH_DEFAULT = 1920  # kalibracja.py liczy skale dla 1920x1080


# ── Skala ──────────────────────────────────────────────────────────────────

def scale_for_width(cal: dict, image_width: int) -> float:
    """
    Skala cm/px dla obrazu o danej szerokosci.
    calibration.json trzyma scale_cm_per_px dla ref_width_px (ten sam kadr,
    inna rozdzielczosc -> skala odwrotnie proporcjonalna do szerokosci).
    """
    ref_w = float(cal.get("ref_width_px", CALIB_REF_WIDTH_DEFAULT))
    return float(cal["scale_cm_per_px"]) * ref_w / float(image_width)

# ── Lazy-load modelu YOLO ──────────────────────────────────────────────────
_yolo_model = None

def _get_model():
    global _yolo_model
    if _yolo_model is None:
        if NCNN_MODEL_DIR.is_dir():
            from ultralytics import YOLO
            print(f"Ladowanie modelu YOLO (NCNN): {NCNN_MODEL_DIR}")
            _yolo_model = YOLO(str(NCNN_MODEL_DIR), task="segment")
            return _yolo_model
        if not MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"Brak modelu YOLO: {MODEL_PATH}\n"
                "Plik *.pt nie jest w git — skopiuj go na Pi, np.:\n"
                "  scp models/pig_seg_best.pt admin@IP:~/Desktop/pigweight/models/\n"
                "albo z Pendrive / Samba do folderu models/"
            )
        from ultralytics import YOLO
        print(f"Ladowanie modelu YOLO: {MODEL_PATH}")
        _yolo_model = YOLO(str(MODEL_PATH))
    return _yolo_model


def warmup() -> float:
    """
    Laduje model i robi pierwsza (najwolniejsza) inferencje na pustym obrazie.
    Wolac przy starcie programu — inaczej pierwsze wazenie zamraza ekran
    na kilka-kilkanascie sekund. Zwraca czas [s].
    """
    import time
    t0 = time.perf_counter()
    model = _get_model()
    model(np.zeros((720, 1280, 3), dtype=np.uint8), verbose=False, conf=YOLO_CONF, imgsz=YOLO_IMGSZ)
    return time.perf_counter() - t0


def _contour_mask(contour: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    """Maska wypelniona tylko danym konturem — PCA liczy sie z jednej swini."""
    mask = np.zeros(shape[:2], dtype=np.uint8)
    cv2.drawContours(mask, [contour], -1, 255, cv2.FILLED)
    return mask


def _unletterbox(mask: np.ndarray, orig_hw: tuple[int, int]) -> np.ndarray:
    """
    Wycina z maski paski dopelnienia (letterbox) dodane przez YOLO.
    Obraz 1280x720 trafia do sieci jako 640x360 dopelnione do 640x384
    (PyTorch) albo 640x640 (NCNN). Bez wyciecia paskow powiekszenie maski
    do 1280x720 splaszczalo swinie w pionie (~6% pola, NCNN ~44%).
    """
    mh, mw = mask.shape[:2]
    h0, w0 = orig_hw
    gain = min(mh / h0, mw / w0)
    pad_w, pad_h = (mw - w0 * gain) / 2.0, (mh - h0 * gain) / 2.0
    top, left = int(round(pad_h - 0.1)), int(round(pad_w - 0.1))
    bottom, right = int(round(pad_h + 0.1)), int(round(pad_w + 0.1))
    return mask[top:mh - bottom, left:mw - right]


# ── Segmentacja YOLO ───────────────────────────────────────────────────────

def segment_pigs_yolo(image: np.ndarray) -> list[np.ndarray]:
    """
    Zwraca liste konturow (w pikselach obrazu wejsciowego) dla kazdej swini
    wykrytej przez YOLO. Jesli brak detekcji — pusta lista.
    """
    model = _get_model()
    h, w = image.shape[:2]
    results = model(image, verbose=False, conf=YOLO_CONF, imgsz=YOLO_IMGSZ)[0]

    pigs: list[np.ndarray] = []
    if results.masks is None:
        return pigs

    for mask_tensor in results.masks.data:
        # maska float32 [0..1] w rozmiarze wyjsciowym modelu -> rozmiar obrazu
        mask_u8 = (mask_tensor.cpu().numpy() * 255).astype(np.uint8)
        mask_u8 = _unletterbox(mask_u8, (h, w))
        mask_u8 = cv2.resize(mask_u8, (w, h), interpolation=cv2.INTER_LINEAR)
        _, mask_bin = cv2.threshold(mask_u8, 127, 255, cv2.THRESH_BINARY)

        contours, _ = cv2.findContours(mask_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        cnt = max(contours, key=cv2.contourArea)
        if cv2.contourArea(cnt) < MIN_CONTOUR_AREA_PX:
            continue
        pigs.append(cnt)

    return pigs


# ── Fallback Otsu ──────────────────────────────────────────────────────────

def segment_pigs_otsu(image: np.ndarray) -> list[np.ndarray]:
    """Prosta segmentacja Otsu (na obrazie pomniejszonym do OTSU_WIDTH) — najwiekszy jasny obiekt."""
    h, w = image.shape[:2]
    f = min(1.0, OTSU_WIDTH / float(w))
    small = cv2.resize(image, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA) if f < 1.0 else image
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    k_blur = max(3, int(round(11 * f)) | 1)
    blurred = cv2.GaussianBlur(gray, (k_blur, k_blur), 0)
    _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    k = max(3, int(round(15 * f)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = MIN_CONTOUR_AREA_PX * f * f
    valid = [c for c in contours if cv2.contourArea(c) > min_area]
    if not valid:
        return []
    # Tylko najwiekszy kontur (pojedyncza swinia), z powrotem w skali obrazu
    best = max(valid, key=cv2.contourArea)
    return [np.round(best.astype(np.float32) / f).astype(np.int32)]


# ── Pomiary PCA ────────────────────────────────────────────────────────────

def measure_pig(contour: np.ndarray, scale: float) -> dict | None:
    """
    Dlugosc/szerokosc/pole metoda PCA wypelnionego konturu.

    Kowariancja liczona z momentow centralnych konturu (cv2.moments) — to te
    same wartosci co PCA na wszystkich pikselach maski, ale bez budowania
    maski i bez setek tysiecy punktow.
    """
    mo = cv2.moments(contour)
    area_px = mo["m00"]
    if area_px < 50:
        return None
    mean = np.array([mo["m10"] / area_px, mo["m01"] / area_px])
    cov = np.array([[mo["mu20"], mo["mu11"]], [mo["mu11"], mo["mu02"]]]) / area_px
    eigenvalues, eigenvectors = np.linalg.eigh(cov)
    idx = np.argsort(eigenvalues)[::-1]
    eigenvalues = eigenvalues[idx]
    eigenvectors = eigenvectors[:, idx]

    length_px = 4.0 * np.sqrt(max(0.0, eigenvalues[0]))
    width_px  = 4.0 * np.sqrt(max(0.0, eigenvalues[1]))

    axis_vec = eigenvectors[:, 0]
    half = length_px / 2.0
    p1 = (int(mean[0] - axis_vec[0] * half), int(mean[1] - axis_vec[1] * half))
    p2 = (int(mean[0] + axis_vec[0] * half), int(mean[1] + axis_vec[1] * half))
    perp = eigenvectors[:, 1]
    hw = width_px / 2.0
    w1 = (int(mean[0] - perp[0] * hw), int(mean[1] - perp[1] * hw))
    w2 = (int(mean[0] + perp[0] * hw), int(mean[1] + perp[1] * hw))

    return {
        "area_cm2":  round(float(area_px) * scale * scale, 1),
        "length_cm": round(float(length_px * scale), 1),
        "width_cm":  round(float(width_px * scale), 1),
        "center":    (int(mean[0]), int(mean[1])),
        "axis_p1": p1, "axis_p2": p2,
        "width_p1": w1, "width_p2": w2,
        "contour": contour,
    }


# ── Glowna funkcja detekcji ────────────────────────────────────────────────

def detect_pigs(image: np.ndarray, scale: float) -> tuple[list[dict], str]:
    """
    Wykrywa wszystkie swinie na obrazie.
    Zwraca (lista_pomiarow, zrodlo) gdzie zrodlo = 'yolo' lub 'otsu'.
    Kazdy pomiar to dict z area_cm2, length_cm, width_cm, center, contour itp.
    """
    pigs_raw = segment_pigs_yolo(image)
    source = "yolo"

    if not pigs_raw:
        pigs_raw = segment_pigs_otsu(image)
        source = "otsu"

    measurements = []
    for cnt in pigs_raw:
        m = measure_pig(cnt, scale)
        if m is not None:
            measurements.append(m)

    return measurements, source


def detect_best_pig(image: np.ndarray, scale: float) -> tuple[dict | None, list[dict], str]:
    """
    Zwraca (najlepsza_swinia, wszystkie_pomiary, info).
    Najlepsza = najblizej srodka kadru.
    Kompatybilna z interfejsem Podejscie2.
    """
    h, w = image.shape[:2]
    cx_img, cy_img = w // 2, h // 2

    measurements, source = detect_pigs(image, scale)

    if not measurements:
        return None, [], f"brak detekcji ({source})"

    def dist_to_center(m: dict) -> float:
        cx, cy = m["center"]
        return float((cx - cx_img) ** 2 + (cy - cy_img) ** 2)

    best = min(measurements, key=dist_to_center)
    return best, measurements, source


# ── Estymacja wagi ─────────────────────────────────────────────────────────

def estimate_weight(m: dict, coeffs: dict) -> float:
    area   = m["area_cm2"]
    length = m["length_cm"]
    width  = m["width_cm"]
    w_area   = coeffs.get("coeff_area",   0.033)  * area
    w_volume = coeffs.get("coeff_volume", 0.0008) * length * width * width
    method = coeffs.get("method", "area")
    if method == "volume":
        return max(0.0, w_volume)
    if method == "combined":
        return max(0.0, (w_area + w_volume) / 2.0)
    return max(0.0, w_area)


# ── Wygładzanie wagi ───────────────────────────────────────────────────────

class WeightSmoother:
    """Mediana w oknie + odrzucanie outlierow (|x - median| > sigma * std)."""

    def __init__(self, window: int = 30, sigma: float = 2.0) -> None:
        self.history: deque[float] = deque(maxlen=window)
        self.sigma = sigma

    def add(self, raw_kg: float) -> float:
        self.history.append(raw_kg)
        return self.value()

    def value(self) -> float:
        if not self.history:
            return 0.0
        arr = np.array(self.history)
        if len(arr) < 3:
            return float(np.median(arr))
        median = float(np.median(arr))
        std = float(arr.std())
        if std < 0.5:
            return float(arr.mean())
        keep = np.abs(arr - median) < self.sigma * std
        if not keep.any():
            return median
        return float(arr[keep].mean())

    def clear(self) -> None:
        self.history.clear()
