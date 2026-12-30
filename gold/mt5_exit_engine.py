"""Experimental, opt-in dynamic exits for dedicated MT5 EUR demo hedging accounts."""
import math
import time
from mt5_bridge import BridgeError

ACTIVATE_EUR=1.50
PROTECT_EUR=.50
TRAIL_FRACTION=.50
MAX_HOLD_SECONDS=45*60


def ema(values,span):
    r=values[0]
    for v in values[1:]: r+=2/(span+1)*(v-r)
    return r


def momentum(m,symbol,now):
    rows=m.copy_rates_from_pos(symbol,m.TIMEFRAME_M5,1,80)
    if rows is None or len(rows)<50:return None
    bars=sorted(rows,key=lambda x:int(x["time"]))
    times=[int(r["time"]) for r in bars]
    if not -2<=now-times[-1]-300<=305 or any(b-a!=300 for a,b in zip(times[-25:],times[-24:])):
        return None
    c=[float(r["close"]) for r in bars]
    if not all(math.isfinite(x) and x>0 for x in c):return None
    return (ema(c[:-1],9)-ema(c[:-1],21),ema(c,9)-ema(c,21),times[-1]+300)


def policy(side,net,age,trend,opened):
    """Pure decision: close or tighten, never widen existing protection."""
    if age>=MAX_HOLD_SECONDS:return "CLOSE","timeout_45m"
    if trend is not None and trend[2]>opened:
        before,after,_=trend
        if side*after<0:return "CLOSE","m5_reversal"
        if net>=ACTIVATE_EUR and side*after<=max(0.,side*before):
            return "CLOSE","micro_profit_momentum_weak"
    if net>=ACTIVATE_EUR:return "TRAIL","protect_profit"
    return "HOLD","exit_wait"


