
import csv
import logging
import time

from config import FAILED_FILE, LOG_FILE
from database import initialize, get_db_connection
from data_processor import process_customer_file, OUTPUT_FIELDS


# ============================================================
# LOGGING CONFIGURATION
# ============================================================

logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    encoding="utf-8",
)

logger = logging.getLogger(__name__)


# Customer fields used for comparison and updates.
FIELDS = (
    "first_name",
    "last_name",
    "email",
    "mobile",
    "address",
)


# ============================================================
# WRITE FAILED RECORDS TO CSV
# ============================================================

def append_failures(records, failed_file=None):
    """Append permanently failed records to the failure CSV."""

    if not records:
        return

    failed_file = failed_file or FAILED_FILE

    exists = (
        failed_file.exists()
        and failed_file.stat().st_size > 0
    )

    with open(
        failed_file,
        "a",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=OUTPUT_FIELDS,
            extrasaction="ignore",
        )

        if not exists:
            writer.writeheader()

        writer.writerows(records)

    logger.info(
        "%s failed records written to CSV.",
        len(records),
    )
# ============================================================
# PROCESS ONE CUSTOMER BATCH
# ============================================================

def process_batch(connection, batch):
    """
    Insert new customers and update changed customers.

    Features:
    1. Batch insert and update.
    2. Skip unchanged records.
    3. Transaction commit and rollback.
    4. Individual customer retry after batch failure.
    5. Failed record collection.
    6. Accurate operation counters.
    """

    counts = {
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
    }

    failures = []

    cursor = None

    # If an error occurs before validation completes,
    # retry the complete batch.
    retry_candidates = list(batch)

    try:

        if not batch:
            return counts, failures

        cursor = connection.cursor(dictionary=True)

        # ----------------------------------------------------
        # STEP 1: FETCH EXISTING CUSTOMERS
        # ----------------------------------------------------

        ids = [
            str(customer["customer_id"]).strip()
            for customer in batch
        ]

        placeholders = ",".join(
            ["%s"] * len(ids)
        )

        cursor.execute(
            f"""
            SELECT
                customer_id,
                first_name,
                last_name,
                email,
                mobile,
                address
            FROM customer
            WHERE customer_id IN ({placeholders})
            """,
            ids,
        )

        existing_by_id = {
            str(row["customer_id"]).strip(): row
            for row in cursor.fetchall()
        }

        # ----------------------------------------------------
        # STEP 2: CHECK EXISTING EMAIL OWNERSHIP
        # ----------------------------------------------------

        emails = [
            customer["email"]
            for customer in batch
        ]

        email_placeholders = ",".join(
            ["%s"] * len(emails)
        )

        cursor.execute(
            f"""
            SELECT customer_id, email
            FROM customer
            WHERE email IN ({email_placeholders})
            """,
            emails,
        )

        email_owners = {
            row["email"]: str(row["customer_id"]).strip()
            for row in cursor.fetchall()
        }

        # ----------------------------------------------------
        # STEP 3: PREPARE INSERTS AND UPDATES
        # ----------------------------------------------------

        inserts = []
        updates = []

        seen_emails = set()

        unchanged_count = 0

        eligible = []

        for customer in batch:

            customer_id = str(
    customer["customer_id"]
).strip()

            email = customer["email"]

            # Check duplicate emails inside this batch.
            if email in seen_emails:

                failures.append({
                    **customer,
                    "reason": (
                        "Email repeated for another "
                        "input customer"
                    ),
                })

                continue

            seen_emails.add(email)

            # Check whether email belongs to another ID.
            owner = email_owners.get(email)

            if owner is not None and owner != customer_id:

                failures.append({
                    **customer,
                    "reason": (
                        "Email already belongs to "
                        "another customer ID"
                    ),
                })

                continue

            eligible.append(customer)

            old = existing_by_id.get(customer_id)

            values = tuple(
                customer[field]
                for field in FIELDS
            )

            # New customer.
            if old is None:

                inserts.append((
                    customer_id,
                    *values,
                ))

            else:

                old_values = tuple(
                    old[field] or ""
                    for field in FIELDS
                )

                # Existing customer without changes.
                if values == old_values:

                    unchanged_count += 1

                else:

                    # Existing customer with changes.
                    updates.append((
                        *values,
                        customer_id,
                    ))

        # Only eligible records should be retried
        # if the database batch operation fails.
        retry_candidates = eligible

        # ----------------------------------------------------
        # STEP 4: BATCH INSERT
        # ----------------------------------------------------

        if inserts:

            cursor.executemany(
                """
                INSERT INTO customer
                (
                    customer_id,
                    first_name,
                    last_name,
                    email,
                    mobile,
                    address
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                inserts,
            )

        # ----------------------------------------------------
        # STEP 5: BATCH UPDATE
        # ----------------------------------------------------

        if updates:

            cursor.executemany(
                """
                UPDATE customer
                SET
                    first_name = %s,
                    last_name = %s,
                    email = %s,
                    mobile = %s,
                    address = %s
                WHERE customer_id = %s
                """,
                updates,
            )

        # ----------------------------------------------------
        # STEP 6: COMMIT TRANSACTION
        # ----------------------------------------------------

        connection.commit()

        # Update counters ONLY after successful commit.
        counts["inserted"] += len(inserts)

        counts["updated"] += len(updates)

        counts["unchanged"] += unchanged_count

        logger.info(
            "Batch committed successfully. "
            "Inserted: %s, Updated: %s, Unchanged: %s",
            len(inserts),
            len(updates),
            unchanged_count,
        )

    # ========================================================
    # BATCH FAILURE HANDLING
    # ========================================================

    except Exception as error:

        connection.rollback()

        logger.exception(
            "Batch processing failed. "
            "Transaction rolled back: %s",
            error,
        )

        print(
            "\nBatch processing failed."
            "\nTransaction rolled back."
            "\nStarting individual customer retries..."
        )

        # Close the original batch cursor before retries.
        if cursor:

            cursor.close()
            cursor = None

        # ----------------------------------------------------
        # STEP 7: RETRY CUSTOMERS INDIVIDUALLY
        # ----------------------------------------------------

        for customer in retry_candidates:

            retry_cursor = None

            try:

                customer_id = str(
    customer["customer_id"]
).strip()

                values = tuple(
                    customer[field]
                    for field in FIELDS
                )

                retry_cursor = connection.cursor(
                    dictionary=True
                )

                # Check existing customer.
                retry_cursor.execute(
                    """
                    SELECT
                        customer_id,
                        first_name,
                        last_name,
                        email,
                        mobile,
                        address
                    FROM customer
                    WHERE customer_id = %s
                    """,
                    (customer_id,),
                )

                old = retry_cursor.fetchone()

                # Check email ownership.
                retry_cursor.execute(
                    """
                    SELECT customer_id
                    FROM customer
                    WHERE email = %s
                    """,
                    (customer["email"],),
                )

                email_owner = retry_cursor.fetchone()

                if (
                    email_owner
                    and str(email_owner["customer_id"]).strip() != customer_id
             ):

                    raise ValueError(
                        "Email belongs to another customer ID"
                    )

                # ------------------------------------------------
                # UPDATE EXISTING CUSTOMER
                # ------------------------------------------------

                if old:

                    old_values = tuple(
                        old[field] or ""
                        for field in FIELDS
                    )

                    if values == old_values:

                        connection.commit()

                        counts["unchanged"] += 1

                    else:

                        retry_cursor.execute(
                            """
                            UPDATE customer
                            SET
                                first_name = %s,
                                last_name = %s,
                                email = %s,
                                mobile = %s,
                                address = %s
                            WHERE customer_id = %s
                            """,
                            (*values, customer_id),
                        )

                        connection.commit()

                        counts["updated"] += 1

                # ------------------------------------------------
                # INSERT NEW CUSTOMER
                # ------------------------------------------------

                else:

                    retry_cursor.execute(
                        """
                        INSERT INTO customer
                        (
                            customer_id,
                            first_name,
                            last_name,
                            email,
                            mobile,
                            address
                        )
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (customer_id, *values),
                    )

                    connection.commit()

                    counts["inserted"] += 1

                logger.info(
                    "Individual retry successful "
                    "for customer ID %s",
                    customer_id,
                )

            # ------------------------------------------------
            # INDIVIDUAL RECORD FAILURE
            # ------------------------------------------------

            except Exception as record_error:

                connection.rollback()

                failures.append({
                    **customer,
                    "reason": str(record_error),
                })

                logger.error(
                    "Customer %s failed during retry: %s",
                    customer.get("customer_id"),
                    record_error,
                )

            finally:

                if retry_cursor:

                    retry_cursor.close()

    finally:

        if cursor:

            cursor.close()

    return counts, failures


