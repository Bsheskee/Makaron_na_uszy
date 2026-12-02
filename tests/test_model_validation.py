import subprocess
import sys
from decimal import Decimal

import pytest

from makaron import Cart, create_menu
from makaron.menu import Extra, Menu, MenuItem


def test_menu_rejects_duplicate_dish_names():
    item = MenuItem("Danie", "Test", Decimal("10.00"))

    with pytest.raises(ValueError, match="Powtórzona nazwa dania: Danie"):
        Menu([item, MenuItem("Danie", "Inna", Decimal("12.00"))])


def test_menu_item_rejects_duplicate_extra_names():
    extra = Extra("Oliwki", Decimal("3.00"))

    with pytest.raises(ValueError, match="unikalne"):
        MenuItem(
            "Danie", "Test", Decimal("10.00"), available_extras=(extra, extra)
        )


def test_unknown_category_has_no_dishes():
    assert create_menu().items_in("Napoje") == ()


def test_new_cart_is_empty_with_zero_total():
    cart = Cart()

    assert cart.items == ()
    assert cart.total == Decimal("0.00")
    assert isinstance(cart.total, Decimal)


def test_logic_package_does_not_import_streamlit():
    """Warstwa logiki musi działać bez biblioteki interfejsu."""
    code = "import sys, makaron; print('streamlit' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.strip() == "False"
