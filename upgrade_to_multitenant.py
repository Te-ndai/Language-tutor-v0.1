# upgrade_to_multitenant.py
import os
import uuid
from app.db import engine, SessionLocal
from sqlalchemy import text, inspect

def migrate():
    with engine.connect() as conn:
        # 1. Create stores table if not exists (already exists, but ensure UUID primary key)
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS stores (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT,
                auto_mode BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        # 2. Create users table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                phone TEXT UNIQUE NOT NULL,
                password_hash TEXT,
                role TEXT CHECK (role IN ('CUSTOMER', 'VENDOR', 'ADMIN')) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        # 3. Create store_users (many-to-many between users and stores)
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS store_users (
                id TEXT PRIMARY KEY,
                store_id TEXT REFERENCES stores(id),
                user_id TEXT REFERENCES users(id),
                role TEXT CHECK (role IN ('OWNER', 'STAFF'))
            )
        """))
        # 4. Add store_id to orders (if not exists)
        inspector = inspect(engine)
        if 'store_id' not in [c['name'] for c in inspector.get_columns('orders')]:
            conn.execute(text("ALTER TABLE orders ADD COLUMN store_id TEXT REFERENCES stores(id)"))
        # 5. Add customer_id to orders (if not exists)
        if 'customer_id' not in [c['name'] for c in inspector.get_columns('orders')]:
            conn.execute(text("ALTER TABLE orders ADD COLUMN customer_id TEXT REFERENCES users(id)"))
        # 6. Ensure products have store_id
        if 'store_id' not in [c['name'] for c in inspector.get_columns('products')]:
            conn.execute(text("ALTER TABLE products ADD COLUMN store_id TEXT REFERENCES stores(id)"))
        # 7. Ensure payment_claims have store_id (derived from order)
        if 'store_id' not in [c['name'] for c in inspector.get_columns('payment_claims')]:
            conn.execute(text("ALTER TABLE payment_claims ADD COLUMN store_id TEXT REFERENCES stores(id)"))
        conn.commit()
    print("✅ Schema migration complete.")

if __name__ == "__main__":
    migrate()
