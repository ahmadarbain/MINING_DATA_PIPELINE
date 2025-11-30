import os
import pandas as pd
from sqlalchemy import create_engine, text
import argparse
import logging
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_dimension_tables(engine):
    """Load dimension tables from raw tables"""
    logger.info("=" * 60)
    logger.info("CREATING DIMENSION TABLES")
    logger.info("=" * 60)
    
    try:
        # Load dim_branch from raw_inventory unique branches
        logger.info("Creating dim_branch...")
        with engine.connect() as conn:
            branches = pd.read_sql("SELECT DISTINCT branch FROM raw_inventory", conn)
        branches.columns = ['branch_name']
        branches['branch_id'] = range(1, len(branches) + 1)
        branches = branches[['branch_id', 'branch_name']]
        branches.to_sql('dim_branch', engine, if_exists='replace', index=False)
        logger.info(f"  ✓ Created dim_branch ({len(branches)} records)")
        
        # Load dim_part from raw_inventory unique parts
        logger.info("Creating dim_part...")
        with engine.connect() as conn:
            parts = pd.read_sql(
                "SELECT DISTINCT part_number, part_name, category FROM raw_inventory",
                conn
            )
        parts['part_id'] = range(1, len(parts) + 1)
        parts = parts[['part_id', 'part_number', 'part_name', 'category']]
        parts.to_sql('dim_part', engine, if_exists='replace', index=False)
        logger.info(f"  ✓ Created dim_part ({len(parts)} records)")
        
        # Load dim_customer from raw_sales
        logger.info("Creating dim_customer...")
        with engine.connect() as conn:
            customers = pd.read_sql(
                "SELECT DISTINCT customer FROM raw_sales WHERE customer IS NOT NULL",
                conn
            )
        customers.columns = ['customer_name']
        customers['customer_id'] = range(1, len(customers) + 1)
        customers = customers[['customer_id', 'customer_name']]
        customers.to_sql('dim_customer', engine, if_exists='replace', index=False)
        logger.info(f"  ✓ Created dim_customer ({len(customers)} records)")
        
        # Load dim_date - create date range from raw_sales
        logger.info("Creating dim_date...")
        with engine.connect() as conn:
            dates = pd.read_sql(
                "SELECT DISTINCT sale_date FROM raw_sales WHERE sale_date IS NOT NULL ORDER BY sale_date",
                conn
            )
        
        if len(dates) > 0:
            dates['sale_date'] = pd.to_datetime(dates['sale_date'])
            date_range = pd.date_range(
                start=dates['sale_date'].min(),
                end=dates['sale_date'].max(),
                freq='D'
            )
            
            dim_date = pd.DataFrame({
                'full_date': date_range,
                'year': date_range.year,
                'month': date_range.month,
                'day': date_range.day,
                'date_id': range(1, len(date_range) + 1)
            })
            dim_date = dim_date[['date_id', 'full_date', 'year', 'month', 'day']]
            dim_date.to_sql('dim_date', engine, if_exists='replace', index=False)
            logger.info(f"  ✓ Created dim_date ({len(dim_date)} records)")
        else:
            logger.warning(" No sales dates found in raw_sales")
            
    except Exception as e:
        logger.error(f"  ✗ Failed to create dimensions: {e}")
        raise

def load_fact_sales(engine):
    """Transform and load fact_sales table from raw_sales"""
    logger.info("\n" + "=" * 60)
    logger.info("CREATING FACT_SALES")
    logger.info("=" * 60)
    
    try:
        # Read raw sales data
        with engine.connect() as conn:
            sales_df = pd.read_sql("SELECT * FROM raw_sales", conn)
        
        logger.info(f"  Processing {len(sales_df)} sales records...")
        
        # Get dimension IDs
        with engine.connect() as conn:
            # Get mappings
            branch_map = pd.read_sql(
                "SELECT branch_name, branch_id FROM dim_branch",
                conn
            ).set_index('branch_name')['branch_id'].to_dict()
            
            part_map = pd.read_sql(
                "SELECT part_number, part_id FROM dim_part",
                conn
            ).set_index('part_number')['part_id'].to_dict()
            
            customer_map = pd.read_sql(
                "SELECT customer_name, customer_id FROM dim_customer",
                conn
            ).set_index('customer_name')['customer_id'].to_dict()
            
            date_map = pd.read_sql(
                "SELECT full_date::text as date_str, date_id FROM dim_date",
                conn
            )
            date_map['full_date'] = pd.to_datetime(date_map['date_str']).dt.date
            date_map = date_map.set_index('full_date')['date_id'].to_dict()
        
        # Transform data
        sales_df['sale_date'] = pd.to_datetime(sales_df['sale_date'])
        
        # Check for unmapped values and log them
        unmapped_branches = sales_df['branch'][~sales_df['branch'].isin(branch_map.keys())].unique()
        unmapped_parts = sales_df['part_number'][~sales_df['part_number'].isin(part_map.keys())].unique()
        unmapped_customers = sales_df['customer'][~sales_df['customer'].isin(customer_map.keys())].unique()
        
        if len(unmapped_branches) > 0:
            logger.warning(f"  ⚠ Unmapped branches (will be dropped): {unmapped_branches[:5]}")
        if len(unmapped_parts) > 0:
            logger.warning(f"  ⚠ Unmapped parts (will be dropped): {unmapped_parts[:5]}")
        if len(unmapped_customers) > 0:
            logger.warning(f"  ⚠ Unmapped customers (will be dropped): {unmapped_customers[:5]}")
        
        fact_sales = pd.DataFrame({
            'date_id': sales_df['sale_date'].dt.date.map(date_map),
            'part_id': sales_df['part_number'].map(part_map),
            'branch_id': sales_df['branch'].map(branch_map),
            'customer_id': sales_df['customer'].map(customer_map),
            'qty': sales_df['qty'].fillna(0).astype(int),
            'unit_price': sales_df['unit_price'].fillna(0)
        })
        
        # Remove rows with missing IDs
        initial_count = len(fact_sales)
        fact_sales = fact_sales.dropna()
        dropped = initial_count - len(fact_sales)
        
        if dropped > 0:
            logger.warning(f" Dropped {dropped} records with missing dimension IDs")
        
        # Load to database
        fact_sales.to_sql('fact_sales', engine, if_exists='replace', index=False, method='multi', chunksize=1000)
        logger.info(f"  ✓ Created fact_sales ({len(fact_sales)} records)")
        
    except Exception as e:
        logger.error(f"  ✗ Failed to create fact_sales: {e}")
        raise

