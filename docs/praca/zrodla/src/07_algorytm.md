# Algorytm pomiaru masy

W tym rozdziale opisuję krok po kroku, jak z pojedynczej klatki obrazu i mapy głębi otrzymujemy masę świni w kilogramach. Cały algorytm jest zapisany w pliku `detector.py`, a pomiar odległości od podłogi w `live.py`.

@fig raw_frame.jpg | Przykładowa klatka z kamery OAK-D S2 zawieszonej nad kojcem – dane wejściowe algorytmu | wide

## Pomiar wysokości kamery nad podłogą

Żeby przeliczyć piksele na centymetry, trzeba znać odległość kamery od podłogi. Mapa głębi z kamery stereo zawiera odległość dla każdego piksela, ale w kadrze jest też świnia, która jest bliżej kamery niż podłoga. Gdybym po prostu policzył średnią z całej mapy, wynik byłby zaniżony tym bardziej, im większą część kadru zajmuje świnia.

Zastosowałem prostą obserwację: podłoga jest najdalszą płaszczyzną w kadrze. Algorytm `estimate_floor_cm` działa tak:

1. odrzuca piksele z wartością 0 (kamera stereo daje zero tam, gdzie nie potrafiła wyznaczyć głębi),
2. wyznacza 95. percentyl pozostałych wartości, czyli odległość, od której tylko 5% pikseli jest dalej – to prawie na pewno podłoga,
3. bierze wszystkie piksele, których odległość różni się od tego percentyla najwyżej o 5 cm, i liczy ich medianę.

Mediana z okna wokół 95. percentyla jest odporna zarówno na świnię (piksele bliżej kamery), jak i na pojedyncze błędne, za duże odczyty. Jeżeli poprawnych pikseli jest za mało (mniej niż 500), funkcja zwraca brak wyniku i program używa ostatniej zapisanej wysokości.

Wysokość jest mierzona ciągle i wyświetlana na ekranie. Do obliczeń używana jest jednak wartość z fazy kalibracji, czyli mediana wszystkich pomiarów z pierwszej sekundy po naciśnięciu spustu. Nowa wysokość jest odrzucana, jeżeli:

- wypada poza zakresem 50–400 cm (oczywisty błąd),
- różni się o więcej niż 25% od poprzednio zapisanej (prawdopodobnie zły pomiar, na przykład kamera skierowana na ścianę).

## Wyznaczenie skali

Znając wysokość kamery *H* (w cm) i ogniskową *f* (w pikselach, odczytaną z kamery), skalę liczy się z modelu kamery otworkowej opisanego w rozdziale 2:

@eq s = H / f   [cm/px]

Dla kamery OAK-D S2 i obrazu 1280×720 ogniskowa wynosi około 969,6 px. Przy wysokości 114,2 cm daje to skalę 0,1178 cm/px, czyli jeden piksel odpowiada niecałym 1,2 mm na podłodze. Cały kadr obejmuje wtedy obszar około 151 × 85 cm, co wystarcza, żeby zmieścić w nim dorosłą świnię.

Skala zależy od rozdzielczości obrazu. Ta sama kamera przy obrazie 1920×1080 ma ogniskową 1,5 raza większą w pikselach, więc skala jest 1,5 raza mniejsza. Na początku projektu program zapisywał w pliku kalibracji jedną liczbę – skalę – bez informacji, dla jakiej rozdzielczości ją policzono. Gdy później tę samą skalę zastosowano do nagrań w innej rozdzielczości, pole świni wychodziło 2,25 raza za duże (1,5²). Teraz plik kalibracji zawiera też szerokość obrazu `ref_width_px`, a skalę dla obrazu o innej szerokości przelicza funkcja `scale_for_width`:

@eq s' = s · w_ref / w

Sprawdziłem tę poprawkę na tej samej klatce w dwóch rozdzielczościach: przy 1920×1080 pole świni wyszło 4382 cm², a przy 1280×720 – 4369 cm². Różnica 0,3% wynika już tylko z dokładności obrysu.

## Segmentacja świni

### Sieć YOLOv8n-seg

Główną metodą wykrywania świń jest sieć YOLOv8n-seg wytrenowana na moich danych (rozdział 8). Wywołanie sieci zwraca dla każdej wykrytej świni maskę o rozmiarze wyjścia sieci. Funkcja `segment_pigs_yolo`:

1. uruchamia sieć z progiem pewności 0,25 – słabsze detekcje są odrzucane,
2. dla każdej maski przeskalowuje ją do rozmiaru klatki i progiem 0,5 zamienia na maskę binarną,
3. wyszukuje kontury i wybiera największy (maska czasem ma drobne „wysepki”),
4. odrzuca obiekty mniejsze niż 2000 pikseli – to nie mogą być całe świnie,
5. buduje nową maskę wypełnioną tylko wybranym konturem.

Ostatni krok wprowadziłem po zauważeniu, że drobne fragmenty maski poza głównym konturem zaburzały pomiar wymiarów.

### Metoda zapasowa – progowanie Otsu

Jeżeli sieć nie znajdzie żadnej świni, program próbuje jeszcze metody klasycznej z podejścia 2: zamiana na skalę szarości, rozmycie filtrem Gaussa 11×11, progowanie Otsu, zamknięcie i otwarcie morfologiczne elementem eliptycznym 15×15 i wybór największego konturu. W wynikach zaznaczane jest, która metoda zadziałała (`yolo` albo `otsu`), żeby operator i ja przy analizie wiedzieliśmy, jak wiarygodny jest pomiar. W testach (rozdział 10) metoda zapasowa była używana w około 5% klatek.