# ============================================================
# MAIN APPLICATION
# ============================================================

def main():

    start_time = time.perf_counter()

    connection = None

    stats = None

    total = {
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
    }

    all_failures = []

    try:

        print("\nStarting customer data processing...")

        logger.info(
            "Customer data processing started."
        )

        # ----------------------------------------------------
        # STEP 1: INITIALIZE DATABASE AND TABLE
        # ----------------------------------------------------

        print("\nInitializing database...")

        initialize()

        # ----------------------------------------------------
        # STEP 2: CONNECT TO MYSQL
        # ----------------------------------------------------

        connection = get_db_connection()

        print("\nMySQL connection successful!")

        logger.info(
            "MySQL database connection established."
        )

        # ----------------------------------------------------
        # STEP 3: PROCESS CUSTOMER FILE IN BATCHES
        # ----------------------------------------------------

        for batch, stats in process_customer_file():

            if not batch:
                continue

            print(
                f"\nProcessing batch: {len(batch)} records"
            )

            counts, failures = process_batch(
                connection,
                batch,
            )

            # Aggregate successfully committed operations.
            for key in total:

                total[key] += counts[key]

            all_failures.extend(failures)

        # ----------------------------------------------------
        # STEP 4: SAVE FAILED RECORDS
        # ----------------------------------------------------

        append_failures(all_failures)

        if stats is None:

            print("\nNo input records were processed.")

            return

        # ----------------------------------------------------
        # STEP 5: UPDATE FINAL STATISTICS
        # ----------------------------------------------------

        stats["inserted_records"] = total["inserted"]

        stats["updated_records"] = total["updated"]

        stats["unchanged_records"] = total["unchanged"]

        stats["failed_records"] += len(all_failures)

        elapsed = time.perf_counter() - start_time

        # ----------------------------------------------------
        # STEP 6: PRINT FINAL SUMMARY
        # ----------------------------------------------------

        print(
            "\n========== CUSTOMER UPSERT SUMMARY =========="
        )

        print(
            "Total input records       :",
            stats["total_records"],
        )

        print(
            "Duplicate records         :",
            stats["duplicate_records"],
        )

        print(
            "Valid records             :",
            stats["valid_records"],
        )

        print(
            "New records inserted      :",
            stats["inserted_records"],
        )

        print(
            "Existing records updated  :",
            stats["updated_records"],
        )

        print(
            "Unchanged records skipped :",
            stats["unchanged_records"],
        )

        print(
            "Invalid emails            :",
            stats["invalid_emails"],
        )

        print(
            "Invalid mobiles           :",
            stats["invalid_mobiles"],
        )

        print(
            "Failed records            :",
            stats["failed_records"],
        )

        print(
            f"Execution time            : {elapsed:.2f} seconds"
        )

        print(
            "============================================="
        )

        logger.info(
            "Processing completed successfully. "
            "Execution time: %.2f seconds",
            elapsed,
        )

    # ========================================================
    # APPLICATION LEVEL ERROR HANDLING
    # ========================================================

    except Exception as error:

        logger.exception(
            "Application failed: %s",
            error,
        )

        print(
            "\nApplication error:",
            error,
        )

    # ========================================================
    # CLOSE MYSQL CONNECTION
    # ========================================================

    finally:

        if connection and connection.is_connected():

            connection.close()

            print(
                "\nMySQL connection closed."
            )
