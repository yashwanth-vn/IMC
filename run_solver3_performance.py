import json
import random
import sys
import types
from pathlib import Path

# Mock the datamodel module for SOLVER3 import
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
        return f"Order(product={self.product!r}, price={self.price}, quantity={self.quantity})"

mock_datamodel.OrderDepth = OrderDepth
mock_datamodel.TradingState = TradingState
mock_datamodel.Order = Order
sys.modules['datamodel'] = mock_datamodel

from SOLVER3 import Trader

random.seed(42)
trader = Trader()

n_steps = 120
mid_prices = []
positions = []
cash = []
portfolio_values = []
step_records = []

# Generate sample price paths for each product
ash_price = 10000.0
pep_price = 2000.0
ash_prices = []
pep_prices = []
for step in range(n_steps):
    ash_price += random.gauss(0, 2)
    pep_price += random.gauss(0.2 if step < 60 else -0.1, 1.5)
    ash_prices.append(round(ash_price))
    pep_prices.append(round(pep_price))

current_pos = {'ASH_COATED_OSMIUM': 0, 'INTARIAN_PEPPER_ROOT': 0}
current_cash = 0.0

for step in range(n_steps):
    ash_mid = ash_prices[step]
    pep_mid = pep_prices[step]
    market_state = {
        'ASH_COATED_OSMIUM': OrderDepth(
            buy_orders={ash_mid - 2: 10, ash_mid - 1: 10},
            sell_orders={ash_mid + 1: -10, ash_mid + 2: -10}
        ),
        'INTARIAN_PEPPER_ROOT': OrderDepth(
            buy_orders={pep_mid - 2: 10, pep_mid - 1: 10},
            sell_orders={pep_mid + 1: -10, pep_mid + 2: -10}
        )
    }
    state = TradingState(order_depths=market_state, position=current_pos.copy(), traderData='')
    orders, _, _ = trader.run(state)

    # Simulate immediate fills for produced orders
    for product, order_list in orders.items():
        for o in order_list:
            if o.quantity == 0:
                continue
            current_pos[product] = current_pos.get(product, 0) + o.quantity
            current_cash -= o.quantity * o.price
    
    ash_mtm = current_cash + current_pos['ASH_COATED_OSMIUM'] * ash_mid
    pep_mtm = current_cash + current_pos['INTARIAN_PEPPER_ROOT'] * pep_mid
    total_value = ash_mtm + pep_mtm - current_cash

    step_records.append({
        'step': step,
        'ash_mid': ash_mid,
        'pep_mid': pep_mid,
        'orders': [
            {'product': o.product, 'price': o.price, 'quantity': o.quantity}
            for product_orders in orders.values() for o in product_orders
        ],
        'position': {
            'ASH_COATED_OSMIUM': current_pos['ASH_COATED_OSMIUM'],
            'INTARIAN_PEPPER_ROOT': current_pos['INTARIAN_PEPPER_ROOT']
        },
        'cash': current_cash,
        'portfolio_value': total_value
    })
    mid_prices.append((ash_mid, pep_mid))
    positions.append((current_pos['ASH_COATED_OSMIUM'], current_pos['INTARIAN_PEPPER_ROOT']))
    cash.append(current_cash)
    portfolio_values.append(total_value)

log_file = Path('solver3_performance.log')
json_file = Path('solver3_performance.json')

with log_file.open('w', encoding='utf-8') as logf:
    logf.write('Solver3 Performance Simulation Log\n')
    logf.write('=' * 40 + '\n')
    for record in step_records:
        logf.write(f"Step {record['step']}: ash_mid={record['ash_mid']}, pep_mid={record['pep_mid']}, ")
        logf.write(f"position={record['position']}, cash={record['cash']:.2f}, portfolio_value={record['portfolio_value']:.2f}\n")
        if record['orders']:
            for order in record['orders']:
                logf.write(f"  order: product={order['product']}, price={order['price']}, quantity={order['quantity']}\n")
        else:
            logf.write('  no orders generated\n')

with json_file.open('w', encoding='utf-8') as jsonf:
    json.dump({
        'steps': step_records,
        'summary': {
            'final_cash': current_cash,
            'final_positions': current_pos,
            'final_portfolio_value': portfolio_values[-1]
        }
    }, jsonf, indent=2)

print(f'Saved log to {log_file.resolve()}')
print(f'Saved JSON to {json_file.resolve()}')
