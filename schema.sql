-- Supermarket basket data schema

PRAGMA foreign_keys = ON;

-- 1. MEMBERS: Unique registered supermarket customers
CREATE TABLE IF NOT EXISTS members (
    member_id INTEGER PRIMARY KEY CHECK (member_id > 0)
);

-- 2. ITEMS: Unique standardised product catalogue
CREATE TABLE IF NOT EXISTS items (
    item_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL UNIQUE CHECK (length(trim(item_name)) > 0)
);

-- 3. TRANSACTIONS: Shopping baskets (1 basket = 1 member on 1 date)
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id   TEXT PRIMARY KEY,
    member_id        INTEGER NOT NULL,
    transaction_date TEXT NOT NULL
        CHECK (transaction_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    FOREIGN KEY (member_id)
        REFERENCES members(member_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);

-- 4. BASKET_ITEMS: Junction table linking baskets to items + quantity
CREATE TABLE IF NOT EXISTS basket_items (
    transaction_id TEXT NOT NULL,
    item_id        INTEGER NOT NULL,
    quantity       INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    PRIMARY KEY (transaction_id, item_id),
    FOREIGN KEY (transaction_id)
        REFERENCES transactions(transaction_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    FOREIGN KEY (item_id)
        REFERENCES items(item_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);

-- INDEXES: Optimise member, date / date-range, and item searches


CREATE INDEX IF NOT EXISTS idx_transactions_member
    ON transactions(member_id);

CREATE INDEX IF NOT EXISTS idx_transactions_date
    ON transactions(transaction_date);

CREATE INDEX IF NOT EXISTS idx_basket_items_item
    ON basket_items(item_id);


-- ANALYTICAL VIEWS: Dynamic summaries without duplicating data (preserves 3NF)

-- View 1: Basket size & total units per shopping trip
CREATE VIEW IF NOT EXISTS vw_basket_summary AS
SELECT
    t.transaction_id,
    t.member_id,
    t.transaction_date,
    COUNT(bi.item_id)              AS unique_items_in_basket,
    COALESCE(SUM(bi.quantity), 0)  AS total_units_in_basket
FROM transactions t
LEFT JOIN basket_items bi ON t.transaction_id = bi.transaction_id
GROUP BY t.transaction_id, t.member_id, t.transaction_date;

-- View 2: Member activity & dynamically calculated favourite item
CREATE VIEW IF NOT EXISTS vw_member_summary AS
WITH ranked_items AS (
    SELECT
        t.member_id,
        i.item_name,
        ROW_NUMBER() OVER (
            PARTITION BY t.member_id
            ORDER BY SUM(bi.quantity) DESC, i.item_name ASC
        ) AS item_rank
    FROM transactions t
    JOIN basket_items bi ON t.transaction_id = bi.transaction_id
    JOIN items i ON bi.item_id = i.item_id
    GROUP BY t.member_id, i.item_id
)
SELECT
    m.member_id,
    COUNT(DISTINCT t.transaction_id) AS total_baskets,
    COALESCE(SUM(bi.quantity), 0)    AS total_purchases,
    COUNT(DISTINCT bi.item_id)       AS unique_items_bought,
    ri.item_name                     AS favourite_item
FROM members m
LEFT JOIN transactions t  ON m.member_id = t.member_id
LEFT JOIN basket_items bi ON t.transaction_id = bi.transaction_id
LEFT JOIN ranked_items ri ON m.member_id = ri.member_id AND ri.item_rank = 1
GROUP BY m.member_id, ri.item_name;