import sys, os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from app import models

def ensure_database_schema():
    print("Checking and updating database schema...")
    try:
        conn = models.get_connection()
        cursor = conn.cursor()
        
        # Safe table and column additions
        statements = [
            "ALTER TABLE attendance ADD COLUMN IF NOT EXISTS device_id VARCHAR(120) NULL;",
            "ALTER TABLE attendance ADD COLUMN IF NOT EXISTS latitude DECIMAL(10, 7) NULL;",
            "ALTER TABLE attendance ADD COLUMN IF NOT EXISTS longitude DECIMAL(10, 7) NULL;",
            "ALTER TABLE attendance ADD COLUMN IF NOT EXISTS source ENUM('web', 'api', 'offline_sync') NOT NULL DEFAULT 'web';"
        ]
        
        for stmt in statements:
            try:
                cursor.execute(stmt)
                conn.commit()
                print(f"Executed: {stmt}")
            except Exception as ex:
                conn.rollback()
                print(f"Note on stmt ({stmt}): {ex}")
                
        cursor.close()
        models.close_connection(conn)
        print("Database schema synchronization completed successfully.")
    except Exception as e:
        print(f"Database connection error: {e}")

if __name__ == '__main__':
    ensure_database_schema()
