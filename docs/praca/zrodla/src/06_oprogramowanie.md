# Oprogramowanie

## Wybór języka i bibliotek

Całe oprogramowanie napisałem w języku Python 3. Python nie jest najszybszym językiem, ale w tym projekcie prawie cały czas obliczeń zajmują biblioteki napisane w C i C++ (OpenCV, NumPy, PyTorch), a Python tylko „skleja” je ze sobą. Za to pisanie i testowanie kodu jest w nim bardzo wygodne, a wszystkie potrzebne biblioteki są dostępne zarówno na komputerze, jak i na Raspberry Pi.

@tab Najważniejsze biblioteki użyte w projekcie
| Biblioteka | Zastosowanie |
|---|---|
| depthai [16] | obsługa kamery OAK-D S2: obraz, głębia, odczyt kalibracji |
| ultralytics [8] | trening i uruchamianie sieci YOLOv8n-seg |
| OpenCV (cv2) [14] | przetwarzanie obrazu, kontury, rysowanie, okno na ekranie |
| NumPy | obliczenia na macierzach, PCA, statystyki |
| gpiozero [18], lgpio | odczyt przycisków z pinów GPIO |
| wlr-randr, rfkill | wyłączanie ekranu i łączności w trybie uśpienia |

Zależności programu głównego są wypisane w pliku `requirements.txt` i instalowane do środowiska wirtualnego `.venv`. Skrypt obsługi przycisków korzysta z systemowego interpretera Pythona i pakietów instalowanych menedżerem `apt`, bo biblioteka `lgpio` dla Raspberry Pi 5 jest dostarczana w ten sposób.

## Struktura projektu

Kod jest podzielony na kilka plików, z których każdy ma jedno zadanie.

@tab Pliki projektu
| Plik | Zawartość |
|---|---|
| live.py | program główny: pętla kamery, maszyna stanów ważenia, obsługa sygnałów, okno na ekranie |
| detector.py | algorytm: segmentacja YOLO i Otsu, pomiar PCA, wzór na masę, wygładzanie |
| display.py | rysowanie interfejsu 600×1024 na ekranie |
| przyciski.py | odczyt spustu i włącznika, usypianie i budzenie urządzenia |
| kalibracja.py | jednorazowa kalibracja wysokości kamery |
| start_live.sh | uruchamianie programu po starcie systemu, aktualizacja kodu, restart po awarii |
| install_autostart.sh, install_przyciski.sh | instalacja autostartu i usługi przycisków |
| calibration.json | wysokość kamery i skala dla danego urządzenia |
| weight_coeff.json | współczynniki wzoru na masę |
| training/ | skrypty do wycinania klatek z nagrań i treningu sieci |
| check/ | programy testowe: przyciski, ekran, algorytm na nagraniu |

Takie rozdzielenie ma praktyczne zalety. Plik `detector.py` nie wie nic o kamerze ani o ekranie, więc ten sam algorytm można uruchomić na nagraniu z dysku w programie testowym `check/test.py`. Z kolei `przyciski.py` nie wie nic o algorytmie i tylko wysyła do programu głównego sygnał „zacznij ważenie”.

@fig architecture.png | Architektura oprogramowania – moduły i przepływ danych | full

## Program główny – live.py

Program główny może pracować w dwóch trybach:

- `python live.py` – obraz z kamery OAK-D S2,
- `python live.py nagranie.mp4` – obraz z pliku wideo (do testów bez kamery).

W trybie kamery program najpierw czeka, aż kamera pojawi się na liście urządzeń. Po włączeniu zasilania system Linux potrzebuje kilku sekund, żeby wykryć urządzenia USB, więc program sprawdza listę co 3 sekundy przez maksymalnie 3 minuty. Następnie buduje tzw. potok (*pipeline*) DepthAI. Jest to opis tego, co ma się dziać w samej kamerze: z której matrycy brać obraz, w jakiej rozdzielczości, jak liczyć głębię i dokąd wysyłać wyniki.

@code python | Budowa potoku kamery OAK-D S2 w live.py
pipeline = dai.Pipeline()
cam_rgb = pipeline.create(dai.node.Camera)
cam_rgb.build(dai.CameraBoardSocket.CAM_A)
video_out = cam_rgb.requestOutput((1280, 720), type=dai.ImgFrame.Type.BGR888p)
video_queue = video_out.createOutputQueue(maxSize=2, blocking=False)

stereo = pipeline.create(dai.node.StereoDepth)
stereo.build(autoCreateCameras=True,
             presetMode=dai.node.StereoDepth.PresetMode.ACCURACY)
