import json
import math
from datamodel import OrderDepth, TradingState, Order

# =====================================================================
#  POSITION LIMITS
# =====================================================================
LIMITS = {
    "ASH_COATED_OSMIUM": 50,
    "INTARIAN_PEPPER_ROOT": 50,
}

class Trader:
    def run(self, state: TradingState) -> tuple[dict[str, list[Order]], int, str]:
        # Load persistent state safely
        data = {}
        if state.traderData:
            try:
                data = json.loads(state.traderData)
            except:
                data = {}

        result = {}

        # --- Trade each product ---
        for product in LIMITS:
            if product not in state.order_depths:
                continue

            od = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = LIMITS[product]

            if product == "INTARIAN_PEPPER_ROOT":
                orders, data = self.trade_pepper(od, pos, limit, data)
            else:
                orders, data = self.trade_ash(od, pos, limit, data)

            result[product] = orders

        return result, 0, json.dumps(data)

    # =================================================================
    #  ASH_COATED_OSMIUM - High Volume Pennying
    # =================================================================
    def trade_ash(self, od: OrderDepth, pos: int, limit: int, data: dict) -> tuple[list, dict]:
        orders = []
        bids = list(od.buy_orders.keys())
        asks = list(od.sell_orders.keys())
        if not bids or not asks:
            return orders, data

        best_bid = max(bids)
        best_ask = min(asks)
        mid = (best_bid + best_ask) / 2.0

        # -- EMA fair value (span 40) --
        ema_key = "ash_ema"
        alpha = 2.0 / 41.0
        fair = alpha * mid + (1 - alpha) * data.get(ema_key, mid)
        data[ema_key] = fair

        # -- Inventory skew --
        skew = - (pos / limit) * 4.0  
        adj_fair = fair + skew

        # -- STEP 1: Aggressively take mispriced orders --
        for ask in sorted(asks):
            if ask < adj_fair - 1.5:
                qty = min(abs(od.sell_orders[ask]), limit - pos)
                if qty > 0:
                    orders.append(Order("ASH_COATED_OSMIUM", int(ask), int(qty)))
                    pos += qty

        for bid in sorted(bids, reverse=True):
            if bid > adj_fair + 1.5:
                qty = min(od.buy_orders[bid], limit + pos)
                if qty > 0:
                    orders.append(Order("ASH_COATED_OSMIUM", int(bid), -int(qty)))
                    pos -= qty

        # -- STEP 2: Aggressive Market Making (Pennying) --
        # Step in front of the best bid/ask by 1 tick to steal all the volume, 
        # as long as it is mathematically profitable based on our fair value.
        ideal_buy = math.floor(adj_fair - 2.5)
        buy_price = int(min(ideal_buy, best_bid + 1))
        
        ideal_sell = math.ceil(adj_fair + 2.5)
        sell_price = int(max(ideal_sell, best_ask - 1))

        buy_qty = limit - pos
        sell_qty = limit + pos

        if buy_qty > 0:
            orders.append(Order("ASH_COATED_OSMIUM", buy_price, int(buy_qty)))
        if sell_qty > 0:
            orders.append(Order("ASH_COATED_OSMIUM", sell_price, -int(sell_qty)))

        return orders, data

    # =================================================================
    #  INTARIAN_PEPPER_ROOT - Extreme Trend Following (HODL)
    # =================================================================
    def trade_pepper(self, od: OrderDepth, pos: int, limit: int, data: dict) -> tuple[list, dict]:
        orders = []
        bids = list(od.buy_orders.keys())
        asks = list(od.sell_orders.keys())
        if not bids or not asks:
            return orders, data

        best_bid = max(bids)
        best_ask = min(asks)
        mid = (best_bid + best_ask) / 2.0

        ema_key = "pepper_ema"
        alpha = 2.0 / 21.0
        ema = alpha * mid + (1 - alpha) * data.get(ema_key, mid)
        data[ema_key] = ema

        can_buy = limit - pos

        # -- STEP 1: RUSH TO 50 POSITION --
        # Since it goes up 1000 a day, we want to hold 50 immediately.
        if can_buy > 0:
            # Take any ask that is even slightly reasonable
            for ask in sorted(asks):
                if ask <= ema + 4 and can_buy > 0: 
                    qty = min(abs(od.sell_orders[ask]), can_buy)
                    if qty > 0:
                        orders.append(Order("INTARIAN_PEPPER_ROOT", int(ask), int(qty)))
                        pos += qty
                        can_buy -= qty

            # Penny the bid to grab the rest
            if can_buy > 0:
                buy_price = best_bid + 1 if (best_ask - best_bid > 1) else best_bid
                orders.append(Order("INTARIAN_PEPPER_ROOT", int(buy_price), int(can_buy)))

        # -- STEP 2: MICRO-SCALPING AT THE TOP --
        # Only when our bags are completely full (pos >= 47), we offer 3 units 
        # at the absolute top of the spread to harvest extra cash. We stay 94% long.
        if pos >= limit - 3:
            can_sell = 3 
            if best_bid > ema + 1: 
                sell_price = int(best_ask - 1 if best_ask - best_bid > 1 else best_ask)
                orders.append(Order("INTARIAN_PEPPER_ROOT", sell_price, -int(can_sell)))

        # Emergency fix if somehow short (should never happen)
        elif pos < 0:
            fix_qty = abs(pos)
            orders.append(Order("INTARIAN_PEPPER_ROOT", int(best_ask), int(fix_qty)))

        return orders, data