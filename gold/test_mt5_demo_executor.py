import unittest
from types import SimpleNamespace as NS
from mt5_demo_executor import Executor, Ledger, MAGIC, BridgeError, signal

NOW=10*3600+5
BAR=NOW-305

def candidate(*args): return 1,1.,BAR,"test_signal"

class Fake:
    ACCOUNT_TRADE_MODE_DEMO=0
    ACCOUNT_MARGIN_MODE_RETAIL_HEDGING=2
    SYMBOL_TRADE_EXECUTION_REQUEST=0
    SYMBOL_TRADE_EXECUTION_INSTANT=1
    ORDER_TYPE_BUY=0
    ORDER_TYPE_SELL=1
    TRADE_ACTION_DEAL=1
    ORDER_TIME_GTC=0
    ORDER_FILLING_FOK=0
    TRADE_RETCODE_DONE=10009
    def __init__(self):
        self.a=NS(login=1,server="Demo",trade_mode=0,currency="EUR",
                  equity=3000.,balance=3000.,trade_allowed=True,trade_expert=True,margin_free=3000.,margin=0.,margin_mode=2)
        self.t=NS(connected=True,trade_allowed=True)
        self.q=NS(bid=2000.,ask=2000.1,time_msc=NOW*1000)
        self.pos=();self.sent=0;self.reject=False;self.check_fail=False;self.margin=20.;self.factor=1.
        self.info=NS(currency_base="XAU",currency_profit="USD",trade_exemode=2,filling_mode=1,
                     volume_min=.01,trade_tick_size=.01,point=.01,digits=2,trade_stops_level=10)
    def terminal_info(self):return self.t
    def account_info(self):return self.a
    def positions_get(self):return self.pos
    def orders_get(self):return ()
    def symbol_select(self,*a):return True
    def symbol_info(self,*a):return self.info
    def symbol_info_tick(self,*a):return self.q
    def order_calc_profit(self,typ,symbol,volume,entry,exit):return (exit-entry)*(1 if typ==0 else -1)*self.factor
    def order_calc_margin(self,*a):return self.margin
    def order_check(self,req):return NS(retcode=1 if self.check_fail else 0)
    def order_send(self,req):
        self.sent+=1
        if self.reject:return None
        self.pos+= (NS(ticket=self.sent,symbol=req["symbol"],magic=MAGIC,volume=req["volume"],sl=req["sl"],tp=req["tp"],type=req["type"],price_open=req["price"]),)
        return NS(retcode=self.TRADE_RETCODE_DONE)

