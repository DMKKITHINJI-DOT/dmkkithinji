"""
Database models for POS System
"""
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text, Date, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import enum

Base = declarative_base()

class User(Base):
    """User model - Cashiers and Admin staff"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)  # admin, cashier, manager
    phone = Column(String(15))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    transactions = relationship('Transaction', back_populates='cashier')
    shifts = relationship('CashierShift', back_populates='cashier')
    
    def __repr__(self):
        return f'<User {self.name}>'

class Product(Base):
    """Product model - Catalog of items"""
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    sku = Column(String(50), unique=True, nullable=False)
    description = Column(Text)
    cost_price = Column(Float, nullable=False)  # Purchase price
    selling_price = Column(Float, nullable=False)
    quantity_in_stock = Column(Integer, default=0)
    reorder_level = Column(Integer, default=10)  # Low stock threshold
    category = Column(String(50))
    barcode = Column(String(100), unique=True)
    expiry_date = Column(Date)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    stock_movements = relationship('StockMovement', back_populates='product')
    transaction_items = relationship('TransactionItem', back_populates='product')
    purchase_order_items = relationship('PurchaseOrderItem', back_populates='product')
    
    def __repr__(self):
        return f'<Product {self.sku}>'
    
    @property
    def profit_margin(self):
        return ((self.selling_price - self.cost_price) / self.cost_price * 100) if self.cost_price > 0 else 0

class Customer(Base):
    """Customer model - Store customer information"""
    __tablename__ = 'customers'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100))
    phone = Column(String(15))
    address = Column(Text)
    city = Column(String(50))
    postal_code = Column(String(10))
    loyalty_points = Column(Integer, default=0)
    total_spent = Column(Float, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    transactions = relationship('Transaction', back_populates='customer')
    
    def __repr__(self):
        return f'<Customer {self.name}>'

class Supplier(Base):
    """Supplier model - Vendor information"""
    __tablename__ = 'suppliers'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    contact_person = Column(String(100))
    email = Column(String(100))
    phone = Column(String(15))
    address = Column(Text)
    city = Column(String(50))
    postal_code = Column(String(10))
    payment_terms = Column(String(50))  # e.g., "Net 30", "COD"
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    purchase_orders = relationship('PurchaseOrder', back_populates='supplier')
    
    def __repr__(self):
        return f'<Supplier {self.name}>'

class Transaction(Base):
    """Transaction model - Sales transactions"""
    __tablename__ = 'transactions'
    
    class Status(enum.Enum):
        PENDING = "pending"
        COMPLETED = "completed"
        CANCELLED = "cancelled"
        REFUNDED = "refunded"
    
    class PaymentMethod(enum.Enum):
        CASH = "cash"
        CARD = "card"
        CHEQUE = "cheque"
        DIGITAL_WALLET = "digital_wallet"
        CREDIT = "credit"
    
    id = Column(Integer, primary_key=True)
    invoice_number = Column(String(50), unique=True, nullable=False)
    cashier_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    customer_id = Column(Integer, ForeignKey('customers.id'))
    subtotal = Column(Float, nullable=False)
    tax_amount = Column(Float, default=0)
    discount = Column(Float, default=0)
    total_amount = Column(Float, nullable=False)
    payment_method = Column(Enum(PaymentMethod), nullable=False)
    status = Column(Enum(Status), default=Status.COMPLETED)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    cashier = relationship('User', back_populates='transactions')
    customer = relationship('Customer', back_populates='transactions')
    items = relationship('TransactionItem', back_populates='transaction', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Transaction {self.invoice_number}>'

class TransactionItem(Base):
    """Transaction item model - Line items in a transaction"""
    __tablename__ = 'transaction_items'
    
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey('transactions.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    discount_percent = Column(Float, default=0)
    line_total = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    transaction = relationship('Transaction', back_populates='items')
    product = relationship('Product', back_populates='transaction_items')
    
    def __repr__(self):
        return f'<TransactionItem {self.id}>'

class CashierShift(Base):
    """Cashier Shift model - Track cashier shifts"""
    __tablename__ = 'cashier_shifts'
    
    class ShiftStatus(enum.Enum):
        OPEN = "open"
        CLOSED = "closed"
    
    id = Column(Integer, primary_key=True)
    cashier_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    opening_time = Column(DateTime, nullable=False)
    closing_time = Column(DateTime)
    opening_balance = Column(Float, nullable=False)
    closing_balance = Column(Float)
    expected_cash = Column(Float)
    actual_cash = Column(Float)
    variance = Column(Float)  # Difference between expected and actual
    status = Column(Enum(ShiftStatus), default=ShiftStatus.OPEN)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    cashier = relationship('User', back_populates='shifts')
    
    def __repr__(self):
        return f'<CashierShift {self.id}>'

class StockMovement(Base):
    """Stock Movement model - Track all stock changes"""
    __tablename__ = 'stock_movements'
    
    class MovementType(enum.Enum):
        PURCHASE = "purchase"
        SALE = "sale"
        ADJUSTMENT = "adjustment"
        RETURN = "return"
        DAMAGE = "damage"
    
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    movement_type = Column(Enum(MovementType), nullable=False)
    quantity_change = Column(Integer, nullable=False)
    reference_id = Column(String(100))  # Transaction ID or PO ID
    notes = Column(Text)
    created_by = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    product = relationship('Product', back_populates='stock_movements')
    
    def __repr__(self):
        return f'<StockMovement {self.id}>'

class PurchaseOrder(Base):
    """Purchase Order model - Track procurement"""
    __tablename__ = 'purchase_orders'
    
    class POStatus(enum.Enum):
        DRAFT = "draft"
        SENT = "sent"
        CONFIRMED = "confirmed"
        RECEIVED = "received"
        CANCELLED = "cancelled"
    
    id = Column(Integer, primary_key=True)
    po_number = Column(String(50), unique=True, nullable=False)
    supplier_id = Column(Integer, ForeignKey('suppliers.id'), nullable=False)
    order_date = Column(DateTime, default=datetime.utcnow)
    expected_delivery_date = Column(Date)
    received_date = Column(Date)
    subtotal = Column(Float, default=0)
    tax_amount = Column(Float, default=0)
    shipping_cost = Column(Float, default=0)
    total_cost = Column(Float, default=0)
    status = Column(Enum(POStatus), default=POStatus.DRAFT)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    supplier = relationship('Supplier', back_populates='purchase_orders')
    items = relationship('PurchaseOrderItem', back_populates='purchase_order', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<PurchaseOrder {self.po_number}>'

class PurchaseOrderItem(Base):
    """Purchase Order Item model - Line items in PO"""
    __tablename__ = 'purchase_order_items'
    
    id = Column(Integer, primary_key=True)
    purchase_order_id = Column(Integer, ForeignKey('purchase_orders.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    quantity_ordered = Column(Integer, nullable=False)
    quantity_received = Column(Integer, default=0)
    unit_cost = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    purchase_order = relationship('PurchaseOrder', back_populates='items')
    product = relationship('Product', back_populates='purchase_order_items')
    
    def __repr__(self):
        return f'<PurchaseOrderItem {self.id}>'

class Invoice(Base):
    """Invoice model - Detailed billing records"""
    __tablename__ = 'invoices'
    
    class InvoiceStatus(enum.Enum):
        DRAFT = "draft"
        FINALIZED = "finalized"
        PAID = "paid"
        PARTIALLY_PAID = "partially_paid"
        CANCELLED = "cancelled"
    
    id = Column(Integer, primary_key=True)
    invoice_number = Column(String(50), unique=True, nullable=False)
    transaction_id = Column(Integer, ForeignKey('transactions.id'))
    customer_id = Column(Integer, ForeignKey('customers.id'))
    issue_date = Column(DateTime, default=datetime.utcnow)
    due_date = Column(Date)
    subtotal = Column(Float, nullable=False)
    tax_amount = Column(Float, default=0)
    discount = Column(Float, default=0)
    total_amount = Column(Float, nullable=False)
    amount_paid = Column(Float, default=0)
    status = Column(Enum(InvoiceStatus), default=InvoiceStatus.DRAFT)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    transaction = relationship('Transaction')
    customer = relationship('Customer')
    payments = relationship('InvoicePayment', back_populates='invoice', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Invoice {self.invoice_number}>'

class InvoicePayment(Base):
    """Invoice Payment model - Track payments against invoices"""
    __tablename__ = 'invoice_payments'
    
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey('invoices.id'), nullable=False)
    amount = Column(Float, nullable=False)
    payment_date = Column(DateTime, default=datetime.utcnow)
    payment_method = Column(String(50))
    reference = Column(String(100))
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    invoice = relationship('Invoice', back_populates='payments')
    
    def __repr__(self):
        return f'<InvoicePayment {self.id}>'

class FinanceRecord(Base):
    """Finance Record model - Track all financial transactions"""
    __tablename__ = 'finance_records'
    
    class RecordType(enum.Enum):
        INCOME = "income"
        EXPENSE = "expense"
    
    id = Column(Integer, primary_key=True)
    record_type = Column(Enum(RecordType), nullable=False)
    category = Column(String(50), nullable=False)  # e.g., Sales, Payroll, Utilities, etc.
    amount = Column(Float, nullable=False)
    description = Column(Text)
    reference_id = Column(String(100))
    reference_type = Column(String(50))  # e.g., transaction, purchase_order
    recorded_date = Column(Date, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<FinanceRecord {self.id}>'

class FinancialReport(Base):
    """Financial Report model - Store generated reports"""
    __tablename__ = 'financial_reports'
    
    id = Column(Integer, primary_key=True)
    report_type = Column(String(50), nullable=False)  # daily, weekly, monthly, yearly
    report_date = Column(Date, nullable=False)
    total_revenue = Column(Float, default=0)
    total_expenses = Column(Float, default=0)
    total_profit = Column(Float, default=0)
    total_tax = Column(Float, default=0)
    report_data = Column(Text)  # JSON data
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<FinancialReport {self.report_type}>'
