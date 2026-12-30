"""Experimental MT5 demo executor. Defaults to preview; never runs on live accounts.
Use a dedicated EUR 3,000 demo terminal, with no other traders/robots.
"""
import argparse
import json
import math
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from mt5_bridge import DemoBridge, BridgeError, write_snapshot, FRAMES

CAPITAL = 3000.
RISK = 3.
DAY_LOSS = 30.
DRAWDOWN = 60.
MAX_TRADES = 10
MAX_POSITIONS = 2
MAGIC = 26093005
PAUSE_FILE = Path('jev_pause.flag')
WIDTHS = dict(M5=300, M15=900, H1=3600, H4=14400, D1=86400)


def ema(values, span):
    result = values[0]
    for v in values[1:]:
        result += 2 / (span + 1) * (v - result)
    return result


def signal(m, symbol, now):
    """Experimental adaptation of research04 EMA crossing to broker bars.
    Only closed bars; higher frames filter direction. No validated edge."""
    frames = {}
    for frame in FRAMES:
        rows = m.copy_rates_from_pos(symbol, getattr(m, "TIMEFRAME_" + frame), 1, 150)
        if rows is None or len(rows) < 121:
            return 0, 0., 0, "missing_history"
        bars = sorted(rows, key=lambda x: int(x["time"]))
        stamps = [int(x["time"]) for x in bars]
        if len(set(stamps)) != len(stamps) or stamps[-1] + WIDTHS[frame] > now + 2:
            return 0, 0., 0, "invalid_history"
        if frame == "M5" and (now - stamps[-1] - 300 > 30 or
                               any(b-a != 300 for a,b in zip(stamps[-25:],stamps[-24:]))):
            return 0, 0., 0, "stale_or_gap"
        values = [float(x["close"]) for x in bars]
        if not all(math.isfinite(x) and x > 0 for x in values):
            return 0, 0., 0, "invalid_history"
        frames[frame] = (bars, values)
    bars, c = frames["M5"]
    before = ema(c[:-1], 9) - ema(c[:-1], 21)
    after = ema(c, 9) - ema(c, 21)
    side = 1 if before <= 0 < after else -1 if before >= 0 > after else 0
    if not side or any(side * (ema(frames[f][1],36)-ema(frames[f][1],120)) <= 0 for f in FRAMES[1:]):
        return 0, 0., int(bars[-1]["time"]), "no_aligned_cross"
    tr = []
    for i in range(1,len(bars)):
        h,l = float(bars[i]["high"]),float(bars[i]["low"])
        if not (math.isfinite(h) and math.isfinite(l) and 0 < l <= c[i] <= h):
            return 0, 0., 0, "invalid_ohlc"
        tr.append(max(h-l,abs(h-c[i-1]),abs(l-c[i-1])))
    atr = sum(tr[:14])/14
    for v in tr[14:]: atr += (v-atr)/14
    return side, atr, int(bars[-1]["time"]), "experimental_mtf_cross"


