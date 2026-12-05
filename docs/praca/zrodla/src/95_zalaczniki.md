# Załącznik A. Wybrane fragmenty kodu źródłowego

Poniżej zamieszczam najważniejsze fragmenty kodu źródłowego urządzenia. Pełny kod znajduje się w repozytorium projektu.

## A.1. Segmentacja, pomiar i masa – detector.py

@include detector.py 56 252 | Plik detector.py – segmentacja, pomiar PCA, wzór na masę i wygładzanie

## A.2. Pomiar odległości do podłogi i kalibracja przed pomiarem – live.py

@include live.py 170 185 | Funkcja estimate_floor_cm w live.py
@include live.py 254 290 | Metoda _finish_calibration klasy WeighingSession

## A.3. Odporność na błędy – live.py

@include live.py 366 380 | Metoda safe_update – błąd klatki nie kończy programu
@include live.py 549 600 | Ekran błędu i pętla ponownego uruchamiania źródła obrazu

## A.4. Obsługa przycisków – przyciski.py

@include przyciski.py 98 215 | Plik przyciski.py – wyszukiwanie procesu, usypianie, budzenie i obsługa spustu

## A.5. Uruchamianie z pętlą restartu – start_live.sh

@include start_live.sh 18 94 | Funkcja main w start_live.sh

# Załącznik B. Instrukcja uruchomienia urządzenia

## B.1. Instalacja oprogramowania

Instalację wykonuje się raz, na Raspberry Pi z systemem Raspberry Pi OS i pulpitem graficznym.

1. Sklonować repozytorium do katalogu `~/Desktop/pigweight`.
2. Utworzyć środowisko wirtualne i zainstalować zależności:

@code bash | Instalacja zależności
cd ~/Desktop/pigweight
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
@end

3. Skopiować plik modelu `pig_seg_best.pt` do katalogu `models/` (plik nie jest przechowywany w repozytorium).
4. Zainstalować reguły udev dla kamery OAK, a następnie odłączyć i podłączyć kamerę:

@code bash | Reguły udev dla kamery
./check/install_oak_udev.sh
@end

5. Zainstalować autostart programu i usługę przycisków, a następnie uruchomić system ponownie:

@code bash | Instalacja autostartu i przycisków
./install_autostart.sh
bash install_przyciski.sh
sudo reboot
@end

## B.2. Kalibracja

1. Skierować kamerę pionowo w dół na pustą podłogę, sprawdzić poziomicę.
2. Uruchomić `python kalibracja.py` i nacisnąć Enter.
3. W razie potrzeby wpisać nowy współczynnik masy do pliku `weight_coeff.json` (pole `coeff_area`).

## B.3. Obsługa

1. Przełączyć włącznik w pozycję I. Po około pół minuty od włączenia zasilania na ekranie pojawi się podgląd z kamery.
2. Ustawić kamerę nad grzbietem świni, około metra nad nią, tak żeby cała świnia była widoczna w kadrze, a pęcherzyk poziomicy był na środku.
3. Nacisnąć spust i trzymać urządzenie nieruchomo przez 4 sekundy.
4. Odczytać masę z dolnego paska ekranu. Kolejne naciśnięcie spustu rozpoczyna nowy pomiar.
5. Po zakończeniu pracy przełączyć włącznik w pozycję O.

## B.4. Diagnostyka

@tab Polecenia diagnostyczne
| Polecenie | Do czego służy |
|---|---|
| tail -f ~/Desktop/pigweight/live_autostart.log | dziennik programu głównego |
| journalctl --user -u przyciski -f | dziennik obsługi przycisków |
| python3 check/hello_przyciski.py | test przycisków (po zatrzymaniu usługi przycisków) |
| pinctrl get 12,27 | stan pinów spustu i włącznika |
| vcgencmd get_throttled | kontrola napięcia zasilania (0x0 – brak problemów) |
| lsusb | lista urządzeń USB – kamera OAK ma identyfikator 03e7 |
