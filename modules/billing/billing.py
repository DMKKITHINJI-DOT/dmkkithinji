"""
Billing Module - Handle invoicing, payments, and billing operations
"""
from datetime import datetime, timedelta
from database.models import Invoice, InvoicePayment, Transaction, Customer, FinanceRecord
import uuid

class BillingModule:
    """Manages billing operations"""
    
    def __init__(self, db_session):
        """Initialize billing module"""
        self.db = db_session
    
    def create_invoice(self, transaction_id=None, customer_id=None, items=None, due_date=None, notes=''):
        """
        Create a new invoice
        
        Args:
            transaction_id: ID of related transaction (if any)
            customer_id: Customer ID
            items: List of items (if not from transaction)
            due_date: Invoice due date
            notes: Invoice notes
        
        Returns:
            Dictionary with invoice details
        """
        try:
            if transaction_id:
                transaction = self.db.query(Transaction).filter(
                    Transaction.id == transaction_id
                ).first()
                
                if not transaction:
                    raise ValueError("Transaction not found")
                
                customer_id = transaction.customer_id
                subtotal = transaction.subtotal
                tax_amount = transaction.tax_amount
                discount = transaction.discount
                total_amount = transaction.total_amount
            elif customer_id and items:
                subtotal = 0
                for item in items:
                    subtotal += item.get('amount', 0)
                
                tax_amount = subtotal * 0.10  # 10% tax
                discount = sum(item.get('discount', 0) for item in items)
                total_amount = subtotal + tax_amount - discount
            else:
                raise ValueError("Either transaction_id or (customer_id + items) must be provided")
            
            # Set default due date
            if due_date is None:
                due_date = (datetime.utcnow() + timedelta(days=30)).date()
            
            invoice_number = self._generate_invoice_number()
            
            invoice = Invoice(
                invoice_number=invoice_number,
                transaction_id=transaction_id,
                customer_id=customer_id,
                issue_date=datetime.utcnow(),
                due_date=due_date,
                subtotal=subtotal,
                tax_amount=tax_amount,
                discount=discount,
                total_amount=total_amount,
                status=Invoice.InvoiceStatus.DRAFT,
                notes=notes
            )
            
            self.db.add(invoice)
            self.db.commit()
            
            return {
                'success': True,
                'invoice_id': invoice.id,
                'invoice_number': invoice_number,
                'customer_id': customer_id,
                'subtotal': subtotal,
                'tax_amount': tax_amount,
                'discount': discount,
                'total_amount': total_amount,
                'due_date': due_date.isoformat(),
                'status': invoice.status.value,
                'message': 'Invoice created successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def finalize_invoice(self, invoice_id):
        """
        Finalize an invoice (move from draft to finalized)
        
        Args:
            invoice_id: ID of invoice to finalize
        
        Returns:
            Dictionary with updated invoice details
        """
        try:
            invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
            
            if not invoice:
                raise ValueError("Invoice not found")
            
            if invoice.status != Invoice.InvoiceStatus.DRAFT:
                raise ValueError(f"Can only finalize draft invoices. Current status: {invoice.status.value}")
            
            invoice.status = Invoice.InvoiceStatus.FINALIZED
            self.db.commit()
            
            return {
                'success': True,
                'invoice_id': invoice.id,
                'invoice_number': invoice.invoice_number,
                'status': invoice.status.value,
                'message': 'Invoice finalized successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def record_payment(self, invoice_id, amount, payment_method='cash', reference=''):
        """
        Record a payment against an invoice
        
        Args:
            invoice_id: ID of invoice
            amount: Payment amount
            payment_method: Payment method (cash, card, cheque, bank_transfer)
            reference: Payment reference (check number, transaction ID, etc.)
        
        Returns:
            Dictionary with payment details
        """
        try:
            invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
            
            if not invoice:
                raise ValueError("Invoice not found")
            
            if invoice.status == Invoice.InvoiceStatus.CANCELLED:
                raise ValueError("Cannot record payment for cancelled invoice")
            
            remaining_balance = invoice.total_amount - invoice.amount_paid
            
            if amount > remaining_balance:
                raise ValueError(f"Payment amount exceeds remaining balance: {remaining_balance}")
            
            # Record payment
            payment = InvoicePayment(
                invoice_id=invoice_id,
                amount=amount,
                payment_date=datetime.utcnow(),
                payment_method=payment_method,
                reference=reference
            )
            
            invoice.amount_paid += amount
            
            # Update invoice status
            if invoice.amount_paid >= invoice.total_amount:
                invoice.status = Invoice.InvoiceStatus.PAID
            elif invoice.amount_paid > 0:
                invoice.status = Invoice.InvoiceStatus.PARTIALLY_PAID
            
            self.db.add(payment)
            
            # Record finance transaction
            finance_record = FinanceRecord(
                record_type=FinanceRecord.RecordType.INCOME,
                category='Invoice Payments',
                amount=amount,
                description=f'Payment received for invoice {invoice.invoice_number}',
                reference_id=str(invoice.id),
                reference_type='invoice'
            )
            self.db.add(finance_record)
            self.db.commit()
            
            return {
                'success': True,
                'payment_id': payment.id,
                'invoice_id': invoice_id,
                'invoice_number': invoice.invoice_number,
                'amount_paid': amount,
                'total_amount_paid': invoice.amount_paid,
                'remaining_balance': invoice.total_amount - invoice.amount_paid,
                'invoice_status': invoice.status.value,
                'payment_date': payment.payment_date.isoformat(),
                'message': 'Payment recorded successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def get_invoice(self, invoice_id=None, invoice_number=None):
        """
        Retrieve invoice details
        
        Args:
            invoice_id: ID of invoice or
            invoice_number: Invoice number
        
        Returns:
            Dictionary with invoice details
        """
        try:
            if invoice_id:
                invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
            elif invoice_number:
                invoice = self.db.query(Invoice).filter(Invoice.invoice_number == invoice_number).first()
            else:
                raise ValueError("Either invoice_id or invoice_number must be provided")
            
            if not invoice:
                raise ValueError("Invoice not found")
            
            payments = [
                {
                    'payment_id': p.id,
                    'amount': p.amount,
                    'payment_date': p.payment_date.isoformat(),
                    'payment_method': p.payment_method,
                    'reference': p.reference
                }
                for p in invoice.payments
            ]
            
            return {
                'invoice_id': invoice.id,
                'invoice_number': invoice.invoice_number,
                'customer_id': invoice.customer_id,
                'customer_name': invoice.customer.name if invoice.customer else 'Walk-in Customer',
                'issue_date': invoice.issue_date.isoformat(),
                'due_date': invoice.due_date.isoformat() if invoice.due_date else None,
                'subtotal': invoice.subtotal,
                'tax_amount': invoice.tax_amount,
                'discount': invoice.discount,
                'total_amount': invoice.total_amount,
                'amount_paid': invoice.amount_paid,
                'remaining_balance': invoice.total_amount - invoice.amount_paid,
                'status': invoice.status.value,
                'payments': payments,
                'notes': invoice.notes,
                'created_at': invoice.created_at.isoformat()
            }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def cancel_invoice(self, invoice_id, reason=''):
        """
        Cancel an invoice
        
        Args:
            invoice_id: ID of invoice to cancel
            reason: Reason for cancellation
        
        Returns:
            Dictionary with cancellation details
        """
        try:
            invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
            
            if not invoice:
                raise ValueError("Invoice not found")
            
            if invoice.status == Invoice.InvoiceStatus.PAID:
                raise ValueError("Cannot cancel a paid invoice")
            
            if invoice.status == Invoice.InvoiceStatus.CANCELLED:
                raise ValueError("Invoice is already cancelled")
            
            # If invoice was partially paid, refund the amount
            if invoice.amount_paid > 0:
                finance_record = FinanceRecord(
                    record_type=FinanceRecord.RecordType.EXPENSE,
                    category='Invoice Refunds',
                    amount=invoice.amount_paid,
                    description=f'Refund for cancelled invoice {invoice.invoice_number}: {reason}',
                    reference_id=str(invoice.id),
                    reference_type='invoice'
                )
                self.db.add(finance_record)
            
            invoice.status = Invoice.InvoiceStatus.CANCELLED
            self.db.commit()
            
            return {
                'success': True,
                'invoice_id': invoice.id,
                'invoice_number': invoice.invoice_number,
                'status': invoice.status.value,
                'amount_refunded': invoice.amount_paid,
                'reason': reason,
                'message': 'Invoice cancelled successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def get_invoices_by_customer(self, customer_id, status=None):
        """
        Get all invoices for a customer
        
        Args:
            customer_id: Customer ID
            status: Optional status filter (draft, finalized, paid, etc.)
        
        Returns:
            List of invoices
        """
        try:
            query = self.db.query(Invoice).filter(Invoice.customer_id == customer_id)
            
            if status:
                query = query.filter(Invoice.status == Invoice.InvoiceStatus(status))
            
            invoices = query.order_by(Invoice.created_at.desc()).all()
            
            return {
                'success': True,
                'count': len(invoices),
                'invoices': [
                    {
                        'invoice_id': inv.id,
                        'invoice_number': inv.invoice_number,
                        'issue_date': inv.issue_date.isoformat(),
                        'due_date': inv.due_date.isoformat() if inv.due_date else None,
                        'total_amount': inv.total_amount,
                        'amount_paid': inv.amount_paid,
                        'remaining_balance': inv.total_amount - inv.amount_paid,
                        'status': inv.status.value
                    }
                    for inv in invoices
                ]
            }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def get_overdue_invoices(self, days_overdue=0):
        """
        Get list of overdue invoices
        
        Args:
            days_overdue: Filter for invoices overdue by this many days
        
        Returns:
            List of overdue invoices
        """
        try:
            cutoff_date = (datetime.utcnow() - timedelta(days=days_overdue)).date()
            
            invoices = self.db.query(Invoice).filter(
                Invoice.due_date < cutoff_date,
                Invoice.status.in_([Invoice.InvoiceStatus.FINALIZED, Invoice.InvoiceStatus.PARTIALLY_PAID])
            ).all()
            
            return {
                'success': True,
                'count': len(invoices),
                'overdue_invoices': [
                    {
                        'invoice_id': inv.id,
                        'invoice_number': inv.invoice_number,
                        'customer_name': inv.customer.name if inv.customer else 'Unknown',
                        'due_date': inv.due_date.isoformat(),
                        'days_overdue': (datetime.utcnow().date() - inv.due_date).days,
                        'total_amount': inv.total_amount,
                        'amount_paid': inv.amount_paid,
                        'remaining_balance': inv.total_amount - inv.amount_paid,
                        'status': inv.status.value
                    }
                    for inv in invoices
                ]
            }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _generate_invoice_number(self):
        """Generate unique invoice number"""
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        unique_id = str(uuid.uuid4())[:6].upper()
        return f"BILL-{timestamp}-{unique_id}"