class Ledger:
    """Persistent account pin, equity brakes and at-most-once submission journal."""
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, body TEXT);"
                              "CREATE TABLE IF NOT EXISTS attempts (bar INTEGER PRIMARY KEY, day TEXT, status TEXT);"
                              "CREATE TABLE IF NOT EXISTS exit_actions (id INTEGER PRIMARY KEY, ticket INTEGER, action TEXT, reason TEXT, status TEXT);")

    def risk(self, account, now):
        day = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
        old = self.db.execute("SELECT body FROM state WHERE id=1").fetchone()
        identity = [account.login, account.server]
        if old:
            s = json.loads(old[0])
            if s["identity"] != identity: raise BridgeError("Ledger account mismatch")
        else:
            if abs(account.balance-CAPITAL) > .01 or abs(account.equity-CAPITAL) > .01:
                raise BridgeError("Fresh dedicated 3000 EUR demo required")
            s = dict(identity=identity, day=day, start=CAPITAL, peak=CAPITAL, daily=False, halted=False)
        equity = account.equity
        if s["day"] != day:
            s.update(day=day, start=equity, daily=False)
        s["peak"] = max(s["peak"], equity)
        s["daily"] = s["daily"] or s["start"]-equity >= DAY_LOSS
        s["halted"] = s["halted"] or s["peak"]-equity >= DRAWDOWN or CAPITAL-equity >= DRAWDOWN
        self.db.execute("INSERT OR REPLACE INTO state VALUES(1,?)",(json.dumps(s),))
        self.db.commit()
        bad = self.db.execute("SELECT 1 FROM attempts WHERE status!='confirmed' LIMIT 1").fetchone()
        if bad or self.db.execute("SELECT 1 FROM exit_actions WHERE status!='confirmed' LIMIT 1").fetchone():
            raise BridgeError("Unresolved order submission: stop and reconcile manually")
        n = self.db.execute("SELECT count(*) FROM attempts WHERE day=?",(day,)).fetchone()[0]
        if s["daily"] or s["halted"] or n >= MAX_TRADES: return 0.,day
        return max(0., min(MAX_POSITIONS*RISK, DAY_LOSS-(s["start"]-equity), DRAWDOWN-(s["peak"]-equity),
                           DRAWDOWN-(CAPITAL-equity))),day

    def begin_exit(self,ticket,action,reason):
        cur=self.db.execute("INSERT INTO exit_actions(ticket,action,reason,status) VALUES(?,?,?,'pending')",(ticket,action,reason))
        self.db.commit()
        return cur.lastrowid

    def finish_exit(self,key):
        self.db.execute("UPDATE exit_actions SET status='confirmed' WHERE id=?",(key,));self.db.commit()

    def dashboard(self, equity):
        row=self.db.execute("SELECT body FROM state WHERE id=1").fetchone()
        if not row:return None
        s=json.loads(row[0])
        attempts=self.db.execute("SELECT count(*) FROM attempts WHERE day=?",(s["day"],)).fetchone()[0]
        last=self.db.execute("SELECT action,reason,status FROM exit_actions ORDER BY id DESC LIMIT 1").fetchone()
        return dict(last_exit=dict(zip(("action","reason","status"),last)) if last else None,attempts=attempts,daily_drawdown=round(max(0.,s["start"]-equity),2),
                    daily_brake=s["daily"],drawdown=round(max(0.,s["peak"]-equity),2),halted=s["halted"])

    def claim(self, bar, day):
        try:
            self.db.execute("INSERT INTO attempts VALUES(?,?,'pending')",(bar,day));self.db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def confirm(self, bar):
        self.db.execute("UPDATE attempts SET status='confirmed' WHERE bar=?",(bar,)); self.db.commit()


