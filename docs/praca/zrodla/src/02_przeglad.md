# Przegląd zagadnienia

## Tradycyjne metody ważenia świń

Najdokładniejszą metodą jest oczywiście ważenie na wadze. W chlewniach stosuje się wagi inwentarskie w postaci klatek lub platform, na które wprowadza się zwierzę. Nowoczesne wagi elektroniczne mają tensometryczne czujniki siły i potrafią uśrednić odczyt, nawet gdy zwierzę się rusza. Błąd takiego pomiaru to zwykle pojedyncze kilogramy albo mniej. Ograniczeniem nie jest więc dokładność, tylko czas i wysiłek. Każdą świnię trzeba przepędzić do wagi, a to wymaga pracy ludzi i powoduje stres zwierząt.

Drugą popularną metodą jest pomiar taśmą. Mierzy się obwód klatki piersiowej świni (tuż za przednimi nogami) i odczytuje masę z tabeli albo z podziałki wydrukowanej na taśmie. Metoda jest tania i szybka, ale wymaga podejścia do zwierzęcia i jego unieruchomienia, a wynik zależy od tego, jak mocno naciągnie się taśmę i w którym miejscu się ją przyłoży. Błąd sięga często kilkunastu procent.

Trzecią „metodą” jest ocena na oko. Doświadczony hodowca potrafi zaskakująco dobrze ocenić masę świni, ale taka ocena jest subiektywna, trudna do zapisania i nie da się jej sprawdzić.

## Bezdotykowe metody wizyjne

Pomysł, żeby szacować masę świni z obrazu, pojawił się w literaturze już w latach dziewięćdziesiątych. Brandl i Jørgensen [1] fotografowali świnie z góry i mierzyli na zdjęciach ich wymiary, a następnie budowali modele regresji wiążące te wymiary z masą. Pokazali, że samo pole powierzchni grzbietu widzianego z góry jest bardzo silnie skorelowane z masą zwierzęcia.

Wang i współautorzy [5] zbudowali system „walk-through”, czyli stanowisko, przez które świnia przechodzi, a kamera zawieszona nad przejściem robi zdjęcia. Do szacowania masy użyli sztucznej sieci neuronowej, której wejściem były wymiary wyliczone z obrazu. Kashiha i współautorzy [2] opisali system, który automatycznie śledził świnie w kojcu i szacował ich masę na podstawie pola powierzchni rzutu, osiągając średni błąd rzędu kilku kilogramów.

Później zaczęto wykorzystywać kamery głębi. Kongsro [3] użył kamery Microsoft Kinect, która oprócz zwykłego obrazu podaje odległość każdego punktu od kamery. Dzięki temu można zmierzyć nie tylko długość i szerokość świni, ale też jej wysokość, a więc w przybliżeniu objętość. Pezzuolo i współautorzy [4] również stosowali Kinecta do pomiaru wymiarów ciała świń bezpośrednio w budynku inwentarskim i uzyskiwali dobre dopasowanie masy szacowanej do rzeczywistej.

Wspólną cechą wszystkich tych prac jest podział zadania na trzy etapy:

1. wydzielenie zwierzęcia z tła (segmentacja),
2. pomiar wymiarów i pola powierzchni w jednostkach rzeczywistych (centymetrach),
3. przeliczenie wymiarów na masę za pomocą wzoru albo modelu wyznaczonego na zwierzętach o znanej masie.

Ten sam podział zastosowałem w swoim urządzeniu. Największą trudnością okazał się zawsze etap pierwszy, czyli poprawne oddzielenie świni od podłoża i od innych świń.

## Segmentacja obrazu metodami klasycznymi

Najprostszym sposobem wydzielenia obiektu z tła jest progowanie. Obraz zamienia się na skalę szarości i każdy piksel jaśniejszy od pewnego progu uznaje się za obiekt, a ciemniejszy za tło. Świnie rasy wielka biała są jasne, a podłoga w chlewni zwykle ciemna, więc progowanie wydaje się dobrym pomysłem. Próg można wyznaczyć automatycznie metodą Otsu [6]. Metoda ta przegląda wszystkie możliwe progi i wybiera ten, przy którym dwie powstałe grupy pikseli są najbardziej „zwarte”, czyli mają najmniejszą wariancję wewnątrz grupy.

