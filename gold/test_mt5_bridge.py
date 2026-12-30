import unittest
from types import SimpleNamespace as NS
from mt5_bridge import DemoBridge, BridgeError, FRAMES


class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0
    def __init__(self):
        self.account = NS(login=123, server="Demo", trade_mode=0, currency="EUR",
                          balance=100000., equity=100000., trade_expert=True)
        self.terminal = NS(connected=True, trade_allowed=True)
        self.tick = NS(time_msc=1000000, bid=2000., ask=2000.2)
        self.bars = [0] * 120
        self.calls = []
        for i, label in enumerate(FRAMES):
            setattr(self, "TIMEFRAME_" + label, i)
    def terminal_info(self): return self.terminal
    def account_info(self): return self.account
    def symbol_select(self, symbol, enabled): return True
    def symbol_info(self, symbol): return NS(trade_contract_size=100., volume_min=.01, volume_step=.01)
    def symbol_info_tick(self, symbol): return self.tick
    def copy_rates_from_pos(self, symbol, frame, start, count):
        self.calls.append((frame, start, count))
        return self.bars
    def positions_get(self): return ()
    def order_send(self, *args): raise AssertionError("Order must never be sent")


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeMT5()
        self.bridge = DemoBridge(self.api)
    def snapshot(self): return self.bridge.snapshot("XAUUSD", now=1000)
    def test_demo_read_only_and_budget(self):
        result = self.snapshot()
        self.assertTrue(result["market_data_ready"])
        self.assertFalse(result["orders_enabled_by_bridge"])
        self.assertEqual(result["test_budget_eur"], 3000)
        self.assertEqual(result["broker_demo_balance_eur"], 100000)
        self.assertEqual(self.api.calls, [(i, 1, 120) for i in range(5)])
        self.assertNotIn("login", result)
    def test_real_blocked(self):
        self.api.account.trade_mode = 2
        with self.assertRaises(BridgeError): self.snapshot()
        self.assertEqual(self.api.calls, [])
    def test_currency_blocked(self):
        self.api.account.currency = "USD"
        with self.assertRaises(BridgeError): self.snapshot()
    def test_account_changed(self):
        self.snapshot()
        self.api.account.login = 999
        with self.assertRaises(BridgeError): self.snapshot()
    def test_disconnected(self):
        self.api.terminal.connected = False
        with self.assertRaises(BridgeError): self.snapshot()
    def test_stale(self):
        self.api.tick.time_msc -= 31000
        self.assertFalse(self.snapshot()["market_data_ready"])
    def test_missing_bars(self):
        self.api.bars = None
        self.assertFalse(self.snapshot()["market_data_ready"])
    def test_missing_positions(self):
        self.api.positions_get = lambda: None
        with self.assertRaises(BridgeError): self.snapshot()
    def test_inverted_quote(self):
        self.api.tick.ask = 1999
        self.assertFalse(self.snapshot()["market_data_ready"])


if __name__ == "__main__":
    unittest.main()