def load_fact_inventory(engine):
    """Transform and load fact_inventory table from raw_inventory"""
    logger.info("\n" + "=" * 60)
    logger.info("CREATING FACT_INVENTORY")
    logger.info("=" * 60)
    
    try:
        # Read raw inventory data
        with engine.connect() as conn:
            inventory_df = pd.read_sql("SELECT * FROM raw_inventory", conn)
        
        logger.info(f"  Processing {len(inventory_df)} inventory records...")
        
        # Get latest date from dim_date
        with engine.connect() as conn:
            date_id = conn.execute(text(
                "SELECT MAX(date_id) FROM dim_date"
            )).scalar()
            
            if not date_id:
                logger.error("  ✗ No dates found in dim_date")
                raise ValueError("dim_date is empty")
            
            # Get mappings
            branch_map = pd.read_sql(
                "SELECT branch_name, branch_id FROM dim_branch",
                conn
            ).set_index('branch_name')['branch_id'].to_dict()
            
            part_map = pd.read_sql(
                "SELECT part_number, part_id FROM dim_part",
                conn
            ).set_index('part_number')['part_id'].to_dict()
        
        # Transform data
        # Check for unmapped values
        unmapped_branches_inv = inventory_df['branch'][~inventory_df['branch'].isin(branch_map.keys())].unique()
        unmapped_parts_inv = inventory_df['part_number'][~inventory_df['part_number'].isin(part_map.keys())].unique()
        
        if len(unmapped_branches_inv) > 0:
            logger.warning(f"  ⚠ Unmapped branches in inventory (will be dropped): {unmapped_branches_inv[:5]}")
        if len(unmapped_parts_inv) > 0:
            logger.warning(f"  ⚠ Unmapped parts in inventory (will be dropped): {unmapped_parts_inv[:5]}")
        
        fact_inventory = pd.DataFrame({
            'date_id': date_id,
            'part_id': inventory_df['part_number'].map(part_map),
            'branch_id': inventory_df['branch'].map(branch_map),
            'stock_on_hand': inventory_df['stock_on_hand'].astype(int),
            'min_stock': inventory_df['min_stock'].astype(int)
        })
        
        # Remove rows with missing IDs
        initial_count = len(fact_inventory)
        fact_inventory = fact_inventory.dropna()
        dropped = initial_count - len(fact_inventory)
        
        if dropped > 0:
            logger.warning(f"Dropped {dropped} records with missing dimension IDs")
        
        # Load to database
        fact_inventory.to_sql('fact_inventory', engine, if_exists='replace', index=False, method='multi', chunksize=1000)
        logger.info(f"  ✓ Created fact_inventory ({len(fact_inventory)} records)")
        
    except Exception as e:
        logger.error(f"  ✗ Failed to create fact_inventory: {e}")
        raise

def main(db_url):
    try:
        engine = create_engine(db_url, pool_pre_ping=True)
        
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection successful\n")
        
        # Load dimensions first
        load_dimension_tables(engine)
        
        # Load facts
        load_fact_sales(engine)
        load_fact_inventory(engine)
        
        logger.info("\n" + "=" * 60)
        logger.info("✓ ETL TRANSFORMATION COMPLETED")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.critical(f"ETL transformation failed: {e}")
        raise
    finally:
        engine.dispose()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ETL Transformation to Star Schema")
    
    # Build DB URL from environment variables
    db_user = os.getenv("DB_USER", "admin")
    db_password = os.getenv("DB_PASSWORD", "admin123")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "multipower")
    
    db_url = f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    parser.add_argument("--db-url", default=db_url, help="Database URL")
    
    args = parser.parse_args()
    main(args.db_url)
