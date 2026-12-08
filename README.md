# Bulk Customer Data Upsert

## Project Overview

Bulk Customer Data Upsert is a Python-based application developed using Streamlit and MySQL to simplify and automate large-scale customer data management.

The application allows users to upload customer records through CSV files, validate and normalize the data, identify duplicate records, and efficiently insert new customers or update existing customer information in a MySQL database.

It uses configurable batch processing to handle large datasets efficiently, including testing with 500,000 customer records.

## Key Features

- CSV file upload and data preview
- Customer data normalization
- Email and mobile number validation
- Duplicate customer detection
- Bulk INSERT operations
- UPDATE existing customer records only when details change
- Skip unchanged customer records
- Configurable batch processing
- Invalid and failed record reports
- Processing statistics and execution time
- MySQL database integration
- Streamlit interactive dashboard

## Technologies Used

- Python
- Streamlit
- MySQL
- Pandas
- SQLite
- CSV

## Performance Testing

Successfully tested processing 500,000 customer records, including validation, duplicate detection, and unchanged-record handling.

**Test result:** 500,000 valid records processed with zero failures in 468.4 seconds for the unchanged-record scenario.
