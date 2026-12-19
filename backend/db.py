import os
import mysql.connector
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).resolve().parent / ".env")


def get_db_connection():
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME")
    )

    return connection


# Test database connectivity
if __name__ == "__main__":
    connection = get_db_connection()

    try:
        if connection.is_connected():
            print("MySQL connection successful!")

            cursor = connection.cursor()

            try:
                cursor.execute("SELECT DATABASE()")
                print("Connected database:", cursor.fetchone()[0])

                cursor.execute("SELECT COUNT(*) FROM equipment")
                print("Total equipment records:", cursor.fetchone()[0])

            finally:
                cursor.close()

    finally:
        connection.close()