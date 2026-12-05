# Projekt sprzętowy

## Przegląd podzespołów

Urządzenie składa się z kilku gotowych modułów połączonych ze sobą przewodami i zamkniętych we wspólnej obudowie. Starałem się wybierać części łatwo dostępne w sklepach, tak żeby urządzenie dało się złożyć bez lutowania płytek drukowanych.

@tab Podzespoły urządzenia
| Podzespół | Model | Zadanie |
|---|---|---|
| Komputer | Raspberry Pi 5 w obudowie z radiatorem i wentylatorem (Armor Lite V5) | uruchamia oprogramowanie i sieć neuronową |
| Kamera | Luxonis OAK-D S2 | obraz kolorowy i mapa głębi |
| Ekran | monitor 7″, 1024×600, HDMI | podgląd i wynik pomiaru |
| Zasilanie | akumulator Parkside X20 V Team (20 V) | źródło energii |
| Przetwornica | moduł obniżający napięcie (step-down) do 5 V | zasilanie Raspberry Pi |
| Spust | przełącznik spustowy z elektronarzędzia | start pomiaru |
| Włącznik | przełącznik kołyskowy I/O | praca / uśpienie |
| Poziomica | poziomica pęcherzykowa okrągła | pomoc w trzymaniu kamery pionowo |
| Obudowa | elementy drukowane w 3D, drążek Ø20 mm, śruby i nakrętki | mocowanie wszystkiego razem |

## Komputer – Raspberry Pi 5

Raspberry Pi 5 jest sercem urządzenia. Wybrałem go z kilku powodów. Po pierwsze, ma wystarczającą moc, żeby w czasie kilkudziesięciu do kilkuset milisekund przetworzyć klatkę przez sieć YOLOv8n-seg. Po drugie, ma porty USB 3.0, przez które kamera OAK-D S2 może przesyłać obraz i głębię bez opóźnień. Po trzecie, ma wyjście HDMI dla ekranu i złącze GPIO dla przycisków. Po czwarte, działa na nim zwykły system Linux (Raspberry Pi OS oparty na Debianie), więc mogę używać tych samych bibliotek Pythona co na komputerze, na którym pisałem i testowałem kod.

Raspberry Pi 5 pod obciążeniem mocno się nagrzewa, dlatego umieściłem go w aluminiowej obudowie Armor Lite V5, która jest jednocześnie radiatorem i ma mały wentylator. Bez chłodzenia procesor po kilku minutach pracy sieci neuronowej obniżałby taktowanie, a pomiary trwałyby dłużej.

@fig photo_86b7b7aa.jpg | Raspberry Pi 5 w obudowie Armor Lite V5 zamontowany w korpusie urządzenia. U góry widoczne porty USB, po lewej złącze GPIO z podłączonymi przewodami przycisków, na dole przetwornica napięcia | full

## Kamera – Luxonis OAK-D S2

Kamera OAK-D S2 to moduł, który łączy w sobie kolorową kamerę o rozdzielczości 12 Mpx, parę monochromatycznych kamer do stereowizji oraz procesor Intel Movidius Myriad X [16]. Procesor ten sam liczy mapę głębi z pary kamer stereo i przesyła do komputera gotowy wynik. Mapa głębi jest wyrównana do obrazu kolorowego (opcja *depth align*), więc piksel o tych samych współrzędnych na obu obrazach odpowiada temu samemu punktowi w przestrzeni.

W programie odczytuję z kamery dwa strumienie:

- obraz kolorowy 1280×720 pikseli w formacie BGR – do wykrywania świni,
- mapę głębi 640×400 pikseli (wartości w milimetrach) – do pomiaru odległości od podłogi.

Rozdzielczość 1280×720 to kompromis. Wyższa rozdzielczość nie daje sieci YOLO więcej informacji, bo i tak przeskalowuje ona obraz do 640 pikseli, a niepotrzebnie obciąża procesor i łącze USB. Mała mapa głębi wystarcza, bo z całej mapy potrzebna jest tylko jedna liczba – odległość do podłogi.

Ważną zaletą kamer OAK jest to, że każda z nich jest fabrycznie skalibrowana. W pamięci kamery zapisane są parametry obiektywów, między innymi ogniskowa w pikselach. Program odczytuje ją przy starcie, więc nie trzeba samodzielnie kalibrować obiektywu za pomocą szachownicy.

Kamera jest podłączona do Raspberry Pi przewodem USB. Zalecane jest użycie portu USB 3.0 (niebieskiego) i krótkiego, dobrej jakości przewodu. W trakcie testów okazało się, że przy połączeniu przez port USB 2.0 kamera zdarzało się „zawiesić”. Opisuję to szerzej w rozdziale 11.

## Ekran

Do wyświetlania wyników użyłem monitora 7″ o rozdzielczości 1024×600 pikseli, podłączonego przez HDMI. Monitor jest zamontowany w korpusie pionowo, więc system operacyjny ma ustawiony obrót obrazu o 90°, a program rysuje interfejs o wymiarach 600×1024 pikseli. Większość ekranu zajmuje podgląd z kamery, a na dole jest wąski pasek z wysokością kamery nad podłogą i masą świni. Interfejs opisuję dokładniej w rozdziale 6.

