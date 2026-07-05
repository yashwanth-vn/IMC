import importlib
import json
import sys
import types
import unittest

# Create a lightweight mock of the datamodel module used by SOLVER1
mock_datamodel = types.ModuleType("datamodel")

class OrderDepth:
    def __init__(self, buy_orders=None, sell_orders=None):
        self.buy_orders = buy_orders or {}
        self.sell_orders = sell_orders or {}

class TradingState:
    def __init__(self, order_depths=None, position=None, traderData=''):
        self.order_depths = order_depths or {}
        self.position = position or {}
        self.traderData = traderData

class Order:
    def __init__(self, product, price, quantity):
        self.product = product
        self.price = price
        self.quantity = quantity

    def __repr__(self):
        return f'Order(product={self.product!r}, price={self.price}, quantity={self.quantity})'

mock_datamodel.OrderDepth = OrderDepth
mock_datamodel.TradingState = TradingState
mock_datamodel.Order = Order
sys.modules['datamodel'] = mock_datamodel

# Import SOLVER1 after mocking datamodel
import SOLVER1

class TestSolver1(unittest.TestCase):
    def setUp(self):
        self.trader = SOLVER1.Trader()

    def test_ash_coated_osmium_market_maker(self):
        order_depth = OrderDepth(
            buy_orders={9998: 10, 9999: 5},
            sell_orders={10001: -8, 10002: -7}
        )
        state = TradingState(
            order_depths={"ASH_COATED_OSMIUM": order_depth},
            position={"ASH_COATED_OSMIUM": 0},
            traderData=""
        )

        result, _, _ = self.trader.run(state)
        self.assertIn("ASH_COATED_OSMIUM", result)
        orders = result["ASH_COATED_OSMIUM"]
        self.assertEqual(len(orders), 2)
        self.assertEqual((orders[0].price, orders[0].quantity), (9998, 50))
        self.assertEqual((orders[1].price, orders[1].quantity), (10002, -50))

    def test_intarian_pepper_root_state_persistence(self):
        order_depth = OrderDepth(
            buy_orders={1998: 10},
            sell_orders={2002: -10}
        )
        state = TradingState(
            order_depths={"INTARIAN_PEPPER_ROOT": order_depth},
            position={"INTARIAN_PEPPER_ROOT": 0},
            traderData=""
        )

        result1, _, trader_data_1 = self.trader.run(state)
        self.assertIn("INTARIAN_PEPPER_ROOT", result1)
        parsed_data_1 = json.loads(trader_data_1)
        self.assertEqual(parsed_data_1["ipr_history"], [2000.0])

        state2 = TradingState(
            order_depths={"INTARIAN_PEPPER_ROOT": order_depth},
            position={"INTARIAN_PEPPER_ROOT": 0},
            traderData=trader_data_1
        )
        result2, _, trader_data_2 = self.trader.run(state2)
        parsed_data_2 = json.loads(trader_data_2)
        self.assertEqual(parsed_data_2["ipr_history"], [2000.0, 2000.0])

    def test_no_orders_for_absent_product(self):
        state = TradingState(
            order_depths={},
            position={"ASH_COATED_OSMIUM": 0},
            traderData=""
        )

        result, _, _ = self.trader.run(state)
        self.assertEqual(result, {})

if __name__ == "__main__":
    unittest.main()