class Executor:
    def __init__(self, mt5, ledger, login, server, cost, armed=False, dynamic_exit=False):
        if not math.isfinite(cost) or cost < 0: raise ValueError("Invalid estimated round-trip cost")
        self.m, self.ledger, self.bridge = mt5, ledger, DemoBridge(mt5)
        self.expected, self.cost, self.armed = (login,server), cost, armed
        self.dynamic_exit=dynamic_exit

    def guarded(self):
        a,t = self.bridge.account()
        if (a.login,a.server)!=self.expected: raise BridgeError("Account not explicitly authorized")
        if not (a.trade_allowed and a.trade_expert and t.trade_allowed) and self.armed:
            raise BridgeError("Automated trading disabled")
        return a

    @staticmethod
    def signature(positions):
        return sorted((p.ticket,p.symbol,p.magic,p.type,p.volume,p.sl,p.tp) for p in positions)

    def remaining_risk(self, positions, symbol, q):
        total=0.
        for p in positions:
            if p.type not in (self.m.ORDER_TYPE_BUY,self.m.ORDER_TYPE_SELL):
                raise BridgeError("Unknown position direction")
            price=q.bid if p.type==self.m.ORDER_TYPE_BUY else q.ask
            # Reserve at least entry-to-stop risk and current equity-to-stop risk.
            values=[self.m.order_calc_profit(p.type,symbol,p.volume,start,p.sl)
                    for start in (p.price_open,price)]
            if any(v is None or not math.isfinite(v) for v in values):
                raise BridgeError("Existing position risk unavailable")
            total+=max(0.,-min(values))+self.cost
        return total

    def step(self, symbol, now=None, provider=signal):
        m=self.m;live_clock=now is None;now=time.time() if live_clock else now
        a=self.guarded()
        positions,orders=m.positions_get(),m.orders_get()
        if positions is None or orders is None: raise BridgeError("Position/order query failed")
        if orders or len(positions)>MAX_POSITIONS or any(p.magic!=MAGIC or p.symbol!=symbol or not p.sl or not p.tp for p in positions):
            raise BridgeError("Unexpected or unprotected position/order; inspect terminal")
        risk,day=self.ledger.risk(a,now)
        if self.dynamic_exit and positions:
            from mt5_exit_engine import ExitEngine
            exit_result=ExitEngine(self).manage(positions,symbol,now,live_clock)
            if exit_result is not None:return exit_result
        if len(positions)>=MAX_POSITIONS:
            return {"status":"HOLD","reason":"position_limit"}
        if positions and a.margin_mode!=m.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING:
            return {"status":"HOLD","reason":"second_position_requires_hedging"}
        if risk<=self.cost: return {"status":"HOLD","reason":"risk_brake"}
        if PAUSE_FILE.exists(): return {"status":"HOLD","reason":"dashboard_paused"}
        if not 7<=datetime.fromtimestamp(now,timezone.utc).hour<20:
            return {"status":"HOLD","reason":"session"}
        if not m.symbol_select(symbol,True): raise BridgeError("Symbol unavailable")
        info=m.symbol_info(symbol)
        if info is None or (info.currency_base,info.currency_profit)!=("XAU","USD"):
            raise BridgeError("Only exact XAU/USD contract supported")
        side,atr,bar,reason=provider(m,symbol,now)
        if side==0: return {"status":"HOLD","reason":reason}
        if side not in (-1,1) or not math.isfinite(atr) or atr<=0 or not 0<=now-bar-300<=30:
            raise BridgeError("Invalid or expired signal")
        q=m.symbol_info_tick(symbol)
        if q is None or not all(math.isfinite(v) for v in (q.bid,q.ask,q.time_msc)) or not 0<q.bid<q.ask or not -2<=now-q.time_msc/1000<=5:
            return {"status":"HOLD","reason":"quote_stale"}
        if q.ask-q.bid>min(.50,atr*.20): return {"status":"HOLD","reason":"spread"}
        if positions and any(p.type!=(m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL) for p in positions):
            return {"status":"HOLD","reason":"no_opposing_positions"}
        risk=min(RISK,risk-self.remaining_risk(positions,symbol,q))
        if risk<=self.cost: return {"status":"HOLD","reason":"aggregate_risk_brake"}
        if info.trade_exemode not in (m.SYMBOL_TRADE_EXECUTION_REQUEST,m.SYMBOL_TRADE_EXECUTION_INSTANT) and not info.filling_mode & 1:
            return {"status":"HOLD","reason":"FOK_unavailable"}
        volume=info.volume_min; tick=info.trade_tick_size; point=info.point
        if not all(math.isfinite(v) and v>0 for v in (volume,tick,point)): raise BridgeError("Invalid contract")
        entry=q.ask if side==1 else q.bid
        distance=max(1.5*atr,(q.ask-q.bid)+info.trade_stops_level*point+tick)
        # Round away from entry; stop and target must be valid server-side.
        rounding=math.floor if side==1 else math.ceil
        sl=round(rounding((entry-side*distance)/tick)*tick,info.digits)
        tp=round((math.ceil if side==1 else math.floor)((entry+side*distance*1.5)/tick)*tick,info.digits)
        typ=m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL
        # Include adverse execution allowance (not a guarantee against gaps).
        worst=entry+side*max(10*point,q.ask-q.bid)
        pnl=m.order_calc_profit(typ,symbol,volume,worst,sl)
        gain=m.order_calc_profit(typ,symbol,volume,worst,tp)
        margin=m.order_calc_margin(typ,symbol,volume,entry)
        if any(v is None or not math.isfinite(v) for v in (pnl,gain,margin)):
            raise BridgeError("Broker calculation failed")
        if pnl>=0 or -pnl+self.cost>risk or gain-self.cost < -pnl+self.cost or not 0<margin<=min(150-a.margin,a.margin_free):
            return {"status":"HOLD","reason":"minimum_lot_or_cost_exceeds_limits"}
        req=dict(action=m.TRADE_ACTION_DEAL,symbol=symbol,volume=volume,type=typ,price=entry,
                 sl=sl,tp=tp,deviation=10,magic=MAGIC,comment="JEV demo MTF",
                 type_time=m.ORDER_TIME_GTC,type_filling=m.ORDER_FILLING_FOK)
        checked=m.order_check(req)
        if checked is None or checked.retcode!=0:
            return {"status":"HOLD","reason":"order_check_failed"}
        result=dict(status="PREVIEW",signal=reason,side=side,volume=volume,stop=sl,target=tp,
                    estimated_risk_eur=round(-pnl+self.cost,2),estimated_gain_eur=round(gain-self.cost,2))
        if not self.armed: return result
        latest_account=self.guarded()
        # Last check immediately before submission; dedicated terminal required.
        current=m.positions_get()
        if current is None or self.signature(current)!=self.signature(positions) or m.orders_get()!=():
            raise BridgeError("Account positions changed immediately before submission")
        fresh=m.symbol_info_tick(symbol)
        latest=time.time() if live_clock else now
        if (fresh is None or not all(math.isfinite(v) for v in (fresh.bid,fresh.ask,fresh.time_msc))
            or not 0<fresh.bid<fresh.ask or not -2<=latest-fresh.time_msc/1000<=5
            or not 0<=latest-bar-300<=30 or fresh.ask-fresh.bid>min(.50,atr*.20)
            or abs((fresh.ask if side==1 else fresh.bid)-entry)>10*point):
            return {"status":"HOLD","reason":"quote_changed_before_send"}
        latest_risk,latest_day=self.ledger.risk(latest_account,latest)
        risk=min(risk,RISK,latest_risk-self.remaining_risk(current,symbol,fresh))
        if latest_day!=day or -pnl+self.cost>risk or margin>min(150-latest_account.margin,latest_account.margin_free):
            return {"status":"HOLD","reason":"risk_changed_before_send"}
        if PAUSE_FILE.exists(): return {"status":"HOLD","reason":"dashboard_paused"}
        if not self.ledger.claim(bar,day): return {"status":"HOLD","reason":"signal_already_submitted"}
        self.guarded()
        sent=m.order_send(req)
        if sent is None or sent.retcode!=m.TRADE_RETCODE_DONE:
            raise BridgeError("Submission not confirmed; ledger locked, inspect terminal")
        self.guarded()
        opened=m.positions_get()
        remaining=m.orders_get()
        known={p.ticket for p in positions}
        if opened is None or len(opened)!=len(positions)+1 or remaining!=():
            raise BridgeError("Fill reconciliation inconclusive; inspect terminal")
        existing=[p for p in opened if p.ticket in known]
        added=[p for p in opened if p.ticket not in known]
        if len(added)!=1 or self.signature(existing)!=self.signature(positions):
            raise BridgeError("Existing positions changed or new fill ambiguous; inspect terminal")
        p=added[0]
        if p.symbol!=symbol or p.magic!=MAGIC or abs(p.volume-volume)>1e-8 or abs(p.sl-sl)>tick/2 or abs(p.tp-tp)>tick/2:
            raise BridgeError("Fill or protection mismatch; inspect terminal immediately")
        if p.type!=typ:
            raise BridgeError("Fill direction mismatch; inspect terminal immediately")
        actual=m.order_calc_profit(typ,symbol,volume,p.price_open,p.sl)
        if actual is None or not math.isfinite(actual) or actual>=0 or -actual+self.cost>risk:
            raise BridgeError("Fill risk exceeds estimate; inspect terminal immediately")
        self.ledger.confirm(bar)
        result["status"]="DEMO_ORDER_CONFIRMED"
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--account",type=int,required=True)
    p.add_argument("--server",required=True)
    p.add_argument("--cost-eur",type=float,required=True,help="Estimated round-trip cost at minimum lot")
    p.add_argument("--symbol",default="XAUUSD")
    p.add_argument("--arm-demo",action="store_true",help="Explicitly enable experimental DEMO orders")
    p.add_argument("--dynamic-exit",action="store_true",help="Opt in to experimental dynamic exits; preview unless demo armed")
    p.add_argument("--watch",action="store_true")
    args=p.parse_args()
    import MetaTrader5 as mt5
    # Exclusive lock, retained on hard process failure for manual inspection.
    lock=Path("jev_demo_executor.lock")
    fd=lock.open("x");fd.close()
    ledger=None
    try:
        if not mt5.initialize(): raise BridgeError("MT5 initialization failed")
        ledger=Ledger("jev_demo_orders.db" if args.arm_demo else ":memory:")
        e=Executor(mt5,ledger,args.account,args.server,args.cost_eur,args.arm_demo,args.dynamic_exit)
        from mt5_telemetry import Telemetry
        telemetry=Telemetry(mt5, MAGIC)
        while True:
            status=e.step(args.symbol)
            account=e.guarded()
            status.update(telemetry.snapshot(account,args.symbol))
            status["risk_state"]=ledger.dashboard(account.equity)
            e.guarded()
            status.update(mode="DEMO_ARMED" if args.arm_demo else "PREVIEW",
                          exit_profile="DYNAMIC_EXPERIMENTAL" if args.dynamic_exit else "BROKER_SL_TP",
                          limits=dict(capital=CAPITAL,daily_loss=DAY_LOSS,max_positions=MAX_POSITIONS,
                                      max_attempts=MAX_TRADES,risk_per_trade=RISK,drawdown=DRAWDOWN),
                          timestamp_utc=datetime.now(timezone.utc).isoformat())
            write_snapshot("jev_demo_status.json",status);print(json.dumps(status),flush=True)
            if not args.watch: break
            time.sleep(2)
    except KeyboardInterrupt:
        write_snapshot("jev_demo_status.json",{"status":"STOPPED","timestamp_utc":datetime.now(timezone.utc).isoformat(),"note":"Existing positions remain with broker SL/TP"})
    except Exception as exc:
        msg=str(exc) if isinstance(exc,BridgeError) else type(exc).__name__
        write_snapshot("jev_demo_status.json",{"status":"BLOCKED","timestamp_utc":datetime.now(timezone.utc).isoformat(),"error":msg})
        p.exit(1,msg+"\n")
    finally:
        if ledger: ledger.db.close()
        mt5.shutdown();lock.unlink(missing_ok=True)

if __name__=="__main__": main()
