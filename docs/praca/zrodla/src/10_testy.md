# Testy i wyniki

Testy podzieliłem na dwie części. W pierwszej sprawdziłem sam algorytm na nagraniach świń o znanej masie, na komputerze. W drugiej sprawdziłem działanie całego urządzenia na Raspberry Pi: przyciski, usypianie, autostart i zachowanie po awariach.

## Dane testowe

Do oceny dokładności użyłem pięciu nagrań z kamery OAK-D S2, oznaczonych w dalszej części jako N1–N5. Na każdym nagraniu kamera jest skierowana na jedną konkretną świnię, a w rogu obrazu rejestrator wypisał numer tej świni i jej masę zmierzoną na wadze. Te masy traktuję jako wartości prawdziwe.

@tab Nagrania użyte w testach
| Nagranie | Świnia | Masa z wagi [kg] | Liczba klatek | Czas [s] |
|---|---|---|---|---|
| N1 | #4 | 111,0 | 377 | 25,1 |
| N2 | #1 | 115,0 | 263 | 17,5 |
| N3 | #2 | 101,0 | 343 | 22,9 |
| N4 | #5 | 115,0 | 429 | 28,6 |
| N5 | #8 | 120,0 | 392 | 26,1 |

Trzeba uczciwie zaznaczyć dwa ograniczenia tych danych. Po pierwsze, świń jest tylko pięć i mają podobną masę (101–120 kg), więc testy nie mówią nic o dokładności dla prosiąt czy warchlaków. Po drugie, klatki z tych samych nagrań mogły trafić do zbioru, na którym trenowałem sieć. Sieć mogła więc „widzieć” te świnie wcześniej, co może zawyżać jakość segmentacji. Na samą dokładność masy ma to mniejszy wpływ, bo sieć uczyła się obrysu, a nie masy.

## Metodyka

Napisałem skrypt, który przetwarza nagrania tym samym kodem co urządzenie (`detector.py`). Z każdego nagrania brana jest co trzecia klatka, łącznie 603 klatki. Dla każdej klatki skrypt zapisuje:

- czy świnię wykryła sieć YOLO, czy metoda zapasowa Otsu,
- liczbę wykrytych świń,
- pole, długość i szerokość ważonej świni,
- masę z pojedynczej klatki i masę po wygładzeniu,
- czy obrys świni dotyka krawędzi kadru (świnia ucięta),
- czas działania sieci.

Skala była liczona z kalibracji początkowej (wysokość 131,1 cm, obraz 1920×1080), a masa – ze współczynnika *C_A* = 0,02173 kg/cm² zapisanego w urządzeniu. Jako wynik dla nagrania przyjąłem medianę mas z pojedynczych klatek, w których świnię wykryła sieć YOLO. Mediana odpowiada temu, co urządzenie robi w trakcie pomiaru: zbiera wiele wyników i odrzuca odstające.

## Dokładność szacowania masy

@tab Wyniki szacowania masy dla pięciu nagrań (metoda pola, mediana z klatek)
| Nagranie | Masa z wagi [kg] | Szacowana [kg] | Błąd [kg] | Błąd [%] | Kwartyle [kg] |
|---|---|---|---|---|---|
| N1 | 111,0 | 98,7 | −12,3 | −11,1 | 94,3 – 106,5 |
| N2 | 115,0 | 118,5 | +3,5 | +3,0 | 105,2 – 130,6 |
| N3 | 101,0 | 105,4 | +4,4 | +4,3 | 93,9 – 114,3 |
| N4 | 115,0 | 101,1 | −13,9 | −12,1 | 96,2 – 105,7 |
| N5 | 120,0 | 118,9 | −1,1 | −0,9 | 103,6 – 121,2 |

Średni błąd bezwzględny wyniósł **7,0 kg**, a średni błąd względny **6,3%**. Największy błąd to 12,1% dla nagrania N4. Dla trzech z pięciu świń błąd nie przekroczył 5%, a dla dwóch był w granicach 11–12%.

@fig accuracy.png | Porównanie masy zmierzonej na wadze z masą szacowaną przez system dwiema metodami | wide

Warto przyjrzeć się świniom, dla których błąd był największy. Świnie z nagrań N1 i N4 mają wyraźnie mniejszą szerokość (39,2 cm i 41,5 cm) niż pozostałe (45–48 cm), przy podobnej długości. Są więc „smuklejsze” z góry, a mimo to ważą tyle co inne. Najpewniej są wyższe, czyli mają większą wysokość grzbietu, której widok z góry nie uwzględnia. To pokazuje główne ograniczenie metody opartej tylko na polu rzutu: dwie świnie o tym samym polu mogą mieć różną objętość. Rozwiązaniem byłoby wykorzystanie mapy głębi do pomiaru wysokości grzbietu (rozdział 12).

