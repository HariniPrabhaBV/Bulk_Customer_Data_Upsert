import re
import mysql.connector

from config import DB_CONFIG


def validate_database_name(database_name):
    """Validate the database identifier before using it in SQL."""

    if not re.fullmatch(r"[A-Za-z0-9_]+", database_name):
        raise ValueError("Invalid database name.")


def get_server_connection():
    """Connect to MySQL without selecting a database."""

    return mysql.connector.connect(
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        charset="utf8mb4"
    )


def initialize_database():
    """Create the database if it does not already exist."""

    database_name = DB_CONFIG["database"]
    validate_database_name(database_name)

    connection = None
    cursor = None

    try:
        connection = get_server_connection()
        cursor = connection.cursor()

        cursor.execute(
            f"""
            CREATE DATABASE IF NOT EXISTS `{database_name}`
            CHARACTER SET utf8mb4
            COLLATE utf8mb4_unicode_ci
            """
        )

        print(f"Database '{database_name}' is ready.")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


def get_db_connection():
    """Connect to the configured customer database."""

    return mysql.connector.connect(
        **DB_CONFIG,
        charset="utf8mb4",
        autocommit=False
    )


def initialize_table():
    """
    Create the customer table and migrate customer_id
    to VARCHAR(50) when an older BIGINT column exists.
    """

    connection = None
    cursor = None

    create_table_query = """
        CREATE TABLE IF NOT EXISTS customer (

            customer_id VARCHAR(50) NOT NULL,

            first_name VARCHAR(100) NOT NULL,

            last_name VARCHAR(100) NOT NULL,

            email VARCHAR(255) NOT NULL,

            mobile VARCHAR(20) NOT NULL,

            address VARCHAR(500) DEFAULT NULL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP,

            PRIMARY KEY (customer_id),

            UNIQUE KEY uq_customer_email (email),

            INDEX idx_customer_mobile (mobile)

        ) ENGINE=InnoDB
          DEFAULT CHARSET=utf8mb4
          COLLATE=utf8mb4_unicode_ci
    """

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Create table if it does not exist.
        cursor.execute(create_table_query)
        connection.commit()

        # Check the existing customer_id column type.
        cursor.execute("DESCRIBE customer")

        columns = cursor.fetchall()

        customer_id_column = next(
            (
                column
                for column in columns
                if column["Field"] == "customer_id"
            ),
            None
        )

        if customer_id_column is None:
            raise RuntimeError(
                "customer_id column was not found."
            )

        current_type = customer_id_column["Type"].lower()

        # Migrate older BIGINT customer IDs to VARCHAR(50).
        if current_type != "varchar(50)":

            cursor.execute(
                """
                ALTER TABLE customer
                MODIFY COLUMN customer_id VARCHAR(50) NOT NULL
                """
            )

            connection.commit()

            print(
                "Customer ID column successfully migrated "
                "to VARCHAR(50)."
            )

        else:
            print("Customer ID column is already VARCHAR(50).")

        print("Customer table is ready.")

    except Exception:
        if connection:
            connection.rollback()
        raise

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


def initialize():
    """Initialize the database and customer table."""

    print("Starting database initialization...")

    initialize_database()
    initialize_table()

    print("Database initialization completed successfully!")


if __name__ == "__main__":
    initialize()
