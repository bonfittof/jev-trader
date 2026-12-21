"""Read-only MT5 demo M5 exporter. Run with native Windows Python and MT5.
No trading functions or credentials. Raw chart OHLC; not midpoint data.
"""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbol", default="XAUUSD")
    parser.add_argument("--bars", type=int, default=75000)
    parser.add_argument("--output", type=Path, default=Path("xauusd_m5_raw.csv"))
    args = parser.parse_args()
    if not 30 <= args.bars <= 1000000:
        parser.error("--bars must be between 30 and 1000000")
    import MetaTrader5 as mt5
    if not mt5.initialize():
        raise SystemExit(f"MT5 initialization failed: {mt5.last_error()}")
    try:
        account = mt5.account_info()
        if account is None or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise SystemExit("Open the demo account in MT5 first.")
        info = mt5.symbol_info(args.symbol)
        if info is None:
            raise SystemExit("Symbol not found; check the exact XAU/USD symbol name in MT5.")
        if info.currency_base != "XAU" or info.currency_profit != "USD":
            raise SystemExit("Only XAU/USD is accepted.")
        if not mt5.symbol_select(args.symbol, True):
            raise SystemExit(f"Symbol selection failed: {mt5.last_error()}")
        rates = mt5.copy_rates_from_pos(args.symbol, mt5.TIMEFRAME_M5, 1, args.bars)
        if rates is None or len(rates) < 30:
            raise SystemExit(f"Insufficient history: {mt5.last_error()}")
        rows = sorted(rates, key=lambda x: int(x["time"]))
        fields = ["time","open","high","low","close","tick_volume","spread_points","real_volume"]
        with args.output.open("x", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(fields)
            for x in rows:
                writer.writerow([datetime.fromtimestamp(int(x["time"]),timezone.utc).isoformat(),
                                 *[float(x[k]) for k in ("open","high","low","close")],
                                 int(x["tick_volume"]),int(x["spread"]),int(x["real_volume"])])
        meta = {"source":"MT5 demo", "symbol":args.symbol, "count":len(rows),
                "requested_bars":args.bars, "point":info.point, "digits":info.digits,
                "chart_mode":int(info.chart_mode), "contract_size":info.trade_contract_size,
                "volume_min":info.volume_min, "volume_step":info.volume_step,
                "currency_profit":info.currency_profit, "account_currency":account.currency,
                "ohlc_type":"raw chart quotes, not verified midpoint",
                "warning":"History may be incomplete; check gaps and quote mode; do not use as midpoint backtest input without adaptation."}
        with args.output.with_suffix(".meta.json").open("x", encoding="utf-8") as f:
            json.dump(meta,f,indent=2)
        print(f"Exported {len(rows)} of {args.bars} requested closed bars. No orders sent.")
    finally:
        mt5.shutdown()

if __name__ == "__main__":
    main()
