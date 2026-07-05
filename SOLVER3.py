import collections
import math
from datamodel import Order, TradingState, OrderDepth  #  Proper platform imports

class Trader:
    def __init__(self):
        self.limits = {
            "ASH_COATED_OSMIUM": 20,
            "INTARIAN_PEPPER_ROOT": 20
        }

        # --- ASH-COATED OSMIUM: Z-Score Mean Reversion ---
        self.osm_window = 40
        self.osm_history = collections.deque(maxlen=self.osm_window)
        self.osm_entry_z = 1.75
        self.osm_exit_z = 0.25

        # --- INTARIAN PEPPER ROOT: EMA Trend Following ---
        self.pep_short_window = 12
        self.pep_long_window = 50
        self.pep_short_ema = None
        self.pep_long_ema = None
        self.pep_alpha_short = 2 / (self.pep_short_window + 1)
        self.pep_alpha_long = 2 / (self.pep_long_window + 1)
        self.pep_trend_threshold = 1.5

    def run(self, state: TradingState) -> tuple[dict, int, str]:  #  Correct return type
        result = {}

        for product in state.order_depths:
            order_depth: OrderDepth = state.order_depths[product]
            orders = []

            if not order_depth.buy_orders or not order_depth.sell_orders:
                continue

            best_bid = max(order_depth.buy_orders.keys())
            best_ask = min(order_depth.sell_orders.keys())
            mid_price = (best_bid + best_ask) / 2.0

            current_pos = state.position.get(product, 0)
            limit = self.limits.get(product, 20)

            risk_penalty = 1.0 - (abs(current_pos) / limit)

            # -----------------------------------------------------------------
            # STRATEGY 1: ASH-COATED OSMIUM (Z-Score Mean Reversion)
            # -----------------------------------------------------------------
            if product == "ASH_COATED_OSMIUM":
                self.osm_history.append(mid_price)

                if len(self.osm_history) == self.osm_window:
                    mean_price = sum(self.osm_history) / self.osm_window
                    variance = sum((x - mean_price) ** 2 for x in self.osm_history) / self.osm_window
                    std_dev = math.sqrt(variance) if variance > 0 else 1.0
                    z_score = (mid_price - mean_price) / std_dev

                    buy_capacity = limit - current_pos
                    sell_capacity = limit + current_pos  #  Fixed: was `-limit - current_pos` which gives negative

                    if z_score < -self.osm_entry_z and buy_capacity > 0:
                        conviction = min(1.0, abs(z_score + self.osm_entry_z) / 1.5)
                        size = int(buy_capacity * conviction * risk_penalty)
                        if size > 0:
                            orders.append(Order(product, best_ask, size))  #  Use platform Order

                    elif z_score > self.osm_entry_z and sell_capacity > 0:
                        conviction = min(1.0, abs(z_score - self.osm_entry_z) / 1.5)
                        size = int(sell_capacity * conviction * risk_penalty)
                        if size > 0:
                            orders.append(Order(product, best_bid, -size))  #  Negative qty = sell

                    # Fast Exit: close long
                    elif current_pos > 0 and z_score > -self.osm_exit_z:
                        orders.append(Order(product, best_bid, -current_pos))
                    # Fast Exit: close short
                    elif current_pos < 0 and z_score < self.osm_exit_z:
                        orders.append(Order(product, best_ask, -current_pos))

                result[product] = orders

            # -----------------------------------------------------------------
            # STRATEGY 2: INTARIAN PEPPER ROOT (EMA Trend Following)
            # -----------------------------------------------------------------
            elif product == "INTARIAN_PEPPER_ROOT":
                if self.pep_short_ema is None or self.pep_long_ema is None:
                    self.pep_short_ema = mid_price
                    self.pep_long_ema = mid_price
                else:
                    self.pep_short_ema = (mid_price * self.pep_alpha_short) + (self.pep_short_ema * (1 - self.pep_alpha_short))
                    self.pep_long_ema = (mid_price * self.pep_alpha_long) + (self.pep_long_ema * (1 - self.pep_alpha_long))

                momentum = self.pep_short_ema - self.pep_long_ema

                buy_capacity = limit - current_pos
                sell_capacity = limit + current_pos  #  Fixed: same correction as above

                if momentum > self.pep_trend_threshold and buy_capacity > 0:
                    conviction = min(1.0, momentum / (self.pep_trend_threshold * 3))
                    size = max(1, int(buy_capacity * conviction * risk_penalty))
                    target_price = best_bid + 1 if (best_ask - best_bid) > 1 else best_ask
                    orders.append(Order(product, target_price, size))  # 

                elif momentum < -self.pep_trend_threshold and sell_capacity > 0:
                    conviction = min(1.0, abs(momentum) / (self.pep_trend_threshold * 3))
                    size = max(1, int(sell_capacity * conviction * risk_penalty))
                    target_price = best_ask - 1 if (best_ask - best_bid) > 1 else best_bid
                    orders.append(Order(product, target_price, -size))  #  Negative qty = sell

                elif current_pos > 0 and momentum < 0:
                    orders.append(Order(product, best_bid, -current_pos))
                elif current_pos < 0 and momentum > 0:
                    orders.append(Order(product, best_ask, -current_pos))

                result[product] = orders

        return result, 0, ""  #  Correct Prosperity return: (orders, conversions, traderData)