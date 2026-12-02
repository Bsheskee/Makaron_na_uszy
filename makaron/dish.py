"""Dania zamawiane przez klienta — wzorzec Dekorator i fabryka dań."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from .menu import Extra, Menu, MenuItem


class Dish(ABC):
    """Komponent Dekoratora: jedna porcja dania, którą można zamówić.

    Klient kodu (koszyk, rabaty, interfejs) zna tylko ten interfejs
    i nie wie, ile dodatków „owinięto” wokół dania bazowego.
    """

    @property
    @abstractmethod
    def item(self) -> MenuItem:
        """Pozycja menu, od której zaczęto komponowanie dania."""

    @property
    @abstractmethod
    def extras(self) -> tuple[Extra, ...]:
        """Dodatki w kolejności nakładania."""

    @property
    @abstractmethod
    def unit_price(self) -> Decimal:
        """Cena jednej porcji razem z dodatkami."""

    @property
    def label(self) -> str:
        """Opis do koszyka, kuchni i dziennika, np. „Margherita + Oliwki”."""
        names = ", ".join(extra.name for extra in self.extras)
        return f"{self.item.name} + {names}" if names else self.item.name


@dataclass(frozen=True)
class BaseDish(Dish):
    """Komponent konkretny: danie z menu bez dodatków."""

    menu_item: MenuItem

    @property
    def item(self) -> MenuItem:
        return self.menu_item

    @property
    def extras(self) -> tuple[Extra, ...]:
        return ()

    @property
    def unit_price(self) -> Decimal:
        return self.menu_item.price


@dataclass(frozen=True)
class DishDecorator(Dish):
    """Dekorator bazowy: opakowuje inne danie i przekazuje mu wywołania.

    Podklasa nadpisuje tylko to, co zmienia (np. cenę i listę dodatków).
    """

    inner: Dish

    @property
    def item(self) -> MenuItem:
        return self.inner.item

    @property
    def extras(self) -> tuple[Extra, ...]:
        return self.inner.extras

    @property
    def unit_price(self) -> Decimal:
        return self.inner.unit_price


@dataclass(frozen=True)
class ExtraDecorator(DishDecorator):
    """Dekorator konkretny: dokłada jeden dodatek i jego dopłatę."""

    extra: Extra

    @property
    def extras(self) -> tuple[Extra, ...]:
        return self.inner.extras + (self.extra,)

    @property
    def unit_price(self) -> Decimal:
        return self.inner.unit_price + self.extra.price


class DishFactory:
    """Fabryka dań: z nazw wybranych w kiosku składa danie z dekoratorami."""

    def __init__(self, menu: Menu) -> None:
        self._menu = menu

    def create(self, name: str, extra_names: Iterable[str] = ()) -> Dish:
        """Tworzy jedną porcję. Każdy dostępny dodatek można wybrać raz."""
        item = self._menu.get_item(name)
        names = tuple(extra_names)
        selected = set(names)
        if len(selected) != len(names):
            raise ValueError("Ten sam dodatek można wybrać tylko raz.")

        extras = tuple(
            extra for extra in item.available_extras if extra.name in selected
        )
        if len(extras) != len(selected):
            raise ValueError(f"Wybrano niedostępny dodatek do dania {name}.")

        dish: Dish = BaseDish(item)
        for extra in extras:  # kolejność z menu: ten sam wybór = równe dania
            dish = ExtraDecorator(dish, extra)
        return dish
