"""Live podglad z OAK-D S2 + estymacja wagi swini (YOLO-seg).

Dwa zrodla obrazu:
    python live.py                 -> kamera OAK-D S2 (RGB + glebia)
    python live.py rgb_video.mp4   -> plik wideo (tylko RGB, do testow)

UI: monitor 7" 1024x600 w pionie (= 600x1024) — OpenCV fullscreen.
Wiekszosc: kamera obrocona 90°. Dol: waski pasek (wysokosc + waga).
Orientacja OS: Screen Configuration -> Right/Left.
Opcjonalnie: PIGWEIGHT_ROTATE=90|270 (caly ekran) jesli OS nie jest w pionie.

Sekwencja wazenia (identyczna dla obu zrodel):
    S / SIGUSR1 (spust) — start: kalibracja skali -> pomiar
        przez MEASURE_DURATION_S sekund -> podsumowanie. Kolejne S/spust
        zaczyna od nowa.
    SIGUSR2 (wlacznik -> O) — przerwanie, powrot do spoczynku
    Q — wyjscie

live.py nie czyta GPIO. Przyciski obsluguje przyciski.py (osobna usluga)
i wysyla sygnaly do tego procesu:
    kill -USR1 <pid>   # jak S
    kill -USR2 <pid>   # przerwij

OAK-D / DepthAI: jesli lsusb widzi Movidius (03e7), a live.py rzuca
"No available devices" / "Insufficient permissions" — brak reguł udev:
    ./check/install_oak_udev.sh
potem odlacz/podlacz USB kamery.

Kalibracja skali odbywa sie na poczatku kazdej sekwencji (nie ciagle):
podloga = najdalsza plaszczyzna w kadrze, wiec pomiar dziala nawet gdy
swinia czesciowo zaslania widok. Strumien RGB 1280x720 + glebia 640x400.
W trybie wideo nie ma glebi — uzywana jest zapisana skala z calibration.json.
"""
import json
import os
import signal
import sys
import threading
import time
import traceback
from pathlib import Path

# Sygnaly od przyciski.py — handlery jak najwczesniej: domyslna akcja
# SIGUSR1/2 to zabicie procesu (spust w trakcie importow nie moze ubic live.py).
_signal_start = False
_signal_cancel = False


def _on_sigusr1(_signum, _frame) -> None:
    global _signal_start
    _signal_start = True


def _on_sigusr2(_signum, _frame) -> None:
    global _signal_cancel
    _signal_cancel = True


signal.signal(signal.SIGUSR1, _on_sigusr1)
signal.signal(signal.SIGUSR2, _on_sigusr2)


def take_signals() -> tuple[bool, bool]:
    """Zwraca (start, cancel) i zeruje flagi."""
    global _signal_start, _signal_cancel
    start, cancel = _signal_start, _signal_cancel
    _signal_start = _signal_cancel = False
    return start, cancel


import cv2
import numpy as np

import detector
from detector import detect_best_pig, estimate_weight, scale_for_width, WeightSmoother
from display import SCREEN_H, SCREEN_W, compose_portrait

SCRIPT_DIR = Path(__file__).resolve().parent
CALIB_PATH = SCRIPT_DIR / "calibration.json"  # lokalna, poza gitem
CALIB_EXAMPLE_PATH = SCRIPT_DIR / "calibration.example.json"
COEFF_PATH = SCRIPT_DIR / "weight_coeff.json"

# 1280x720 — lzej na Pi 5 niz 1080p
RGB_W, RGB_H = 1280, 720
DEPTH_W, DEPTH_H = 640, 400

# Monitor 7" 1024x600 pionowo → canvas 600x1024
FULLSCREEN = os.environ.get("PIGWEIGHT_FULLSCREEN", "1") != "0"
try:
    MONITOR_ROTATE = int(os.environ.get("PIGWEIGHT_ROTATE", "0"))
except ValueError:
    MONITOR_ROTATE = 0

# Czas trwania faz sekwencji wazenia [s] — do wyregulowania (3 lub 5 s)
CALIBRATE_DURATION_S = 1.0
MEASURE_DURATION_S = 3.0
# Pomiar trwa co najmniej MEASURE_DURATION_S; jesli siec zdazyla dac mniej niz
# MIN_MEASUREMENTS wynikow (wolne Pi), jest przedluzany do MEASURE_MAX_S
MIN_MEASUREMENTS = 5
MEASURE_MAX_S = 8.0
# Mapa glebi probkowana co DEPTH_STEP piksel (podloga = 1 liczba, pelna mapa zbedna)
DEPTH_STEP = 4

