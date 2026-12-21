"""XAU/USD M5: offline CSV backtest, no broker, no live orders."""
import argparse
import csv
import json
import math
from datetime import datetime, timedelta, timezone

def load_csv(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            t = datetime.fromisoformat(r["time"].replace("Z", "+00:00"))
            if t.tzinfo is None:
                raise ValueError("time must include timezone")
            t = t.astimezone(timezone.utc)
            if t.second or t.microsecond or t.minute % 5:
                raise ValueError("expected M5 open timestamps")
            o,h,l,c = (float(r[k]) for k in ("open","high","low","close"))
            if not all(math.isfinite(x) and x > 0 for x in (o,h,l,c)) or not l <= min(o,c) <= max(o,c) <= h:
                raise ValueError("invalid OHLC")
            if rows and t <= rows[-1][0]:
                raise ValueError("timestamps must be strictly increasing")
            rows.append((t,o,h,l,c))
    if len(rows) < 30:
        raise ValueError("at least 30 complete bars required")
    return rows

def exit_price(side, o, h, l, stop, target):
    # Missing intrabar path: stop first if both levels are touched.
    if side == 1:
        if o <= stop: return o, "stop_gap"
        if o >= target: return target, "target"
        if l <= stop: return stop, "stop"
        if h >= target: return target, "target"
    else:
        if o >= stop: return o, "stop_gap"
        if o <= target: return target, "target"
        if h >= stop: return stop, "stop"
        if l <= target: return target, "target"
    return None

def backtest(rows, capital=10000., risk=.0025, roundtrip_cost=.5):
    """USD/ounce midpoint OHLC. Cost is assumed USD/oz round trip.
    No leverage (notional <= equity), fractional ounces, one position.
    EMA 9/21 crossover, ATR14 stop, target 1.5R: research baseline only.
    All decisions use completed candles; fills enter at next open.
    """
    if not (math.isfinite(capital) and capital > 0 and math.isfinite(risk) and 0 < risk <= .01 and math.isfinite(roundtrip_cost) and roundtrip_cost >= 0):
        raise ValueError("invalid config")
    eq = peak = capital
    dd = 0.
    trades = []
    fast = slow = atr = None
    prev_close = None
    signal = None
    pos = None
    day = None
    day_start = capital
    brake = False

    def close(p, price, when, reason):
        nonlocal eq, peak, dd
        pnl = p["qty"] * (p["side"] * (price - p["entry"]) - roundtrip_cost)
        eq += pnl
        peak = max(peak, eq)
        dd = max(dd, (peak-eq)/peak)
        trades.append({"entry_time":p["time"].isoformat(),"exit_time":when.isoformat(),
                       "side":"long" if p["side"] == 1 else "short","entry":p["entry"],
                       "exit":price,"qty_oz":p["qty"],"pnl_usd":pnl,"reason":reason})

    for i,(t,o,h,l,c) in enumerate(rows):
        if t.date() != day:
            day, day_start, brake = t.date(), eq, False
        if eq <= day_start*.99:
            brake = True
        if signal and pos is None and not brake and eq > 0 and i and t-rows[i-1][0] == timedelta(minutes=5):
            side, distance = signal
            qty = min(eq*risk/(distance+roundtrip_cost), eq/o)
            if qty > 0:
                pos = {"side":side,"qty":qty,"entry":o,"time":t,
                       "stop":o-side*distance,"target":o+side*distance*1.5}
        signal = None
        if pos:
            result = exit_price(pos["side"],o,h,l,pos["stop"],pos["target"])
            if result:
                close(pos, result[0], t, result[1])
                pos = None
            else:
                mark = eq + pos["qty"]*(pos["side"]*(c-pos["entry"])-roundtrip_cost)
                peak = max(peak, mark)
                dd = max(dd, (peak-mark)/peak)
        if eq <= day_start*.99:
            brake = True
        tr = h-l if prev_close is None else max(h-l,abs(h-prev_close),abs(l-prev_close))
        previous_diff = None if fast is None else fast-slow
        fast = c if fast is None else fast + 2/10*(c-fast)
        slow = c if slow is None else slow + 2/22*(c-slow)
        atr = tr if atr is None else (13*atr+tr)/14
        prev_close = c
        if i >= 29 and pos is None and not brake and atr > 0:
            diff = fast-slow
            if previous_diff <= 0 < diff: signal = (1,1.5*atr)
            elif previous_diff >= 0 > diff: signal = (-1,1.5*atr)
    if pos:
        close(pos,rows[-1][4],rows[-1][0]+timedelta(minutes=5),"end_of_data")
    wins = [x["pnl_usd"] for x in trades if x["pnl_usd"] > 0]
    losses = [-x["pnl_usd"] for x in trades if x["pnl_usd"] < 0]
    return {"mode":"offline_backtest","start_usd":capital,"end_usd":eq,
            "return_pct":100*(eq/capital-1),"max_drawdown_pct_approx":100*dd,
            "trade_count":len(trades),"win_rate":len(wins)/len(trades) if trades else None,
            "profit_factor":sum(wins)/sum(losses) if losses else None,
            "assumed_roundtrip_cost_usd_per_oz":roundtrip_cost,"trades":trades}

def self_test():
    assert exit_price(1,100,110,90,95,105) == (95,"stop")
    assert exit_price(-1,100,110,90,105,95) == (105,"stop")
    assert exit_price(1,90,100,89,95,105) == (90,"stop_gap")
    assert exit_price(-1,110,111,100,105,95) == (110,"stop_gap")
    rows=[]
    start=datetime(2024,1,1,tzinfo=timezone.utc)
    for i in range(300):
        o=2000+10*math.sin(i/7)
        c=2000+10*math.sin((i+1)/7)
        rows.append((start+timedelta(minutes=5*i),o,max(o,c)+.2,min(o,c)-.2,c))
    result=backtest(rows)
    assert result["trade_count"] > 0
    assert abs(result["end_usd"]-result["start_usd"]-sum(x["pnl_usd"] for x in result["trades"])) < 1e-8
    for trade in result["trades"]:
        assert trade["exit_time"] >= trade["entry_time"]
    assert backtest(rows) == result
    print("PASS: synthetic accounting, deterministic runs, stop-first and gap exits")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",nargs="?")
    p.add_argument("--capital",type=float,default=10000)
    p.add_argument("--risk",type=float,default=.0025)
    p.add_argument("--roundtrip-cost",type=float,default=.5)
    p.add_argument("--self-test",action="store_true")
    args=p.parse_args()
    if args.self_test: self_test()
    elif args.csv: print(json.dumps(backtest(load_csv(args.csv),args.capital,args.risk,args.roundtrip_cost),indent=2,allow_nan=False))
    else: p.error("provide a CSV or --self-test")