class ExitEngine:
    def __init__(self,executor):
        self.e=executor
        self.m=executor.m

    def snapshot(self,pos):
        return (pos.ticket,pos.symbol,pos.magic,pos.type,pos.volume,pos.sl,pos.tp,pos.price_open,pos.time)

    def fresh_quote(self,symbol,now):
        q=self.m.symbol_info_tick(symbol)
        if q is None or not all(math.isfinite(x) for x in (q.bid,q.ask,q.time_msc)) or not 0<q.bid<q.ask or not -2<=now-q.time_msc/1000<=5:return None
        return q

    def net(self,p,price):
        money=self.m.order_calc_profit(p.type,p.symbol,p.volume,p.price_open,price)
        swap=float(getattr(p,"swap",0))
        if money is None or not math.isfinite(money) or not math.isfinite(swap):raise BridgeError("Exit profit estimate unavailable")
        return money+swap-self.e.cost

    def stop(self,p,q,info,net):
        side=1 if p.type==self.m.ORDER_TYPE_BUY else -1
        tick=float(info.trade_tick_size);point=float(info.point)
        if not all(math.isfinite(x) and x>0 for x in (tick,point)):raise BridgeError("Invalid exit contract")
        # Broker minimum distance and freeze level; leave one tick of cushion.
        dist=max(info.trade_stops_level,info.trade_freeze_level)*point+tick
        slippage=max(10*point,q.ask-q.bid)
        limit=q.bid-dist if side==1 else q.ask+dist
        legal=min(limit,p.tp-tick) if side==1 else max(limit,p.tp+tick)
        floor=math.floor if side==1 else math.ceil
        legal=round(floor(legal/tick)*tick,info.digits)
        desired=max(PROTECT_EUR,net*TRAIL_FRACTION)
        legal_net=self.net(p,legal-side*slippage)
        if legal_net<PROTECT_EUR or side*(legal-p.sl)<tick/2:return None
        target=min(desired,legal_net)
        # Find the price for the desired estimated protected profit.
        lo,hi=0.,1.
        for _ in range(32):
            mid=(lo+hi)/2
            candidate=p.sl+(legal-p.sl)*mid
            if self.net(p,candidate-side*slippage)>=target:hi=mid
            else:lo=mid
        candidate=p.sl+(legal-p.sl)*hi
        candidate=round((math.ceil if side==1 else math.floor)(candidate/tick)*tick,info.digits)
        candidate=min(candidate,legal) if side==1 else max(candidate,legal)
        if side*(candidate-p.sl)<tick/2 or self.net(p,candidate-side*slippage)<PROTECT_EUR-1e-8:return None
        return candidate

    def manage(self,positions,symbol,now,live_clock=False):
        if not positions:return None
        m=self.m;a=self.e.guarded()
        # Ticket-specific actions restricted to dedicated hedging accounts.
        if a.margin_mode!=m.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING:return None
        info=m.symbol_info(symbol)
        if info is None or (info.currency_base,info.currency_profit)!=("XAU","USD"):raise BridgeError("Exit symbol mismatch")
        if not math.isfinite(info.trade_tick_size) or info.trade_tick_size<=0 or not math.isfinite(info.point) or info.point<=0:
            raise BridgeError("Invalid exit contract")
        trend=momentum(m,symbol,now)
        for p in positions:
            self.e.guarded()
            if p.type not in (m.ORDER_TYPE_BUY,m.ORDER_TYPE_SELL) or not p.sl or not p.tp or p.time>now+2:
                raise BridgeError("Invalid exit position")
            q=self.fresh_quote(symbol,now)
            if q is None:return {"status":"EXIT_HOLD","reason":"exit_quote_stale"}
            side=1 if p.type==m.ORDER_TYPE_BUY else -1
            price=q.bid if side==1 else q.ask
            # At/through broker SL/TP: let broker reconcile, do not send competing request.
            if side*(price-p.sl)<=0 or side*(p.tp-price)<=0:
                return {"status":"EXIT_HOLD","reason":"broker_protection_pending"}
            net=self.net(p,price)
            action,reason=policy(side,net,now-p.time,trend,p.time)
            if action=="HOLD":continue
            if action=="TRAIL":
                sl=self.stop(p,q,info,net)
                if sl is None:continue
                req=dict(action=m.TRADE_ACTION_SLTP,position=p.ticket,symbol=symbol,sl=sl,tp=p.tp,magic=p.magic)
            else:
                if info.trade_exemode not in (m.SYMBOL_TRADE_EXECUTION_REQUEST,m.SYMBOL_TRADE_EXECUTION_INSTANT) and not info.filling_mode & 1:
                    return {"status":"EXIT_HOLD","reason":"exit_FOK_unavailable"}
                req=dict(action=m.TRADE_ACTION_DEAL,position=p.ticket,symbol=symbol,volume=p.volume,
                         type=m.ORDER_TYPE_SELL if side==1 else m.ORDER_TYPE_BUY,price=price,deviation=10,
                         magic=p.magic,comment="JEV demo exit",type_time=m.ORDER_TIME_GTC,type_filling=m.ORDER_FILLING_FOK)
            result={"status":"EXIT_PREVIEW","reason":reason,"exit_action":action,"ticket":p.ticket,
                    "estimated_net_eur":round(net,2)}
            if action=="TRAIL":result["new_stop"]=sl
            checked=m.order_check(req)
            if checked is None or checked.retcode!=0:return {"status":"EXIT_HOLD","reason":"exit_order_check_failed"}
            if not self.e.armed:return result
            self.e.guarded()
            current=m.positions_get()
            if current is None or sorted(self.snapshot(x) for x in current)!=sorted(self.snapshot(x) for x in positions) or m.orders_get()!=():
                raise BridgeError("Positions changed before exit; reconcile")
            latest=time.time() if live_clock else now
            fresh=self.fresh_quote(symbol,latest)
            if fresh is None:return {"status":"EXIT_HOLD","reason":"exit_quote_stale"}
            actual_price=fresh.bid if side==1 else fresh.ask
            if side*(actual_price-p.sl)<=0 or side*(p.tp-actual_price)<=0:
                return {"status":"EXIT_HOLD","reason":"broker_protection_pending"}
            fresh_net=self.net(p,actual_price)
            if policy(side,fresh_net,latest-p.time,trend,p.time)[0]!=action:
                return {"status":"EXIT_HOLD","reason":"exit_quote_changed"}
            if action=="TRAIL" and self.stop(p,fresh,info,fresh_net)!=sl:
                return {"status":"EXIT_HOLD","reason":"exit_quote_changed"}
            if action=="CLOSE" and abs(actual_price-price)>10*info.point:
                return {"status":"EXIT_HOLD","reason":"exit_quote_changed"}
            key=self.e.ledger.begin_exit(p.ticket,action,reason)
            self.e.guarded()
            sent=m.order_send(req)
            if sent is None or sent.retcode!=m.TRADE_RETCODE_DONE:
                raise BridgeError("Exit submission not confirmed; ledger locked, inspect terminal")
            self.e.guarded()
            after=m.positions_get()
            if after is None or m.orders_get()!=():raise BridgeError("Exit reconciliation incomplete")
            before_others=sorted(self.snapshot(x) for x in positions if x.ticket!=p.ticket)
            after_others=sorted(self.snapshot(x) for x in after if x.ticket!=p.ticket)
            if before_others!=after_others:raise BridgeError("Other positions changed during exit; inspect terminal")
            found=[x for x in after if x.ticket==p.ticket]
            if action=="CLOSE":
                if found:raise BridgeError("Exit incomplete; inspect terminal")
            else:
                if len(found)!=1:raise BridgeError("Trailing reconciliation inconclusive")
                x=found[0]
                if (x.ticket,x.symbol,x.magic,x.type,x.volume,x.tp,x.price_open,x.time)!=(p.ticket,p.symbol,p.magic,p.type,p.volume,p.tp,p.price_open,p.time) or abs(x.sl-sl)>info.trade_tick_size/2:
                    raise BridgeError("Trailing stop not confirmed; inspect terminal")
            self.e.ledger.finish_exit(key)
            result["status"]="DEMO_EXIT_CONFIRMED" if action=="CLOSE" else "DEMO_TRAIL_CONFIRMED"
            return result
        return None
