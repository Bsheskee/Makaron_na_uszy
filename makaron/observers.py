"""Obserwatorzy zamówienia — każdy wykonuje inną pracę „obok” zamówienia."""

import json
import shutil
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from .cart import CartItem
from .discounts import DiscountStrategy
from .dish import Dish
from .money import ZERO, format_pln, round_money
from .order import Order, OrderObserver, PlacedOrder


def describe_line(line: CartItem) -> str:
    return f"{line.quantity} × {line.dish.label}"


class OrderHistoryFile(OrderObserver):
    """Dopisuje złożone zamówienia do pliku JSON Lines (linia = zamówienie)."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._write_lock = Lock()

    @property
    def path(self) -> Path:
        return self._path

    def on_order_placed(self, placed: PlacedOrder) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        record = json.dumps(self._to_record(placed), ensure_ascii=False) + "\n"
        # Czytelnicy zobaczą pełną starą albo pełną nową historię.
        with self._write_lock:
            target = NamedTemporaryFile(dir=self._path.parent, delete=False)
            pending = Path(target.name)
            try:
                with target:
                    try:
                        source = self._path.open("rb")
                    except FileNotFoundError:
                        pass  # Pierwsze zamówienie w lokalu.
                    else:
                        with source:
                            shutil.copyfileobj(source, target)
                    target.write(record.encode("utf-8"))
                pending.replace(self._path)
            except BaseException:
                pending.unlink(missing_ok=True)
                raise

    def read_all(self) -> list[dict]:
        try:
            with self._path.open(encoding="utf-8") as file:
                return [json.loads(line) for line in file if line.strip()]
        except FileNotFoundError:
            return []

    def last_number(self) -> int:
        return max((record["number"] for record in self.read_all()), default=0)

    @staticmethod
    def _to_record(placed: PlacedOrder) -> dict:
        return {
            "number": placed.number,
            "placed_at": placed.placed_at.isoformat(timespec="seconds"),
            "lines": [
                {
                    "dish": line.dish.item.name,
                    "extras": [extra.name for extra in line.dish.extras],
                    "quantity": line.quantity,
                    "unit_price": str(line.dish.unit_price),
                    "subtotal": str(line.subtotal),
                }
                for line in placed.lines
            ],
            "discount": placed.discount_label,
            "subtotal": str(placed.subtotal),
            "discount_amount": str(placed.discount_amount),
            "total": str(placed.total),
        }


@dataclass(frozen=True)
class KitchenTicket:
    number: int
    placed_at: datetime
    lines: tuple[str, ...]


class KitchenDisplay(OrderObserver):
    """Ekran kuchni: kolejka zamówień do przygotowania (bez cen)."""

    def __init__(self) -> None:
        self._pending: dict[int, KitchenTicket] = {}

    def on_order_placed(self, placed: PlacedOrder) -> None:
        self._pending[placed.number] = KitchenTicket(
            placed.number,
            placed.placed_at,
            tuple(describe_line(line) for line in placed.lines),
        )

    @property
    def pending(self) -> tuple[KitchenTicket, ...]:
        return tuple(self._pending.values())

    def mark_ready(self, number: int) -> None:
        """Kuchnia wydała zamówienie — znika z listy."""
        self._pending.pop(number, None)


class SalesStatistics(OrderObserver):
    """Statystyki: przychód, rabaty, sprzedane porcje, usunięcia z koszyka."""

    def __init__(self) -> None:
        self.orders_count = 0
        self.revenue = ZERO
        self.discounts_granted = ZERO
        self._portions: Counter[str] = Counter()
        self._removed: Counter[str] = Counter()
        self._discount_usage: Counter[str] = Counter()

    def on_item_removed(self, order: Order, dish: Dish) -> None:
        self._removed[dish.item.name] += 1

    def on_order_placed(self, placed: PlacedOrder) -> None:
        self.orders_count += 1
        self.revenue += placed.total
        self.discounts_granted += placed.discount_amount
        self._discount_usage[placed.discount_label] += 1
        for line in placed.lines:
            self._portions[line.dish.item.name] += line.quantity

    @property
    def average_order_value(self) -> Decimal:
        if not self.orders_count:
            return ZERO
        return round_money(self.revenue / self.orders_count)

    @property
    def portions_sold(self) -> dict[str, int]:
        return dict(self._portions.most_common())

    @property
    def removed_from_cart(self) -> dict[str, int]:
        return dict(self._removed.most_common())

    @property
    def discount_usage(self) -> dict[str, int]:
        return dict(self._discount_usage.most_common())


@dataclass(frozen=True)
class LogEntry:
    time: datetime
    message: str


class EventLog(OrderObserver):
    """Dziennik zdarzeń kiosku: zapisuje każde zdarzenie zamówienia."""

    def __init__(
        self, clock: Callable[[], datetime] = datetime.now, limit: int = 100
    ) -> None:
        self._clock = clock
        self._entries: deque[LogEntry] = deque(maxlen=limit)

    def _log(self, message: str) -> None:
        self._entries.append(LogEntry(self._clock(), message))

    def on_item_added(self, order: Order, dish: Dish, quantity: int) -> None:
        self._log(f"Dodano do koszyka: {quantity} × {dish.label}")

    def on_item_removed(self, order: Order, dish: Dish) -> None:
        self._log(f"Usunięto z koszyka: {dish.label}")

    def on_discount_changed(
        self, order: Order, discount: DiscountStrategy
    ) -> None:
        self._log(f"Zmieniono rabat: {discount.label}")

    def on_order_placed(self, placed: PlacedOrder) -> None:
        self._log(
            f"Złożono zamówienie nr {placed.number} "
            f"na {format_pln(placed.total)}"
        )

    @property
    def entries(self) -> tuple[LogEntry, ...]:
        """Najnowsze na początku."""
        return tuple(reversed(self._entries))