stereo.setDepthAlign(dai.CameraBoardSocket.CAM_A)
stereo.setOutputSize(640, 400)
depth_queue = stereo.depth.createOutputQueue(maxSize=1, blocking=False)
@end

Kolejki mają ustawione `blocking=False` i małą pojemność. Oznacza to, że jeśli program nie nadąża z odbieraniem klatek, stare klatki są wyrzucane, a program zawsze dostaje najświeższą. Przy pomiarze masy nie ma sensu przetwarzać klatek sprzed sekundy.

Po zbudowaniu potoku program odczytuje z pamięci kamery ogniskową *fx* dla rozdzielczości 1280×720. Ta wartość jest stała dla danej kamery i potrzebna do wyliczenia skali (rozdział 7).

Główna pętla programu w każdym obiegu:

1. sprawdza, czy naciśnięto klawisz (S – start, Q – wyjście) albo czy przyszedł sygnał od przycisków,
2. pobiera najnowszą klatkę obrazu i, jeśli jest, najnowszą mapę głębi,
3. przekazuje je do obiektu `WeighingSession`, który decyduje, co z nimi zrobić,
4. składa obraz ekranu i wyświetla go w oknie na pełnym ekranie.

## Maszyna stanów ważenia

Logika pomiaru jest zapisana jako maszyna stanów w klasie `WeighingSession`. Takie podejście ułatwia zrozumienie programu, bo w każdej chwili wiadomo, w jakim stanie jest urządzenie i co może się wydarzyć dalej.

@fig states.png | Maszyna stanów sekwencji ważenia | wide

@tab Stany sekwencji ważenia
| Stan | Co się dzieje | Przejście |
|---|---|---|
| IDLE | podgląd z kamery, ciągły pomiar wysokości nad podłogą, sieć nie pracuje | spust lub klawisz S → CALIBRATING |
| CALIBRATING | zbieranie próbek odległości do podłogi, detekcja świni już działa | po 1 s → MEASURING |
| MEASURING | detekcja w każdej klatce, każda wygładzona masa trafia na listę | po 3 s → RESULT |
| RESULT | na ekranie średnia z listy, w dzienniku pełne statystyki | spust lub S → CALIBRATING |

W stanie IDLE sieć neuronowa nie jest uruchamiana. To ważne, bo dzięki temu procesor jest prawie nieobciążony, kiedy urządzenie czeka na pomiar, a podgląd z kamery jest płynny. Sieć pracuje tylko przez cztery sekundy po naciśnięciu spustu.

Z każdego stanu można wrócić do IDLE sygnałem przerwania, który wysyła skrypt przycisków po przełączeniu włącznika w pozycję O. Trwające ważenie jest wtedy przerywane bez wyniku.

Czasy faz (1 s kalibracji i 3 s pomiaru) są zapisane jako stałe na początku pliku, więc łatwo je zmienić. Trzy sekundy to kompromis: dłuższy pomiar daje więcej próbek i stabilniejszy wynik, ale świnia ma więcej czasu, żeby się ruszyć, a operator musi dłużej trzymać urządzenie nieruchomo.

Po zakończeniu pomiaru program wypisuje do dziennika podsumowanie w poniższym formacie:

@code text | Format podsumowania pomiaru w dzienniku programu (wartości przykładowe)
==================================================
Wynik wazenia (7 pomiarow):
  Srednia:  98.2 kg
  Mediana:  98.0 kg
  Min/Max:  96.9 / 99.6 kg
  Std:      0.9 kg
  Skala:    podloga 114.2cm, skala 0.117775 cm/px
==================================================
@end

## Interfejs na ekranie – display.py

Interfejs jest celowo bardzo prosty. Operator pracuje w chlewni, często w rękawicach, i nie ma czasu czytać drobnego tekstu. Ekran ma dwie części:

- górną, zajmującą prawie cały ekran, z podglądem z kamery obróconym o 90°, żeby pasował do pionowo zamontowanego monitora; na podglądzie rysowany jest zielony obrys ważonej świni, czerwona oś długości i niebieska oś szerokości,
- dolny pasek o wysokości 110 pikseli z dwiema dużymi liczbami: po lewej wysokością kamery nad podłogą, po prawej masą świni.

Na środku paska pojawia się krótki opis fazy: „kalibr. 1s”, „pomiar 2s” albo „brak pomiaru”, gdy w czasie pomiaru nie udało się wykryć świni. Podgląd z kamery jest skalowany tak, żeby był widoczny cały kadr, bez ucinania brzegów. Dzięki temu operator widzi, czy cała świnia mieści się w kadrze.

