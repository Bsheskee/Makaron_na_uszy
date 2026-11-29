"""Testy integracyjne: interfejs Streamlit korzysta z logiki zamówień."""
from decimal import Decimal
from pathlib import Path

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
SPAGHETTI = "Spaghetti pomodoro"


@pytest.fixture
def app():
    return AppTest.from_file(APP_PATH).run()


def choose(app, category, dish):
    app.selectbox[0].select(category).run()
    app.selectbox[1].select(dish).run()


def add_spaghetti_with_extras(app, portions=2):
    choose(app, "Makarony", SPAGHETTI)
    app.checkbox(key=f"extra_{SPAGHETTI}_Grana padano").check().run()
    app.checkbox(key=f"extra_{SPAGHETTI}_Suszone pomidory").check().run()
    app.number_input(key=f"qty_{SPAGHETTI}").set_value(portions).run()
    app.button[0].click().run()


def test_app_starts_with_menu_and_empty_cart(app):
    assert not app.exception
    assert app.selectbox[0].options == ["Przystawki", "Makarony", "Pizza", "Desery"]
    assert app.info[0].value.startswith("Koszyk jest pusty")


def test_adding_and_removing_dish_through_the_ui(app):
    add_spaghetti_with_extras(app)

    assert not app.exception
    assert app.metric[0].value == "76,00 zł"

    app.button(key="remove_item_0").click().run()
    assert not app.metric
    assert app.info[0].value.startswith("Koszyk jest pusty")


def test_confirmation_is_shown_after_adding(app):
    add_spaghetti_with_extras(app)

    assert [s.value for s in app.success] == [f"Dodano do koszyka: {SPAGHETTI} (x2)"]

    app.selectbox[0].select("Pizza").run()
    assert not app.success  # komunikat znika przy kolejnej interakcji


def test_form_resets_after_adding(app):
    add_spaghetti_with_extras(app)

    assert app.number_input(key=f"qty_{SPAGHETTI}").value == 1
    assert not any(box.value for box in app.checkbox)


def test_quantity_does_not_carry_over_to_another_dish(app):
    choose(app, "Makarony", SPAGHETTI)
    app.number_input(key=f"qty_{SPAGHETTI}").set_value(3).run()

    choose(app, "Desery", "Tiramisu")
    assert app.number_input[0].value == 1

    app.button[0].click().run()
    assert app.session_state.cart.total == Decimal("19.00")


def test_amounts_use_polish_decimal_comma(app):
    choose(app, "Pizza", "Margherita")

    assert any("30,00 zł" in m.value for m in app.markdown)
    assert not any("30.00" in m.value for m in app.markdown)
