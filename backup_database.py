
import csv
from pathlib import Path
from datetime import datetime

from database import get_db_connection

backup_folder = Path("backups")
backup_folder.mkdir(exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

backup_file = backup_folder / f"customer_backup_{timestamp}.csv"

connection = None
cursor = None

try:
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT customer_id, first_name, last_name,
               email, mobile, address,
               created_at, updated_at
        FROM customer
        ORDER BY customer_id
    """)

    with backup_file.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "customer_id",
            "first_name",
            "last_name",
            "email",
            "mobile",
            "address",
            "created_at",
            "updated_at"
        ])

        count = 0

        while True:
            rows = cursor.fetchmany(5000)

            if not rows:
                break

            writer.writerows(rows)
            count += len(rows)

    print("\nDATABASE BACKUP COMPLETED")
    print("Records backed up:", count)
    print("Backup location:", backup_file)

except Exception as error:
    print("Backup failed:", error)
    raise

finally:
    if cursor:
        cursor.close()

    if connection and connection.is_connected():
        connection.close()
