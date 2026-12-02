from datetime import datetime

import pytest

from makaron import DishFactory, create_menu


@pytest.fixture
def factory():
    return DishFactory(create_menu())


class FakeClock:
    """Stały, przewidywalny czas w testach."""

    def __init__(self, now=datetime(2026, 12, 2, 12, 30)):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return FakeClock()
