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


class BasketRepository:
    def __init__(self, db_manager):
        # Receive a DatabaseManager instance instead of creating one here
        self.db = db_manager

    #BULK LOAD: Insert cleaned DataFrame into all 4 tables in FK order
  
    def load_cleaned_dataframe(self, clean_df, reset_first=True):
        """Insert cleaned records into members, items, transactions, and basket_items."""
        if reset_first:
            self.db.reset_database()

        # Step 1: Insert unique members (parent table)
        unique_members = clean_df["member_id"].unique().tolist()
        member_rows = [(int(m),) for m in unique_members]
        self.db.execute_many(
            "INSERT OR IGNORE INTO members (member_id) VALUES (?);",
            member_rows
        )

        # Step 2: Insert unique items (parent table)
        unique_items = clean_df["item_name"].unique().tolist()
        item_rows = [(name,) for name in unique_items]
        self.db.execute_many(
            "INSERT OR IGNORE INTO items (item_name) VALUES (?);",
            item_rows
        )

        # Fetch generated item_ids so we can link basket_items using integer IDs
        stored_items = self.db.fetch_all("SELECT item_id, item_name FROM items;")
        item_id_map = {row["item_name"]: row["item_id"] for row in stored_items}

        # Step 3: Insert unique transactions (child of members)
        tx_df = clean_df[["transaction_id", "member_id", "transaction_date"]].drop_duplicates()
        tx_rows = list(zip(
            tx_df["transaction_id"].tolist(),
            tx_df["member_id"].tolist(),
            tx_df["transaction_date"].tolist()
        ))
        self.db.execute_many(
            """
            INSERT OR IGNORE INTO transactions (transaction_id, member_id, transaction_date)
            VALUES (?, ?, ?);
            """,
            tx_rows
        )

        # Step 4: Insert basket_items (child of transactions and items)
        mapped_item_ids = [item_id_map[name] for name in clean_df["item_name"]]
        basket_rows = list(zip(
            clean_df["transaction_id"].tolist(),
            mapped_item_ids,
            clean_df["quantity"].tolist()
        ))
        self.db.execute_many(
            """
            INSERT INTO basket_items (transaction_id, item_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(transaction_id, item_id)
            DO UPDATE SET quantity = quantity + excluded.quantity;
            """,
            basket_rows
        )

        return {
            "members_loaded": len(member_rows),
            "items_loaded": len(item_rows),
            "transactions_loaded": len(tx_rows),
            "basket_items_loaded": len(basket_rows)
        }

   
    # CREATE (Manual CRUD): Add a single purchase record
  
    def add_basket_item(self, member_id, transaction_date, item_name, quantity=1):
        """Add an item to a member's basket on a given date (YYYY-MM-DD)."""
        member_id = int(member_id)
        quantity = int(quantity)
        clean_item = item_name.strip().lower()
        clean_date = transaction_date.strip()

        if member_id <= 0:
            raise ValueError("Member ID must be a positive integer.")
        if quantity <= 0:
            raise ValueError("Quantity must be at least 1.")
        if not clean_item:
            raise ValueError("Item name cannot be empty.")

        transaction_id = f"{member_id}_{clean_date}"

        # Run all 4 steps inside one connection so everything commits or rolls back together
        conn = self.db.get_connection()
        try:
            cursor = conn.cursor()

            cursor.execute(
                "INSERT OR IGNORE INTO members (member_id) VALUES (?);",
                (member_id,)
            )
            cursor.execute(
                "INSERT OR IGNORE INTO items (item_name) VALUES (?);",
                (clean_item,)
            )
            cursor.execute(
                "SELECT item_id FROM items WHERE item_name = ?;",
                (clean_item,)
            )
            item_id = cursor.fetchone()["item_id"]

            cursor.execute(
                """
                INSERT OR IGNORE INTO transactions (transaction_id, member_id, transaction_date)
                VALUES (?, ?, ?);
                """,
                (transaction_id, member_id, clean_date)
            )
            cursor.execute(
                """
                INSERT INTO basket_items (transaction_id, item_id, quantity)
                VALUES (?, ?, ?)
                ON CONFLICT(transaction_id, item_id)
                DO UPDATE SET quantity = quantity + excluded.quantity;
                """,
                (transaction_id, item_id, quantity)
            )

            conn.commit()
            return transaction_id
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # 3. READ & SEARCH: Retrieve and filter by member, item, date, range, or size
   
    def search_records(
        self,
        member_id=None,
        item_name=None,
        exact_date=None,
        start_date=None,
        end_date=None,
        min_basket_size=None,
        max_basket_size=None,
        limit=500
    ):
        """Flexible parameterised SQL search across all 4 tables."""
        query = """
            SELECT
                t.transaction_id,
                t.member_id,
                t.transaction_date,
                i.item_name,
                bi.quantity,
                bs.unique_items_in_basket AS basket_size
            FROM transactions t
            JOIN basket_items bi ON t.transaction_id = bi.transaction_id
            JOIN items i ON bi.item_id = i.item_id
            JOIN vw_basket_summary bs ON t.transaction_id = bs.transaction_id
        """

        conditions = []
        params = []

        if member_id is not None:
            conditions.append("t.member_id = ?")
            params.append(int(member_id))

        if item_name:
            conditions.append("i.item_name LIKE ?")
            params.append(f"%{item_name.strip().lower()}%")

        if exact_date:
            conditions.append("t.transaction_date = ?")
            params.append(exact_date.strip())

        if start_date and end_date:
            conditions.append("t.transaction_date BETWEEN ? AND ?")
            params.extend([start_date.strip(), end_date.strip()])
        elif start_date:
            conditions.append("t.transaction_date >= ?")
            params.append(start_date.strip())
        elif end_date:
            conditions.append("t.transaction_date <= ?")
            params.append(end_date.strip())

        if min_basket_size is not None:
            conditions.append("bs.unique_items_in_basket >= ?")
            params.append(int(min_basket_size))

        if max_basket_size is not None:
            conditions.append("bs.unique_items_in_basket <= ?")
            params.append(int(max_basket_size))

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY t.transaction_date ASC, t.member_id ASC, i.item_name ASC"

        if limit is not None:
            query += " LIMIT ?"
            params.append(int(limit))

        return self.db.fetch_all(query, tuple(params))

    # UPDATE (Manual CRUD): Modify item quantity or rename a product

    def update_item_quantity(self, transaction_id, item_name, new_quantity):
        """Change the quantity of an item inside a specific basket."""
        new_quantity = int(new_quantity)
        if new_quantity <= 0:
            raise ValueError("Quantity must be greater than 0.")

        query = """
            UPDATE basket_items
            SET quantity = ?
            WHERE transaction_id = ?
              AND item_id = (SELECT item_id FROM items WHERE item_name = ?);
        """
        rows_changed = self.db.execute_write(
            query, (new_quantity, transaction_id.strip(), item_name.strip().lower())
        )
        return rows_changed > 0

    def rename_item(self, old_name, new_name):
        """Rename an item once in the items table (updates all baskets via 3NF)."""
        clean_old = old_name.strip().lower()
        clean_new = new_name.strip().lower()
        if not clean_new:
            raise ValueError("New item name cannot be empty.")

        rows_changed = self.db.execute_write(
            "UPDATE items SET item_name = ? WHERE item_name = ?;",
            (clean_new, clean_old)
        )
        return rows_changed > 0

  
    # DELETE (Manual CRUD): Delete one item or an entire basket

    def delete_basket_item(self, transaction_id, item_name):
        """Remove one item from a basket; remove the basket if it becomes empty."""
        tx_id = transaction_id.strip()
        clean_item = item_name.strip().lower()

        rows_deleted = self.db.execute_write(
            """
            DELETE FROM basket_items
            WHERE transaction_id = ?
              AND item_id = (SELECT item_id FROM items WHERE item_name = ?);
            """,
            (tx_id, clean_item)
        )

        # Clean up the parent transaction if no items remain inside it
        if rows_deleted > 0:
            remaining = self.db.fetch_one(
                "SELECT COUNT(*) AS cnt FROM basket_items WHERE transaction_id = ?;",
                (tx_id,)
            )
            if remaining["cnt"] == 0:
                self.db.execute_write(
                    "DELETE FROM transactions WHERE transaction_id = ?;",
                    (tx_id,)
                )

        return rows_deleted > 0

    def delete_transaction(self, transaction_id):
        """Delete an entire basket (ON DELETE CASCADE auto-deletes its basket_items)."""
        rows_deleted = self.db.execute_write(
            "DELETE FROM transactions WHERE transaction_id = ?;",
            (transaction_id.strip(),)
        )
        return rows_deleted > 0

    
    # SUMMARY QUERIES: Core database KPIs & data feed for DSA/Analytics
    def get_overall_summary(self):
        """Return total records, units, unique members, unique items, and baskets."""
        query = """
            SELECT
                (SELECT COUNT(*) FROM basket_items)                 AS total_records,
                (SELECT COALESCE(SUM(quantity), 0) FROM basket_items) AS total_units,
                (SELECT COUNT(*) FROM members)                      AS unique_members,
                (SELECT COUNT(*) FROM items)                        AS unique_items,
                (SELECT COUNT(*) FROM transactions)                 AS total_baskets;
        """
        return self.db.fetch_one(query)

    def get_item_frequencies(self, limit=10, least_popular=False):
        """Return the most or least frequently purchased items."""
        direction = "ASC" if least_popular else "DESC"
        query = f"""
            SELECT
                i.item_name,
                COUNT(bi.transaction_id) AS basket_count,
                SUM(bi.quantity)         AS total_units
            FROM items i
            JOIN basket_items bi ON i.item_id = bi.item_id
            GROUP BY i.item_id, i.item_name
            ORDER BY total_units {direction}, i.item_name ASC
            LIMIT ?;
        """
        return self.db.fetch_all(query, (int(limit),))

    def get_top_members(self, limit=10):
        """Return the most active members using our SQL analytical view."""
        query = """
            SELECT
                member_id,
                total_baskets,
                total_purchases,
                unique_items_bought,
                favourite_item
            FROM vw_member_summary
            ORDER BY total_baskets DESC, total_purchases DESC
            LIMIT ?;
        """
        return self.db.fetch_all(query, (int(limit),))

    def get_monthly_activity(self):
        """Count baskets and total units grouped by YYYY-MM."""
        query = """
            SELECT
                substr(t.transaction_date, 1, 7) AS year_month,
                COUNT(DISTINCT t.transaction_id) AS total_baskets,
                SUM(bi.quantity)                 AS total_units
            FROM transactions t
            JOIN basket_items bi ON t.transaction_id = bi.transaction_id
            GROUP BY year_month
            ORDER BY year_month ASC;
        """
        return self.db.fetch_all(query)

    def get_all_baskets_as_lists(self):
        """Fetch unique items per basket (ready to feed into our DSA Graph next)."""
        rows = self.db.fetch_all(
            """
            SELECT bi.transaction_id, i.item_name
            FROM basket_items bi
            JOIN items i ON bi.item_id = i.item_id
            ORDER BY bi.transaction_id;
            """
        )
        baskets = {}
        for row in rows:
            tx_id = row["transaction_id"]
            if tx_id not in baskets:
                baskets[tx_id] = []
            baskets[tx_id].append(row["item_name"])
        return list(baskets.values())