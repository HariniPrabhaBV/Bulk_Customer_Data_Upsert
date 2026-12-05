
import csv
from pathlib import Path

output_file = Path("data/customers_500k.csv")
output_file.parent.mkdir(parents=True, exist_ok=True)

total_records = 500_000

with output_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)

    writer.writerow([
        "customer_id",
        "first_name",
        "last_name",
        "email",
        "mobile",
        "address"
    ])

    for i in range(1, total_records + 1):
        writer.writerow([
            1000000 + i,
            f"First{i}",
            f"Last{i}",
            f"customer{i}@example.com",
            f"9{str(i).zfill(9)}",
            f"Address {i}"
        ])

print(f"Generated {total_records:,} customer records.")
print(f"File: {output_file}")
