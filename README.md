# Makaron na uszy — kiosk zamówień

Obiektowy system zamówień dla restauracji włoskiej „Makaron na uszy”, działający jak
samoobsługowy kiosk. Projekt semestralny z przedmiotu Programowanie obiektowe II
(AHE w Łodzi, rok akademicki 2026/2027).

## Autorzy

| Imię i nazwisko          | Numer albumu |
|--------------------------|--------------|
| Marcin Grabowski         | 166989       |
| Jakub Matelski           | 167018       |
| Bartłomiej Białobrzewski | 165306       |

## Wymagania

- Python 3.10 lub nowszy
- zależności z pliku `requirements.txt` (Streamlit, pytest)

## Instalacja

Polecenia uruchamia się w katalogu projektu (tym, w którym leży ten plik).

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Uruchomienie aplikacji

```bash
streamlit run app.py
```

Aplikacja otworzy się w przeglądarce pod adresem <http://localhost:8501>.

Zakładki:

- **Zamówienie** — menu z dodatkami (cena aktualizowana przy każdej zmianie),
  koszyk, wybór rabatu lub kod promocyjny (np. `MAKARON10`, `AHE2026`),
  podsumowanie i złożenie zamówienia,
- **Kuchnia** — zamówienia do przygotowania,
- **Statystyki** — przychód, rabaty, sprzedane porcje,
- **Historia zamówień** — zawartość pliku `data/orders.jsonl`,
- **Dziennik zdarzeń** — zdarzenia zamówień w bieżącej sesji.

Kuchnia, statystyki i historia są wspólne dla wszystkich kart przeglądarki:
zamówienie złożone w jednej karcie widać w zakładce „Kuchnia” drugiej.
Historia zamówień jest zapisywana w katalogu `data/` (tworzony automatycznie;
inny katalog można wskazać zmienną środowiskową `MAKARON_DATA_DIR`).

## Uruchomienie testów

```bash
pytest
```

Konfiguracja testów znajduje się w `pytest.ini` (katalog `tests/`). Szczegółowy wynik
daje `pytest -v`.

## Struktura projektu

```
app.py                  punkt wejścia — zakładki interfejsu
ui/                     interfejs Streamlit: tylko wyświetla dane i wywołuje logikę
  state.py              tworzenie obiektów logiki, stan sesji, obiekty wspólne
  kiosk_view.py         menu, koszyk, rabat, składanie zamówienia
  backoffice_view.py    kuchnia, statystyki, historia, dziennik zdarzeń
makaron/                logika aplikacji, niezależna od biblioteki interfejsu
  menu.py               Extra, MenuItem, Menu — model menu i walidacja cen
  catalog.py            create_menu(), PROMO_CODES — dane restauracji
  money.py              zaokrąglanie i zapis kwot
  dish.py               Dish, BaseDish, ExtraDecorator, DishFactory — Dekorator, Fabryka
  cart.py               Cart, CartItem — koszyk
  discounts.py          DiscountStrategy i rabaty — Strategia
  order.py              Order, PlacedOrder, Kiosk — zamówienie (podmiot Obserwatora)
  observers.py          historia w pliku, ekran kuchni, statystyki, dziennik — Obserwatorzy
tests/                  testy jednostkowe (pytest) i testy integracyjne interfejsu
docs/DECYZJE.md         decyzje projektowe z uzasadnieniem
```
