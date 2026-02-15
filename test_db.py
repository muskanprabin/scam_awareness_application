import mysql.connector
from config import get_db_connection

def test_queries():
    print("Testing connection...")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        print(" - Connection successful.")

        # Test scam_categories
        print("Testing scam_categories table...")
        cursor.execute("SELECT name FROM scam_categories WHERE is_active = 1")
        cats = cursor.fetchall()
        print(f" - Found {len(cats)} categories.")
        if len(cats) == 0:
            print(" ! WARNING: No categories found. Dropdown will be empty.")
        else:
            print(f" - Categories: {[c[0] for c in cats]}")

        conn.close()
        print("Test completed.")
    except Exception as e:
        print(f"Test failed: {e}")

if __name__ == "__main__":
    test_queries()
