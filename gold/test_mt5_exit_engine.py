import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from mt5_demo_executor import Executor,Ledger,BridgeError
from mt5_exit_engine import policy,ExitEngine,MAX_HOLD_SECONDS
from test_mt5_demo_executor import Fake, NOW, candidate

class ExitFake(Fake):
    TRADE_ACTION_SLTP=6
    TIMEFRAME_M5=5
    def __init__(self):
        super().__init__()
        self.info.trade_freeze_level=0
        self.last_request=None
    def copy_rates_from_pos(self,*args):return None
    def order_send(self,req):
        self.last_request=dict(req)
        if "position" not in req:
            result=super().order_send(req)
            if result is not None:
                self.pos[-1].time=NOW;self.pos[-1].swap=0.
            return result
        self.sent+=1
        if self.reject:return None
        if req["action"]==self.TRADE_ACTION_SLTP:
            self.pos=tuple(NS(**{**vars(p),"sl":req["sl"]}) if p.ticket==req["position"] else p for p in self.pos)
        else:
            self.pos=tuple(p for p in self.pos if p.ticket!=req["position"])
        return NS(retcode=self.TRADE_RETCODE_DONE)

class Tests(unittest.TestCase):
    def setUp(self):
        self.api=ExitFake();self.ledger=Ledger(":memory:")
        self.e=Executor(self.api,self.ledger,1,"Demo",.1,True,True)
        self.e.step("XAUUSD",NOW,candidate)
        self.now=NOW+60
    def tearDown(self):self.ledger.db.close()
    def quote(self,bid,ask):
        self.api.q=NS(bid=bid,ask=ask,time_msc=self.now*1000)
    def step(self,trend=None,armed=True):
        self.e.armed=armed
        with patch("mt5_exit_engine.momentum",return_value=trend):
            return self.e.step("XAUUSD",self.now,lambda *a:(0,0.,0,"no_signal"))
    def test_micro_profit_close(self):
        self.quote(2001.8,2001.9)
        r=self.step((.4,.2,NOW+30))
        self.assertEqual((r["status"],r["reason"]),("DEMO_EXIT_CONFIRMED","micro_profit_momentum_weak"))
        self.assertEqual(self.api.pos,());self.assertEqual(self.api.last_request["type"],self.api.ORDER_TYPE_SELL)
        self.assertEqual(self.api.last_request["position"],1)
    def test_trailing_improves_and_keeps_tp(self):
        self.quote(2001.8,2001.9)
        old=self.api.pos[0]
        r=self.step((.2,.4,NOW+30))
        self.assertEqual(r["status"],"DEMO_TRAIL_CONFIRMED")
        self.assertGreater(self.api.pos[0].sl,old.sl)
        self.assertEqual(self.api.pos[0].tp,old.tp)
        self.assertGreaterEqual(ExitEngine(self.e).net(self.api.pos[0],self.api.pos[0].sl-.1),.5-1e-8)
        self.quote(2001.6,2001.7)
        old_sl=self.api.pos[0].sl
        self.step((.2,.4,NOW+30))
        self.assertGreaterEqual(self.api.pos[0].sl,old_sl)
    def test_exit_preview_no_change(self):
        self.quote(2001.8,2001.9)
        r=self.step((.4,.2,NOW+30),False)
        self.assertEqual(r["status"],"EXIT_PREVIEW");self.assertEqual(self.api.sent,1)
    def test_reversal_loss(self):
        self.quote(1999.8,1999.9)
        r=self.step((.2,-.1,NOW+30))
        self.assertEqual(r["reason"],"m5_reversal");self.assertEqual(self.api.pos,())
    def test_timeout_even_when_pause(self):
        import tempfile
        from pathlib import Path
        self.now=NOW+MAX_HOLD_SECONDS
        self.quote(2000.,2000.1)
        with tempfile.TemporaryDirectory() as td:
            flag=Path(td)/"jev_pause.flag";flag.touch()
            with patch("mt5_demo_executor.PAUSE_FILE",flag):
                self.assertEqual(self.step()["reason"],"timeout_45m")
        self.assertEqual(self.api.pos,())
    def test_stale_no_exit(self):
        self.now=NOW+MAX_HOLD_SECONDS
        self.assertEqual(self.step()["reason"],"exit_quote_stale");self.assertEqual(self.api.sent,1)
    def test_uncertain_exit_latches(self):
        self.quote(2001.8,2001.9);self.api.reject=True
        with self.assertRaises(BridgeError):self.step((.4,.2,NOW+30))
        with self.assertRaises(BridgeError):self.step()
        self.assertEqual(self.api.sent,2)
    def test_real_blocked(self):
        self.api.a.trade_mode=2
        with self.assertRaises(BridgeError):self.step()
        self.assertEqual(self.api.sent,1)
    def test_protection_crossed_no_competing_order(self):
        self.quote(2003.,2003.1)
        self.assertEqual(self.step()["reason"],"broker_protection_pending")
        self.assertEqual(self.api.sent,1)
    def test_short_trailing(self):
        p=self.api.pos[0];p.type=self.api.ORDER_TYPE_SELL;p.price_open=2000.;p.sl=2001.5;p.tp=1997.75
        self.quote(1998.2,1998.3)
        r=self.step((-.2,-.4,NOW+30))
        self.assertEqual(r["status"],"DEMO_TRAIL_CONFIRMED")
        self.assertLess(self.api.pos[0].sl,2001.5);self.assertEqual(self.api.pos[0].tp,1997.75)
    def test_old_trend_does_not_close(self):
        self.assertEqual(policy(1,.4,60,(.2,-.2,NOW),NOW)[0],"HOLD")
    def test_netting_falls_back_to_broker(self):
        self.api.a.margin_mode=0
        self.quote(2001.8,2001.9)
        self.assertEqual(self.step((.4,.2,NOW+30))["reason"],"second_position_requires_hedging")
        self.assertEqual(self.api.sent,1)

if __name__=="__main__":unittest.main()
