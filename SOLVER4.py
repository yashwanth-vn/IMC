from datamodel import TradingState, OrderDepth, Order
from typing import Dict, List
import json, math

# ── POSITION LIMITS ─────────────────────────────────────────────
POS_LIM = {"ASH_COATED_OSMIUM": 20, "INTARIAN_PEPPER_ROOT": 20}

# ── ACO CONFIG (STABLE MEAN REVERSION) ──────────────────────────
ACO_FAIR = 10000
ACO_HALF = 3
ACO_TAKE_DEV = 6
ACO_TAKE_QTY = 6
ACO_MM_QTY = 4
ACO_SOFT_CAP = 10
ACO_HARD_CAP = 16
ACO_WIN = 50

# ── IPR CONFIG (SAFE MARKET MAKING) ─────────────────────────────
IPR_EMA_A = 0.08
IPR_HALF = 5
IPR_MM_QTY = 3
IPR_SOFT_CAP = 6
IPR_HARD_CAP = 10
IPR_Z_THRESH = 2.2
IPR_Z_QTY = 2
IPR_WIN = 50


class Trader:

    def __init__(self):
        self._aco_buf = []
        self._ipr_buf = []
        self._ipr_ema = 0.0
        self._ipr_init = False

    def run(self, state: TradingState):
        if state.traderData:
            try:
                data = json.loads(state.traderData)
                self._aco_buf = data.get("ab", [])
                self._ipr_buf = data.get("ib", [])
                self._ipr_ema = data.get("ie", 0.0)
                self._ipr_init = data.get("ii", False)
            except:
                pass

        result = {}

        for sym, depth in state.order_depths.items():
            pos = state.position.get(sym, 0)
            mid = self.mid_price(depth)

            if mid is None:
                result[sym] = []
                continue

            if sym == "ASH_COATED_OSMIUM":
                self._aco_buf.append(mid)
                self._aco_buf = self._aco_buf[-ACO_WIN:]
                result[sym] = self.trade_aco(depth, pos, mid)

            elif sym == "INTARIAN_PEPPER_ROOT":
                if not self._ipr_init:
                    self._ipr_ema = mid
                    self._ipr_init = True
                else:
                    self._ipr_ema += IPR_EMA_A * (mid - self._ipr_ema)

                self._ipr_buf.append(mid)
                self._ipr_buf = self._ipr_buf[-IPR_WIN:]
                result[sym] = self.trade_ipr(depth, pos, mid)

        traderData = json.dumps({
            "ab": self._aco_buf,
            "ib": self._ipr_buf,
            "ie": self._ipr_ema,
            "ii": self._ipr_init
        })

        return result, 0, traderData

    # ── HELPERS ─────────────────────────────────────────────

    def mid_price(self, d: OrderDepth):
        if d.buy_orders and d.sell_orders:
            return (max(d.buy_orders) + min(d.sell_orders)) / 2
        return None

    def top_book(self, d: OrderDepth):
        bb = max(d.buy_orders) if d.buy_orders else None
        ba = min(d.sell_orders) if d.sell_orders else None
        bb_v = d.buy_orders.get(bb, 0)
        ba_v = abs(d.sell_orders.get(ba, 0))
        return bb, bb_v, ba, ba_v

    def zscore(self, buf, val):
        if len(buf) < 5:
            return 0
        mu = sum(buf) / len(buf)
        std = math.sqrt(sum((x - mu) ** 2 for x in buf) / len(buf))
        return (val - mu) / (std + 1e-9)

    # ── ACO STRATEGY ─────────────────────────────────────────

    def trade_aco(self, depth, pos, mid):
        orders = []
        lim = POS_LIM["ASH_COATED_OSMIUM"]
        buy_cap = lim - pos
        sell_cap = lim + pos
        bb, bb_v, ba, ba_v = self.top_book(depth)

        dev = mid - ACO_FAIR

        # AGGRESSIVE TRADES
        if dev < -ACO_TAKE_DEV and ba:
            qty = min(ACO_TAKE_QTY, buy_cap, ba_v)
            if qty > 0:
                orders.append(Order("ASH_COATED_OSMIUM", ba, qty))

        if dev > ACO_TAKE_DEV and bb:
            qty = min(ACO_TAKE_QTY, sell_cap, bb_v)
            if qty > 0:
                orders.append(Order("ASH_COATED_OSMIUM", bb, -qty))

        # MARKET MAKING
        skew = int(pos / ACO_SOFT_CAP * 2)
        bid = int(ACO_FAIR - ACO_HALF - skew)
        ask = int(ACO_FAIR + ACO_HALF - skew)

        if bb: bid = max(bid, bb + 1)
        if ba: ask = min(ask, ba - 1)

        if bid < ask:
            if pos < ACO_SOFT_CAP:
                orders.append(Order("ASH_COATED_OSMIUM", bid, min(ACO_MM_QTY, buy_cap)))
            if pos > -ACO_SOFT_CAP:
                orders.append(Order("ASH_COATED_OSMIUM", ask, -min(ACO_MM_QTY, sell_cap)))

        return orders

    # ── IPR STRATEGY ─────────────────────────────────────────

    def trade_ipr(self, depth, pos, mid):
        orders = []
        lim = POS_LIM["INTARIAN_PEPPER_ROOT"]
        buy_cap = lim - pos
        sell_cap = lim + pos
        bb, bb_v, ba, ba_v = self.top_book(depth)

        fair = self._ipr_ema
        z = self.zscore(self._ipr_buf, mid)

        skew = int(pos / IPR_SOFT_CAP * 3)
        bid = int(fair - IPR_HALF - skew)
        ask = int(fair + IPR_HALF - skew)

        if bb: bid = max(bid, bb + 1)
        if ba: ask = min(ask, ba - 1)

        # MARKET MAKING (SAFE)
        if bid < ask:
            if pos < IPR_SOFT_CAP:
                orders.append(Order("INTARIAN_PEPPER_ROOT", bid, min(IPR_MM_QTY, buy_cap)))
            if pos > -IPR_SOFT_CAP:
                orders.append(Order("INTARIAN_PEPPER_ROOT", ask, -min(IPR_MM_QTY, sell_cap)))

        # Z-SCORE ENTRY (LOW FREQUENCY)
        if z < -IPR_Z_THRESH and ba:
            qty = min(IPR_Z_QTY, buy_cap)
            if qty > 0:
                orders.append(Order("INTARIAN_PEPPER_ROOT", ba, qty))

        if z > IPR_Z_THRESH and bb:
            qty = min(IPR_Z_QTY, sell_cap)
            if qty > 0:
                orders.append(Order("INTARIAN_PEPPER_ROOT", bb, -qty))

        return orders