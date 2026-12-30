"""JEV AI QUANT: demo-only, read-only MT5 connectivity preflight.

Run on the Windows machine hosting the desktop MT5 terminal. No credentials
are accepted or stored here. No order placement or modification API is used.
"""
import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

FRAMES = ("M5", "M15", "H1", "H4", "D1")
TEST_CAPITAL_EUR = 3000


class BridgeError(RuntimeError):
    pass


class DemoBridge:
    def __init__(self, mt5):
        self.mt5 = mt5
        self.identity = None

    def account(self):
        m = self.mt5
        terminal = m.terminal_info()
        a = m.account_info()
        if terminal is None or not terminal.connected or a is None:
            raise BridgeError("Terminal disconnected or no account")
        if a.trade_mode != m.ACCOUNT_TRADE_MODE_DEMO:
            raise BridgeError("Not a demo account: stopped")
        if a.currency != "EUR":
            raise BridgeError("EUR demo account required for this test")
        ident = (a.login, a.server)
        if self.identity is None:
            self.identity = ident
        if self.identity != ident:
            raise BridgeError("Account changed: stopped; restart explicitly")
        if not all(math.isfinite(x) for x in (a.balance, a.equity)):
            raise BridgeError("Invalid balance or equity")
        return a, terminal

    def snapshot(self, symbol, now=None):
        m = self.mt5
        self.account()
        if not m.symbol_select(symbol, True):
            raise BridgeError("Symbol not available: verify exact name in MT5")
        info = m.symbol_info(symbol)
        if info is None:
            raise BridgeError("Missing symbol specification")
        tick = m.symbol_info_tick(symbol)
        now = time.time() if now is None else now
        quote = {"status": "missing"}
        if tick is not None:
            age = now - tick.time_msc / 1000
            valid = all(math.isfinite(x) for x in (tick.bid, tick.ask, age))
            if valid and 0 < tick.bid <= tick.ask:
                quote = {"status": "fresh" if -2 <= age <= 30 else "stale",
                         "bid": tick.bid, "ask": tick.ask,
                         "spread_price": round(tick.ask - tick.bid, 10),
                         "age_seconds": round(age, 2)}
            else:
                quote = {"status": "invalid"}
        candles = {}
        for label in FRAMES:
            rows = m.copy_rates_from_pos(symbol, getattr(m, "TIMEFRAME_" + label), 1, 120)
            count = 0 if rows is None else len(rows)
            candles[label] = {"closed_bars": count, "ready": count >= 120}
        positions = m.positions_get()
        if positions is None:
            raise BridgeError("Cannot read positions")
        a, terminal = self.account()
        return {
            "mode": "DEMO_READ_ONLY", "timestamp_utc": datetime.fromtimestamp(now, timezone.utc).isoformat(),
            "server": a.server, "currency": a.currency,
            "broker_demo_balance_eur": a.balance, "broker_demo_equity_eur": a.equity,
            "test_budget_eur": TEST_CAPITAL_EUR,
            "budget_note": "Reference budget only; does not change broker balance or enforce order risk.",
            "open_positions": len(positions), "symbol": symbol,
            "contract_size": info.trade_contract_size, "min_lot": info.volume_min,
            "lot_step": info.volume_step, "quote": quote, "timeframes": candles,
            "market_data_ready": quote["status"] == "fresh" and all(c["ready"] for c in candles.values()),
            "terminal_trading_allowed": bool(terminal.trade_allowed),
            "account_expert_allowed": bool(a.trade_expert),
            "orders_enabled_by_bridge": False,
        }


def write_snapshot(path, payload):
    if path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
        tmp.replace(p)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbol", default="XAUUSD")
    parser.add_argument("--terminal", help="Optional absolute path to terminal64.exe")
    parser.add_argument("--watch", action="store_true", help="Update status every 5 seconds until Ctrl+C")
    parser.add_argument("--output", default="mt5_status.json")
    args = parser.parse_args()
    try:
        import MetaTrader5 as mt5
    except ImportError:
        parser.exit(2, "Install MetaTrader5 on Windows: py -m pip install MetaTrader5\n")
    try:
        if not (mt5.initialize(args.terminal) if args.terminal else mt5.initialize()):
            raise BridgeError("MT5 initialization failed; open desktop terminal first")
        bridge = DemoBridge(mt5)
        while True:
            status = bridge.snapshot(args.symbol)
            write_snapshot(args.output, status)
            print(json.dumps(status, indent=2, allow_nan=False), flush=True)
            if not args.watch:
                break
            time.sleep(5)
    except KeyboardInterrupt:
        write_snapshot(args.output, {"mode": "STOPPED", "orders_enabled_by_bridge": False})
    except Exception as exc:
        # Overwrite previous readiness rather than leave misleading green status.
        message = str(exc) if isinstance(exc, BridgeError) else type(exc).__name__
        write_snapshot(args.output, {"mode": "BLOCKED", "error": message, "orders_enabled_by_bridge": False})
        parser.exit(1, message + "\n")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
