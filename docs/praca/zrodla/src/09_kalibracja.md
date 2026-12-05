# Kalibracja urządzenia

Urządzenie wymaga dwóch rodzajów kalibracji. Pierwsza pozwala przeliczać piksele na centymetry, druga – centymetry kwadratowe na kilogramy. Pierwszą urządzenie wykonuje w dużej mierze samo, drugą trzeba przeprowadzić na świniach o znanej masie.

## Kalibracja geometryczna

### Kalibracja początkowa – kalibracja.py

Program `kalibracja.py` uruchamia się raz, po złożeniu urządzenia albo po wymianie kamery. Procedura wygląda tak:

1. Kamerę kieruje się pionowo w dół na pustą, płaską podłogę, z odległości 1–3 m. Poziomica powinna wskazywać poziom.
2. Program odczytuje z pamięci kamery ogniskową *fx* dla obrazu 1920×1080.
3. Odrzuca pierwsze 10 klatek, bo tuż po uruchomieniu kamera dopiero ustawia ekspozycję, a mapa głębi bywa niestabilna.
4. Z mapy głębi wycina kwadrat 40×40 pikseli na środku kadru i liczy medianę odległości, pomijając zera.
5. Zapisuje do pliku `calibration.json` wysokość, ogniskową, skalę i wymiary pola widzenia.

Mediana z małego okna na środku jest tu wystarczająca, bo kalibrację robi się nad pustą podłogą. Jeżeli w oknie nie ma żadnego poprawnego odczytu głębi, program kończy się komunikatem z prośbą o sprawdzenie, czy kamera patrzy na podłogę i czy jest wystarczająco jasno.

@tab Przykładowy wynik kalibracji początkowej
| Wielkość | Wartość |
|---|---|
| wysokość kamery nad podłogą | 131,1 cm |
| ogniskowa fx (1920×1080) | 1454,47 px |
| skala | 0,090136 cm/px |
| rozdzielczość przestrzenna | 11,09 px/cm |
| pole widzenia | 173,1 × 97,3 cm |

### Kalibracja przed każdym pomiarem

Urządzenie trzymane w ręce za każdym razem znajduje się na trochę innej wysokości. Różnica 10 cm przy wysokości około 120 cm zmienia skalę o około 8%, a pole powierzchni – o około 17%. Dlatego program przed każdym pomiarem przez sekundę mierzy odległość do podłogi metodą opisaną w rozdziale 7 i na tej podstawie liczy aktualną skalę. Wynik jest zapisywany do pliku kalibracji razem z ogniskową i szerokością obrazu, dla której obowiązuje.

Automatyczny pomiar ma zabezpieczenia przed oczywistymi błędami. Jeżeli nowa wysokość różni się od poprzedniej o więcej niż 25%, program uznaje, że coś jest nie tak – na przykład kamera patrzy na ścianę albo w kadrze nie ma podłogi – i używa poprzedniej wartości. W dzienniku pojawia się wtedy komunikat z sugestią, żeby uruchomić `kalibracja.py`, jeśli urządzenie rzeczywiście ma teraz pracować na innej wysokości.

## Kalibracja współczynnika masy

Wzór *m = C_A · A* ma jeden parametr, który trzeba wyznaczyć doświadczalnie. Najprostsza procedura polega na zmierzeniu pola rzutu świni o znanej masie i podzieleniu masy przez pole:

@eq C_A = m_znana / A_zmierzone

Pierwszą kalibrację wykonałem właśnie w ten sposób, w pomocniczej aplikacji internetowej, do której wgrywało się zdjęcie świni i wpisywało jej masę. Aplikacja wykrywała świnię, liczyła pole i zapisywała nowy współczynnik do pliku `weight_coeff.json`. Otrzymałem wartość *C_A* = 0,02173 kg/cm². Później aplikację internetową usunąłem z projektu, bo urządzenie jest obsługiwane wyłącznie przez program `live.py`, a współczynnik jest już ustalony. W razie potrzeby można go zmienić, wpisując nową wartość do pliku. Program wczytuje plik przy każdym pomiarze, więc zmiana działa bez ponownego uruchamiania.

Kalibracja na jednej świni ma oczywistą wadę: jeśli akurat ta świnia była nietypowo zbudowana albo zdjęcie nie było idealne, błąd przenosi się na wszystkie kolejne pomiary. Lepiej jest zważyć kilka świń o różnej masie i dobrać współczynnik metodą najmniejszych kwadratów. Dla modelu przechodzącego przez zero (bez wyrazu wolnego) najlepszy współczynnik wynosi:

@eq C_A = Σ (mᵢ · Aᵢ) / Σ Aᵢ²

Taki sposób kalibracji przetestowałem na pięciu nagraniach świń o znanej masie (rozdział 10). Współczynnik dobrany na wszystkich pięciu świniach wyniósł 0,02269 kg/cm², czyli tylko o około 4% więcej niż wartość z kalibracji na jednej świni.

## Zależność od rozdzielczości

Jak wspomniałem w rozdziale 7, skala zależy od rozdzielczości obrazu. Kalibracja początkowa jest robiona dla obrazu 1920×1080, a program główny pracuje na obrazie 1280×720. Plik kalibracji zawiera więc pole `ref_width_px`, które mówi, dla jakiej szerokości obrazu zapisano skalę, a funkcja `scale_for_width` przelicza ją dla dowolnego obrazu tej samej kamery. Bez tego wyniki z trybu testowego (na nagraniach 1920×1080) i z urządzenia (1280×720) nie byłyby ze sobą zgodne.
