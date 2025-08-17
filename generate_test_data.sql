-- PostgreSQL Test Data Generator for Table Partitioning ML
-- This script creates sample tables with different data patterns for testing

-- Create test database and schema
CREATE DATABASE IF NOT EXISTS partition_test;
\c partition_test;

-- Create extension for generating random data
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ==================================================
-- 1. SALES TABLE - Temporal partitioning candidate
-- ==================================================
DROP TABLE IF EXISTS sales CASCADE;

CREATE TABLE sales (
    id SERIAL PRIMARY KEY,
    sale_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    customer_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL CHECK (unit_price > 0),
    total_amount DECIMAL(12,2) GENERATED ALWAYS AS (quantity * unit_price) STORED,
    sales_rep_id INTEGER,
    store_location VARCHAR(50),
    payment_method VARCHAR(20),
    discount_percent DECIMAL(5,2) DEFAULT 0.00,
    notes TEXT
);

-- Generate 1 million sales records over 3 years
INSERT INTO sales (
    sale_date, 
    customer_id, 
    product_id, 
    quantity, 
    unit_price, 
    sales_rep_id,
    store_location,
    payment_method,
    discount_percent
)
SELECT 
    -- Dates distributed over 3 years with seasonal patterns
    CASE 
        WHEN random() < 0.4 THEN '2022-01-01'::date + (random() * 365)::int
        WHEN random() < 0.7 THEN '2023-01-01'::date + (random() * 365)::int
        ELSE '2024-01-01'::date + (random() * 365)::int
    END as sale_date,
    
    -- Customer IDs (1-50000)
    (random() * 49999 + 1)::int as customer_id,
    
    -- Product IDs with some concentration on popular products
    CASE 
        WHEN random() < 0.3 THEN (random() * 99 + 1)::int  -- Popular products (1-100)
        WHEN random() < 0.7 THEN (random() * 499 + 101)::int  -- Medium products (101-600)
        ELSE (random() * 4999 + 601)::int  -- Rare products (601-5600)
    END as product_id,
    
    -- Quantity with realistic distribution
    CASE 
        WHEN random() < 0.6 THEN (random() * 5 + 1)::int  -- 1-5 items (60%)
        WHEN random() < 0.9 THEN (random() * 20 + 6)::int  -- 6-25 items (30%)
        ELSE (random() * 100 + 26)::int  -- 26-125 items (10%)
    END as quantity,
    
    -- Unit price with realistic distribution
    CASE 
        WHEN random() < 0.4 THEN (random() * 49.99 + 0.01)::decimal(10,2)  -- $0.01-$50
        WHEN random() < 0.8 THEN (random() * 199.99 + 50.01)::decimal(10,2)  -- $50-$250
        ELSE (random() * 999.99 + 250.01)::decimal(10,2)  -- $250-$1250
    END as unit_price,
    
    -- Sales rep (1-200)
    (random() * 199 + 1)::int as sales_rep_id,
    
    -- Store locations
    (ARRAY['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix', 
           'Philadelphia', 'San Antonio', 'San Diego', 'Dallas', 'San Jose',
           'Austin', 'Jacksonville', 'Fort Worth', 'Columbus', 'Charlotte'])[
        (random() * 14 + 1)::int
    ] as store_location,
    
    -- Payment methods
    (ARRAY['Credit Card', 'Debit Card', 'Cash', 'PayPal', 'Apple Pay', 'Google Pay'])[
        (random() * 5 + 1)::int
    ] as payment_method,
    
    -- Discount percentage
    CASE 
        WHEN random() < 0.7 THEN 0.00  -- No discount (70%)
        WHEN random() < 0.9 THEN (random() * 10)::decimal(5,2)  -- 0-10% discount
        ELSE (random() * 25 + 10)::decimal(5,2)  -- 10-35% discount
    END as discount_percent
    
FROM generate_series(1, 1000000);

-- ==================================================
-- 2. USER_ACTIVITY - Numeric range partitioning candidate
-- ==================================================
DROP TABLE IF EXISTS user_activity CASCADE;

CREATE TABLE user_activity (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    activity_score INTEGER NOT NULL, -- Main partitioning candidate
    session_duration_minutes INTEGER,
    pages_viewed INTEGER,
    actions_performed INTEGER,
    device_type VARCHAR(20),
    browser VARCHAR(50),
    ip_address INET,
    country_code CHAR(2),
    created_at TIMESTAMP DEFAULT NOW(),
    last_updated TIMESTAMP DEFAULT NOW()
);

