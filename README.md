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

## Uruchomienie testów

```bash
pytest
```

Konfiguracja testów znajduje się w `pytest.ini` (katalog `tests/`). Szczegółowy wynik
daje `pytest -v`.

## Struktura projektu

```
app.py                  interfejs graficzny (Streamlit) — tylko wyświetla dane i wywołuje logikę
makaron/                logika aplikacji, niezależna od biblioteki interfejsu
  menu.py               Extra, MenuItem, Menu — model menu i walidacja cen
  catalog.py            create_menu() — dane menu restauracji
  dish.py               Dish, DishFactory — fabryka dań z dodatkami
  cart.py               Cart, CartItem — koszyk i wartość zamówienia
tests/                  testy jednostkowe (pytest) i test integracyjny interfejsu
```
