"""Model zamówień restauracji Makaron na uszy (niezależny od interfejsu)."""

from .cart import Cart
from .catalog import create_menu
from .discounts import (
    DiscountStrategy,
    InvalidPromoCodeError,
    NoDiscount,
    PromoCodeDiscount,
    selectable_discounts,
)
from .dish import Dish, DishFactory
from .order import EmptyOrderError, Kiosk, Order, OrderObserver, PlacedOrder
from .observers import (
    EventLog,
    KitchenDisplay,
    OrderHistoryFile,
    SalesStatistics,
)

__all__ = [
    "Cart",
    "create_menu",
    "DiscountStrategy",
    "InvalidPromoCodeError",
    "NoDiscount",
    "PromoCodeDiscount",
    "selectable_discounts",
    "Dish",
    "DishFactory",
    "EmptyOrderError",
    "Kiosk",
    "Order",
    "OrderObserver",
    "PlacedOrder",
    "EventLog",
    "KitchenDisplay",
    "OrderHistoryFile",
    "SalesStatistics",
]
