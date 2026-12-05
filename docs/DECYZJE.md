# Etap 3 — decyzje projektowe (dla zespołu)

Ten dokument tłumaczy, **co** zbudowaliśmy w etapie 3, **dlaczego tak**, i **co
odrzuciliśmy**. Na obronie każdy z nas odpowiada za cały projekt, więc warto
przeczytać całość, nie tylko swoją część. Na końcu jest lista pytań, które
prowadzący prawdopodobnie zada, razem z odpowiedziami.

Sprawozdanie (rozdział 3) mówi to samo krócej i bardziej formalnie.

---

## 1. Mapa kodu po etapie 3

```
makaron/                 logika — zero importów Streamlit (pilnuje tego test)
  menu.py                Extra, MenuItem, Menu                 (bez zmian)
  catalog.py             create_menu(), PROMO_CODES            (+ dodatki, kody)
  money.py               round_money(), format_pln()           NOWE
  dish.py                Dish ← BaseDish, DishDecorator ← ExtraDecorator,
                         DishFactory                           DEKORATOR
  cart.py                Cart, CartItem                        (bez zmian)
  discounts.py           DiscountStrategy + 6 rabatów          STRATEGIA
  order.py               Order (podmiot), OrderObserver, PlacedOrder, Kiosk
  observers.py           OrderHistoryFile, KitchenDisplay,
                         SalesStatistics, EventLog             OBSERWATORZY
ui/                      interfejs Streamlit (tylko wyświetla i woła logikę)
  state.py               składanie obiektów, stan sesji, obiekty wspólne
  kiosk_view.py          menu, koszyk, rabat, składanie zamówienia
  backoffice_view.py     kuchnia, statystyki, historia, dziennik
app.py                   punkt wejścia: zakładki
tests/                   85 przypadków (60 funkcji)
data/orders.jsonl        historia zamówień (tworzona w czasie działania, poza gitem)
```

Przepływ jednego kliknięcia „Dodaj do koszyka”:

```
ui/kiosk_view  ──create(nazwa, dodatki)──▶  DishFactory ──▶ BaseDish owinięty w ExtraDecorator-y
      │
      └──order.add(dish, n)──▶ Order ──▶ Cart.add
                                 └──▶ każdy OrderObserver.on_item_added(...)
```

---

## 2. Dekorator — dodatki

### Co jest czym

| Rola we wzorcu | Klasa | Co robi |
|---|---|---|
| Komponent (interfejs) | `Dish` (ABC) | `item`, `extras`, `unit_price` — tylko to widzi koszyk, rabaty i UI |
| Komponent konkretny | `BaseDish` | danie z menu bez dodatków, cena = cena z menu |
| Dekorator bazowy | `DishDecorator` | trzyma `inner: Dish` i przekazuje mu wszystkie wywołania |
| Dekorator konkretny | `ExtraDecorator` | dokłada jeden dodatek: `extras + (extra,)`, `cena + dopłata` |

Margherita z oliwkami i boczkiem to w pamięci:
`ExtraDecorator(ExtraDecorator(BaseDish(Margherita), Oliwki), Boczek)`.
Cena liczy się „od środka”: 30 → +3 → +6 = 39 zł.

### Dlaczego tak

* **Problem, który rozwiązuje:** gdyby każda kombinacja była klasą, to dla pizzy
  z 8 dodatkami (każdy wybrany albo nie) mielibyśmy 2⁸ = 256 klas na *jedną*
  pizzę, czyli ok. 1800 klas dla 7 dań głównych (plus desery). Dodanie
  dziewiątego dodatku podwaja tę liczbę. Dekorator zamienia mnożenie klas na
  składanie obiektów w czasie działania.
* **`Dish` stał się abstrakcyjny, ale jego interfejs się nie zmienił**
  (`item`, `extras`, `unit_price`). Dzięki temu `Cart`, testy z etapu 2 i
  interfejs przeszły **bez żadnej zmiany**: wszystkie 25 testów z etapu 2
  przechodziło od razu po refaktoryzacji. To praktyczny dowód LSP: każdy
  dekorator może stać tam, gdzie wcześniej stało zwykłe danie.
