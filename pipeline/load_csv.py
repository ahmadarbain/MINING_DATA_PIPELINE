import os
import pandas as pd
from sqlalchemy import create_engine, text
import argparse
import requests
import logging
from pathlib import Path
from tqdm import tqdm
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

CSV_URLS = {
    'sales.csv': 'https://multipowergroup-my.sharepoint.com/:x:/g/personal/hatmaji_i_multipower_co_id/IQAP3uKvw-0iRoRXxuOH6iYhARgNqkpcuacP6l4_hivKsnI?e=fVBTG0',
    'inventory.csv': 'https://multipowergroup-my.sharepoint.com/:x:/g/personal/hatmaji_i_multipower_co_id/IQAysRkq_cuyT4Pt1WmtlB7hARs06HbrPuSR-eFq3fYU-Es?e=PFRLWB',
    'transfers.csv': 'https://multipowergroup-my.sharepoint.com/:x:/g/personal/hatmaji_i_multipower_co_id/IQCHNh1YeZOqQ5MO7HvgVSS-AQM8hJWKowSSifqKMSWga-c?e=oHc2zg',
    'interchange.csv': 'https://multipowergroup-my.sharepoint.com/:x:/g/personal/hatmaji_i_multipower_co_id/IQCnvpPx8S7hS7sGDS3fzz1VAUMnbGFQqDTExtmU8g0kBok?e=s3utco',
}

def download_csv(url, dest_path):
    """Download CSV file from SharePoint with progress bar"""
    try:
        # Convert SharePoint sharing URL to direct download URL
        if 'sharepoint.com' in url:
            if '?' in url:
                url = url + "&download=1"
            else:
                url = url + "?download=1"
        
        response = requests.get(url, timeout=30, stream=True, allow_redirects=True)
        response.raise_for_status()
        Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Get file size for progress bar
        total_size = int(response.headers.get('content-length', 0))
        
        with open(dest_path, 'wb') as f:
            if total_size > 0:
                with tqdm(total=total_size, unit='B', unit_scale=True, desc=os.path.basename(dest_path)) as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            pbar.update(len(chunk))
            else:
                f.write(response.content)
        
        logger.info(f"✓ Downloaded {os.path.basename(dest_path)} ({total_size/1024:.1f} KB)")
    except requests.RequestException as e:
        logger.error(f"✗ Failed to download {url}: {e}")
        raise

def load_raw_tables(engine, csv_dir):
    """Load raw data from CSV files into staging tables"""
    logger.info("=" * 60)
    logger.info("LOADING RAW DATA INTO STAGING TABLES")
    logger.info("=" * 60)
    
    tables_config = {
        'sales.csv': {
            'table_name': 'raw_sales',
            'parse_dates': ['sale_date'],
            'dtype': {'qty': 'int', 'unit_price': 'float'}
        },
        'inventory.csv': {
            'table_name': 'raw_inventory',
            'parse_dates': [],
            'dtype': {'stock_on_hand': 'int', 'min_stock': 'int'}
        },
        'transfers.csv': {
            'table_name': 'raw_transfers',
            'parse_dates': ['transfer_dt'],
            'dtype': {'qty': 'int'}
        },
        'interchange.csv': {
            'table_name': 'raw_interchange',
            'parse_dates': [],
            'dtype': {}
        }
    }
    
    for csv_file, config in tables_config.items():
        csv_path = os.path.join(csv_dir, csv_file)
        table_name = config['table_name']
        
        if not os.path.exists(csv_path):
            logger.warning(f"✗ CSV file not found: {csv_path}")
            continue
        
        try:
            logger.info(f"\nLoading {csv_file} -> {table_name}...")
            
            # Read CSV
            df = pd.read_csv(csv_path)
            logger.info(f"  Rows: {len(df)}, Columns: {len(df.columns)}")
            
            # Validate required columns exist
            required_cols = config.get('required_columns', [])
            missing_cols = [col for col in required_cols if col not in df.columns]
            if missing_cols:
                raise ValueError(f"Missing required columns: {missing_cols}")
            logger.info(f"  ✓ Column validation passed")
            
            # Parse dates if specified
            for col in config['parse_dates']:
                if col in df.columns:
                    try:
                        df[col] = pd.to_datetime(df[col])
                        logger.info(f"  ✓ Parsed column '{col}' as datetime")
                    except Exception as e:
                        logger.warning(f"  ⚠ Failed to parse {col} as datetime: {e}")
            
            # Fill nulls in numeric columns
            for col in df.columns:
                if df[col].dtype in ['int64', 'float64'] and df[col].isnull().any():
                    df[col].fillna(0, inplace=True)
                    logger.info(f"  ⚠ Filled null values in '{col}' with 0")
            
            # Drop existing table and recreate
            with engine.begin() as conn:
                conn.execute(text(f"DROP TABLE IF EXISTS {table_name}"))
            
            # Load to database
            df.to_sql(table_name, engine, if_exists='fail', index=False, method='multi', chunksize=1000)
            logger.info(f"  ✓ Loaded {len(df)} rows into {table_name}")
            
        except Exception as e:
            logger.error(f"  ✗ Failed to load {csv_file}: {e}")
            raise

def main(csv_dir, db_url):
    engine = None
    try:
        engine = create_engine(db_url, pool_pre_ping=True)
        
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("✓ Database connection successful\n")
        
        # Step 1: Download CSV files
        logger.info("=" * 60)
        logger.info("DOWNLOADING CSV FILES FROM SHAREPOINT")
        logger.info("=" * 60)
        for csv_file, url in CSV_URLS.items():
            download_csv(url, os.path.join(csv_dir, csv_file))
        
        # Step 2: Load raw data
        load_raw_tables(engine, csv_dir)
        
        logger.info("\n" + "=" * 60)
        logger.info("✓ RAW DATA LOADING COMPLETED")
        logger.info("=" * 60)
        logger.info("Next step: Run 'python pipeline/etl_transform.py' to transform to star schema")
        
    except Exception as e:
        logger.critical(f"✗ Data loading failed: {e}")
        raise
    finally:
        if engine is not None:
            engine.dispose()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download and load raw data from CSV")
    parser.add_argument("--csv-dir", default="./data", help="Directory for CSV files")
    
    # Build DB URL from environment variables
    db_user = os.getenv("DB_USER", "admin")
    db_password = os.getenv("DB_PASSWORD", "admin123")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "multipower")
    
    db_url = f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    parser.add_argument("--db-url", default=db_url, help="Database URL")
    
    args = parser.parse_args()
    main(args.csv_dir, args.db_url)