## Zasilanie

Urządzenie ma być przenośne, więc potrzebowało akumulatora. Zamiast projektować własny pakiet ogniw, wykorzystałem akumulator do elektronarzędzi z systemu Parkside X20 V Team. Takie akumulatory są tanie, łatwo dostępne, mają wskaźnik naładowania, a do ich ładowania służy gotowa ładowarka. Co najważniejsze, akumulator można w kilka sekund wymienić na naładowany. Akumulator wsuwa się w uchwyt na dole rękojeści, tak samo jak w wiertarce.

Akumulator daje napięcie około 20 V, a Raspberry Pi potrzebuje 5 V. Dlatego między akumulatorem a komputerem znajduje się moduł przetwornicy impulsowej obniżającej napięcie (*step-down*). Przetwornica impulsowa ma dużo wyższą sprawność niż stabilizator liniowy, który przy takiej różnicy napięć zamieniałby większość energii na ciepło. Kamera i ekran są zasilane z portów Raspberry Pi.

Raspberry Pi 5 przy zasilaniu innym niż oficjalny zasilacz ogranicza prąd dostępny dla portów USB. Ponieważ kamera OAK-D S2 pobiera sporo prądu, w pliku konfiguracyjnym systemu `config.txt` ustawiłem opcję `usb_max_current_enable=1`, która zdejmuje to ograniczenie. Podczas testów sprawdziłem poleceniem `vcgencmd get_throttled`, że Raspberry Pi nie zgłasza spadków napięcia, a napięcie zasilania wynosiło około 5,1 V.

@fig power.png | Schemat zasilania i połączeń między podzespołami | wide

## Przyciski

Urządzenie ma dwa elementy sterujące.

**Spust** to przełącznik spustowy podobny do tych z wiertarek. Jest zamontowany w rękojeści tak, żeby naciskać go palcem wskazującym, jak w pistolecie. Naciśnięcie spustu uruchamia pomiar.

**Włącznik kołyskowy** z oznaczeniami I i O służy do usypiania urządzenia. W pozycji O gaśnie ekran, wyłączane są Wi-Fi i Bluetooth, a procesor przechodzi w tryb oszczędzania energii. Wybudzenie trwa około sekundy, bo system cały czas działa i nie trzeba go uruchamiać od nowa.

Oba przyciski są podłączone bezpośrednio do złącza GPIO Raspberry Pi. Jeden styk przycisku łączy się z pinem GPIO, a drugi z masą (GND). W programie włączony jest wewnętrzny rezystor podciągający (*pull-up*), więc gdy przycisk jest otwarty, pin ma stan wysoki (3,3 V), a gdy jest zwarty – stan niski (0 V). Dzięki temu nie są potrzebne żadne dodatkowe elementy elektroniczne.

@tab Podłączenie przycisków do złącza GPIO
| Przycisk | Przewód | Pin fizyczny | Funkcja pinu |
|---|---|---|---|
| Spust | pomarańczowy | 32 | GPIO12 |
| Spust | czarny | 34 | GND |
| Włącznik I/O | żółty | 13 | GPIO27 |
| Włącznik I/O | biały | 14 | GND |

Przy podłączaniu przycisków bardzo ważne jest poprawne liczenie pinów. Złącze GPIO ma dwa rzędy po 20 pinów. Pin 1 (3,3 V) leży w rogu złącza najdalej od portów USB, w rzędzie bliżej środka płytki. W tym rzędzie są piny nieparzyste, a w rzędzie przy krawędzi płytki parzyste. Pomyłka o jeden rząd może sprawić, że przycisk zewrze zasilanie 5 V do masy albo poda 5 V na pin, który toleruje tylko 3,3 V, co może uszkodzić komputer. Dlatego przygotowałem mapę pinów pokazaną na rysunku poniżej i trzymałem się jej przy montażu.

@fig piny_gpio.png | Mapa złącza GPIO Raspberry Pi 5 w położeniu takim jak w obudowie urządzenia, z zaznaczonymi pinami przycisków | full

Spust w rękojeści ma kilka par styków. Ważne było podłączenie przewodów do tych styków, które zwierają się przy naciśnięciu. Na rysunku poniżej widać spust podłączony do Raspberry Pi podczas testu na stole, zanim został zamontowany w obudowie.

@fig photo_4f61daa9.jpg | Test spustu na stole przed montażem w obudowie | full

@fig photo_2cb02898.jpg | Przewody przycisków podłączone do złącza GPIO w korpusie urządzenia | full

## Poziomica

Na górze korpusu, w miejscu, gdzie wchodzi drążek, zamontowana jest okrągła poziomica pęcherzykowa. Jest to najprostszy możliwy sposób, żeby operator wiedział, czy kamera patrzy pionowo w dół. Gdy pęcherzyk jest na środku, urządzenie jest trzymane w położeniu, dla którego zaprojektowano kąt pochylenia głowicy, a kamera patrzy pionowo w dół. Rozważałem użycie elektronicznego czujnika przyspieszenia (akcelerometru) i pokazywanie przechyłu na ekranie, ale poziomica nie wymaga zasilania ani programowania, a w tej roli sprawdza się wystarczająco dobrze.
