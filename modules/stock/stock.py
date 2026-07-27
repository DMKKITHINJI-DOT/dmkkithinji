"""
Stock Module - Manage inventory, stock movements, and warehouse operations
"""
from datetime import datetime, timedelta
from database.models import Product, StockMovement, Customer
from sqlalchemy import and_, or_

class StockModule:
    """Manages stock and inventory operations"""
    
    def __init__(self, db_session):
        """Initialize stock module"""
        self.db = db_session
    
    def add_stock(self, product_id, quantity, reference_id='', notes=''):
        """
        Add stock to a product
        
        Args:
            product_id: ID of product
            quantity: Quantity to add
            reference_id: Reference (PO number, receipt number, etc.)
            notes: Additional notes
        
        Returns:
            Dictionary with updated stock details
        """
        try:
            product = self.db.query(Product).filter(Product.id == product_id).first()
            
            if not product:
                raise ValueError("Product not found")
            
            if quantity <= 0:
                raise ValueError("Quantity must be greater than 0")
            
            # Update product stock
            product.quantity_in_stock += quantity
            
            # Create stock movement record
            stock_movement = StockMovement(
                product_id=product_id,
                movement_type=StockMovement.MovementType.PURCHASE,
                quantity_change=quantity,
                reference_id=reference_id,
                notes=notes
            )
            
            self.db.add(stock_movement)
            self.db.commit()
            
            return {
                'success': True,
                'product_id': product_id,
                'product_name': product.name,
                'product_sku': product.sku,
                'quantity_added': quantity,
                'new_stock_level': product.quantity_in_stock,
                'reference_id': reference_id,
                'message': 'Stock added successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def adjust_stock(self, product_id, quantity_change, reason='', notes=''):
        """
        Adjust stock (increase or decrease)
        
        Args:
            product_id: ID of product
            quantity_change: Change amount (positive or negative)
            reason: Reason for adjustment (damage, loss, inventory correction, etc.)
            notes: Additional notes
        
        Returns:
            Dictionary with adjustment details
        """
        try:
            product = self.db.query(Product).filter(Product.id == product_id).first()
            
            if not product:
                raise ValueError("Product not found")
            
            new_stock = product.quantity_in_stock + quantity_change
            
            if new_stock < 0:
                raise ValueError(f"Adjustment would result in negative stock. Current: {product.quantity_in_stock}, Change: {quantity_change}")
            
            # Update product stock
            product.quantity_in_stock = new_stock
            
            # Determine movement type
            if 'damage' in reason.lower():
                movement_type = StockMovement.MovementType.DAMAGE
            elif 'return' in reason.lower():
                movement_type = StockMovement.MovementType.RETURN
            else:
                movement_type = StockMovement.MovementType.ADJUSTMENT
            
            # Create stock movement record
            stock_movement = StockMovement(
                product_id=product_id,
                movement_type=movement_type,
                quantity_change=quantity_change,
                reference_id=reason,
                notes=notes
            )
            
            self.db.add(stock_movement)
            self.db.commit()
            
            return {
                'success': True,
                'product_id': product_id,
                'product_name': product.name,
                'product_sku': product.sku,
                'previous_stock': product.quantity_in_stock - quantity_change,
                'quantity_change': quantity_change,
                'new_stock_level': product.quantity_in_stock,
                'reason': reason,
                'message': 'Stock adjusted successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def get_low_stock_items(self, threshold=None):
        """
        Get list of products with low stock
        
        Args:
            threshold: Stock level threshold (uses product reorder_level if None)
        
        Returns:
            List of low stock items
        """
        try:
            if threshold is not None:
                products = self.db.query(Product).filter(
                    Product.is_active == True,
                    Product.quantity_in_stock <= threshold
                ).all()
            else:
                products = self.db.query(Product).filter(
                    Product.is_active == True,
                    Product.quantity_in_stock <= Product.reorder_level
                ).all()
            
            low_stock_items = []
            for product in products:
                low_stock_items.append({
                    'product_id': product.id,
                    'name': product.name,
                    'sku': product.sku,
                    'current_stock': product.quantity_in_stock,
                    'reorder_level': product.reorder_level,
                    'reorder_quantity': max(product.reorder_level * 2 - product.quantity_in_stock, 10),
                    'category': product.category,
                    'cost_price': product.cost_price
                })
            
            return {
                'success': True,
                'count': len(low_stock_items),
                'low_stock_items': low_stock_items
            }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def get_stock_summary(self, product_id=None):
        """
        Get stock summary for a product or all products
        
        Args:
            product_id: Optional product ID (if None, gets all products)
        
        Returns:
            Stock summary details
        """
        try:
            if product_id:
                product = self.db.query(Product).filter(Product.id == product_id).first()
                
                if not product:
                    raise ValueError("Product not found")
                
                products = [product]
            else:
                products = self.db.query(Product).filter(Product.is_active == True).all()
            
            summary = []
            total_value = 0
            
            for product in products:
                stock_value = product.quantity_in_stock * product.cost_price
                total_value += stock_value
                
                summary.append({
                    'product_id': product.id,
                    'name': product.name,
                    'sku': product.sku,
                    'category': product.category,
                    'quantity_in_stock': product.quantity_in_stock,
                    'cost_price': product.cost_price,
                    'selling_price': product.selling_price,
                    'stock_value': stock_value,
                    'profit_margin': product.profit_margin,
                    'reorder_level': product.reorder_level,
                    'is_low_stock': product.quantity_in_stock <= product.reorder_level
                })
            
            return {
                'success': True,
                'count': len(summary),
                'total_stock_value': total_value,
                'items': summary
            }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def get_stock_movements(self, product_id, days=30):
        """
        Get stock movement history for a product
        
        Args:
            product_id: ID of product
            days: Number of days to look back
        
        Returns:
            List of stock movements
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            movements = self.db.query(StockMovement).filter(
                StockMovement.product_id == product_id,
                StockMovement.created_at >= cutoff_date
            ).order_by(StockMovement.created_at.desc()).all()
            
            product = self.db.query(Product).filter(Product.id == product_id).first()
            
            if not product:
                raise ValueError("Product not found")
            
            movement_list = []
            for movement in movements:
                movement_list.append({
                    'movement_id': movement.id,
                    'type': movement.movement_type.value,
                    'quantity_change': movement.quantity_change,
                    'reference_id': movement.reference_id,
                    'notes': movement.notes,
                    'created_at': movement.created_at.isoformat()
                })
            
            return {
                'success': True,
                'product_id': product_id,
                'product_name': product.name,
                'product_sku': product.sku,
                'current_stock': product.quantity_in_stock,
                'movement_count': len(movements),
                'movements': movement_list
            }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def check_expiry(self):
        """
        Check for expired products
        
        Returns:
            List of expired or expiring soon items
        """
        try:
            today = datetime.utcnow().date()
            expiring_soon = today + timedelta(days=30)
            
            # Get expired products
            expired = self.db.query(Product).filter(
                Product.expiry_date < today,
                Product.quantity_in_stock > 0,
                Product.is_active == True
            ).all()
            
            # Get expiring soon products
            expiring = self.db.query(Product).filter(
                and_(
                    Product.expiry_date >= today,
                    Product.expiry_date <= expiring_soon,
                    Product.quantity_in_stock > 0,
                    Product.is_active == True
                )
            ).all()
            
            result = {
                'success': True,
                'expired': [
                    {
                        'product_id': p.id,
                        'name': p.name,
                        'sku': p.sku,
                        'quantity': p.quantity_in_stock,
                        'expiry_date': p.expiry_date.isoformat(),
                        'days_expired': (today - p.expiry_date).days
                    }
                    for p in expired
                ],
                'expiring_soon': [
                    {
                        'product_id': p.id,
                        'name': p.name,
                        'sku': p.sku,
                        'quantity': p.quantity_in_stock,
                        'expiry_date': p.expiry_date.isoformat(),
                        'days_until_expiry': (p.expiry_date - today).days
                    }
                    for p in expiring
                ]
            }
            
            return result
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def create_product(self, name, sku, cost_price, selling_price, category, 
                      reorder_level=10, description='', barcode='', expiry_date=None):
        """
        Create a new product
        
        Args:
            name: Product name
            sku: Stock keeping unit
            cost_price: Cost price
            selling_price: Selling price
            category: Product category
            reorder_level: Level at which to reorder
            description: Product description
            barcode: Product barcode
            expiry_date: Expiry date
        
        Returns:
            Dictionary with product details
        """
        try:
            # Check if SKU already exists
            existing = self.db.query(Product).filter(Product.sku == sku).first()
            if existing:
                raise ValueError(f"SKU '{sku}' already exists")
            
            product = Product(
                name=name,
                sku=sku,
                cost_price=cost_price,
                selling_price=selling_price,
                category=category,
                reorder_level=reorder_level,
                description=description,
                barcode=barcode,
                expiry_date=expiry_date,
                quantity_in_stock=0
            )
            
            self.db.add(product)
            self.db.commit()
            
            return {
                'success': True,
                'product_id': product.id,
                'name': name,
                'sku': sku,
                'cost_price': cost_price,
                'selling_price': selling_price,
                'profit_margin': product.profit_margin,
                'message': 'Product created successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def update_product(self, product_id, **kwargs):
        """
        Update product details
        
        Args:
            product_id: ID of product to update
            **kwargs: Fields to update
        
        Returns:
            Dictionary with updated product details
        """
        try:
            product = self.db.query(Product).filter(Product.id == product_id).first()
            
            if not product:
                raise ValueError("Product not found")
            
            # Allowed fields to update
            allowed_fields = ['name', 'description', 'cost_price', 'selling_price', 
                            'category', 'reorder_level', 'barcode', 'expiry_date', 'is_active']
            
            for key, value in kwargs.items():
                if key in allowed_fields:
                    setattr(product, key, value)
                else:
                    raise ValueError(f"Cannot update field: {key}")
            
            product.updated_at = datetime.utcnow()
            self.db.commit()
            
            return {
                'success': True,
                'product_id': product.id,
                'message': 'Product updated successfully'
            }
        
        except Exception as e:
            self.db.rollback()
            return {'success': False, 'error': str(e)}
    
    def search_product(self, query):
        """
        Search for products by name, SKU, or barcode
        
        Args:
            query: Search query
        
        Returns:
            List of matching products
        """
        try:
            search_term = f"%{query}%"
            
            products = self.db.query(Product).filter(
                or_(
                    Product.name.ilike(search_term),
                    Product.sku.ilike(search_term),
                    Product.barcode.ilike(search_term),
                    Product.category.ilike(search_term)
                ),
                Product.is_active == True
            ).all()
            
            results = [
                {
                    'product_id': p.id,
                    'name': p.name,
                    'sku': p.sku,
                    'barcode': p.barcode,
                    'category': p.category,
                    'cost_price': p.cost_price,
                    'selling_price': p.selling_price,
                    'quantity_in_stock': p.quantity_in_stock,
                    'profit_margin': p.profit_margin
                }
                for p in products
            ]
            
            return {
                'success': True,
                'count': len(results),
                'results': results
            }
        
        except Exception as e:
            return {'success': False, 'error': str(e)}
