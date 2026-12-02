"""Rabaty — wzorzec Strategia.

Każdy rabat to osobna klasa z tą samą metodą ``amount_for``. Zamówienie
woła ją, nie sprawdzając, jaki to rabat; nowy rabat = nowa klasa.
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from decimal import Decimal

from .cart import CartItem
from .catalog import PROMO_CODES
from .money import ZERO, round_money

_SELECTABLE: list[type["DiscountStrategy"]] = []


def selectable(cls: type["DiscountStrategy"]) -> type["DiscountStrategy"]:
    """Rejestruje rabat na liście wyboru w kiosku (klasa bez parametrów)."""
    _SELECTABLE.append(cls)
    return cls


def selectable_discounts() -> tuple["DiscountStrategy", ...]:
    """Rabaty do wyboru z listy, w kolejności rejestracji."""
    return tuple(cls() for cls in _SELECTABLE)


def subtotal_of(lines: Sequence[CartItem]) -> Decimal:
    return sum((line.subtotal for line in lines), ZERO)


class DiscountStrategy(ABC):
    """Strategia rabatu: liczy kwotę rabatu dla pozycji zamówienia."""

    @property
    @abstractmethod
    def label(self) -> str:
        """Nazwa rabatu pokazywana klientowi."""

    @abstractmethod
    def amount_for(self, lines: Sequence[CartItem]) -> Decimal:
        """Kwota rabatu: nieujemna i zaokrąglona do grosza."""


@selectable
class NoDiscount(DiscountStrategy):
    label = "Brak rabatu"

    def amount_for(self, lines: Sequence[CartItem]) -> Decimal:
        return ZERO


class PercentageDiscount(DiscountStrategy):
    """Wspólna część rabatów procentowych; podklasa podaje ``percent``."""

    percent: Decimal

    def amount_for(self, lines: Sequence[CartItem]) -> Decimal:
        return round_money(subtotal_of(lines) * self.percent / 100)


@selectable
class StudentDiscount(PercentageDiscount):
    label = "Studencki (−10%)"
    percent = Decimal("10")


@selectable
class LecturerDiscount(PercentageDiscount):
    label = "Dla wykładowców (−15%)"
    percent = Decimal("15")


@selectable
class SecondPizzaHalfPrice(DiscountStrategy):
    """Co druga pizza za pół ceny; tańsza z każdej pary (z dodatkami)."""

    label = "Druga pizza za pół ceny"
    category = "Pizza"

    def amount_for(self, lines: Sequence[CartItem]) -> Decimal:
        prices = sorted(
            (
                line.dish.unit_price
                for line in lines
                if line.dish.item.category == self.category
                for _ in range(line.quantity)
            ),
            reverse=True,
        )
        return round_money(sum(prices[1::2], ZERO) / 2)


@selectable
class LargeOrderDiscount(DiscountStrategy):
    """Kwotowy rabat od zamówienia o określonej wartości."""

    label = "Duże zamówienie (−20 zł od 150 zł)"
    threshold = Decimal("150.00")
    amount = Decimal("20.00")

    def amount_for(self, lines: Sequence[CartItem]) -> Decimal:
        return self.amount if subtotal_of(lines) >= self.threshold else ZERO


class InvalidPromoCodeError(ValueError):
    """Podany kod promocyjny nie istnieje."""


class PromoCodeDiscount(PercentageDiscount):
    """Rabat procentowy z kodu. Błędnego kodu nie da się utworzyć."""

    def __init__(
        self, code: str, codes: Mapping[str, Decimal] = PROMO_CODES
    ) -> None:
        normalized = code.strip().upper()
        if normalized not in codes:
            raise InvalidPromoCodeError(
                f"Nieprawidłowy kod promocyjny: {code.strip()}"
            )
        self.code = normalized
        self.percent = codes[normalized]

    @property
    def label(self) -> str:
        return f"Kod {self.code} (−{self.percent}%)"
