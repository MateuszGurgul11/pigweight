# Założenia projektowe i wymagania

## Scenariusz użycia

Zanim zacząłem dobierać części, opisałem, jak urządzenie ma być używane w gospodarstwie. Przyjąłem następujący scenariusz:

1. Hodowca bierze urządzenie do ręki i przełącza włącznik w pozycję I. Ekran się zapala, a na nim widać podgląd z kamery.
2. Wchodzi do kojca albo podchodzi do jego krawędzi. Trzyma urządzenie za rękojeść tak, żeby głowica z kamerą znalazła się nad grzbietem wybranej świni, mniej więcej metr nad nią.
3. Patrząc na poziomicę na korpusie, ustawia urządzenie tak, żeby kamera patrzyła pionowo w dół.
4. Naciska spust. Urządzenie przez około sekundę mierzy odległość do podłogi, a przez kolejne trzy sekundy wykrywa świnię i zbiera kilkanaście pomiarów jej masy.
5. Na ekranie pojawia się wynik w kilogramach. Hodowca może oznaczyć świnię sprayem i przejść do następnej.
6. Po skończonej pracy przełącza włącznik w pozycję O. Urządzenie przechodzi w tryb uśpienia i oszczędza akumulator.

Z tego scenariusza wynikają najważniejsze cechy urządzenia. Musi być lekkie i obsługiwane jedną ręką, bo druga ręka jest potrzebna na spray albo do przytrzymania się. Musi mieć prostą obsługę – jeden spust i jeden włącznik, bez menu i bez klawiatury. Musi działać bez internetu i bez zewnętrznego zasilania. Musi też samo się uruchamiać po włączeniu i samo „podnosić się” po błędach, bo hodowca nie będzie podłączał klawiatury, żeby je naprawiać.

## Wymagania funkcjonalne

@tab Wymagania funkcjonalne urządzenia
| Nr | Wymaganie |
|---|---|
| F1 | Urządzenie pokazuje na ekranie podgląd obrazu z kamery na żywo. |
| F2 | Po naciśnięciu spustu urządzenie wykonuje pomiar masy świni znajdującej się pod kamerą. |
| F3 | Jeżeli w kadrze jest kilka świń, urządzenie wybiera tę, która jest najbliżej środka kadru. |
| F4 | Wynik pomiaru jest pokazywany w kilogramach z dokładnością do 0,1 kg. |
| F5 | Urządzenie samo mierzy wysokość kamery nad podłogą i na tej podstawie przelicza piksele na centymetry. |
| F6 | Na ekranie widać obrys wykrytej świni oraz jej oś długości i szerokości, żeby operator mógł ocenić, czy pomiar jest poprawny. |
| F7 | Przełączenie włącznika w pozycję O usypia urządzenie (gasi ekran, wyłącza łączność, zmniejsza taktowanie procesora) i przerywa trwający pomiar. |
| F8 | Urządzenie uruchamia oprogramowanie samo po włączeniu zasilania. |
| F9 | Współczynniki przeliczania pola na masę można zmienić bez zmiany kodu (plik konfiguracyjny). |
| F10 | Oprogramowanie można przetestować bez kamery, na nagranym wcześniej filmie. |

## Wymagania niefunkcjonalne

@tab Wymagania niefunkcjonalne urządzenia
| Nr | Wymaganie |
|---|---|
| N1 | Błąd szacowania masy pojedynczej świni nie większy niż około 10% (cel: poniżej 5%). |
| N2 | Pomiar trwa nie dłużej niż kilka sekund od naciśnięcia spustu. |
| N3 | Urządzenie jest przenośne i zasilane z akumulatora, który można szybko wymienić. |
| N4 | Wszystkie obliczenia są wykonywane lokalnie, bez dostępu do internetu. |
| N5 | Błąd pojedynczej klatki (na przykład chwilowa awaria kamery) nie może trwale wyłączyć urządzenia – program ma się sam uruchomić ponownie. |
| N6 | Obudowa chroni elektronikę przed kurzem i przypadkowym uderzeniem i daje się wydrukować na drukarce 3D. |
| N7 | Koszt części jest niski w porównaniu z komercyjnymi systemami ważenia. |

## Ograniczenia przyjęte w projekcie

Przyjąłem kilka uproszczeń, które pozwoliły skończyć projekt w rozsądnym czasie:

- urządzenie waży jedną świnię naraz,
- zakładam, że kamera jest skierowana mniej więcej pionowo w dół, a podłoga jest płaska,
- masę szacuję z pola powierzchni rzutu, bez pełnego modelu trójwymiarowego zwierzęcia,
- wyniki pomiarów są wypisywane do dziennika programu, ale nie są jeszcze zapisywane w bazie danych,
- model sieci neuronowej trenowałem na nagraniach z jednego gospodarstwa, więc w innych warunkach (inne rasy, inne podłogi) może wymagać douczenia.

## Wcześniejsze podejścia

Ostateczna wersja urządzenia jest trzecim podejściem do problemu. Uważam, że warto je krótko opisać, bo pokazują, dlaczego wybrałem takie, a nie inne rozwiązania.

**Podejście 1** zakładało aplikację na telefon albo tablet. Hodowca miał przypiąć telefon do ciała i skanować świnie kamerą telefonu, a aplikacja internetowa (PWA) miała szacować masę. Szybko okazało się, że bez informacji o odległości od świni nie da się wiarygodnie przeliczyć pikseli na centymetry, a obraz z ręki jest pochylony pod różnymi kątami.

**Podejście 2** wykorzystywało kamerę OAK-D S2 i klasyczne przetwarzanie obrazu: progowanie Otsu, wybór największego konturu i pomiar wymiarów metodą PCA. Działało dobrze dla pojedynczej świni na ciemnej podłodze, ale gdy dwie świnie się stykały, błąd rósł do około 35%. Próbowałem też segmentować świnie wyłącznie z mapy głębi (wszystko, co jest wyżej od podłogi o więcej niż 5 cm, to świnia). Ta metoda również nie radziła sobie ze stykającymi się zwierzętami, a mapa głębi z kamery stereo ma „dziury” na gładkich i jednolitych powierzchniach.

**Podejście 3**, opisane w tej pracy, łączy kamerę OAK-D S2 (obraz kolorowy i głębię), sieć neuronową YOLOv8n-seg do segmentacji każdej świni osobno oraz pomiar PCA z podejścia 2. Mapa głębi służy już tylko do pomiaru odległości od podłogi, czyli do wyznaczenia skali.