* **Dekoratory są `frozen` dataclassami** — dwa tak samo skomponowane dania są
  równe (`==`) i mają ten sam hash. Koszyk dalej łączy identyczne warianty w
  jedną pozycję (słownik `Dish → liczba porcji` z etapu 2 działa bez zmian).
* **Fabryka układa dodatki w kolejności z menu**, więc „oliwki + boczek” i
  „boczek + oliwki” dają identyczny łańcuch dekoratorów, a więc jedną pozycję
  w koszyku.
* **Jedna klasa `ExtraDecorator` na wszystkie dodatki, a nie klasa na dodatek**
  (`CheeseDecorator`, `BaconDecorator`…). Wszystkie nasze dodatki zachowują się
  identycznie (dokładają nazwę i dopłatę) i różnią się tylko danymi. 11 klas
  różniących się jedną liczbą to duplikacja; nowy dodatek to wpis w
  `catalog.py`, a nie nowa klasa. `DishDecorator` jest osobną klasą bazową po
  to, żeby dodatek o *innym zachowaniu* (np. „duża porcja +50% ceny bazowej”)
  był nową podklasą nadpisującą tylko `unit_price`.

### Reguła „każdy dodatek raz”

Sam dekorator pozwala nałożyć ten sam dodatek dwa razy (jest na to test:
podwójny ser ręcznie). Zakaz siedzi w fabryce, bo to reguła biznesowa lokalu,
a nie ograniczenie wzorca. W kiosku są checkboxy; „podwójny ser” byłby osobną
pozycją z własną ceną. Jeśli kiedyś zechcemy pozwolić na powtórzenia, zmiana
dotyczy jednego `if` w `DishFactory.create`.

### Odrzucone

* **Lista dodatków w `Dish` + suma** (jak w etapie 2) — działa, ale to nie jest
  Dekorator, a instrukcja etapu go wymaga. Uczciwie: przy dodatkach różniących
  się tylko ceną oba podejścia liczą to samo. Przewagą Dekoratora jest
  otwartość na dodatki o innym zachowaniu bez zmiany `Dish`.
* **Klasa na dodatek** — patrz wyżej.

### Dodatki w menu

8 do makaronów i pizzy: grana padano, mozzarella, pieczarki, suszone pomidory,
oliwki, boczek, rukola, papryczka chili. 3 do deserów: bita śmietana, sos
czekoladowy, świeże owoce. Przystawki są bez dodatków. Ceny starych 5 dodatków
się nie zmieniły, więc przykłady z etapów 1–2 (38 zł, 76 zł) są nadal prawdziwe.

---

## 3. Strategia — rabaty

### Co jest czym

| Rola | Klasa | Wartość rabatu |
|---|---|---|
| Strategia (interfejs) | `DiscountStrategy` (ABC): `label`, `amount_for(lines)` | — |
| | `NoDiscount` | 0 |
| | `PercentageDiscount` | wspólny kod rabatów procentowych |
| | `StudentDiscount` | 10% |
| | `LecturerDiscount` | 15% |
| | `SecondPizzaHalfPrice` | tańsza pizza z każdej pary za pół ceny (z dodatkami) |
| | `LargeOrderDiscount` | −20 zł od 150 zł |
| | `PromoCodeDiscount` | % z kodu (`MAKARON10` → 10%, `AHE2026` → 20%) |
| Kontekst | `Order` | trzyma jedną strategię i woła `amount_for` |

Kod liczący kwotę do zapłaty (`Order.discount_amount` i `Order.total`):

```python
return min(self._discount.amount_for(self.lines), self.subtotal)
```

Nie ma tu żadnego `if`/`isinstance` na rodzaj rabatu. `min` tylko pilnuje, żeby
rabat nie był większy od wartości koszyka (dla każdego rabatu tak samo).

### Jak dodać nowy rabat (np. „happy hours −5 zł”)

```python
@selectable
class HappyHours(DiscountStrategy):
    label = "Happy hours (−5 zł)"

    def amount_for(self, lines):
        return Decimal("5.00")
```

To wszystko. `@selectable` dopisuje klasę do listy w kiosku, a `Order`, UI i
pozostałe rabaty się nie zmieniają. Test `test_new_discount_works_without_changing_order_code`
robi dokładnie to.

### Decyzje

