"""Tworzenie obiektów logiki i trzymanie ich między przebiegami skryptu."""

import itertools
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from makaron import (
    DishFactory,
    EventLog,
    Kiosk,
    KitchenDisplay,
    OrderHistoryFile,
    SalesStatistics,
    create_menu,
    selectable_discounts,
)

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def data_dir() -> Path:
    """Katalog historii zamówień; testy podmieniają go zmienną środowiskową."""
    return Path(os.environ.get("MAKARON_DATA_DIR", DEFAULT_DATA_DIR))


@dataclass
class SharedServices:
    """Obiekty wspólne dla wszystkich kart przeglądarki.

    Jeden lokal ma jedną kuchnię, jedną historię i jedną numerację.
    """

    history: OrderHistoryFile
    kitchen: KitchenDisplay
    stats: SalesStatistics
    numbers: Iterator[int]


@st.cache_resource
def shared_services(directory: str) -> SharedServices:
    history = OrderHistoryFile(Path(directory) / "orders.jsonl")
    numbers = itertools.count(
        history.last_number() + 1
    )  # numeracja po restarcie
    return SharedServices(
        history, KitchenDisplay(), SalesStatistics(), numbers
    )


def init_state() -> None:
    """Składa aplikację z klas logiki (raz na sesję przeglądarki)."""
    state = st.session_state
    if "kiosk" in state:
        return
    shared = shared_services(str(data_dir()))
    state.menu = create_menu()
    state.factory = DishFactory(state.menu)
    state.shared = shared
    state.event_log = EventLog()
    state.discounts = {
        discount.label: discount for discount in selectable_discounts()
    }
    state.kiosk = Kiosk(
        observers=[
            shared.kitchen,
            shared.stats,
            state.event_log,
        ],
        numbers=shared.numbers,
        confirm_order=shared.history.on_order_placed,
    )
