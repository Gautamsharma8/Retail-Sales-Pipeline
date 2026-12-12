-- Create our project database
CREATE DATABASE IF NOT EXISTS retail_sales;

-- Select our project database
USE retail_sales;

SELECT DATABASE();

USE retail_sales;

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key INT AUTO_INCREMENT PRIMARY KEY,
    customer_id VARCHAR(30) NOT NULL UNIQUE
);

DESCRIBE dim_customer;

-- STEP 3: Create product dimension

CREATE TABLE IF NOT EXISTS dim_product (
    product_key INT AUTO_INCREMENT PRIMARY KEY,
    stock_code VARCHAR(30) NOT NULL UNIQUE,
    description TEXT
);

DESCRIBE dim_product;

-- STEP 4: Create country dimension

CREATE TABLE IF NOT EXISTS dim_country (
    country_key INT AUTO_INCREMENT PRIMARY KEY,
    country_name VARCHAR(100) NOT NULL,
    region VARCHAR(100) NOT NULL,
    UNIQUE (country_name, region)
);


DESCRIBE dim_country;

-- STEP 5: Create date dimension

CREATE TABLE IF NOT EXISTS dim_date (
    date_key INT AUTO_INCREMENT PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    year INT,
    month INT,
    day INT
);

DESCRIBE dim_date;


-- STEP 6: Create invoice fact table

CREATE TABLE IF NOT EXISTS fact_invoice_lines (

    line_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    invoice VARCHAR(30) NOT NULL,

    customer_key INT NOT NULL,
    product_key INT NOT NULL,
    country_key INT NOT NULL,
    date_key INT NOT NULL,

    quantity INT,

    price_gbp DECIMAL(18,4),
    gross_gbp DECIMAL(18,2),
    gross_usd DECIMAL(18,2),

    fx_rate_used DECIMAL(18,8),
    fx_rate_date DATE,

    is_cancellation BOOLEAN,
    is_stock_writeoff BOOLEAN,
    is_non_product BOOLEAN,
    is_free_sample BOOLEAN,

    FOREIGN KEY (customer_key)
        REFERENCES dim_customer(customer_key),

    FOREIGN KEY (product_key)
        REFERENCES dim_product(product_key),

    FOREIGN KEY (country_key)
        REFERENCES dim_country(country_key),

    FOREIGN KEY (date_key)
        REFERENCES dim_date(date_key),

    INDEX idx_invoice (invoice),
    INDEX idx_fact_date (date_key)

);

DESCRIBE fact_invoice_lines;

-- STEP 7: Create data quality issue table

CREATE TABLE IF NOT EXISTS data_quality_issue (

    issue_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    rule_code VARCHAR(10) NOT NULL,

    row_reference VARCHAR(100) NOT NULL,

    issue_description TEXT NOT NULL,

    action_taken VARCHAR(100),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_rule_code (rule_code)

);


DESCRIBE data_quality_issue;

SHOW TABLES;