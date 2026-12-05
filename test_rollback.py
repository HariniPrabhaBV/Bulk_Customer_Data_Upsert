
from database import get_db_connection
import mysql.connector


def test_transaction_rollback():

    connection = None
    cursor = None

    try:
        print("\nStarting transaction rollback test...")

        connection = get_db_connection()
        cursor = connection.cursor()

        # Find a temporary customer ID that is not in use.
        cursor.execute("SELECT MAX(customer_id) FROM customer")
        result = cursor.fetchone()

        max_id = result[0] or 0

        if max_id >= 9223372036854775807:
            raise ValueError("No available customer ID for this test.")

        test_id = max_id + 1

        email = f"rollback_test_{test_id}@example.com"

        # First insert: should succeed inside the transaction.
        cursor.execute(
            """
            INSERT INTO customer
            (customer_id, first_name, last_name, email, mobile, address)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                test_id,
                "Rollback",
                "Test",
                email,
                "9876543210",
                "Temporary test record",
            ),
        )

        print("First insert successful (not committed).")

        # Second insert: deliberately duplicate the primary key.
        try:
            cursor.execute(
                """
                INSERT INTO customer
                (customer_id, first_name, last_name, email, mobile, address)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    test_id,
                    "Duplicate",
                    "Test",
                    f"duplicate_{test_id}@example.com",
                    "9876543211",
                    "This insert should fail",
                ),
            )

            raise RuntimeError("Expected duplicate-key error did not occur.")

        except mysql.connector.IntegrityError as error:

            print("Expected database error triggered:")
            print(error)

            # Roll back the entire transaction.
            connection.rollback()

            print("Transaction rollback executed successfully.")

        # Verify that the first insert was also removed.
        cursor.execute(
            "SELECT customer_id FROM customer WHERE customer_id = %s",
            (test_id,),
        )

        result = cursor.fetchone()

        if result is None:
            print("\nPASS: No partial database changes remain.")
            print("PASS: Transaction rollback verified.")

        else:
            print("\nFAIL: Temporary record still exists.")
            raise RuntimeError("Rollback verification failed.")

    except Exception as error:

        if connection:
            connection.rollback()

        print("\nROLLBACK TEST FAILED:", error)
        raise

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

        print("\nMySQL connection closed.")


if __name__ == "__main__":
    test_transaction_rollback()
