"""One delayed paper scenario. All prices, quantities and cash use Decimal."""
from decimal import Decimal as D


def walk(levels, wanted, buying, limit=None):
    amount = value = D(0)
    last = None
    for price in sorted(levels,reverse=not buying):
        if limit is not None and ((buying and price>limit) or (not buying and price<limit)):
            break
        take = min(wanted-amount,levels[price])
        amount += take
        value += take*price
        last = price
        if amount == wanted:
            break
    return amount,value,last


class Scenario:
    def __init__(self,contract,ms):
        self.ms = ms
        self.size = D(contract["size_btc"])
        self.flatten_ns = contract["flatten_delay_ms"]*10**6
        self.fees = {v:D(f) for v,f in contract["fees"].items()}
        self.bal = {v:{k:D(x) for k,x in wallet.items()} for v,wallet in contract["initial"].items()}
        self.start_cash = sum(w["usd"] for w in self.bal.values())
        self.start_btc = sum(w["btc"] for w in self.bal.values())
        self.first_mark = self.pending = self.halt = self.used_versions = None
        self.pairs = self.attempts = self.legged = self.depleted = self.passes = 0

    def observe(self,now,books,mark):
        if self.first_mark is None:
            self.first_mark = mark
        if self.halt or self.pending:
            return
        versions = tuple(b.at for b in books.values())
        if self.used_versions and any(a==b for a,b in zip(self.used_versions,versions)):
            return
        for buy,sell in (("coinbase","gemini"),("gemini","coinbase")):
            if min(books[buy].asks)>=max(books[sell].bids):
                continue
            q,cost,ask = walk(books[buy].asks,self.size,True)
            r,sale,bid = walk(books[sell].bids,self.size,False)
            if q!=self.size or r!=q or sale*(1-self.fees[sell])<=cost*(1+self.fees[buy]):
                self.passes += 1
                continue
            if self.bal[buy]["usd"]<q*ask*(1+self.fees[buy]) or self.bal[sell]["btc"]<q:
                self.depleted += 1
                continue
            self.attempts += 1
            self.used_versions = versions
            self.pending = (now+self.ms*10**6,[(buy,True,q,ask),(sell,False,q,bid)],False)
            return

    def advance(self,now,books,age):
        while self.pending and self.pending[0]<=now:
            due,legs,recovery = self.pending
            self.pending = None
            filled = []
            for v,buying,size,limit in legs:
                b = books[v]
                quantity = D(0)
                if b.at is not None and 0 <= due-b.at <= age:
                    quantity,value,_ = walk(b.asks if buying else b.bids,size,buying,limit)
                    debit = value*(1+self.fees[v])
                    wallet = self.bal[v]
                    if buying and debit<=wallet["usd"]:
                        wallet["usd"] -= debit
                        wallet["btc"] += quantity
                    elif not buying and quantity<=wallet["btc"]:
                        wallet["usd"] += value*(1-self.fees[v])
                        wallet["btc"] -= quantity
                    else:
                        quantity = D(0)
                filled.append(quantity)
            self.used_versions = tuple(b.at for b in books.values())
            if recovery:
                if filled[0]!=legs[0][2]:
                    self.halt = "unresolved paper exposure"
                continue
            residual = filled[0]-filled[1]
            if residual:
                self.legged += 1
                venue = legs[0 if residual>0 else 1][0]
                self.pending = (due+self.flatten_ns,[(venue,residual<0,abs(residual),None)],True)
            elif filled[0]>0:
                self.pairs += 1

    def summary(self,mark):
        result = dict(latency_ms=self.ms,attempts=self.attempts,paired=self.pairs,unmatched=self.legged,
                      depleted_updates=self.depleted,passed_updates=self.passes,halt=self.halt,
                      pending=bool(self.pending),balances=self.bal)
        if mark is not None:
            cash = sum(w["usd"] for w in self.bal.values())
            btc = sum(w["btc"] for w in self.bal.values())
            result.update(last_trusted_mark=mark,equity=cash+btc*mark,
                          matched_hold=self.start_cash+self.start_btc*mark,
                          cash_benchmark=self.start_cash+self.start_btc*self.first_mark,
                          excess_vs_hold=cash-self.start_cash+(btc-self.start_btc)*mark)
        return result
