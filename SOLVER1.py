from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
import json

# =========================
# CONSTANTS
# =========================
OSM_FV     = 10000
OSM_SPREAD = 2
OSM_LIMIT  = 50

IPR_SPREAD = 2
IPR_LIMIT  = 50
AGGR_EDGE  = 1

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

        # 1. TAKE LIQUIDITY (If market crosses our Fair Value)
        if ba is not None:
            for px in sorted(od.sell_orders):
                if px < fv - AGGR_EDGE:
                    qty = min(limit - pos, abs(od.sell_orders[px]))
                    if qty > 0:
                        orders.append(Order(product, px, qty))
                        pos += qty
                else:
                    break

        if bb is not None:
            for px in sorted(od.buy_orders, reverse=True):
                if px > fv + AGGR_EDGE:
                    qty = min(limit + pos, abs(od.buy_orders[px]))
                    if qty > 0:
                        orders.append(Order(product, px, -qty))
                        pos -= qty
                else:
                    break

        # 2. PROVIDE LIQUIDITY (Market Making with Inventory Skew)
        # Shift our quotes up if we are short, down if we are long
        skew = -int(round((pos / limit) * (spread / 2)))
        our_bid = int(round(fv - spread + skew))
        our_ask = int(round(fv + spread + skew))

        # 3. AGGRESSIVE QUOTING
        # Don't quote worse than the current best bid/ask, step in front if possible
        if bb is not None:
            our_bid = min(our_bid, bb + 1)
        if ba is not None:
            our_ask = max(our_ask, ba - 1)

        # Place the resting orders
        if limit - pos > 0:
            orders.append(Order(product, our_bid, limit - pos))
        if limit + pos > 0:
            orders.append(Order(product, our_ask, -(limit + pos)))

        return orders

    def run(self, state: TradingState):
        # Load state data to track Intarian Pepper Root history safely
        data = json.loads(state.traderData) if state.traderData else {"ipr_history": []}
        result: Dict[str, List[Order]] = {}

        # =========================
        # ASH-COATED OSMIUM (Pure Market Making)
        # =========================
        if "ASH_COATED_OSMIUM" in state.order_depths:
            od = state.order_depths["ASH_COATED_OSMIUM"]
            pos = state.position.get("ASH_COATED_OSMIUM", 0)
            
            # FV is strictly 10000 based on historical mean-reversion
            result["ASH_COATED_OSMIUM"] = self.make_orders(
                "ASH_COATED_OSMIUM", OSM_FV, OSM_SPREAD, pos, OSM_LIMIT, od
            )

        # =========================
        # INTARIAN PEPPER ROOT (Dynamic Trend Following)
        # =========================
        if "INTARIAN_PEPPER_ROOT" in state.order_depths:
            od = state.order_depths["INTARIAN_PEPPER_ROOT"]
            pos = state.position.get("INTARIAN_PEPPER_ROOT", 0)
            mid = self.vwmid(od)

            if mid is not None:
                history = data["ipr_history"]
                history.append(mid)
                
                # Keep last 4 data points for a fast-moving average (avoids hardcoded slopes)
                if len(history) > 4:
                    history.pop(0)
                data["ipr_history"] = history

                # Calculate next tick FV using a simple moving average of recent prices
                if len(history) == 4:
                    fv_prediction = sum(history) / len(history)
                else:
                    fv_prediction = mid

                result["INTARIAN_PEPPER_ROOT"] = self.make_orders(
                    "INTARIAN_PEPPER_ROOT", fv_prediction, IPR_SPREAD, pos, IPR_LIMIT, od
                )

        return result, 0, json.dumps(data)