-- Generate 2 million user activity records with score-based distribution
INSERT INTO user_activity (
    user_id,
    activity_score,
    session_duration_minutes,
    pages_viewed,
    actions_performed,
    device_type,
    browser,
    ip_address,
    country_code
)
SELECT 
    -- User IDs
    (random() * 99999 + 1)::int as user_id,
    
    -- Activity score with clusters (main partitioning column)
    CASE 
        WHEN random() < 0.2 THEN (random() * 100)::int  -- Low activity (0-99)
        WHEN random() < 0.6 THEN (random() * 400 + 100)::int  -- Medium activity (100-499)
        WHEN random() < 0.9 THEN (random() * 400 + 500)::int  -- High activity (500-899)
        ELSE (random() * 100 + 900)::int  -- Super users (900-999)
    END as activity_score,
    
    -- Session duration correlated with activity score
    GREATEST(1, (random() * 180 + 
        CASE 
            WHEN random() < 0.2 THEN 5    -- Low activity users
            WHEN random() < 0.6 THEN 30   -- Medium activity users
            WHEN random() < 0.9 THEN 60   -- High activity users
            ELSE 120                      -- Super users
        END)::int) as session_duration_minutes,
    
    -- Pages viewed
    GREATEST(1, (random() * 50 + 1)::int) as pages_viewed,
    
    -- Actions performed
    (random() * 100)::int as actions_performed,
    
    -- Device type
    (ARRAY['Desktop', 'Mobile', 'Tablet', 'Smart TV', 'Gaming Console'])[
        (random() * 4 + 1)::int
    ] as device_type,
    
    -- Browser
    (ARRAY['Chrome', 'Firefox', 'Safari', 'Edge', 'Opera', 'Internet Explorer'])[
        (random() * 5 + 1)::int
    ] as browser,
    
    -- IP address (simplified)
    ('192.168.' || (random() * 255)::int || '.' || (random() * 255)::int)::inet as ip_address,
    
    -- Country codes
    (ARRAY['US', 'CA', 'GB', 'DE', 'FR', 'IT', 'ES', 'JP', 'KR', 'AU', 'BR', 'IN'])[
        (random() * 11 + 1)::int
    ] as country_code
    
FROM generate_series(1, 2000000);

-- ==================================================
-- 3. PRODUCTS - List partitioning candidate
-- ==================================================
DROP TABLE IF EXISTS products CASCADE;

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    category VARCHAR(50) NOT NULL, -- Main partitioning candidate
    subcategory VARCHAR(50),
    brand VARCHAR(100),
    price DECIMAL(10,2) NOT NULL,
    cost DECIMAL(10,2) NOT NULL,
    weight_kg DECIMAL(8,3),
    dimensions_cm VARCHAR(20),
    color VARCHAR(30),
    material VARCHAR(50),
    supplier_id INTEGER,
    stock_quantity INTEGER DEFAULT 0,
    min_stock_level INTEGER DEFAULT 10,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Generate products with category-based distribution
INSERT INTO products (
    name,
    category,
    subcategory,
    brand,
    price,
    cost,
    weight_kg,
    color,
    material,
    supplier_id,
    stock_quantity
)
SELECT 
    -- Product names
    'Product_' || s::text || '_' || 
    (ARRAY['Pro', 'Max', 'Ultra', 'Basic', 'Premium', 'Standard', 'Lite', 'Plus'])[
        (random() * 7 + 1)::int
    ] as name,
    
    -- Categories with realistic distribution
    CASE 
        WHEN random() < 0.25 THEN 'Electronics'
        WHEN random() < 0.45 THEN 'Clothing'
        WHEN random() < 0.60 THEN 'Home & Garden'
        WHEN random() < 0.75 THEN 'Sports & Outdoors'
        WHEN random() < 0.85 THEN 'Books & Media'
        WHEN random() < 0.92 THEN 'Health & Beauty'
        WHEN random() < 0.96 THEN 'Automotive'
        ELSE 'Toys & Games'
    END as category,
    
    -- Subcategories (simplified)
    (ARRAY['Type A', 'Type B', 'Type C', 'Type D', 'Type E'])[
        (random() * 4 + 1)::int
    ] as subcategory,
    
    -- Brands
    'Brand_' || (random() * 99 + 1)::int as brand,
    
    -- Price with category-based ranges
    CASE 
        WHEN random() < 0.25 THEN (random() * 999.99 + 50.00)::decimal(10,2)   -- Electronics
        WHEN random() < 0.45 THEN (random() * 199.99 + 10.00)::decimal(10,2)   -- Clothing
        WHEN random() < 0.60 THEN (random() * 299.99 + 15.00)::decimal(10,2)   -- Home & Garden
        WHEN random() < 0.75 THEN (random() * 399.99 + 20.00)::decimal(10,2)   -- Sports
        WHEN random() < 0.85 THEN (random() * 49.99 + 5.00)::decimal(10,2)     -- Books
        WHEN random() < 0.92 THEN (random() * 99.99 + 5.00)::decimal(10,2)     -- Health & Beauty
        WHEN random() < 0.96 THEN (random() * 799.99 + 25.00)::decimal(10,2)   -- Automotive
        ELSE (random() * 149.99 + 5.00)::decimal(10,2)                         -- Toys
    END as price,
    
    -- Cost (typically 60-80% of price)
    (price * (0.6 + random() * 0.2))::decimal(10,2) as cost,
    
    -- Weight
    (random() * 10 + 0.1)::decimal(8,3) as weight_kg,
    
    -- Color
    (ARRAY['Black', 'White', 'Red', 'Blue', 'Green', 'Yellow', 'Purple', 'Orange', 'Gray', 'Brown'])[
        (random() * 9 + 1)::int
    ] as color,
    
    -- Material
    (ARRAY['Plastic', 'Metal', 'Wood', 'Glass', 'Fabric', 'Leather', 'Rubber', 'Ceramic'])[
        (random() * 7 + 1)::int
    ] as material,
    
    -- Supplier ID
    (random() * 499 + 1)::int as supplier_id,
    
    -- Stock quantity
    (random() * 1000)::int as stock_quantity
    
