# Podsumowanie

## Co udało się zrobić

Celem pracy było zbudowanie przenośnego urządzenia do bezdotykowego szacowania masy świń. Cel ten został osiągnięty. Powstało urządzenie, które:

- ma postać ręcznego „drążka” z kamerą na końcu, rękojeścią pistoletową i ekranem, z obudową zaprojektowaną w programie Autodesk Fusion do druku 3D,
- jest zasilane z wymiennego akumulatora do elektronarzędzi,
- po naciśnięciu spustu w 4 sekundy mierzy wysokość kamery nad podłogą, wykrywa świnię siecią neuronową YOLOv8n-seg, mierzy jej pole, długość i szerokość i podaje szacowaną masę,
- działa w całości lokalnie, na Raspberry Pi 5, bez dostępu do internetu,
- samo uruchamia się po włączeniu, samo aktualizuje kod, gdy jest dostęp do sieci, i samo podnosi się po awariach,
- ma tryb uśpienia, włączany przełącznikiem.

W testach na pięciu świniach o masie 101–120 kg średni błąd szacowania masy wyniósł 6,3% (7,0 kg), a w bardziej wymagającym teście kalibracji krzyżowej 8,1%. To wynik porównywalny z rezultatami opisywanymi w literaturze dla metod opartych na polu rzutu i lepszy niż typowa dokładność pomiaru taśmą. Dla trzech z pięciu świń błąd nie przekroczył 5%.

## Wnioski

1. **Segmentacja instancji siecią neuronową rozwiązuje problem stykających się świń**, który był głównym ograniczeniem klasycznego progowania. Nawet mały model YOLOv8n-seg, wytrenowany na niecałych 200 oznaczonych świniach, wykrył świnię w ponad 95% klatek testowych.

2. **Pole rzutu jest lepszą podstawą do szacowania masy niż przybliżona objętość L·W²**. Metoda pola dała średni błąd 6,3%, a metoda „objętościowa” 16,3%.

3. **Pojedynczym klatkom nie można ufać**. Wyniki z pojedynczych klatek wahają się o kilkadziesiąt kilogramów, ale mediana albo wygładzona średnia z kilkunastu klatek jest stabilna. Pomiar musi trwać co najmniej kilka sekund.

4. **Główne ograniczenie metody to brak informacji o wysokości świni**. Dwie świnie o podobnym polu rzutu mogą mieć różną masę, jeśli jedna jest wyższa. Największe błędy wystąpiły właśnie dla świń „smukłych” z góry.

5. **Kamera stereo z fabryczną kalibracją znacznie upraszcza budowę urządzenia**. Program sam wyznacza skalę z ogniskowej zapisanej w kamerze i z odległości do podłogi, więc nie trzeba ręcznie kalibrować obiektywu ani pilnować stałej wysokości.

6. **Niezawodność wymaga tyle samo pracy co algorytm**. Najwięcej czasu przy uruchamianiu urządzenia zajęły nie problemy z rozpoznawaniem świń, tylko awarie kamery, autostart, aktualizacja kodu i okablowanie przycisków.

## Kierunki dalszego rozwoju

Urządzenie jest działającym prototypem, ale widzę kilka kierunków, w których warto je rozwijać.

**Wykorzystanie mapy głębi do pomiaru objętości.** Kamera OAK-D S2 mierzy odległość do każdego punktu, więc można policzyć wysokość grzbietu w każdym punkcie maski i zsumować ją do objętości. Taki pomiar uwzględniłby różnice w budowie świń, które dziś są główną przyczyną błędów. Kod do takiego pomiaru istnieje już w programie `waga.py` z wcześniejszego podejścia i można go połączyć z maskami z sieci neuronowej.

**Kalibracja na większej liczbie świń.** Zamiast jednego współczynnika warto dopasować model regresji (na przykład liniowy z wyrazem wolnym albo zależny od pola i wysokości) na kilkudziesięciu świniach w różnym wieku. Pozwoliłoby to ważyć także młodsze zwierzęta.

**Większy i bardziej zróżnicowany zbiór danych.** Nagrania z różnych gospodarstw, przy różnym oświetleniu i z różnymi rasami świń zwiększyłyby odporność sieci na nowe warunki.

**Zapis i eksport wyników.** Dziś wynik jest tylko wyświetlany i zapisywany w dzienniku. Przydałby się zapis do lokalnej bazy danych z datą i godziną oraz możliwość przesłania wyników do komputera hodowcy albo do chmury, gdy urządzenie ma dostęp do sieci.

**Identyfikacja zwierząt.** Połączenie pomiaru z odczytem numeru świni – z kolczyka RFID albo z namalowanego numeru rozpoznawanego przez kamerę – pozwoliłoby śledzić przyrosty każdej świni w czasie.

**Uruchamianie sieci na procesorze kamery.** Kamera OAK-D S2 ma własny procesor Myriad X przeznaczony do sieci neuronowych. Po przekonwertowaniu modelu do odpowiedniego formatu segmentacja mogłaby działać w kamerze, a Raspberry Pi zajmowałoby się tylko pomiarem i wyświetlaniem. Zwiększyłoby to liczbę przetwarzanych klatek na sekundę i zmniejszyło pobór energii.

**Kontrola pochylenia kamery.** Poziomicę można uzupełnić akcelerometrem, który mierzyłby pochylenie urządzenia i albo ostrzegał operatora, albo poprawiał wynik pomiaru o wpływ perspektywy.

**Ostrzeżenie o braku świni.** Metoda zapasowa Otsu potrafi „zważyć” jasny obiekt na pustej podłodze. Warto dodać sprawdzenie kształtu (na przykład stosunku długości do szerokości i pola w rozsądnym zakresie) i w razie wątpliwości wyświetlać ostrzeżenie zamiast wyniku.

Mimo tych ograniczeń uważam, że urządzenie pokazuje, że bezdotykowe ważenie świń da się dziś zrealizować niewielkim kosztem, z ogólnodostępnych podzespołów, w formie, którą hodowca może po prostu wziąć do ręki.