* **Strategia dostaje pozycje koszyka, a nie samą kwotę.** Gdyby `amount_for`
  dostawało tylko sumę, „druga pizza za pół ceny” byłaby niemożliwa (rabat
  zależy od tego, *co* jest w koszyku). Szerszy interfejs od początku chroni nas
  przed zmianą interfejsu przy pierwszym ciekawszym rabacie.
* **Jeden rabat na zamówienie, bez łączenia.** Tak jest w prawdziwych lokalach,
  a łączenie rabatów wymaga reguł kolejności (najpierw procent, potem kwota?),
  które nie są nam potrzebne. Gdyby były: wzorzec Kompozyt —
  `CombinedDiscount(DiscountStrategy)` z listą strategii, bez zmian w `Order`.
* **Rejestr `@selectable` zamiast listy w UI.** Gdyby UI miało listę
  `[NoDiscount(), StudentDiscount(), …]`, każdy nowy rabat oznaczałby zmianę UI.
  Instrukcja wprost mówi „bez zmian w istniejącym kodzie”.
* **Kod promocyjny jest osobnym polem w UI, a nie pozycją listy.** Potrzebuje
  danych od klienta (tekstu), więc nie da się go utworzyć bez parametrów. To
  jedyne miejsce, w którym UI „wie” o konkretnym rabacie, i jest to wiedza o
  *formularzu*, a nie o liczeniu kwot.
* **Błędny kod = wyjątek w konstruktorze** (`InvalidPromoCodeError`). Obiekt z
  błędnym kodem w ogóle nie powstaje, więc zamówienie nie może dostać
  „połowicznego” rabatu. UI łapie wyjątek, pokazuje komunikat, a dotychczasowy
  rabat zostaje (testy to sprawdzają). Kody są niewrażliwe na wielkość liter i
  spacje.
* **Zaokrąglanie `ROUND_HALF_UP` do grosza w jednym miejscu** (`money.round_money`).
  Rabat procentowy daje ułamki groszy (15% z 17,00 = 2,55; 15% z 17,01 =
  2,5515). Zaokrąglamy *rabat*, a nie sumę, więc paragon zawsze się zgadza:
  wartość − rabat = do zapłaty.
* **`if` wewnątrz strategii jest w porządku**: `LargeOrderDiscount` sprawdza
  „czy suma ≥ 150”. To logika *tego* rabatu. Zakazane jest sprawdzanie
  *rodzaju* rabatu w kodzie, który z rabatów korzysta.

### Odrzucone

* `if discount_type == "student": … elif …` w `Order`. Dokładnie tego zabrania
  instrukcja: każdy nowy rabat zmienia `Order` (łamie OCP).
* Rabat jako liczba procentowa w `Order` — nie obsłuży kwotowych ani
  „drugiej pizzy”.

---

## 4. Zamówienie i składanie

### Co jest czym

* **`Order`** — bieżące zamówienie: koszyk (kompozycja — `Order` *ma* `Cart`),
  rabat i lista obserwatorów. Liczy `subtotal`, `discount_amount`, `total`.
* **`PlacedOrder`** — niezmienny „paragon”: numer, data i godzina, pozycje,
  nazwa rabatu i kwoty *zamrożone w chwili złożenia*.
* **`Kiosk`** — prowadzi kolejne zamówienia jednego klienta/stanowiska: nadaje
  numer i czas, podłącza obserwatorów do każdego nowego zamówienia, po
  złożeniu zaczyna nowe, puste zamówienie.

### Decyzje

* **`Cart` został jak był, a `Order` go opakowuje.** Koszyk to tylko
  kolekcja porcji (SRP), a zamówienie dokłada cykl życia, rabat i
  powiadomienia. Wszystkie testy koszyka z etapu 2 dalej obowiązują.
* **Po złożeniu `Order` jest zablokowany** (`OrderAlreadyPlacedError` przy
  `add`/`remove`/`set_discount`/`place`), a do świata wychodzi `PlacedOrder`
  (frozen dataclass z krotkami). Niezmienność jest więc wymuszona na dwóch
  poziomach. Nawet gdyby ktoś trzymał referencję do starego `Order`, nic nie
  zmieni.
