
import mysql.connector
from config import DB_CONFIG


def test_database_connection():
    connection = None

    try:
        connection = mysql.connector.connect(**DB_CONFIG)

        if connection.is_connected():
            print("MySQL connection successful!")

            cursor = connection.cursor()

            cursor.execute("SELECT DATABASE()")
            database = cursor.fetchone()

            print("Connected Database:", database[0])

            cursor.execute("SHOW TABLES")

            print("\nAvailable Tables:")

            for table in cursor.fetchall():
                print("-", table[0])

            cursor.close()

    except mysql.connector.Error as error:
        print("MySQL connection failed!")
        print("Error:", error)

    finally:
        if connection and connection.is_connected():
            connection.close()
            print("\nDatabase connection closed.")


if __name__ == "__main__":
    test_database_connection()
