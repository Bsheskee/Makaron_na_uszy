"""Kwoty pieniężne: zaokrąglanie i zapis w złotych."""

from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")
GROSZ = Decimal("0.01")


def round_money(amount: Decimal) -> Decimal:
    """Zaokrągla kwotę do pełnych groszy (połówki w górę, jak w kasie)."""
    return amount.quantize(GROSZ, rounding=ROUND_HALF_UP)


def format_pln(amount: Decimal) -> str:
    """Kwota w polskim zapisie, np. 38,00 zł."""
    return f"{amount:.2f}".replace(".", ",") + " zł"
