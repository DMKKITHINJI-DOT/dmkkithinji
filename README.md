# Retail POS System

A complete Point of Sale system for retail shops with integrated modules for cashier operations, billing, procurement, stock management, and financial tracking.

## Features

### 1. **Cashier Module**
- Process customer transactions
- Handle multiple payment methods (Cash, Card, Cheque, Digital)
- Process refunds and returns
- Manage shift operations (opening/closing)
- Generate receipts

### 2. **Billing Module**
- Create and manage invoices
- Apply discounts and taxes
- Track bill history
- Generate billing reports
- Manage bill statuses (draft, finalized, paid, cancelled)

### 3. **Stock Module**
- Track inventory levels
- Manage stock movements (additions, adjustments)
- Low stock alerts
- Stock expiry tracking
- Batch/serial number management
- Generate stock reports

### 4. **Procurement Module**
- Create purchase orders
- Track supplier management
- Monitor order status (pending, received, cancelled)
- Calculate procurement costs
- Manage delivery schedules

### 5. **Finance Module**
- Track revenue and expenses
- Generate financial reports
- Tax calculations
- Profit/Loss analysis
- Daily, monthly, yearly financial summaries

## System Architecture

```
pos_system/
├── config/
├── database/
├── modules/
│   ├── cashier/
│   ├── billing/
│   ├── stock/
│   ├── procurement/
│   └── finance/
├── utils/
├── api/
└── main.py
```

## Installation

```bash
# Clone the repository
git clone https://github.com/DMKKITHINJI-DOT/dmkkithinji.git

# Install dependencies
pip install -r requirements.txt

# Initialize database
python main.py init-db

# Run the system
python main.py
```

## Usage

```python
from pos_system.main import POSSystem

# Initialize the POS system
pos = POSSystem()

# Cashier operations
pos.cashier.start_shift(cashier_id, initial_cash)
pos.cashier.process_transaction(cart_items, payment_method)

# Billing
invoice = pos.billing.create_invoice(items, customer_info)

# Stock management
pos.stock.add_stock(product_id, quantity)
pos.stock.adjust_stock(product_id, quantity_change)

# Procurement
po = pos.procurement.create_purchase_order(supplier_id, items)

# Finance
report = pos.finance.generate_daily_report(date)
```

## Database Schema

The system uses SQLite for data persistence with the following main tables:
- `users` - Cashiers and admin staff
- `products` - Product catalog
- `transactions` - All sales transactions
- `invoices` - Billing records
- `stock_movements` - Stock tracking
- `purchase_orders` - Procurement records
- `finance_records` - Financial data

## Requirements

- Python 3.8+
- SQLite3
- Required packages (see requirements.txt)
