# import mysql.connector

# def get_db_connection():
#     return mysql.connector.connect(
#         host="localhost",
#         user="root",
#         password="tLPCZyFsaU6yLY5",
#         database="scam_awareness_db"
#     )

import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host="scam-awareness-db.c7m59sxjcgaw.us-east-1.rds.amazonaws.com",
        user="admin",
        password="tLPCZyFsaU6yLY5",
        database="scam_awareness_db",
        port=3306,
        ssl_ca="/certs/global-bundle.pem"  # Optional: only if you want SSL connection
    )