Po progowaniu stosuje się zwykle operacje morfologiczne. Zamknięcie (dylatacja, a potem erozja) wypełnia małe dziury w obiekcie, a otwarcie (erozja, a potem dylatacja) usuwa drobne jasne plamki z tła. Następnie wyszukuje się kontury, czyli obrysy spójnych obszarów, i wybiera największy z nich.

Taka metoda ma kilka poważnych wad, które sprawdziłem w praktyce w pierwszej wersji projektu:

- dwie stykające się świnie dają jeden wspólny obszar, więc system „widzi” jedną bardzo dużą świnię i zawyża jej masę nawet o kilkadziesiąt procent,
- przy słabym świetle albo jasnej, zabrudzonej podłodze próg wypada w złym miejscu i część tła zostaje uznana za świnię,
- głowa, uszy i ogon mają inną jasność niż grzbiet, więc kontur bywa poszarpany.

Z tych powodów progowanie zostało w ostatecznej wersji oprogramowania tylko jako metoda zapasowa, używana wtedy, gdy sieć neuronowa nic nie znajdzie.

## Sieci neuronowe do wykrywania i segmentacji obiektów

Splotowe sieci neuronowe (ang. *convolutional neural networks*, CNN) uczą się rozpoznawać obiekty na podstawie przykładów. Zamiast ręcznie opisywać, jak wygląda świnia, pokazuje się sieci kilkaset zdjęć z zaznaczonymi świniami, a ona sama dobiera swoje parametry tak, żeby jak najlepiej odtwarzać te zaznaczenia.

Wyróżnia się kilka rodzajów zadań:

- **klasyfikacja** – sieć odpowiada, co jest na zdjęciu,
- **detekcja** – sieć zaznacza każdy obiekt prostokątną ramką,
- **segmentacja instancji** – sieć zaznacza każdy obiekt osobną maską z dokładnością do piksela.

Do pomiaru pola powierzchni potrzebna jest segmentacja instancji, bo ramka prostokątna zawiera też kawałki tła, a świnie stojące ukośnie wypełniają ją tylko częściowo. Ważne jest też słowo „instancji”: każda świnia dostaje osobną maskę, nawet jeśli dotyka sąsiedniej. To rozwiązuje główny problem metody progowania.

Najbardziej znanym modelem do segmentacji instancji jest Mask R-CNN [9]. Daje bardzo dobre wyniki, ale jest dość ciężki obliczeniowo. Ciekawą alternatywą jest model SAM (Segment Anything) [10], który potrafi wyciąć dowolny obiekt bez wcześniejszego uczenia, ale wymaga wskazania, co ma wyciąć, i na procesorze komputera jednopłytkowego działa zbyt wolno.

Rodzina modeli YOLO (*You Only Look Once*) [7] powstała z myślą o szybkim działaniu w czasie rzeczywistym. Sieć patrzy na obraz tylko raz i od razu przewiduje wszystkie obiekty, zamiast najpierw proponować obszary, a potem je sprawdzać. W wersji YOLOv8 firmy Ultralytics [8] dostępny jest wariant do segmentacji (*-seg*), który do każdej wykrytej ramki dokłada maskę obiektu. Maski są tworzone podobnie jak w modelu YOLACT [11]: sieć generuje zestaw kilkudziesięciu masek-prototypów dla całego obrazu, a dla każdego obiektu przewiduje współczynniki, z którymi te prototypy się sumuje.

YOLOv8 występuje w kilku rozmiarach: od najmniejszego *n* (nano) po największy *x*. Najmniejszy model do segmentacji ma około 3,4 mln parametrów i działa na zwykłym procesorze w czasie rzędu kilkudziesięciu milisekund na klatkę. Właśnie dlatego wybrałem wariant YOLOv8n-seg. Dodatkowym atutem jest wygodna biblioteka w Pythonie, która pozwala wytrenować model jednym poleceniem i uruchomić go w kilku linijkach kodu.

## Kamery stereowizyjne i pomiar głębi

