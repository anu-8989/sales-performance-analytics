-- Relational Schema for Sales Performance Analytics (SQLite)
-- Enforce foreign key constraints on every connection: PRAGMA foreign_keys = ON;

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS sales_reps;

CREATE TABLE sales_reps (
    rep_id       TEXT PRIMARY KEY,
    rep_name     TEXT NOT NULL,
    region       TEXT NOT NULL CHECK (region IN ('North America', 'EMEA', 'APAC', 'LATAM')),
    hire_date    TEXT NOT NULL,
    annual_quota REAL NOT NULL CHECK (annual_quota > 0)
);

CREATE TABLE products (
    product_id   TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL CHECK (category IN ('Core Platform', 'Analytics Add-On', 'Professional Services', 'Enterprise Support')),
    unit_price   REAL NOT NULL CHECK (unit_price > 0)
);

CREATE TABLE customers (
    customer_id   TEXT PRIMARY KEY,
    company_name  TEXT NOT NULL,
    region        TEXT NOT NULL CHECK (region IN ('North America', 'EMEA', 'APAC', 'LATAM')),
    segment       TEXT NOT NULL CHECK (segment IN ('Enterprise', 'Mid-Market', 'SMB')),
    industry      TEXT NOT NULL,
    signup_date   TEXT NOT NULL,
    account_email TEXT NOT NULL
);

CREATE TABLE orders (
    order_id     TEXT PRIMARY KEY,
    customer_id  TEXT NOT NULL,
    product_id   TEXT NOT NULL,
    rep_id       TEXT NOT NULL,
    order_date   TEXT NOT NULL,
    close_date   TEXT NOT NULL,
    stage        TEXT NOT NULL CHECK (stage IN ('Closed Won', 'Closed Lost')),
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   REAL NOT NULL CHECK (unit_price > 0),
    discount_pct REAL NOT NULL CHECK (discount_pct >= 0 AND discount_pct <= 50),
    total_amount REAL NOT NULL CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    FOREIGN KEY (product_id)  REFERENCES products  (product_id),
    FOREIGN KEY (rep_id)      REFERENCES sales_reps (rep_id)
);

-- Indexes to optimize multi-table analytical joins, time-series aggregations, and filtering
CREATE INDEX idx_orders_customer_id ON orders (customer_id);
CREATE INDEX idx_orders_product_id  ON orders (product_id);
CREATE INDEX idx_orders_rep_id      ON orders (rep_id);
CREATE INDEX idx_orders_close_date  ON orders (close_date);
CREATE INDEX idx_orders_stage       ON orders (stage);
CREATE INDEX idx_customers_region_segment ON customers (region, segment);
