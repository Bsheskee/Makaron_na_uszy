"""Test integracyjny: interfejs Streamlit korzysta z logiki zamówień."""
from pathlib import Path

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def app():
    return AppTest.from_file(APP_PATH).run()


def test_app_starts_with_menu_and_empty_cart(app):
    assert not app.exception
    assert app.selectbox[0].options == ["Przystawki", "Makarony", "Pizza", "Desery"]
    assert app.info[0].value.startswith("Koszyk jest pusty")


def test_adding_and_removing_dish_through_the_ui(app):
    app.selectbox[0].select("Makarony").run()
    app.selectbox[1].select("Spaghetti pomodoro").run()
    app.checkbox(key="extra_Spaghetti pomodoro_Grana padano").check().run()
    app.checkbox(key="extra_Spaghetti pomodoro_Suszone pomidory").check().run()
    app.number_input[0].set_value(2).run()
    app.button[0].click().run()

    assert app.metric[0].value == "76.00 zł"

    app.button(key="remove_item_0").click().run()
    assert not app.metric
    assert app.info[0].value.startswith("Koszyk jest pusty")
