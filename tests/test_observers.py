"""Powiadomienia — wzorzec Obserwator."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from makaron import (
    EventLog,
    Kiosk,
    KitchenDisplay,
    Order,
    OrderHistoryFile,
    SalesStatistics,
)
from makaron.discounts import StudentDiscount
from makaron.order import OrderObserver


class SpyObserver(OrderObserver):
    def __init__(self):
        self.events = []

    def on_item_added(self, order, dish, quantity):
        self.events.append(("added", dish.label, quantity))

    def on_item_removed(self, order, dish):
        self.events.append(("removed", dish.label))

    def on_discount_changed(self, order, discount):
        self.events.append(("discount", discount.label))

    def on_order_placed(self, placed):
        self.events.append(("placed", placed.number))


def test_order_notifies_observers_about_each_event(factory, clock):
    spy = SpyObserver()
    order = Order()
    order.attach(spy)
    pizza = factory.create("Margherita", ["Oliwki"])

    order.add(pizza, 2)
    order.set_discount(StudentDiscount())
    order.remove(pizza)
    order.add(factory.create("Caprese"))
    order.place(5, clock())

    assert spy.events == [
        ("added", "Margherita + Oliwki", 2),
        ("discount", "Studencki (−10%)"),
        ("removed", "Margherita + Oliwki"),
        ("added", "Caprese", 1),
        ("placed", 5),
    ]


def test_every_attached_observer_is_notified_and_detached_one_is_not(factory):
    first, second = SpyObserver(), SpyObserver()
    order = Order()
    order.attach(first)
    order.attach(second)
    order.add(factory.create("Caprese"))
    order.detach(second)
    order.add(factory.create("Bruschetta"))

    assert len(first.events) == 2
    assert second.events == [("added", "Caprese", 1)]


def test_failed_operation_sends_no_notification(factory):
    spy = SpyObserver()
    order = Order()
    order.attach(spy)

    with pytest.raises(ValueError):
        order.add(factory.create("Caprese"), 0)
    with pytest.raises(KeyError):
        order.remove(factory.create("Caprese"))
    assert spy.events == []


def test_observer_ignores_events_it_does_not_handle(factory, clock):
    kitchen = KitchenDisplay()
    order = Order()
    order.attach(kitchen)
    order.add(factory.create("Caprese"))
    order.set_discount(StudentDiscount())
    assert kitchen.pending == ()


@pytest.fixture
def placed_twice(tmp_path, factory, clock):
    """Dwa złożone zamówienia w kiosku z czterema obserwatorami."""
    history = OrderHistoryFile(tmp_path / "data" / "orders.jsonl")
    kitchen, stats, log = (
        KitchenDisplay(),
        SalesStatistics(),
        EventLog(clock=clock),
    )
    kiosk = Kiosk(
        [kitchen, stats, log], clock=clock, confirm_order=history.on_order_placed
    )

    kiosk.order.add(factory.create("Margherita", ["Oliwki"]), 2)
    kiosk.order.add(factory.create("Tiramisu"))
    kiosk.order.remove(factory.create("Tiramisu"))
    kiosk.order.set_discount(StudentDiscount())
    kiosk.place_order()  # 66,00 − 6,60 = 59,40

    kiosk.order.add(factory.create("Caprese"))
    kiosk.place_order()  # 24,00
    return history, kitchen, stats, log


def test_history_file_gets_one_json_line_per_order(placed_twice):
    history = placed_twice[0]
    lines = history.path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["number"] == 1
    assert first["placed_at"] == "2026-12-02T12:30:00"
    assert first["lines"] == [
        {
            "dish": "Margherita",
            "extras": ["Oliwki"],
            "quantity": 2,
            "unit_price": "33.00",
            "subtotal": "66.00",
        }
    ]
    assert (first["discount"], first["discount_amount"], first["total"]) == (
        "Studencki (−10%)",
        "6.60",
        "59.40",
    )
    assert history.last_number() == 2


def test_history_of_missing_file_is_empty(tmp_path):
    history = OrderHistoryFile(tmp_path / "brak.jsonl")
    assert history.read_all() == []
    assert history.last_number() == 0


def test_failed_history_replace_preserves_history_and_allows_retry(
    tmp_path, factory, monkeypatch
):
    history = OrderHistoryFile(tmp_path / "orders.jsonl")
    kitchen, stats = KitchenDisplay(), SalesStatistics()
    kiosk = Kiosk([kitchen, stats], confirm_order=history.on_order_placed)
    dish = factory.create("Caprese")
    kiosk.order.add(dish)
    first = kiosk.place_order()
    saved = history.path.read_bytes()
    current = kiosk.order
    current.add(dish)

    def disk_full(source, target):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", disk_full)
        with pytest.raises(OSError, match="disk full"):
            kiosk.place_order()

    assert history.path.read_bytes() == saved
    assert kiosk.order is current and not current.is_placed
    assert [ticket.number for ticket in kitchen.pending] == [first.number]
    assert stats.orders_count == 1
    current.add(dish)
    retried = kiosk.place_order()
    assert retried.total == Decimal("48.00")
    assert [record["number"] for record in history.read_all()] == [
        first.number, retried.number
    ]
    assert stats.orders_count == 2 and kiosk.order.lines == ()


def test_accepted_order_reaches_remaining_observers_after_one_fails(
    tmp_path, factory, caplog
):
    class BrokenDisplay(OrderObserver):
        def on_order_placed(self, placed):
            raise RuntimeError("display offline")

    history = OrderHistoryFile(tmp_path / "orders.jsonl")
    kitchen = KitchenDisplay()
    kiosk = Kiosk(
        [BrokenDisplay(), kitchen], confirm_order=history.on_order_placed
    )
    kiosk.order.add(factory.create("Caprese"))
    placed = kiosk.place_order()

    assert "BrokenDisplay" in caplog.text
    assert [record["number"] for record in history.read_all()] == [placed.number]
    assert [ticket.number for ticket in kitchen.pending] == [placed.number]
    assert kiosk.order.lines == ()


def test_kitchen_lists_orders_to_prepare_until_marked_ready(placed_twice):
    kitchen = placed_twice[1]
    assert [(ticket.number, ticket.lines) for ticket in kitchen.pending] == [
        (1, ("2 × Margherita + Oliwki",)),
        (2, ("1 × Caprese",)),
    ]

    kitchen.mark_ready(1)
    assert [ticket.number for ticket in kitchen.pending] == [2]
    kitchen.mark_ready(1)
    assert [ticket.number for ticket in kitchen.pending] == [2]


def test_statistics_sum_sales_discounts_and_removals(placed_twice):
    stats = placed_twice[2]
    assert stats.orders_count == 2
    assert stats.revenue == Decimal("83.40")
    assert stats.discounts_granted == Decimal("6.60")
    assert stats.average_order_value == Decimal("41.70")
    assert stats.portions_sold == {"Margherita": 2, "Caprese": 1}
    assert stats.removed_from_cart == {"Tiramisu": 1}
    assert stats.discount_usage == {"Studencki (−10%)": 1, "Brak rabatu": 1}


def test_event_log_records_events_newest_first(placed_twice):
    log = placed_twice[3]
    assert [entry.message for entry in log.entries] == [
        "Złożono zamówienie nr 2 na 24,00 zł",
        "Dodano do koszyka: 1 × Caprese",
        "Złożono zamówienie nr 1 na 59,40 zł",
        "Zmieniono rabat: Studencki (−10%)",
        "Usunięto z koszyka: Tiramisu",
        "Dodano do koszyka: 1 × Tiramisu",
        "Dodano do koszyka: 2 × Margherita + Oliwki",
    ]