FROM generate_series(1, 500000) s;

-- ==================================================
-- 4. LOG_EVENTS - Large table for hash partitioning
-- ==================================================
DROP TABLE IF EXISTS log_events CASCADE;

CREATE TABLE log_events (
    id BIGSERIAL PRIMARY KEY,
    event_id UUID DEFAULT uuid_generate_v4(),
    user_id INTEGER,
    event_type VARCHAR(50) NOT NULL,
    event_data JSONB,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    processed BOOLEAN DEFAULT false,
    severity_level INTEGER CHECK (severity_level BETWEEN 1 AND 5)
);

-- Generate 5 million log events
INSERT INTO log_events (
    user_id,
    event_type,
    event_data,
    ip_address,
    user_agent,
    processed,
    severity_level
)
SELECT 
    -- User ID (nullable for anonymous events)
    CASE WHEN random() < 0.8 THEN (random() * 99999 + 1)::int ELSE NULL END as user_id,
    
    -- Event types
    (ARRAY['login', 'logout', 'page_view', 'purchase', 'search', 'click', 'error', 'api_call'])[
        (random() * 7 + 1)::int
    ] as event_type,
    
    -- Event data as JSON
    jsonb_build_object(
        'session_id', uuid_generate_v4()::text,
        'page', '/page/' || (random() * 999 + 1)::int,
        'duration_ms', (random() * 30000)::int,
        'response_code', (ARRAY[200, 201, 301, 400, 404, 500])[(random() * 5 + 1)::int]
    ) as event_data,
    
    -- IP address
    ('10.' || (random() * 255)::int || '.' || (random() * 255)::int || '.' || (random() * 255)::int)::inet as ip_address,
    
    -- User agent
    'Mozilla/5.0 (UserAgent_' || (random() * 999 + 1)::int || ')' as user_agent,
    
    -- Processed flag
    random() < 0.7 as processed,
    
    -- Severity level
    CASE 
        WHEN random() < 0.5 THEN 1  -- Info
        WHEN random() < 0.8 THEN 2  -- Warning
        WHEN random() < 0.95 THEN 3 -- Error
        WHEN random() < 0.99 THEN 4 -- Critical
        ELSE 5                      -- Emergency
    END as severity_level
    
FROM generate_series(1, 5000000);

-- ==================================================
-- CREATE INDEXES for better analysis
-- ==================================================

-- Sales table indexes
CREATE INDEX idx_sales_date ON sales(sale_date);
CREATE INDEX idx_sales_customer ON sales(customer_id);
CREATE INDEX idx_sales_location ON sales(store_location);
CREATE INDEX idx_sales_amount ON sales(total_amount);

-- User activity indexes
CREATE INDEX idx_activity_score ON user_activity(activity_score);
CREATE INDEX idx_activity_user ON user_activity(user_id);
CREATE INDEX idx_activity_country ON user_activity(country_code);

-- Products indexes
CREATE INDEX idx_products_category ON products(category);
CREATE INDEX idx_products_price ON products(price);
CREATE INDEX idx_products_brand ON products(brand);

-- Log events indexes
CREATE INDEX idx_logs_event_type ON log_events(event_type);
CREATE INDEX idx_logs_created_at ON log_events(created_at);
CREATE INDEX idx_logs_user_id ON log_events(user_id) WHERE user_id IS NOT NULL;
CREATE INDEX idx_logs_severity ON log_events(severity_level);

-- ==================================================
-- UPDATE STATISTICS
-- ==================================================
ANALYZE sales;
ANALYZE user_activity;
ANALYZE products;
ANALYZE log_events;

-- ==================================================
-- SUMMARY
-- ==================================================
SELECT 'Data generation complete!' as status;

SELECT 
    'sales' as table_name,
    COUNT(*) as row_count,
    pg_size_pretty(pg_total_relation_size('sales')) as table_size,
    MIN(sale_date) as min_date,
    MAX(sale_date) as max_date
FROM sales

UNION ALL

SELECT 
    'user_activity',
    COUNT(*),
    pg_size_pretty(pg_total_relation_size('user_activity')),
    MIN(activity_score)::text,
    MAX(activity_score)::text
FROM user_activity

UNION ALL

SELECT 
    'products',
    COUNT(*),
    pg_size_pretty(pg_total_relation_size('products')),
    NULL,
    NULL
FROM products

UNION ALL

SELECT 
    'log_events',
    COUNT(*),
    pg_size_pretty(pg_total_relation_size('log_events')),
    MIN(created_at)::text,
    MAX(created_at)::text
FROM log_events;

-- Show category distribution for products
SELECT 
    category,
    COUNT(*) as product_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) as percentage
FROM products 
GROUP BY category 
ORDER BY product_count DESC;