class Tests(unittest.TestCase):
    def setUp(self):
        self.api=Fake();self.ledger=Ledger(":memory:")
    def tearDown(self):self.ledger.db.close()
    def executor(self,armed=False):return Executor(self.api,self.ledger,1,"Demo",.1,armed)
    def run_step(self,armed=False):return self.executor(armed).step("XAUUSD",NOW,candidate)
    def test_preview(self):
        self.assertEqual(self.run_step()["status"],"PREVIEW");self.assertEqual(self.api.sent,0)
    def test_demo_order_and_dedup(self):
        self.assertEqual(self.run_step(True)["status"],"DEMO_ORDER_CONFIRMED")
        self.assertEqual(self.run_step(True)["reason"],"signal_already_submitted")
        self.api.pos=()
        self.assertEqual(self.run_step(True)["reason"],"signal_already_submitted")
        self.assertEqual(self.api.sent,1)
    def next_step(self, delta=300):
        now=NOW+delta
        self.api.q.time_msc=now*1000
        return self.executor(True).step("XAUUSD",now,lambda *a:(1,1.,BAR+delta,"new_signal"))
    def test_two_positions_then_limit(self):
        self.assertEqual(self.run_step(True)["status"],"DEMO_ORDER_CONFIRMED")
        self.assertEqual(self.next_step()["status"],"DEMO_ORDER_CONFIRMED")
        self.assertEqual(len(self.api.pos),2)
        self.assertEqual(self.next_step(600)["reason"],"position_limit")
        self.assertEqual(self.api.sent,2)
    def test_netting_one_position(self):
        self.run_step(True)
        self.api.a.margin_mode=0
        self.assertEqual(self.next_step()["reason"],"second_position_requires_hedging")
        self.assertEqual(self.api.sent,1)
    def test_headroom_reserved(self):
        self.run_step(True)
        self.api.a.equity=2972.
        self.assertIn(self.next_step()["reason"],("aggregate_risk_brake","minimum_lot_or_cost_exceeds_limits"))
        self.assertEqual(self.api.sent,1)
    def test_daily_attempt_limit_ten(self):
        _,day=self.ledger.risk(self.api.a,NOW)
        for i in range(9):
            self.assertTrue(self.ledger.claim(i,day));self.ledger.confirm(i)
        self.assertGreater(self.ledger.risk(self.api.a,NOW)[0],0)
        self.ledger.claim(9,day);self.ledger.confirm(9)
        self.assertEqual(self.ledger.risk(self.api.a,NOW)[0],0)
    def test_dashboard_pause(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            flag=Path(td)/"jev_pause.flag"
            flag.touch()
            with patch("mt5_demo_executor.PAUSE_FILE",flag):
                self.assertEqual(self.run_step(True)["reason"],"dashboard_paused")
                self.assertEqual(self.api.sent,0)
                flag.unlink()
                self.assertEqual(self.run_step(True)["status"],"DEMO_ORDER_CONFIRMED")
    def test_real(self):
        self.api.a.trade_mode=2
        with self.assertRaises(BridgeError):self.run_step(True)
        self.assertEqual(self.api.sent,0)
    def test_wrong_account(self):
        self.api.a.login=2
        with self.assertRaises(BridgeError):self.run_step(True)
    def test_budget(self):
        self.api.a.balance=self.api.a.equity=100000
        with self.assertRaises(BridgeError):self.run_step(True)
    def test_loss_brake(self):
        self.run_step()
        self.api.a.equity=2970.
        self.assertEqual(self.run_step(True)["reason"],"risk_brake")
    def test_drawdown_latched(self):
        self.run_step()
        self.api.a.equity=2940.
        self.assertEqual(self.run_step(True)["reason"],"risk_brake")
        self.api.a.equity=3000.
        self.assertEqual(self.run_step(True)["reason"],"risk_brake")
    def test_stale(self):
        self.api.q.time_msc-=6000
        self.assertEqual(self.run_step(True)["reason"],"quote_stale")
    def test_spread(self):
        self.api.q.ask+=.7
        self.assertEqual(self.run_step(True)["reason"],"spread")
    def test_lot_too_large(self):
        self.api.factor=3
        self.assertEqual(self.run_step(True)["reason"],"minimum_lot_or_cost_exceeds_limits")
    def test_check_fail(self):
        self.api.check_fail=True
        self.assertEqual(self.run_step(True)["reason"],"order_check_failed")
        self.assertEqual(self.api.sent,0)
    def test_uncertain_submission_latches(self):
        self.api.reject=True
        with self.assertRaises(BridgeError):self.run_step(True)
        with self.assertRaises(BridgeError):self.run_step(True)
        self.assertEqual(self.api.sent,1)
    def test_foreign_position(self):
        self.api.pos=(NS(magic=7),)
        with self.assertRaises(BridgeError):self.run_step(True)
    def test_missing_history_no_signal(self):
        self.api.TIMEFRAME_M5=5
        self.api.copy_rates_from_pos=lambda *args:None
        self.assertEqual(signal(self.api,"XAUUSD",NOW)[0],0)
    def test_actual_mtf_signal_and_filter(self):
        from mt5_demo_executor import WIDTHS
        now=2000000000
        for label,width in WIDTHS.items():setattr(self.api,"TIMEFRAME_"+label,width)
        def bars(symbol,width,start,count):
            self.assertEqual(start,1)
            end=(now//width-1)*width
            values=[2000.] * 149 + [2001.] if width==300 else [1900.+i for i in range(150)]
            return [dict(time=end-(149-i)*width,close=v,high=v+.1,low=v-.1) for i,v in enumerate(values)]
        now=now-now%300+5
        self.api.copy_rates_from_pos=bars
        side,atr,bar,reason=signal(self.api,"XAUUSD",now)
        self.assertEqual(side,1);self.assertGreater(atr,0)
        def disagree(symbol,width,start,count):
            rows=bars(symbol,width,start,count)
            if width==86400:
                for i,r in enumerate(rows):
                    r.update(close=2100-i,high=2100-i+.1,low=2100-i-.1)
            return rows
        self.api.copy_rates_from_pos=disagree
        self.assertEqual(signal(self.api,"XAUUSD",now)[0],0)
    def test_hold_signal(self):
        result=self.executor(True).step("XAUUSD",NOW,lambda *a:(0,0,0,"no_signal"))
        self.assertEqual(result["status"],"HOLD");self.assertEqual(self.api.sent,0)

if __name__=="__main__":unittest.main()
