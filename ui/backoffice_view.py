"""Widoki „zaplecza” — pokazują efekty pracy obserwatorów zamówienia."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
import streamlit as st

from makaron.money import format_pln


def render_kitchen() -> None:
    kitchen = st.session_state.shared.kitchen
    st.subheader("Ekran kuchni")
    st.caption(
        "Zamówienia do przygotowania, od najstarszego "
        "(obserwator KitchenDisplay)."
    )
    if not kitchen.pending:
        st.info("Brak zamówień do przygotowania.")
        return
    for ticket in kitchen.pending:
        with st.container(border=True):
            details, action = st.columns([5, 1])
            with details:
                st.markdown(
                    f"**Zamówienie nr {ticket.number}** · "
                    f"{ticket.placed_at:%H:%M}"
                )
                st.markdown("\n".join(f"- {line}" for line in ticket.lines))
            with action:
                st.button(
                    "Wydane",
                    key=f"ready_{ticket.number}",
                    on_click=kitchen.mark_ready,
                    args=(ticket.number,),
                )


def render_stats() -> None:
    stats = st.session_state.shared.stats
    st.subheader("Statystyki sprzedaży")
    st.caption(
        "Od uruchomienia serwera aplikacji (obserwator SalesStatistics)."
    )
    orders, revenue, average, discounts = st.columns(4)
    orders.metric("Zamówienia", stats.orders_count)
    revenue.metric("Przychód", format_pln(stats.revenue))
    average.metric("Średnia wartość", format_pln(stats.average_order_value))
    discounts.metric("Udzielone rabaty", format_pln(stats.discounts_granted))
    if not stats.orders_count:
        st.info("Brak złożonych zamówień.")
        return
    chart, tables = st.columns([3, 2], gap="large")
    with chart:
        st.markdown("**Sprzedane porcje**")
        st.bar_chart(
            pd.Series(stats.portions_sold, name="Porcje"), horizontal=True
        )
    with tables:
        st.markdown("**Wykorzystanie rabatów**")
        st.dataframe(
            _rows(stats.discount_usage, "Rabat", "Zamówienia"), hide_index=True
        )
        st.markdown("**Najczęściej usuwane z koszyka**")
        st.dataframe(
            _rows(stats.removed_from_cart, "Danie", "Usunięcia"),
            hide_index=True,
        )


def render_history() -> None:
    history = st.session_state.shared.history
    st.subheader("Historia zamówień")
    st.caption(
        f"Plik: {_short_path(history.path)} (obserwator OrderHistoryFile)"
    )
    try:
        records = history.read_all()
    except OSError:
        st.warning("Historia zamówień jest chwilowo niedostępna.")
        return
    if not records:
        st.info("Historia jest pusta.")
        return
    st.dataframe(
        [
            {
                "Nr": record["number"],
                "Data": _date_text(record["placed_at"]),
                "Pozycje": "; ".join(
                    _line_text(line) for line in record["lines"]
                ),
                "Rabat": record["discount"],
                "Do zapłaty": format_pln(Decimal(record["total"])),
            }
            for record in reversed(records)
        ],
        hide_index=True,
    )


def render_event_log() -> None:
    log = st.session_state.event_log
    st.subheader("Dziennik zdarzeń")
    st.caption("Zdarzenia zamówień w tej sesji kiosku (obserwator EventLog).")
    if not log.entries:
        st.info("Brak zdarzeń.")
        return
    st.dataframe(
        [
            {"Godzina": f"{entry.time:%H:%M:%S}", "Zdarzenie": entry.message}
            for entry in log.entries
        ],
        hide_index=True,
    )


def _rows(counts: dict[str, int], key: str, value: str) -> list[dict]:
    return [{key: name, value: count} for name, count in counts.items()]


def _short_path(path: Path) -> str:
    """Ścieżka względem katalogu uruchomienia, jeśli plik leży w nim."""
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def _date_text(iso: str) -> str:
    return f"{datetime.fromisoformat(iso):%d.%m.%Y %H:%M}"


def _line_text(line: dict) -> str:
    extras = f" + {', '.join(line['extras'])}" if line["extras"] else ""
    return f"{line['quantity']} × {line['dish']}{extras}"
