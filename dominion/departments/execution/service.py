"""Paper IOC execution against the later observed top of book."""
from dominion.departments.risk.service import authorize
from dominion.departments.portfolio.service import apply_fill

def execute(state,intent,quote,policy):
    q,reason=authorize(state,intent,quote,policy)
    result={"agent":intent.agent,"symbol":quote.symbol,"intent":intent.record(),"quote_id":quote.id,
            "at":quote.at,"status":"rejected","reason":reason}
    if not q:
        return result
    buy=intent.side=="buy"
    price=(quote.ask*(1+policy.slippage) if buy else quote.bid*(1-policy.slippage))
    notional=q*price
    result.update(status="filled" if q==intent.quantity else "partial_ioc", side=intent.side,
                  qty=str(q),price=str(price),notional=str(notional),fee=str(notional*policy.fee))
    apply_fill(state["accounts"][intent.agent],result)
    return result