Zwykła kamera daje obraz dwuwymiarowy. Żeby przeliczyć piksele na centymetry, trzeba znać odległość kamery od mierzonego obiektu. Można ją zmierzyć ręcznie, ale w urządzeniu trzymanym w ręce odległość zmienia się przy każdym pomiarze. Dlatego zastosowałem kamerę stereowizyjną, która sama mierzy odległość.

Kamera stereo ma dwa obiektywy rozstawione w pewnej odległości od siebie (tzw. baza). Ten sam punkt widziany przez lewy i prawy obiektyw wypada na obrazach w trochę innym miejscu. Przesunięcie to nazywa się dysparycją. Im bliżej znajduje się punkt, tym większa jest dysparycja. Znając bazę *B*, ogniskową *f* (w pikselach) i dysparycję *d*, odległość *Z* liczy się ze wzoru:

@eq Z = f · B / d

Wyznaczanie dysparycji dla każdego piksela jest zadaniem wymagającym obliczeniowo. Popularnym algorytmem jest SGM (*Semi-Global Matching*) [12]. W kamerach z rodziny OAK firmy Luxonis [16] obliczenia te wykonuje wbudowany procesor Intel Movidius Myriad X, więc komputer główny dostaje gotową mapę głębi i nie musi jej liczyć.

## Model kamery otworkowej

Do przeliczania pikseli na centymetry używam najprostszego modelu kamery, czyli modelu otworkowego (*pinhole*) [13]. Punkt odległy od kamery o *Z* centymetrów, przesunięty w bok o *X* centymetrów, pojawia się na obrazie w odległości *x* pikseli od środka:

@eq x = f · X / Z

Po przekształceniu dostajemy, ile centymetrów odpowiada jednemu pikselowi na płaszczyźnie odległej o *Z* od kamery:

@eq s = X / x = Z / f  [cm/px]

Wielkość *s* nazywam w dalszej części pracy **skalą**. Ogniskową *f* w pikselach odczytuje się z danych kalibracyjnych zapisanych fabrycznie w pamięci kamery OAK. Pole jednego piksela w centymetrach kwadratowych to *s²*. Wystarczy więc policzyć piksele maski świni i pomnożyć je przez *s²*, żeby otrzymać pole jej rzutu w cm².

Model zakłada, że kamera patrzy prostopadle na płaską powierzchnię. Jeżeli kamera jest przechylona, to części obrazu leżące dalej od kamery są „pomniejszone”, a bliższe „powiększone”. Właśnie dlatego na korpusie urządzenia umieściłem poziomicę, która pomaga operatorowi trzymać kamerę pionowo.

## Komputery jednopłytkowe w rolnictwie

Raspberry Pi to rodzina małych i tanich komputerów z procesorem ARM, które uruchamiają pełny system Linux. Najnowszy model, Raspberry Pi 5 [17], ma czterordzeniowy procesor Cortex-A76 taktowany zegarem 2,4 GHz, porty USB 3.0, dwa wyjścia HDMI oraz złącze GPIO z 40 pinami, do którego można podłączać przyciski i inne elementy elektroniczne. Moc obliczeniowa jest wystarczająca do uruchomienia małej sieci neuronowej na procesorze, a pobór mocy pozwala zasilić całość z akumulatora.

Uruchamianie obliczeń bezpośrednio na urządzeniu, bez wysyłania danych do chmury, nazywa się przetwarzaniem brzegowym (*edge computing*). W rolnictwie ma to duże znaczenie, bo w budynkach inwentarskich często nie ma dobrego zasięgu internetu, a urządzenie musi działać niezależnie.

## Podsumowanie przeglądu

Z przeglądu wynika, że bezdotykowe szacowanie masy świń na podstawie pola powierzchni rzutu jest metodą sprawdzoną i dającą błędy rzędu kilku procent. Większość opisanych systemów to jednak stanowiska stacjonarne, zamontowane nad przejściem albo nad kojcem, często z kamerą Kinect, której już się nie produkuje. Brakuje prostego, przenośnego urządzenia, które hodowca mógłby wziąć do ręki. Połączenie nowoczesnej sieci do segmentacji instancji, kamery stereo z wbudowanym procesorem i komputera Raspberry Pi 5 pozwala takie urządzenie zbudować niewielkim kosztem. Tym zająłem się w tej pracy.