### Porównanie metod

Ta sama analiza dla metody „volume” (*m = C_V · L · W²*) dała średni błąd względny **16,3%**, a największy aż 33,5% (N1). Kwadrat szerokości silnie wzmacnia różnice w budowie świń i błędy pomiaru szerokości. Wyniki potwierdzają, że domyślna metoda pola jest lepszym wyborem.

@tab Porównanie metod szacowania masy
| Metoda | Średni błąd [kg] | Średni błąd [%] | Największy błąd [%] |
|---|---|---|---|
| area (pole rzutu) | 7,0 | 6,3 | 12,1 |
| volume (L·W²) | 18,2 | 16,3 | 33,5 |

### Test kalibracji krzyżowej

Współczynnik *C_A* używany w urządzeniu został wyznaczony wcześniej, w osobnej kalibracji. Żeby sprawdzić, jak system poradziłby sobie ze świnią, której „nie zna”, przeprowadziłem test kalibracji krzyżowej (*leave-one-out*). Dla każdej z pięciu świń wyznaczyłem współczynnik metodą najmniejszych kwadratów na pozostałych czterech, a potem oszacowałem nim masę piątej.

@tab Wyniki kalibracji krzyżowej (współczynnik z 4 świń, test na 5.)
| Testowana świnia | N1 | N2 | N3 | N4 | N5 |
|---|---|---|---|---|---|
| Błąd [%] | −9,2 | +3,9 | +12,0 | −11,2 | +4,4 |

Średni błąd względny w tym teście wyniósł **8,1%**. Jest trochę większy niż przy stałym współczynniku, czego należało się spodziewać, bo współczynnik był za każdym razem dobierany tylko na czterech świniach. Ten wynik uważam za bardziej uczciwą ocenę dokładności dla nowych zwierząt. Mieści się w założonym w wymaganiach limicie około 10% (wymaganie N1), ale nie osiąga celu 5%.

### Świnie ucięte przez krawędź kadru

Sprawdziłem też, czy pomaga odrzucanie klatek, w których obrys świni dotyka krawędzi obrazu (świnia częściowo poza kadrem). Takich klatek było 212 z 603. Po ich odrzuceniu średni błąd wyniósł 6,4%, czyli praktycznie tyle samo co bez filtrowania. Mediana z wielu klatek sama skutecznie odrzuca wyniki z uciętych świń, więc dodatkowy filtr nie jest potrzebny.

## Stabilność wyników w czasie

Masa szacowana z pojedynczych klatek mocno się waha. Odchylenie standardowe wyników z klatek w obrębie jednego nagrania wynosiło od 19 do 39 kg. Przyczyną są pojedyncze klatki z dużym błędem: świnia częściowo poza kadrem, świnia z opuszczoną głową albo maska, która objęła też kawałek sąsiedniej świni. Po wygładzeniu filtrem `WeightSmoother` odchylenie spadło do 4–7 kg dla nagrań, w których świnia była dobrze widoczna przez większość czasu (N1, N3, N4). Dla nagrań N2 i N5 wynik wygładzony zmieniał się w trakcie nagrania wolno, ale wyraźnie. Prawdopodobnie w tych nagraniach zmieniała się sama scena, na przykład świnia przesuwała się w inne miejsce kojca albo częściowo wychodziła z kadru.

@fig weights_time.png | Masa szacowana w kolejnych klatkach nagrań (szare punkty) i po wygładzeniu (czerwona linia) | full

@fig weights_box.png | Rozrzut masy szacowanej z pojedynczych klatek w obrębie każdego nagrania | wide

Wniosek praktyczny jest taki, że pojedynczej klatce nie można ufać, ale wynik zebrany z kilkunastu klatek przy nieruchomym urządzeniu jest już stabilny. Trzysekundowa faza pomiaru jest dobrym kompromisem.

## Skuteczność wykrywania

@tab Skuteczność wykrywania świni w 603 klatkach testowych
| Wynik | Liczba klatek | Udział |
|---|---|---|
| świnię wykryła sieć YOLO | 574 | 95,2% |
| użyto metody zapasowej Otsu | 29 | 4,8% |
| nie wykryto świni żadną metodą | 0 | 0% |
| sieć wykryła więcej niż jedną świnię | 33 | 5,5% |

