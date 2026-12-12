
import mysql.connector

def get_connection():
    connection = mysql.connector.connect(
        host="localhost",
        user="Gautam",
        password="Gautam123",
        database="retail_sales",
        port=3306
    )

    return connection


if __name__ == "__main__":
    try:
        conn = get_connection()
        print("MySQL connection successful!")
        conn.close()

    except mysql.connector.Error as error:
        print("Connection failed:", error)
