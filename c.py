from sqlalchemy import text
from database import engine

def add_soft_delete_column():
    # Use engine.begin() instead of engine.connect()
    # 'begin' automatically handles the COMMIT at the end of the block
    with engine.begin() as conn:
        try:
            print("Adding is_deleted column...")
            # We use DEFAULT 0 to ensure existing records stay 'Active' (not deleted)
            conn.execute(text("ALTER TABLE customers ADD COLUMN is_deleted BOOLEAN DEFAULT 0"))
            print("Column added successfully!")
        except Exception as e:
            # This will catch if the column already exists
            print(f"Update failed or column already exists: {e}")

if __name__ == "__main__":
    add_soft_delete_column()