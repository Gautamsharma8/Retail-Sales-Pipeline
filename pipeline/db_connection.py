
import mysql.connector
import os

def get_connection():
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "Gautam"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "retail_sales"),
        port=int(os.getenv("DB_PORT", "3306"))
    )

    return connection


if __name__ == "__main__":
    try:
        conn = get_connection()
        print("MySQL connection successful!")
        conn.close()

    except mysql.connector.Error as error:
        print("Connection failed:", error)
