# Problemy napotkane podczas realizacji

Projekt nie przebiegał bez problemów. W tym rozdziale opisuję najciekawsze z nich, bo moim zdaniem sposób ich znalezienia i rozwiązania jest równie ważny jak samo działające urządzenie. Większość z nich ujawniła się dopiero na prawdziwym sprzęcie, a nie podczas testów na komputerze.

## Stykające się świnie

Pierwsza wersja algorytmu, oparta na progowaniu Otsu, działała dobrze dla pojedynczej świni na ciemnej podłodze. W prawdziwym kojcu świnie bardzo często stoją blisko siebie i się dotykają. Progowanie łączyło wtedy dwie świnie w jeden obszar, a system „ważył” obie naraz. Błąd w takich sytuacjach sięgał około 35%.

Rozwiązaniem była zmiana podejścia na segmentację instancji siecią neuronową (rozdział 8). Sieć daje osobną maskę dla każdej świni, nawet jeśli się stykają, bo nauczyła się kształtu świni, a nie tylko jej jasności. Metoda progowania została jako zapasowa.

## Skala zależna od rozdzielczości

Podczas przeglądu kodu zauważyłem, że wyniki na nagraniach testowych i na urządzeniu nie zgadzają się ze sobą. Przyczyną było to, że kalibracja początkowa liczyła skalę dla obrazu 1920×1080, program na urządzeniu nadpisywał ją skalą dla obrazu 1280×720, a program testowy stosował tę nadpisaną skalę do nagrań 1920×1080. Skala w cm/px była przez to 1,5 raza za duża, a pole świni – 2,25 raza za duże.

Błąd był trudny do zauważenia, bo każdy z programów osobno działał poprawnie. Rozwiązałem go, dopisując do pliku kalibracji szerokość obrazu, dla której zapisano skalę, i przeliczając skalę funkcją `scale_for_width` przed każdym użyciem. Po poprawce ta sama klatka w obu rozdzielczościach daje pole różniące się o 0,3%.

## Nadpisywanie pliku współczynników

Starszy program `waga.py`, z podejścia opartego tylko na mapie głębi, zapisywał swój współczynnik do tego samego pliku `weight_coeff.json` co program główny, ale w innym formacie. Po jego uruchomieniu program główny tracił skalibrowane współczynniki i po cichu wracał do wartości domyślnych. Poprawka polegała na tym, że `waga.py` zapisuje teraz swój współczynnik pod osobną nazwą i nie usuwa pozostałych pól pliku.

## Awaria kamery i błąd segmentacji pamięci

Najpoważniejszy problem pojawił się podczas pierwszych testów z przyciskami. Operator zgłosił, że po naciśnięciu spustu program „się wykrzaczył” i nie uruchomił ponownie. Żeby zbadać problem, połączyłem się z Raspberry Pi przez SSH i przeczytałem dziennik programu. Znalazłem w nim następujące wpisy:

@code text | Fragment dziennika z awarii kamery
[depthai] [error] Communication exception - possible device error/misconfiguration.
  Original message 'Couldn't read data from stream: '__x_0_0' (X_LINK_ERROR)'
[host] [warning] Closed connection
[host] [warning] Attempting to reconnect. Timeout is 10000ms
[depthai] [error] Device with id 194430105125CC4800 has crashed.
  Crash dump logs are stored in: ~/.cache/depthai/crashdumps/...
[host] [warning] Reconnection unsuccessful, closing the device
[error] Pipeline stop failed in detached shutdown thread: Failed to boot device!
Segmentation fault (Address not mapped to object [0x10])
@end

Kamera OAK-D S2 straciła połączenie z komputerem, biblioteka DepthAI próbowała połączyć się ponownie, a przy zamykaniu urządzenia sama biblioteka zakończyła się błędem segmentacji pamięci (*segmentation fault*). Taki błąd powstaje w kodzie napisanym w C++, a Python nie ma możliwości go przechwycić – proces po prostu znika.

Okazało się przy tym, że usługa systemowa, która miała uruchamiać program ponownie, w ogóle nie działała. System `systemd` przy starcie wypisywał komunikat o cyklu zależności i usuwał zadanie uruchomienia usługi:

@code text | Komunikat systemd o cyklu zależności
multi-user.target: Found ordering cycle on pigweight-live.service/start
multi-user.target: Job pigweight-live.service/start deleted to break ordering cycle
@end

Usługa była ustawiona tak, żeby startować po pulpicie graficznym (`After=graphical.target`), ale jednocześnie była przez ten pulpit wymagana (`WantedBy=graphical.target`), co tworzyło pętlę. Program uruchamiał się więc wyłącznie z autostartu pulpitu, który nie restartuje programów po awarii.