# Sanity-check kalibracji: odrzuc pomiar podlogi rozny o >25% od zapisanego
MAX_HEIGHT_DEVIATION = 0.25
MIN_FLOOR_CM, MAX_FLOOR_CM = 50.0, 400.0

# Stany sekwencji
STATE_IDLE = "idle"
STATE_CALIBRATING = "calibrating"
STATE_MEASURING = "measuring"
STATE_RESULT = "result"

WINDOW = "WagaSwin [YOLO]"

# Odpornosc na bledy: blad klatki -> przerwane wazenie, program dziala dalej;
# blad kamery/pipeline -> komunikat na ekranie i ponowny start po RETRY_DELAY_S
RETRY_DELAY_S = 5.0
ERROR_LOG_INTERVAL_S = 10.0


def log_exception(where: str) -> None:
    """Pelny traceback do konsoli / live_autostart.log / journala."""
    print(f"\n!!! BLAD ({where}) {time.strftime('%Y-%m-%dT%H:%M:%S')}", flush=True)
    traceback.print_exc()
    sys.stdout.flush()
    sys.stderr.flush()


def setup_monitor_window() -> None:
    """Okno OpenCV na monitor 7\" pionowo (600x1024)."""
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, SCREEN_W, SCREEN_H)
    if FULLSCREEN:
        cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    print(
        f">>> Monitor: {SCREEN_W}x{SCREEN_H} (7\" 1024x600 pion) | "
        f"fullscreen={FULLSCREEN} | rotate={MONITOR_ROTATE}"
    )


def frame_for_monitor(frame: np.ndarray) -> np.ndarray:
    """Opcjonalny obrot calego canvasu (gdy OS zostaje w landscape)."""
    if MONITOR_ROTATE == 90:
        return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
    if MONITOR_ROTATE == 270:
        return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
    if MONITOR_ROTATE == 180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    return frame