@fig otsu_vs_yolo.png | Porównanie segmentacji na tej samej klatce: a) obraz, b) progowanie Otsu – świnie stykają się w jeden obszar, a jasne fragmenty tła są uznane za obiekt, c) maski z sieci YOLOv8n-seg – każda świnia osobno | full

## Wybór ważonej świni

W kadrze często jest kilka świń. Urządzenie ma zważyć tę, nad którą operator trzyma kamerę, więc wybieram świnię, której środek maski leży najbliżej środka kadru. Pozostałe świnie są obrysowane cieńszą, pomarańczową linią, żeby operator widział, że zostały wykryte, ale nie są ważone.

## Pomiar wymiarów metodą PCA

Mając maskę świni, mogę policzyć jej pole, długość i szerokość. Pole to po prostu pole konturu w pikselach pomnożone przez kwadrat skali:

@eq A = A_px · s²   [cm²]

Długość i szerokość są trudniejsze, bo świnia może stać pod dowolnym kątem. Gdybym zmierzył szerokość i wysokość prostokąta otaczającego maskę, wynik zależałby od tego, jak świnia jest obrócona. Dlatego używam analizy głównych składowych (PCA, ang. *principal component analysis*) [15].

Traktuję każdy piksel maski jako punkt o współrzędnych (x, y). Liczę środek ciężkości wszystkich punktów *μ* oraz macierz kowariancji:

@eq C = (1/N) · Σ (pᵢ − μ)(pᵢ − μ)ᵀ

Macierz *C* ma wymiar 2×2. Jej wektory własne wskazują dwa prostopadłe kierunki: pierwszy – wzdłuż którego punkty są najbardziej rozrzucone (oś długości świni), drugi – prostopadły do niego (oś szerokości). Wartości własne *λ₁ ≥ λ₂* to wariancje punktów wzdłuż tych kierunków.

Pozostaje zamienić wariancję na długość. Dla elipsy wypełnionej równomiernie punktami, o półosi *a*, wariancja wzdłuż tej osi wynosi *a²/4*, czyli odchylenie standardowe to *a/2*. Pełna długość elipsy, *2a*, jest więc równa czterem odchyleniom standardowym:

@eq L = 4 · √λ₁ · s,   W = 4 · √λ₂ · s

Sylwetka świni widziana z góry jest w przybliżeniu eliptyczna, więc to przybliżenie dobrze się sprawdza. Dodatkową zaletą PCA jest to, że liczy się ze wszystkich pikseli maski, więc pojedyncze nierówności obrysu (ucho, ogon) mają na wynik mały wpływ.

@fig pca_mask.png | Maska świni z zaznaczonym środkiem ciężkości (zielony punkt), osią długości (czerwona) i osią szerokości (niebieska) wyznaczonymi metodą PCA | half

## Przeliczenie wymiarów na masę

Program ma zaimplementowane trzy wzory na masę *m*:

@tab Wzory na masę świni
| Metoda | Wzór | Opis |
|---|---|---|
| area | m = C_A · A | masa proporcjonalna do pola rzutu |
| volume | m = C_V · L · W² | masa proporcjonalna do przybliżonej objętości |
| combined | m = (C_A · A + C_V · L · W²) / 2 | średnia z obu |

Wzór „volume” zakłada, że przekrój świni jest w przybliżeniu kołem o średnicy równej szerokości, więc objętość jest proporcjonalna do *L · W²*. Brzmi to rozsądnie, ale w testach (rozdział 10) ta metoda dawała wyraźnie większe błędy niż metoda pola. Szerokość mierzona z góry obejmuje też wystające boki brzucha, a podniesiona do kwadratu silnie wzmacnia każdy błąd pomiaru.

Współczynniki *C_A* i *C_V* wyznacza się na świni o znanej masie (rozdział 9). Aktualna wartość *C_A* = 0,02173 kg/cm² oznacza, że świnia o polu rzutu 4600 cm² ma szacowaną masę około 100 kg. Domyślnie używana jest metoda pola.

@fig det_single.jpg | Wynik działania algorytmu na pojedynczej klatce: maska świni (zielona), oś długości (czerwona), oś szerokości (niebieska), wymiary i szacowana masa | full

## Wygładzanie wyników

Pojedyncze klatki dają różne wyniki. Świnia się rusza, opuszcza głowę, czasem część jej ciała wychodzi poza kadr, a czasem sieć „dokleja” do maski kawałek sąsiedniej świni. Dlatego wynik z jednej klatki nie jest pokazywany wprost, tylko przechodzi przez filtr `WeightSmoother`.

Filtr przechowuje ostatnie 30 wyników i za każdym razem liczy:

1. medianę *M* i odchylenie standardowe *σ* zapamiętanych wyników,
2. jeżeli *σ* < 0,5 kg, czyli wyniki są bardzo zgodne, zwraca po prostu średnią,
3. w przeciwnym razie odrzuca wyniki odległe od mediany o więcej niż 2*σ* i zwraca średnią z pozostałych.

Mediana jest odporna na pojedyncze błędne klatki, a średnia z pozostałych wyników daje płynniejszy przebieg niż sama mediana. Wynik pokazywany na końcu pomiaru to średnia z wygładzonych wartości zebranych w ciągu trzech sekund fazy pomiaru.

@fig area_vs_mass.png | Zależność szacowanej masy od pola rzutu świni dla klatek testowych – metoda pola daje zależność liniową, metoda L·W² silnie rozrzucone wyniki | wide
