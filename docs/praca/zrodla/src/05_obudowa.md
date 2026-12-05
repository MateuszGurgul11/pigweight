# Projekt obudowy

## Założenia konstrukcyjne

Obudowa musiała spełnić kilka sprzecznych wymagań. Kamera powinna znaleźć się około metra nad grzbietem świni, więc urządzenie musiało być długie. Jednocześnie miało być lekkie i dobrze wyważone, bo operator trzyma je w jednej ręce. Ekran musiał być dobrze widoczny w trakcie pomiaru, a spust łatwo dostępny pod palcem. Elektronika musiała być osłonięta przed kurzem i uderzeniami, a akumulator łatwy do wymiany.

Ostatecznie wybrałem kształt przypominający długi „kij” z rękojeścią pistoletową na dole i głowicą z kamerą na górze. Taki układ jest znany z narzędzi ogrodowych i podbieraków, więc intuicyjny w obsłudze. Cięższe elementy (akumulator, komputer, ekran) znajdują się blisko dłoni, a na końcu drążka jest tylko lekka głowica z kamerą. Dzięki temu urządzenie nie „ciągnie” ręki w dół.

## Model w programie Autodesk Fusion

Obudowę zaprojektowałem w programie Autodesk Fusion. Model jest złożeniem kilku komponentów. Moje własne części mają nazwy z przedrostkiem GUR i numerem, a gotowe elementy kupowane (śruby, nakrętki, akumulator, przełączniki, ekran, poziomica) wstawiłem jako uproszczone bryły, żeby sprawdzić, czy wszystko się mieści.

Całe urządzenie ma wymiary około 130 × 179 × 1109 mm. Najdłuższy wymiar to długość od spodu akumulatora do końca głowicy z kamerą.

@tab Elementy modelu 3D obudowy (wymiary gabarytowe odczytane z modelu, w mm)
| Element | Rola | Wymiary [mm] |
|---|---|---|
| GUR-001-001 Obudowa sensora | głowica, w której mieści się kamera OAK-D S2 | 86 × 136 × 199 |
| GUR-001-002 Wieko sensora | pokrywa zamykająca kamerę w głowicy | 70 × 90 × 90 |
| GUR-001-003 Korpus | główna obudowa na Raspberry Pi, przetwornicę i ekran | 130 × 92 × 253 |
| GUR-001-004 Pokrywka | przednia pokrywa korpusu z oknem na ekran | 130 × 12 × 217 |
| GUR-001-005 Rękojeść | uchwyt pistoletowy ze spustem | 90 × 91 × 161 |
| Drążek | łączy korpus z głowicą | Ø20 × 500 |
| Display | ekran 7″ | 122 × 16 × 165 |
| Switch | włącznik kołyskowy I/O | 23 × 30 × 28 |
| Trigger | przełącznik spustowy | 23 × 63 × 37 |
| Poziomica | poziomica okrągła | 49 × 38 × 38 |
| Parkside X20 Halter A/B | adapter na akumulator | 70 × 78 × 17 |
| Battery pack | akumulator Parkside X20 V | 84 × 126 × 75 |
| Śruby i nakrętki | śruby Torx z łbem stożkowym, nakrętki kołpakowe | – |

@fig comp_views.png | Model 3D urządzenia w czterech widokach: a) aksonometria, b) widok z przodu, c) widok z boku – widoczne pochylenie głowicy, d) widok od strony operatora z ekranem i poziomicą | full

## Głowica z kamerą

Głowica (GUR-001-001) jest najbardziej złożoną częścią. Mieści kamerę OAK-D S2, a jej dolna ściana ma prostokątne okno, przez które patrzą obiektywy. Okno jest zamykane od środka wiekiem (GUR-001-002) przykręcanym czterema śrubami. Głowica jest pochylona względem drążka. Kąt dobrałem tak, żeby przy naturalnym trzymaniu urządzenia – z drążkiem wysuniętym skośnie do przodu nad kojec – kamera patrzyła w dół na grzbiet świni.

Na końcu głowicy znajduje się ucho. Pozwala powiesić urządzenie na haku, gdy nie jest używane, albo przypiąć do niego smycz zabezpieczającą. Głowica nakłada się na drążek tulejką, w której jest boczny otwór na śrubę ustalającą. Przewód USB kamery jest prowadzony wzdłuż drążka do korpusu.

@fig comp_head.png | Głowica z kamerą: a) widok ogólny z uchem, b) widok od spodu – okno kamery z obiektywami | wide

## Korpus z ekranem

Korpus (GUR-001-003) jest „pudełkiem”, w którym siedzi Raspberry Pi w obudowie z radiatorem, przetwornica napięcia i przewody. Ma boczne szczeliny wentylacyjne, przez które wentylator może wymieniać powietrze. Od strony operatora korpus jest zamknięty pokrywką (GUR-001-004) z oknem na ekran 7″. Pokrywka jest przykręcana śrubami, więc łatwo dostać się do środka. W korpusie zastosowałem wtapiane mosiężne tuleje gwintowane – są lepsze niż gwint wycinany bezpośrednio w plastiku, bo wytrzymują wielokrotne wkręcanie i wykręcanie śrub.

Na górze korpusu znajduje się gniazdo drążka i poziomica, a na dole włącznik kołyskowy oraz miejsce mocowania rękojeści.

@fig comp_body.png | Korpus: a) widok z boku ze szczelinami wentylacyjnymi, b) ekran, poziomica i włącznik w położeniu montażowym | wide

## Rękojeść i akumulator

Rękojeść (GUR-001-005) ma kształt pistoletowy i fakturę z drobnych wgłębień, które poprawiają chwyt, także w rękawicach. W górnej części rękojeści jest gniazdo na spust. Na dole znajduje się adapter (Parkside X20 Halter A i B), w który wsuwa się akumulator. Adapter odtwarza kształt prowadnic z elektronarzędzi, więc akumulator zatrzaskuje się tak samo jak w wiertarce. Rękojeść jest przykręcona do korpusu czterema śrubami.

@fig comp_grip.png | Rękojeść ze spustem i akumulatorem Parkside X20 V: a) widok ogólny, b) widok z boku | wide

@fig photo_19a82702.jpg | Spust zamontowany w wydrukowanej rękojeści – widoczne przewody sygnałowe i przewody zasilające od akumulatora | full

## Wykonanie

Części GUR-001-001 do GUR-001-005 są przeznaczone do druku 3D metodą FDM (osadzania topionego materiału). Kształty zaprojektowałem tak, żeby dało się je wydrukować z niewielką ilością podpór: duże płaskie powierzchnie leżą na stole drukarki, a otwory na śruby i tuleje gwintowane są prostopadłe do warstw. Zaokrąglone krawędzie zmniejszają ryzyko odklejania się wydruku od stołu i są przyjemniejsze w dotyku.

Do druku nadają się tworzywa odporne na podwyższoną temperaturę i wilgoć, na przykład PETG lub ASA. Zwykły PLA mięknie już w około 50–60 °C, a w samochodzie latem albo przy nagrzanym radiatorze Raspberry Pi taka temperatura może się zdarzyć.

Drążek jest gotowym elementem o średnicy 20 mm i długości 500 mm. Do połączeń użyłem śrub Torx z łbem stożkowym ze stali nierdzewnej oraz nakrętek kołpakowych, które nie mają ostrych krawędzi.

Model 3D jest dostępny w serwisie Autodesk pod adresem podanym w bibliografii [22].