def load_calibration() -> dict:
    # Brak lokalnej kalibracji (swiezy checkout) -> wartosci startowe z repo
    path = CALIB_PATH if CALIB_PATH.is_file() else CALIB_EXAMPLE_PATH
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_calibration(cal: dict) -> None:
    cal["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(CALIB_PATH, "w", encoding="utf-8") as f:
        json.dump(cal, f, indent=2, ensure_ascii=False)


def load_coeff() -> dict:
    default = {"coeff_volume": 0.0008, "coeff_area": 0.033, "method": "area"}
    if not COEFF_PATH.is_file():
        return default
    try:
        with open(COEFF_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {**default, **data}
    except (json.JSONDecodeError, OSError):
        return default


def estimate_floor_cm(depth_frame: np.ndarray) -> float | None:
    """
    Szacuje odleglosc do podlogi [cm] z mapy glebi (mm, uint16).
    Podloga = najdalsza plaszczyzna: bierzemy 95. percentyl glebi,
    a potem mediane pikseli w oknie ±5 cm wokol niego — dzieki temu
    swinia (blizej kamery) nie zaklamuje pomiaru.
    """
    sub = depth_frame[::DEPTH_STEP, ::DEPTH_STEP]
    valid = sub[sub > 0]
    if len(valid) < 500 // (DEPTH_STEP * DEPTH_STEP):
        return None
    p95 = float(np.percentile(valid, 95))
    floor_px = valid[np.abs(valid.astype(np.float64) - p95) < 50.0]  # ±5 cm
    if len(floor_px) < 100 // (DEPTH_STEP * DEPTH_STEP):
        return None
    return float(np.median(floor_px)) / 10.0


def summarize_weights(weights: list[float]) -> dict | None:
    if not weights:
        return None
    arr = np.array(weights)
    return {
        "n": len(arr),
        "mean": float(arr.mean()),
        "median": float(np.median(arr)),
        "min": float(arr.min()),
        "max": float(arr.max()),
        "std": float(arr.std()),
    }


class DetectionWorker:
    """
    Siec neuronowa w osobnym watku. Petla kamery tylko podaje najnowsza klatke
    i odbiera gotowe wyniki, wiec podglad i odczyt kolejek DepthAI nie staja,
    gdy YOLO liczy (na Pi kilkaset ms na klatke).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._job: tuple | None = None       # (seq, frame, scale)
        self._result: tuple | None = None    # (seq, best, all_pigs, source, error_text)
        self._busy = False
        self._stop = False
        self._thread = threading.Thread(target=self._run, name="detekcja", daemon=True)
        self._thread.start()

    def submit(self, seq: int, frame: np.ndarray, scale: float) -> bool:
        """Zleca detekcje, jesli watek jest wolny. False = zajety (klatka pominieta)."""
        with self._lock:
            if self._busy or self._job is not None:
                return False
            self._job = (seq, frame.copy(), scale)
        self._wake.set()
        return True

    def take_result(self) -> tuple | None:
        with self._lock:
            r, self._result = self._result, None
        return r

    def stop(self) -> None:
        self._stop = True
        self._wake.set()

    def _run(self) -> None:
        while not self._stop:
            self._wake.wait(0.5)
            self._wake.clear()
            with self._lock:
                job, self._job = self._job, None
                self._busy = job is not None
            if job is None:
                continue
            seq, frame, scale = job
            try:
                best, all_pigs, source = detect_best_pig(frame, scale)
                err = None
            except Exception:  # noqa: BLE001 — blad sieci nie moze ubic watku
                best, all_pigs, source, err = None, [], "blad", traceback.format_exc()
            with self._lock:
                self._result = (seq, best, all_pigs, source, err)
                self._busy = False


class WeighingSession:
    """Maszyna stanow sekwencji wazenia — wspolna dla kamery i wideo."""

    def __init__(self, fx: float | None) -> None:
        self.cal = load_calibration()
        self.coeffs = load_coeff()
        # fx z kamery (przy RGB_W x RGB_H) — skala z height/fx
        self.fx = fx
        self.can_recalibrate = fx is not None
        if fx is not None:
            self.scale = float(self.cal["height_cm"]) / fx
        else:
            # Tryb wideo — skala przeliczana do szerokosci klatki w update()
            self.scale = scale_for_width(self.cal, RGB_W)

        self.smoother = WeightSmoother(window=30, sigma=2.0)
        self.worker = DetectionWorker()
        self.seq = 0                          # numer sekwencji — stare wyniki watku sa odrzucane
        self.overlay: tuple | None = None     # (best, all_pigs) ostatniej detekcji do rysowania
        self.state = STATE_IDLE
        self.state_started = 0.0
        self.session_weights: list[float] = []
        self.floor_samples: list[float] = []
        self.result: dict | None = None
        self.calib_msg = ""
        self.last_print = 0.0
        self._last_error_log = 0.0
        self._ui_remaining = 0.0
        self.live_weight_kg: float | None = None
        # Wysokosc kamery nad podloga (z glebi) — aktualizowana caly czas
        self.live_height_cm: float | None = (
            float(self.cal["height_cm"]) if not self.can_recalibrate else None
        )

    def start(self) -> None:
        self.seq += 1
        self.overlay = None
        self.smoother.clear()
        self.session_weights = []
        self.floor_samples = []
        self.result = None
        self.live_weight_kg = None
        self.coeffs = load_coeff()  # swieze wspolczynniki (weight_coeff.json mogl byc edytowany)
        self.state = STATE_CALIBRATING
        self.state_started = time.time()
        print(">>> Start sekwencji: kalibracja skali...")

    def cancel(self) -> None:
        """Przerwanie (wlacznik -> O): powrot do spoczynku bez wyniku."""
        if self.state in (STATE_CALIBRATING, STATE_MEASURING):
            print(">>> Wazenie przerwane")
        self.seq += 1
        self.overlay = None
        self.smoother.clear()
        self.session_weights = []
        self.floor_samples = []
        self.result = None
        self.live_weight_kg = None
        self.state = STATE_IDLE

    def _finish_calibration(self) -> None:
        if not self.can_recalibrate:
            self.calib_msg = f"tryb wideo — zapisana skala ({self.cal['height_cm']}cm)"
            print(f">>> Kalibracja: {self.calib_msg}")
            return
        if not self.floor_samples:
            self.calib_msg = f"brak glebi — stara skala ({self.cal['height_cm']}cm)"
            print(f">>> Kalibracja: {self.calib_msg}")
            return

        new_height = float(np.median(self.floor_samples))
        old_height = float(self.cal["height_cm"])

        if not (MIN_FLOOR_CM < new_height < MAX_FLOOR_CM):
            self.calib_msg = f"pomiar {new_height:.0f}cm poza zakresem — stara skala"
            print(f">>> Kalibracja: {self.calib_msg}")
            return
        if abs(new_height - old_height) / old_height > MAX_HEIGHT_DEVIATION:
            self.calib_msg = f"pomiar {new_height:.0f}cm odbiega >25% od {old_height:.0f}cm — stara skala"
            print(f">>> Kalibracja: {self.calib_msg} (jesli kamera zostala przeniesiona, uruchom kalibracja.py)")
            return

        self.scale = new_height / self.fx
        self.cal.update({
            "height_cm": round(new_height, 1),
            # fx i skala zapisane dla RGB_W — inne rozdzielczosci: scale_for_width()
            "fx_px": round(self.fx, 2),
            "ref_width_px": RGB_W,
            "scale_cm_per_px": round(self.scale, 6),
            "px_per_cm": round(1.0 / self.scale, 2),
            "fov_width_cm": round(RGB_W * self.scale, 1),
            "fov_height_cm": round(RGB_H * self.scale, 1),
        })
        save_calibration(self.cal)
        self.calib_msg = f"podloga {new_height:.1f}cm, skala {self.scale:.6f} cm/px"
        print(f">>> Kalibracja OK: {self.calib_msg} ({len(self.floor_samples)} probek)")

    def update(self, frame: np.ndarray, depth_frame: np.ndarray | None = None) -> None:
        """Przetwarza jedna klatke: przejscia stanow, detekcja, rysowanie na frame."""
        now = time.time()
        elapsed = now - self.state_started

        if not self.can_recalibrate:
            self.scale = scale_for_width(self.cal, frame.shape[1])

        # Wysokosc nad podloga — zawsze gdy jest glebia (takze przed wazeniem)
        if depth_frame is not None:
            floor_cm = estimate_floor_cm(depth_frame)
            if floor_cm is not None:
                self.live_height_cm = floor_cm
                if self.state == STATE_CALIBRATING:
                    self.floor_samples.append(floor_cm)

        # Przejscia stanow
        if self.state == STATE_CALIBRATING and elapsed >= CALIBRATE_DURATION_S:
            self._finish_calibration()
            self.state = STATE_MEASURING
            self.state_started = now
            elapsed = 0.0
            print(">>> Wazenie...")
        elif self.state == STATE_MEASURING and elapsed >= MEASURE_DURATION_S and (
            len(self.session_weights) >= MIN_MEASUREMENTS or elapsed >= MEASURE_MAX_S
        ):
            self.result = summarize_weights(self.session_weights)
            self.state = STATE_RESULT
            if self.result is None:
                print(">>> Koniec wazenia: brak pomiarow (nie wykryto swini)\n")
            else:
                r = self.result
                print("\n" + "=" * 50)
                print(f"Wynik wazenia ({r['n']} pomiarow):")
                print(f"  Srednia:  {r['mean']:.1f} kg")
                print(f"  Mediana:  {r['median']:.1f} kg")
                print(f"  Min/Max:  {r['min']:.1f} / {r['max']:.1f} kg")
                print(f"  Std:      {r['std']:.1f} kg")
                print(f"  Skala:    {self.calib_msg}")
                print("=" * 50)
                print("Nacisnij S / spust aby zwazyc ponownie.\n")

        # Pozostaly czas fazy — do panelu na dole ekranu
        if self.state == STATE_CALIBRATING:
            self._ui_remaining = max(0.0, CALIBRATE_DURATION_S - elapsed)
        elif self.state == STATE_MEASURING:
            self._ui_remaining = max(0.0, MEASURE_DURATION_S - elapsed)
        else:
            self._ui_remaining = 0.0

        # Siec liczy tylko w fazie pomiaru, w osobnym watku (kalibracja = sama glebia)
        if self.state == STATE_MEASURING:
            self.worker.submit(self.seq, frame, self.scale)
        r = self.worker.take_result()
        if r is not None and r[0] == self.seq and self.state == STATE_MEASURING:
            self._handle_detection(r, now)

        # Ostatnia detekcja na biezacym podgladzie (kontur moze byc o klatke-dwie starszy)
        if self.overlay is not None and self.state in (STATE_MEASURING, STATE_RESULT):
            best, all_pigs = self.overlay
            for m in all_pigs:
                color = (0, 255, 0) if m is best else (0, 200, 255)
                thickness = 3 if m is best else 1
                cv2.drawContours(frame, [m["contour"]], -1, color, thickness)
            if best is not None:
                cv2.line(frame, best["axis_p1"], best["axis_p2"], (0, 0, 255), 2)
                cv2.line(frame, best["width_p1"], best["width_p2"], (255, 0, 0), 2)

        if self.state == STATE_RESULT and self.result is not None:
            # mediana — odporna na pojedyncze klatki z ucieta / sklejona swinia
            self.live_weight_kg = float(self.result["median"])

    def _handle_detection(self, r: tuple, now: float) -> None:
        """Wynik z watku detekcji: wygladzanie, lista wynikow sesji, log."""
        _, best, all_pigs, source, err = r
        if err is not None:
            if now - self._last_error_log >= ERROR_LOG_INTERVAL_S:
                print(f"\n!!! BLAD (detekcja) {time.strftime('%Y-%m-%dT%H:%M:%S')}\n{err}", flush=True)
                self._last_error_log = now
            return
        self.overlay = (best, all_pigs)
        if best is None:
            return
        raw_kg = estimate_weight(best, self.coeffs)
        smooth_kg = self.smoother.add(raw_kg)
        self.live_weight_kg = smooth_kg
        self.session_weights.append(smooth_kg)
        if now - self.last_print >= 1.0:
            print(f"Waga: {smooth_kg:.1f} kg | L={best['length_cm']}cm W={best['width_cm']}cm A={best['area_cm2']}cm2 | swinie={len(all_pigs)} [{source}]")
            self.last_print = now

    def safe_update(self, frame: np.ndarray, depth_frame: np.ndarray | None = None) -> np.ndarray:
        """update() + ekran; wyjatek przerywa wazenie zamiast ubijac program."""
        raw = frame.copy()
        try:
            self.update(frame, depth_frame)
            return self.compose_screen(frame)
        except Exception:  # noqa: BLE001 — pojedyncza klatka nie moze ubic live.py
            now = time.time()
            if now - self._last_error_log >= ERROR_LOG_INTERVAL_S:
                log_exception("klatka")
                self._last_error_log = now
            self.cancel()
            self.state = STATE_RESULT  # pasek: "brak pomiaru"
            return self.compose_screen(raw)

    def compose_screen(self, frame: np.ndarray) -> np.ndarray:
        """Kamera 90° + waski pasek wysokosc/waga → 600x1024."""
        screen = compose_portrait(
            frame,
            self.state,
            height_cm=self.live_height_cm,
            weight_kg=self.live_weight_kg,
            remaining_s=self._ui_remaining,
            result=self.result,
        )
        return frame_for_monitor(screen)


def wait_for_oak(
    dai,
    timeout_s: float = 180.0,
    interval_s: float = 3.0,
    on_wait=None,
) -> None:
    """Czeka az DepthAI zobaczy kamere OAK-D (po boocie USB bywa pozno)."""
    deadline = time.monotonic() + timeout_s
    attempt = 0
    while True:
        attempt += 1
        try:
            devices = dai.Device.getAllAvailableDevices()
        except Exception as e:  # noqa: BLE001
            devices = []
            print(f">>> OAK-D: blad listy urzadzen ({type(e).__name__}: {e})")
        if devices:
            info = ", ".join(str(getattr(d, "name", d)) for d in devices)
            print(f">>> OAK-D: gotowa ({len(devices)}): {info}")
            if on_wait is not None:
                on_wait("Kamera znaleziona")
            return
        left = deadline - time.monotonic()
        if left <= 0:
            raise RuntimeError(
                "No available devices — OAK-D niewidoczna dla DepthAI. "
                "Jesli lsusb pokazuje 03e7/Movidius: uruchom ./check/install_oak_udev.sh "
                "i odlacz/podlacz USB. Inaczej sprawdz kabel/zasilanie."
            )
        msg = f"Oczekuje na kamere ({attempt})"
        print(f">>> OAK-D: brak kamery, proba {attempt}, czekam {interval_s:.0f}s (pozostalo ~{left:.0f}s)")
        if on_wait is not None:
            on_wait(msg)
        time.sleep(interval_s)


def run_camera() -> bool:
    """Zrodlo: kamera OAK-D S2 (RGB + maly strumien glebi do kalibracji skali)."""
    import depthai as dai

    print(">>> Start — monitor 7\" (OpenCV), bez ILI9341")
    wait_for_oak(dai, on_wait=lambda step: print(f">>> {step}"))

    try:
        pipeline = dai.Pipeline()
    except RuntimeError as e:
        if "No available devices" in str(e) or "device" in str(e).lower():
            raise RuntimeError(
                f"{e}\n"
                "Hint: lsusb | grep 03e7  — jesli Movidius widoczny, brakuje udev:\n"
                "  ./check/install_oak_udev.sh   # potem odlacz/podlacz OAK-D"
            ) from e
        raise

    cam_rgb = pipeline.create(dai.node.Camera)
    cam_rgb.build(dai.CameraBoardSocket.CAM_A)
    video_out = cam_rgb.requestOutput((RGB_W, RGB_H), type=dai.ImgFrame.Type.BGR888p)
    video_queue = video_out.createOutputQueue(maxSize=2, blocking=False)

    stereo = pipeline.create(dai.node.StereoDepth)
    stereo.build(autoCreateCameras=True, presetMode=dai.node.StereoDepth.PresetMode.ACCURACY)
    stereo.setDepthAlign(dai.CameraBoardSocket.CAM_A)
    stereo.setOutputSize(DEPTH_W, DEPTH_H)
    depth_queue = stereo.depth.createOutputQueue(maxSize=1, blocking=False)

    pipeline.start()

    # Ogniskowa fx z fabrycznej kalibracji kamery — stala, czytana raz
    device = pipeline.getDefaultDevice()
    fx = float(device.readCalibration().getCameraIntrinsics(dai.CameraBoardSocket.CAM_A, RGB_W, RGB_H)[0][0])

    session = WeighingSession(fx=fx)
    setup_monitor_window()
    take_signals()  # spust nacisniety podczas startu nie uruchamia wazenia z opoznieniem

    print(f"Zrodlo: kamera OAK-D S2 | podloga={session.cal['height_cm']}cm, skala={session.scale:.6f} cm/px | fx={fx:.1f}px | metoda={session.coeffs['method']}")
    print(f"Czas pomiaru: {MEASURE_DURATION_S:.0f} s (+ {CALIBRATE_DURATION_S:.0f} s kalibracji skali)")
    print("Uruchomiono kamere [YOLO-seg]. S / spust — start wazenia, Q — wyjscie\n")

    try:
        with pipeline:
            while pipeline.isRunning():
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    return True
                sig_start, sig_cancel = take_signals()
                if sig_cancel:
                    session.cancel()
                if key == ord("s") or sig_start:
                    session.start()

                video_in = video_queue.tryGet()
                if video_in is None:
                    continue
                frame = video_in.getCvFrame()

                depth_frame = None
                depth_in = depth_queue.tryGet()
                if depth_in is not None:
                    depth_frame = depth_in.getFrame()

                cv2.imshow(WINDOW, session.safe_update(frame, depth_frame))
        print(">>> Pipeline OAK-D zatrzymany")
        return False
    finally:
        session.worker.stop()
        cv2.destroyAllWindows()


def run_video(path: str) -> bool:
    """Zrodlo: plik wideo (tylko RGB). Do testow bez kamery — glebia niedostepna."""
    video_path = Path(path)
    if not video_path.is_absolute():
        video_path = SCRIPT_DIR / video_path
    if not video_path.is_file():
        print(f"BLAD: brak pliku wideo {video_path}", file=sys.stderr)
        return True

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"BLAD: nie mozna otworzyc {video_path}", file=sys.stderr)
        return True

    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    delay = max(1, int(1000 / fps))

    session = WeighingSession(fx=None)  # brak glebi -> zapisana skala
    setup_monitor_window()
    take_signals()
    print(f"Zrodlo: wideo {video_path.name} ({total} klatek, {fps:.0f} FPS) | skala={session.scale:.6f} cm/px | metoda={session.coeffs['method']}")
    print(f"Czas pomiaru: {MEASURE_DURATION_S:.0f} s (+ {CALIBRATE_DURATION_S:.0f} s stabilizacji)")
    print("Wideo zapetla sie. S / spust — start wazenia, Q — wyjscie\n")

    try:
        while True:
            key = cv2.waitKey(delay) & 0xFF
            if key == ord("q"):
                return True
            sig_start, sig_cancel = take_signals()
            if sig_cancel:
                session.cancel()
            if key == ord("s") or sig_start:
                session.start()

            ret, frame = cap.read()
            if not ret:  # koniec pliku -> zapetl
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            cv2.imshow(WINDOW, session.safe_update(frame, depth_frame=None))
    finally:
        session.worker.stop()
        cap.release()
        cv2.destroyAllWindows()


def show_error_screen(msg: str, seconds: float) -> bool:
    """Komunikat bledu na monitorze przez `seconds`; True gdy Q (wyjscie)."""
    try:
        setup_monitor_window()
        img = np.zeros((SCREEN_H, SCREEN_W, 3), dtype=np.uint8)
        msg = " ".join(msg.split())  # bez nowych linii (putText)
        lines = ["BLAD", msg[:40], msg[40:80], ""]
        deadline = time.monotonic() + seconds
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return False
            canvas = img.copy()
            lines[3] = f"restart za {left:.0f} s"
            for i, txt in enumerate(lines):
                color = (70, 70, 255) if i == 0 else (220, 220, 220)
                cv2.putText(canvas, txt, (24, 420 + i * 50), cv2.FONT_HERSHEY_SIMPLEX,
                            1.2 if i == 0 else 0.7, color, 2, cv2.LINE_AA)
            cv2.imshow(WINDOW, frame_for_monitor(canvas))
            if cv2.waitKey(100) & 0xFF == ord("q"):
                return True
    except Exception:  # noqa: BLE001 — brak ekranu: tylko czekamy
        log_exception("ekran bledu")
        time.sleep(seconds)
        return False


def show_message_screen(lines: list[str]) -> None:
    """Pojedynczy ekran z komunikatem (np. ladowanie modelu)."""
    try:
        setup_monitor_window()
        canvas = np.zeros((SCREEN_H, SCREEN_W, 3), dtype=np.uint8)
        for i, txt in enumerate(lines):
            cv2.putText(canvas, txt, (24, 460 + i * 50), cv2.FONT_HERSHEY_SIMPLEX,
                        1.0 if i == 0 else 0.7, (220, 220, 220), 2, cv2.LINE_AA)
        cv2.imshow(WINDOW, frame_for_monitor(canvas))
        cv2.waitKey(1)
    except Exception:  # noqa: BLE001 — brak ekranu nie blokuje startu
        log_exception("ekran komunikatu")


def warmup_model() -> None:
    """
    Ladowanie sieci i pierwsza inferencja przy starcie programu.
    Bez tego pierwsze nacisniecie spustu zamrazalo ekran na kilka-kilkanascie
    sekund (import ultralytics + model + inicjalizacja), co zjadalo cala
    kalibracje i pomiar.
    """
    show_message_screen(["Ladowanie modelu...", "chwila, tylko przy starcie"])
    try:
        try:
            import torch
            # jeden rdzen zostaje dla petli kamery i ekranu
            torch.set_num_threads(max(1, (os.cpu_count() or 4) - 1))
        except ImportError:
            pass
        dt = detector.warmup()
        print(f">>> Model gotowy ({dt:.1f} s)", flush=True)
    except Exception:  # noqa: BLE001 — brak modelu: program dziala, blad wyjdzie przy pomiarze
        log_exception("ladowanie modelu")


def main() -> None:
    """Uruchamia zrodlo obrazu; po bledzie pokazuje komunikat i startuje od nowa."""
    warmup_model()
    restarts = 0
    while True:
        try:
            quit_requested = run_video(sys.argv[1]) if len(sys.argv) > 1 else run_camera()
            if quit_requested:
                return
            msg = "zrodlo obrazu zatrzymane"
        except KeyboardInterrupt:
            return
        except Exception as e:  # noqa: BLE001 — zamiast wyjscia: restart w procesie
            log_exception("zrodlo obrazu")
            msg = f"{type(e).__name__}: {e}"
        restarts += 1
        print(f">>> Restart #{restarts} za {RETRY_DELAY_S:.0f} s ({msg})", flush=True)
        if show_error_screen(msg, RETRY_DELAY_S):
            return


if __name__ == "__main__":
    main()
