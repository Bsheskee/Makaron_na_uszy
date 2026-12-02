"""Rabaty — wzorzec Strategia."""

from decimal import Decimal

import pytest

from makaron import Order
from makaron.discounts import (
    DiscountStrategy,
    InvalidPromoCodeError,
    LargeOrderDiscount,
    LecturerDiscount,
    NoDiscount,
    PromoCodeDiscount,
    SecondPizzaHalfPrice,
    StudentDiscount,
    selectable_discounts,
)


@pytest.fixture
def order(factory):
    """Margherita + oliwki + boczek ×2 (78), Diavola (36), Tiramisu (19)."""
    order = Order()
    order.add(factory.create("Margherita", ["Oliwki", "Boczek"]), 2)
    order.add(factory.create("Diavola"))
    order.add(factory.create("Tiramisu"))
    return order


def amounts(order):
    return order.subtotal, order.discount_amount, order.total


@pytest.mark.parametrize(
    ("discount", "expected"),
    [
        (NoDiscount(), ("133.00", "0.00", "133.00")),
        (StudentDiscount(), ("133.00", "13.30", "119.70")),
        (LecturerDiscount(), ("133.00", "19.95", "113.05")),
        (SecondPizzaHalfPrice(), ("133.00", "19.50", "113.50")),
        (LargeOrderDiscount(), ("133.00", "0.00", "133.00")),
        (PromoCodeDiscount("MAKARON10"), ("133.00", "13.30", "119.70")),
        (PromoCodeDiscount("AHE2026"), ("133.00", "26.60", "106.40")),
    ],
)
def test_amounts_after_each_discount(order, discount, expected):
    order.set_discount(discount)
    assert amounts(order) == tuple(Decimal(value) for value in expected)


def test_amounts_are_recalculated_after_every_change(order, factory):
    order.set_discount(LargeOrderDiscount())
    assert order.discount_amount == Decimal("0.00")

    order.add(factory.create("Tagliatelle al ragù"))  # 133 + 36 = 169 ≥ 150
    assert amounts(order) == (
        Decimal("169.00"),
        Decimal("20.00"),
        Decimal("149.00"),
    )

    order.set_discount(StudentDiscount())
    assert order.total == Decimal("152.10")


def test_percentage_discount_rounds_half_up_to_grosz(factory):
    order = Order(StudentDiscount())
    order.add(factory.create("Tiramisu", ["Bita śmietana"]))  # 22,00
    order.add(factory.create("Panna cotta", ["Świeże owoce"]))  # 22,00 → 44,00
    order.set_discount(LecturerDiscount())  # 15% z 44,00 = 6,60
    assert order.discount_amount == Decimal("6.60")

    single = Order(LecturerDiscount())
    single.add(factory.create("Panna cotta"))  # 15% z 17,00 = 2,55
    assert single.discount_amount == Decimal("2.55")


@pytest.mark.parametrize(
    ("pizzas", "expected"),
    [
        ([("Margherita", 1)], "0.00"),
        ([("Margherita", 2)], "15.00"),
        ([("Margherita", 1), ("Diavola", 1)], "15.00"),  # tańsza z pary
        ([("Margherita", 3)], "15.00"),
        ([("Margherita", 2), ("Diavola", 2)], "33.00"),  # pary: 36+36, 30+30
    ],
)
def test_second_pizza_half_price(factory, pizzas, expected):
    order = Order(SecondPizzaHalfPrice())
    order.add(factory.create("Caprese"))  # nie-pizza nie wpływa na rabat
    for name, quantity in pizzas:
        order.add(factory.create(name), quantity)
    assert order.discount_amount == Decimal(expected)


def test_promo_code_ignores_case_and_spaces():
    assert PromoCodeDiscount("  makaron10 ").label == "Kod MAKARON10 (−10%)"


@pytest.mark.parametrize("code", ["ZLYKOD", "", "MAKARON"])
def test_invalid_promo_code_is_rejected_and_order_keeps_its_discount(
    order, code
):
    order.set_discount(StudentDiscount())

    with pytest.raises(InvalidPromoCodeError, match="Nieprawidłowy kod"):
        order.set_discount(PromoCodeDiscount(code))

    assert order.discount.label == StudentDiscount.label
    assert order.total == Decimal("119.70")


def test_discount_never_exceeds_order_value(factory):
    class Everything(DiscountStrategy):
        label = "Wszystko gratis i jeszcze dopłacimy"

        def amount_for(self, lines):
            return Decimal("1000.00")

    order = Order(Everything())
    order.add(factory.create("Caprese"))
    assert (order.discount_amount, order.total) == (
        Decimal("24.00"),
        Decimal("0.00"),
    )


def test_new_discount_works_without_changing_order_code(order):
    """Nowy rabat = nowa klasa; Order używa go bez żadnej zmiany."""

    class HappyHours(DiscountStrategy):
        label = "Happy hours (−5 zł)"

        def amount_for(self, lines):
            return Decimal("5.00")

    order.set_discount(HappyHours())
    assert order.total == Decimal("128.00")


def test_kiosk_offers_no_discount_and_at_least_three_real_discounts():
    labels = [discount.label for discount in selectable_discounts()]
    assert labels[0] == "Brak rabatu"
    assert len(labels) - 1 >= 3
    assert len(set(labels)) == len(labels)
