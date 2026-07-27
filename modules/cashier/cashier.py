"""
Cashier Module - Handle cashier operations, transactions, and shift management
"""
from datetime import datetime, timedelta
from database.models import Transaction, TransactionItem, CashierShift, Product, Customer, FinanceRecord
from decimal import Decimal
import uuid

class CashierModule:
    """Manages cashier operations"""
    
    def __init__(self, db_session):
        """Initialize cashier module"""
        self.db = db_session
    
    def start_shift(self, cashier_id, opening_balance):
        """
        Open a new cashier shift
        
        Args:
            cashier_id: ID of the cashier
            opening_balance: Initial cash in register
        
        Returns:
            CashierShift object
        """
        try:
            # Check if cashier has an open shift
            open_shift = self.db.query(CashierShift).filter(
                CashierShift.cashier_id == cashier_id,
                CashierShift.status == CashierShift.ShiftStatus.OPEN
            ).first()
            
            if open_shift:
                raise ValueError(f"Cashier already has an open shift (ID: {open_shift.id})")
            
            shift = CashierShift(
                cashier_id=cashier_id,
                opening_time=datetime.utcnow(),
                opening_balance=opening_balance,
                status=CashierShift.ShiftStatus.OPEN
            )
            
            self.db.add(shift)
            self.db.commit()
            
            return {
                'success': True,
                'shift_id': shift.id,
                'message': f'Shift opened successfully with opening balance: {opening_balance}'
            }
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def close_shift(self, cashier_id, actual_cash):
        """
        Close a cashier shift
        
        Args:
            cashier_id: ID of the cashier
            actual_cash: Actual cash counted at end of shift
        
        Returns:
            Dictionary with shift closure details
        """
        try:
            shift = self.db.query(CashierShift).filter(
                CashierShift.cashier_id == cashier_id,
                CashierShift.status == CashierShift.ShiftStatus.OPEN
            ).first()
            
            if not shift:
                raise ValueError("No open shift found for this cashier")
            
            # Calculate expected cash
            transactions = self.db.query(Transaction).filter(
                Transaction.cashier_id == cashier_id,
                Transaction.created_at >= shift.opening_time,
                Transaction.status == Transaction.Status.COMPLETED
            ).all()
            
            total_sales = sum(t.total_amount for t in transactions)
            expected_cash = shift.opening_balance + total_sales
            variance = actual_cash - expected_cash
            
            shift.closing_time = datetime.utcnow()
            shift.actual_cash = actual_cash
            shift.expected_cash = expected_cash
            shift.variance = variance
            shift.closing_balance = actual_cash
            shift.status = CashierShift.ShiftStatus.CLOSED
            
            self.db.commit()
            
            # Record finance transaction
            if variance != 0:
                finance_record = FinanceRecord(
                    record_type=FinanceRecord.RecordType.EXPENSE if variance < 0 else FinanceRecord.RecordType.INCOME,
                    category='Cash Variance',
                    amount=abs(variance),
                    description=f'Cash variance for shift {shift.id}',
                    reference_id=str(shift.id),
                    reference_type='cashier_shift'
                )
                self.db.add(finance_record)
                self.db.commit()
            
            return {
                'success': True,
                'shift_id': shift.id,
                'opening_balance': shift.opening_balance,
                'total_sales': total_sales,
                'expected_cash': expected_cash,
                'actual_cash': actual_cash,
                'variance': variance,
                'message': 'Shift closed successfully'
            }
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def process_transaction(self, cashier_id, items, customer_id=None, payment_method='cash', discount=0, notes=''):
        """
        Process a customer transaction
        
        Args:
            cashier_id: ID of the cashier
            items: List of dicts with product_id, quantity, unit_price
            customer_id: Optional customer ID
            payment_method: Payment method (cash, card, cheque, digital_wallet)
            discount: Discount amount
            notes: Transaction notes
        
        Returns:
            Dictionary with transaction details
        """
        try:
            # Check if cashier has open shift
            open_shift = self.db.query(CashierShift).filter(
                CashierShift.cashier_id == cashier_id,
                CashierShift.status == CashierShift.ShiftStatus.OPEN
            ).first()
            
            if not open_shift:
                raise ValueError("Cashier does not have an open shift")
            
            # Validate payment method
            valid_methods = [method.value for method in Transaction.PaymentMethod]
            if payment_method not in valid_methods:
                raise ValueError(f"Invalid payment method. Must be one of: {valid_methods}")
            
            # Calculate totals
            subtotal = 0
            transaction_items = []
            
            for item in items:
                product = self.db.query(Product).filter(Product.id == item['product_id']).first()
                if not product:
                    raise ValueError(f"Product with ID {item['product_id']} not found")
                
                if product.quantity_in_stock < item['quantity']:
                    raise ValueError(f"Insufficient stock for {product.name}")
                
                quantity = item['quantity']
                unit_price = item.get('unit_price', product.selling_price)
                line_discount = item.get('discount', 0)
                line_total = (quantity * unit_price) - line_discount
                
                subtotal += line_total
                
                # Update product stock
                product.quantity_in_stock -= quantity
                
                # Create transaction item
                trans_item = TransactionItem(
                    product_id=product.id,
                    quantity=quantity,
                    unit_price=unit_price,
                    discount_percent=line_discount,
                    line_total=line_total
                )
                transaction_items.append(trans_item)
                
                # Record stock movement
                stock_movement = self._create_stock_movement(
                    product.id, 'sale', -quantity, f'Transaction'
                )
                self.db.add(stock_movement)
            
            # Calculate tax and total
            tax_amount = subtotal * 0.10  # 10% tax
            total_amount = subtotal + tax_amount - discount
            
            # Create transaction
            invoice_number = self._generate_invoice_number()
            transaction = Transaction(
                invoice_number=invoice_number,
                cashier_id=cashier_id,
                customer_id=customer_id,
                subtotal=subtotal,
                tax_amount=tax_amount,
                discount=discount,
                total_amount=total_amount,
                payment_method=Transaction.PaymentMethod(payment_method),
                status=Transaction.Status.COMPLETED,
                notes=notes
            )
            
            transaction.items = transaction_items
            self.db.add(transaction)
            
            # Update customer loyalty points if applicable
            if customer_id:
                customer = self.db.query(Customer).filter(Customer.id == customer_id).first()
                if customer:
                    loyalty_points = int(total_amount * 0.1)  # 0.1 point per dollar
                    customer.loyalty_points += loyalty_points
                    customer.total_spent += total_amount
            
            # Record finance transaction
            finance_record = FinanceRecord(
                record_type=FinanceRecord.RecordType.INCOME,
                category='Sales',
                amount=total_amount,
                description=f'Sales transaction {invoice_number}',
                reference_id=invoice_number,
                reference_type='transaction'
            )
            self.db.add(finance_record)
            self.db.commit()
            
            return {
                'success': True,
                'invoice_number': invoice_number,
                'subtotal': subtotal,
                'tax_amount': tax_amount,
                'discount': discount,
                'total_amount': total_amount,
                'payment_method': payment_method,
                'customer_id': customer_id,
                'timestamp': datetime.utcnow().isoformat(),
                'message': 'Transaction processed successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def process_refund(self, transaction_id, items=None, reason=''):
        """
        Process a refund for a transaction
        
        Args:
            transaction_id: ID of transaction to refund
            items: Optional list of specific items to refund (if None, refund all)
            reason: Reason for refund
        
        Returns:
            Dictionary with refund details
        """
        try:
            transaction = self.db.query(Transaction).filter(
                Transaction.id == transaction_id
            ).first()
            
            if not transaction:
                raise ValueError("Transaction not found")
            
            if transaction.status == Transaction.Status.CANCELLED:
                raise ValueError("Transaction already cancelled")
            
            # Calculate refund amount
            if items is None:
                # Refund all items
                refund_amount = transaction.total_amount
                for item in transaction.items:
                    product = item.product
                    product.quantity_in_stock += item.quantity
                    
                    # Record stock movement
                    stock_movement = self._create_stock_movement(
                        product.id, 'return', item.quantity, f'Refund of transaction {transaction.invoice_number}'
                    )
                    self.db.add(stock_movement)
            else:
                # Refund specific items
                refund_amount = 0
                for refund_item in items:
                    trans_item = next((i for i in transaction.items if i.id == refund_item['item_id']), None)
                    if not trans_item:
                        raise ValueError(f"Item {refund_item['item_id']} not found in transaction")
                    
                    qty = refund_item.get('quantity', trans_item.quantity)
                    refund_amount += trans_item.unit_price * qty
                    
                    trans_item.product.quantity_in_stock += qty
                    
                    stock_movement = self._create_stock_movement(
                        trans_item.product_id, 'return', qty, f'Partial refund'
                    )
                    self.db.add(stock_movement)
            
            # Update transaction status
            transaction.status = Transaction.Status.REFUNDED
            
            # Record finance transaction
            finance_record = FinanceRecord(
                record_type=FinanceRecord.RecordType.EXPENSE,
                category='Refunds',
                amount=refund_amount,
                description=f'Refund for transaction {transaction.invoice_number}: {reason}',
                reference_id=str(transaction.id),
                reference_type='transaction'
            )
            self.db.add(finance_record)
            self.db.commit()
            
            return {
                'success': True,
                'refund_amount': refund_amount,
                'original_invoice': transaction.invoice_number,
                'reason': reason,
                'message': 'Refund processed successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def get_shift_summary(self, cashier_id):
        """Get summary of current/last shift"""
        try:
            shift = self.db.query(CashierShift).filter(
                CashierShift.cashier_id == cashier_id
            ).order_by(CashierShift.id.desc()).first()
            
            if not shift:
                raise ValueError("No shift found for this cashier")
            
            transactions = self.db.query(Transaction).filter(
                Transaction.cashier_id == cashier_id,
                Transaction.created_at >= shift.opening_time
            ).all()
            
            return {
                'shift_id': shift.id,
                'status': shift.status.value,
                'opening_time': shift.opening_time.isoformat(),
                'closing_time': shift.closing_time.isoformat() if shift.closing_time else None,
                'opening_balance': shift.opening_balance,
                'closing_balance': shift.closing_balance,
                'total_transactions': len(transactions),
                'total_sales': sum(t.total_amount for t in transactions),
                'variance': shift.variance
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _generate_invoice_number(self):
        """Generate unique invoice number"""
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        unique_id = str(uuid.uuid4())[:8].upper()
        return f"INV-{timestamp}-{unique_id}"
    
    def _create_stock_movement(self, product_id, movement_type, quantity_change, reference_id):
        """Create a stock movement record"""
        from database.models import StockMovement
        return StockMovement(
            product_id=product_id,
            movement_type=StockMovement.MovementType(movement_type),
            quantity_change=quantity_change,
            reference_id=reference_id
        )
