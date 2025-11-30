CREATE TABLE IF NOT EXISTS dim_branch (
  branch_id SERIAL PRIMARY KEY,
  branch_name TEXT UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_part (
  part_id SERIAL PRIMARY KEY,
  part_number TEXT UNIQUE,
  part_name TEXT,
  category TEXT
);

CREATE TABLE IF NOT EXISTS dim_customer (
  customer_id SERIAL PRIMARY KEY,
  customer_name TEXT UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_date (
  date_id SERIAL PRIMARY KEY,
  full_date DATE UNIQUE,
  year INT,
  month INT,
  day INT
);

CREATE TABLE IF NOT EXISTS fact_sales (
  sale_id SERIAL PRIMARY KEY,
  date_id INT NOT NULL REFERENCES dim_date(date_id),
  part_id INT NOT NULL REFERENCES dim_part(part_id),
  branch_id INT NOT NULL REFERENCES dim_branch(branch_id),
  customer_id INT NOT NULL REFERENCES dim_customer(customer_id),
  qty INT NOT NULL DEFAULT 0,
  unit_price NUMERIC NOT NULL DEFAULT 0,
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(date_id, part_id, branch_id, customer_id)
);

CREATE TABLE IF NOT EXISTS fact_inventory (
  inventory_id SERIAL PRIMARY KEY,
  date_id INT NOT NULL REFERENCES dim_date(date_id),
  part_id INT NOT NULL REFERENCES dim_part(part_id),
  branch_id INT NOT NULL REFERENCES dim_branch(branch_id),
  stock_on_hand INT NOT NULL DEFAULT 0,
  min_stock INT NOT NULL DEFAULT 0,
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(date_id, part_id, branch_id)
);

-- INDEXES FOR PERFORMANCE

-- Fact table indexes
CREATE INDEX IF NOT EXISTS idx_fact_sales_date ON fact_sales(date_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_part ON fact_sales(part_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_branch ON fact_sales(branch_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_customer ON fact_sales(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_inventory_date ON fact_inventory(date_id);
CREATE INDEX IF NOT EXISTS idx_fact_inventory_part ON fact_inventory(part_id);
CREATE INDEX IF NOT EXISTS idx_fact_inventory_branch ON fact_inventory(branch_id);

-- Dimension table indexes
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month ON dim_date(year, month);
CREATE INDEX IF NOT EXISTS idx_dim_part_category ON dim_part(category);
