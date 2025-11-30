import os
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Build database connection string from environment variables
db_user = os.getenv("DB_USER", "admin")
db_password = os.getenv("DB_PASSWORD", "admin123")
db_host = os.getenv("DB_HOST", "localhost")
db_port = os.getenv("DB_PORT", "5432")
db_name = os.getenv("DB_NAME", "multipower")

db_url = f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

# Create database connection
engine = create_engine(db_url, pool_pre_ping=True)

# Test connection
try:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    print(f"✓ Connected to database: {db_name}")
except Exception as e:
    print(f"✗ Failed to connect to database: {e}")
    raise

# Example queries
def get_top_movers():
    """The top 10 fastest-moving parts (highest quantity sold) across all branches"""
    query = """
    SELECT 
        p.part_number,
        SUM(fs.qty) AS total_sold 
    FROM 
        fact_sales fs
    JOIN dim_part p ON fs.part_id = p.part_id
    GROUP 
        BY p.part_number 
    ORDER BY total_sold DESC LIMIT 10
    """
    df = pd.read_sql(query, engine)
    return df

def get_restocking_needs():
    """Get Restocking Needs"""
    query = """
    SELECT 
        b.branch_name AS branch,
        p.part_number,
        fi.stock_on_hand,
        fi.min_stock,
        (fi.min_stock - fi.stock_on_hand) AS shortage
    FROM fact_inventory fi
    JOIN dim_branch b ON fi.branch_id = b.branch_id
    JOIN dim_part p ON fi.part_id = p.part_id
    WHERE fi.stock_on_hand < fi.min_stock
    ORDER BY b.branch_name, shortage DESC
    """
    df = pd.read_sql(query, engine)
    return df

def lost_sales_analysis():
    """Get Lost Sales Analysis - where items were requested but out of stock, but alternatives available"""
    query = """
    SELECT 
        b.branch_name AS branch,
        p.part_number AS requested_part,
        ic.alt_part_number AS alternate_part,
        fi_alt.stock_on_hand AS alternate_stock,
        COUNT(*) AS count_occurrences
    FROM fact_sales fs
    JOIN dim_branch b ON fs.branch_id = b.branch_id
    JOIN dim_part p ON fs.part_id = p.part_id
    JOIN raw_interchange ic ON p.part_number = ic.part_number
    JOIN fact_inventory fi ON fs.branch_id = fi.branch_id AND fs.part_id = fi.part_id
    JOIN fact_inventory fi_alt ON fs.branch_id = fi_alt.branch_id 
        AND fi_alt.part_id = (SELECT part_id FROM dim_part WHERE part_number = ic.alt_part_number)
    WHERE fi.stock_on_hand = 0 
    AND fi_alt.stock_on_hand > 0
    GROUP BY b.branch_name, p.part_number, ic.alt_part_number, fi_alt.stock_on_hand
    ORDER BY b.branch_name, count_occurrences DESC
    """
    df = pd.read_sql(query, engine)
    return df

def supply_chain_optimization():
    """Supply Chain Optimization Analysis - Most demanded parts distribution"""
    query = """
    WITH most_demanded AS (
        SELECT fs.part_id, SUM(fs.qty) as total_qty
        FROM fact_sales fs
        GROUP BY fs.part_id
        ORDER BY total_qty DESC
        LIMIT 1
    )
    SELECT
        b.branch_name AS branch,
        p.part_number,
        fi.stock_on_hand,
        fi.min_stock,
        (fi.stock_on_hand - fi.min_stock) AS excess_stock
    FROM fact_inventory fi
    JOIN dim_branch b ON fi.branch_id = b.branch_id
    JOIN dim_part p ON fi.part_id = p.part_id
    JOIN most_demanded m ON fi.part_id = m.part_id
    ORDER BY excess_stock DESC
    """
    df = pd.read_sql(query, engine)
    return df

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("ANALYTICS SUMMARY")
    print("=" * 60)
    
    print("\nTOP 10 Movers:")
    print(get_top_movers())
    
    print("\nRestocking Needs:")
    print(get_restocking_needs())

    print("\nLost Sales Analysis:")
    print(lost_sales_analysis()) 

    print("\nSupply Chain Optimization:")
    print(supply_chain_optimization()) 
    
    print("\n" + "=" * 60)
