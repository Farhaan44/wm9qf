import os
import sqlite3


class DatabaseManager:
    def __init__(self, db_path="data/basket_analytics.db", schema_path="schema.sql"):
        self.db_path = db_path
        self.schema_path = schema_path

        # Automatically create the 'data/' folder if it does not exist yet
        folder = os.path.dirname(self.db_path)
        if folder:
            os.makedirs(folder, exist_ok=True)

    def get_connection(self):
        """Open a SQLite connection with Foreign Keys enabled and named columns."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def initialise_database(self):
        """Read schema.sql and create all tables, indexes, and views."""
        if not os.path.exists(self.schema_path):
            raise FileNotFoundError(f"Schema file not found: {self.schema_path}")

        with open(self.schema_path, "r", encoding="utf-8") as file:
            schema_sql = file.read()

        conn = self.get_connection()
        try:
            conn.executescript(schema_sql)
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def reset_database(self):
        """Clear all tables in child-to-parent order before reloading a CSV."""
        conn = self.get_connection()
        try:
            conn.execute("DELETE FROM basket_items;")
            conn.execute("DELETE FROM transactions;")
            conn.execute("DELETE FROM items;")
            conn.execute("DELETE FROM members;")
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def fetch_all(self, query, params=()):
        """Run a SELECT query and return a list of dictionaries."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def fetch_one(self, query, params=()):
        """Run a SELECT query and return one dictionary (or None if not found)."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(query, params)
            row = cursor.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def execute_write(self, query, params=()):
        """Run one INSERT, UPDATE, or DELETE safely and return affected row count."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def execute_many(self, query, params_list):
        """Bulk-insert many rows inside a single fast transaction."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.executemany(query, params_list)
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()