@fig ui_states.png | Ekran urządzenia w trzech stanach: a) oczekiwanie, b) trwający pomiar, c) wynik | full

## Obsługa przycisków – przyciski.py

Przyciski obsługuje osobny program `przyciski.py`, uruchamiany jako usługa systemowa użytkownika. Rozdzielenie obsługi przycisków od programu głównego wynikało z kilku powodów:

- program główny bywa restartowany (na przykład po awarii kamery), a przyciski, zwłaszcza włącznik usypiania, muszą działać cały czas,
- piny GPIO może w danej chwili używać tylko jeden proces; gdy obsługiwał je program główny, każdy jego restart groził błędem „GPIO busy”,
- usypianie urządzenia wymaga uprawnień administratora (wyłączanie Wi-Fi, zmiana trybu procesora), których program główny nie potrzebuje.

Do odczytu pinów używam biblioteki gpiozero [18]. Przycisk definiuje się jedną linijką, a biblioteka sama obsługuje rezystor podciągający i drgania styków (*debouncing*), czyli zjawisko, w którym mechaniczny styk przy zamykaniu kilka razy „odbija” i daje serię krótkich impulsów.

@code python | Definicja przycisków i ich reakcji w przyciski.py
wlacznik = Button(PIN_WLACZNIK, pull_up=True, bounce_time=0.1)
spust = Button(PIN_SPUST, pull_up=True, bounce_time=0.05)

wlacznik.when_pressed = bezpiecznie(obudz)    # styk zwarty   = pozycja I
wlacznik.when_released = bezpiecznie(usyp)    # styk rozwarty = pozycja O
spust.when_pressed = bezpiecznie(pomiar)
@end

Funkcja `bezpiecznie` opakowuje każdą reakcję tak, żeby ewentualny błąd został zapisany w dzienniku, ale nie zablokował obsługi kolejnych naciśnięć.

### Komunikacja z programem głównym

Najprostszym sposobem, żeby jeden program „szturchnął” drugi w systemie Linux, są sygnały [21]. Sygnał to krótka wiadomość od systemu do procesu, bez żadnych danych – tylko numer. Do celów użytkownika przewidziano dwa sygnały: `SIGUSR1` i `SIGUSR2`. W projekcie przyjąłem, że:

- `SIGUSR1` oznacza „zacznij ważenie” (tak jak klawisz S),
- `SIGUSR2` oznacza „przerwij ważenie i wróć do oczekiwania”.

Skrypt przycisków szuka procesu programu głównego, przeglądając katalog `/proc`, w którym system Linux udostępnia informacje o wszystkich działających procesach, i wysyła sygnał funkcją `os.kill`. Program główny ustawia obsługę sygnałów na samym początku, jeszcze przed załadowaniem dużych bibliotek. To ważne, bo domyślną reakcją procesu na `SIGUSR1` jest jego zakończenie. Gdyby operator nacisnął spust w trakcie uruchamiania programu, ten by się wyłączył.

@code python | Obsługa sygnałów w live.py
_signal_start = False
_signal_cancel = False

def _on_sigusr1(_signum, _frame):
    global _signal_start
    _signal_start = True

def _on_sigusr2(_signum, _frame):
    global _signal_cancel
    _signal_cancel = True

signal.signal(signal.SIGUSR1, _on_sigusr1)
signal.signal(signal.SIGUSR2, _on_sigusr2)
@end

Funkcje obsługi sygnałów tylko ustawiają flagi. Właściwa reakcja dzieje się w pętli głównej, która w każdym obiegu sprawdza i zeruje flagi. Takie podejście jest bezpieczne, bo obsługa sygnału może przerwać program w dowolnym miejscu, więc nie powinna robić niczego skomplikowanego.

### Usypianie urządzenia

Po przełączeniu włącznika w pozycję O skrypt:

1. wysyła do programu głównego sygnał przerwania ważenia,
2. wyłącza ekran poleceniem `wlr-randr --output <wyjście> --off`,
3. blokuje Wi-Fi i Bluetooth poleceniem `rfkill block`,
4. przełącza regulator taktowania procesora (*governor*) w tryb `powersave`.

Po powrocie do pozycji I wszystkie te kroki są cofane w odwrotnej kolejności. Nazwa wyjścia ekranu (na przykład `HDMI-A-2`) jest wykrywana automatycznie. Jeżeli urządzenie startuje z włącznikiem w pozycji O, a pulpit graficzny jeszcze się nie uruchomił, gaszenie ekranu jest ponawiane co 5 sekund przez maksymalnie dwie minuty.