* **Kwoty w `PlacedOrder` są skopiowane, a nie liczone na żądanie.** Paragon
  ma pokazywać to, co klient zapłacił, nawet gdyby kiedyś zmieniły się ceny
  albo zasady rabatu.
* **Numer i czas nadaje `Kiosk`, a nie `Order`.** Zamówienie nie musi wiedzieć,
  skąd się biorą numery. W testach podajemy stały zegar (`FakeClock`) i własną
  sekwencję numerów, więc testy są deterministyczne.
* **Numer pobieramy dopiero po walidacji.** Próba złożenia pustego zamówienia
  nie „zjada” numeru (jest test).
* **Numeracja przeżywa restart serwera**: start = ostatni numer z pliku
  historii + 1.
* **Pusty koszyk:** przycisk jest nieaktywny *i* logika rzuca
  `EmptyOrderError`. UI to wygoda, a reguła siedzi w logice (testowalna bez UI).
* **Nowe zamówienie zaczyna się bez rabatu.** Rabat studencki dotyczy
  klienta, a następny klient przy kiosku to ktoś inny.

---

## 5. Obserwator — powiadomienia

### Co jest czym

* **Podmiot:** `Order` — `attach`, `detach`, `_notify`.
* **Interfejs obserwatora:** `OrderObserver` z czterema metodami-zdarzeniami:

| Zdarzenie | Metoda | Kiedy |
|---|---|---|
| dodanie pozycji | `on_item_added(order, dish, quantity)` | po udanym `Order.add` |
| usunięcie pozycji | `on_item_removed(order, dish)` | po udanym `Order.remove` |
| zmiana rabatu | `on_discount_changed(order, discount)` | po `Order.set_discount` |
| złożenie | `on_order_placed(placed)` | po `Order.place` |

* **Obserwatorzy** (każdy robi coś innego, „obok” zamówienia):

| Obserwator | Reaguje na | Robi | Gdzie widać efekt |
|---|---|---|---|
| `OrderHistoryFile` | złożenie | dopisuje linię JSON do `data/orders.jsonl` | plik + zakładka „Historia zamówień” |
| `KitchenDisplay` | złożenie | kolejka do przygotowania, *bez cen*, przycisk „Wydane” | zakładka „Kuchnia” |
| `SalesStatistics` | złożenie, usunięcie | przychód, średnia, rabaty, sprzedane porcje, co klienci usuwają z koszyka | zakładka „Statystyki” |
| `EventLog` | wszystkie 4 | dziennik zdarzeń z godziną | zakładka „Dziennik zdarzeń” |

### Jak dodać nowego obserwatora (np. wydruk paragonu PDF w etapie 4)

1. Klasa dziedzicząca po `OrderObserver`, nadpisująca tylko potrzebne metody:
   ```python
   class ReceiptPrinter(OrderObserver):
       def on_order_placed(self, placed):
           ...  # fpdf2 → paragon_<nr>.pdf
   ```
2. Dopisanie jej do listy `observers=[...]` w `ui/state.py`.

`Order` się nie zmienia, bo zna tylko `OrderObserver`. Test
`test_order_does_not_know_concrete_observers` sprawdza, że `order.py` nie
importuje modułu z obserwatorami.

### Decyzje

* **Metoda na zdarzenie zamiast jednego `update(event)`.** Przy jednym
  `update` każdy obserwator robiłby `if isinstance(event, OrderPlaced): …`,
  czyli sprawdzanie typów, którego unikamy przy rabatach. Puste domyślne metody
  w `OrderObserver` sprawiają, że kuchnia implementuje tylko `on_order_placed`
  i nie musi wiedzieć, że istnieje zdarzenie „zmiana rabatu”. Koszt: nowe
  zdarzenie wymaga nowej metody w `OrderObserver`. Ponieważ ma ona domyślną
  pustą implementację, istniejący obserwatorzy się nie psują.
* **Kolejność zdarzeń: najpierw zmiana, potem powiadomienie.** Nieudana
  operacja (zła liczba porcji, usuwanie czegoś, czego nie ma) nie wysyła
  powiadomienia (jest test).
* **Obserwatorzy robią prawdziwą pracę, a nie odświeżają ekranu.** Streamlit i
  tak rysuje wszystko od nowa po każdym kliknięciu (ostrzeżenie w instrukcji).
  Każdy z czterech ma inne zadanie i inne dane: kuchnia nie widzi cen, a
  statystyki nie widzą dodatków.
