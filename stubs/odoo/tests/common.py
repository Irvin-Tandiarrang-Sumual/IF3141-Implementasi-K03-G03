from typing import Any
import unittest

from ..models import _DATA_STORE, _Environment, _NEXT_IDS

try:
    import custom_addons.brocode_barbershop.models
except ImportError:
    try:
        import brocode_barbershop.models
    except ImportError:
        pass


class TransactionCase(unittest.TestCase):
    env: Any

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.env = _Environment()

    def setUp(self) -> None:
        super().setUp()
        _DATA_STORE.clear()
        _NEXT_IDS.clear()
        self.env = _Environment()