## Uruchamianie po starcie systemu

Urządzenie nie ma klawiatury, więc oprogramowanie musi uruchamiać się samo. Odpowiada za to skrypt `start_live.sh`, wywoływany przez mechanizm autostartu pulpitu (plik `.desktop` w katalogu `~/.config/autostart`). Uruchamianie z pulpitu, a nie jako usługa systemowa, ma tę zaletę, że program od razu ma dostęp do ekranu.

Skrypt wykonuje kolejno:

1. zakłada blokadę pliku (`flock`), żeby nigdy nie działały dwie kopie programu naraz – dwie kopie walczyłyby o kamerę,
2. przekierowuje wszystkie komunikaty do pliku `live_autostart.log`,
3. czeka do minuty na dostęp do internetu i wykonuje `git pull`, czyli pobiera najnowszą wersję kodu z repozytorium; brak sieci nie blokuje startu,
4. wybiera interpreter Pythona ze środowiska wirtualnego,
5. tuż po starcie systemu czeka 20 sekund na ekran i USB,
6. w pętli: czeka, aż kamera pojawi się na liście urządzeń USB, uruchamia `live.py`, a gdy ten zakończy się błędem – czeka 5 sekund i uruchamia go ponownie.

Pętla restartu okazała się kluczowa dla niezawodności. Opisuję to dokładniej w rozdziale 11.

## Odporność na błędy

Urządzenie pracuje w trudnych warunkach i bez nadzoru informatyka, więc założyłem, że błędy będą się zdarzać, i zaplanowałem, co ma się wtedy dziać. Zastosowałem trzy poziomy zabezpieczeń:

1. **Błąd w pojedynczej klatce** (na przykład wyjątek w bibliotece podczas segmentacji) jest łapany w metodzie `safe_update`. Trwające ważenie zostaje przerwane, na ekranie pojawia się „brak pomiaru”, a program działa dalej. Szczegóły błędu trafiają do dziennika, najwyżej raz na 10 sekund, żeby dziennik nie urósł.
2. **Błąd kamery** (odłączenie, zatrzymanie potoku) jest łapany w funkcji `main`. Program pokazuje na ekranie komunikat „BLAD … restart za 5 s” i po 5 sekundach uruchamia kamerę od nowa w tym samym procesie.
3. **Nagłe zakończenie procesu** (na przykład błąd segmentacji pamięci w bibliotece napisanej w C++, którego Python nie potrafi przechwycić) obsługuje pętla w `start_live.sh`, która uruchamia program od nowa.

## Pliki konfiguracyjne

Dane, które zależą od konkretnego egzemplarza urządzenia albo od kalibracji, są trzymane w plikach JSON, a nie w kodzie.

@code json | Plik calibration.json
{
  "height_cm": 114.2,
  "fx_px": 969.6,
  "ref_width_px": 1280,
  "scale_cm_per_px": 0.117723,
  "px_per_cm": 8.49,
  "fov_width_cm": 150.7,
  "fov_height_cm": 84.8
}
@end

@code json | Plik weight_coeff.json
{
  "coeff_volume": 0.0003168,
  "coeff_area": 0.02173165,
  "method": "area"
}
@end

Plik `calibration.json` jest różny dla każdego urządzenia i program sam go aktualizuje, więc nie jest przechowywany w repozytorium kodu. W repozytorium jest tylko plik `calibration.example.json` z wartościami początkowymi, używany wtedy, gdy lokalnego pliku jeszcze nie ma. Wcześniej oba pliki były w repozytorium i lokalne zmiany kalibracji blokowały pobieranie nowej wersji kodu.

## Praca bez kamery

Do testów i rozwijania algorytmu nie potrzebuję urządzenia. Program główny można uruchomić z nagraniem wideo, a w katalogu `check/` są dodatkowe programy:

- `test.py` – przetwarza nagranie klatka po klatce, rysuje wyniki i na końcu podaje statystyki masy; jeśli obok nagrania jest plik ze znaną masą, liczy też błąd,
- `hello_screen.py` – pokazuje interfejs na ekranie z udawanym obrazem z kamery,
- `hello_przyciski.py` – wypisuje stan przycisków, bez usypiania urządzenia.

Większość pracy nad algorytmem wykonałem na zwykłym komputerze, na nagraniach z kamery OAK-D S2, a na Raspberry Pi sprawdzałem już tylko gotowe zmiany.
