from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
import json

# =========================
# CONSTANTS (FIXED)
# =========================
OSM_FV     = 10000
OSM_SPREAD = 3
OSM_LIMIT  = 20

IPR_SPREAD = 4
IPR_LIMIT  = 20
AGGR_EDGE  = 2

MAX_ORDER_SIZE = 5
SOFT_CAP = 15


class Trader:

    @staticmethod
    def best_bid(od: OrderDepth):
        return max(od.buy_orders) if od.buy_orders else None

    @staticmethod
    def best_ask(od: OrderDepth):
        return min(od.sell_orders) if od.sell_orders else None

    @staticmethod
    def vwmid(od: OrderDepth):
        bb = Trader.best_bid(od)
        ba = Trader.best_ask(od)
        if bb is None or ba is None:
            return bb or ba
        bv = abs(od.buy_orders[bb])
        av = abs(od.sell_orders[ba])
        return (bb * av + ba * bv) / (bv + av)

    @staticmethod
    def make_orders(product: str, fv: float, spread: int, pos: int, limit: int, od: OrderDepth) -> List[Order]:
        orders: List[Order] = []
        bb = Trader.best_bid(od)
        ba = Trader.best_ask(od)

        buy_cap = limit - pos
        sell_cap = limit + pos

        # =========================
        # 1. TAKE LIQUIDITY (CONTROLLED)
        # =========================
        if ba is not None:
            for px in sorted(od.sell_orders):
                if px < fv - AGGR_EDGE and buy_cap > 0:
                    qty = min(MAX_ORDER_SIZE, buy_cap, abs(od.sell_orders[px]))
                    orders.append(Order(product, px, qty))
                    buy_cap -= qty
                else:
                    break

        if bb is not None:
            for px in sorted(od.buy_orders, reverse=True):
                if px > fv + AGGR_EDGE and sell_cap > 0:
                    qty = min(MAX_ORDER_SIZE, sell_cap, abs(od.buy_orders[px]))
                    orders.append(Order(product, px, -qty))
                    sell_cap -= qty
                else:
                    break

        # =========================
        # 2. INVENTORY CONTROL (IMPORTANT)
        # =========================
        if abs(pos) > SOFT_CAP:
            return orders  # stop adding more risk

        # =========================
        # 3. MARKET MAKING (IMPROVED)
        # =========================
        skew = -int((pos / limit) * spread)

        bid = int(fv - spread + skew)
        ask = int(fv + spread + skew)

        # step ahead of book
        if bb:
            bid = min(bid, bb + 1)
        if ba:
            ask = max(ask, ba - 1)

        # ensure valid spread
        if bid >= ask:
            return orders

        # controlled order sizes
        if buy_cap > 0:
            orders.append(Order(product, bid, min(MAX_ORDER_SIZE, buy_cap)))

        if sell_cap > 0:
            orders.append(Order(product, ask, -min(MAX_ORDER_SIZE, sell_cap)))

        return orders

    def run(self, state: TradingState):
        data = json.loads(state.traderData) if state.traderData else {"ipr_history": []}
        result: Dict[str, List[Order]] = {}

        # =========================
        # ASH-COATED OSMIUM (STABLE)
        # =========================
        if "ASH_COATED_OSMIUM" in state.order_depths:
            od = state.order_depths["ASH_COATED_OSMIUM"]
            pos = state.position.get("ASH_COATED_OSMIUM", 0)

            result["ASH_COATED_OSMIUM"] = self.make_orders(
                "ASH_COATED_OSMIUM", OSM_FV, OSM_SPREAD, pos, OSM_LIMIT, od
            )

        # =========================
        # INTARIAN PEPPER ROOT (FIXED)
        # =========================
        if "INTARIAN_PEPPER_ROOT" in state.order_depths:
            od = state.order_depths["INTARIAN_PEPPER_ROOT"]
            pos = state.position.get("INTARIAN_PEPPER_ROOT", 0)
            mid = self.vwmid(od)

            if mid is not None:
                history = data["ipr_history"]
                history.append(mid)

                if len(history) > 5:
                    history.pop(0)

                data["ipr_history"] = history

                # 🔥 IMPROVED FAIR VALUE (LESS LAG + MORE STABLE)
                avg = sum(history) / len(history)
                fv_prediction = 0.7 * mid + 0.3 * avg

                result["INTARIAN_PEPPER_ROOT"] = self.make_orders(
                    "INTARIAN_PEPPER_ROOT", fv_prediction, IPR_SPREAD, pos, IPR_LIMIT, od
                )

        return result, 0, json.dumps(data)