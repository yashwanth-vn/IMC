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
    #  ASH_COATED_OSMIUM - High Volume Pennying (Unchanged - Stable)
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
    #  INTARIAN_PEPPER_ROOT - Maximum Aggression HODL
    # =================================================================
    def trade_pepper(self, od: OrderDepth, pos: int, limit: int, data: dict) -> tuple[list, dict]:
        orders = []
        bids = list(od.buy_orders.keys())
        asks = list(od.sell_orders.keys())
        if not bids or not asks:
            return orders, data

        best_ask = min(asks)
        can_buy = limit - pos

        # -- STEP 1: RUTHLESS ACCUMULATION --
        # We know it goes up ~1000 pts per day. 
        # Do NOT use a passive bid. In a rising market, passive bids get left behind.
        # We hit the absolute best ask available right now. This guarantees we fill 
        # our 50-unit bag in the first few seconds of the day.
        if can_buy > 0:
            orders.append(Order("INTARIAN_PEPPER_ROOT", int(best_ask), int(can_buy)))

        # -- STEP 2: EMERGENCY FIX --
        # If we somehow end up short, fix it immediately by buying at the ask.
        elif pos < 0:
            orders.append(Order("INTARIAN_PEPPER_ROOT", int(best_ask), abs(pos)))

        # NOTE: We DO NOT SELL. We completely removed the "micro-scalping" logic.
        # If you sell, you have to buy back at a worse price. 
        # The simulator will auto-liquidate our 50 units at the very end of the day, 
        # securing the massive ~50,000 profit block.
        
        return orders, data