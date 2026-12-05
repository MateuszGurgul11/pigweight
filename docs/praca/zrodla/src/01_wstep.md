# Wstęp

## Motywacja

Masa ciała świni to jedna z najważniejszych informacji, jaką ma hodowca. Na jej podstawie ustala się dawki paszy, sprawdza tempo wzrostu, wybiera zwierzęta do sprzedaży i wychwytuje sztuki, które rosną gorzej od reszty stada. Tuczniki sprzedaje się zwykle w określonym przedziale masy, a każda świnia oddana za lekka albo za ciężka oznacza dla hodowcy mniejszy zysk. Dlatego w dobrze prowadzonym gospodarstwie świnie powinno się ważyć regularnie, a nie tylko raz przed sprzedażą.

W praktyce wygląda to różnie. Ważenie na tradycyjnej wadze inwentarskiej wymaga zagonienia zwierzęcia do klatki wagowej, odczekania aż się uspokoi, odczytania wyniku i wypuszczenia go z powrotem. Przy kilkuset sztukach zajmuje to wiele godzin pracy co najmniej dwóch osób. Do tego świnie źle znoszą takie zabiegi. Stres związany z przepędzaniem może obniżać przyrosty, a samo przepędzanie wiąże się z ryzykiem urazów zarówno dla zwierząt, jak i dla ludzi. Z tego powodu w wielu gospodarstwach masę szacuje się „na oko” albo za pomocą taśmy mierniczej, co daje wyniki obarczone sporym błędem.

Od kilkunastu lat rozwijają się metody bezdotykowe, w których masę zwierzęcia szacuje się na podstawie obrazu z kamery. Pomysł jest prosty: świnia o większej masie jest po prostu większa, więc jej sylwetka widziana z góry zajmuje większą powierzchnię. Jeżeli potrafimy dokładnie zmierzyć tę powierzchnię w centymetrach kwadratowych, to po odpowiednim skalibrowaniu można z niej z dobrym przybliżeniem wyliczyć masę. Problem polega na tym, że w prawdziwym chlewni nic nie jest idealne. Świnie stoją blisko siebie, często się stykają, podłoga jest brudna, oświetlenie bywa słabe, a zwierzęta się ruszają. Klasyczne metody przetwarzania obrazu, takie jak proste progowanie jasności, w takich warunkach często zawodzą.

Ostatnie lata przyniosły duży postęp w dziedzinie sieci neuronowych do rozpoznawania obiektów na obrazach. Modele takie jak YOLO potrafią w ułamku sekundy znaleźć na zdjęciu każdy obiekt danej klasy i obrysować go maską z dokładnością do piksela. Jednocześnie pojawiły się tanie i małe komputery, takie jak Raspberry Pi 5, które mają wystarczającą moc, żeby takie modele uruchamiać bez połączenia z internetem. To otworzyło drogę do zbudowania niewielkiego, przenośnego urządzenia, które hodowca może wziąć do ręki, przejść z nim między kojcami i zważyć świnie bez ich przepędzania.

Ta praca opisuje właśnie takie urządzenie. Nazwałem je roboczo **PigWeight**. Punktem wyjścia był prosty scenariusz: hodowca wchodzi do kojca z urządzeniem w ręce, kieruje kamerę na świnię, naciska spust i po kilku sekundach widzi na ekranie jej przybliżoną masę. Dzięki temu może szybko sprawdzić, które zwierzęta mają już masę odpowiednią do sprzedaży, i od razu oznaczyć je sprayem, bez zaganiania każdego z nich na wagę.

## Cel i zakres pracy

Celem pracy było zaprojektowanie i zbudowanie przenośnego urządzenia do bezdotykowego szacowania masy świń na podstawie obrazu z kamery umieszczonej nad zwierzęciem.

Na zakres pracy złożyły się:

- analiza sposobu używania urządzenia w gospodarstwie i określenie wymagań,
- dobór podzespołów: komputera, kamery, ekranu, zasilania i przycisków,
- zaprojektowanie obudowy w programie Autodesk Fusion i przygotowanie jej do druku 3D,
- przygotowanie zbioru zdjęć świń i wytrenowanie sieci neuronowej YOLOv8 do segmentacji sylwetek,
- napisanie oprogramowania w języku Python, które obsługuje kamerę, wykrywa świnię, mierzy jej wymiary, szacuje masę i pokazuje wynik na ekranie,
- przygotowanie sposobu kalibracji urządzenia, czyli przeliczania pikseli na centymetry oraz pola powierzchni na kilogramy,
- uruchomienie całości na Raspberry Pi tak, żeby urządzenie działało samo po włączeniu zasilania,
- przetestowanie systemu na nagraniach świń o znanej masie i ocena dokładności.

Praca nie obejmuje budowy systemu do zbierania danych w chmurze ani identyfikacji poszczególnych zwierząt (na przykład po kolczyku). Te elementy zostawiłem jako kierunki dalszego rozwoju.

## Układ pracy

Rozdział 2 opisuje, jak dziś waży się świnie i jakie metody bezdotykowe opisano w literaturze. Przedstawia też podstawowe pojęcia z przetwarzania obrazu i sieci neuronowych, z których korzystam w dalszej części. Rozdział 3 zawiera założenia projektowe i wymagania, które postawiłem urządzeniu. W rozdziale 4 opisuję dobór sprzętu i sposób połączenia podzespołów, a w rozdziale 5 projekt obudowy przygotowany w programie Autodesk Fusion. Rozdział 6 przedstawia architekturę oprogramowania, a rozdział 7 sam algorytm pomiaru, czyli to, w jaki sposób z obrazu otrzymujemy kilogramy. Rozdział 8 dotyczy przygotowania danych i treningu sieci neuronowej. W rozdziale 9 opisuję kalibrację urządzenia. Rozdział 10 zawiera wyniki testów, a rozdział 11 opis problemów, na które natrafiłem w trakcie pracy, i sposobów ich rozwiązania. Pracę kończy podsumowanie z propozycjami dalszego rozwoju. W załącznikach umieściłem najważniejsze fragmenty kodu oraz instrukcję uruchomienia urządzenia.
