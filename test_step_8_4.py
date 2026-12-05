
from database import get_db_connection
from main import process_batch


def test_batch_failure_and_retry():

    connection = None
    cursor = None
    test_id = None

    try:
        print("\nStarting Step 8.4 batch failure test...")

        connection = get_db_connection()
        cursor = connection.cursor()

        # Get an unused customer ID.
        cursor.execute(
            "SELECT MAX(customer_id) FROM customer"
        )

        max_id = cursor.fetchone()[0] or 0

        if max_id >= 9223372036854775806:
            raise ValueError("No available test customer IDs.")

        test_id = max_id + 1

        # Get an existing email to test email conflict handling.
        cursor.execute(
            "SELECT email FROM customer LIMIT 1"
        )

        existing = cursor.fetchone()

        if not existing:
            raise RuntimeError(
                "An existing customer is required for this test."
            )

        existing_email = existing[0]

        cursor.close()
        cursor = None

        # Two records with the same ID deliberately trigger
        # a duplicate primary-key error during batch insertion.
        batch = [
            {
                "row_number": 1,
                "customer_id": str(test_id),
                "first_name": "Rollback",
                "last_name": "First",
                "email": f"retry_first_{test_id}@example.com",
                "mobile": "9876543210",
                "address": "Temporary test record 1",
            },
            {
                "row_number": 2,
                "customer_id": str(test_id),
                "first_name": "Rollback",
                "last_name": "Second",
                "email": f"retry_second_{test_id}@example.com",
                "mobile": "9876543211",
                "address": "Temporary test record 2",
            },
            {
                "row_number": 3,
                "customer_id": str(test_id + 1),
                "first_name": "Email",
                "last_name": "Conflict",
                "email": existing_email,
                "mobile": "9876543212",
                "address": "Temporary conflict record",
            },
        ]

        print("Test batch prepared.")
        print("Expected batch primary-key conflict.")
        print("Expected individual retry for eligible records.")
        print("Expected one email-conflict rejection.")

        # Execute the actual application batch processor.
        counts, failures = process_batch(
            connection,
            batch,
        )

        print("\n========== STEP 8.4 RESULTS ==========")

        print("Inserted records :", counts["inserted"])
        print("Updated records  :", counts["updated"])
        print("Unchanged records:", counts["unchanged"])
        print("Failed records   :", len(failures))

        for failure in failures:
            print(
                "Failed customer:",
                failure["customer_id"],
                "-",
                failure["reason"],
            )

        # Verify that the first customer was recovered.
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT customer_id, email
            FROM customer
            WHERE customer_id = %s
            """,
            (test_id,),
        )

        recovered = cursor.fetchone()

        if (
            counts["inserted"] == 1
            and counts["updated"] == 1
            and len(failures) == 1
            and recovered is not None
            and recovered[1] == f"retry_second_{test_id}@example.com"
        ):
            print("\nPASS: Batch failure detected.")
            print("PASS: Individual retries successful.")
            print("PASS: Email conflict correctly rejected.")
            print("PASS: Operation counters are accurate.")

        else:
            raise RuntimeError(
                "Step 8.4 verification failed."
            )

    except Exception as error:

        if connection:
            connection.rollback()

        print("\nSTEP 8.4 TEST FAILED:", error)
        raise

    finally:

        # Remove temporary test customer.
        if connection and test_id is not None:

            cleanup_cursor = connection.cursor()

            cleanup_cursor.execute(
                "DELETE FROM customer WHERE customer_id = %s",
                (test_id,),
            )

            connection.commit()
            cleanup_cursor.close()

            print("\nTemporary test customer cleaned up.")

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

        print("MySQL connection closed.")


if __name__ == "__main__":
    test_batch_failure_and_retry()
