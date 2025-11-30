# MINING DATA PIPELINE — Panduan Singkat (Bahasa Indonesia)

ETL pipeline untuk data operasional (sales, inventory, transfers) dengan star schema dan Metabase dashboard.

## Ringkasan Alur

- **Ingest:** Download CSV → `raw_*` staging tables (`pipeline/load_csv.py`)
- **Transform:** `raw_*` → star schema `dim_*` / `fact_*` (`pipeline/etl_transform.py`)
- **Analytics:** KPI queries dari star schema (`pipeline/analytics_data.py`)

## Prasyarat

- Python 3.8+
- Docker & Docker Compose

## Konfigurasi (.env)

Buat file `.env` di root:

```env
DB_HOST=localhost
DB_PORT=5432
DB_USER=admin
DB_PASSWORD=admin123
DB_NAME=multipower

METABASE_URL=http://localhost:3000
METABASE_USER=admin@example.com
METABASE_PASSWORD=metabase
```

## Quick Start (3 langkah)

### 1. Jalankan layanan

```bash
docker-compose up -d
```

Tunggu ~1 menit sampai database siap.

### 2. Setup Python venv & install

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# atau: source venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

### 3. Jalankan pipeline

```bash
# Ingest: unduh CSV & load ke raw_*
python pipeline/load_csv.py

# Transform: buat dim_* dan fact_*
python pipeline/etl_transform.py

# Analytics: jalankan KPI contoh
python pipeline/analytics_data.py
```

## Metabase Dashboard (Opsional)

Untuk membuat dashboard dengan KPI cards:

```bash
# Coba add cards ke dashboard (jika Metabase kompatibel)
upload file dashboard.json ke metabase
```

Jika `upload_dashboard.py` gagal, buat manual:

1. Buka Metabase: `http://localhost:3000`
2. Go to collection `Mining Operations Analytics`
3. New Dashboard → Add questions (pilih cards) → arrange

## Verifikasi

Cek row counts untuk memastikan data terload:

```bash
python pipeline/data_verify.py
```

## Akses Layanan

- **Metabase BI:** `http://localhost:3000` (user/pw dari `.env`)
- **pgAdmin database:** `http://localhost:5050`
- **PostgreSQL:** `localhost:5432` (credentials dari `.env`)

## Tips & Troubleshooting

- **Koneksi DB gagal:** Pastikan `docker-compose up -d` berjalan; check `DB_HOST=localhost`
- **CSV download error:** Sharepoint URLs di `load_csv.py` mungkin expired; update di `.env` atau config file
- **Metabase API error:** Beberapa versi Metabase tidak support add-card endpoint; gunakan manual assembly
- **Modul Python hilang:** Aktifkan venv (`venv\Scripts\activate`) lalu `pip install -r requirements.txt`

## File Struktur

```
.
├── pipeline/
│   ├── load_csv.py           # Ingest: download & load raw_*
│   ├── etl_transform.py      # Transform: raw_* → dim_*/fact_*
│   ├── analytics_data.py     # Analytics: KPI queries
│   ├── data_verify.py        # Verification: row counts
│   └── sql/
│       └── schema.sql        # Star schema DDL
├── data/                     # CSV files (unduhan otomatis)
├── .env                      # Credentials (jangan commit!)
├── docker-compose.yml        # Docker services
├── requirements.txt          # Python dependencies
├── README.md                 # File ini
```

## Rekomendasi Pengembangan

### Orkestrasi
- Gunakan Apache Airflow / cron untuk scheduling pipeline
- Monitoring & Alert
- Notifikasi jika ETL gagal via email / Slack
- Skala Besar
- BigQuery / Redshift untuk DWH
- Spark untuk ETL berat

### Arsitektur Lebih Modular
adapter/    -> database & api connector
interface/  -> abstract class
usecase/    -> logic per bisnis
app.py      -> entry point

### Catatan Strategis
Jika volume data meningkat signifikan → gunakan Data Warehouse cloud
Untuk real-time → Kafka / PubSub
Machine learning untuk:
Prediksi demand
Optimasi stok