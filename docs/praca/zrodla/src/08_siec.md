# Przygotowanie danych i trening sieci neuronowej

## Zbieranie nagrań

Sieć neuronowa uczy się na przykładach, więc pierwszym krokiem było zebranie zdjęć świń w takich warunkach, w jakich urządzenie będzie pracować. Nagrania wykonano kamerą OAK-D S2 w chlewni, z kamerą skierowaną z góry na kojce. Każde nagranie trwa od kilkunastu do kilkudziesięciu sekund, ma rozdzielczość 1920×1080 i 15 klatek na sekundę. Rejestrator zapisywał też numer świni i jej masę zmierzoną na wadze, a informacja ta jest widoczna w rogu obrazu. Dzięki temu część nagrań posłużyła później także do oceny dokładności szacowania masy (rozdział 10).

Nagrania pochodzą z typowych warunków: na podłodze rusztowej, przy oświetleniu sztucznym i dziennym, ze świniami stojącymi blisko siebie i oznaczonymi numerami namalowanymi sprayem. Takie oznaczenia są dla sieci dodatkową trudnością, bo zmieniają wygląd grzbietu.

## Wybór klatek

Sąsiednie klatki nagrania są do siebie bardzo podobne, więc nie ma sensu oznaczać wszystkich. Skrypt `training/extract_frames.py` zapisuje co piętnastą klatkę każdego nagrania, czyli przy 15 klatkach na sekundę – jedną klatkę na sekundę. Zapisuje je jako pliki JPEG o jakości 95%. Zapis odbywa się przez `cv2.imencode` i zwykły zapis bajtów, a nie przez `cv2.imwrite`, bo ta druga funkcja w systemie Windows nie radzi sobie z polskimi znakami w ścieżkach plików, a część pracy wykonywałem właśnie na Windowsie.

## Oznaczanie danych

Klatki oznaczyłem w serwisie Roboflow [19], w projekcie typu *Instance Segmentation*. Każdą świnię obrysowałem wielokątem (narzędzie *polygon*), punkt po punkcie. Świnie widoczne tylko w niewielkim fragmencie na brzegu kadru oznaczałem, jeśli było widać przynajmniej znaczną część grzbietu. Wszystkie obiekty należą do jednej klasy: `pig`.

Oznaczanie jest najbardziej pracochłonnym etapem całego projektu. Obrysowanie jednej świni dokładnie wzdłuż krawędzi zajmuje około minuty, a na klatce bywa ich kilka. Gotowy zbiór zawierał łącznie około 170 oznaczonych świń: 145 w części treningowej i 28 w części walidacyjnej.

Zbiór wyeksportowałem z Roboflow w formacie YOLOv8. W tym formacie każde zdjęcie ma plik tekstowy o tej samej nazwie, w którym każda linijka opisuje jeden obiekt: numer klasy i kolejne współrzędne wierzchołków wielokąta, znormalizowane do zakresu 0–1.

@fig yolo_labels.jpg | Statystyki zbioru treningowego wygenerowane przez bibliotekę Ultralytics: liczba obiektów, ramki, rozkład położenia i rozmiaru obiektów | full

## Podział na zbiór treningowy i walidacyjny

Eksport z Roboflow zawierał wszystkie zdjęcia w jednym folderze. Skrypt `training/train_yolo.py` dzieli je losowo na dwie części: 85% do treningu i 15% do walidacji. Ziarno generatora liczb losowych jest ustalone (42), więc podział jest zawsze taki sam i trening można powtórzyć z identycznym wynikiem podziału. Skrypt tworzy też plik `data.yaml`, w którym jest ścieżka do danych, liczba klas i ich nazwy.

Zbiór walidacyjny nie jest używany do uczenia. Sieć sprawdza na nim po każdej epoce, jak dobrze radzi sobie z obrazami, których nie widziała. Pozwala to wykryć przeuczenie, czyli sytuację, w której sieć „zapamiętuje” zbiór treningowy, zamiast uczyć się ogólnych cech świń.

## Trening

Nie trenowałem sieci od zera. Zacząłem od modelu `yolov8n-seg.pt`, który firma Ultralytics wytrenowała na dużym zbiorze COCO [20], zawierającym między innymi zwierzęta. Taki model „umie” już rozpoznawać krawędzie, kształty i fakturę, a trening na moich danych tylko dostosowuje go do świń widzianych z góry. Ta technika nazywa się uczeniem transferowym (*transfer learning*) i pozwala uzyskać dobre wyniki na małym zbiorze danych.

