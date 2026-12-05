"""Widok kiosku: menu z dodatkami, koszyk, rabat i składanie zamówienia."""

import streamlit as st

from makaron import InvalidPromoCodeError, PromoCodeDiscount
from makaron.cart import CartItem
from makaron.dish import Dish
from makaron.menu import MenuItem
from makaron.money import format_pln

DISCOUNT_KEY = "discount_choice"
PROMO_KEY = "promo_code"


def quantity_key(item_name: str) -> str:
    return f"qty_{item_name}"


def extra_key(item_name: str, extra_name: str) -> str:
    return f"extra_{item_name}_{extra_name}"


# --- callbacki: Streamlit wywołuje je przed ponownym wykonaniem skryptu,
#     więc mogą zmieniać stan widżetów (np. wyczyścić formularz).


def _add_to_cart(
    item: MenuItem, extra_names: list[str], quantity: int
) -> None:
    dish = st.session_state.factory.create(item.name, extra_names)
    st.session_state.kiosk.order.add(dish, quantity)
    st.session_state.flash_menu = (
        f"Dodano do koszyka: {dish.label} (x{quantity})"
    )
    st.session_state[quantity_key(item.name)] = 1
    for extra in item.available_extras:
        st.session_state[extra_key(item.name, extra.name)] = False


def _remove_from_cart(dish: Dish) -> None:
    st.session_state.kiosk.order.remove(dish)


def _choose_discount() -> None:
    label = st.session_state[DISCOUNT_KEY]
    st.session_state.kiosk.order.set_discount(
        st.session_state.discounts[label]
    )


def _apply_promo_code() -> None:
    try:
        discount = PromoCodeDiscount(st.session_state[PROMO_KEY])
    except InvalidPromoCodeError as error:
        st.session_state.flash_discount = ("error", str(error))
        return
    st.session_state.kiosk.order.set_discount(discount)
    st.session_state[DISCOUNT_KEY] = None  # lista pokazuje „użyto kodu”
    st.session_state.flash_discount = (
        "success",
        f"Zastosowano rabat: {discount.label}",
    )


def _place_order() -> None:
    try:
        st.session_state.last_placed = st.session_state.kiosk.place_order()
    except OSError:
        st.session_state.checkout_error = (
            "Nie udało się zapisać zamówienia. "
            "Koszyk i rabat są zachowane. Spróbuj ponownie."
        )
        return
    st.session_state[DISCOUNT_KEY] = next(iter(st.session_state.discounts))
    st.session_state[PROMO_KEY] = ""


# --- widok


def render_kiosk() -> None:
    left, right = st.columns([3, 2], gap="large")
    with left:
        _render_menu_column()
    with right:
        _render_cart_column()


def _render_menu_column() -> None:
    menu = st.session_state.menu
    factory = st.session_state.factory

    st.subheader("Menu")
    category = st.selectbox("Kategoria", menu.categories)
    dish_name = st.selectbox(
        "Danie", [item.name for item in menu.items_in(category)]
    )
    item = menu.get_item(dish_name)
    if item.description:
        st.caption(item.description)

    selected_extras: list[str] = []
    if item.available_extras:
        st.write("Dodatki (można wybrać kilka):")
        columns = st.columns(2)
        for index, extra in enumerate(item.available_extras):
            with columns[index % 2]:
                if st.checkbox(
                    f"{extra.name} (+{format_pln(extra.price)})",
                    key=extra_key(item.name, extra.name),
                ):
                    selected_extras.append(extra.name)

    quantity = int(
        st.number_input(
            "Liczba porcji",
            min_value=1,
            max_value=20,
            step=1,
            key=quantity_key(item.name),
        )
    )

    preview = factory.create(dish_name, selected_extras)
    line = CartItem(preview, quantity)
    st.write(
        f"**{preview.label}**  \n"
        f"Cena jednostkowa: **{format_pln(preview.unit_price)}** | "
        f"Razem za pozycję: **{format_pln(line.subtotal)}**"
    )
    st.button(
        "Dodaj do koszyka",
        type="primary",
        on_click=_add_to_cart,
        args=(item, selected_extras, quantity),
    )
    message = st.session_state.pop("flash_menu", None)
    if message:
        st.success(message)


def _render_cart_column() -> None:
    order = st.session_state.kiosk.order
    error = st.session_state.pop("checkout_error", None)
    if error:
        st.error(error)
    placed = st.session_state.pop("last_placed", None)
    if placed:
        st.success(
            f"Zamówienie nr {placed.number} złożone "
            f"{placed.placed_at:%d.%m.%Y o %H:%M}. "
            f"Do zapłaty: {format_pln(placed.total)}. Dziękujemy!"
        )

    st.subheader("Koszyk")
    if not order.lines:
        st.info("Koszyk jest pusty. Wybierz danie z menu po lewej.")
    for index, line in enumerate(order.lines):
        _render_cart_item(line, index)
        st.divider()

    _render_discount()
    _render_summary()


def _render_cart_item(line: CartItem, index: int) -> None:
    dish = line.dish
    extras = ", ".join(extra.name for extra in dish.extras) or "brak dodatków"
    info, price, action = st.columns([5, 2, 2])
    with info:
        st.markdown(f"**{dish.item.name}** × {line.quantity}")
        st.caption(f"Dodatki: {extras} ({format_pln(dish.unit_price)} / szt.)")
    with price:
        st.write(f"**{format_pln(line.subtotal)}**")
    with action:
        st.button(
            "Usuń",
            key=f"remove_item_{index}",
            on_click=_remove_from_cart,
            args=(dish,),
        )


def _render_discount() -> None:
    st.selectbox(
        "Rabat",
        list(st.session_state.discounts),
        key=DISCOUNT_KEY,
        on_change=_choose_discount,
        placeholder="Użyto kodu promocyjnego",
    )
    code_column, button_column = st.columns(
        [3, 2], vertical_alignment="bottom"
    )
    with code_column:
        st.text_input(
            "Kod promocyjny", key=PROMO_KEY, placeholder="np. MAKARON10"
        )
    with button_column:
        st.button("Zastosuj kod", on_click=_apply_promo_code)
    flash = st.session_state.pop("flash_discount", None)
    if flash:
        kind, message = flash
        getattr(st, kind)(message)


def _render_summary() -> None:
    order = st.session_state.kiosk.order
    st.markdown(
        f"Wartość koszyka: **{format_pln(order.subtotal)}**  \n"
        f"Rabat – {order.discount.label}: "
        f"**−{format_pln(order.discount_amount)}**"
    )
    st.metric("Do zapłaty", format_pln(order.total))
    st.button(
        "Złóż zamówienie",
        type="primary",
        key="place_order",
        disabled=not order.lines,
        on_click=_place_order,
    )
    if not order.lines:
        st.caption("Dodaj danie do koszyka, aby złożyć zamówienie.")
