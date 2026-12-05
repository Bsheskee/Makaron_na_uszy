"""Zamówienie (podmiot Obserwatora) i kiosk prowadzący kolejne zamówienia."""

import itertools
import logging
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from .cart import Cart, CartItem
from .discounts import DiscountStrategy, NoDiscount
from .dish import Dish

logger = logging.getLogger(__name__)


class OrderError(Exception):
    """Operacja niedozwolona w obecnym stanie zamówienia."""


class EmptyOrderError(OrderError):
    pass


class OrderAlreadyPlacedError(OrderError):
    pass


@dataclass(frozen=True)
class PlacedOrder:
    """Złożone zamówienie: niezmienny „paragon” z numerem i czasem."""

    number: int
    placed_at: datetime
    lines: tuple[CartItem, ...]
    discount_label: str
    subtotal: Decimal
    discount_amount: Decimal
    total: Decimal


class OrderObserver:
    """Obserwator zamówienia.

    Każde zdarzenie ma własną metodę; domyślnie nic nie robi, więc
    obserwator nadpisuje tylko zdarzenia, które go interesują.
    """

    def on_item_added(self, order: "Order", dish: Dish, quantity: int) -> None:
        pass

    def on_item_removed(self, order: "Order", dish: Dish) -> None:
        pass

    def on_discount_changed(
        self, order: "Order", discount: DiscountStrategy
    ) -> None:
        pass

    def on_order_placed(self, placed: PlacedOrder) -> None:
        pass


class Order:
    """Bieżące zamówienie: koszyk + rabat; powiadamia obserwatorów o zmianach.

    Zna obserwatorów tylko przez interfejs ``OrderObserver``.
    """

    def __init__(self, discount: DiscountStrategy | None = None) -> None:
        self._cart = Cart()
        self._discount = discount or NoDiscount()
        self._observers: list[OrderObserver] = []
        self._placed: PlacedOrder | None = None

    # --- obserwatorzy
    def attach(self, observer: OrderObserver) -> None:
        self._observers.append(observer)

    def detach(self, observer: OrderObserver) -> None:
        self._observers.remove(observer)

    def _notify(self, event: Callable[[OrderObserver], None]) -> None:
        for observer in tuple(self._observers):
            try:
                event(observer)
            except Exception:
                logger.exception(
                    "Błąd powiadomienia obserwatora %s", type(observer).__name__
                )

    # --- zmiany zamówienia
    def add(self, dish: Dish, quantity: int = 1) -> None:
        self._ensure_open()
        self._cart.add(dish, quantity)
        self._notify(
            lambda observer: observer.on_item_added(self, dish, quantity)
        )

    def remove(self, dish: Dish) -> None:
        self._ensure_open()
        self._cart.remove(dish)
        self._notify(lambda observer: observer.on_item_removed(self, dish))

    def set_discount(self, discount: DiscountStrategy) -> None:
        self._ensure_open()
        self._discount = discount
        self._notify(
            lambda observer: observer.on_discount_changed(self, discount)
        )

    # --- kwoty
    @property
    def lines(self) -> tuple[CartItem, ...]:
        return self._cart.items

    @property
    def discount(self) -> DiscountStrategy:
        return self._discount

    @property
    def subtotal(self) -> Decimal:
        return self._cart.total

    @property
    def discount_amount(self) -> Decimal:
        return min(self._discount.amount_for(self.lines), self.subtotal)

    @property
    def total(self) -> Decimal:
        return self.subtotal - self.discount_amount

    # --- składanie
    @property
    def is_placed(self) -> bool:
        return self._placed is not None

    def check_can_place(self) -> None:
        self._ensure_open()
        if not self.lines:
            raise EmptyOrderError("Nie można złożyć pustego zamówienia.")

    def place(
        self, number: int, placed_at: datetime,
        *, confirm_order: Callable[[PlacedOrder], None] | None = None,
    ) -> PlacedOrder:
        self.check_can_place()
        placed = PlacedOrder(
            number=number,
            placed_at=placed_at,
            lines=self.lines,
            discount_label=self._discount.label,
            subtotal=self.subtotal,
            discount_amount=self.discount_amount,
            total=self.total,
        )
        if confirm_order is not None:
            confirm_order(placed)
        self._placed = placed
        self._notify(lambda observer: observer.on_order_placed(placed))
        return placed

    def _ensure_open(self) -> None:
        if self._placed is not None:
            raise OrderAlreadyPlacedError(
                f"Zamówienie nr {self._placed.number} zostało już złożone."
            )


class Kiosk:
    """Prowadzi zamówienia klienta: podłącza do nich obserwatorów, przy
    składaniu nadaje numer i czas, a potem zaczyna nowe, puste zamówienie."""

    def __init__(
        self,
        observers: Iterable[OrderObserver] = (),
        numbers: Iterator[int] | None = None,
        clock: Callable[[], datetime] = datetime.now,
        *, confirm_order: Callable[[PlacedOrder], None] | None = None,
    ) -> None:
        self._observers = tuple(observers)
        self._numbers = numbers if numbers is not None else itertools.count(1)
        self._clock = clock
        self._confirm_order = confirm_order
        self._order = self._new_order()

    @property
    def order(self) -> Order:
        return self._order

    def place_order(self) -> PlacedOrder:
        self._order.check_can_place()  # numer pobieramy dopiero po walidacji
        placed = self._order.place(
            next(self._numbers), self._clock(), confirm_order=self._confirm_order
        )
        self._order = self._new_order()
        return placed

    def _new_order(self) -> Order:
        order = Order()
        for observer in self._observers:
            order.attach(observer)
        return order
