import mysql.connector
from config import get_db_connection

def inspect_categories():
    print("Inspecting scam_categories schema...")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("DESCRIBE scam_categories")
        columns = cursor.fetchall()
        
        print(f"{'Field':<20} {'Type':<20} {'Null':<10} {'Key':<10} {'Default':<10}")
        print("-" * 70)
        for col in columns:
            print(f"{col[0]:<20} {col[1]:<20} {col[2]:<10} {col[3]:<10} {str(col[4]):<10}")
            
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    inspect_categories()