def run_customer_upsert(
    input_file,
    invalid_file,
    failed_file,
):
    """
    Run the customer upsert process for an uploaded CSV.
    Returns the final statistics and report file paths.
    """

    start_time = time.perf_counter()
    connection = None
    stats = None

    total = {
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
    }

    all_failures = []

    try:
        logger.info("Streamlit customer processing started.")

        initialize()
        connection = get_db_connection()

        for batch, current_stats in process_customer_file(
            input_file=input_file,
            invalid_file=invalid_file,
            failed_file=failed_file,
        ):
            stats = current_stats

            if not batch:
                continue

            counts, failures = process_batch(
                connection,
                batch,
            )

            for key in total:
                total[key] += counts[key]

            all_failures.extend(failures)

        append_failures(
            all_failures,
            failed_file=failed_file,
        )

        if stats is None:
            raise ValueError("No customer records were processed.")

        stats["inserted_records"] = total["inserted"]
        stats["updated_records"] = total["updated"]
        stats["unchanged_records"] = total["unchanged"]
        stats["failed_records"] += len(all_failures)

        stats["execution_time"] = round(
            time.perf_counter() - start_time,
            2,
        )

        logger.info("Streamlit customer processing completed.")

        return {
            "stats": stats,
            "invalid_file": str(invalid_file),
            "failed_file": str(failed_file),
        }

    finally:
        if connection and connection.is_connected():
            connection.close()


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()
