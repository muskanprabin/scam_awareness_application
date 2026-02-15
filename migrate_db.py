import mysql.connector
from config import get_db_connection

def migrate_db():
    print("Starting database migration (MySQL)...")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    # Columns for scam_reports
    scam_reports_columns = [
        ("priority", "VARCHAR(20) DEFAULT 'medium'"),
        ("scam_type", "VARCHAR(100)"),
        ("location", "VARCHAR(255)"),
        ("amount_lost", "DECIMAL(15, 2)"),
        ("contact_number", "VARCHAR(50)"),
        ("scammer_details", "TEXT"),
        ("evidence", "TEXT"),
        ("latitude", "DECIMAL(10, 8) NULL"),
        ("longitude", "DECIMAL(11, 8) NULL")
    ]
    
    # Columns for scam_categories
    scam_categories_columns = [
        ("description", "TEXT"),
        ("severity_level", "VARCHAR(20) DEFAULT 'medium'")
    ]

    try:
        # 1. Allow NULL user_id in scam_reports
        print("Altering scam_reports to allow NULL user_id...")
        try:
            cursor.execute("ALTER TABLE scam_reports MODIFY COLUMN user_id INT NULL")
            print(" - user_id column altered successfully.")
        except Exception as e:
            print(f" - Error altering user_id: {e}")

        # 2. Add missing columns to scam_reports
        print("Checking for missing columns in scam_reports...")
        for col_name, col_def in scam_reports_columns:
            try:
                cursor.execute(f"ALTER TABLE scam_reports ADD COLUMN {col_name} {col_def}")
                print(f" - {col_name} column added.")
            except mysql.connector.Error as err:
                if err.errno == 1060: # Duplicate column name
                    print(f" - {col_name} column already exists.")
                else:
                    print(f" - Error adding {col_name}: {err}")
                    
        # 3. Add missing columns to scam_categories
        print("Checking for missing columns in scam_categories...")
        for col_name, col_def in scam_categories_columns:
            try:
                cursor.execute(f"ALTER TABLE scam_categories ADD COLUMN {col_name} {col_def}")
                print(f" - {col_name} column added.")
            except mysql.connector.Error as err:
                if err.errno == 1060: # Duplicate column name
                    print(f" - {col_name} column already exists.")
                else:
                    print(f" - Error adding {col_name}: {err}")

        conn.commit()
        print("Migration completed successfully.")

    except Exception as e:
        conn.rollback()
        print(f"Migration failed completely: {e}")
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

if __name__ == "__main__":
    migrate_db()
