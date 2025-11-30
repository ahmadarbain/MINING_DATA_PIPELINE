import os
from sqlalchemy import create_engine, text
import argparse
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def main(db_url):
    """Simple script to verify data loaded correctly by printing row counts"""
    engine = create_engine(db_url, pool_pre_ping=True)
    
    tables = ['dim_branch', 'dim_customer', 'dim_date', 'dim_part', 'raw_interchange', 'raw_sales', 'raw_transfers', 'fact_inventory']
    
    print("\n" + "=" * 50)
    print("DATA LOADED - ROW COUNTS")
    print("=" * 50)
    
    total_rows = 0
    for table_name in tables:
        try:
            with engine.connect() as conn:
                result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                count = result.scalar()
                total_rows += count
                print(f"{table_name:15} : {count:6} rows")
        except Exception as e:
            print(f"{table_name:15} : ERROR - {e}")
    
    print("=" * 50)
    print(f"{'TOTAL':15} : {total_rows:6} rows")
    print("=" * 50 + "\n")
    
    engine.dispose()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify data loaded correctly")
    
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