* **Kuchnia, statystyki, historia i numeracja są wspólne dla wszystkich kart
  przeglądarki** (`@st.cache_resource` w `ui/state.py`). Lokal ma jedną kuchnię.
  Otwórz aplikację w dwóch kartach: zamówienie złożone w jednej pojawi się w
  „Kuchni” drugiej. Dziennik zdarzeń jest osobny dla każdej sesji (to dziennik
  *tego* kiosku).
* **Zapis historii potwierdza przyjęcie zamówienia.** Kiosk przekazuje metodę
  `OrderHistoryFile.on_order_placed` jako `confirm_order`. Dopiero po jej
  powodzeniu `Order` blokuje koszyk i powiadamia kuchnię, statystyki i dziennik.
  Błąd zapisu pozostawia koszyk i rabat do edycji. Ponowienie pobiera nowy numer.
  Wyjątek pozostałego obserwatora trafia do logu serwera, a następni obserwatorzy
  nadal otrzymują zdarzenie.
* **Historia jako JSON Lines.** Pod wspólną blokadą plik jest kopiowany do pliku
  tymczasowego z nową linią, a następnie atomowo podmieniany. Przy błędzie zapisu
  dotychczasowe rekordy pozostają dostępne. Kwoty zapisujemy jako tekst.

### Ograniczenia, które znamy (i świadomie zostawiamy)

* Statystyki i kuchnia są w pamięci. Po restarcie serwera znikają (historia w
  pliku zostaje). Do rozważenia: odbudowa statystyk z pliku przy starcie.
* Blokada historii obejmuje sesje jednego procesu Streamlit. Osobne procesy
  wymagałyby wspólnej numeracji i koordynacji zapisów. Koszt skopiowania
  historii rośnie wraz z jej rozmiarem.
* Powiadomienia kuchni, statystyk i dziennika są wykonywane w pamięci.
  Serwer zapisuje wyjątek w logu, ale nie ponawia wysyłki do tego obserwatora.

---

## 6. Interfejs

* `app.py` został punktem wejścia (README bez zmian), a kod UI jest w `ui/`,
  bo jeden plik miałby ~350 linii i mieszał kiosk z zapleczem.
* Wszystkie akcje przycisków to **callbacki `on_click`** (poprawka z etapu 2).
  Streamlit wywołuje je *przed* ponownym narysowaniem, więc można w nich
  wyczyścić formularz i zostawić komunikat. Bez `st.rerun()`.
* Wszystkie kwoty przez `money.format_pln` → „38,00 zł”.
  W podglądzie i w koszyku wartość pozycji pochodzi z `CartItem.subtotal`.
* Po złożeniu: zielony komunikat z numerem, datą, godziną i kwotą. Koszyk,
  rabat i pole kodu wracają do stanu początkowego.

## 7. Poprawki po etapie 2 (zawarte w tym PR)

1. Komunikat „Dodano do koszyka” się nie pokazywał (`st.rerun()` zaraz po
   `st.success`).
2. Liczba porcji przechodziła na następne danie (wspólne pole bez klucza).
3. Formularz (porcje, dodatki) nie czyścił się po dodaniu.
4. Kwoty z kropką zamiast przecinka.
5. Podgląd i koszyk powielały wzór na wartość pozycji z modelu.

Do każdej poprawki jest test regresyjny w `tests/test_app.py`.
**Jeśli prowadzący przekazał uwagi do etapu 2, trzeba je tu dopisać i nanieść.**

---

## 8. Proponowany podział (zgodny z ustaleniami z etapu 1)

Kod jest napisany w całości, żeby mieć działającą bazę. Proponuję, żeby każdy
**przejął i przejrzał** swoją część: przeczytał kod, zadał pytania w PR,
poprawił, co uzna za stosowne, i był w stanie to obronić.

