# PigWeight — dokumentacja techniczna (skrót)

**Bezdotykowe szacowanie masy świń** — przenośne urządzenie na Raspberry Pi 5 z kamerą stereo i siecią neuronową.

---

## 1. Cel

Zamiast wprowadzać zwierzę na wagę mechaniczną, kamera skierowana z góry na kojec/korytarz wykonuje pomiar w kilka sekund. Operator naciska spust → urządzenie kalibruje skalę, wykrywa świnię, mierzy jej wymiary i podaje **masę w kg** na ekranie.

---

## 2. Sprzęt

| Element | Rola |
|---|---|
| **Raspberry Pi 5** | Obliczenia lokalne (YOLO, pomiar, UI) |
| **Luxonis OAK-D S2** | RGB 1280×720 + mapa głębi 640×400 (stereo) |
| **Monitor 7″ 1024×600** (pionowo) | Podgląd + wynik (UI 600×1024) |
| **Spust (GPIO)** | Start ważenia |
| **Włącznik I/O** | Praca / uśpienie |
| **Akumulator Parkside X20 V** + przetwornica 5 V | Zasilanie przenośne |
| Obudowa **drukowana 3D** | „Drążek” z kamerą i rękojeścią |

Całość działa **offline** — bez chmury i bez stałego internetu.

---

## 3. Przepływ pomiaru

1. **Kalibracja skali (~1 s)** — z mapy głębi wyznaczana jest wysokość kamery nad podłogą (95. percentyl + mediana); skala: \(s = H / f\) [cm/px], gdzie \(f\) to ogniskowa z fabrycznej kalibracji kamery.
2. **Pomiar (~3 s)** — na kolejnych klatkach: segmentacja świni → wymiary → masa → wygładzanie.
3. **Wynik** — mediana / wygładzona średnia z wielu klatek (pojedyncza klatka jest niestabilna).

---

## 4. Algorytm (oprogramowanie)

**Język:** Python 3 · **OpenCV**, **NumPy**, **Ultralytics YOLOv8n-seg**, **DepthAI**.

| Krok | Metoda |
|---|---|
| Segmentacja | **YOLOv8n-seg** (trenowana na własnych maskach); fallback: progowanie **Otsu** |
| Wybór świni | Instancja najbliżej środka kadru (przy wielu zwierzętach) |
| Wymiary | Pole konturu + **PCA** → długość \(L\) i szerokość \(W\) [cm] |
| Masa | Domyślnie \(m = C_A \cdot A\) (pole rzutu); alternatywnie \(C_V \cdot L \cdot W^2\) |
| Stabilizacja | Mediana w oknie + odrzucanie outlierów (`WeightSmoother`) |

Główne pliki: `live.py` (pętla urządzenia), `detector.py` (algorytm), `display.py` (UI), `models/pig_seg_best.pt`.

---

## 5. Wyniki badań i testów

Testy na **5 nagraniach** świń o znanej masie z wagi (101–120 kg), **603 klatki** (co 3. klatka), ta sama ścieżka kodu co na urządzeniu.

| Nagranie | Masa z wagi | Szacunek | Błąd względny |
|---|---|---|---|
| N5 (#8) | 120,0 kg | 118,9 kg | **−0,9%** |
| N2 (#1) | 115,0 kg | 118,5 kg | **+3,0%** |
| N3 (#2) | 101,0 kg | 105,4 kg | **+4,3%** |
| N1 (#4) | 111,0 kg | 98,7 kg | −11,1% |
| N4 (#5) | 115,0 kg | 101,1 kg | −12,1% |

- **Średni błąd względny: ok. 6,3%** (7,0 kg).
- Dla **3 z 5** świń błąd **≤ ~4%**; najlepsze przypadki w granicach **ok. 1–3%**.
- Kalibracja krzyżowa (*leave-one-out*): średnio **ok. 8,1%** (bardziej uczciwa ocena dla „nowej” świni).
- Metoda **pola** wyraźnie lepsza od \(L\cdot W^2\) (średnio **6,3%** vs **16,3%**).
- Wykrycie YOLO: **~95%** klatek; Otsu jako zapas ~5%.
- Czas pełnego pomiaru na urządzeniu: **ok. 4 s** od naciśnięcia spustu.

**Główne ograniczenie:** widok z góry nie mierzy wysokości grzbietu — „smuklejsze” świnie o podobnym polu mogą mieć inną masę (stąd większe błędy N1/N4). Kierunek rozwoju: objętość z mapy głębi.

---

## 6. Iteracje projektu

1. **Podejście klasyczne** — Otsu + PCA; dobre dla jednej świni, zawodzi przy stykających się zwierzętach (~35% błąd).
2. **Podejście ML** — YOLOv8-seg (instancje) + ten sam pomiar PCA i wzór empiryczny.
3. **Urządzenie** — Pi 5, autostart, GPIO, monitor pionowy, zasilanie z akumulatora.

---

## 7. Wnioski

Urządzenie jest działającym prototypem: lokalne, przenośne, pomiar w kilka sekund. Dokładność rzędu **kilku procent** dla typowych świń z testu (najlepsze wyniki ~1–3%, średnio ~6%) jest porównywalna z literaturą metod opartych na polu rzutu i wystarczająca jako wsparcie hodowli; pełna waga mechaniczna nadal jest wzorcem. Kluczowe usprawnienie względem klasycznego progowania to **segmentacja instancji**, która rozdziela stykające się zwierzęta.
