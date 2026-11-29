"""Create and open the SQLite database used by Hisab Kitab."""

import sqlite3
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DATABASE_FOLDER = PROJECT_FOLDER / "database"
DATABASE_FOLDER.mkdir(exist_ok=True)
DATABASE_FILE = DATABASE_FOLDER / "hisabkitab.db"

def get_connection():
    """Open the database and return rows that can be read by column name."""
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    return connection

def add_column_if_missing(connection, table_name, column_name, column_sql):
    """Add a column to an older database only when it does not have it yet."""
    existing_columns = connection.execute(
        f"PRAGMA table_info({table_name})"
    ).fetchall()
    column_names = {column["name"] for column in existing_columns}

    if column_name not in column_names:
        connection.execute(
            f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}"
        )

def create_tables():
    """Create new tables and add new columns to older local databases."""
    connection = get_connection()

    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                payment_method TEXT,
                currency TEXT NOT NULL DEFAULT 'INR',
                notes TEXT
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS incomes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                source TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'INR',
                date TEXT NOT NULL,
                notes TEXT
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id INTEGER PRIMARY KEY,
                currency TEXT NOT NULL DEFAULT 'INR'
            )
            """
        )
        old_database_columns = {
            "expenses": [
                ("user_id", "INTEGER"),
                ("currency", "TEXT NOT NULL DEFAULT 'INR'"),
            ],
            "incomes": [
                ("user_id", "INTEGER"),
                ("currency", "TEXT NOT NULL DEFAULT 'INR'"),
            ],
        }

        for table_name, columns in old_database_columns.items():
            for column_name, column_sql in columns:
                add_column_if_missing(
                    connection,
                    table_name,
                    column_name,
                    column_sql,
                )

        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_expenses_owner_date "
            "ON expenses (user_id, date)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_incomes_owner_date "
            "ON incomes (user_id, date)"
        )

        connection.commit()
    finally:
        connection.close()