@tab Parametry treningu sieci YOLOv8n-seg
| Parametr | Wartość |
|---|---|
| model wyjściowy | yolov8n-seg.pt (wstępnie wytrenowany na COCO) |
| rozmiar obrazu | 640 px |
| liczba epok | 80 |
| rozmiar paczki (batch) | 4 |
| zatrzymanie przy braku poprawy (patience) | 20 epok |
| urządzenie | procesor (CPU) |
| optymalizator | wybierany automatycznie, lr0 = 0,01 |
| augmentacja | mozaika, odbicie poziome (p = 0,5), przesunięcie ±10%, skalowanie ±50%, zmiany barwy, nasycenia i jasności |
| czas treningu | około 26 minut |

Trening uruchamiałem na procesorze zwykłego komputera, bez karty graficznej. Przy tak małym zbiorze i najmniejszym modelu trwało to niecałe pół godziny. Rozmiar paczki 4 jest mały, ale przy treningu na procesorze większa paczka niewiele przyspiesza, a zużywa dużo pamięci.

Augmentacja danych to sztuczne zwiększanie różnorodności zbioru przez losowe przekształcenia obrazów w czasie treningu: odbicia, przesunięcia, zmiany skali i kolorów, a także mozaikę, czyli sklejanie czterech zdjęć w jedno. Dzięki temu sieć widzi w każdej epoce trochę inne obrazy i trudniej jej się przeuczyć. Nie stosowałem obrotów ani odbić pionowych, bo i tak widok z góry nie ma wyróżnionego kierunku, a odbicie poziome w zupełności wystarczy.

@fig yolo_train_batch0.jpg | Przykładowa paczka treningowa z augmentacją mozaikową – na każdym obrazie widoczne są maski oznaczonych świń | full

## Wyniki treningu

Jakość segmentacji ocenia się zwykle miarami precyzji, czułości i mAP:

- **precyzja** (*precision*) – jaka część wykrytych obiektów to naprawdę świnie,
- **czułość** (*recall*) – jaka część prawdziwych świń została wykryta,
- **mAP50** – średnia precyzja przy wymaganiu, żeby maska pokrywała się z prawdziwą w co najmniej 50% (miara IoU ≥ 0,5),
- **mAP50-95** – średnia z mAP liczonych dla progów IoU od 0,5 do 0,95; ta miara wymaga dokładnego obrysu.

@fig train_curves.png | Przebieg treningu: straty dla zbioru treningowego i walidacyjnego oraz miary jakości masek w kolejnych epokach | full

@tab Wyniki segmentacji na zbiorze walidacyjnym (maski)
| Epoka | Precyzja | Czułość | mAP50 | mAP50-95 |
|---|---|---|---|---|
| 48 (najlepszy model) | 0,961 | 0,892 | 0,891 | 0,844 |
| 80 (ostatnia) | 0,985 | 0,857 | 0,892 | 0,828 |

Biblioteka Ultralytics zapisuje jako najlepszy model ten, który ma najwyższą ważoną kombinację miar mAP. U mnie była to epoka 48. Ten model (plik `pig_seg_best.pt`, 6,8 MB) jest używany w urządzeniu.

Na wykresach strat widać, że strata walidacyjna maski przestaje spadać mniej więcej w połowie treningu, podczas gdy strata treningowa dalej maleje. To typowy objaw początku przeuczenia, którego należało się spodziewać przy tak małym zbiorze. Najlepszy model jest wybierany na podstawie wyników walidacyjnych, więc dalsze epoki nie pogorszyły używanego modelu.

Macierz pomyłek pokazuje, że w zbiorze walidacyjnym z 28 świń sieć poprawnie wykryła 25, trzech nie wykryła, a raz uznała za świnię fragment tła. Na przykładowych wynikach walidacji widać, że najtrudniejsze dla sieci są świnie widoczne tylko częściowo na brzegu kadru. Dla urządzenia nie jest to duży problem, bo ważona jest świnia na środku kadru, zwykle widoczna w całości.

@fig yolo_confusion_matrix.png | Macierz pomyłek dla zbioru walidacyjnego | wide

@fig yolo_val_batch1_pred.jpg | Przykładowe wyniki segmentacji na zbiorze walidacyjnym (maski przewidziane przez sieć) | full

## Uwagi o zbiorze danych

Zbiór danych jest mały i pochodzi z jednego gospodarstwa. Sieć działa dobrze w warunkach podobnych do tych z nagrań, ale nie mogę zagwarantować, że będzie równie dobra w innej chlewni, z inną podłogą, innym oświetleniem czy świniami innej rasy. Przed wdrożeniem w nowym miejscu warto nagrać kilka filmów, oznaczyć kilkadziesiąt klatek i douczyć model. Cały proces – od nagrania do nowego modelu – zajmuje kilka godzin, z czego większość to ręczne oznaczanie.