Sieć wykryła świnię w ponad 95% klatek. W pozostałych zadziałała metoda zapasowa. Ta metoda zawsze coś znajduje, bo zawsze wybiera największy jasny obszar, więc w praktyce nigdy nie zwraca braku wyniku. Jest to jednocześnie jej wada – na pustej podłodze potrafi uznać za świnię jasną plamę. Podczas jednego z testów na urządzeniu, gdy pod kamerą nie było świni, metoda zapasowa „zważyła” jasny obiekt w kadrze i podała 190 kg. Dlatego na ekranie i w dzienniku zaznaczam, którą metodą uzyskano wynik.

@fig det_grid.jpg | Wyniki działania systemu na klatkach z czterech nagrań – obrys, osie PCA, wymiary i szacowana masa | full

## Szybkość działania

Na komputerze deweloperskim (procesor Apple, bez karty graficznej) segmentacja jednej klatki 1920×1080 przez sieć YOLOv8n-seg trwała średnio (mediana) 58,8 ms, a w 90% przypadków nie dłużej niż 64 ms.

@fig time_hist.png | Rozkład czasu segmentacji jednej klatki na komputerze deweloperskim (pominięto 2 klatki rozruchowe, w których ładowany był model) | wide

Na Raspberry Pi 5 sieć działa wolniej. W dzienniku urządzenia z jednego z testów widać, że w trzysekundowej fazie pomiaru zebrano 7 pomiarów, co oznacza około 2–3 przetworzonych klatek na sekundę, łącznie z pobraniem obrazu, rysowaniem i wyświetleniem. To wystarcza do celu urządzenia, bo świnia i tak powinna stać spokojnie przez czas pomiaru, a kilka klatek na sekundę daje kilkanaście niezależnych wyników na jeden pomiar. Wymaganie N2 (pomiar w ciągu kilku sekund) jest spełnione: cały pomiar trwa 4 sekundy od naciśnięcia spustu.

## Testy urządzenia

Na złożonym urządzeniu przeprowadziłem testy funkcjonalne. Ich wyniki zebrałem w tabeli.

@tab Wyniki testów funkcjonalnych urządzenia
| Test | Oczekiwany wynik | Wynik |
|---|---|---|
| Włączenie zasilania | program uruchamia się sam, pobiera aktualny kod (git pull) i pokazuje podgląd | spełniony |
| Naciśnięcie spustu | w dzienniku „SPUST: start wazenia”, program przechodzi do kalibracji i pomiaru | spełniony (4 z 4 naciśnięć) |
| Włącznik w pozycję O | ekran gaśnie, Wi-Fi i Bluetooth wyłączone, pomiar przerwany | spełniony |
| Włącznik w pozycję I | ekran i łączność wracają w około sekundę | spełniony |
| Wymuszona awaria programu (sygnał SIGSEGV) | program uruchamia się ponownie | spełniony, restart po około 10 s |
| Restart systemu | po restarcie wszystko działa bez ingerencji | spełniony |
| Napięcie zasilania | brak ostrzeżeń o zbyt niskim napięciu | spełniony (5,1 V, `throttled=0x0`) |

Test wymuszonej awarii polegał na wysłaniu do działającego programu sygnału `SIGSEGV`, który symuluje błąd ochrony pamięci, czyli dokładnie taki błąd, jaki wystąpił w bibliotece kamery podczas jej awarii (rozdział 11). W dzienniku pojawił się wpis „live.py padl (kod 139, sygnal 11) — restart za 5 s”, a po kolejnych kilku sekundach program działał znowu z podglądem z kamery.

## Podsumowanie wyników

@tab Spełnienie wymagań niefunkcjonalnych
| Wymaganie | Wynik | Ocena |
|---|---|---|
| N1 – błąd masy ≤ 10% (cel 5%) | średnio 6,3% (8,1% w kalibracji krzyżowej), maksymalnie 12,1% | spełnione częściowo |
| N2 – pomiar w kilka sekund | 4 s od naciśnięcia spustu | spełnione |
| N3 – zasilanie z akumulatora | akumulator Parkside X20 V, wymiana w kilka sekund | spełnione |
| N4 – praca bez internetu | wszystkie obliczenia lokalnie | spełnione |
| N5 – odporność na błędy | trzy poziomy zabezpieczeń, restart po awarii | spełnione |
| N6 – obudowa drukowana w 3D | zaprojektowana w Autodesk Fusion | spełnione |
| N7 – niski koszt | wyłącznie gotowe, ogólnodostępne moduły | spełnione |
