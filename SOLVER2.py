import math
import json
from typing import List, Dict
from datamodel import OrderDepth, TradingState, Order

class Trader:
    def __init__(self):
        self.limits = {
            'ASH_COATED_OSMIUM': 80,
            'INTARIAN_PEPPER_ROOT': 80
        }
        self.osmium_fair = 10000
        self.pepper_alpha = 0.25
        self.skew_factor = 0.15
        self.min_edge = 1

    def _best_prices(self, order_depth: OrderDepth):
        best_bid = max(order_depth.buy_orders.keys()) if order_depth.buy_orders else None
        best_ask = min(order_depth.sell_orders.keys()) if order_depth.sell_orders else None
        return best_bid, best_ask

    def _take_liquidity(self, product: str, fair_value: float, current_pos: int, limit: int, order_depth: OrderDepth):
        orders: List[Order] = []

        for price in sorted(order_depth.sell_orders):
            if current_pos >= limit:
                break
            if price < fair_value - self.min_edge:
                quantity = min(-order_depth.sell_orders[price], limit - current_pos)
                if quantity > 0:
                    orders.append(Order(product, price, quantity))
                    current_pos += quantity
            else:
                break

        for price in sorted(order_depth.buy_orders, reverse=True):
            if current_pos <= -limit:
                break
            if price > fair_value + self.min_edge:
                quantity = -min(order_depth.buy_orders[price], limit + current_pos)
                if quantity < 0:
                    orders.append(Order(product, price, quantity))
                    current_pos += quantity
            else:
                break

        return orders, current_pos

    def _passive_quotes(self, product: str, fair_value: float, current_pos: int, limit: int, best_bid: int, best_ask: int):
        orders: List[Order] = []
        skewed_fair = fair_value - (current_pos * self.skew_factor)

        if current_pos < limit:
            bid_price = min(skewed_fair - self.min_edge, best_bid + 1)
            bid_price = min(bid_price, fair_value - self.min_edge)
            orders.append(Order(product, int(math.floor(bid_price)), limit - current_pos))

        if current_pos > -limit:
            ask_price = max(skewed_fair + self.min_edge, best_ask - 1)
            ask_price = max(ask_price, fair_value + self.min_edge)
            orders.append(Order(product, int(math.ceil(ask_price)), -limit - current_pos))

        return orders

    def run(self, state: TradingState):
        data = json.loads(state.traderData) if state.traderData else {"pepper_ema": None}
        result: Dict[str, List[Order]] = {}

        for product, order_depth in state.order_depths.items():
            best_bid, best_ask = self._best_prices(order_depth)
            if best_bid is None or best_ask is None:
                continue

            mid_price = (best_bid + best_ask) / 2
            current_pos = state.position.get(product, 0)
            limit = self.limits[product]

            if product == 'ASH_COATED_OSMIUM':
                fair_value = self.osmium_fair
            else:
                if data["pepper_ema"] is None:
                    data["pepper_ema"] = mid_price
                else:
                    data["pepper_ema"] = (self.pepper_alpha * mid_price) + (1 - self.pepper_alpha) * data["pepper_ema"]
                fair_value = data["pepper_ema"]

            orders, current_pos = self._take_liquidity(product, fair_value, current_pos, limit, order_depth)
            orders.extend(self._passive_quotes(product, fair_value, current_pos, limit, best_bid, best_ask))

            if orders:
                result[product] = orders

        return result, 0, json.dumps(data)
