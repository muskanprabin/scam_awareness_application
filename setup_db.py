import mysql.connector
from config import get_db_connection

def run_sql_script(filename):
    print(f"Running {filename}...")
    try:
        # Connect without DB first to create it if needed
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="tLPCZyFsaU6yLY5"
        )
        cursor = conn.cursor()
        
        with open(filename, 'r') as f:
            sql_script = f.read()
        
        # Split by semicolon (rough parsing)
        statements = sql_script.split(';')
        
        for statement in statements:
            if statement.strip():
                try:
                    cursor.execute(statement)
                    print(f"Executed: {statement[:50]}...")
                except mysql.connector.Error as err:
                    if err.errno == 1050: # Table already exists
                        print(f"Skipping (exists): {statement[:50]}...")
                    elif err.errno == 1007: # Database exists
                        print("Database exists, continuing...")
                    elif err.errno == 1061: # Duplicate key name
                        print("Index exists, continuing...")
                    elif err.errno == 1060: # Duplicate column name
                        print("Column exists, continuing...")
                    else:
                        print(f"Error executing statement: {err}")
                        # Don't stop, try to continue
        
        conn.commit()
        conn.close()
        print("Script execution completed.")
        
    except Exception as e:
        print(f"Failed to run script: {e}")

if __name__ == "__main__":
    run_sql_script('scam_awareness_db.sql')
