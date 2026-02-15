import mysql.connector
from config import get_db_connection

def fix_schema():
    print("Connecting to database...")
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Check existing columns
        print("Checking 'scam_reports' columns...")
        cursor.execute("DESCRIBE scam_reports")
        columns = [row[0] for row in cursor.fetchall()]
        print(f"Current columns: {columns}")

        # Add assigned_admin_id if missing
        if 'assigned_admin_id' not in columns:
            print("Adding 'assigned_admin_id' column...")
            cursor.execute("ALTER TABLE scam_reports ADD COLUMN assigned_admin_id INT NULL")
            # Add foreign key if users table exists (it should)
            try:
                cursor.execute("ALTER TABLE scam_reports ADD CONSTRAINT fk_scam_reports_admin FOREIGN KEY (assigned_admin_id) REFERENCES users(user_id)")
                print("Foreign key constraint added.")
            except mysql.connector.Error as err:
                print(f"Could not add foreign key (might be due to data types or missing index, skipping FK for now): {err}")
        else:
            print("'assigned_admin_id' already exists.")

        # Check for other columns likely needed based on app.py analysis
        if 'priority' not in columns:
             print("Adding 'priority' column...")
             cursor.execute("ALTER TABLE scam_reports ADD COLUMN priority ENUM('low', 'medium', 'high') DEFAULT 'medium'")
        
        if 'currency' not in columns:
            print("Adding 'currency' column...")
            cursor.execute("ALTER TABLE scam_reports ADD COLUMN currency VARCHAR(10) DEFAULT 'NPR'")

        conn.commit()
        print("Schema update completed successfully.")

    except mysql.connector.Error as err:
        print(f"Error: {err}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    fix_schema()