Rozwiązanie miało dwie części. Po pierwsze, usunąłem niedziałającą usługę i zostawiłem jeden sposób uruchamiania – autostart pulpitu. Po drugie, skrypt `start_live.sh` uruchamia teraz program w pętli: jeśli `live.py` zakończy się błędem, skrypt czeka 5 sekund, sprawdza, czy kamera jest widoczna na liście urządzeń USB, i uruchamia program od nowa. Dodatkowo w samym programie dodałem przechwytywanie błędów kamery i ponowne jej uruchamianie bez kończenia procesu.

Poprawkę sprawdziłem, wysyłając do programu sygnał `SIGSEGV`, który daje taki sam efekt jak prawdziwy błąd segmentacji. Program uruchomił się ponownie po około 10 sekundach.

Sama przyczyna zawieszania się kamery nie jest do końca pewna. Napięcie zasilania było prawidłowe, a Raspberry Pi nie zgłaszało spadków napięcia. Zauważyłem natomiast, że kamera była podłączona do portu USB 2.0, a nie do szybszego portu USB 3.0. Zalecam podłączanie kamery do niebieskiego portu USB 3.0 krótkim, dobrym przewodem.

## Aktualizacja kodu przy starcie

Skrypt startowy miał przy każdym uruchomieniu pobierać najnowszą wersję kodu z repozytorium poleceniem `git pull`. Dziennik pokazał, że ta operacja nie udała się w żadnym z zapisanych uruchomień:

@code text | Błąd pobierania kodu przy starcie
fatal: unable to access 'https://github.com/.../pigweight.git/':
  Could not resolve host: github.com
>>> start_live: UWAGA — git pull nieudany, startuje lokalna wersja
@end

Skrypt startował, zanim Raspberry Pi połączyło się z siecią Wi-Fi. Poprawka polega na tym, że skrypt czeka do 60 sekund, aż nazwa serwera zacznie być rozpoznawana, i dopiero wtedy pobiera kod.

Ujawniły się też dwa kolejne problemy. Plik kalibracji, który program sam aktualizuje, był w repozytorium. Gdy nowa wersja kodu zmieniała ten plik, `git pull` odmawiał działania, żeby nie nadpisać lokalnych zmian. Rozwiązaniem było wyjęcie pliku z repozytorium i trzymanie w nim tylko pliku z wartościami początkowymi. Drugim problemem było to, że skrypt instalacyjny nadawał plikom prawa do wykonywania, co git również traktował jako lokalną zmianę. Wyłączyłem w repozytorium na urządzeniu śledzenie praw do plików (`core.fileMode false`).

## Przyciski i okablowanie

Ostatni problem dotyczył przycisków. Po zamontowaniu nowego spustu i włącznika włącznik działał od razu, ale naciskanie spustu nie dawało żadnego efektu. Zamiast zgadywać, napisałem skrypt, który co 20 ms odczytywał stan wszystkich pinów GPIO i zapisywał każdą zmianę. Operator naciskał spust, a ja sprawdzałem, który pin reaguje.

Pierwszy pomiar nie pokazał zmiany na żadnym pinie. Okazało się, że część pinów ma stan „nieokreślony”, bo nie były skonfigurowane jako wejścia, więc ich zmian nie było widać. Po ustawieniu wszystkich wolnych pinów jako wejść z rezystorem podciągającym pomiar był już wiarygodny – i nadal żaden pin nie reagował. To oznaczało, że problem jest w okablowaniu, a nie w programie.

Przyczyną była rozbieżność między tym, gdzie spust był podłączony, a tym, gdzie program go szukał. Spust był od początku podłączony do pinów 32 i 34, a nowa wersja programu oczekiwała go na pinie 11 (GPIO17). Do tego operator i ja inaczej liczyliśmy piny złącza, więc przepinanie przewodów „na pin 11” trafiało w różne miejsca. Rozwiązałem to na dwa sposoby: zmieniłem w programie pin spustu na GPIO12, czyli tam, gdzie spust był podłączony od początku, oraz przygotowałem mapę złącza (rysunek w rozdziale 4) w takim położeniu, w jakim widać je w obudowie. Po tej zmianie wszystkie cztery próbne naciśnięcia zostały poprawnie odebrane.

Z tego doświadczenia wyciągnąłem wniosek, że przy pracy zdalnej z kimś, kto montuje sprzęt, trzeba ustalić wspólny sposób opisu (najlepiej rysunek), a diagnozę opierać na pomiarach, a nie na założeniach.
