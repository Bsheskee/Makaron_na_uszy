"""Punkt wejścia aplikacji: streamlit run app.py"""

import streamlit as st

from ui.backoffice_view import (
    render_event_log,
    render_history,
    render_kitchen,
    render_stats,
)
from ui.kiosk_view import render_kiosk
from ui.state import init_state


def main() -> None:
    st.set_page_config(page_title="Makaron na uszy — Kiosk", layout="wide")
    st.title("Makaron na uszy")
    st.caption("Samoobsługowy kiosk zamówień")
    try:
        init_state()
    except OSError:
        st.error("Nie można odczytać historii i ustalić numeru zamówienia.")
        st.button("Spróbuj ponownie")
        return

    kiosk, kitchen, stats, history, log = st.tabs(
        [
            "Zamówienie",
            "Kuchnia",
            "Statystyki",
            "Historia zamówień",
            "Dziennik zdarzeń",
        ]
    )
    with kiosk:
        render_kiosk()
    with kitchen:
        render_kitchen()
    with stats:
        render_stats()
    with history:
        render_history()
    with log:
        render_event_log()


if __name__ == "__main__":
    main()
