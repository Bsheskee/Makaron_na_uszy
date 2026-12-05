"""Testy integracyjne: interfejs Streamlit korzysta z logiki zamówień."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
SPAGHETTI = "Spaghetti pomodoro"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("MAKARON_DATA_DIR", str(tmp_path))
    return AppTest.from_file(APP_PATH, default_timeout=15).run()


def selectbox(app, label):
    return next(box for box in app.selectbox if box.label == label)


def button(app, label):
    return next(b for b in app.button if b.label == label)


def to_pay(app):
    return next(m.value for m in app.metric if m.label == "Do zapłaty")


def choose(app, category, dish):
    selectbox(app, "Kategoria").select(category).run()
    selectbox(app, "Danie").select(dish).run()


def add_spaghetti_with_extras(app, portions=2):
    choose(app, "Makarony", SPAGHETTI)
    app.checkbox(key=f"extra_{SPAGHETTI}_Grana padano").check().run()
    app.checkbox(key=f"extra_{SPAGHETTI}_Suszone pomidory").check().run()
    app.number_input(key=f"qty_{SPAGHETTI}").set_value(portions).run()
    button(app, "Dodaj do koszyka").click().run()


def test_app_starts_with_menu_empty_cart_and_all_views(app):
    assert not app.exception
    assert selectbox(app, "Kategoria").options == [
        "Przystawki",
        "Makarony",
        "Pizza",
        "Desery",
    ]
    assert app.info[0].value.startswith("Koszyk jest pusty")
    assert [tab.label for tab in app.tabs] == [
        "Zamówienie",
        "Kuchnia",
        "Statystyki",
        "Historia zamówień",
        "Dziennik zdarzeń",
    ]


def price_preview(app):
    return next(m.value for m in app.markdown if "Cena jednostkowa" in m.value)


def test_price_preview_follows_every_change_of_extras(app):
    choose(app, "Pizza", "Margherita")
    assert "Cena jednostkowa: **30,00 zł**" in price_preview(app)

    app.checkbox(key="extra_Margherita_Oliwki").check().run()
    app.checkbox(key="extra_Margherita_Boczek").check().run()
    assert "**Margherita + Oliwki, Boczek**" in price_preview(app)
    assert "Cena jednostkowa: **39,00 zł**" in price_preview(app)

    app.checkbox(key="extra_Margherita_Oliwki").uncheck().run()
    assert "Cena jednostkowa: **36,00 zł**" in price_preview(app)

    app.number_input(key="qty_Margherita").set_value(3).run()
    assert "Razem za pozycję: **108,00 zł**" in price_preview(app)
    button(app, "Dodaj do koszyka").click().run()
    assert any(line.value == "**108,00 zł**" for line in app.markdown)


def test_adding_and_removing_dish_through_the_ui(app):
    add_spaghetti_with_extras(app)

    assert not app.exception
    assert to_pay(app) == "76,00 zł"
    assert any(
        "Dodatki: Grana padano, Suszone pomidory" in c.value
        for c in app.caption
    )

    app.button(key="remove_item_0").click().run()
    assert to_pay(app) == "0,00 zł"
    assert app.info[0].value.startswith("Koszyk jest pusty")


def test_confirmation_is_shown_after_adding(app):
    add_spaghetti_with_extras(app)

    assert [s.value for s in app.success] == [
        f"Dodano do koszyka: {SPAGHETTI} + Grana padano, Suszone pomidory (x2)"
    ]
    selectbox(app, "Kategoria").select("Pizza").run()
    assert not app.success


def test_form_resets_after_adding(app):
    add_spaghetti_with_extras(app)

    assert app.number_input(key=f"qty_{SPAGHETTI}").value == 1
    assert not any(box.value for box in app.checkbox)


def test_quantity_does_not_carry_over_to_another_dish(app):
    choose(app, "Makarony", SPAGHETTI)
    app.number_input(key=f"qty_{SPAGHETTI}").set_value(3).run()

    choose(app, "Desery", "Tiramisu")
    assert app.number_input(key="qty_Tiramisu").value == 1

    button(app, "Dodaj do koszyka").click().run()
    assert app.session_state.kiosk.order.total == Decimal("19.00")


def test_summary_shows_value_discount_and_amount_to_pay(app):
    add_spaghetti_with_extras(app)  # 76,00
    selectbox(app, "Rabat").select("Dla wykładowców (−15%)").run()

    summary = next(
        m.value for m in app.markdown if "Wartość koszyka" in m.value
    )
    assert "Wartość koszyka: **76,00 zł**" in summary
    assert "Rabat – Dla wykładowców (−15%): **−11,40 zł**" in summary
    assert to_pay(app) == "64,60 zł"


def test_invalid_promo_code_shows_error_and_keeps_discount(app):
    add_spaghetti_with_extras(app)
    selectbox(app, "Rabat").select("Studencki (−10%)").run()

    app.text_input(key="promo_code").input("ZLYKOD").run()
    button(app, "Zastosuj kod").click().run()

    assert [e.value for e in app.error] == [
        "Nieprawidłowy kod promocyjny: ZLYKOD"
    ]
    assert to_pay(app) == "68,40 zł"

    app.text_input(key="promo_code").input("ahe2026").run()
    button(app, "Zastosuj kod").click().run()
    assert selectbox(app, "Rabat").value is None
    assert to_pay(app) == "60,80 zł"


def test_place_button_is_disabled_for_empty_cart(app):
    assert app.button(key="place_order").disabled


def test_placing_order_resets_kiosk_and_feeds_observer_views(app, tmp_path):
    add_spaghetti_with_extras(app)
    selectbox(app, "Rabat").select("Studencki (−10%)").run()
    app.button(key="place_order").click().run()

    assert not app.exception
    assert app.success[0].value.startswith("Zamówienie nr 1 złożone")
    assert to_pay(app) == "0,00 zł"
    assert selectbox(app, "Rabat").value == "Brak rabatu"
    assert app.button(key="place_order").disabled

    # kuchnia
    assert any(m.value.startswith("**Zamówienie nr 1**") for m in app.markdown)
    assert any(
        "2 × Spaghetti pomodoro + Grana padano, Suszone pomidory" in m.value
        for m in app.markdown
    )
    # statystyki
    metrics = {m.label: m.value for m in app.metric}
    assert (metrics["Zamówienia"], metrics["Przychód"]) == ("1", "68,40 zł")
    # historia w pliku
    record = json.loads(
        (tmp_path / "orders.jsonl").read_text(encoding="utf-8")
    )
    assert (record["number"], record["total"]) == (1, "68.40")

    app.button(key="ready_1").click().run()
    assert not any(
        m.value.startswith("**Zamówienie nr 1**") for m in app.markdown
    )


def test_checkout_keeps_cart_and_discount_until_history_is_writable(
    app, tmp_path
):
    add_spaghetti_with_extras(app)
    selectbox(app, "Rabat").select("Studencki (−10%)").run()
    path = tmp_path / "orders.jsonl"
    path.mkdir()
    app.button(key="place_order").click().run()

    assert not app.exception
    assert any("Koszyk i rabat są zachowane" in e.value for e in app.error)
    assert not app.button(key="place_order").disabled
    assert to_pay(app) == "68,40 zł"
    assert not app.session_state.shared.kitchen.pending

    path.rmdir()
    app.button(key="place_order").click().run()
    assert not app.exception and not app.error
    assert to_pay(app) == "0,00 zł"
    assert app.session_state.shared.stats.orders_count == 1
    records = app.session_state.shared.history.read_all()
    assert [r["total"] for r in records] == ["68.40"]


def test_two_kitchen_sessions_can_mark_the_same_order_ready(app):
    button(app, "Dodaj do koszyka").click().run()
    app.button(key="place_order").click().run()
    second = AppTest.from_file(APP_PATH, default_timeout=15).run()
    assert app.button(key="ready_1") and second.button(key="ready_1")

    second.button(key="ready_1").click().run()
    app.button(key="ready_1").click().run()
    assert not second.exception and not app.exception
    assert not app.session_state.shared.kitchen.pending
    assert app.session_state.shared.stats.orders_count == 1