| Osoba | Obszar z etapu 1 | Część etapu 3 |
|---|---|---|
| Marcin | model, logika zamówień, ceny | Dekorator (`dish.py`, dodatki w `catalog.py`), Strategia (`discounts.py`), `Order`/`Kiosk` (`order.py`), `money.py` |
| Jakub | interfejs Streamlit | `ui/` (kiosk, rabat, składanie, widoki zaplecza), `app.py` |
| Bartek | testy, PDF, sprawozdanie | Obserwatorzy (`observers.py`), testy, README, sprawozdanie, ten dokument |

---

## 9. Ściąga na obronę — pytania i odpowiedzi

**Gdzie jest Dekorator i po co, skoro cena to i tak suma?**
`dish.py`: `ExtraDecorator` opakowuje `Dish`. Suma wychodzi ta sama, ale bez
Dekoratora albo mamy klasę na każdą kombinację (2⁸ na pizzę), albo `Dish` musi
znać wszystkie rodzaje dodatków. Z Dekoratorem dodatek o nowym zachowaniu to
nowa podklasa `DishDecorator`, bez ruszania `Dish`, `Cart` i UI.

**Czemu jedna klasa dekoratora, a nie klasa na każdy dodatek?**
Bo dodatki różnią się tylko danymi (nazwa, cena). Klasa na dodatek to
duplikacja, a nowy dodatek wymagałby programisty zamiast wpisu w katalogu.

**Pokaż, że koszyk nie wie o dekoratorach.**
`cart.py` się nie zmienił od etapu 2, a jego testy przechodzą. Koszyk używa
tylko `dish.unit_price`.

**Jak dodać nowy rabat? Co się zmienia?**
Nowa klasa z `@selectable` w `discounts.py`. Nic więcej. Test robi to w locie
klasą `HappyHours`.

**Przecież w `LargeOrderDiscount` jest `if`.**
To warunek *tego* rabatu (próg kwoty). Instrukcja zabrania sprawdzania
*rodzaju* rabatu w kodzie liczącym kwotę do zapłaty, czyli w `Order`. Tam nie
ma żadnego `if`.

**A UI nie sprawdza rodzaju rabatu?**
Lista rabatów pochodzi z rejestru. Kod promocyjny ma osobne pole, bo
potrzebuje tekstu od klienta. UI nie liczy żadnej kwoty.

**Co się dzieje przy błędnym kodzie?**
Konstruktor `PromoCodeDiscount` rzuca `InvalidPromoCodeError`, UI pokazuje
komunikat, a zamówienie zostaje z poprzednim rabatem.

**Kto jest podmiotem, kto obserwatorem, skąd zamówienie wie o kuchni?**
Podmiot: `Order`. Obserwatorzy: 4 klasy w `observers.py`. Zamówienie nie wie o
kuchni. Ma listę `OrderObserver` i woła ich metody. Konkretne obiekty podpina
`Kiosk`, a listę tworzy `ui/state.py`.

**Czemu obserwator nie odświeża ekranu?**
W Streamlit nie ma potrzeby, bo każde kliknięcie rysuje stronę od nowa.
Obserwatorzy robią pracę, której zamówienie robić nie powinno (SRP): plik,
kuchnia, statystyki.

**Czy złożone zamówienie da się zmienić?**
Nie. `Order` rzuca `OrderAlreadyPlacedError`, a `PlacedOrder` jest frozen
(`FrozenInstanceError`). Oba przypadki mają testy.

**Skąd numer zamówienia?**
Z `Kiosk` (sekwencja `itertools.count`), startującej od ostatniego numeru w
historii + 1. Pobierany dopiero po walidacji, więc puste zamówienie nie
marnuje numeru.

**Czemu `Decimal`, a nie `float`?**
Bo 1,10 + 2,20 ≠ 3,30 we float. Rabaty procentowe zaokrąglamy do grosza
`ROUND_HALF_UP`.

**SOLID w skrócie:**
S — każda klasa ma jedno zadanie (np. kuchnia nie liczy pieniędzy);
O — nowe dodatki/rabaty/obserwatorzy bez zmian w istniejącym kodzie;
L — każdy dekorator zastępuje `Dish`, każda strategia `DiscountStrategy`;
I — obserwator nadpisuje tylko potrzebne zdarzenia; strategia ma 2 składowe;
D — `Order` zależy od abstrakcji `DiscountStrategy` i `OrderObserver`, a
konkretne obiekty wstrzykuje `Kiosk`/`ui/state.py`.
