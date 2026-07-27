"""
Database initialization and management
"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.pool import StaticPool
from datetime import datetime
from models import Base, User, Product, Customer, Supplier
import os

class DatabaseManager:
    """Database manager for POS System"""
    
    def __init__(self, database_url=None):
        """Initialize database connection"""
        if database_url is None:
            database_url = os.environ.get('DATABASE_URL') or 'sqlite:///pos_system.db'
        
        # SQLite specific configurations
        if database_url.startswith('sqlite'):
            self.engine = create_engine(
                database_url,
                connect_args={'check_same_thread': False},
                poolclass=StaticPool,
                echo=False
            )
        else:
            self.engine = create_engine(database_url, echo=False)
        
        self.Session = scoped_session(sessionmaker(bind=self.engine))
    
    def init_db(self):
        """Initialize database tables"""
        Base.metadata.create_all(self.engine)
        print("Database tables created successfully")
    
    def drop_all(self):
        """Drop all tables (use with caution)"""
        Base.metadata.drop_all(self.engine)
        print("All tables dropped")
    
    def seed_db(self):
        """Seed database with initial data"""
        session = self.Session()
        try:
            # Check if data already exists
            if session.query(User).count() > 0:
                print("Database already seeded")
                return
            
            # Create default admin user
            admin = User(
                name="Admin User",
                email="admin@pos.local",
                password="admin123",  # In production, use proper password hashing
                role="admin",
                phone="0000000000"
            )
            
            # Create default cashier user
            cashier = User(
                name="Cashier User",
                email="cashier@pos.local",
                password="cashier123",
                role="cashier",
                phone="1111111111"
            )
            
            # Create sample products
            products = [
                Product(
                    name="Laptop",
                    sku="LAPTOP-001",
                    description="Dell Inspiron 15",
                    cost_price=500.00,
                    selling_price=799.99,
                    quantity_in_stock=5,
                    reorder_level=2,
                    category="Electronics",
                    barcode="1234567890001"
                ),
                Product(
                    name="Mouse",
                    sku="MOUSE-001",
                    description="Wireless Mouse",
                    cost_price=15.00,
                    selling_price=29.99,
                    quantity_in_stock=50,
                    reorder_level=10,
                    category="Accessories",
                    barcode="1234567890002"
                ),
                Product(
                    name="Keyboard",
                    sku="KEYBOARD-001",
                    description="Mechanical Keyboard",
                    cost_price=40.00,
                    selling_price=89.99,
                    quantity_in_stock=20,
                    reorder_level=5,
                    category="Accessories",
                    barcode="1234567890003"
                ),
            ]
            
            # Create sample customer
            customer = Customer(
                name="John Doe",
                email="john@example.com",
                phone="1234567890",
                address="123 Main St",
                city="Anytown",
                postal_code="12345",
                loyalty_points=100
            )
            
            # Create sample supplier
            supplier = Supplier(
                name="Tech Supplies Inc",
                contact_person="Jane Smith",
                email="supply@techsupplies.com",
                phone="9876543210",
                address="456 Business Blvd",
                city="Commerce City",
                postal_code="54321",
                payment_terms="Net 30"
            )
            
            session.add_all([admin, cashier] + products + [customer, supplier])
            session.commit()
            print("Database seeded successfully")
        
        except Exception as e:
            session.rollback()
            print(f"Error seeding database: {e}")
        finally:
            session.close()
    
    def get_session(self):
        """Get a database session"""
        return self.Session()
    
    def close_session(self):
        """Close database session"""
        self.Session.remove()

# Create global database manager instance
db_manager = None

def init_db(database_url=None):
    """Initialize the database"""
    global db_manager
    db_manager = DatabaseManager(database_url)
    db_manager.init_db()
    return db_manager

def get_db():
    """Get database manager"""
    if db_manager is None:
        raise RuntimeError("Database not initialized")
    return db_manager
