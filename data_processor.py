
import csv
import re
import sqlite3
from pathlib import Path

from config import (
    INPUT_FILE,
    INVALID_FILE,
    FAILED_FILE,
    BATCH_SIZE,
)


OUTPUT_FIELDS = [
    "row_number",
    "customer_id",
    "first_name",
    "last_name",
    "email",
    "mobile",
    "address",
    "reason",
]


def clean_value(value):
    """Remove leading and trailing whitespace."""
    return str(value or "").strip()


def normalize_customer(row):
    """Normalize customer fields before validation."""
    mobile = clean_value(row.get("mobile"))
    mobile = re.sub(r"[\s().-]", "", mobile)

    return {
        "customer_id": clean_value(row.get("customer_id")),
        "first_name": clean_value(row.get("first_name")).title(),
        "last_name": clean_value(row.get("last_name")).title(),
        "email": clean_value(row.get("email")).lower(),
        "mobile": mobile,
        "address": clean_value(row.get("address")),
    }


def validate_email(email):
    """Validate email format."""
    pattern = (
        r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
        r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
    )
    return bool(email and re.fullmatch(pattern, email))


def validate_mobile(mobile):
    """Validate mobile number."""
    if not re.fullmatch(r"\+?[0-9]+", mobile or ""):
        return False

    digits = mobile.lstrip("+")

    return (
        7 <= len(digits) <= 15
        and digits[0] != "0"
    )


def validate_customer_id(customer_id):
    """Validate alphanumeric customer IDs."""

    if not customer_id:
        return False

    customer_id = customer_id.strip()

    # Allow letters and numbers, but no spaces or special characters.
    return bool(re.fullmatch(r"[A-Za-z0-9]+", customer_id))


def write_rejected(writer, row_number, customer, reason):
    """Write rejected records into the appropriate CSV."""
    writer.writerow({
        "row_number": row_number,
        **customer,
        "reason": reason,
    })


def initialize_duplicate_tracker(db_path):
    """Track customer IDs already encountered in this CSV run."""
    connection = sqlite3.connect(":memory:")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS processed_customers (
            customer_id TEXT PRIMARY KEY
        )
    """)

    connection.execute("DELETE FROM processed_customers")
    connection.commit()

    return connection


def is_duplicate(tracker, customer_id):
    """Check whether a valid customer ID was already processed."""
    cursor = tracker.execute(
        """
        INSERT OR IGNORE INTO processed_customers (customer_id)
        VALUES (?)
        """,
        (customer_id,),
    )

    return cursor.rowcount == 0


def process_customer_file(
    input_file=None,
    invalid_file=None,
    failed_file=None,
):
    """
    Stream, normalize, validate and deduplicate customer records.
    Yield valid customer records in configurable batches.
    """

    input_file = Path(input_file or INPUT_FILE)
    invalid_file = Path(invalid_file or INVALID_FILE)
    failed_file = Path(failed_file or FAILED_FILE)

    invalid_file.parent.mkdir(parents=True, exist_ok=True)
    failed_file.parent.mkdir(parents=True, exist_ok=True)

    stats = {
        "total_records": 0,
        "duplicate_records": 0,
        "valid_records": 0,
        "invalid_emails": 0,
        "invalid_mobiles": 0,
        "failed_records": 0,
        "inserted_records": 0,
        "updated_records": 0,
        "unchanged_records": 0,
    }

    tracker_path = (
        invalid_file.parent / "duplicate_tracker.db"
    )

    tracker = initialize_duplicate_tracker(tracker_path)
    batch = []

    try:
        with open(
            input_file, "r", encoding="utf-8-sig", newline=""
        ) as source, open(
            invalid_file, "w", encoding="utf-8", newline=""
        ) as invalid_output, open(
            failed_file, "w", encoding="utf-8", newline=""
        ) as failed_output:

            reader = csv.DictReader(source)

# Normalize CSV column names to support different header formats.

            

            header_aliases = {
                "customer_id": "customer_id",
                "first_name": "first_name",
                "last_name": "last_name",
                "email": "email",
                "mobile": "mobile",
                "phone_1": "mobile",
                "phone1": "mobile",
                "phone": "mobile",
            }

            if reader.fieldnames:

                normalized_headers = []

                for header in reader.fieldnames:

                    normalized = header.strip().lstrip("\ufeff").lower()

                    normalized = re.sub(r"[\s\-]+", "_", normalized)

                    normalized = header_aliases.get(
                        normalized,
                        normalized
                    )

                    normalized_headers.append(normalized)

                reader.fieldnames = normalized_headers


            required = {
                "customer_id",
                "first_name",
                "last_name",
                "email",
                "mobile",
            }

            if not reader.fieldnames:
                raise ValueError(
                    "Input CSV is empty or has no header."
                )

            missing = required - set(reader.fieldnames)

            if missing:
                raise ValueError(
                    f"Missing CSV columns: {sorted(missing)}"
                )

            invalid_writer = csv.DictWriter(
                invalid_output,
                fieldnames=OUTPUT_FIELDS,
            )

            failed_writer = csv.DictWriter(
                failed_output,
                fieldnames=OUTPUT_FIELDS,
            )

            invalid_writer.writeheader()
            failed_writer.writeheader()

            for row_number, row in enumerate(reader, start=2):

                stats["total_records"] += 1
                customer = normalize_customer(row)

                if None in row:
                    stats["failed_records"] += 1

                    write_rejected(
                        failed_writer,
                        row_number,
                        customer,
                        "Malformed CSV row: extra columns",
                    )
                    continue

                if (
                    not validate_customer_id(
                        customer["customer_id"]
                    )
                    or not customer["first_name"]
                    or not customer["last_name"]
                ):
                    stats["failed_records"] += 1

                    write_rejected(
                        failed_writer,
                        row_number,
                        customer,
                        "Invalid customer ID or missing name",
                    )
                    continue

                reasons = []

                if not validate_email(customer["email"]):
                    stats["invalid_emails"] += 1
                    reasons.append("Invalid email")

                if not validate_mobile(customer["mobile"]):
                    stats["invalid_mobiles"] += 1
                    reasons.append("Invalid mobile")

                if reasons:
                    write_rejected(
                        invalid_writer,
                        row_number,
                        customer,
                        "; ".join(reasons),
                    )
                    continue

                if is_duplicate(
                    tracker,
                    customer["customer_id"],
                ):
                    stats["duplicate_records"] += 1
                    continue

                batch.append({
                    "row_number": row_number,
                    **customer,
                })

                stats["valid_records"] += 1

                if len(batch) >= BATCH_SIZE:
                    yield batch, stats
                    batch = []

            if batch:
                yield batch, stats

            if (
                stats["total_records"] == 0
                or stats["valid_records"] == 0
            ):
                yield [], stats

    finally:
        tracker.commit()
        tracker.close()