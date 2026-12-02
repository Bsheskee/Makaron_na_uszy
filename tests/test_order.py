"""Składanie zamówienia: numer, czas, blokada zmian, nowe zamówienie."""

import ast
import inspect
from dataclasses import FrozenInstanceError
from datetime import datetime
from decimal import Decimal

import pytest

import makaron.order as order_module
from makaron import EmptyOrderError, Kiosk, NoDiscount, Order
from makaron.discounts import StudentDiscount
from makaron.order import OrderAlreadyPlacedError, OrderObserver


def test_placing_gives_number_date_and_snapshot(factory, clock):
    kiosk = Kiosk(clock=clock)
    kiosk.order.add(factory.create("Spaghetti pomodoro", ["Grana padano"]), 2)
    kiosk.order.set_discount(StudentDiscount())

    placed = kiosk.place_order()

    assert placed.number == 1
    assert placed.placed_at == datetime(2026, 12, 2, 12, 30)
    assert [(line.dish.label, line.quantity) for line in placed.lines] == [
        ("Spaghetti pomodoro + Grana padano", 2)
    ]
    assert (placed.subtotal, placed.discount_amount, placed.total) == (
        Decimal("66.00"),
        Decimal("6.60"),
        Decimal("59.40"),
    )
    assert placed.discount_label == "Studencki (−10%)"


def test_orders_get_consecutive_numbers(factory, clock):
    kiosk = Kiosk(numbers=iter([41, 42]), clock=clock)
    numbers = []
    for _ in range(2):
        kiosk.order.add(factory.create("Caprese"))
        numbers.append(kiosk.place_order().number)
    assert numbers == [41, 42]


def test_kiosk_starts_new_empty_order_after_placing(factory, clock):
    kiosk = Kiosk(clock=clock)
    first = kiosk.order
    first.add(factory.create("Diavola"))
    first.set_discount(StudentDiscount())

    kiosk.place_order()

    assert kiosk.order is not first
    assert kiosk.order.lines == ()
    assert isinstance(kiosk.order.discount, NoDiscount)
    assert kiosk.order.total == Decimal("0.00")


def test_placed_order_cannot_be_changed(factory, clock):
    order = Order()
    dish = factory.create("Diavola")
    order.add(dish)
    placed = order.place(7, clock())

    for change in (
        lambda: order.add(dish),
        lambda: order.remove(dish),
        lambda: order.set_discount(StudentDiscount()),
        lambda: order.place(8, clock()),
    ):
        with pytest.raises(OrderAlreadyPlacedError, match="nr 7"):
            change()
    with pytest.raises(FrozenInstanceError):
        placed.total = Decimal("0.00")
    assert order.total == Decimal("36.00")


def test_empty_order_cannot_be_placed_and_does_not_use_a_number(
    factory, clock
):
    kiosk = Kiosk(clock=clock)
    with pytest.raises(EmptyOrderError, match="pustego"):
        kiosk.place_order()

    kiosk.order.add(factory.create("Caprese"))
    assert kiosk.place_order().number == 1


def test_order_does_not_know_concrete_observers():
    """order.py nie importuje modułu obserwatorów; zna tylko OrderObserver."""
    tree = ast.parse(inspect.getsource(order_module))
    imported = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }
    assert "observers" not in imported
    assert all(
        name in vars(OrderObserver)
        for name in (
            "on_item_added",
            "on_item_removed",
            "on_discount_changed",
            "on_order_placed",
        )
    )
