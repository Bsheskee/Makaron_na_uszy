"""Dodatki — wzorzec Dekorator."""

from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from makaron import create_menu
from makaron.dish import BaseDish, Dish, DishDecorator, ExtraDecorator
from makaron.menu import Extra, MenuItem


def test_every_main_dish_offers_at_least_six_extras():
    menu = create_menu()
    for category in ("Makarony", "Pizza"):
        for item in menu.items_in(category):
            assert len(item.available_extras) >= 6


@pytest.mark.parametrize(
    ("name", "extras", "price"),
    [
        ("Margherita", [], "30.00"),
        ("Margherita", ["Oliwki"], "33.00"),
        ("Margherita", ["Oliwki", "Boczek"], "39.00"),
        (
            "Spaghetti pomodoro",
            ["Grana padano", "Suszone pomidory", "Papryczka chili"],
            "40.00",
        ),
        (
            "Diavola",
            [
                "Grana padano",
                "Mozzarella",
                "Pieczarki",
                "Suszone pomidory",
                "Oliwki",
                "Boczek",
                "Rukola",
                "Papryczka chili",
            ],
            "68.00",
        ),
        ("Tiramisu", ["Bita śmietana", "Sos czekoladowy"], "26.00"),
    ],
)
def test_price_includes_every_selected_extra(factory, name, extras, price):
    assert factory.create(name, extras).unit_price == Decimal(price)


def test_factory_wraps_base_dish_in_one_decorator_per_extra(factory):
    dish = factory.create("Penne al pesto", ["Rukola", "Boczek"])

    layers = []
    while isinstance(dish, DishDecorator):
        layers.append(dish.extra.name)
        dish = dish.inner
    assert isinstance(dish, BaseDish)
    assert layers == [
        "Rukola",
        "Boczek",
    ]  # zewnętrzna warstwa = ostatni dodatek z menu


def test_decorators_can_be_stacked_by_hand_including_the_same_extra():
    item = MenuItem("Danie", "Test", Decimal("10.00"))
    cheese = Extra("Ser", Decimal("2.50"))

    dish = ExtraDecorator(ExtraDecorator(BaseDish(item), cheese), cheese)

    assert isinstance(dish, Dish)
    assert dish.item is item
    assert dish.extras == (cheese, cheese)
    assert dish.unit_price == Decimal("15.00")
    assert dish.label == "Danie + Ser, Ser"


def test_dish_label_lists_extras(factory):
    assert factory.create("Caprese").label == "Caprese"
    assert (
        factory.create("Margherita", ["Rukola", "Oliwki"]).label
        == "Margherita + Oliwki, Rukola"
    )


def test_decorated_dish_is_immutable(factory):
    dish = factory.create("Margherita", ["Oliwki"])
    with pytest.raises(FrozenInstanceError):
        dish.extra = Extra("Ananas", Decimal("1.00"))


def test_dessert_extras_are_not_available_for_pizza(factory):
    with pytest.raises(ValueError, match="niedostępny dodatek"):
        factory.create("Margherita", ["Bita śmietana"])
